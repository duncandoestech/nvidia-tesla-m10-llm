// 4-die transfer rates into P2P inboxes (first allocation, push only). All dies send at the same time unless noted.
#include <cuda.h>
#include <cuda_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <chrono>
#include <algorithm>
#define CK(x) do { cudaError_t e = (x); if (e) { printf("FAIL %s: %s\n", #x, cudaGetErrorString(e)); exit(1); } } while (0)
#define CU(x) do { CUresult e = (x); if (e) { const char*s=0; cuGetErrorString(e,&s); printf("FAIL %s: %s\n", #x, s); exit(1); } } while (0)
static double now(){ return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
// writes the 16-byte vectors i of n whose run belongs to q, run = vectors per owner run; run 0: all to q
__global__ void push(int4 *dst, const int4 *src, int n, int run, int q) { for (int i = blockIdx.x*blockDim.x+threadIdx.x; i < n; i += gridDim.x*blockDim.x) { if (!run || (i/run)%4 == q) dst[i] = src[i]; } }
// all three peers from one kernel, as ar4 stage 0 does
__global__ void push3(int4 *d0, int4 *d1, int4 *d2, int4 *d3, const int4 *src, int n, int run, int rank) { int4 *d[4] = {d0,d1,d2,d3}; for (int i = blockIdx.x*blockDim.x+threadIdx.x; i < n; i += gridDim.x*blockDim.x) { const int q = (i/run)%4; if (q != rank) d[q][i] = src[i]; } }
__global__ void check(const int4 *p, const int4 *s, int n, int *bad) { int b = 0; for (int i = blockIdx.x*blockDim.x+threadIdx.x; i < n; i += gridDim.x*blockDim.x) b += p[i].x != s[i].x || p[i].w != s[i].w; if (b) atomicAdd(bad, b); }
__global__ void fill(int *p, int n, int seed) { for (int i = blockIdx.x*blockDim.x+threadIdx.x; i < n; i += gridDim.x*blockDim.x) p[i] = seed + i*7; }
int main(int argc, char **argv) {
    const bool ce = argc > 1; const size_t A = 8<<20, N = 4*A; char *box[4]; int4 *src[4]; int *bad[4]; size_t f, t;
    for (int i = 0; i < 4; ++i) { CK(cudaSetDevice(i)); CK(cudaMemGetInfo(&f, &t)); }
    for (int i = 0; i < 4; ++i) { CK(cudaSetDevice(i));
        CUmemAllocationProp p = {}; p.type = CU_MEM_ALLOCATION_TYPE_PINNED; p.location.type = CU_MEM_LOCATION_TYPE_DEVICE; p.location.id = i;
        CUmemGenericAllocationHandle h; CUdeviceptr a; CU(cuMemAddressReserve(&a, N, 0, 0, 0)); CU(cuMemCreate(&h, N, &p, 0)); CU(cuMemMap(a, N, 0, h, 0));
        CUmemAccessDesc d[4] = {}; for (int k = 0; k < 4; ++k) { d[k].location.type = CU_MEM_LOCATION_TYPE_DEVICE; d[k].location.id = k; d[k].flags = CU_MEM_ACCESS_FLAGS_PROT_READWRITE; }
        CU(cuMemSetAccess(a, N, d, 4)); CU(cuMemRelease(h)); box[i] = (char*)a; }
    for (int i = 0; i < 4; ++i) { CK(cudaSetDevice(i)); CK(cudaMemset(box[i], 0, N)); CK(cudaMalloc(&src[i], A)); CK(cudaMalloc(&bad[i], 4)); fill<<<32,256>>>((int*)src[i], A/4, i*1000003); CK(cudaDeviceSynchronize()); }
    const int n = A/16, R = 6;
    auto run = [&](const char *name, int ndev, double bytes_per_dev, auto go) {
        for (int i = 0; i < ndev; ++i) { CK(cudaSetDevice(i)); go(i); CK(cudaDeviceSynchronize()); }
        double t0 = now(); for (int r = 0; r < R; ++r) for (int i = 0; i < ndev; ++i) { CK(cudaSetDevice(i)); go(i); }
        for (int i = 0; i < ndev; ++i) { CK(cudaSetDevice(i)); CK(cudaDeviceSynchronize()); }
        double dt = now() - t0; printf("%-46s per die %5.2f GB/s, total %6.2f GB/s\n", name, R*bytes_per_dev/dt/1e9, R*bytes_per_dev*ndev/dt/1e9); fflush(stdout); };
    auto verify = [&](const char *name) { int tot = 0; for (int i = 0; i < 4; ++i) { int o = (i+1)%4, b = -1; CK(cudaSetDevice(o)); CK(cudaMemset(bad[o],0,4)); // copy of i's source through the host
            static char *h = 0; if (!h) CK(cudaMallocHost(&h, A)); CK(cudaSetDevice(i)); CK(cudaMemcpy(h, src[i], A, cudaMemcpyDeviceToHost)); CK(cudaSetDevice(o)); int4 *tmp; CK(cudaMalloc(&tmp, A)); CK(cudaMemcpy(tmp, h, A, cudaMemcpyHostToDevice));
            check<<<32,256>>>((int4*)(box[o]+i*A), tmp, n, bad[o]); CK(cudaMemcpy(&b, bad[o], 4, cudaMemcpyDeviceToHost)); CK(cudaFree(tmp)); tot += b; } printf("  check after %s: bad %d\n", name, tot); };
    auto slot = [&](int i, int o) { return (int4*)(box[o] + i*A); };
    if (!ce) {
        run("kernel, one pair, 32 blocks", 1, A, [&](int i){ push<<<32,256>>>(slot(i,(i+1)%4), src[i], n, 0, 0); });
        run("kernel, ring, 8 blocks",  4, A, [&](int i){ push<<<8,256>>>(slot(i,(i+1)%4), src[i], n, 0, 0); });
        run("kernel, ring, 32 blocks", 4, A, [&](int i){ push<<<32,256>>>(slot(i,(i+1)%4), src[i], n, 0, 0); }); verify("ring");
        for (int rn : {1, 8, 64, 512, 4096}) for (int b : {8, 40}) { char s[64]; snprintf(s, 64, "kernel, scatter, runs %d B, %d blocks", rn*16, b);
            run(s, 4, A*0.75, [&](int i){ push3<<<b,256>>>(slot(i,0), slot(i,1), slot(i,2), slot(i,3), src[i], n, rn, i); }); }
    } else {
        cudaStream_t st[4][3]; for (int i = 0; i < 4; ++i) { CK(cudaSetDevice(i)); for (int k = 0; k < 3; ++k) CK(cudaStreamCreate(&st[i][k])); }
        run("copy engine, one pair", 1, A, [&](int i){ CU(cuMemcpyDtoDAsync((CUdeviceptr)slot(i,(i+1)%4), (CUdeviceptr)src[i], A, st[i][0])); }); 
        run("copy engine, ring", 4, A, [&](int i){ CU(cuMemcpyDtoDAsync((CUdeviceptr)slot(i,(i+1)%4), (CUdeviceptr)src[i], A, st[i][0])); }); verify("ring");
        run("copy engine, scatter quarters, 1 stream", 4, A*0.75, [&](int i){ for (int k = 1; k < 4; ++k) { int o = (i+k)%4; CU(cuMemcpyDtoDAsync((CUdeviceptr)slot(i,o)+o*A/4, (CUdeviceptr)src[i]+o*A/4, A/4, st[i][0])); } });
        run("copy engine, scatter quarters, 3 streams", 4, A*0.75, [&](int i){ for (int k = 1; k < 4; ++k) { int o = (i+k)%4; CU(cuMemcpyDtoDAsync((CUdeviceptr)slot(i,o)+o*A/4, (CUdeviceptr)src[i]+o*A/4, A/4, st[i][k-1])); } });
    }
    printf("DONE\n");
}
