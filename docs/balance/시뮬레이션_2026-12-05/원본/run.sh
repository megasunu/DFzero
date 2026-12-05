#!/bin/bash
# 전투 시뮬레이션 대기열 - 결과는 out/에
cd /home/user/DFzero
O=/tmp/claude-0/s/248976343306/scratchpad/sim/out
L=$O/진행.log
t(){ echo "$(date -u +%H:%M:%S) $*" >> $L; }
t "시작 커밋 $(git rev-parse --short HEAD)"

t "1 분석 시작"; python tools/balance/balance_sim.py 전체 --분석 --묶음 50 --판 100 --일꾼 4 --보고서 $O/1_분석_섞기기본.md > $O/1_분석.txt 2>&1; t "1 분석 끝 $?"

t "2 지표 시작"
python - <<'PY' > $O/2_지표.txt 2>&1
import subprocess, concurrent.futures, sys
sys.path.insert(0,'.'); sys.path.insert(0,'tests')
from tools.balance import balance_sim as bs
jobs=[j for v in bs.측정_전직표().values() for j in v]
def run(j):
    r=subprocess.run([sys.executable,'tools/balance/balance_sim.py',j,'--지표','--전체지표','--판','100'],capture_output=True,text=True)
    return r.stdout.strip()+(r.stderr[-300:] if r.returncode else '')
with concurrent.futures.ThreadPoolExecutor(4) as ex:
    for out in ex.map(run,jobs): print(out, flush=True)
PY
t "2 지표 끝"

t "3 레벨별 시작"; python tools/balance/level_winrate.py --판 300 --일꾼 4 --표 $O/3_레벨별.md --출력 $O/3_레벨별.json > $O/3_레벨별.txt 2>&1; t "3 레벨별 끝 $?"

t "4 던전 진입레벨 시작"
for i in $(seq 1 17); do d=$(printf D%02d $i); lv=$(( (i+1)/2 )); [ $i -eq 17 ] && lv=9
  python tools/balance/dungeon_sim.py $d --종류 인카운트 보스 원정 --판 400 --레벨 $lv --일꾼 4 --출력 $O/4_던전_$d.json >> $O/4_던전_진입.txt 2>&1
done; t "4 던전 진입레벨 끝"

t "5 던전 진입+2 시작"
for i in $(seq 1 17); do d=$(printf D%02d $i); lv=$(( (i+1)/2 + 2 )); [ $i -eq 17 ] && lv=11
  python tools/balance/dungeon_sim.py $d --종류 인카운트 보스 원정 --판 200 --레벨 $lv --일꾼 4 --출력 $O/5_던전2_$d.json >> $O/5_던전_진입더하기2.txt 2>&1
done; t "5 던전 진입+2 끝"

t "6 승률 시작"; python tools/balance/balance_sim.py 전체 --승률 --묶음 2 --판 40 --반복 2 --일꾼 4 --보고서 $O/6_승률.md > $O/6_승률.txt 2>&1; t "6 승률 끝 $?"

t "7 정책 시작"; python tools/balance/policy_sim.py --파티 48 --판 10 --정책 전력전투 분석용 승률용 --병렬 4 --출력 $O/7_정책.json > $O/7_정책.txt 2>&1; t "7 정책 끝 $?"

t "8 분석 반복(시드 2, 섞기 0) 시작"; python tools/balance/balance_sim.py 전체 --분석 --묶음 50 --판 100 --일꾼 4 --섞기 0 --분석시드 2 --보고서 $O/8_분석_섞기0.md > $O/8_분석.txt 2>&1; t "8 끝 $?"
t "전부 끝"
