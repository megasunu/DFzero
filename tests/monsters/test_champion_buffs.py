"""챔피언 버프 2단계 - 턴 시작 회복·수면, 캐스팅 생략, 인챈트, 공격시 상태이상, 분해, 흡혈, 궤도, 감염, 흡입,
상태변화 내성 이점, 가속-이동·가속-기상."""

import pytest

import gameflow as gf
from game.data.buff.status_effects import 상태이상목록
from game.data.monster import monster_title
from game.system import rng
from game.system.combat import (
    damage,
    element,
    flow,
    formula,
    hit_effects,
    monster_actions,
    monster_patterns,
    stats,
    status,
    traits,
)
from game.system.combat import trait_triggers
from tests.support import 새게임, 전투_열기


def _챔피언(이름="고블린", 버프=()):
    return {
        "이름": 이름,
        "칭호": "챔피언",
        "돌연변이": "돌연변이",
        "챔피언버프": list(버프),
    }


def _전투(몬스터들):
    rng.시드(3)
    상태 = 새게임()
    전투_열기(상태, 몬스터들)
    return 상태, 상태["전투상태"]


def _주사위(monkeypatch, 값):
    """d20/XdY 굴림을 값으로 고정(값이 범위를 넘으면 최대치)."""
    monkeypatch.setattr(rng.주사위, "randint", lambda a, b: min(max(a, 값), b))


def _최대HP(전투상태, p):
    return formula.올림(stats.유효_최대HP(전투상태, p))


def _아군(상태):
    return [p for p in gf.아군_목록(상태) if p["생존"]]


def _걸린(p, 이름):
    return next((i for i in p["상태이상"] if i["이름"] == 이름), None)


# ---------------------------------------------------------------- 뽑기목록


def test_2단계_버프가_모두_뽑기목록에_있다():
    새것 = {
        "가속-이동",
        "가속-기상",
        "가속-캐스팅",
        "가속-HP회복",
        "회복",
        "인챈트-화속성",
        "인챈트-수속성",
        "인챈트-명속성",
        "인챈트-암속성",
        "분해",
        "흡혈",
        "궤도",
        "감염",
        "흡입",
        "잠재움",
        "강화-상태변화저항",
    } | {f"공격시 {n}" for n in monster_title.챔피언_공격시_상태이상}
    assert 새것 <= set(monster_title.챔피언버프_뽑기목록)
    assert len(monster_title.챔피언_공격시_상태이상) == 13


# ---------------------------------------------------------------- 가속


def test_가속_이동은_우선도_1이다():
    상태, 전투상태 = _전투([_챔피언(), _챔피언(버프=["가속-이동"])])
    a, b = sorted(gf.적_목록(상태), key=lambda p: len(p["원본"]["챔피언버프"]))
    assert stats.유효_우선도(전투상태, b) == stats.유효_우선도(전투상태, a) + 1


def test_가속_기상은_넘어짐에_걸리지_않는다():
    상태, 전투상태 = _전투([_챔피언(버프=["가속-기상"])])
    assert status.상태이상_면역(전투상태, gf.적_목록(상태)[0], "넘어짐")


@pytest.mark.parametrize(
    "종류, 버프, 시작함",
    [
        ("차징", (), True),
        ("차징", ("가속-캐스팅",), True),  # 차징은 가속-캐스팅이어도 한다
        ("캐스팅", (), True),
        ("캐스팅", ("가속-캐스팅",), False),
    ],
)
def test_가속_캐스팅은_캐스팅_패턴만_바로_쓰고_차징은_한다(
    monkeypatch, 종류, 버프, 시작함
):
    상태, 전투상태 = _전투([_챔피언("라키우스", 버프)])
    챔피언 = gf.적_목록(상태)[0]
    패턴들 = 챔피언["원본"]["패턴"]
    번호 = next(k for k, p in 패턴들.items() if p.get("이름") == "심장 찌르기")
    if (
        종류 == "캐스팅"
    ):  # 지금 몬스터 캐스팅 패턴이 없어 심장 찌르기를 캐스트로 바꿔 본다
        패턴 = {k: v for k, v in 패턴들[번호].items() if k != "차지"}
        monkeypatch.setitem(패턴들, 번호, 패턴 | {"캐스트": {"이니셔티브": -5}})
    _주사위(monkeypatch, 번호)  # 패턴 고르기 d6
    monster_actions.몬스터_턴_실행(전투상태, 챔피언)
    글 = [str(항목.get("비고", "")) for 항목 in 전투상태["로그"]]
    assert any(f"심장 찌르기 {종류}을 시작했다" in g for g in 글) == 시작함


