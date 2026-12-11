#!/bin/bash
cd /data/inkling2/m10-4x
E="-e INK2_DRAFTER=dspark -e INK2_SPLIT_BLOCKS=10 -e INK2_GRAF=1 -e INK2_GRAF_WIN=1 -e INK2_T1TTS=4 -e INK2_DS_SPLIT=1"
NT=2 ENGBIN=ink2_v5q timeout 4000 ./ab.sh xp2pab "xoff|$E -e INK2_XP2P=0" "xon|$E -e INK2_XP2P=1"
echo "ab rc=$?"; docker rm -f ink2-m10-test >/dev/null 2>&1
cat xp2pab-summary.txt
python3 /usr/local/sbin/nvrs_smi.py
echo XAB DONE
