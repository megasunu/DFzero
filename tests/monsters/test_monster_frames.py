"""몬스터 그림 장면(#965) - game/assets/monster/의 그림은 모두 게임이 여는 정지 웹피다.

게임(키비의 SDL2 그림 읽기)은 움직이는 웹피를 열지 못한다(전투 화면에 오류 팝업이 떴다). 움직이는 몬스터 그림은
장면을 격자로 이어 붙인 정지 웹피로 넣고 장면 크기·시간은 game/data/monster/monster_frames.py에 둔다
(만드는 도구: tools/npc_sheet.py). 전투 화면은 gameflow.적_그림_장면대로 잘라 장면을 넘긴다.
"""

import pathlib

import gameflow as gf
import support
from game.data.monster.monster_frames import 장면정보
from game.system import quest_system

_폴더 = pathlib.Path(__file__).resolve().parents[2] / "game" / "assets" / "monster"


def test_모든_몬스터_그림이_정지_웹피다():
    움직이는 = [
        파일.name
        for 파일 in sorted(_폴더.glob("*.webp"))
        if support.웹피_크기(파일) is None
    ]
    assert not 움직이는, (
        f"움직이는 웹피는 게임이 열지 못한다 - tools/npc_sheet.py로 바꾼다: {움직이는}"
    )


def test_장면정보는_그림과_맞는다():
    assert 장면정보
    for 이름, 정보 in 장면정보.items():
        파일 = _폴더 / 이름
        assert 파일.is_file(), 이름
        시간 = 정보["시간"]
        assert len(시간) > 1, 이름  # 장면이 하나면 장면정보 없이 정지 그림으로 둔다
        assert all(isinstance(t, int) and t > 0 for t in 시간), 이름
        열 = quest_system.장면_열수(정보["가로"], len(시간))
        줄 = -(-len(시간) // 열)
        크기 = support.웹피_크기(파일)
        assert 크기 == (정보["가로"] * 열, 정보["세로"] * 줄), 이름
        assert max(크기) <= quest_system.장면그림_최대크기, 이름


def test_적_그림_장면은_움직이는_그림만_장면정보를_준다():
    assert gf.적_그림_장면("asset_monster_hunter.webp") == {
        "가로": 214,
        "세로": 114,
        "열": 8,
        "시간": [100] * 8,
    }
    assert gf.적_그림_장면("asset_monster_goblin.webp") is None  # 정지 그림
    assert gf.적_그림_장면("없는_그림.webp") is None


def test_베히모스_종족_그림이_장면정보로_움직인다():
    """#965에서 바꾼 종족의 그림 - 정지 그림인 로터스·덴드로이드 씨앗을 빼고 모두 장면이 여럿이다."""
    정지 = {"로터스", "덴드로이드 씨앗"}
    분류들 = {"텐타클", "GBL", "덴드로이드", "헌터"}
    대상 = {
        키: 몬스터["이미지"]
        for 키, 몬스터 in gf.몬스터목록.items()
        if 몬스터["분류"] in 분류들 and 키 not in 정지
    }
    assert len(대상) >= 20, sorted(대상)
    없는 = sorted(키 for 키, 그림 in 대상.items() if gf.적_그림_장면(그림) is None)
    assert not 없는, 없는
