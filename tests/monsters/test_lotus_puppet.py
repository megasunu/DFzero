"""APC 분류 - 로터스의 꼭두각시: 등록(분류·패턴 배치·그림)과 특성 "로터스의 꼭두각시"
(혼란 면역, 명중·데미지보너스 +2), 공참타의 건강내성 공중에뜸.

패턴 데이터 값은 전수 골든(test_combat_monsters)이 본다. 여기는 규칙을 정확한 값으로 본다.
"""

from pathlib import Path

import gameflow as gf
from game.data.collection.collection_monster import 도감_출현장소
from game.system import monster_ai, rng
from game.system.combat import flow, monster_actions, monster_patterns, status, traits
from tests import support

이름 = "로터스의 꼭두각시"
_그림폴더 = Path(__file__).parents[2] / "game" / "assets" / "monster"


def _전장():
    전투상태, 적, 아군 = support.시험_전투([이름])
    return 전투상태, 적[0], 아군


def test_APC_분류로_등록되고_패턴은_1에서5_순백의_칼날_6_공참타다():
    m = gf.몬스터목록[이름]
    assert (m["분류"], m["타입"], m["크기"], m["역할군"], m["적등급"]) == (
        "APC",
        ["인간형"],
        "중형",
        "탱커",
        "일반",
    )
    assert [m[k] for k in ("근력", "민첩", "건강", "지능", "지혜", "매력")] == [
        14,
        8,
        10,
        16,
        6,
        10,
    ]
    assert m["특성"] == ["로터스의 꼭두각시"]
    assert "무기" not in m
    패턴 = m["패턴"]
    assert [패턴[k]["이름"] for k in range(1, 7)] == ["순백의 칼날"] * 5 + ["공참타"]
    칼날, 공참타 = 패턴[1], 패턴[6]
    assert (칼날["데미지"], 칼날["속성"], 칼날["명중률"]) == (
        "1d8+지능보정치",
        "명속성",
        "지능판정",
    )
    assert (공참타["데미지"], 공참타["명중률"]) == ("1d8+근력보정치", "근력판정")
    효과 = 공참타["효과"]
    assert (효과["이름"], 효과["내성"], 효과["난이도"]) == (
        "공중에뜸",
        "건강",
        "10+근력보정치",
    )
    assert (_그림폴더 / m["이미지"]).is_file()
    assert 도감_출현장소[이름] == ["신전 외곽"]


def test_혼란에_걸리지_않는다():
    전투상태, 몬스터, _ = _전장()
    assert status.상태이상_면역(전투상태, 몬스터, "혼란")


def test_명중보너스와_데미지보너스가_2씩_오른다():
    전투상태, 몬스터, _ = _전장()
    assert traits.특성_수치(전투상태, 몬스터, "명중보너스") == 2
    assert traits.특성_수치(전투상태, 몬스터, "데미지보너스") == 2
    # 탱커 역할군의 데미지보너스 -1이 더해진다(monster_format.py 역할군공식)
    assert monster_patterns.몬스터_데미지보너스(전투상태, 몬스터) == 2 - 1


def test_공참타가_맞고_건강내성에_실패하면_공중에_뜬다(monkeypatch):
    전투상태, 몬스터, 아군 = _전장()
    공참타 = 몬스터["원본"]["패턴"][6]
    monkeypatch.setattr(monster_ai, "행동_선택", lambda p: 공참타)
    굴림 = iter([20])  # 첫 굴림(명중)만 20, 나머지(피해·내성)는 가장 낮게
    monkeypatch.setattr(rng.주사위, "randint", lambda a, b: next(굴림, a))
    전투상태["현재턴"] = 전투상태["참가자"].index(몬스터)
    flow.턴_시작_처리(전투상태, 몬스터)
    monster_actions.몬스터_턴_실행(전투상태, 몬스터)
    뜬 = [p for p in 아군 if any(s["이름"] == "공중에뜸" for s in p["상태이상"])]
    assert len(뜬) == 1
