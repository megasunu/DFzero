"""스스로 움직이는 차례와 쓰러짐 - 인형·만취의 행동불가, 공중에 뜬 시전자의 소환수·지속공격, 빼앗은 버프의 겹침,
쓰러진 공격자와 쓰러진 대상, 은신한 아군을 노리는 몬스터."""

import pytest

from game.controller import ctl_battle
from game.system import rng, skill_system
from game.system.combat import (
    control,
    damage,
    flow,
    hit,
    monster_actions,
    monster_patterns,
    stats,
    trait_triggers,
    traits,
)
import gameflow as gf
import support

_쉼 = {1: {"이름": "쉼", "타입": "무행동"}}


def _전투(파티, 몬스터들=("타우 아미",), 레벨=1, 전직=None, 인형=None):
    """몬스터는 쉬기만 하고 모두 HP가 넉넉한 전투 - (상태, 전투상태)."""
    상태 = support.새게임([("", 직업) for 직업 in 파티])
    for c in 상태["파티"]["파티원"]:
        if 레벨 > 1:
            support.성장(상태, c, 레벨, 전직=전직)
    if 인형:
        상태["파티"]["인형"] = ctl_battle.인형_만들기(상태, 인형)
    gf.전투_시작(상태, list(몬스터들), 레벨=2, 차수=1)
    support.반응_처리(상태)
    전투상태 = 상태["전투상태"]
    for p in 전투상태["참가자"]:
        p["현재HP"] = p["기본최대HP"] = 9999
        if p["진영"] == "적":
            p["원본"] = dict(p["원본"], 패턴=_쉼)
    return 상태, 전투상태


def _편(전투상태, 진영):
    return [p for p in 전투상태["참가자"] if p["진영"] == 진영]


def _차례까지(전투상태, 참가자):
    for _ in range(20):
        if skill_system.다음_턴(전투상태) is 참가자:
            return
    raise AssertionError("차례가 오지 않았다")


@pytest.mark.parametrize("상태이름", ["기절", "수면", "빙결"])
@pytest.mark.parametrize("인형이름", ["28호", "아라드의 흔한 귀검사"])
def test_인형도_1턴_행동불가면_한_차례를_쉰다(인형이름, 상태이름):
    상태, 전투상태 = _전투(["귀검사"], 인형=인형이름)
    인형 = next(p for p in 전투상태["참가자"] if p.get("인형"))
    인형["상태이상"].append({"이름": 상태이름, "지속턴": 1})
    적 = _편(전투상태, "적")[0]
    for 때림 in (False, True):  # 막힌 차례, 그다음 차례
        _차례까지(전투상태, 인형)
        rng.시드(4)
        전투상태["로그"].clear()
        ctl_battle.인형_턴(상태, 인형)
        assert bool(전투상태["로그"]) == 때림
        assert 때림 or 적["현재HP"] == 9999


def test_만취_수면은_이번_턴을_넣어_굴린_턴만큼만_막는다(monkeypatch):
    상태, 전투상태 = _전투(["귀검사"])
    a = _편(전투상태, "아군")[0]
    a["상태이상"].append({"이름": "만취"})
    monkeypatch.setattr(rng.주사위, "randint", lambda x, y: min(max(3, x), y))
    굴림 = iter([0.0])
    monkeypatch.setattr(rng.확률, "random", lambda: next(굴림, 0.9))
    전투상태["로그"].clear()
    남은행동 = []
    for _ in range(4):
        _차례까지(전투상태, a)
        남은행동.append(a["행동자원"]["일반행동"])
        ctl_battle._만취_턴(상태, a)
    행동들 = [
        x["행동"] for x in 전투상태["로그"] if x.get("행동", "").startswith("만취")
    ]
    assert 행동들[:3] == [
        "만취 - 곯아떨어졌다(수면 3턴)",
        "만취 - 잠들어 있다",
        "만취 - 잠들어 있다",
    ]
    assert "잠" not in 행동들[3]  # 네 번째 차례에는 행동이 남아 있다
    assert 남은행동 == [1, 0, 0, 1]


