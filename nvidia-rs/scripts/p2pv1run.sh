#!/bin/bash
cd /data/nvdriver-m10
for p in 02:08.0 02:09.0 02:10.0 02:11.0; do sudo -n setpci -s $p 0xf2a.w=0x0011; echo "ACS $p ctl=$(sudo -n setpci -s $p 0xf2a.w)"; done
echo "m10vfy-$$" | sudo -n tee /dev/kmsg >/dev/null
sudo -n env MODPARAMS="gm107_mclk=1 force_p2p=0x1011" bash rsreload.sh | tail -1
echo "force_p2p=$(printf 0x%x $(cat /sys/module/nvidia_rs/parameters/force_p2p))"
D=/data/nvdriver-m10/nvdriver/tools/host/nvrs-docker.sh
timeout 180 $D --rm --name p2pv1 --memory 4g --oom-score-adj 1000 -v /data/nvdriver-m10/scripts:/s:ro -- localhost/ink2-p100:0bf52fd /s/p2pv1 2>&1 | grep -E "^PV" | head -40
echo "rc=${PIPESTATUS[0]}"
docker rm -f p2pv1 >/dev/null 2>&1
sudo -n dmesg | sed -n "/m10vfy-$$/,\$p" | grep -iE "aer|pcie bus error|fault|xid|DMAR|timeout|gm10x peer map|BUG|WARNING" | grep -v "bringup note" | head -25
