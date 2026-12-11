#!/bin/bash
# Stock-driver mmiotrace of cuInit/cuCtxCreate on die 06:00.0, inside the VFIO guest. Restores the die.
set -u
D=/data/nvdriver-m10; BDF=0000:06:00.0; L=$1
cd $D/nvdriver
t=$(cat /proc/sys/kernel/tainted); dst=$(ps -eo stat,comm | grep -E '^D.*(nv_open_q|nvidia)')
echo "host taint=$t dstate=[$dst]" > $D/hw-$L-guest.log
[ -n "$dst" ] && { echo HEALTH-FAIL > $D/hw-$L.done; exit 1; }
sudo systemctl stop nvidia-persistenced
GUEST_LD_LIBRARY_PATH=/usr/lib64 \
  timeout 900 python3 tools/vm/run_vfio_guest_m10.py --bdf $BDF --driver stock --timeout 400 \
  --cmd "sh /repo/target/mmio-stock.sh $L" >> $D/hw-$L-guest.log 2>&1 </dev/null
echo "guest rc=$?" >> $D/hw-$L-guest.log
drv=$(basename "$(readlink /sys/bus/pci/devices/$BDF/driver 2>/dev/null)" 2>/dev/null)
echo "driver after test: $drv" >> $D/hw-$L-guest.log
echo | sudo tee /sys/bus/pci/devices/$BDF/driver_override >/dev/null
[ -n "$drv" ] && [ "$drv" != nvidia ] && echo $BDF | sudo tee /sys/bus/pci/drivers/$drv/unbind >/dev/null
[ "$drv" != nvidia ] && timeout 60 sh -c "echo $BDF | sudo tee /sys/bus/pci/drivers/nvidia/bind >/dev/null"
sudo systemctl start nvidia-persistenced
sleep 3
{ echo "host taint after=$(cat /proc/sys/kernel/tainted)"; nvidia-smi --query-gpu=pci.bus_id,memory.used --format=csv,noheader; curl -s -o /dev/null -w "vision-grader %{http_code}\n" http://127.0.0.1:8097/health; systemctl is-active nvidia-persistenced; } >> $D/hw-$L-guest.log 2>&1
echo DONE > $D/hw-$L.done
