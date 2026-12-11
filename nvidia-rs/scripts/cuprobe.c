// cuprobe: step-by-step CUDA driver API ladder, no toolkit needed (dlopen libcuda).
// Prints one line per step: STEP <name> rc=<CUresult> [info]. Stops at the first failure.
// Build: gcc -O1 -o cuprobe cuprobe.c -ldl
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef int CUresult;
typedef int CUdevice;
typedef void *CUcontext;
typedef void *CUmodule;
typedef void *CUfunction;
typedef unsigned long long CUdeviceptr;

#define LOAD(name) do { name##_p = (void *)dlsym(h, #name); if (!name##_p) { printf("STEP dlsym %s missing\n", #name); return 2; } } while (0)

static CUresult (*cuInit_p)(unsigned);
static CUresult (*cuDriverGetVersion_p)(int *);
static CUresult (*cuDeviceGetCount_p)(int *);
static CUresult (*cuDeviceGet_p)(CUdevice *, int);
static CUresult (*cuDeviceGetName_p)(char *, int, CUdevice);
static CUresult (*cuDeviceTotalMem_v2_p)(size_t *, CUdevice);
static CUresult (*cuDeviceGetAttribute_p)(int *, int, CUdevice);
static CUresult (*cuCtxCreate_v2_p)(CUcontext *, unsigned, CUdevice);
static CUresult (*cuMemAlloc_v2_p)(CUdeviceptr *, size_t);
static CUresult (*cuMemcpyHtoD_v2_p)(CUdeviceptr, const void *, size_t);
static CUresult (*cuMemcpyDtoH_v2_p)(void *, CUdeviceptr, size_t);
static CUresult (*cuMemsetD32_v2_p)(CUdeviceptr, unsigned, size_t);
static CUresult (*cuModuleLoadData_p)(CUmodule *, const void *);
static CUresult (*cuModuleGetFunction_p)(CUfunction *, CUmodule, const char *);
static CUresult (*cuLaunchKernel_p)(CUfunction, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned,
                                    unsigned, void *, void **, void **);
static CUresult (*cuCtxSynchronize_p)(void);
static CUresult (*cuGetErrorName_p)(CUresult, const char **);

static const char *ename(CUresult r) {
    const char *s = "?";
    if (cuGetErrorName_p) cuGetErrorName_p(r, &s);
    return s;
}
#define STEP(label, call) do { CUresult _r = (call); printf("STEP %-16s rc=%d %s", label, _r, ename(_r)); \
    if (_r) { printf("\nRESULT FAIL at %s\n", label); fflush(stdout); return 1; } } while (0)

// y[i] = x[i] * 2 + i, sm_50 PTX (JIT by libcuda).
static const char *ptx =
    ".version 4.0\n.target sm_50\n.address_size 64\n"
    ".visible .entry k(.param .u64 px, .param .u32 n) {\n"
    " .reg .u32 %r<6>; .reg .u64 %rd<4>; .reg .pred %p;\n"
    " ld.param.u64 %rd1, [px]; ld.param.u32 %r1, [n];\n"
    " mov.u32 %r2, %ctaid.x; mov.u32 %r3, %ntid.x; mov.u32 %r4, %tid.x;\n"
    " mad.lo.u32 %r2, %r2, %r3, %r4;\n"
    " setp.ge.u32 %p, %r2, %r1; @%p bra DONE;\n"
    " cvta.to.global.u64 %rd1, %rd1; mul.wide.u32 %rd2, %r2, 4; add.u64 %rd3, %rd1, %rd2;\n"
    " ld.global.u32 %r5, [%rd3]; shl.b32 %r5, %r5, 1; add.u32 %r5, %r5, %r2; st.global.u32 [%rd3], %r5;\n"
    "DONE: ret; }\n";

