#!/bin/bash
# ab1.sh: writing-only A/B of env switches on 4 M10 dies (ink2_v4p, INK2_PROF=1). Results: m10-4x/results.jsonl + ab1-summary.txt
cd /data/inkling2/m10-4x
B="-e INK2_PF_CHUNK=1024 -e INK2_PROF=1"
run() { L=$1; shift; MARGIN_MB=150 ENGBIN=ink2_v4p XENV="$B $*" NT=1 REPS="1 2" CARDS=2 DEVS=0,1,2,3 timeout 1200 ./run-4x.sh rs $L >/dev/null 2>&1
  { echo "== $L ($*)"; grep "\"$L-r" results.jsonl | python3 -c 'import sys,json
for l in sys.stdin:
  d=json.loads(l); print(" ", d["label"], d["test"], "write", d["write_tps"], "draft", d["draft"])'
    grep "^PROF" $L-container.log | tail -3 | cut -c1-260; } >> ab1-summary.txt; }
: > ab1-summary.txt
run ab-base
run ab-dspark -e INK2_DRAFTER=dspark
run ab-fuse15 -e INK2_FUSE2=15
run ab-rows4 -e INK2_D2_ROWS=4
echo AB1 DONE >> ab1-summary.txt
