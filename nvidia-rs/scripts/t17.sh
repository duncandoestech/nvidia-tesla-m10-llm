cd /data/nvdriver-m10
./hwtest.sh golden17 </dev/null >/dev/null 2>&1
L=nvdriver/reports/vfio-guest-0000_06_00_0-rust.log
echo DONE; ls -l $L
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
rng('golden walk',0x47470500,0x47470510,lambda k,v:f'{k}={v}')
PY
if ! grep -aq "^STEP CtxCreate" $L; then ./hwhang.sh golden17h </dev/null >/dev/null 2>&1; ./hwregs.sh golden17r </dev/null >/dev/null 2>&1; echo "== HANG"; cat target/hang-golden17h.txt | tr '\n' ' ' | cut -c1-3000; echo; fi
nvidia-smi --query-gpu=pci.bus_id,memory.used --format=csv,noheader
curl -s -o /dev/null -w "vision-grader %{http_code}\n" localhost:8097/health
systemctl is-active nvidia-persistenced
