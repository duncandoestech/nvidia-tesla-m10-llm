#!/bin/sh
# Guest: dump the FECS/GPCCS windows + GR/FIFO interrupt enables. $1 = label, $2 = "stock" or "rust".
L=$1
R=""
for base in 409000 41a000; do
  i=0; while [ $i -lt 1024 ]; do o=$((0x$base + 4*i)); r=$((o & 0xfff));
    if [ $r -lt 384 ] || [ $r -ge 512 ]; then R="$R $(printf %x $o)"; fi; i=$((i+1)); done
done
R="$R 2100 2140 2a00 2a30 2a04 25a0 2504 400100 40013c 400108 400118 40011c 400700 400500 404000 404490 405840 405844 406000 406108 408030 409c18 419e00 419e04 419e10 41ac94 0 200 260 2640 2648 2660"
if [ "$2" = stock ]; then
  python3 /repo/target/ctxhold.py 14 > /repo/target/ctxhold-$L.txt 2>&1 &
  P=$!; python3 -c "import time; time.sleep(7)"
  /repo/target/nv178/bin/bar0rd 0000:01:00.0 $R > /repo/target/regs-$L.txt 2>&1; wait $P
else
  NVREC_OUT=/repo/target/rustrec-$L.log LD_PRELOAD=/repo/target/nv178/bin/nvrec.so timeout 40 cuprobe > /repo/target/cuprobe-$L.txt 2>&1 &
  P=$!; python3 -c "import time; time.sleep(20)"
  /repo/target/nv178/bin/bar0rd 0000:01:00.0 $R > /repo/target/regs-$L.txt 2>&1; wait $P
fi
dmesg > /repo/target/guest-dmesg-$L.txt
