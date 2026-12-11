// clkprobe: effective SM clock (FP32 FMA rate) and VRAM bandwidth (DtoD copy) on device 0.
// Prints "CLK ..." lines. Read-only with respect to clocks: changes nothing on the GPU.
#include <dlfcn.h>
#include <stdio.h>
#include <time.h>
typedef int CUresult; typedef int CUdevice; typedef void *CUcontext, *CUmodule, *CUfunction;
typedef unsigned long long CUdeviceptr;
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
static const char *ptx =
".version 6.0\n.target sm_50\n.address_size 64\n"
".visible .entry fma(.param .u64 out, .param .u32 iters)\n{\n"
" .reg .f32 %f<9>; .reg .u32 %r<4>; .reg .u64 %rd<4>; .reg .pred %p;\n"
" ld.param.u64 %rd1, [out]; ld.param.u32 %r1, [iters];\n"
" mov.u32 %r2, %tid.x; cvt.rn.f32.u32 %f1, %r2;\n"
" mov.f32 %f2, 0f3F800001; mov.f32 %f3, 0f3F7FFFFE; mov.f32 %f4, %f1; mov.f32 %f5, %f1; mov.f32 %f6, %f1; mov.f32 %f7, %f1;\n"
" mov.u32 %r3, 0;\nL:\n"
" fma.rn.f32 %f4, %f4, %f2, %f3; fma.rn.f32 %f5, %f5, %f2, %f3; fma.rn.f32 %f6, %f6, %f2, %f3; fma.rn.f32 %f7, %f7, %f2, %f3;\n"
" fma.rn.f32 %f4, %f4, %f2, %f3; fma.rn.f32 %f5, %f5, %f2, %f3; fma.rn.f32 %f6, %f6, %f2, %f3; fma.rn.f32 %f7, %f7, %f2, %f3;\n"
" add.u32 %r3, %r3, 1; setp.lt.u32 %p, %r3, %r1; @%p bra L;\n"
" add.f32 %f8, %f4, %f5; add.f32 %f8, %f8, %f6; add.f32 %f8, %f8, %f7;\n"
" mov.u32 %r2, %ctaid.x; mul.wide.u32 %rd2, %r2, 4; add.u64 %rd3, %rd1, %rd2; st.global.f32 [%rd3], %f8;\n"
" ret;\n}\n";
#define SYM(n, s) if (!(*(void **)&n = dlsym(h, s))) { printf("CLK FAIL dlsym %s\n", s); return 1; }
#define CK(x, w) do { CUresult r_ = (x); if (r_) { printf("CLK FAIL %s rc=%d\n", w, r_); return 1; } } while (0)
int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    void *h = dlopen("libcuda.so.1", RTLD_NOW); if (!h) { printf("CLK FAIL dlopen\n"); return 1; }
    CUresult (*init)(unsigned), (*dget)(CUdevice *, int), (*cc)(CUcontext *, unsigned, CUdevice);
    CUresult (*ml)(CUmodule *, const void *), (*gf)(CUfunction *, CUmodule, const char *);
    CUresult (*lk)(CUfunction, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, void *, void **, void **);
    CUresult (*sync)(void), (*ma)(CUdeviceptr *, size_t), (*d2d)(CUdeviceptr, CUdeviceptr, size_t), (*attr)(int *, int, CUdevice);
    SYM(init, "cuInit"); SYM(dget, "cuDeviceGet"); SYM(cc, "cuCtxCreate_v2"); SYM(ml, "cuModuleLoadData");
    SYM(gf, "cuModuleGetFunction"); SYM(lk, "cuLaunchKernel"); SYM(sync, "cuCtxSynchronize"); SYM(ma, "cuMemAlloc_v2");
    SYM(d2d, "cuMemcpyDtoD_v2"); SYM(attr, "cuDeviceGetAttribute");
    CUdevice d; CUcontext c; CUmodule m; CUfunction f; CUdeviceptr out, a, b;
    CK(init(0), "init"); CK(dget(&d, 0), "dev"); CK(cc(&c, 0, d), "ctx");
    int sms = 0, clk = 0, mclk = 0, bus = 0; attr(&sms, 16, d); attr(&clk, 13, d); attr(&mclk, 36, d); attr(&bus, 37, d);
    printf("CLK attrs SMs=%d clockRate=%d kHz memClock=%d kHz busWidth=%d\n", sms, clk, mclk, bus);
    CK(ml(&m, ptx), "module"); CK(gf(&f, m, "fma"), "func"); CK(ma(&out, 1 << 20), "alloc");
    unsigned iters = 20000, blocks = sms * 16, threads = 256; void *args[] = { &out, &iters };
    CK(lk(f, blocks, 1, 1, threads, 1, 1, 0, 0, args, 0), "warm"); CK(sync(), "sync");
    double best = 0;
    for (int r = 0; r < 3; r++) {
        double t0 = now(); CK(lk(f, blocks, 1, 1, threads, 1, 1, 0, 0, args, 0), "launch"); CK(sync(), "sync");
        double flops = 2.0 * 8 * iters * (double)blocks * threads / (now() - t0); if (flops > best) best = flops;
    }
    // Maxwell SMM: 128 FP32 lanes, 2 flops per FMA per clock.
    printf("CLK fma %.0f GFLOPS -> effective SM clock %.0f MHz (%d SMs x 128 lanes)\n", best / 1e9, best / (sms * 128 * 2.0) / 1e6, sms);
    size_t bytes = 512u << 20; CK(ma(&a, bytes), "a"); CK(ma(&b, bytes), "b");
    CK(d2d(b, a, bytes), "d2d-warm"); CK(sync(), "sync"); double bw = 0;
    for (int r = 0; r < 3; r++) { double t0 = now(); CK(d2d(b, a, bytes), "d2d"); CK(sync(), "sync"); double x = 2.0 * bytes / (now() - t0) / 1e9; if (x > bw) bw = x; }
    printf("CLK dtod copy %.1f GB/s (read+write)\n", bw);
    return 0;
}