def test_가속_HP회복은_턴_시작에_차수d6_건강보정치를_회복한다(monkeypatch):
    상태, 전투상태 = _전투([_챔피언(버프=["가속-HP회복"])])
    챔피언 = gf.적_목록(상태)[0]
    챔피언["현재HP"] = 1
    _주사위(monkeypatch, 6)
    flow.턴_시작_처리(전투상태, 챔피언)
    건강 = (챔피언["원본"]["건강"] - 10) // 2
    assert 챔피언["현재HP"] == min(1 + 6 + 건강, _최대HP(전투상태, 챔피언))


def test_회복은_턴_시작에_최대체력_20퍼센트를_회복한다():
    상태, 전투상태 = _전투([_챔피언(버프=["회복"])])
    챔피언 = gf.적_목록(상태)[0]
    챔피언["현재HP"] = 1
    flow.턴_시작_처리(전투상태, 챔피언)
    assert 챔피언["현재HP"] == 1 + formula.올림(_최대HP(전투상태, 챔피언) * 0.2)


def test_잠재움은_턴_시작에_무작위_적_하나를_내성_없이_1턴_재운다():
    상태, 전투상태 = _전투([_챔피언(버프=["잠재움"])])
    flow.턴_시작_처리(전투상태, gf.적_목록(상태)[0])
    잠든 = [p for p in _아군(상태) if _걸린(p, "수면")]
    assert len(잠든) == 1
    assert _걸린(잠든[0], "수면")["지속턴"] == 1


# ---------------------------------------------------------------- 공격


@pytest.mark.parametrize("속성", ["화속성", "수속성", "명속성", "암속성"])
def test_인챈트는_공격에_속성을_더하고_속성강화_2다(속성):
    상태, 전투상태 = _전투([_챔피언(버프=[f"인챈트-{속성}"])])
    챔피언 = gf.적_목록(상태)[0]
    assert traits.특성_문자열_변동값_목록(전투상태, 챔피언, "공격속성추가") == [속성]
    아군 = _아군(상태)[0]
    assert element.속성_최종배율(전투상태, 챔피언, 아군, 속성) == pytest.approx(
        element.속성_최종배율(
            전투상태, gf.적_목록(_전투([_챔피언()])[0])[0], 아군, 속성
        )
        + 0.2
    )


@pytest.mark.parametrize("몬스터", ["청동 골렘", "로터스"])
def test_인챈트는_명중에_이어지는_공격에도_붙는다(monkeypatch, 몬스터):
    상태, 전투상태 = _전투([_챔피언(몬스터, ["인챈트-화속성"])])
    챔피언, 아군 = gf.적_목록(상태)[0], _아군(상태)[0]
    아군["현재HP"] = 9999
    패턴 = next(
        v
        for v in 챔피언["원본"]["패턴"].values()
        if isinstance(v, dict) and "명중시추가공격" in v
    )
    _주사위(monkeypatch, 19)
    속성들 = _친_속성들(monkeypatch)
    monster_patterns.몬스터_패턴_실행(
        전투상태, 챔피언, element.공격속성_더하기(전투상태, 챔피언, 패턴), 아군
    )
    assert len(속성들) >= 2
    assert all("화속성" in s for s in 속성들), 속성들


def test_인챈트는_시우스의_버프_반응_찌르기에도_붙는다(monkeypatch):
    상태, 전투상태 = _전투([_챔피언("오라헌터 시우스", ["인챈트-화속성"])])
    아군 = _아군(상태)[0]
    아군["현재HP"] = 9999
    _주사위(monkeypatch, 19)
    속성들 = _친_속성들(monkeypatch)
    monster_actions.버프스킬_반응(전투상태, 아군)
    assert 속성들 and all("화속성" in s for s in 속성들), 속성들


def _친_속성들(monkeypatch):
    """몬스터 패턴이 명중할 때마다 그 속성 칸을 모으는 리스트."""
    모음 = []
    원래 = hit_effects.피격_처리

    def 기록(*인수, **키워드):
        모음.append(키워드.get("속성") or [])
        return 원래(*인수, **키워드)

    monkeypatch.setattr(hit_effects, "피격_처리", 기록)
    return 모음


@pytest.mark.parametrize("이름", list(monster_title.챔피언_공격시_상태이상))
def test_공격시_상태이상은_건강내성_실패면_분류별_지속턴으로_건다(monkeypatch, 이름):
    상태, 전투상태 = _전투([_챔피언(버프=[f"공격시 {이름}"])])
    챔피언, 아군 = gf.적_목록(상태)[0], _아군(상태)[0]
    _주사위(monkeypatch, 1)  # 내성 실패
    trait_triggers.특성_공격명중시_발동(전투상태, 챔피언, 아군)
    기대 = {"지속피해형": 3, "약화CC": 2, "무력화CC": 1}[상태이상목록[이름]["분류"]]
    assert _걸린(아군, 이름) is not None
    assert _걸린(아군, 이름)["지속턴"] == 기대


