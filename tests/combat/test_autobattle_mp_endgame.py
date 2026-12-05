# 자동전투 곧 끝날 전투 - 이 차례에 MP 없이 전투를 끝낼 수 있으면(_MP_없이_끝나나) 해제·회복 말고는 MP 드는 스킬
# (버프·소환·약화 포함)을 쓰지 않는다. 판단 코드는 game/controller/ctl_autobattle.py.

import gameflow as gf
from game.system import rng
from tests import support


def _전장(적HP=999, 남은적=3):
    """레벨 8 엘리멘탈마스터와 격투가 대 고블린 셋 - 시험자의 차례, MP 가득, 남은적만큼만 살려 둔다."""
    rng.시드(7)
    상태 = support.새게임([("", "마법사"), ("", "격투가")])
    c = 상태["파티"]["파티원"][0]
    support.성장(상태, c, 8, 전직="엘리멘탈마스터", 스킬습득=True)
    gf.전투_시작(상태, ["고블린", "고블린", "고블린"], 레벨=2, 차수=1)
    support.반응_처리(상태)
    for p in 상태["전투상태"]["참가자"]:
        if p["진영"] == "적":
            p["현재HP"] = 적HP
    for _ in range(50):
        if gf.현재_턴_참가자(상태)["원본"] is c:
            break
        gf.턴_넘기기(상태)
    p = gf.현재_턴_참가자(상태)
    assert p["원본"] is c
    p["현재MP"] = gf.캐릭터_최대MP(상태, c)
    for e in [e for e in gf.적_목록(상태) if e["생존"]][남은적:]:
        e["현재HP"], e["생존"] = 0, False
    return 상태, p


def test_마지막_적이_무료_공격_한_번이면_쓰러지면_끝난다고_본다():
    상태, p = _전장(적HP=1, 남은적=1)
    assert gf._MP_없이_끝나나(상태, p)


def test_적이_넉넉하면_끝난다고_보지_않는다():
    상태, p = _전장()
    assert not gf._MP_없이_끝나나(상태, p)
    상태, p = _전장(적HP=1, 남은적=3)  # 하나씩만 치는 무료 공격으로는 셋을 못 끝낸다
    assert not gf._MP_없이_끝나나(상태, p)


def test_지정할_수_없는_적이_살아_있으면_끝난다고_보지_않는다(monkeypatch):
    상태, p = _전장(적HP=1, 남은적=2)
    숨은 = [e for e in gf.적_목록(상태) if e["생존"]][1]
    from game.controller import ctl_autobattle

    원래 = ctl_autobattle.지정불가_상태인가
    monkeypatch.setattr(
        ctl_autobattle,
        "지정불가_상태인가",
        lambda 상태_, 대상: 대상 is 숨은 or 원래(상태_, 대상),
    )
    assert not gf._MP_없이_끝나나(상태, p)


def test_곧_끝날_전투에는_MP_드는_소환과_버프를_쓰지_않는다():
    상태, p = _전장(적HP=1, 남은적=1)
    for _ in range(10):
        선택 = gf.전력전투_고르기(상태, p, 골고루=True)
        assert 선택 is None or gf._스킬_MP비용(상태, p, 선택[0]) == 0, 선택
        선택 = gf.전력전투_고르기(상태, p)
        assert 선택 is None or gf._스킬_MP비용(상태, p, 선택[0]) == 0, 선택


def test_곧_끝날_전투라도_회복은_거르지_않는다():
    상태, p = _전장(적HP=1, 남은적=1)
    후보 = [("가짜회복", {})]
    상태["스킬데이터모음"]["가짜회복"] = {"분류": "회복스킬", "MP소모": 10}
    p["원본"]["보유스킬"].append("가짜회복")
    assert gf._스킬_MP비용(상태, p, "가짜회복") > 0
    assert gf._MP_거르기(상태, p, "회복스킬", 후보, True) == 후보
    assert gf._MP_거르기(상태, p, "버프스킬", 후보, True) == []
