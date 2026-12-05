#!/bin/bash
# 대기열 2 - 레벨별(1709)이 끝나기를 기다린 뒤 던전, 그리고 감싸개로 분석·승률·정책
cd /home/user/DFzero
S=/tmp/claude-0/s/248976343306/scratchpad/sim; O=$S/out; L=$O/진행.log; P="python $S/patched.py"
t(){ echo "$(date -u +%H:%M:%S) $*" >> $L; }
t "대기열 2 시작(1 분석 실패: 지정불가 아군 대상 - 감싸개로 다시)"
while kill -0 1709 2>/dev/null; do sleep 10; done; t "3 레벨별 끝"

t "1 분석(감싸개) 시작"; $P tools/balance/balance_sim.py 전체 --분석 --묶음 50 --판 100 --일꾼 4 --보고서 $O/1_분석_섞기기본.md > $O/1_분석.txt 2>&1; t "1 분석 끝 $?"

t "4 던전 진입레벨 시작"
for i in $(seq 1 17); do d=$(printf D%02d $i); lv=$(( (i+1)/2 )); [ $i -eq 17 ] && lv=9
  python tools/balance/dungeon_sim.py $d --종류 인카운트 보스 원정 --판 400 --레벨 $lv --일꾼 4 --출력 $O/4_던전_$d.json >> $O/4_던전_진입.txt 2>&1
done; t "4 던전 진입레벨 끝"

t "6 승률(감싸개) 시작"; $P tools/balance/balance_sim.py 전체 --승률 --묶음 2 --판 40 --반복 2 --일꾼 4 --보고서 $O/6_승률.md > $O/6_승률.txt 2>&1; t "6 승률 끝 $?"

t "5 던전 진입+2 시작"
for i in $(seq 1 17); do d=$(printf D%02d $i); lv=$(( (i+1)/2 + 2 )); [ $i -eq 17 ] && lv=11
  python tools/balance/dungeon_sim.py $d --종류 인카운트 보스 원정 --판 200 --레벨 $lv --일꾼 4 --출력 $O/5_던전2_$d.json >> $O/5_던전_진입더하기2.txt 2>&1
done; t "5 던전 진입+2 끝"

t "7 정책(감싸개) 시작"; $P tools/balance/policy_sim.py --파티 48 --판 10 --정책 전력전투 분석용 승률용 --병렬 4 --출력 $O/7_정책.json > $O/7_정책.txt 2>&1; t "7 정책 끝 $?"

t "8 분석 섞기0(감싸개) 시작"; $P tools/balance/balance_sim.py 전체 --분석 --묶음 25 --판 100 --일꾼 4 --섞기 0 --분석시드 2 --보고서 $O/8_분석_섞기0.md > $O/8_분석.txt 2>&1; t "8 끝 $?"
t "전부 끝"
