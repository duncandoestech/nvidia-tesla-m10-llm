#!/bin/bash
# Host-native (no VM) bring-up of one M10 die under nvidia_rs:
# vfio-pci -> stock nvidia.ko (POST via nvidia-smi) -> unload stock -> insmod nvidia_rs.
# Usage: hostnative-load.sh DIE   (DIE = 03..06). Undo with hostnative-unload.sh.
set -u
DIE=$1; BDF=0000:$DIE:00.0; DEV=/sys/bus/pci/devices/$BDF
KO=/data/nvdriver-m10/nvdriver/kernel-open/nvidia_rs.ko
say() { echo "HN $*"; }
pgrep -x qemu-system-x86 >/dev/null && { say "ABORT qemu running"; exit 1; }
grep -q "^nvidia_rs " /proc/modules && { say "ABORT nvidia_rs already loaded"; exit 1; }
[ "$(modinfo -F vermagic $KO | cut -d" " -f1)" = "$(uname -r)" ] || { say "ABORT vermagic"; exit 1; }
drv=$(basename "$(readlink $DEV/driver)" 2>/dev/null); say "die $BDF driver=$drv"
# 1. hand the die to stock and let it POST
modprobe nvidia || { say "ABORT modprobe nvidia"; exit 1; }
[ "$drv" = vfio-pci ] && echo $BDF > /sys/bus/pci/drivers/vfio-pci/unbind
echo nvidia > $DEV/driver_override
echo $BDF > /sys/bus/pci/drivers/nvidia/bind || { say "ABORT stock bind"; exit 1; }
seen=$(nvidia-smi -L | tee /dev/stderr | grep -c "Tesla M10")
[ "$seen" = 1 ] || { say "ABORT stock saw $seen dies"; exit 1; }
nvidia-smi --query-gpu=pci.bus_id,pcie.link.gen.current,memory.total --format=csv,noheader
# 2. unload the whole stock stack (testhost has no other NVIDIA GPU on it)
systemctl stop nvidia-persistenced 2>/dev/null
for m in nvidia_drm nvidia_modeset nvidia_uvm nvidia; do
  grep -q "^$m " /proc/modules || continue
  i=0; until rmmod $m 2>/dev/null; do i=$((i+1)); [ $i -ge 20 ] && { say "ABORT rmmod $m"; exit 1; }; sleep 1; done
done
say "stock unloaded"
# 3. our driver
echo nvidia_rs > $DEV/driver_override
N0=$(dmesg | wc -l)
if insmod $KO pci_target=$BDF runtime_engines=1; then say "INSMOD_OK"; else say "INSMOD_FAIL"; dmesg | tail -n +$((N0 + 1)) | tail -40; exit 1; fi
sleep 2
ls -l /dev/nvidia-rs-* ; say "driver=$(basename "$(readlink $DEV/driver)")"
dmesg | tail -n +$((N0 + 1)) | grep -v "bringup note" | tail -25
