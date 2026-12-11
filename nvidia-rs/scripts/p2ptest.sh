#!/bin/bash
# ACS redirect off on the M10 switch ports, reload nvidia_rs with GM10x P2P reported, run p2pprobe (direct peer access).
cd /data/nvdriver-m10
for p in 02:08.0 02:09.0 02:10.0 02:11.0; do sudo -n setpci -s $p 0xf2a.w=0x0011; echo "ACS $p ctl=$(sudo -n setpci -s $p 0xf2a.w)"; done
N0=$(sudo -n dmesg | wc -l)
sudo -n env MODPARAMS="gm107_mclk=1 force_p2p=0x1011" bash rsreload.sh | tail -1
echo "force_p2p=$(printf 0x%x $(cat /sys/module/nvidia_rs/parameters/force_p2p))"
D=/data/nvdriver-m10/nvdriver/tools/host/nvrs-docker.sh
for mode in copy enable; do
  E=""; [ $mode = enable ] && E="-e P2P_ENABLE=1"
  echo "== p2pprobe $mode"
  timeout 180 $D --rm --name p2p-$mode --memory 4g --oom-score-adj 1000 $E -v /data/nvdriver-m10/nvdriver/target:/t:ro -- localhost/ink2-p100:0bf52fd /t/p2pprobe 2>&1 | grep -E "P2P|rc|error|fail" | grep -v "small 4KiB copy" | head -30
  echo "rc=${PIPESTATUS[0]}"
  docker rm -f p2p-$mode >/dev/null 2>&1
done
sudo -n dmesg | tail -n +$((N0+1)) | grep -iE "aer|pcie bus error|nvidia_rs.*(fault|error|xid)|DMAR|timeout" | grep -v "bringup note" | head -15
