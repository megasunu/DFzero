"""20개 파티 x 던전 D01~D17 원정(입구부터 쉬지 않고 모든 전투를 이기고 보스까지), 던전 진입 레벨, 판마다 300판."""
import json, random, sys, time
sys.path.insert(0, "/home/user/DFzero"); sys.path.insert(0, "/home/user/DFzero/tests")
import os; os.chdir("/home/user/DFzero")
from tools.balance import dungeon_sim as ds, balance_analysis as ba, balance_sim as bs
O = "/tmp/claude-0/s/248976343306/scratchpad/sim/party20"
판수 = int(sys.argv[1]) if len(sys.argv) > 1 else 300
파티들 = ba.고른_파티들(bs.측정_전직표(), 4, random.Random(20261206))[:20]
결과 = {"판": 판수, "시작시드": 1000, "파티": [[전 for _, 전 in p] for p in 파티들], "행": []}
for i in range(1, 18):
    d = f"D{i:02d}"; 레벨 = 9 if i == 17 else (i + 1) // 2
    for k, p in enumerate(파티들):
        r = ds.재기({"던전": d, "종류": "원정", "레벨": 레벨, "구성": [list(x) for x in p]}, 판수, 1000, 4)
        결과["행"].append({"던전": d, "레벨": 레벨, "파티": k + 1, **r})
        print(f"{time.strftime('%H:%M:%S')}\t{d}\t레벨{레벨}\t파티{k+1}\t{'·'.join(전 for _, 전 in p)}\t{r['승']}/{r['판']}\t라운드 {r['평균라운드']}", flush=True)
        json.dump(결과, open(f"{O}/결과.json", "w"), ensure_ascii=False, indent=1)
    print(f"{time.strftime('%H:%M:%S')}\t{d} 끝", flush=True)
print("전부 끝", flush=True)
