#!/bin/bash
# After abbusy.sh: sampler off vs on with the 30k-token prefill test (NT=2: fresh + read30k), 1 rep each.
cd /data/inkling2/m10-4x
until grep -q "ABBUSY DONE" abbusy.log; do sleep 20; done
P=/sys/module/nvidia_rs/parameters/gm107_busy_us
E="-e INK2_DRAFTER=dspark -e INK2_SPLIT_BLOCKS=10 -e INK2_GRAF=1 -e INK2_GRAF_WIN=1 -e INK2_T1TTS=4 -e INK2_DS_SPLIT=1"
wr() { while docker ps --format "{{.Names}}" | grep -q ink2-m10-test; do sleep 3; done; docker rm ink2-m10-test >/dev/null 2>&1; true; }
for x in "p30off 0" "p30on 2000"; do
  set -- $x
  echo $2 | sudo -n tee $P >/dev/null
  wr; NT=2 REPS=1 ENGBIN=ink2_v4x timeout 2400 ./ab.sh ab-$1 "$1|$E" >/dev/null 2>&1
  echo "$1 busy_us=$2"; grep "$1-r" ab-$1-summary.txt
done
echo 2000 | sudo -n tee $P >/dev/null
echo AB30K DONE
