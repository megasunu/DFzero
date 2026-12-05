#!/bin/bash
# 대기열 3 - 대기열 2가 끝나면 16:52 UTC까지 전직별 승률패턴 학습(+같은 판 비교), 기록은 임시 폴더
cd /home/user/DFzero
S=/tmp/claude-0/s/248976343306/scratchpad/sim; O=$S/out; L=$O/진행.log
t(){ echo "$(date -u +%H:%M:%S) $*" >> $L; }
while pgrep -f run2.sh >/dev/null; do sleep 15; done
남은=$(( $(date -u -d 16:52 +%s) - $(date -u +%s) ))
t "9 전직별 패턴 시작(남은 ${남은}초)"
mkdir -p $O/9_패턴
python - "$남은" <<'PY' >> $O/9_패턴.txt 2>&1
import subprocess, concurrent.futures, sys, time, os
sys.path.insert(0,'.'); sys.path.insert(0,'tests')
from tools.balance import balance_sim as bs
끝 = time.time() + int(sys.argv[1])
S="/tmp/claude-0/s/248976343306/scratchpad/sim"; O=S+"/out/9_패턴"
jobs=[j for v in bs.측정_전직표().values() for j in v]
def run(j):
    기록=f"{O}/{j}.json"
    for 인수 in (["--처음부터","--판","200"],["--비교","--판","200"]):
        남 = 끝-time.time()
        if 남 < 60: return f"{j}\t시간 부족으로 건너뜀"
        try:
            r=subprocess.run([sys.executable,S+"/patched.py","tools/balance/balance_sim.py",j,*인수,"--기록",기록],capture_output=True,text=True,timeout=남)
        except subprocess.TimeoutExpired:
            return f"{j}\t{인수[0]} 시간 초과"
        open(f"{O}/{j}.log","a").write(r.stdout+r.stderr[-2000:])
    return f"{j}\t완료"
with concurrent.futures.ThreadPoolExecutor(4) as ex:
    for out in ex.map(run,jobs): print(out, flush=True)
PY
t "9 끝"
