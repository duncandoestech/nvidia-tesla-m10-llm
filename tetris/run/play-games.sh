#!/bin/bash
# usage: TASK=promptfile play-games.sh RUN [GAMES]   several games in a row; Hermes gets its own lessons from the earlier games.
#   Hermes plays live: the game is never paused, not even when a fresh session takes over. Ends at GAME OVER.
R=$1; D=${DIR:-$HOME/agent-desktop}; O=$D/out/desktop/tetris-$R; mkdir -p "$O"; rm -f "$O/DONE"; X=0
podman exec -e DISPLAY=:1 desktop bash -c "echo \$\$ > /tmp/rec.pid; while :; do scrot -o -q 60 /home/agent/out/tetris-$R/\$(date +%H%M%S).jpg; sleep 1; done" &
date > "$O/START"
st(){ podman exec -e DISPLAY=:1 desktop python3 -c "
import sys,json; sys.path.insert(0,'/home/agent/reader'); import reader; f=reader.Eyes().look()
try: l=json.load(open('/tmp/tetris-last.json'))
except Exception: l={}
if l.get('over') or (l and f['score'] is not None and f['score']<l['score']): f={**l,'state':'game over (then restarted by a key press)'}
print(f['state'],'| score',f['score'],'| lines',f['lines'],'| level',f['level'])"; }
L=$O/lessons.txt; [ -f "$L" ] || echo "(none yet, this is the first game)" > "$L"
for g in $(seq ${2:-5}); do
  podman exec -e DISPLAY=:1 desktop bash -c 'xdotool windowactivate --sync $(wmctrl -l | grep TETRIS | cut -d" " -f1) key F5'; sleep 2; podman exec desktop sh -c "rm -f /tmp/tetris-last.json; touch /tmp/tetris-new"
  python3 -c "import sys; print(open('${TASK:?prompt file}').read().replace('@LESSONS@',open('$L').read().strip()))" > "$O/prompt-$g.txt"
  for k in $(seq 20); do
    echo "--- game $g session $k $(date +%T) $(st)" >> "$O/hermes.log"
    podman exec -i -e DISPLAY=:1 -e XDG_RUNTIME_DIR=/tmp/run-agent desktop bash -c "cd ~; timeout -k 10 2400 hermes chat --query-file - -Q --yolo -t computer_use,eyes --max-turns ${TURNS:-160} --reasoning ${RZ:-none}" < "$O/prompt-$g.txt" > "$O/out.txt" 2>&1; X=$?
    cat "$O/out.txt" >> "$O/hermes.log"; s=$(st); echo "    ended $X: $s" >> "$O/hermes.log"
    case "$s" in "game over"*) break;; esac
  done
  echo "game $g: $s" >> "$O/scores.txt"
  python3 - "$O/out.txt" "$L" <<'P'
import sys
t=open(sys.argv[1]).read()
if "LESSONS:" in t:
    l=[x for x in t.split("LESSONS:")[-1].splitlines() if x.strip() and not x.startswith("session_id")][:8]
    if l: open(sys.argv[2],"w").write("\n".join(l)+"\n")
P
  cp "$L" "$O/lessons-after-$g.txt"
done
echo "FINAL $(st)" >> "$O/hermes.log"; sleep 2; podman exec desktop bash -c 'kill $(cat /tmp/rec.pid)'
podman exec desktop cat /home/agent/.hermes/logs/agent.log > "$O/agent.log"; echo "exit $X $(date) $(st)" > "$O/DONE"
