// allocprobe: cuMemGetInfo + largest single cuMemAlloc (MiB steps), prints "ALLOC ..." lines.
#include <dlfcn.h>
#include <stdio.h>
typedef int CUresult; typedef int CUdevice; typedef void *CUcontext; typedef unsigned long long CUdeviceptr;
int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    void *h = dlopen("libcuda.so.1", RTLD_NOW); if (!h) { printf("ALLOC FAIL dlopen\n"); return 1; }
    CUresult (*init)(unsigned) = dlsym(h, "cuInit"); CUresult (*dget)(CUdevice *, int) = dlsym(h, "cuDeviceGet");
    CUresult (*cc)(CUcontext *, unsigned, CUdevice) = dlsym(h, "cuCtxCreate_v2");
    CUresult (*info)(size_t *, size_t *) = dlsym(h, "cuMemGetInfo_v2");
    CUresult (*tot)(size_t *, CUdevice) = dlsym(h, "cuDeviceTotalMem_v2");
    CUresult (*ma)(CUdeviceptr *, size_t) = dlsym(h, "cuMemAlloc_v2"); CUresult (*mf)(CUdeviceptr) = dlsym(h, "cuMemFree_v2");
    CUdevice d; CUcontext c; size_t fr = 0, to = 0, dt = 0;
    if (init(0) || dget(&d, 0) || cc(&c, 0, d)) { printf("ALLOC FAIL ctx\n"); return 1; }
    tot(&dt, d); info(&fr, &to);
    printf("ALLOC total_mem %zu MiB, meminfo free %zu MiB total %zu MiB\n", dt >> 20, fr >> 20, to >> 20);
    size_t sizes[] = {512, 1024, 2047, 2048, 2049, 3072, 4095, 4096, 4097, 5120, 5529, 6144, 7168};
    for (unsigned i = 0; i < sizeof sizes / sizeof *sizes; i++) {
        CUdeviceptr p; CUresult r = ma(&p, sizes[i] << 20);
        printf("ALLOC single %zu MiB rc=%d\n", sizes[i], r);
        if (!r) mf(p);
    }
    size_t got = 0; CUdeviceptr ps[64]; int n = 0;
    while (n < 64) { CUresult r = ma(&ps[n], 256u << 20); printf("ALLOC chunk %d rc=%d va=0x%llx\n", n, r, r ? 0ULL : ps[n]); if (r) break; got += 256; n++; }
    printf("ALLOC 256MiB chunks fit %zu MiB\n", got);
    return 0;
}
