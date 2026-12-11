#!/bin/bash
# unload nvidia_rs, move the M10 windows below 1 TiB, warm with stock, load nvidia_rs again
set -u
cd /data/nvdriver-m10
systemctl stop nvidia-gpu-exporter
mark() { M="m10move-$1-$$"; echo "$M" > /dev/kmsg; }
since() { dmesg | sed -n "/$M/,\$p"; }
lsmod | grep -q "^nvidia_rs " && { rmmod nvidia_rs || { echo "ABORT rmmod nvidia_rs"; exit 1; }; }
for d in 03 04 05 06; do echo "$d driver=$(basename "$(readlink /sys/bus/pci/devices/0000:$d:00.0/driver)" 2>/dev/null)"; done
mark dry
timeout 60 insmod m10bar/m10bar.ko dry_run=1 && rmmod m10bar
since | grep m10bar:
since | grep -q "moving to" || { echo "ABORT dry run"; exit 1; }
mark move
timeout 60 insmod m10bar/m10bar.ko; echo "insmod rc=$?"; rmmod m10bar 2>/dev/null
since | grep -iE "m10bar|0000:0[0-6]" | head -20
for d in 03 04 05 06; do echo "$d: $(lspci -v -s $d:00.0 | grep -E "Memory at" | sed -E "s/.*Memory at ([0-9a-f]+) .*size=([0-9A-Z]+).*/\1(\2)/" | tr "\n" " ")"; done
since | grep -q "m10bar: done" || { echo "ABORT move"; exit 1; }
env MODPARAMS=gm107_mclk=1 timeout 900 bash nvdriver/tools/host/load-host.sh 03 04 05 06 2>&1 | grep -E "^HN|Tesla"
systemctl start nvidia-gpu-exporter
