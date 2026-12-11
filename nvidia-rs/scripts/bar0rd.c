// bar0rd: read (and optionally write) 32-bit BAR0 registers through sysfs resource0.
// Usage: bar0rd <bdf> <reg>|w<reg>=<val>|i<vram_addr>:<words> ...   (all hex)
//   reg          read and print
//   wREG=VAL     write VAL to REG
//   iADDR:N      read N dwords of VRAM at ADDR through the PRAMIN window (0x1700 saved/restored)
// The guest needs iomem=relaxed when a driver owns the BAR.
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s bdf reg...\n", argv[0]); return 2; }
    char path[256];
    int rw = 0;
    for (int i = 2; i < argc; i++) if (argv[i][0] == 'w' || argv[i][0] == 'i') rw = 1;
    snprintf(path, sizeof path, "/sys/bus/pci/devices/%s/enable", argv[1]);
    int e = open(path, O_WRONLY); if (e >= 0) { if (write(e, "1", 1) < 0) {} close(e); }
    snprintf(path, sizeof path, "/sys/bus/pci/devices/%s/resource0", argv[1]);
    int fd = open(path, (rw ? O_RDWR : O_RDONLY) | O_SYNC);
    if (fd < 0) { perror(path); return 1; }
    size_t len = 16 << 20;
    volatile uint32_t *m = mmap(NULL, len, PROT_READ | (rw ? PROT_WRITE : 0), MAP_SHARED, fd, 0);
    if (m == MAP_FAILED) { perror("mmap"); return 1; }
    for (int i = 2; i < argc; i++) {
        char *a = argv[i];
        if (a[0] == 'w') {
            char *eq = strchr(a, '=');
            if (!eq) continue;
            unsigned long r = strtoul(a + 1, NULL, 16), v = strtoul(eq + 1, NULL, 16);
            m[r / 4] = (uint32_t)v;
            printf("WR  0x%06lx = 0x%08lx\n", r, v);
        } else if (a[0] == 'i') {
            char *c = strchr(a, ':');
            unsigned long long addr = strtoull(a + 1, NULL, 16);
            unsigned long n = c ? strtoul(c + 1, NULL, 16) : 1;
            uint32_t save = m[0x1700 / 4];
            m[0x1700 / 4] = (uint32_t)(addr >> 16);
            (void)m[0x1700 / 4];
            for (unsigned long k = 0; k < n; k++) {
                unsigned long long at = addr + 4 * k;
                if ((at >> 16) != (addr >> 16)) { m[0x1700 / 4] = (uint32_t)(at >> 16); (void)m[0x1700 / 4]; }
                printf("VRAM 0x%010llx = 0x%08x\n", at, m[(0x700000 + (at & 0xffff)) / 4]);
            }
            m[0x1700 / 4] = save;
        } else {
            unsigned long r = strtoul(a, NULL, 16);
            printf("REG 0x%06lx = 0x%08x\n", r, m[r / 4]);
        }
    }
    return 0;
}
