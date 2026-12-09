"""GBL 분류 - GBL신도 9종: 등록(분류·등급·능력치·패턴 배치·그림·도감)과 몬스터 오라
(특수패턴:대주교 보호률·방어력 +2, 특수패턴:대사제 피격 명중 불리점), 수면단검의 건강내성 수면.

패턴 데이터 값은 전수 골든(test_combat_monsters)이 본다. 여기는 규칙을 정확한 값으로 본다.
"""

from pathlib import Path

import pytest

import gameflow as gf
from game.data.collection.collection_monster import 도감_출현장소
from game.system import monster_ai, rng
from game.system.combat import flow, monster_actions, status, traits
from tests import support

_그림폴더 = Path(__file__).parents[2] / "game" / "assets" / "monster"
_능력치 = ("근력", "민첩", "건강", "지능", "지혜", "매력")

# 이름: (적등급, 능력치, 그림, 특성)
_목록 = {
    "GBL 신도": ("일반", [12, 10, 10, 16, 14, 10], "gbl_believer_a", ["특수패턴:타락"]),
    "GBL 여신도": ("일반", [12, 10, 10, 16, 14, 10], "gbl_female_believer", []),
    "GBL교 신관": ("엘리트", [14, 10, 10, 18, 14, 10], "gbl_priest", []),
    "새벽의 전도사": (
        "엘리트",
        [14, 12, 10, 18, 14, 10],
        "dawn_preacher",
        ["돌연변이:수"],
    ),
    "황혼의 전도사": (
        "엘리트",
        [14, 12, 10, 18, 14, 10],
        "dusk_preacher",
        ["돌연변이:화"],
    ),
    "어둠의 전도사": (
        "엘리트",
        [14, 12, 10, 18, 14, 10],
        "dark_preacher",
        ["돌연변이:암"],
    ),
    "빛의 전도사": (
        "엘리트",
        [14, 12, 10, 18, 14, 10],
        "light_preacher",
        ["돌연변이:명"],
    ),
    "GBL 대사제": (
        "네임드",
        [14, 12, 12, 18, 14, 10],
        "gbl_cleric",
        ["돌연변이:암", "특수패턴:대사제"],
    ),
    "GBL 대주교": (
        "네임드",
        [14, 12, 12, 18, 14, 10],
        "gbl_bishop",
        ["돌연변이:명", "특수패턴:대주교"],
    ),
}


@pytest.mark.parametrize("이름", list(_목록))
def test_GBL_분류_인간형_중형_딜러로_등록된다(이름):
    등급, 능력치, 그림, 특성 = _목록[이름]
    m = gf.몬스터목록[이름]
    assert (m["분류"], m["타입"], m["크기"], m["역할군"], m["적등급"]) == (
        "GBL",
        ["인간형"],
        "중형",
        "딜러",
        등급,
    )
    assert [m[k] for k in _능력치] == 능력치
    assert m["특성"] == ["종족:인간"] + 특성
    assert m["이미지"] == f"asset_monster_{그림}.webp"
    assert (_그림폴더 / m["이미지"]).is_file()
    assert 도감_출현장소[이름] == (["신전 외곽"] if 이름 in _신전외곽 else "미정")
    assert m["드랍표"] == []


# 신전 외곽(D18)에 나오는 몬스터 - 도감 출현장소가 정해졌다
_신전외곽 = {
    "새벽의 전도사",
    "GBL 대주교",
    "GBL 대사제",
    "GBL 여신도",
    "GBL교 신관",
    "GBL 신도",
}


def test_쓰지_않는_신도_B와_아리안_그림은_지웠다():
    assert not (_그림폴더 / "asset_monster_gbl_believer_b.webp").exists()
    assert not (_그림폴더 / "asset_monster_split_personality_arian.webp").exists()


def _패턴이름(이름):
    return [gf.몬스터목록[이름]["패턴"][k]["이름"] for k in range(1, 7)]


def test_패턴_배치():
    찍기, 투척 = "단검 찍기", "단검 투척"
    assert _패턴이름("GBL 신도") == [찍기] * 6
    for 이름 in (
        "GBL 여신도",
        "GBL교 신관",
        "새벽의 전도사",
        "황혼의 전도사",
        "어둠의 전도사",
        "빛의 전도사",
    ):
        assert _패턴이름(이름) == [찍기] * 3 + [투척] * 3
    assert _패턴이름("GBL 대사제") == [찍기] * 2 + [투척] * 2 + ["수면단검"] * 2
    assert _패턴이름("GBL 대주교") == [찍기] * 2 + [투척] * 2 + ["번개 내리치기"] * 2


