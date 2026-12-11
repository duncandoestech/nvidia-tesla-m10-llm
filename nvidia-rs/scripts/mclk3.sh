#!/bin/bash
# 3 reload cycles of nvidia_rs gm107_mclk=1 on 4 dies; per die: notes 0e0f/0e13/0e14 and dtod GB/s
cd /data/nvdriver-m10/nvdriver
for c in 1 2 3; do
  /data/inkling2/m10-4x/to-stock.sh > /tmp/ts.log 2>&1 || { echo "cycle $c to-stock FAIL"; tail -3 /tmp/ts.log; exit 1; }
  systemctl stop nvidia-gpu-exporter
  T=$(date "+%Y-%m-%d %H:%M:%S")
  env MODPARAMS="gm107_mclk=1" bash tools/host/load-host.sh 03 04 05 06 2>&1 | grep -q INSMOD_OK || { echo "cycle $c load FAIL"; exit 1; }
  systemctl stop nvidia-cdi-refresh.service nvidia-cdi-refresh.path 2>/dev/null
  for i in 0 1 2 3; do
    (sleep 60; docker kill clk$i >/dev/null 2>&1) &
    bw=$(bash tools/host/nvrs-docker.sh --rm --name clk$i -v $PWD/target/ctr:/p:ro -e CUDA_VISIBLE_DEVICES=$i -- localhost/ink2-p100:0bf52fd /p/clkprobe 2>&1 | grep -o "dtod copy [0-9.]* GB/s")
    d=$(printf "%02d" $((i+3)))
    n=$(journalctl -k --since "$T" --no-pager -o cat | grep "0000:$d:00.0: bringup note 47470e\(0f\|13\|14\)" | sed "s/.*note 47470//" | tr "\n" " ")
    echo "cycle $c die $d: $bw | $n"
  done
done
echo MCLK3 DONE