def test_공격시_상태이상은_내성에_성공하면_걸리지_않는다(monkeypatch):
    상태, 전투상태 = _전투([_챔피언(버프=["공격시 중독"])])
    챔피언, 아군 = gf.적_목록(상태)[0], _아군(상태)[0]
    _주사위(monkeypatch, 20)
    trait_triggers.특성_공격명중시_발동(전투상태, 챔피언, 아군)
    assert _걸린(아군, "중독") is None


def test_분해는_명중하면_대상_최대체력_10퍼센트를_더_준다():
    상태, 전투상태 = _전투([_챔피언(버프=["분해"])])
    챔피언, 아군 = gf.적_목록(상태)[0], _아군(상태)[0]
    전 = 아군["현재HP"]
    trait_triggers.특성_공격명중시_발동(전투상태, 챔피언, 아군)
    assert 전 - 아군["현재HP"] == formula.올림(_최대HP(전투상태, 아군) * 0.1)


def test_분해_피해도_적의_공격이라_무적과_넨가드가_막는다():
    상태, 전투상태 = _전투([_챔피언(버프=["분해"])])
    챔피언, 아군 = gf.적_목록(상태)[0], _아군(상태)[0]
    전 = 아군["현재HP"]
    아군["상태이상"].append({"이름": "무적", "지속턴": 1})
    trait_triggers.특성_공격명중시_발동(전투상태, 챔피언, 아군)
    assert 아군["현재HP"] == 전
    아군["상태이상"].clear()
    아군["버프"].append({"이름": "넨가드", "중첩": 1, "공용임시생명력": 100})
    trait_triggers.특성_공격명중시_발동(전투상태, 챔피언, 아군)
    assert 아군["현재HP"] == 전


def test_흡혈은_입힌_피해의_20퍼센트를_회복한다():
    상태, 전투상태 = _전투([_챔피언(버프=["흡혈"])])
    챔피언, 아군 = gf.적_목록(상태)[0], _아군(상태)[0]
    챔피언["현재HP"] = 1
    최종 = damage.피해_적용(전투상태, 아군, 10, 공격측=챔피언, 피해감소무시=True)
    assert 최종 > 0
    assert 챔피언["현재HP"] == 1 + formula.올림(최종 * 0.2)


def test_궤도는_명중_이점이다():
    상태, 전투상태 = _전투([_챔피언(버프=["궤도"])])
    assert status.특성_플래그(전투상태, gf.적_목록(상태)[0], "명중이점")


def test_감염은_때린_상대를_건강내성_실패면_3턴_중독시킨다(monkeypatch):
    상태, 전투상태 = _전투([_챔피언(버프=["감염"])])
    챔피언, 아군 = gf.적_목록(상태)[0], _아군(상태)[0]
    _주사위(monkeypatch, 1)
    trait_triggers.특성_피격시_발동(전투상태, 아군, 챔피언)
    assert _걸린(아군, "중독")["지속턴"] == 3
    assert all(_걸린(p, "중독") is None for p in _아군(상태)[1:])


def test_흡입은_라운드가_끝나면_적_전체에_차수d4를_준다(monkeypatch):
    상태, 전투상태 = _전투([_챔피언(버프=["흡입"])])
    _주사위(monkeypatch, 4)
    전 = {p["id"]: p["현재HP"] for p in _아군(상태)}
    assert trait_triggers.특성_라운드종료시_발동(전투상태)
    for p in _아군(상태):
        방어 = stats.유효_방어력(전투상태, p)
        assert 전[p["id"]] - p["현재HP"] == damage.최종피해_계산(
            4, 방어, stats.유효_보호률(전투상태, p)
        ), p["이름"]


def test_흡입이_없으면_라운드_끝_특성피해도_없다():
    상태, 전투상태 = _전투([_챔피언()])
    assert not trait_triggers.특성_라운드종료시_발동(전투상태)


def test_강화_상태변화저항은_상태변화_내성굴림에_이점이다():
    상태, 전투상태 = _전투([_챔피언(버프=["강화-상태변화저항"]), _챔피언()])
    b, a = sorted(gf.적_목록(상태), key=lambda p: len(p["원본"]["챔피언버프"]))
    for 이름 in ("출혈", "암흑", "기절"):
        assert traits.상태이상_내성이점(전투상태, a, 이름)
        assert not traits.상태이상_내성이점(전투상태, b, 이름)
    assert not traits.상태이상_내성이점(전투상태, a, "축복")
