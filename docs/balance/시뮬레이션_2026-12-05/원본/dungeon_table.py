"""던전 결과 JSON(4_·5_) -> 마크다운 표 하나: 던전 | 레벨 | 인카운트 | 보스 | 원정 (진입 / 진입+2)."""
import json, glob, os, sys
O = "/tmp/claude-0/s/248976343306/scratchpad/sim/out"
def 읽기(접두):
    표 = {}
    for p in sorted(glob.glob(f"{O}/{접두}_D*.json")):
        d = os.path.basename(p).split("_")[-1][:3]
        for r in json.load(open(p))["행"]:
            표.setdefault(d, {"레벨": r["조건"]["레벨"]})[r["조건"]["종류"]] = (r["승"], r["판"], r["평균라운드"])
    return 표
a, b = 읽기("4_던전"), 읽기("5_던전2")
f = lambda x: f"{x[0]/x[1]:.0%}" if x else "-"
print("| 던전 | 레벨 | 인카운트 | 보스 | 원정 | 레벨+2 | 인카운트 | 보스 | 원정 |\n|---|---|---|---|---|---|---|---|---|")
for d in sorted(a):
    x, y = a[d], b.get(d, {})
    print(f"| {d} | {x['레벨']} | {f(x.get('인카운트'))} | {f(x.get('보스'))} | {f(x.get('원정'))} | {y.get('레벨','-')} | {f(y.get('인카운트'))} | {f(y.get('보스'))} | {f(y.get('원정'))} |")
