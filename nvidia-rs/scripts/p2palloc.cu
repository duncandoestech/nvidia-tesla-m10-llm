// p2palloc: with peer access on between all dies, allocate CHUNK-MiB buffers on every die until failure.
#include <cstdio>
#include <cstdlib>
int main(int argc, char** argv) {
    size_t chunk = (size_t) (argc > 1 ? atoi(argv[1]) : 64) << 20; int peer = getenv("NOPEER") ? 0 : 1;
    int n = 0; cudaGetDeviceCount(&n);
    if (peer) for (int i = 0; i < n; i++) { cudaSetDevice(i); for (int j = 0; j < n; j++) if (i != j) { cudaError_t e = cudaDeviceEnablePeerAccess(j, 0); if (e) { printf("PA enable %d->%d %s\n", i, j, cudaGetErrorString(e)); return 1; } } }
    printf("PA peer=%d chunk=%zu MiB\n", peer, chunk >> 20);
    for (int k = 0; k < 200; k++) for (int i = 0; i < n; i++) {
        cudaSetDevice(i); void* p; cudaError_t e = cudaMalloc(&p, chunk);
        if (e) { size_t f = 0, t = 0; cudaMemGetInfo(&f, &t); printf("PA FAIL dev %d after %d chunks (%zu MiB) free=%zu MiB err=%s\n", i, k, (k * chunk) >> 20, f >> 20, cudaGetErrorString(e)); return 0; }
    }
    printf("PA all 200 rounds ok\n"); return 0;
}
