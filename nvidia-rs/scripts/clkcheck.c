// clkcheck: keeps device 0 busy for N seconds with a u32 LCG + four fp32 FMA chains per thread and
// compares every launch bit-for-bit with a CPU reference (fmaf = fma.rn.f32). Prints "CHK ..." lines.
// Read-only with respect to clocks. Build: gcc -O2 -ffp-contract=off -pthread clkcheck.c -ldl -lm
#include <dlfcn.h>
#include <math.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef int CUresult; typedef int CUdevice; typedef void *CUcontext, *CUmodule, *CUfunction;
typedef unsigned long long CUdeviceptr;
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
#define C0 0.99951171875f
#define C1 0.9990234375f
#define C2 0.998046875f
#define C3 0.99609375f
static const char *ptx =
".version 6.0\n.target sm_50\n.address_size 64\n"
".visible .entry chk(.param .u64 out, .param .u32 iters)\n{\n"
" .reg .f32 %f<10>; .reg .u32 %r<12>; .reg .u64 %rd<4>; .reg .pred %p;\n"
" ld.param.u64 %rd1, [out]; ld.param.u32 %r1, [iters];\n"
" mov.u32 %r2, %ctaid.x; mov.u32 %r3, %ntid.x; mov.u32 %r4, %tid.x; mad.lo.u32 %r5, %r2, %r3, %r4;\n"
" mov.u32 %r6, %r5; cvt.rn.f32.u32 %f1, %r5; mul.rn.f32 %f1, %f1, 0f3A800000;\n"
" mov.f32 %f2, 0f3F800000; mov.f32 %f3, 0f3F800000; mov.f32 %f4, 0f3F800000; mov.f32 %f5, 0f3F800000;\n"
" mov.f32 %f6, 0f3F7FE000; mov.f32 %f7, 0f3F7FC000; mov.f32 %f8, 0f3F7F8000; mov.f32 %f9, 0f3F7F0000;\n"
" mov.u32 %r7, 0;\nL:\n"
" mad.lo.u32 %r6, %r6, 1664525, 1013904223;\n"
" fma.rn.f32 %f2, %f2, %f6, %f1; fma.rn.f32 %f3, %f3, %f7, %f1; fma.rn.f32 %f4, %f4, %f8, %f1; fma.rn.f32 %f5, %f5, %f9, %f1;\n"
" fma.rn.f32 %f2, %f2, %f6, %f1; fma.rn.f32 %f3, %f3, %f7, %f1; fma.rn.f32 %f4, %f4, %f8, %f1; fma.rn.f32 %f5, %f5, %f9, %f1;\n"
" add.u32 %r7, %r7, 1; setp.lt.u32 %p, %r7, %r1; @%p bra L;\n"
" mul.wide.u32 %rd2, %r5, 20; add.u64 %rd3, %rd1, %rd2;\n"
" st.global.u32 [%rd3], %r6; st.global.f32 [%rd3+4], %f2; st.global.f32 [%rd3+8], %f3; st.global.f32 [%rd3+12], %f4; st.global.f32 [%rd3+16], %f5;\n"
" ret;\n}\n";
static unsigned NT, ITERS; static uint32_t *ref;
static void *refwork(void *arg) {
    long k = (long)arg, nthr = 16;
    for (unsigned g = k; g < NT; g += nthr) {
        uint32_t x = g; float a = (float)g * 0.0009765625f, b0 = 1, b1 = 1, b2 = 1, b3 = 1;
        for (unsigned i = 0; i < ITERS; i++) {
            x = x * 1664525u + 1013904223u;
            b0 = fmaf(b0, C0, a); b1 = fmaf(b1, C1, a); b2 = fmaf(b2, C2, a); b3 = fmaf(b3, C3, a);
            b0 = fmaf(b0, C0, a); b1 = fmaf(b1, C1, a); b2 = fmaf(b2, C2, a); b3 = fmaf(b3, C3, a);
        }
        uint32_t *o = ref + 5 * (size_t)g; o[0] = x; memcpy(o + 1, &b0, 4); memcpy(o + 2, &b1, 4); memcpy(o + 3, &b2, 4); memcpy(o + 4, &b3, 4);
    }
    return 0;
}
#define SYM(n, s) if (!(*(void **)&n = dlsym(h, s))) { printf("CHK FAIL dlsym %s\n", s); return 1; }
#define CK(x, w) do { CUresult r_ = (x); if (r_) { printf("CHK FAIL %s rc=%d\n", w, r_); return 1; } } while (0)
int main(int argc, char **argv) {
    setvbuf(stdout, NULL, _IONBF, 0);
    double secs = argc > 1 ? atof(argv[1]) : 60;
    void *h = dlopen("libcuda.so.1", RTLD_NOW); if (!h) { printf("CHK FAIL dlopen\n"); return 1; }
    CUresult (*init)(unsigned), (*dget)(CUdevice *, int), (*cc)(CUcontext *, unsigned, CUdevice);
    CUresult (*ml)(CUmodule *, const void *), (*gf)(CUfunction *, CUmodule, const char *);
    CUresult (*lk)(CUfunction, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, void *, void **, void **);
    CUresult (*sync)(void), (*ma)(CUdeviceptr *, size_t), (*dh)(void *, CUdeviceptr, size_t), (*attr)(int *, int, CUdevice);
    SYM(init, "cuInit"); SYM(dget, "cuDeviceGet"); SYM(cc, "cuCtxCreate_v2"); SYM(ml, "cuModuleLoadData");
    SYM(gf, "cuModuleGetFunction"); SYM(lk, "cuLaunchKernel"); SYM(sync, "cuCtxSynchronize"); SYM(ma, "cuMemAlloc_v2");
    SYM(dh, "cuMemcpyDtoH_v2"); SYM(attr, "cuDeviceGetAttribute");
    CUdevice d; CUcontext c; CUmodule m; CUfunction f; CUdeviceptr out;
    CK(init(0), "init"); CK(dget(&d, 0), "dev"); CK(cc(&c, 0, d), "ctx");
    int sms = 0; attr(&sms, 16, d);
    unsigned blocks = sms * 8, threads = 256; NT = blocks * threads; ITERS = 100000;
    size_t words = 5 * (size_t)NT; ref = malloc(4 * words); uint32_t *got = malloc(4 * words);
    pthread_t th[16]; for (long k = 0; k < 16; k++) pthread_create(&th[k], 0, refwork, (void *)k);
    for (int k = 0; k < 16; k++) pthread_join(th[k], 0);
    CK(ml(&m, ptx), "module"); CK(gf(&f, m, "chk"), "func"); CK(ma(&out, 4 * words), "alloc");
    void *args[] = { &out, &ITERS };
    long runs = 0, bad_runs = 0, bad_words = 0; double t0 = now(), best = 1e9;
    while (now() - t0 < secs) {
        double t1 = now();
        CK(lk(f, blocks, 1, 1, threads, 1, 1, 0, 0, args, 0), "launch"); CK(sync(), "sync");
        double dt = now() - t1; if (dt < best) best = dt;
        CK(dh(got, out, 4 * words), "dtoh");
        long bad = 0; for (size_t i = 0; i < words; i++) bad += got[i] != ref[i];
        runs++; if (bad) { bad_runs++; bad_words += bad; }
    }
    // 8 FMA per iteration per thread, 2 flops each; Maxwell SMM 128 lanes.
    double eff = 16.0 * ITERS * NT / best / (sms * 128 * 2.0) / 1e6;
    printf("CHK %s runs %ld bad_runs %ld bad_words %ld best_launch %.1f ms fma-rate clock ~%.0f MHz\n",
           bad_runs ? "FAIL" : "PASS", runs, bad_runs, bad_words, best * 1e3, eff);
    return bad_runs ? 2 : 0;
}
