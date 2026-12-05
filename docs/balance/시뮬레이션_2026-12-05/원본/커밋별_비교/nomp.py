"""현재 코드에서 자동전투 잡몹전 MP 예산만 끄고(늘 예산 안) 도구를 돌린다. 사용: python nomp.py <도구.py> 인수..."""
import os, runpy, sys
ROOT = "/home/user/DFzero"
for p in (ROOT, os.path.join(ROOT, "tests"), os.path.join(ROOT, "tools", "balance")):
    sys.path.insert(0, p)
os.chdir(ROOT)
from game.controller import ctl_autobattle
ctl_autobattle._MP_예산_안인가 = lambda *a, **k: True
도구 = sys.argv[1]; sys.argv = sys.argv[1:]
runpy.run_path(os.path.join(ROOT, 도구), run_name="__main__")
