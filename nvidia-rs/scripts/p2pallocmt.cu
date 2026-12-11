// p2pallocmt: peer access on, then one thread per die allocating mixed sizes at once.
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
#include <atomic>
std::atomic<int> fails{0};
int main() {
    int n = 0; cudaGetDeviceCount(&n); int peer = getenv("NOPEER") ? 0 : 1;
    if (peer) for (int i = 0; i < n; i++) { cudaSetDevice(i); for (int j = 0; j < n; j++) if (i != j) cudaDeviceEnablePeerAccess(j, 0); }
    std::vector<std::thread> t;
    for (int i = 0; i < n; i++) t.emplace_back([i]() {
        cudaSetDevice(i); size_t tot = 0;
        const size_t sz[] = {20u << 20, 2u << 20, 64u << 20, 1u << 20, 6u << 20};
        for (int k = 0; k < 400; k++) { void* p; size_t b = sz[k % 5]; cudaError_t e = cudaMalloc(&p, b);
            if (e) { size_t f = 0, tt = 0; cudaGetLastError(); cudaMemGetInfo(&f, &tt); printf("PM FAIL dev %d alloc %d (%zu MiB so far) free=%zu MiB err=%s\n", i, k, tot >> 20, f >> 20, cudaGetErrorString(e)); fails++; return; }
            tot += b; if (tot > (6000u << 20)) break; }
        printf("PM dev %d ok %zu MiB\n", i, tot >> 20); });
    for (auto& x : t) x.join();
    printf("PM peer=%d fails=%d\n", peer, fails.load()); return 0;
}
