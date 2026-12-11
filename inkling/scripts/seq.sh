#!/bin/bash
# seq.sh TAG ENGBIN SMOKE_ENV "LABEL|ENV" ... : A/B (ab.sh) then a smoke of SMOKE_ENV; waits only on a running test container
cd /data/inkling2/m10-4x
TAG=$1; BIN=$2; SENV=$3; shift 3
wr() { while docker ps --format "{{.Names}}" | grep -q ink2-m10-test; do sleep 3; done; docker rm ink2-m10-test >/dev/null 2>&1; true; }
wr; ENGBIN=$BIN ./ab.sh $TAG "$@"; cat $TAG-summary.txt
wr; MARGIN_MB=150 ENGBIN=$BIN XENV="-e INK2_PF_CHUNK=1024 $SENV" SMOKE=1 CARDS=2 DEVS=0,1,2,3 timeout 900 ./run-4x.sh rs sm-$TAG >/dev/null 2>&1
python3 -c "
import json
L=[json.loads(l) for l in open('smoke.jsonl')]
ref=[d for d in L if d['label']=='ref-1die'][0]; d=L[-1]
print('smoke', d['label'], d['write_tps'], 'same text as 1-die:', d['text']==ref['text'])"
wr; echo "SEQ $TAG DONE"
