// nvrec: LD_PRELOAD recorder for NVIDIA RM ioctls (type 'F'). Logs each escape with the
// top-level struct before/after and, for RM_CONTROL (0x2a) and RM_ALLOC (0x2b), the
// params buffer before/after. Output: $NVREC_OUT (default /tmp/nvrec.log).
// Build: gcc -O1 -shared -fPIC -o nvrec.so nvrec.c -ldl
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <pthread.h>

static int (*real_ioctl)(int, unsigned long, ...);
static FILE *out;
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static unsigned long seq;

static void hex(const char *tag, const void *p, size_t n) {
    const unsigned char *b = p;
    if (n > 1024) n = 1024;
    fprintf(out, "  %s[%zu]", tag, n);
    for (size_t i = 0; i < n; i++) fprintf(out, "%s%02x", (i % 4) ? "" : " ", b[i]);
    fputc('\n', out);
}

int ioctl(int fd, unsigned long req, ...) {
    va_list ap; va_start(ap, req); void *arg = va_arg(ap, void *); va_end(ap);
    if (!real_ioctl) real_ioctl = dlsym(RTLD_NEXT, "ioctl");
    if (arg && (req < 0x100 || (req >> 28) == 3)) {
        // UVM ioctls (plain numbers, UVM_INITIALIZE family 0x3000000x): log 96 bytes.
        unsigned char ub[96];
        memcpy(ub, arg, sizeof ub);
        int urc = real_ioctl(fd, req, arg);
        pthread_mutex_lock(&mu);
        if (!out) { const char *f = getenv("NVREC_OUT"); out = fopen(f ? f : "/tmp/nvrec.log", "a"); setvbuf(out, NULL, _IOLBF, 0); }
        fprintf(out, "#%lu fd=%d UVM cmd=0x%lx rc=%d\n", ++seq, fd, req, urc);
        hex("uin ", ub, sizeof ub);
        hex("uout", arg, sizeof ub);
        pthread_mutex_unlock(&mu);
        return urc;
    }
    if (((req >> 8) & 0xff) != 'F' || !arg) return real_ioctl(fd, req, arg);
    unsigned nr = req & 0xff, size = (req >> 16) & 0x3fff;
    unsigned char before[1024], pbefore[1024];
    void *params = NULL; size_t psize = 0;
    if (size > sizeof before) size = sizeof before;
    memcpy(before, arg, size);
    if (nr == 0x2a && size >= 0x20) {
        params = (void *)(uintptr_t)*(uint64_t *)((char *)arg + 16); psize = *(uint32_t *)((char *)arg + 24);
    } else if (nr == 0x2b && size >= 0x30) {
        params = (void *)(uintptr_t)*(uint64_t *)((char *)arg + 16); psize = *(uint32_t *)((char *)arg + 32);
    }
    if (nr == 0x2b && size >= 0x30 && psize == 0 && params && *(uint32_t *)((char *)arg + 12) == 0x40) psize = 0xc0;
    if (psize > sizeof pbefore) psize = sizeof pbefore;
    if (params && psize) memcpy(pbefore, params, psize);
    int rc = real_ioctl(fd, req, arg);
    pthread_mutex_lock(&mu);
    if (!out) { const char *f = getenv("NVREC_OUT"); out = fopen(f ? f : "/tmp/nvrec.log", "a"); setvbuf(out, NULL, _IOLBF, 0); }
    fprintf(out, "#%lu fd=%d esc=0x%02x size=0x%x rc=%d", ++seq, fd, nr, size, rc);
    if (nr == 0x2a && size >= 0x20)
        fprintf(out, " CTRL cmd=0x%08x hClient=0x%x hObj=0x%x psize=0x%zx status=0x%x\n",
                *(uint32_t *)((char *)arg + 8), *(uint32_t *)arg, *(uint32_t *)((char *)arg + 4), psize,
                *(uint32_t *)((char *)arg + 28));
    else if (nr == 0x2b && size >= 0x30)
        fprintf(out, " ALLOC class=0x%x parent=0x%x new=0x%x psize=0x%zx status=0x%x\n",
                *(uint32_t *)((char *)arg + 12), *(uint32_t *)((char *)arg + 4), *(uint32_t *)((char *)arg + 8),
                psize, *(uint32_t *)((char *)arg + 40));
    else fputc('\n', out);
    hex("in ", before, size);
    hex("out", arg, size);
    if (params && psize) { hex("pin ", pbefore, psize); hex("pout", params, psize); }
    pthread_mutex_unlock(&mu);
    return rc;
}