def test_만취는_캐스팅을_쏜_차례에_한_번_더_행동하지_않는다(monkeypatch):
    상태, 전투상태 = _전투(["마법사"], 레벨=8, 전직="엘리멘탈마스터")
    a, 적 = _편(전투상태, "아군")[0], _편(전투상태, "적")[0]
    a["원본"]["보유스킬"].append("보이드")
    a["현재MP"] = 500
    a["상태이상"].append({"이름": "만취"})
    while flow.현재_턴_참가자(전투상태) is not 적:
        skill_system.다음_턴(전투상태)
    전투상태["현재턴_행동완료"] = True
    monkeypatch.setattr(rng.확률, "random", lambda: 0.9)
    monkeypatch.setattr(ctl_battle, "_만취_스킬후보", lambda *_: ["보이드"])
    monkeypatch.setattr(rng.대상, "choice", lambda 목록: 목록[-1])
    monkeypatch.setattr(ctl_battle, "조종없이_최대라운드", 0)
    전투상태["로그"].clear()
    gf.턴_넘기기(상태)
    차례 = [x for x in 전투상태["로그"] if x.get("종류") == "행동"]
    만취 = [x for x in 차례 if x["행동"].startswith("만취")]
    assert [x["행동"] for x in 만취] == ["만취 - 보이드"]
    assert any(x.get("종류") == "지속공격등록" for x in 전투상태["로그"])


def _보이드(상태, 시전자, 적):
    정의 = 상태["스킬데이터모음"]["보이드"]
    적["상태이상"].append(
        {
            "이름": "보이드",
            "종류": "지속공격",
            "지속턴": 9,
            "시전자id": 시전자["id"],
            "출처스킬": dict(정의["지속공격"]),
            "출처타입": 정의["타입"],
        }
    )


@pytest.mark.parametrize("상태이름", ["기절", "공중에뜸"])
def test_공중에_뜬_차례에도_소환수와_지속공격은_나간다(상태이름):
    상태, 전투상태 = _전투(["마법사"], 레벨=8, 전직="소환사")
    a, 적 = _편(전투상태, "아군")[0], _편(전투상태, "적")[0]
    skill_system.이름있는효과_부여(전투상태, a, "고블린소환", 시전자=a)
    _보이드(상태, a, 적)
    _차례까지(전투상태, 적)
    a["상태이상"].append({"이름": 상태이름, "지속턴": 1})
    if (
        상태이름 == "공중에뜸"
    ):  # 맡겨 둔 추가공격은 행동불가면 끊긴다(기절은 전부터 그랬다)
        a["다음턴추가공격"] = [{"대상id": 적["id"], "원소": {"이름": "시험"}}]
    전투상태["로그"].clear()
    _차례까지(전투상태, 적)
    스킬들 = [x.get("스킬") for x in 전투상태["로그"]]
    assert "보이드" in 스킬들
    assert any("고블린의" in (s or "") for s in 스킬들)
    assert "다음턴추가공격" not in a


def test_자기_차례에_쓰러진_시전자의_소환수와_지속공격은_없다():
    상태, 전투상태 = _전투(["마법사", "마법사"], 레벨=8, 전직="소환사")
    a, 적 = _편(전투상태, "아군")[0], _편(전투상태, "적")[0]
    skill_system.이름있는효과_부여(전투상태, a, "고블린소환", 시전자=a)
    _보이드(상태, a, 적)
    전투상태["현재턴"] = 전투상태["참가자"].index(a)
    damage.피해_적용(전투상태, a, 10**6, 피해감소무시=True)
    skill_system.다음_턴(전투상태)
    assert 적["현재HP"] == 9999


def test_빼앗은_버프가_중첩되지_않는_버프면_겹치지_않는다():
    _, 전투상태 = _전투(["귀검사", "격투가", "거너"])
    왕, 아군 = _편(전투상태, "적")[0], _편(전투상태, "아군")
    왕["원본"] = dict(왕["원본"], 특성=["공어의 왕"])
    for p, 턴 in zip(아군, (2, 5, 3)):
        skill_system.이름있는효과_부여(
            전투상태, p, "보호률증가", 지속턴오버라이드=턴, 시전자=p
        )
        skill_system.이름있는효과_부여(전투상태, p, "근력증가", 시전자=p)
        monster_patterns.버프_강탈(전투상태, 왕, p)
        assert not p["버프"]
    이름들 = [b["이름"] for b in 왕["버프"]]
    assert 이름들.count("보호률증가") == 1
    assert 이름들.count("근력증가") == 3  # 중첩되는 버프는 전처럼 쌓인다
    assert next(b for b in 왕["버프"] if b["이름"] == "보호률증가")["지속턴"] == 5
    assert stats.유효_보호률(전투상태, 왕) == 5  # 전에는 15라 피해가 0이었다


