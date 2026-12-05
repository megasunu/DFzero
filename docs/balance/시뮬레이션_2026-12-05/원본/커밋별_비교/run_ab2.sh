#!/bin/bash
# 자동전투 커밋별 A/B - 같은 파티 24개 x 20판, 전원 전력전투(policy_sim), 커밋마다 worktree
cd /home/user/DFzero
while pgrep -f run_ab.sh >/dev/null; do sleep 5; done
S=/tmp/claude-0/s/248976343306/scratchpad/sim; A=$S/ab
for c in 53f9e93 38aa7e9 2795fc4 92a0dfc e6e21e2 54645c6; do
  n=$(echo $c | tr -d '^'); n=${n}_$( [[ $c == *^ ]] && echo 앞 || echo 지금)
  w=$A/wt_$n; git worktree add -f --detach $w $c >/dev/null 2>&1
  (cd $w && python tools/balance/policy_sim.py --파티 24 --판 20 --정책 전력전투 --병렬 2 > $A/$n.txt 2>&1)
  echo "$(date -u +%H:%M:%S) $c $(grep -m1 '승률' $A/$n.txt)" >> $A/요약2.txt
  git worktree remove --force $w
done
echo 끝 >> $A/요약2.txt
