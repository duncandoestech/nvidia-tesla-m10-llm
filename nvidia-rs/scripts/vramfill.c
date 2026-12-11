// vramfill: fill one device greedily (256 MiB .. 64 KiB chunks); per size: how many fit, the first failure code, and
// cuMemGetInfo's free before and after. Prints "VF ..." lines. Same dlopen style as allocprobe.c.
#include <dlfcn.h>
#include <stdio.h>
typedef int CUresult; typedef int CUdevice; typedef void *CUcontext; typedef unsigned long long CUdeviceptr;
int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    void *h = dlopen("libcuda.so.1", RTLD_NOW); if (!h) { printf("VF FAIL dlopen\n"); return 1; }
    CUresult (*init)(unsigned) = dlsym(h, "cuInit"); CUresult (*dget)(CUdevice *, int) = dlsym(h, "cuDeviceGet");
    CUresult (*cc)(CUcontext *, unsigned, CUdevice) = dlsym(h, "cuCtxCreate_v2");
    CUresult (*info)(size_t *, size_t *) = dlsym(h, "cuMemGetInfo_v2");
    CUresult (*ma)(CUdeviceptr *, size_t) = dlsym(h, "cuMemAlloc_v2");
    CUdevice d; CUcontext c; size_t fr = 0, to = 0;
    if (init(0) || dget(&d, 0) || cc(&c, 0, d)) { printf("VF FAIL ctx\n"); return 1; }
    info(&fr, &to);
    printf("VF start free %zu KiB total %zu KiB\n", fr >> 10, to >> 10);
    size_t kib[] = {262144, 65536, 16384, 4096, 1024, 256, 64};
    size_t got = 0;
    for (unsigned i = 0; i < sizeof kib / sizeof *kib; i++) {
        int n = 0; CUresult r = 0; CUdeviceptr p;
        while (n < 100000 && !(r = ma(&p, kib[i] << 10))) { n++; got += kib[i]; }
        info(&fr, &to);
        printf("VF size %zu KiB: %d fit, then rc=%d; allocated %zu KiB, meminfo free %zu KiB\n", kib[i], n, r, got, fr >> 10);
    }
    printf("VF DONE allocated %zu KiB, still reported free %zu KiB\n", got, fr >> 10);
    return 0;
}