def _늘_명중(monkeypatch):
    판정 = {"성공": True, "치명타": False, "자동실패": False, "자연눈": 15}
    monkeypatch.setattr(hit, "명중_판정", lambda *_, **__: dict(판정))


def _반격에_쓰러지게(monkeypatch, 공격자):
    """공격자가 처음 피해를 주면 나선의 넨 반격처럼 그 자리에서 쓰러진다."""
    원래 = damage.나선의넨_반격

    def 반격(전투상태, 대상, 때린쪽):
        원래(전투상태, 대상, 때린쪽)
        if 때린쪽 is 공격자:
            공격자["생존"], 공격자["현재HP"] = False, 0

    monkeypatch.setattr(damage, "나선의넨_반격", 반격)


@pytest.mark.parametrize("종류", ["횟수", "다중", "내성", "턴종료"])
def test_몬스터가_공격_도중_반격에_쓰러지면_남은_타격은_없다(monkeypatch, 종류):
    몬스터 = ["굴 구위시" if 종류 == "턴종료" else "타우 아미"]
    _, 전투상태 = _전투(["귀검사", "격투가"], 몬스터)
    m, 아군 = _편(전투상태, "적")[0], _편(전투상태, "아군")
    _늘_명중(monkeypatch)
    _반격에_쓰러지게(monkeypatch, m)
    패턴 = {"이름": "시험", "명중률": "근력판정", "데미지": "50", "공격횟수": 3}
    if 종류 == "횟수":
        monster_patterns.몬스터_패턴_실행(전투상태, m, 패턴, 아군[0])
    elif 종류 == "다중":
        monster_patterns.몬스터_패턴_실행_다중(전투상태, m, 패턴, 아군)
    elif 종류 == "내성":
        포효 = {"이름": "포효", "실패시데미지": "50"}
        monster_patterns.몬스터_내성패턴_실행(전투상태, m, 포효, 아군)
    else:
        정의 = {
            "분류": "몬스터특성",
            "발동조건": "턴종료시",
            "효과": {"종류": "데미지", "타겟": "적전체", "데미지": "50"},
        }
        monkeypatch.setattr(traits, "특성_정의목록", lambda *_: [("시험", 정의)])
        trait_triggers.특성_턴종료시_발동(전투상태, m)
    assert sum(p["현재HP"] < 9999 for p in 아군) == 1
    assert sum(9999 - p["현재HP"] for p in 아군) < 100


def test_다단_공격은_쓰러진_대상을_더_치지_않는다(monkeypatch):
    상태, 전투상태 = _전투(["거너"], ["타우 아미", "타우 아미"], 레벨=8, 전직="레인저")
    p, 적 = _편(전투상태, "아군")[0], _편(전투상태, "적")[0]
    _늘_명중(monkeypatch)
    적["현재HP"] = 1
    적["상태이상"].append({"이름": "감전", "지속턴": 3, "중첩": 1})
    전투상태["현재턴"] = 전투상태["참가자"].index(p)
    flow.턴_시작_처리(전투상태, p)
    p["현재MP"] = 100
    전투상태["로그"].clear()
    결과 = skill_system.스킬_실행(
        전투상태, p, "원!투!", 상태["스킬데이터모음"]["원!투!"], 중심대상=적
    )
    assert not 적["생존"]
    assert sum(t.get("대상") == 적["이름"] for t in 결과["타격"]) == 1
    assert not any(x.get("공격자") == "감전" for x in 전투상태["로그"])


