#!/bin/bash
P=/data/nvdriver-m10/nvdriver/target/ctr/clkprobe
nvidia-smi -i 0 -pm 1 >/dev/null
for g in 928 1006 1084 1163 1202 1241 1280 1306; do
  nvidia-smi -i 0 -ac 2600,$g >/dev/null 2>&1 || { echo "ac $g refused"; continue; }
  ( end=$((SECONDS+20)); while [ $SECONDS -lt $end ]; do CUDA_VISIBLE_DEVICES=0 $P > /tmp/clk.$g 2>&1; done ) &
  L=$!; sleep 6
  pmax=0; for i in 1 2 3 4 5 6 7 8; do p=$(nvidia-smi -i 0 --query-gpu=power.draw --format=csv,noheader,nounits); pmax=$(python3 -c "print(max($pmax,$p))"); sleep 0.5; done
  q=$(nvidia-smi -i 0 --query-gpu=clocks.sm,temperature.gpu,clocks_event_reasons.active --format=csv,noheader)
  regs=$(python3 /data/nvdriver-m10/rd.py 0000:03:00.0 137000 137004 13701c 137100 20340 20344)
  wait $L
  eff=$(grep -o "effective SM clock [0-9]* MHz" /tmp/clk.$g | grep -o "[0-9]* MHz")
  echo "ac $g | smi $q | maxW $pmax | eff $eff | $regs"
done
nvidia-smi -i 0 -rac >/dev/null; nvidia-smi -i 0 -pm 0 >/dev/null
echo VFCAP DONE
