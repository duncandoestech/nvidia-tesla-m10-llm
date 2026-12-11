// peerpush: die-to-die P2P check that cannot hang a copy engine. Nothing reads another die's memory: the sender's SMs store
// into the receiver's buffer, the receiver compares its own memory. Every wait is bounded (host: 15 s per sync, device: clock64).
// Prints "PP ..." lines; "PP HANG" and exit 3 if a sync never returns (no cleanup then). Pattern after Megla's cuda_peer.hpp.
#include <cuda_runtime.h>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <unistd.h>
#include <algorithm>
#define CK(x) do { cudaError_t e = (x); if (e != cudaSuccess) { printf("PP FAIL %s:%d %s\n", __FILE__, __LINE__, cudaGetErrorString(e)); fflush(stdout); _exit(2); } } while (0)
__global__ void k_fill(unsigned* p, size_t n, unsigned seed) {
    for (size_t e = blockIdx.x * (size_t) blockDim.x + threadIdx.x; e < n; e += (size_t) gridDim.x * blockDim.x) p[e] = seed ^ (unsigned) (e * 2654435761u);
}
__global__ void k_cmp(const unsigned* p, size_t n, unsigned seed, unsigned* bad) {
    unsigned b = 0;
    for (size_t e = blockIdx.x * (size_t) blockDim.x + threadIdx.x; e < n; e += (size_t) gridDim.x * blockDim.x) b += p[e] != (seed ^ (unsigned) (e * 2654435761u));
    if (b) atomicAdd(bad, b);
}
__global__ void k_ping(volatile unsigned* mine, volatile unsigned* theirs, int trips, int first, unsigned* res) {
    if (threadIdx.x) return;
    const long long limit = 4000000000LL;  // ~4.3 s at 936 MHz
    long long worst = 0;
    for (int i = 1; i <= trips; ++i) {
        if (first) { *theirs = i; __threadfence_system(); }
        long long t0 = clock64();
        while (*mine < (unsigned) i) if (clock64() - t0 > limit) { res[0] = i; return; }
        long long dt = clock64() - t0; if (dt > worst) worst = dt;
        if (!first) { *theirs = i; __threadfence_system(); }
    }
    res[0] = 0; res[1] = (unsigned) (worst / 1000);
}
static double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
static void sync_bounded(int dev, const char* what) {
    CK(cudaSetDevice(dev));
    double t0 = now();
    for (;;) {
        cudaError_t e = cudaStreamQuery(0);
        if (e == cudaSuccess) return;
        if (e != cudaErrorNotReady) { printf("PP FAIL dev%d %s: %s\n", dev, what, cudaGetErrorString(e)); fflush(stdout); _exit(2); }
        if (now() - t0 > 15) { printf("PP HANG dev%d %s\n", dev, what); fflush(stdout); _exit(3); }
        usleep(200);
    }
}
int main() {
    int n = 0; CK(cudaGetDeviceCount(&n)); printf("PP devices %d\n", n);
    const size_t W = (64u << 20) / 4;  // 64 MiB of words
    unsigned* buf[8]; unsigned* flag[8]; unsigned* bad[8];
    for (int d = 0; d < n; d++) {
        CK(cudaSetDevice(d)); CK(cudaMalloc(&buf[d], W * 4)); CK(cudaMalloc(&flag[d], 64)); CK(cudaMalloc(&bad[d], 64));
    }
    for (int a = 0; a < n; a++) for (int b = 0; b < n; b++) if (a != b) {
        int can = 0; CK(cudaDeviceCanAccessPeer(&can, a, b));
        CK(cudaSetDevice(a)); cudaError_t e = cudaDeviceEnablePeerAccess(b, 0);
        printf("PP %d->%d canAccess %d enable %s\n", a, b, can, cudaGetErrorString(e)); cudaGetLastError();
        if (!can || (e != cudaSuccess && e != cudaErrorPeerAccessAlreadyEnabled)) { printf("PP NO PEER ACCESS\n"); return 1; }
    }
    fflush(stdout);
    const char* only = getenv("PP_PAIRS");  // e.g. "01" = only 0->1 and 1->0
    for (int a = 0; a < n; a++) for (int b = 0; b < n; b++) {
        if (a == b) continue;
        if (only && !((only[0] - '0' == a && only[1] - '0' == b) || (only[0] - '0' == b && only[1] - '0' == a))) continue;
        unsigned seed = 0x9e3779b9u * (a * 8 + b + 1);
        CK(cudaSetDevice(b)); CK(cudaMemset(buf[b], 0, W * 4)); sync_bounded(b, "clear");
        CK(cudaSetDevice(a));
        size_t small = 1024;  // 4 KiB first
        k_fill<<<1, 256>>>(buf[b], small, seed); CK(cudaGetLastError()); sync_bounded(a, "push 4K");
        double t0 = now();
        for (int r = 0; r < 3; r++) { k_fill<<<40, 256>>>(buf[b], W, seed); CK(cudaGetLastError()); }
        sync_bounded(a, "push 64M x3");
        double gbs = 3.0 * W * 4 / 1e9 / (now() - t0);
        CK(cudaSetDevice(b)); CK(cudaMemset(bad[b], 0, 4)); k_cmp<<<40, 256>>>(buf[b], W, seed, bad[b]); CK(cudaGetLastError());
        sync_bounded(b, "compare"); unsigned nb = 0; CK(cudaMemcpy(&nb, bad[b], 4, cudaMemcpyDeviceToHost));
        printf("PP push %d->%d %.2f GB/s mismatches %u of %zu\n", a, b, gbs, nb, W); fflush(stdout);
    }
    for (int a = 0; a < n; a++) for (int b = a + 1; b < n; b++) {
        if (only && !((only[0] - '0' == a && only[1] - '0' == b))) continue;
        CK(cudaSetDevice(a)); CK(cudaMemset(flag[a], 0, 64)); sync_bounded(a, "fclr");
        CK(cudaSetDevice(b)); CK(cudaMemset(flag[b], 0, 64)); sync_bounded(b, "fclr");
        unsigned *ra, *rb; CK(cudaSetDevice(a)); CK(cudaMalloc(&ra, 8)); CK(cudaSetDevice(b)); CK(cudaMalloc(&rb, 8));
        CK(cudaSetDevice(b)); k_ping<<<1, 32>>>(flag[b], flag[a], 200, 0, rb);
        CK(cudaSetDevice(a)); k_ping<<<1, 32>>>(flag[a], flag[b], 200, 1, ra);
        sync_bounded(a, "ping a"); sync_bounded(b, "ping b");
        unsigned x[2], y[2]; CK(cudaSetDevice(a)); CK(cudaMemcpy(x, ra, 8, cudaMemcpyDeviceToHost)); CK(cudaSetDevice(b)); CK(cudaMemcpy(y, rb, 8, cudaMemcpyDeviceToHost));
        printf("PP ping %d<->%d %s (stuck at trip a=%u b=%u) worst wait %.1f us\n", a, b, x[0] || y[0] ? "FAIL" : "ok", x[0], y[0], std::max(x[1], y[1]) * 1000.0 / 936.0);
        fflush(stdout);
    }
    printf("PP DONE\n");
    return 0;
}
