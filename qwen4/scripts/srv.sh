#!/bin/bash
# usage: srv.sh LABEL BUILD "ENV=.." "server args" [quick]   starts llama-server, benches it, stops it cleanly
cd ~/opt; L="$1"; B=$HOME/opt/src/$2/build; M=${MODEL:-$HOME/opt/models/Qwen4-35B-A3B-UD-IQ2_XXS-00001-of-00002.gguf}
env $3 ./run.sh $B llama-server -m $M -ngl 99 -ts 1/1 -fa on -ctk q8_0 -ctv q8_0 -c 32768 -np 1 -lm mmap -lzm on -ot per_layer_token_embd=CPU -t 4 --port 8099 --host 127.0.0.1 --no-warmup -ub 512 $4 > logs/srv.log 2>&1 &
for i in $(seq 1 100); do curl -sf localhost:8099/health >/dev/null && break; sleep 1; jobs %1 >/dev/null 2>&1 || break; done
timeout ${TMO:-900} python3 bench-srv.py http://localhost:8099 "$L" $5 || { echo "$L FAILED"; grep -iE "error|fail|assert|memory" logs/srv.log | tail -4; }
for p in $(pgrep -x llama-server); do sudo -n kill -INT $p; done; for i in $(seq 1 30); do pgrep -x llama-server >/dev/null || break; sleep 1; done; pgrep -x llama-server && echo "SERVER STILL UP"