@pytest.mark.parametrize("상황", ["홀딩", "출혈"])
def test_쓰러진_몬스터는_기상_충격파를_쓰지_않는다(상황):
    _, 전투상태 = _전투(["귀검사", "격투가"], ["굴 구위시", "타우 아미"])
    m = next(p for p in 전투상태["참가자"] if p["이름"] == "굴 구위시")
    아군 = _편(전투상태, "아군")
    m["현재HP"] = 1
    if 상황 == "홀딩":  # 차례 시작에 홀딩 피해로 쓰러지고, 같은 때 넘어짐이 끝난다
        m["상태이상"].append({"이름": "넘어짐", "지속턴": 1})
        control.홀딩_걸기(전투상태, 아군[0], m, "시험", 50)
    else:
        m["상태이상"] += [{"이름": "출혈", "지속턴": 3, "중첩": 1} for _ in range(3)]
    전투상태["로그"].clear()
    for _ in range(8):
        if not m["생존"]:
            break
        skill_system.다음_턴(전투상태)
    if 상황 == "출혈":
        assert sum(x.get("공격자") == "출혈" for x in 전투상태["로그"]) == 1
    assert not any("충격파" in str(x.get("비고")) for x in 전투상태["로그"])
    assert all(p["현재HP"] == 9999 for p in 아군)


def test_약자와_강자를_고르는_패턴과_도발도_은신한_아군을_고르지_않는다():
    _, 전투상태 = _전투(["귀검사", "격투가"])
    m, 아군 = _편(전투상태, "적")[0], _편(전투상태, "아군")
    m["상태이상"].append({"이름": "도발", "지속턴": 3, "시전자id": 아군[0]["id"]})
    assert monster_actions.도발_대상(전투상태, m, 아군) is 아군[0]
    아군[0]["상태이상"].append({"이름": "은신", "지속턴": None})
    assert monster_actions.도발_대상(전투상태, m, 아군) is None
    for 쪽 in ("약자", "강자"):
        assert monster_actions.우선순위_대상들(전투상태, m, 아군, {"대상우선": 쪽}) == [
            아군[1]
        ]
    아군[1]["상태이상"].append({"이름": "은신", "지속턴": None})  # 모두 은신이면 그대로
    assert (
        len(monster_actions.우선순위_대상들(전투상태, m, 아군, {"대상우선": "약자"}))
        == 2
    )


def test_몬스터의_다음_공격단계는_앞_단계에_쓰러진_아군을_치지_않는다(monkeypatch):
    _, 전투상태 = _전투(["귀검사", "격투가"])
    m, 아군 = _편(전투상태, "적")[0], _편(전투상태, "아군")
    _늘_명중(monkeypatch)
    아군[0]["현재HP"] = 1
    단계 = {"타겟": "적단일", "명중률": "근력판정", "데미지": "50"}
    패턴 = {"이름": "시험", "공격단계1": 단계, "공격단계2": 단계}
    m["원본"] = dict(m["원본"], 패턴={1: 패턴}, 특성=[], 차수=1)
    아군[1]["상태이상"].append({"이름": "은신", "지속턴": None})  # 귀검사만 고른다
    전투상태["로그"].clear()
    monster_actions.몬스터_턴_실행(전투상태, m)
    assert not 아군[0]["생존"]
    assert sum(x.get("패턴") == "시험" for x in 전투상태["로그"]) == 1


def test_쓰러진_대상의_지속공격은_나가지도_받기를_묻지도_않는다():
    상태, 전투상태 = _전투(
        ["마법사"], ["타우 아미", "타우 아미"], 레벨=8, 전직="소환사"
    )
    a, 적 = _편(전투상태, "아군")[0], _편(전투상태, "적")[0]
    _보이드(상태, a, 적)
    적["상태이상"][-1]["출처스킬"]["턴시작반응받기"] = True
    적["상태이상"][-1]["총회차"] = 3
    damage.피해_적용(전투상태, 적, 10**6, 피해감소무시=True)
    전투상태["현재턴"] = 전투상태["참가자"].index(a)
    전투상태["로그"].clear()
    flow.턴_시작_처리(전투상태, a)
    skill_system.다음_턴(전투상태)
    assert not any("보이드" in str(x) for x in 전투상태["로그"])
