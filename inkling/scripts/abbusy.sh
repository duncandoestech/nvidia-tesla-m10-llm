#!/bin/bash
# Sampler A/B on Inkling: off, on, off, on (one ab.sh run each), ms/step via mps.py.
cd /data/inkling2/m10-4x
P=/sys/module/nvidia_rs/parameters/gm107_busy_us
E="-e INK2_DRAFTER=dspark -e INK2_SPLIT_BLOCKS=10 -e INK2_GRAF=1 -e INK2_GRAF_WIN=1 -e INK2_T1TTS=4 -e INK2_DS_SPLIT=1"
wr() { while docker ps --format "{{.Names}}" | grep -q ink2-m10-test; do sleep 3; done; docker rm ink2-m10-test >/dev/null 2>&1; true; }
for x in "boff1 0" "bon1 2000" "boff2 0" "bon2 2000"; do
  set -- $x
  echo $2 | sudo -n tee $P >/dev/null
  wr; ENGBIN=ink2_v4x timeout 1500 ./ab.sh ab-$1 "$1|$E" >/dev/null 2>&1
  echo "$1 busy_us=$(cat $P) $(grep -h "$1-r" ab-$1-summary.txt 2>/dev/null | tr '\n' ' ')"
done
echo 2000 | sudo -n tee $P >/dev/null
python3 mps.py boff1 bon1 boff2 bon2
echo ABBUSY DONE
