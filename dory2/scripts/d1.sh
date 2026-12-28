#!/bin/bash
# usage: d1.sh DIE LABEL K "ENV=.." "extra server args" [quick]   one-die Dory server, bench, clean stop (only its own pid)
# MODEL, SRC, TMO from the environment. Several dies can run at the same time.
cd ~/opt; D=$1; L="$2"; K=$3; B=$HOME/opt/src/${SRC:-dory}/build; M=${MODEL:-$HOME/opt/models/dory/Dory2-SB-Q4_K_XL.gguf}; P=$((8100+D)); LOG=logs/d1-$D.log
env DIES=$D $4 ./run.sh $B llama-server -m $M -ngl 99 -fa on -c 32768 -np 1 -t 2 --port $P --host 127.0.0.1 --no-warmup --override-kv "dory2.num_loops=int:$K" $5 > $LOG 2>&1 &
for i in $(seq 1 120); do curl -sf localhost:$P/health >/dev/null && break; sleep 1; kill -0 $! 2>/dev/null || break; done
timeout ${TMO:-600} python3 bench-dory.py http://localhost:$P "$L" $6 || { echo "$L FAILED"; grep -iE "error|fail|assert|memory" $LOG | tail -5; }
SP=$(pgrep -x llama-server -a | grep -- "--port $P" | cut -d" " -f1); [ -n "$SP" ] && sudo -n kill -INT $SP
for i in $(seq 1 30); do [ -z "$SP" ] || ! kill -0 $SP 2>/dev/null && ! sudo -n test -d /proc/$SP && break; sleep 1; done; sudo -n test -d /proc/${SP:-none} && echo "SERVER STILL UP $SP"; true
