"""측정 도구 실행 감싸개 - tests/scenario._스킬_인수가 지정불가(은신 등) 아군을 단일 대상으로 고르는 것을 막는다.
저장소 코드는 고치지 않고 이 실행에서만 바꾼다. 사용: python patched.py <도구.py> 인수..."""
import os, runpy, sys
ROOT = "/home/user/DFzero"
for p in (ROOT, os.path.join(ROOT, "tests"), os.path.join(ROOT, "tools", "balance")):
    sys.path.insert(0, p)
os.chdir(ROOT)
import scenario
from game.system.combat import status

_원래 = scenario._스킬_인수
걸림 = [0]

def _고친(상태, 시전자, 이름, 돌림=None):
    r = _원래(상태, 시전자, 이름, 돌림)
    대상 = (r or {}).get("중심대상")
    if 대상 is not None and 대상.get("진영") != "적" and status.상태이상_플래그(상태["전투상태"], 대상, "지정불가"):
        걸림[0] += 1
        return None
    return r

scenario._스킬_인수 = _고친
도구 = sys.argv[1]
sys.argv = sys.argv[1:]
runpy.run_path(os.path.join(ROOT, 도구), run_name="__main__")
