#!/bin/bash
# Run target/${MULTI_SCRIPT:-multi-run.sh} in ONE VFIO guest with several M10 dies (warm-stock). Usage: LABEL DIE [DIE...]
set -u
D=/data/nvdriver-m10; L=$1; shift
# A hung guest from a timed-out run can outlive the runner and keep the VFIO groups busy.
for i in $(seq 1 60); do pgrep -x qemu-system-x86 >/dev/null || break; sleep 2; done
pgrep -x qemu-system-x86 >/dev/null && { echo QEMU-STILL-RUNNING > $D/hw-$L.done; exit 1; }
BDFARGS=""; for d in "$@"; do BDFARGS="$BDFARGS --bdf 0000:$d:00.0"; done
cd $D/nvdriver
rm -f $D/hw-$L-guest.log
make modules -j12 > $D/hw-$L-make.log 2>&1 || { echo MAKE-FAIL > $D/hw-$L.done; exit 1; }
sudo systemctl stop nvidia-persistenced
# Retry when stock oopses during the warm-up (guest prints NV_RS_VFIO_WARM_HUNG and powers off).
for attempt in 1 2 3; do
GUEST_WARM_STOCK=1 GUEST_LD_LIBRARY_PATH=/repo/target/nv178/lib:/usr/lib64 \
  timeout $(( ${VM_TIMEOUT:-1200} + 300 )) python3 tools/vm/run_vfio_guest_m10.py $BDFARGS --modparams "${MODPARAMS:-}" --driver ${DRIVER:-rust} --timeout ${VM_TIMEOUT:-1200} \
  --cmd "PATH=/repo/target/nv178/bin:\$PATH sh /repo/target/${MULTI_SCRIPT:-multi-run.sh} $L $# ${DEV_A:-1} ${DEV_B:-0}" >> $D/hw-$L-guest.log 2>&1
echo "guest rc=$? attempt=$attempt" >> $D/hw-$L-guest.log
R=$(ls -t reports/vfio-guest-*-rust.log | head -1)
grep -aq NV_RS_VFIO_WARM_HUNG "$R" || break
cp "$R" $D/hw-$L-warmhung-$attempt.log; echo "WARM_HUNG attempt $attempt, retrying" >> $D/hw-$L-guest.log
done
sudo systemctl start nvidia-persistenced
echo DONE > $D/hw-$L.done
