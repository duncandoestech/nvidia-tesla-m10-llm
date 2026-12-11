#!/bin/bash
cd /data/inkling2/m10-4x
E="-e INK2_PF_CHUNK=1024 -e INK2_DRAFTER=dspark -e INK2_SPLIT_BLOCKS=10 -e INK2_GRAF=1 -e INK2_GRAF_WIN=1 -e INK2_T1TTS=4 -e INK2_DS_SPLIT=1"
echo "xsmoke2-start" | sudo -n tee /dev/kmsg >/dev/null
L=xp2pq-smoke; rm -f $L.log $L-container.log
SMOKE=1 MARGIN_MB=150 ENGBIN=ink2_v5q XENV="$E -e INK2_XP2P=1" CARDS=2 DEVS=0,1,2,3 timeout 600 ./run-4x.sh rs $L >/dev/null 2>&1
echo "rc=$?"; docker rm -f ink2-m10-test >/dev/null 2>&1
grep -E "LOAD FAILED|smoke exit|up in" $L.log | tail -2
grep -E "INK2_XP2P|error|Error|FAIL|M10DBG" $L-container.log | head -3
python3 - <<'PY'
import json
rows = [json.loads(l) for l in open("/data/inkling2/m10-4x/smoke.jsonl")]
ref = [r for r in rows if r["label"] == "xp2p0-smoke"][-1]; new = [r for r in rows if r["label"] == "xp2pq-smoke"]
print("ref write", ref["write_tps"])
if new: print("p2p write", new[-1]["write_tps"], "n", new[-1]["n"]); print("TEXT IDENTICAL" if new[-1]["text"] == ref["text"] else "TEXT DIFFERS")
else: print("no p2p result")
PY
python3 /usr/local/sbin/nvrs_smi.py
echo XSMOKE2 DONE
