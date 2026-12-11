#!/bin/bash
systemctl mask --runtime nvidia-cdi-refresh.service nvidia-cdi-refresh.path
systemctl stop nvidia-persistenced
for p in 02:08.0 02:09.0 02:10.0 02:11.0; do setpci -s $p 0xf2a.w=0x0011; done
cd /data/nvdriver-m10/nvdriver
env MODPARAMS="gm107_mclk=1 force_p2p=0x1011" timeout 900 bash tools/host/load-host.sh 03 04 05 06 2>&1 | grep -E "^HN (INSMOD|ABORT)"
systemctl restart nvrs-thermald nvrs-smi-exporter
