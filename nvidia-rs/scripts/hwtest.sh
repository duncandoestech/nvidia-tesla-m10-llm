#!/bin/bash
# Build gm107-fifo-test, run cuprobe in a VFIO guest on die 06:00.0 (warm-stock), restore die.
set -u
D=/data/nvdriver-m10; BDF=0000:06:00.0; L=$1
cd $D/nvdriver
export PATH=$HOME/.cargo/bin:$PATH
{ cargo fmt --all -- --check && cargo clippy --workspace --all-targets -- -D warnings && cargo test --workspace --lib; } > $D/hw-$L-check.log 2>&1 || { echo CHECK-FAIL > $D/hw-$L.done; exit 1; }
make modules -j12 > $D/hw-$L-make.log 2>&1 || { echo MAKE-FAIL > $D/hw-$L.done; exit 1; }
sudo systemctl stop nvidia-persistenced
GUEST_WARM_STOCK=1 GUEST_LD_LIBRARY_PATH=/repo/target/nv178/lib:/usr/lib64 \
  timeout 900 python3 tools/vm/run_vfio_guest_m10.py --bdf $BDF --driver rust --timeout 300 \
  --cmd "PATH=/repo/target/nv178/bin:\$PATH sh /repo/target/dbg3-rec.sh $L" > $D/hw-$L-guest.log 2>&1
echo "guest rc=$?" >> $D/hw-$L-guest.log
# Restore the die to the stock driver.
drv=$(basename "$(readlink /sys/bus/pci/devices/$BDF/driver 2>/dev/null)" 2>/dev/null)
echo "driver after test: $drv" >> $D/hw-$L-guest.log
echo | sudo tee /sys/bus/pci/devices/$BDF/driver_override >/dev/null
[ -n "$drv" ] && [ "$drv" != nvidia ] && echo $BDF | sudo tee /sys/bus/pci/drivers/$drv/unbind >/dev/null
[ "$drv" != nvidia ] && timeout 60 sh -c "echo $BDF | sudo tee /sys/bus/pci/drivers/nvidia/bind >/dev/null"
sudo systemctl start nvidia-persistenced
sleep 3
{ nvidia-smi --query-gpu=pci.bus_id,memory.used --format=csv,noheader; curl -s -o /dev/null -w "vision-grader %{http_code}\n" http://127.0.0.1:8097/health; } >> $D/hw-$L-guest.log 2>&1
echo DONE > $D/hw-$L.done
