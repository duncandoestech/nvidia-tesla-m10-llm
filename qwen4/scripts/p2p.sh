#!/bin/bash
# p2p.sh LABEL "ENV" "server args" [mix long needle]: Qwen4 Q4_K_XL, 4 dies, nvdriver with P2P. Stops only its own server, politely.
exec 9>/tmp/m10-stk.lock; flock -n 9 || { echo "another test is running"; exit 1; }
curl -s -m 2 localhost:8099/health >/dev/null && { echo "port 8099 in use"; exit 1; }
cd ~/opt; L="$1"; E="$2"; A="$3"; shift 3; LOG=logs/p2p-${L// /_}.log; export DIES=0,1,2,3
env M10_AR=1 M10_P2P=1 M10_GRAPHS=1 GGML_CUDA_AR_BF16_THRESHOLD=65536 LLAMA_SHARE_COMPUTE_BUFFERS=0 M10_SPLIT_EXPERTS=1 M10_SPLIT_HEADS=1 M10_POOL_LEG=1 M10_GRAPH_KEEP_S=600 $E ./run.sh $HOME/opt/src/${SRC:-m404}/build llama-server -m $HOME/opt/models/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf -ngl 99 -sm tensor -ts 1/1/1/1 -ub 1024 -fa on -ctk q8_0 -ctv q8_0 -c 32768 -np 1 -lm mmap -lzm on -ot per_layer_token_embd=CPU -t 4 --port 8099 --host 127.0.0.1 --no-warmup $A > $LOG 2>&1 9>&- &
W=$!
for i in $(seq 300); do curl -sf localhost:8099/health >/dev/null && break; sleep 1; kill -0 $W 2>/dev/null || break; done
timeout 600 python3 bench-p2p.py http://localhost:8099 "$L" "$@" 2>&1 | grep -v "^  " || true
grep -aE "CUDA error|out of memory|GGML_ASSERT" $LOG | head -3
./smi.sh --query-gpu=memory.used,temperature.gpu --format=csv,noheader | tr "\n" ";"; echo
P=$(pgrep -x llama-server -a | grep -- "--port 8099" | cut -d" " -f1); [ -n "$P" ] && sudo -n kill -INT $P; for i in $(seq 40); do kill -0 $W 2>/dev/null || break; sleep 1; done; kill -0 $W 2>/dev/null && echo "SERVER STILL UP"
