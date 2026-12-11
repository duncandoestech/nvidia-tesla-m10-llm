#!/bin/bash
# run-m10.sh MODE(rs|stock) LABEL: Inkling 2 Mini (abliterated, engine 0bf52fd one-card build compiled for sm_50) on ONE
# M10 die (PCI 03), probe fresh + read30k twice, results to results.jsonl. Container capped (20g, oom-score-adj 1000).
set -u
W=/data/inkling2/m10-sm50; W4=/data/inkling2/m10-4x; MODE=$1; LABEL=$2; NAME=ink2-m10-test; L=$W4/$LABEL.log
log(){ echo "[m10] $(date -Is) $*" | tee -a $L; }
sed "s/^TESTS = .*/TESTS = TESTS_ALL[:${NT:-2}]/" /data/inkling2/ab-0bf52fd/probe.py > $W/probe.py
sed -i 's|^URL = .*|URL = "http://127.0.0.1:18080/v1/chat/completions"|' $W/probe.py
for i in $(seq 60); do docker rm -f $NAME >/dev/null 2>&1; docker inspect $NAME >/dev/null 2>&1 || break; sleep 5; done
OPTS=(-d --name $NAME --memory 20g --oom-score-adj 1000 --ipc host --ulimit memlock=-1 -p 127.0.0.1:18080:8080
  -w /opt/ink2/engine-inkling2
  -e INK2_HOST=0.0.0.0 -e INK2_CARDS=${CARDS:-1} -e INK2_PICTURES=0 -e INK2_CKPT_MB=2048 -e INK2_PARK_MB=0 -e INK2_1C_MARGIN_MB=${MARGIN_MB:-512}
  ${XENV:-} -v /data/inkling2/data:/data/inkling2
  -v /data/models/Inkling-2-Mini-abliterated-NVFP4-Q8_0.gguf:/data/inkling2/Inkling-2-Mini-NVFP4-Q8_0.gguf:ro
  -v $W/run.sh:/opt/ink2/engine-inkling2/run.sh:ro -v $W/build/ink2_1c:/opt/ink2/engine-inkling2/build/ink2_1c:ro -v $W4/build/${ENGBIN:-ink2_v4}:/opt/ink2/engine-inkling2/build/ink2_v1:ro)
IMG=localhost/ink2-p100:0bf52fd; CMD=(bash run.sh /data/inkling2 40960 8080)
if [ "$MODE" = rs ]; then
  /data/nvdriver-m10/nvdriver/tools/host/nvrs-docker.sh "${OPTS[@]}" -e CUDA_VISIBLE_DEVICES=${DEVS:-0} -- $IMG "${CMD[@]}" >> $L 2>&1
else
  docker run "${OPTS[@]}" --gpus "\"device=${DEVS:-0}\"" -e CUDA_VISIBLE_DEVICES=${DEVS:-0} $IMG "${CMD[@]}" >> $L 2>&1
fi
t0=$(date +%s); up=0
for i in $(seq 1 300); do
  curl -sf -m5 http://127.0.0.1:18080/v1/models >/dev/null 2>&1 && { up=1; break; }
  [ "$(docker inspect -f '{{.State.Running}}' $NAME 2>/dev/null)" = true ] || break
  sleep 5; done
if [ $up = 1 ]; then
  log "$LABEL up in $(( $(date +%s)-t0 )) s"
  if [ -n "${SMOKE:-}" ]; then timeout 900 python3 $W4/smoke.py $LABEL >> $L 2>&1; log "$LABEL smoke exit $?"; else for r in ${REPS:-1 2}; do python3 $W/probe.py $LABEL-r$r $W4/results.jsonl >> $L 2>&1; log "$LABEL r$r probe exit $?"; done; fi
else log "$LABEL LOAD FAILED"; fi
docker logs $NAME > $W4/$LABEL-container.log 2>&1
docker stats --no-stream --format "{{.MemUsage}}" $NAME >> $L 2>&1
docker rm -f $NAME >/dev/null 2>&1
log "$LABEL done"