def test_단검_찍기와_투척과_번개():
    패턴 = gf.몬스터목록["GBL 여신도"]["패턴"]
    찍기, 투척 = 패턴[1], 패턴[4]
    assert (찍기["데미지"], 찍기["공격타입"], 찍기["명중률"], 찍기["속성"]) == (
        "1d6+근력보정치",
        "관통",
        "근력판정",
        "무속성",
    )
    assert (투척["데미지"], 투척["공격타입"], 투척["명중률"]) == (
        "1d6+민첩보정치",
        "관통",
        "민첩판정",
    )
    assert (투척["명중보너스"], 투척["데미지보너스"]) == (2, 2)
    번개 = gf.몬스터목록["GBL 대주교"]["패턴"][5]
    assert (번개["데미지"], 번개["속성"], 번개["공격타입"], 번개["명중률"]) == (
        "1d6+지능보정치",
        "명속성",
        "마법",
        "지능판정",
    )


@pytest.mark.parametrize(
    "이름,속성",
    [
        ("새벽의 전도사", "수속성"),
        ("황혼의 전도사", "화속성"),
        ("어둠의 전도사", "암속성"),
        ("빛의 전도사", "명속성"),
    ],
)
def test_전도사의_공격은_모두_돌연변이_속성이다(이름, 속성):
    assert {p["속성"] for p in gf.몬스터목록[이름]["패턴"].values()} == {속성}


def _참가자(전투상태, 이름):
    return next(p for p in 전투상태["참가자"] if p["이름"].startswith(이름))


def test_대주교_오라는_자신을_포함한_GBL_아군의_보호률과_방어력을_2씩_올린다():
    전투상태, _, _ = support.시험_전투(["GBL 대주교", "GBL 신도", "로터스의 꼭두각시"])
    대주교 = _참가자(전투상태, "GBL 대주교")
    신도 = _참가자(전투상태, "GBL 신도")
    꼭두각시 = _참가자(전투상태, "로터스의 꼭두각시")
    for 대상 in (대주교, 신도):
        assert traits.특성_수치(전투상태, 대상, "보호률") == 2
        assert traits.특성_수치(전투상태, 대상, "방어력") == 2
    # 분류가 GBL이 아니면 받지 않는다
    assert traits.특성_수치(전투상태, 꼭두각시, "방어력") == 0
    # 대주교가 쓰러지면 사라진다
    대주교["생존"] = False
    assert traits.특성_수치(전투상태, 신도, "보호률") == 0


def test_대주교_오라는_두_마리여도_한_번만_센다():
    전투상태, _, _ = support.시험_전투(["GBL 대주교", "GBL 대주교", "GBL 신도"])
    신도 = _참가자(전투상태, "GBL 신도")
    assert traits.특성_수치(전투상태, 신도, "방어력") == 2


def test_대사제_오라는_GBL_아군을_치는_공격에_명중_불리점을_준다():
    전투상태, _, _ = support.시험_전투(["GBL 대사제", "GBL 신도", "로터스의 꼭두각시"])
    대사제 = _참가자(전투상태, "GBL 대사제")
    신도 = _참가자(전투상태, "GBL 신도")
    꼭두각시 = _참가자(전투상태, "로터스의 꼭두각시")
    assert status.특성_플래그(전투상태, 대사제, "회피이점")
    assert status.특성_플래그(전투상태, 신도, "회피이점")
    assert not status.특성_플래그(전투상태, 꼭두각시, "회피이점")
    대사제["생존"] = False
    assert not status.특성_플래그(전투상태, 신도, "회피이점")


def test_수면단검이_맞고_건강내성에_실패하면_잠든다(monkeypatch):
    전투상태, 적, 아군 = support.시험_전투(["GBL 대사제"])
    몬스터 = 적[0]
    수면단검 = 몬스터["원본"]["패턴"][5]
    monkeypatch.setattr(monster_ai, "행동_선택", lambda p: 수면단검)
    굴림 = iter([20])  # 첫 굴림(명중)만 20, 나머지(피해·내성)는 가장 낮게
    monkeypatch.setattr(rng.주사위, "randint", lambda a, b: next(굴림, a))
    전투상태["현재턴"] = 전투상태["참가자"].index(몬스터)
    flow.턴_시작_처리(전투상태, 몬스터)
    monster_actions.몬스터_턴_실행(전투상태, 몬스터)
    잠든 = [p for p in 아군 if any(s["이름"] == "수면" for s in p["상태이상"])]
    assert len(잠든) == 1
