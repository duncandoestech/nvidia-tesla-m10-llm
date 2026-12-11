#!/bin/sh
# Guest: dump the GR channel's instance block (first 0x260 bytes). $1 label, $2 stock|rust.
L=$1; B=/repo/target/nv178/bin/bar0rd; D=0000:01:00.0
if [ "$2" = stock ]; then
  python3 /repo/target/ctxhold.py 14 > /repo/target/ctxhold-$L.txt 2>&1 & P=$!
  python3 -c "import time; time.sleep(7)"
  v=$($B $D 409b00 | awk '{print $4}')
else
  NVREC_OUT=/repo/target/rustrec-$L.log LD_PRELOAD=/repo/target/nv178/bin/nvrec.so timeout 40 cuprobe > /repo/target/cuprobe-$L.txt 2>&1 & P=$!
  python3 -c "import time; time.sleep(20)"
  v=$($B $D 800010 | awk '{print $4}')
fi
a=$(printf %x $(( (v & 0xfffffff) << 12 )))
echo "ptr=$v inst=0x$a" > /repo/target/inst-$L.txt
$B $D i$a:98 >> /repo/target/inst-$L.txt 2>&1
wait $P
