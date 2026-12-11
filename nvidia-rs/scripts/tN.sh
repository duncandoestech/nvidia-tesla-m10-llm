cd /data/nvdriver-m10
rm -f hw-$1*.done
(cd nvdriver && find . -path ./.git -prune -o -user hermes ! -writable -print0 | sudo xargs -0 -r chown duncan:duncan)
./hwtest.sh $1 </dev/null >/dev/null 2>&1
L=nvdriver/reports/vfio-guest-0000_06_00_0-rust.log
R=$(cat hw-$1.done); echo "DONE=$R"; ls -l $L; [ "$R" = DONE ] || { echo "BUILD/CHECK FAILED - log above is STALE"; tail -q -n 60 hw-$1-make.log hw-$1-check.log | grep -A6 "^error" | head -60; exit 1; }
grep -a "^STEP\|cuprobe rc" $L | awk '!seen[$0]++' | cut -c1-140
python3 - $L <<'PY'
import re,sys
last={}
for l in open(sys.argv[1],errors='ignore'):
    m=re.search(r'bringup note ([0-9a-f]{8}) ([0-9a-f]{8})',l)
    if m: last[m.group(1)]=m.group(2)
def rng(t,a,b,fmt):
    out=[fmt(k,last[k]) for k in sorted(last) if a<=int(k,16)<b]
    print('==',t); print(' '.join(out))
rng('status',0x474700f0,0x47470100,lambda k,v:f'{k}={v}')
rng('chid0 RAMFC',0x47470200,0x47470240,lambda k,v:f'+0x{(int(k,16)-0x47470200)*4:03x}={v}')
rng('PBDMA0',0x47470300,0x47470360,lambda k,v:f'0x{0x40000+(int(k,16)-0x47470300)*4:05x}={v}')
rng('PT walk',0x47470400,0x47470440,lambda k,v:f'{k}={v}')
rng('chan inst+0x200',0x47470440,0x47470500,lambda k,v:f'{k}={v}')
rng('t18 0600 walks/ctx/FECS',0x47470600,0x47470660,lambda k,v:f'{k[-3:]}={v}')
rng('t19 0700 golden hdr',0x47470700,0x47470740,lambda k,v:f'{k[-3:]}={v}')
rng('t20 0680 FECS',0x47470680,0x474706a0,lambda k,v:f'{k[-3:]}={v}')
rng('t20 0800 globals',0x47470800,0x47470860,lambda k,v:f'{k[-3:]}={v}')
rng('t21 0900 CB readback',0x47470900,0x47470910,lambda k,v:f'{k[-3:]}={v}')
rng('t22 0a00 ctxctl dbg',0x47470a00,0x47470a40,lambda k,v:f'{k[-3:]}={v}')
rng('t24/25 0b00 hdr fixup',0x47470b00,0x47470b30,lambda k,v:f'{k[-3:]}={v}')
rng('t26 0c00 ICD',0x47470c00,0x47470c40,lambda k,v:f'{k[-3:]}={v}')
rng('t28 0d00 ring',0x47470d00,0x47470d08,lambda k,v:f'{k[-3:]}={v}')
rng('t29 0d10 PMU',0x47470d10,0x47470da0,lambda k,v:f'{k[-3:]}={v}')
rng('golden walk',0x47470500,0x47470510,lambda k,v:f'{k}={v}')
PY
if ! grep -aq "^STEP CtxCreate" $L; then ./hwhang.sh $1h </dev/null >/dev/null 2>&1; ./hwregs.sh $1r </dev/null >/dev/null 2>&1; echo "== HANG"; cat nvdriver/target/hang-$1h.txt | tr '\n' ' ' | cut -c1-3000; echo; fi
nvidia-smi --query-gpu=pci.bus_id,memory.used --format=csv,noheader
curl -s -o /dev/null -w "vision-grader %{http_code}\n" localhost:8097/health
systemctl is-active nvidia-persistenced
