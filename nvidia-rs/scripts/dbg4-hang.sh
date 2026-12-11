#!/bin/sh
# Guest: run cuprobe under nvrec; while it waits on the GPU, dump PFIFO/PBDMA/GR/FECS state.
L=$1
rm -f /repo/target/rustrec-$L.log
NVREC_OUT=/repo/target/rustrec-$L.log LD_PRELOAD=/repo/target/nv178/bin/nvrec.so timeout 60 cuprobe > /repo/target/cuprobe-$L.txt 2>&1 &
P=$!
i=0; while [ $i -lt 25 ]; do i=$((i+1)); read -t 1 x < /dev/zero 2>/dev/null || true; usleep 1000000 2>/dev/null || busybox sleep 1 2>/dev/null || sleep 1; done
R="2100 2140 2254 2270 2274 2284 228c 2294 229c 22a4 252c 254c 256c 259c 2a00 2a30 2640 2648 2650 2658 2660 2668 2670 2678 2680 2688"
for b in 40000 42000 44000; do for o in 0 4 8 c 10 14 18 40 44 48 4c 50 54 58 5c 80 84 a4 ac b0 b4 bc c0 100 108 10c 120 13c 148 14c; do R="$R $(printf %x $((0x$b + 0x$o)))"; done; done
for c in 0 1 2 3 4 5 6 7 8 9 a b c d e f; do R="$R $(printf %x $((0x800000 + 8*0x$c))) $(printf %x $((0x800004 + 8*0x$c)))"; done
R="$R 400100 400108 400700 400704 400708 40060c 409100 409104 409800 409804 409808 40980c 409b00 409b04 409c18 409400 409404 41a100 41a104 502100 409a00 409a04"
/repo/target/nv178/bin/bar0rd 0000:01:00.0 $R > /repo/target/hang-$L.txt 2>&1
wait $P; echo "cuprobe rc=$?"
cat /repo/target/cuprobe-$L.txt
dmesg > /repo/target/guest-dmesg-$L.txt
