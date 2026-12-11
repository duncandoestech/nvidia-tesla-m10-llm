// custress: CUDA driver-API stress for the nvdriver GM107 bring-up. dlopen()s libcuda.
// Steps: 1000 x 1 MiB alloc/free churn, 3 x 256 MiB buffers, HtoD/DtoH bandwidth,
// 200 vector-add launches, full result check. Prints "STRESS PASS" or "STRESS FAIL <step>".
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef int CUresult; typedef int CUdevice; typedef void *CUcontext, *CUmodule, *CUfunction;
typedef unsigned long long CUdeviceptr;
static CUresult (*cuInit)(unsigned); static CUresult (*cuDeviceGet)(CUdevice *, int);
static CUresult (*cuCtxCreate)(CUcontext *, unsigned, CUdevice);
static CUresult (*cuMemAlloc)(CUdeviceptr *, size_t); static CUresult (*cuMemFree)(CUdeviceptr);
static CUresult (*cuMemcpyHtoD)(CUdeviceptr, const void *, size_t);
static CUresult (*cuMemcpyDtoH)(void *, CUdeviceptr, size_t);
static CUresult (*cuModuleLoadData)(CUmodule *, const void *);
static CUresult (*cuModuleGetFunction)(CUfunction *, CUmodule, const char *);
static CUresult (*cuLaunchKernel)(CUfunction, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned,
                                  unsigned, void *, void **, void **);
static CUresult (*cuCtxSynchronize)(void);
static const char ptx[] =
".version 6.0\n.target sm_50\n.address_size 64\n"
".visible .entry vadd(.param .u64 a, .param .u64 b, .param .u64 c, .param .u32 n)\n{\n"
" .reg .pred p; .reg .b32 r<6>; .reg .b64 rd<10>; .reg .f32 f<4>;\n"
" ld.param.u64 rd1, [a]; ld.param.u64 rd2, [b]; ld.param.u64 rd3, [c]; ld.param.u32 r1, [n];\n"
" mov.u32 r2, %ctaid.x; mov.u32 r3, %ntid.x; mov.u32 r4, %tid.x; mad.lo.s32 r5, r2, r3, r4;\n"
" setp.ge.u32 p, r5, r1; @p bra DONE;\n"
" cvta.to.global.u64 rd4, rd1; cvta.to.global.u64 rd5, rd2; cvta.to.global.u64 rd6, rd3;\n"
" mul.wide.u32 rd7, r5, 4; add.s64 rd8, rd4, rd7; ld.global.f32 f1, [rd8];\n"
" add.s64 rd8, rd5, rd7; ld.global.f32 f2, [rd8]; add.f32 f3, f1, f2;\n"
" add.s64 rd9, rd6, rd7; st.global.f32 [rd9], f3;\nDONE:\n ret;\n}\n";
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
#define CK(x, step) do { CUresult _r = (x); if (_r) { printf("STRESS FAIL %s rc=%d\n", step, _r); return 1; } } while (0)
#define SYM(n, s) if (!(*(void **)&n = dlsym(h, s))) { printf("STRESS FAIL dlsym %s\n", s); return 1; }
int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    printf("STRESS start\n");
    void *h = dlopen("libcuda.so.1", RTLD_NOW);
    if (!h) { printf("STRESS FAIL dlopen %s\n", dlerror()); return 1; }
    SYM(cuInit, "cuInit"); SYM(cuDeviceGet, "cuDeviceGet"); SYM(cuCtxCreate, "cuCtxCreate_v2");
    SYM(cuMemAlloc, "cuMemAlloc_v2"); SYM(cuMemFree, "cuMemFree_v2"); SYM(cuMemcpyHtoD, "cuMemcpyHtoD_v2");
    SYM(cuMemcpyDtoH, "cuMemcpyDtoH_v2"); SYM(cuModuleLoadData, "cuModuleLoadData");
    SYM(cuModuleGetFunction, "cuModuleGetFunction"); SYM(cuLaunchKernel, "cuLaunchKernel");
    SYM(cuCtxSynchronize, "cuCtxSynchronize");
    CUdevice d; CUcontext c; CUmodule m; CUfunction f;
    CK(cuInit(0), "init"); CK(cuDeviceGet(&d, 0), "devget"); CK(cuCtxCreate(&c, 0, d), "ctx"); printf("STRESS ctx ok\n");
    double t0 = now();
    for (int i = 0; i < 1000; i++) { CUdeviceptr p; CK(cuMemAlloc(&p, 1 << 20), "churn-alloc"); CK(cuMemFree(p), "churn-free"); if (i % 100 == 99) printf("STRESS churn %d\n", i + 1); }
    printf("STRESS churn 1000x1MiB %.2fs\n", now() - t0);
    const unsigned n = 64u << 20; size_t bytes = (size_t)n * 4;
    float *a = malloc(bytes), *b = malloc(bytes), *o = malloc(bytes);
    if (!a || !b || !o) { printf("STRESS FAIL host malloc\n"); return 1; }
    for (unsigned i = 0; i < n; i++) { a[i] = (float)(i & 0xffff); b[i] = (float)((i >> 16) & 0xff); }
    CUdeviceptr da, db, dc;
    CK(cuMemAlloc(&da, bytes), "alloc a"); CK(cuMemAlloc(&db, bytes), "alloc b"); CK(cuMemAlloc(&dc, bytes), "alloc c"); printf("STRESS big allocs ok\n");
    t0 = now(); CK(cuMemcpyHtoD(da, a, bytes), "htod a"); CK(cuMemcpyHtoD(db, b, bytes), "htod b");
    printf("STRESS HtoD %.0f MB/s\n", 2 * bytes / 1e6 / (now() - t0));
    CK(cuModuleLoadData(&m, ptx), "module"); CK(cuModuleGetFunction(&f, m, "vadd"), "getfunc");
    void *args[] = { &da, &db, &dc, (void *)&n };
    t0 = now();
    for (int i = 0; i < 200; i++) CK(cuLaunchKernel(f, n / 256, 1, 1, 256, 1, 1, 0, 0, args, 0), "launch");
    CK(cuCtxSynchronize(), "sync");
    double kt = now() - t0;
    printf("STRESS 200 launches %.2fs (%.1f GB/s effective)\n", kt, 200.0 * 3 * bytes / 1e9 / kt);
    t0 = now(); CK(cuMemcpyDtoH(o, dc, bytes), "dtoh");
    printf("STRESS DtoH %.0f MB/s\n", bytes / 1e6 / (now() - t0));
    for (unsigned i = 0; i < n; i++) if (o[i] != a[i] + b[i]) { printf("STRESS FAIL verify at %u: %f\n", i, o[i]); return 1; }
    CK(cuMemFree(da), "free"); CK(cuMemFree(db), "free"); CK(cuMemFree(dc), "free");
    printf("STRESS PASS\n");
    return 0;
}
