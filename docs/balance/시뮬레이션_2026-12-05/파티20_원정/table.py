"""결과.json -> 파티 x 던전 원정 승률 표(마크다운)와 던전 평균·파티 평균."""
import json
d = json.load(open("/tmp/claude-0/s/248976343306/scratchpad/sim/party20/결과.json"))
던전들 = sorted({r["던전"] for r in d["행"]})
레벨 = {r["던전"]: r["레벨"] for r in d["행"]}
칸 = {(r["파티"], r["던전"]): r for r in d["행"]}
print("| 파티 | 구성 | " + " | ".join(f"{x}<br>Lv{레벨[x]}" for x in 던전들) + " | 평균 |")
print("|---|---|" + "---|" * (len(던전들) + 1))
for k, p in enumerate(d["파티"], 1):
    v = [칸[(k, x)]["승률"] for x in 던전들 if (k, x) in 칸]
    print(f"| {k} | {' · '.join(p)} | " + " | ".join(f"{칸[(k,x)]['승률']:.0%}" if (k, x) in 칸 else "-" for x in 던전들) + f" | {sum(v)/len(v):.0%} |")
print("| 평균 | | " + " | ".join(f"{sum(칸[(k,x)]['승률'] for k in range(1,21) if (k,x) in 칸)/max(1,sum((k,x) in 칸 for k in range(1,21))):.0%}" for x in 던전들) + " | |")
