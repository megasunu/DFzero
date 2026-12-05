#!/bin/bash
cd /home/user/DFzero
S=/tmp/claude-0/s/248976343306/scratchpad/sim; A=$S/ab
python $A/nomp.py tools/balance/policy_sim.py --파티 24 --판 20 --정책 전력전투 --병렬 2 > $A/HEAD_MP예산끔.txt 2>&1
echo "$(date -u +%H:%M:%S) HEAD(MP예산 끔) $(grep -m1 '승률' $A/HEAD_MP예산끔.txt)" >> $A/요약3.txt
for c in ba9a839 d6524ce a8f66fa 0e7a397 ef1ddb6 2795fc4^; do
  n=$(echo $c | tr -d '^')_3; w=$A/wt_$n; git worktree add -f --detach $w $c >/dev/null 2>&1
  (cd $w && python tools/balance/policy_sim.py --파티 24 --판 20 --정책 전력전투 --병렬 2 > $A/$n.txt 2>&1)
  echo "$(date -u +%H:%M:%S) $c $(grep -m1 '승률' $A/$n.txt)" >> $A/요약3.txt
  git worktree remove --force $w
done
echo 끝 >> $A/요약3.txt
