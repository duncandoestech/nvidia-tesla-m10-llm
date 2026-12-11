// p2pv1: GM10x BAR1 peer access test. Small buffers allocated first (low VRAM, inside the 256 MiB
// BAR1 window). Prints "PV ..." lines and "PV DONE".
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <chrono>
#define CK(x) do { cudaError_t e = (x); if (e) { printf("PV FAIL %s:%d %s\n", __FILE__, __LINE__, cudaGetErrorString(e)); exit(1); } } while (0)
static double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
__global__ void fill(unsigned *p, size_t n, unsigned tag) { for (size_t i = blockIdx.x * blockDim.x + threadIdx.x; i < n; i += gridDim.x * blockDim.x) p[i] = tag ^ (unsigned)i; }
__global__ void copyk(unsigned *dst, const unsigned *src, size_t n) { for (size_t i = blockIdx.x * blockDim.x + threadIdx.x; i < n; i += gridDim.x * blockDim.x) dst[i] = src[i]; }
// ping-pong: side 0 writes seq into peer flag, waits for echo in its own flag
__global__ void ping(volatile unsigned *mine, volatile unsigned *peer, int iters, int side) {
    for (int i = 1; i <= iters; i++) {
        if (side == 0) { peer[0] = i; while (mine[0] != (unsigned)i) {} }
        else { while (mine[0] != (unsigned)i) {} peer[0] = i; }
    }
}
static size_t check(int dev, unsigned *d, size_t n, unsigned tag) {
    std::vector<unsigned> h(n); CK(cudaSetDevice(dev)); CK(cudaMemcpy(h.data(), d, n * 4, cudaMemcpyDeviceToHost));
    size_t bad = 0; for (size_t i = 0; i < n; i++) if (h[i] != (tag ^ (unsigned)i)) bad++; return bad;
}
int main() {
    const size_t N = (16u << 20) / 4;  // 16 MiB per buffer
    int n = 0; CK(cudaGetDeviceCount(&n)); printf("PV devices %d\n", n);
    std::vector<unsigned *> a(n), b(n), f(n);
    for (int i = 0; i < n; i++) { CK(cudaSetDevice(i)); CK(cudaMalloc(&a[i], N * 4)); CK(cudaMalloc(&b[i], N * 4)); CK(cudaMalloc(&f[i], 4096)); CK(cudaMemset(f[i], 0, 4096)); }
    for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) if (i != j) {
        int ok = 0; CK(cudaDeviceCanAccessPeer(&ok, i, j)); CK(cudaSetDevice(i));
        cudaError_t e = cudaDeviceEnablePeerAccess(j, 0); printf("PV enable %d->%d can=%d rc=%d\n", i, j, ok, (int)e); if (e) return 1;
    }
    for (int i = 0; i < n; i++) { CK(cudaSetDevice(i)); fill<<<20, 256>>>(a[i], N, 0x1000u * (i + 1)); CK(cudaDeviceSynchronize()); }
    // 1) copy engine 4 KiB then 16 MiB, every pair, verified
    for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) if (i != j) {
        CK(cudaSetDevice(j)); CK(cudaMemset(b[j], 0, N * 4)); CK(cudaDeviceSynchronize());
        CK(cudaMemcpyPeer(b[j], j, a[i], i, 4096)); CK(cudaDeviceSynchronize());
        size_t bad4 = 0; { std::vector<unsigned> h(1024); CK(cudaMemcpy(h.data(), b[j], 4096, cudaMemcpyDeviceToHost)); for (int k = 0; k < 1024; k++) if (h[k] != ((0x1000u * (i + 1)) ^ (unsigned)k)) bad4++; }
        double best = 0; for (int r = 0; r < 3; r++) { double t = now(); CK(cudaMemcpyPeer(b[j], j, a[i], i, N * 4)); CK(cudaSetDevice(j)); CK(cudaDeviceSynchronize()); double bw = N * 4 / 1e6 / (now() - t); if (bw > best) best = bw; }
        printf("PV ce %d->%d 4KiB bad=%zu 16MiB %.0f MB/s bad=%zu\n", i, j, bad4, best, check(j, b[j], N, 0x1000u * (i + 1)));
    }
    // 2) kernel on i writes into j's memory; 3) kernel on j reads i's memory
    for (int i = 0; i < n; i++) { int j = (i + 1) % n;
        CK(cudaSetDevice(j)); CK(cudaMemset(b[j], 0, N * 4)); CK(cudaDeviceSynchronize());
        CK(cudaSetDevice(i)); double t = now(); fill<<<20, 256>>>(b[j], N, 0xabc00000u + i); CK(cudaDeviceSynchronize()); double tw = now() - t;
        size_t badw = check(j, b[j], N, 0xabc00000u + i);
        CK(cudaSetDevice(j)); CK(cudaMemset(b[j], 0, N * 4)); t = now(); copyk<<<20, 256>>>(b[j], a[i], N); CK(cudaDeviceSynchronize()); double tr = now() - t;
        size_t badr = check(j, b[j], N, 0x1000u * (i + 1));
        printf("PV kernel write %d->%d %.0f MB/s bad=%zu | kernel read %d<-%d %.0f MB/s bad=%zu\n", i, j, N * 4 / 1e6 / tw, badw, j, i, N * 4 / 1e6 / tr, badr);
    }
    // 4) ping-pong latency 0<->1 through each other's memory
    { const int it = 20000; cudaStream_t s0, s1; CK(cudaSetDevice(0)); CK(cudaStreamCreate(&s0)); CK(cudaSetDevice(1)); CK(cudaStreamCreate(&s1));
      CK(cudaSetDevice(1)); ping<<<1, 1, 0, s1>>>(f[1], f[0], it, 1);
      CK(cudaSetDevice(0)); double t = now(); ping<<<1, 1, 0, s0>>>(f[0], f[1], it, 0);
      CK(cudaStreamSynchronize(s0)); double dt = now() - t; CK(cudaSetDevice(1)); CK(cudaStreamSynchronize(s1));
      printf("PV ping-pong 0<->1 %d round trips: %.2f us each\n", it, dt / it * 1e6); }
    printf("PV DONE\n"); return 0;
}
