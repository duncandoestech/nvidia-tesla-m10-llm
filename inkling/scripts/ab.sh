#!/bin/bash
# ab.sh TAG "LABEL|ENV ..." ...: writing-only A/B runs on 4 M10 dies (ENGBIN default ink2_v4p, INK2_PROF=1), 2 reps each.
# Summary: m10-4x/TAG-summary.txt (ends with "TAG DONE").
cd /data/inkling2/m10-4x
TAG=$1; shift; OUT=$TAG-summary.txt; : > $OUT
B="-e INK2_PF_CHUNK=1024 -e INK2_PROF=1"
for spec in "$@"; do
  L=${spec%%|*}; E=${spec#*|}; [ "$E" = "$spec" ] && E=""
  MARGIN_MB=150 ENGBIN=${ENGBIN:-ink2_v4p} XENV="$B $E" NT=${NT:-1} REPS="${REPS:-1 2}" CARDS=2 DEVS=0,1,2,3 timeout 1500 ./run-4x.sh rs $L >/dev/null 2>&1
  { echo "== $L ($E)"; grep "\"$L-r" results.jsonl | python3 -c 'import sys,json
for l in sys.stdin:
  d=json.loads(l); print(" ", d["label"], d["test"], "write", d["write_tps"], "read", d["read_tps"], "draft", d["draft"])'
    grep "drafter calls" $L-container.log | tail -1; grep "^PROF T=2-4" $L-container.log | tail -1 | cut -c1-120; } >> $OUT
done
echo "$TAG DONE" >> $OUT
