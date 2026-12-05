#!/bin/bash
# 자동전투 커밋별 A/B - 같은 파티 24개 x 20판, 전원 전력전투(policy_sim), 커밋마다 worktree
cd /home/user/DFzero
S=/tmp/claude-0/s/248976343306/scratchpad/sim; A=$S/ab
for c in HEAD 8b25ddf^ 8418a42^ 92a0dfc^ 53f9e93^ 0e7a397^ ba9a839^; do
  n=$(echo $c | tr -d '^'); n=${n}_$( [[ $c == *^ ]] && echo 앞 || echo 지금)
  w=$A/wt_$n; git worktree add -f --detach $w $c >/dev/null 2>&1
  (cd $w && python tools/balance/policy_sim.py --파티 24 --판 20 --정책 전력전투 --병렬 2 > $A/$n.txt 2>&1)
  echo "$(date -u +%H:%M:%S) $c $(grep -m1 '승률' $A/$n.txt)" >> $A/요약.txt
  git worktree remove --force $w
done
echo 끝 >> $A/요약.txt
