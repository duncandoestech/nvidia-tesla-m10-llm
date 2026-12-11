// p2pcount: peer access on (unless NOPEER), then many small allocations round-robin over the dies.
#include <cstdio>
#include <cstdlib>
int main(int argc, char** argv) {
    int n = 0; cudaGetDeviceCount(&n); int peer = getenv("NOPEER") ? 0 : 1; size_t b = 256 << 10; int total = argc > 1 ? atoi(argv[1]) : 4000;
    if (peer) for (int i = 0; i < n; i++) { cudaSetDevice(i); for (int j = 0; j < n; j++) if (i != j) cudaDeviceEnablePeerAccess(j, 0); }
    for (int k = 0; k < total; k++) { int i = k % n; cudaSetDevice(i); void* p; cudaError_t e = cudaMalloc(&p, b);
        if (e) { printf("PC peer=%d FAIL at allocation %d (dev %d) %s\n", peer, k, i, cudaGetErrorString(e)); return 0; } }
    printf("PC peer=%d all %d ok\n", peer, total); return 0;
}
