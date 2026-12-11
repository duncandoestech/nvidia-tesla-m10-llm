#!/bin/bash
# serve-m10.sh [CTX] [XP2P 0|1]: Inkling 2 Mini on the 4 M10 dies (nvidia_rs), tuned build ink2_v5q, best env, port 8080.
# Needs nvidia_rs loaded on 03-06 (restore.sh after boot). XP2P=1 also needs force_p2p=0x1011 and the ACS setpci.
set -u
CTX=${1:-131072}; XP=${2:-0}; NAME=inkling2-m10
W=/data/inkling2/m10-sm50; W4=/data/inkling2/m10-4x
for i in $(seq 60); do docker rm -f $NAME >/dev/null 2>&1; docker inspect $NAME >/dev/null 2>&1 || break; sleep 5; done
/data/nvdriver-m10/nvdriver/tools/host/nvrs-docker.sh -d --name $NAME --memory 20g --ipc host --ulimit memlock=-1 -p 8080:8080 \
  -w /opt/ink2/engine-inkling2 \
  -e INK2_HOST=0.0.0.0 -e INK2_CARDS=2 -e INK2_PICTURES=0 -e INK2_CKPT_MB=2048 -e INK2_PARK_MB=0 -e INK2_1C_MARGIN_MB=150 \
  -e INK2_PF_CHUNK=1024 -e INK2_DRAFTER=dspark -e INK2_SPLIT_BLOCKS=10 -e INK2_GRAF=1 -e INK2_GRAF_WIN=1 -e INK2_T1TTS=4 -e INK2_DS_SPLIT=1 -e INK2_XP2P=$XP ${KV8:+-e INK2_KV8=$KV8} \
  -e CUDA_VISIBLE_DEVICES=0,1,2,3 \
  -v /data/inkling2/data:/data/inkling2 \
  -v /data/models/Inkling-2-Mini-abliterated-NVFP4-Q8_0.gguf:/data/inkling2/Inkling-2-Mini-NVFP4-Q8_0.gguf:ro \
  -v $W/run.sh:/opt/ink2/engine-inkling2/run.sh:ro -v $W/build/ink2_1c:/opt/ink2/engine-inkling2/build/ink2_1c:ro \
  -v $W4/build/ink2_v5q:/opt/ink2/engine-inkling2/build/ink2_v1:ro \
  -- localhost/ink2-p100:0bf52fd bash run.sh /data/inkling2 $CTX 8080
t0=$(date +%s)
for i in $(seq 1 120); do
  curl -sf -m5 http://127.0.0.1:8080/v1/models >/dev/null 2>&1 && { echo "UP ctx=$CTX xp2p=$XP in $(( $(date +%s)-t0 )) s"; exit 0; }
  [ "$(docker inspect -f '{{.State.Running}}' $NAME 2>/dev/null)" = true ] || { echo "DIED ctx=$CTX"; docker logs $NAME 2>&1 | tail -6; exit 1; }
  sleep 5
done
echo "TIMEOUT ctx=$CTX"; exit 1
