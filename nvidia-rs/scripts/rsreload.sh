#!/bin/bash
# Reload nvidia_rs on the 4 M10 dies without touching the stock driver. MODPARAMS passes through.
cd /data/nvdriver-m10/nvdriver
systemctl stop nvidia-persistenced 2>/dev/null  # holds stock dies open: unbind hangs and leaks (2026-12-06)
for d in 03 04 05 06; do B=0000:$d:00.0; [ -e /sys/bus/pci/devices/$B/driver ] && echo $B > /sys/bus/pci/devices/$B/driver/unbind; done
for t in 1 2 3 4 5 6; do grep -q "^nvidia_rs " /proc/modules || break; rmmod nvidia_rs 2>/dev/null && break; sleep 5; done
grep -q "^nvidia_rs " /proc/modules && { echo "RELOAD rmmod failed"; exit 1; }
env MODPARAMS="${MODPARAMS:-gm107_mclk=1}" bash tools/host/load-host.sh 03 04 05 06 2>&1 | grep -q INSMOD_OK || { echo "RELOAD load failed"; exit 1; }
systemctl stop nvidia-cdi-refresh.service nvidia-cdi-refresh.path nvidia-gpu-exporter 2>/dev/null
for d in 03 04 05 06; do echo "RELOAD $d driver=$(basename $(readlink /sys/bus/pci/devices/0000:$d:00.0/driver))"; done