int main(int argc, char **argv) {
    const char *lib = getenv("CUPROBE_LIB") ? getenv("CUPROBE_LIB") : "libcuda.so.1";
    void *h = dlopen(lib, RTLD_NOW);
    if (!h) { printf("STEP dlopen fail %s\n", dlerror()); return 2; }
    LOAD(cuInit); LOAD(cuDriverGetVersion); LOAD(cuDeviceGetCount); LOAD(cuDeviceGet); LOAD(cuDeviceGetName);
    LOAD(cuDeviceTotalMem_v2); LOAD(cuDeviceGetAttribute); LOAD(cuCtxCreate_v2); LOAD(cuMemAlloc_v2);
    LOAD(cuMemcpyHtoD_v2); LOAD(cuMemcpyDtoH_v2); LOAD(cuMemsetD32_v2); LOAD(cuModuleLoadData);
    LOAD(cuModuleGetFunction); LOAD(cuLaunchKernel); LOAD(cuCtxSynchronize); LOAD(cuGetErrorName);

    int v = 0, n = 0, maj = 0, min = 0, sms = 0;
    CUdevice dev; CUcontext ctx; CUdeviceptr d; CUmodule mod; CUfunction fn;
    char name[128] = {0}; size_t mem = 0;
    STEP("cuInit", cuInit_p(0)); printf("\n");
    STEP("DriverVersion", cuDriverGetVersion_p(&v)); printf(" %d\n", v);
    STEP("DeviceGetCount", cuDeviceGetCount_p(&n)); printf(" %d\n", n);
    STEP("DeviceGet", cuDeviceGet_p(&dev, 0)); printf("\n");
    STEP("DeviceGetName", cuDeviceGetName_p(name, sizeof name, dev)); printf(" %s\n", name);
    STEP("DeviceTotalMem", cuDeviceTotalMem_v2_p(&mem, dev)); printf(" %zu MiB\n", mem >> 20);
    cuDeviceGetAttribute_p(&maj, 75, dev); cuDeviceGetAttribute_p(&min, 76, dev); cuDeviceGetAttribute_p(&sms, 16, dev);
    printf("INFO cc=%d.%d sms=%d\n", maj, min, sms);
    STEP("CtxCreate", cuCtxCreate_v2_p(&ctx, 0, dev)); printf("\n");
    enum { N = 1 << 20 };
    unsigned *hbuf = malloc(N * 4);
    for (unsigned i = 0; i < N; i++) hbuf[i] = i * 3u;
    STEP("MemAlloc", cuMemAlloc_v2_p(&d, N * 4)); printf(" 4 MiB at 0x%llx\n", d);
    STEP("MemcpyHtoD", cuMemcpyHtoD_v2_p(d, hbuf, N * 4)); printf("\n");
    memset(hbuf, 0, N * 4);
    STEP("MemcpyDtoH", cuMemcpyDtoH_v2_p(hbuf, d, N * 4));
    unsigned bad = 0; for (unsigned i = 0; i < N; i++) bad += hbuf[i] != i * 3u;
    printf(" mismatches=%u\n", bad);
    if (bad) { printf("RESULT FAIL copy roundtrip\n"); return 1; }
    STEP("MemsetD32", cuMemsetD32_v2_p(d, 7, N)); printf("\n"); STEP("CtxSync", cuCtxSynchronize_p()); printf("\n");
    STEP("ModuleLoadPTX", cuModuleLoadData_p(&mod, ptx)); printf("\n");
    STEP("GetFunction", cuModuleGetFunction_p(&fn, mod, "k")); printf("\n");
    unsigned nn = N; void *args[] = {&d, &nn};
    STEP("LaunchKernel", cuLaunchKernel_p(fn, N / 256, 1, 1, 256, 1, 1, 0, 0, args, 0)); printf("\n");
    STEP("CtxSync", cuCtxSynchronize_p()); printf("\n");
    STEP("MemcpyDtoH", cuMemcpyDtoH_v2_p(hbuf, d, N * 4));
    bad = 0; for (unsigned i = 0; i < N; i++) bad += hbuf[i] != 14u + i;
    printf(" kernel_mismatches=%u\n", bad);
    printf(bad ? "RESULT FAIL kernel output\n" : "RESULT PASS\n");
    return bad ? 1 : 0;
}
