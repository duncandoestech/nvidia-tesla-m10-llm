#!/bin/bash
# to-stock.sh: M10 dies 03-06 from nvidia_rs to the stock NVIDIA driver (host). Run as root, no container may hold the dies.
set -u
for d in 03 04 05 06; do
  B=0000:$d:00.0; D=/sys/bus/pci/devices/$B
  [ -e $D/driver ] && echo $B > $D/driver/unbind
  echo > $D/driver_override
done
grep -q "^nvidia_rs " /proc/modules && { rmmod nvidia_rs && echo "TS rmmod nvidia_rs ok" || { echo "TS rmmod nvidia_rs FAIL"; exit 1; }; }
modprobe nvidia && modprobe nvidia_uvm && echo "TS stock loaded"
for d in 03 04 05 06; do
  B=0000:$d:00.0; D=/sys/bus/pci/devices/$B
  [ -e $D/driver ] || echo $B > /sys/bus/pci/drivers/nvidia/bind 2>/dev/null
  echo "TS $B driver=$(basename $(readlink $D/driver) 2>/dev/null)"
done
nvidia-smi --query-gpu=pci.bus_id,name,memory.total,clocks.max.sm --format=csv,noheader
