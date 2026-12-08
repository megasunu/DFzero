"""도르니안 분류 2종 - 등록(분류·타입·크기·등급·역할군·능력치·패턴·그림 없음·도감),
종족:도르니안('공중'으로 시작, 공중이면 피격 명중굴림 불리점·하강이면 이점, 하강 공격 뒤 다음 자기 차례에 다시 공중,
공중에뜸 면역, 명중마다 건강내성 실패 시 공중에뜸), 특수패턴:도르니안 ex(하강 중 지면 돌진, 한 턴에 한 번).

패턴 데이터 값은 전수 골든(test_combat_monsters)이 본다. 여기는 규칙을 정확한 값으로 본다.
"""

import pytest

import gameflow as gf
from game.data.collection.collection_monster import 도감_출현장소
from game.system.combat import flow, hit, monster_actions, status, traits
from tests import support

_능력치 = ("근력", "민첩", "건강", "지능", "지혜", "매력")
# 이름: (적등급, 능력치, 특성)
기대값 = {
    "도르니안": ("일반", [16, 14, 16, 10, 10, 10], ["종족:도르니안"]),
    "도르니안 ex": (
        "엘리트",
        [18, 14, 18, 10, 10, 10],
        ["종족:도르니안", "특수패턴:도르니안 ex"],
    ),
}


def _버프(p):
    return {b["이름"]: b.get("지속턴") for b in p.get("버프") or []}


def _패턴로그(전투상태, 몬스터, 시작):
    return [
        x["패턴"]
        for x in 전투상태["로그"][시작:]
        if x.get("공격자") == 몬스터["이름"] and x.get("종류") == "타격"
    ]


@pytest.mark.parametrize("이름", list(기대값))
def test_도르니안_분류로_등록되고_1에서4는_속사포_5에서6은_하강_공격이다(이름):
    등급, 능력치, 특성 = 기대값[이름]
    m = gf.몬스터목록[이름]
    assert (m["분류"], m["타입"], m["크기"], m["적등급"], m["역할군"]) == (
        "도르니안",
        ["건물형", "복합체"],
        "대형",
        등급,
        "탱커",
    )
    assert [m[k] for k in _능력치] == 능력치
    assert m["특성"] == 특성
    속사포 = [m["패턴"][i] for i in (1, 2, 3, 4)]
    하강 = [m["패턴"][i] for i in (5, 6)]
    for 패턴 in 속사포:
        assert (패턴["이름"], 패턴["데미지"], 패턴["속성"], 패턴["공격타입"]) == (
            "속사포",
            "1d4+민첩보정치",
            "무속성",
            "관통",
        )
        assert 패턴["공격횟수"] == 2
    for 패턴 in 하강:
        assert (패턴["이름"], 패턴["데미지"], 패턴["속성"], 패턴["공격타입"]) == (
            "하강 공격",
            "1d12+근력보정치",
            "무속성",
            "타격",
        )
        assert (패턴["자신버프해제"], 패턴["자신버프획득"], 패턴["자신버프지속턴"]) == (
            "공중",
            "하강",
            1,
        )
    assert (
        m["이미지"]
        == {
            "도르니안": "asset_monster_dornier.webp",
            "도르니안 ex": "asset_monster_dornier_ex.webp",
        }[이름]
    )
    assert gf.적_그림_장면(m["이미지"]) is not None  # 움직이는 그림(#965)
    assert 도감_출현장소[이름] == "미정"


def test_전투가_시작되면_공중이고_공중에뜸에_면역이다():
    전투상태, [몬스터], _ = support.시험_전투(["도르니안"])
    assert _버프(몬스터) == {"공중": None}
    assert status.상태이상_면역(전투상태, 몬스터, "공중에뜸")


def _굴림_기록(monkeypatch):
    기록 = []

    def 가짜(이점=False, 불리=False):
        기록.append((이점, 불리))
        return 10

    monkeypatch.setattr(hit.dice_utils, "d20_굴림", 가짜)
    return 기록


def test_공중이면_피격_명중굴림에_불리점_하강이면_이점이다(monkeypatch):
    전투상태, [몬스터], 아군 = support.시험_전투(["도르니안"])
    기록 = _굴림_기록(monkeypatch)
    hit.명중_판정_계산(전투상태, 아군[0], 몬스터, "근력판정")
    몬스터["버프"] = [{"이름": "하강", "중첩": 1, "지속턴": 1}]
    hit.명중_판정_계산(전투상태, 아군[0], 몬스터, "근력판정")
    assert 기록 == [(False, True), (True, False)]


def test_하강_공격은_공중을_풀고_하강을_걸며_다음_자기_차례에_다시_공중이다(
    monkeypatch,
):
    전투상태, [몬스터], _ = support.시험_전투(["도르니안"])
    몬스터["원본"] = {**몬스터["원본"], "차수": 1}
    support.주사위고정(monkeypatch, 5)  # 패턴 5번 = 하강 공격
    전투상태["현재턴"] = 전투상태["참가자"].index(몬스터)
    시작 = len(전투상태["로그"])
    monster_actions.몬스터_턴_실행(전투상태, 몬스터)
    assert _패턴로그(전투상태, 몬스터, 시작) == ["하강 공격"]
    assert _버프(몬스터) == {"하강": 1}
    flow.턴_시작_처리(전투상태, 몬스터)
    assert _버프(몬스터) == {"공중": None}


def test_도르니안_ex는_하강_중이면_지면_돌진을_한_턴에_한_번만_쓴다(monkeypatch):
    전투상태, [몬스터], _ = support.시험_전투(["도르니안 ex"])
    몬스터["원본"] = {**몬스터["원본"], "차수": 3}
    support.주사위고정(monkeypatch, 5)  # 패턴은 늘 하강 공격
    전투상태["현재턴"] = 전투상태["참가자"].index(몬스터)
    시작 = len(전투상태["로그"])
    monster_actions.몬스터_턴_실행(전투상태, 몬스터)
    assert _패턴로그(전투상태, 몬스터, 시작) == ["하강 공격", "지면 돌진", "하강 공격"]


def test_보통_도르니안은_하강_중에도_지면_돌진이_없다():
    전투상태, [몬스터], 아군 = support.시험_전투(["도르니안"])
    몬스터["버프"] = [{"이름": "하강", "중첩": 1, "지속턴": 1}]
    assert traits.대체행동(전투상태, 몬스터, 아군) is None


def test_명중하면_건강내성_난이도_10_더하기_근력보정치에_실패한_대상이_공중에뜸이다(
    monkeypatch,
):
    전투상태, [몬스터], 아군 = support.시험_전투(["도르니안 ex"])
    정의 = gf.몬스터목록["도르니안 ex"]["패턴"][1]
    support.주사위고정(monkeypatch, 1)  # 명중굴림은 아래에서 고정, 내성굴림 1 = 실패
    monkeypatch.setattr(
        hit,
        "명중_판정_계산",
        lambda *a, **k: {
            "성공": True,
            "자연눈": 15,
            "치명타": False,
            "자동실패": False,
        },
    )
    시작 = len(전투상태["로그"])
    monster_actions.monster_patterns.몬스터_패턴_실행(전투상태, 몬스터, 정의, 아군[0])
    내성 = [
        x["내성"]
        for x in 전투상태["로그"][시작:]
        if "'종족:도르니안' 특성" in str(x.get("비고"))
    ]
    assert 내성 and all(v["DC"] == 14 for v in 내성)  # 근력 18 -> 보정치 4
    assert any(s["이름"] == "공중에뜸" for s in 아군[0]["상태이상"])
