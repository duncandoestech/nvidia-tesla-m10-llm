#!/bin/sh
# Guest: run cuprobe under the nvrec ioctl recorder; $1 = label.
rm -f /repo/target/rustrec-$1.log
NVREC_OUT=/repo/target/rustrec-$1.log LD_PRELOAD=/repo/target/nv178/bin/nvrec.so timeout 120 cuprobe; echo "cuprobe rc=$?"
dmesg > /repo/target/guest-dmesg-$1.txt
