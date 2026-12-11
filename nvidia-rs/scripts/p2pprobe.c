// p2pprobe: die-to-die copy baseline. Pinned HtoD/DtoH per die, cuDeviceCanAccessPeer matrix,
// cuMemcpyPeer dev0 -> devN (256 MiB, verified). Prints "P2P ..." lines and "P2P DONE".
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef int CUresult; typedef int CUdevice; typedef void *CUcontext; typedef unsigned long long CUdeviceptr;
static CUresult (*cuInit)(unsigned); static CUresult (*cuDeviceGet)(CUdevice *, int);
static CUresult (*cuDeviceGetCount)(int *); static CUresult (*cuCtxCreate)(CUcontext *, unsigned, CUdevice);
static CUresult (*cuCtxSetCurrent)(CUcontext); static CUresult (*cuMemAlloc)(CUdeviceptr *, size_t);
static CUresult (*cuMemAllocHost)(void **, size_t); static CUresult (*cuMemcpyHtoD)(CUdeviceptr, const void *, size_t);
static CUresult (*cuMemcpyDtoH)(void *, CUdeviceptr, size_t);
static CUresult (*cuCtxEnablePeerAccess)(CUcontext, unsigned);
static CUresult (*cuMemcpyPeer)(CUdeviceptr, CUcontext, CUdeviceptr, CUcontext, size_t);
static CUresult (*cuDeviceCanAccessPeer)(int *, CUdevice, CUdevice); static CUresult (*cuCtxSynchronize)(void);
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
#define CK(x, s) do { CUresult _r = (x); if (_r) { printf("P2P FAIL %s rc=%d\n", s, _r); return 1; } } while (0)
#define SYM(n, s) if (!(*(void **)&n = dlsym(h, s))) { printf("P2P FAIL dlsym %s\n", s); return 1; }
int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    void *h = dlopen("libcuda.so.1", RTLD_NOW); if (!h) { printf("P2P FAIL dlopen\n"); return 1; }
    SYM(cuInit, "cuInit"); SYM(cuDeviceGet, "cuDeviceGet"); SYM(cuDeviceGetCount, "cuDeviceGetCount");
    SYM(cuCtxCreate, "cuCtxCreate_v2"); SYM(cuCtxSetCurrent, "cuCtxSetCurrent"); SYM(cuMemAlloc, "cuMemAlloc_v2");
    SYM(cuMemAllocHost, "cuMemAllocHost_v2"); SYM(cuMemcpyHtoD, "cuMemcpyHtoD_v2"); SYM(cuMemcpyDtoH, "cuMemcpyDtoH_v2");
    SYM(cuMemcpyPeer, "cuMemcpyPeer"); SYM(cuDeviceCanAccessPeer, "cuDeviceCanAccessPeer"); SYM(cuCtxSynchronize, "cuCtxSynchronize"); SYM(cuCtxEnablePeerAccess, "cuCtxEnablePeerAccess");
    CK(cuInit(0), "init"); int n = 0; CK(cuDeviceGetCount(&n), "count"); printf("P2P devices %d\n", n);
    if (n > 8) n = 8;
    CUcontext c[8]; CUdeviceptr d[8]; const size_t bytes = 256u << 20;
    for (int i = 0; i < n; i++) { CUdevice dv; CK(cuDeviceGet(&dv, i), "devget"); CK(cuCtxCreate(&c[i], 0, dv), "ctx"); CK(cuMemAlloc(&d[i], bytes), "alloc"); }
    for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) if (i != j) { int ok = -1; CK(cuDeviceCanAccessPeer(&ok, i, j), "canaccess"); printf("P2P canAccessPeer %d->%d = %d\n", i, j, ok); }
    // P2P_ENABLE=1: direct peer access (what GGML_CUDA_P2P=1 turns on), not the staged copy.
    if (getenv("P2P_ENABLE")) for (int j = 1; j < n; j++) {
        CK(cuCtxSetCurrent(c[0]), "set0"); CUresult a = cuCtxEnablePeerAccess(c[j], 0);
        CK(cuCtxSetCurrent(c[j]), "setj"); CUresult b = cuCtxEnablePeerAccess(c[0], 0);
        printf("P2P enablePeerAccess 0->%d rc=%d %d->0 rc=%d\n", j, a, j, b);
    }
    if (getenv("P2P_ENABLE")) for (int j = 1; j < n; j++) {
        CK(cuCtxSetCurrent(c[j]), "setj"); printf("P2P small 4KiB copy dev0->dev%d ...\n", j);
        CK(cuMemcpyPeer(d[j], c[j], d[0], c[0], 4096), "peer-small"); CK(cuCtxSynchronize(), "sync-small");
        printf("P2P small copy dev0->dev%d ok\n", j);
        CK(cuCtxSetCurrent(c[0]), "set0"); printf("P2P small 4KiB copy dev%d->dev0 ...\n", j);
        CK(cuMemcpyPeer(d[0], c[0], d[j], c[j], 4096), "peer-small-back"); CK(cuCtxSynchronize(), "sync-small-back");
        printf("P2P small copy dev%d->dev0 ok\n", j);
    }
    unsigned *hp; CK(cuCtxSetCurrent(c[0]), "set0"); CK(cuMemAllocHost((void **)&hp, bytes), "allochost");
    for (size_t k = 0; k < bytes / 4; k++) hp[k] = (unsigned)(k * 2654435761u);
    for (int i = 0; i < n; i++) {
        CK(cuCtxSetCurrent(c[i]), "set"); double t0 = now(); CK(cuMemcpyHtoD(d[i], hp, bytes), "htod");
        double t1 = now(); unsigned *chk = malloc(bytes); CK(cuMemcpyDtoH(hp, d[i], bytes), "dtoh"); double t2 = now(); free(chk);
        printf("P2P dev%d pinned HtoD %.0f MB/s DtoH %.0f MB/s\n", i, bytes / 1e6 / (t1 - t0), bytes / 1e6 / (t2 - t1));
    }
    for (int j = 1; j < n; j++) {
        CK(cuCtxSetCurrent(c[0]), "set0"); CK(cuMemcpyHtoD(d[0], hp, bytes), "seed");
        CK(cuCtxSetCurrent(c[j]), "setj"); unsigned zero = 0; (void)zero;
        double best = 0;
        for (int r = 0; r < 3; r++) { double t0 = now(); CK(cuMemcpyPeer(d[j], c[j], d[0], c[0], bytes), "peer"); CK(cuCtxSynchronize(), "sync"); double bw = bytes / 1e6 / (now() - t0); if (bw > best) best = bw; }
        unsigned *back = malloc(bytes); CK(cuMemcpyDtoH(back, d[j], bytes), "dtoh-back"); size_t bad = 0;
        for (size_t k = 0; k < bytes / 4; k++) if (back[k] != (unsigned)(k * 2654435761u)) bad++;
        free(back); printf("P2P peer copy dev0->dev%d %.0f MB/s mismatches=%zu\n", j, best, bad);
    }
    printf("P2P DONE\n"); return 0;
}
