"""지속공격(보이드·나이트 할로우·더블 건호크)의 회차 - 시전자의 턴이 끝날 때마다 걸린 적마다 한 번씩, 모두 지속턴만큼."""

import gameflow as gf
from game.system.combat import flow
from game.system.skill import skill_attack, skill_turn
from tests import support


def _나이트_할로우(monkeypatch):
    """마법사가 고블린 셋에게 나이트 할로우를 건 전투. 주사위는 15라 빗나가지 않고, 적의 이니셔티브는 한 번만
    경직돼도 순서가 뒤집히게 붙여 둔다."""
    전투상태, 적, 아군 = support.시험_전투(["고블린", "고블린", "고블린"])
    support.주사위고정(monkeypatch, 15)
    시전자 = 아군[3]
    전투상태["참가자"][:] = [시전자, *적, *아군[:3]]
    전투상태["현재턴"] = 0
    for p, 값 in zip(전투상태["참가자"], (20, 10, 10, 10, 1, 1, 1)):
        p["이니셔티브"], p["우선도"] = 값, 0
        p["현재HP"] = 10**6
    데이터 = dict(gf.스킬데이터모음_생성()["나이트 할로우"], _이름="나이트 할로우")
    skill_attack.지속공격_등록(전투상태, 시전자, 데이터)
    return 전투상태, 시전자, 적


def _발동수(전투상태, 대상):
    return sum(
        x.get("종류") == "지속공격발동" and x["대상"] == 대상["이름"]
        for x in 전투상태["로그"]
    )


def test_경직으로_순서가_바뀌어도_턴마다_적마다_한_번씩_친다(monkeypatch):
    """맞은 적이 경직으로 뒤로 밀리면 같은 적을 두 번 치고 다음 적을 건너뛰던 것."""
    전투상태, 시전자, 적 = _나이트_할로우(monkeypatch)
    skill_turn._지속공격_발동(전투상태, 시전자)
    assert [_발동수(전투상태, e) for e in 적] == [1, 1, 1]


def test_지속턴만큼_쳤으면_적의_차례가_남아_있어도_끝난다(monkeypatch):
    """캐스팅으로 적의 차례 뒤에 걸리면 적의 지속턴이 늦게 줄어 네 번 치던 것."""
    전투상태, 시전자, 적 = _나이트_할로우(monkeypatch)
    for _ in range(5):  # 적의 차례가 오지 않아 지속턴은 줄지 않는다
        skill_turn._지속공격_발동(전투상태, 시전자)
    assert [_발동수(전투상태, e) for e in 적] == [3, 3, 3]
    assert not any(s.get("종류") == "지속공격" for e in 적 for s in e["상태이상"])


def test_순서가_바뀌어_적의_차례가_먼저_다_지나가도_남은_회차를_친다(monkeypatch):
    """라운드 사이에 적이 시전자보다 앞서게 되면 적의 지속턴이 먼저 다 줄어 두 번만 치고 끝나던 것."""
    전투상태, 시전자, 적 = _나이트_할로우(monkeypatch)
    skill_turn._지속공격_발동(전투상태, 시전자)
    for _ in range(3):
        for e in 적:
            flow.턴_시작_처리(전투상태, e)
    for _ in range(3):
        skill_turn._지속공격_발동(전투상태, 시전자)
    assert [_발동수(전투상태, e) for e in 적] == [3, 3, 3]


def test_시전자가_쓰러진_지속공격은_지속턴대로_끝난다(monkeypatch):
    전투상태, 시전자, 적 = _나이트_할로우(monkeypatch)
    시전자["생존"], 시전자["현재HP"] = False, 0
    for _ in range(3):
        flow.턴_시작_처리(전투상태, 적[0])
    assert not any(s.get("종류") == "지속공격" for s in 적[0]["상태이상"])
