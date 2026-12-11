#!/bin/bash
cd /data/inkling2/m10-4x
E="-e INK2_PF_CHUNK=1024 -e INK2_DRAFTER=dspark -e INK2_SPLIT_BLOCKS=10 -e INK2_GRAF=1 -e INK2_GRAF_WIN=1 -e INK2_T1TTS=4 -e INK2_DS_SPLIT=1"
echo "xsmoke-start" | sudo -n tee /dev/kmsg >/dev/null
for x in 0 1; do
  SMOKE=1 MARGIN_MB=150 ENGBIN=ink2_v5q XENV="$E -e INK2_XP2P=$x" CARDS=2 DEVS=0,1,2,3 timeout 1500 ./run-4x.sh rs xp2p$x-smoke >/dev/null 2>&1
  echo "xp2p=$x rc=$?"; grep -E "LOAD FAILED|smoke exit|up in" xp2p$x-smoke.log | tail -2
  grep -E "INK2_XP2P|error|Error|FAIL" xp2p$x-smoke-container.log | head -3
done
python3 - <<'PY'
import json
rows = [json.loads(l) for l in open("/data/inkling2/m10-4x/smoke.jsonl") if '"xp2p' in l][-2:]
for r in rows: print(r["label"], "write", r["write_tps"], "n", r["n"])
if len(rows) == 2: print("TEXT IDENTICAL" if rows[0]["text"] == rows[1]["text"] else "TEXT DIFFERS")
PY
sudo -n dmesg | sed -n "/xsmoke-start/,\$p" | grep -iE "aer|pcie bus error|fault|xid|BUG|WARNING" | grep -v "bringup note" | head -8
echo XSMOKE DONE
