"""연계스킬에 스킬강화가 걸리는지, 소울브링어의 귀참드라이브와 잔영의 케이가 추가 피해에 마봉효과가 붙는지 - 규칙은 docs/game-rules.md "마봉효과 전투 반영"
(장비 데미지보너스가 붙는 모든 공격)."""

import gameflow as gf
import pytest
import support
from support import 주사위고정

from game.system import rng
from game.system import skill_system as ss
from game.system.combat import attacks


@pytest.fixture
def 전장():
    rng.시드(7)
    상태 = support.새게임([("", "귀검사")])
    c = 상태["파티"]["파티원"][0]
    support.성장(상태, c, 8, 전직="소울브링어", 스킬습득=True)
    gf.전투_시작(상태, ["타우 아미"], 레벨=8, 차수=2)
    support.반응_처리(상태)
    sb, 적 = gf.아군_목록(상태)[0], gf.적_목록(상태)[0]
    적["현재HP"] = 10**6
    적["원본"].update(저항=[], 취약=[], 면역=[])
    return 상태, sb, 적


def _무기들기(상태, sb, 능력):
    무기 = 상태["상점카탈로그"]["장비"]["무기"][f"마법의 {능력} 소검"]
    sb["장비데이터"] = {**sb["장비데이터"], "무기": 무기}


def _드라이브(상태, sb, 적):
    전투상태 = 상태["전투상태"]
    전투상태["로그"].clear()
    sb["현재MP"] = 99
    sb["행동자원"].update(일반행동=1, 보조행동=1)
    ss.스킬_실행(전투상태, sb, "귀참", 전투상태["스킬정의"]["귀참"], 적)
    (줄,) = [r for r in 전투상태["로그"] if "귀참드라이브" in str(r.get("스킬") or "")]
    return 줄["타격"][0]["피해"]


def _케이가(상태, sb, 적):
    전투상태 = 상태["전투상태"]
    sb["버프"].append({"이름": "잔영의 케이가", "중첩": 1, "지속턴": 8})
    (타격,) = attacks.타격추가피해_발동(전투상태, sb, 적)
    sb["버프"].pop()
    return 타격["피해"]


@pytest.mark.parametrize("때리기", [_드라이브, _케이가])
def test_강타와_필살이_붙는다(전장, monkeypatch, 때리기):
    상태, sb, 적 = 전장
    주사위고정(monkeypatch, 15)
    _무기들기(상태, sb, "집중")
    원래 = 때리기(상태, sb, 적)
    _무기들기(상태, sb, "필살")
    assert 때리기(상태, sb, 적) > 원래
    _무기들기(상태, sb, "강타")
    assert 때리기(상태, sb, 적) > 원래


@pytest.mark.parametrize("때리기", [_드라이브, _케이가])
def test_명중_시_상태이상과_아머브레이커가_붙는다(전장, monkeypatch, 때리기):
    상태, sb, 적 = 전장
    # 귀참 자체도 마봉을 거니 그 몫은 빼고 센다
    monkeypatch.setattr(rng.확률, "random", lambda: 0.0)
    주사위고정(monkeypatch, 15)
    _무기들기(상태, sb, "아머브레이커")
    때리기(상태, sb, 적)
    중첩 = sum(d.get("중첩", 1) for d in 적["디버프"] if d["이름"] == "방어감소")
    assert 중첩 == (2 if 때리기 is _드라이브 else 1)


@pytest.mark.parametrize(
    "직업, 전직, 앞, 연계",
    [
        ("귀검사", "소울브링어", "귀참", "귀참드라이브"),
        ("귀검사", "검귀", "귀연참", "귀연참 : 극"),
        ("격투가", "넨마스터", "수플렉스", "수플렉스 썬더"),
    ],
)
def test_연계스킬도_스킬강화의_최종피해와_MP를_모두_받는다(
    monkeypatch, 직업, 전직, 앞, 연계
):
    """레벨 12 스킬강화 - 전에는 MP만 두 배로 들고 피해는 그대로였다."""
    결과 = []
    물음 = []
    for 강화 in (None, {"스킬": 연계, "최종피해배율": 1.5, "MP소모배율": 2}):
        rng.시드(2)
        상태 = support.새게임([("", 직업)])
        c = 상태["파티"]["파티원"][0]
        support.성장(상태, c, 8, 전직=전직)
        c["보유스킬"] = list(dict.fromkeys([*c["보유스킬"], 앞, 연계]))
        if 강화:
            c["스킬강화"] = 강화
        gf.전투_시작(상태, ["타우 아미"], 레벨=8, 차수=2)
        support.반응_처리(상태)
        전투상태 = 상태["전투상태"]
        p, 적 = gf.아군_목록(상태)[0], gf.적_목록(상태)[0]
        적["현재HP"] = 10**6
        p["현재MP"] = 100
        p["행동자원"].update(일반행동=1, 보조행동=1)
        with monkeypatch.context() as m:
            주사위고정(m, 15)
            전투상태["연계선택"] = lambda 누구, 후보, 상황: 물음.append(후보) or 0
            ss.스킬_실행(전투상태, p, 앞, 전투상태["스킬정의"][앞], 적)
        (줄,) = [r for r in 전투상태["로그"] if str(r.get("스킬")).endswith(연계)]
        결과.append((줄["총피해"], 100 - p["현재MP"]))
    (피해, MP), (강화피해, 강화MP) = 결과
    연계MP = 전투상태["스킬정의"][연계]["MP소모"]
    assert 강화MP == MP + 연계MP
    assert 강화피해 > 피해 * 1.3  # 올림·방어력 때문에 꼭 1.5배는 아니다
    assert 물음[1][0][1].endswith(f"MP {연계MP * 2}")  # 묻는 창도 실제 비용
