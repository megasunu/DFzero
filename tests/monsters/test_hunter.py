"""헌터 분류 5종 - 등록(분류·타입·크기·등급·역할군·능력치·특성·그림·도감), 종족:헌터(속도 +5, 데미지·명중 +1,
공격하면 라운드 끝까지 슈퍼아머, 명중 시 중독, 매력보정치 반전), 도약의 슈퍼점프(차징 동안 무적·지정불가·그림 숨김),
독웅덩이(명중과 상관없는 중독), 강화 도약의 민첩보정치 명중, 베누스의 환영(3~5회), 광룡의 외침(넘어지면 풀고 적 전체),
미의 여신의 저주(3번 맞을 때마다 적 전체), 특수패턴:마스터 헌터(체력 30% 이하 전투당 한 번 슈퍼 강화 도약 두 번),
GBL 신도의 특수패턴:타락(타락의 제물 -> 라운드 끝에 타락한 신도, 행동불능이면 풀림, 의식사망은 보상 없음).

패턴 데이터 값은 전수 골든(test_combat_monsters)이 본다. 여기는 규칙을 정확한 값으로 본다.
"""

import pytest

import gameflow as gf
from game.controller import ctl_battle, ctl_battle_log, ctl_rewards
from game.data.collection.collection_monster import 도감_출현장소
from game.system.combat import (
    flow,
    hit,
    monster_actions,
    monster_patterns,
    reactions,
    stats,
    status,
    trait_triggers,
    traits,
)
from tests import support

_능력치 = ("근력", "민첩", "건강", "지능", "지혜", "매력")
# 이름: (적등급, 능력치, 특성, 그림)
기대값 = {
    "헌터": ("일반", [16, 16, 14, 4, 6, 8], ["종족:헌터"], "hunter"),
    "타락한 신도": ("일반", [16, 16, 14, 4, 6, 8], ["종족:헌터"], "corrupted_believer"),
    "알렉스": (
        "엘리트",
        [16, 18, 14, 4, 6, 8],
        ["종족:헌터", "특수패턴:광룡의 외침"],
        "alex",
    ),
    "롤링헌터 가레스": (
        "네임드",
        [16, 18, 16, 4, 6, 8],
        ["종족:헌터", "특수패턴:광룡의 외침"],
        "rolling_hunter_gares",
    ),
    "마스터헌터": (
        "네임드",
        [18, 18, 14, 4, 6, 8],
        [
            "종족:헌터",
            "특수패턴:광룡의 외침",
            "미의 여신의 저주",
            "특수패턴:마스터 헌터",
        ],
        "master_hunter",
    ),
}


def _이름들(p, 목록이름="상태이상"):
    return [b["이름"] for b in p.get(목록이름) or []]


def _패턴로그(전투상태, 몬스터, 시작):
    return [
        x.get("패턴")
        for x in 전투상태["로그"][시작:]
        if x.get("공격자") == 몬스터["이름"] and x.get("패턴")
    ]


def _내_차례(전투상태, 몬스터):
    전투상태["현재턴"] = 전투상태["참가자"].index(몬스터)
    시작 = len(전투상태["로그"])
    monster_actions.몬스터_턴_실행(전투상태, 몬스터)
    return _패턴로그(전투상태, 몬스터, 시작)


def _밀린_차례(전투상태, 몬스터):
    """차징으로 밀린 차례 - 차징한 패턴을 쏜다."""
    몬스터["캐스팅발사"] = True
    몬스터.pop("캐스팅시작", None)
    return _내_차례(전투상태, 몬스터)


def _명중(monkeypatch, 성공):
    판정 = {"성공": 성공, "자연눈": 10, "치명타": False, "자동실패": False}
    monkeypatch.setattr(hit, "명중_판정", lambda *a, **k: dict(판정))
    monkeypatch.setattr(hit, "명중_판정_계산", lambda *a, **k: dict(판정))


@pytest.mark.parametrize("이름", list(기대값))
def test_헌터_분류로_등록된다(이름):
    등급, 능력치, 특성, 그림 = 기대값[이름]
    m = gf.몬스터목록[이름]
    assert (m["분류"], m["타입"], m["크기"], m["적등급"], m["역할군"]) == (
        "헌터",
        ["야수형"],
        "중형",
        등급,
        "딜러",
    )
    assert [m[k] for k in _능력치] == 능력치
    assert m["특성"] == 특성
    assert m["이미지"] == f"asset_monster_{그림}.webp"
    assert m["드랍표"] == []
    assert 도감_출현장소[이름] == "미정"


def test_종족_특성은_속도_5_데미지_명중_1이고_매력보정치를_반대로_받는다():
    전투상태, [몬스터], _ = support.시험_전투(["헌터"])
    assert traits.특성_수치(전투상태, 몬스터, "속도") == 5
    assert traits.특성_수치(전투상태, 몬스터, "데미지보너스") == 1
    assert traits.특성_수치(전투상태, 몬스터, "명중보너스") == 1
    # 매력 8 -> 보정치 -1이 +1로, 다른 능력치는 그대로
    assert stats.유효_능력치_보정치(전투상태, 몬스터, "매력") == 1
    assert stats.유효_능력치_보정치(전투상태, 몬스터, "근력") == 3
    # 수식의 매력보정치(포효 난이도 10+매력보정치)도 반전된 값
    assert stats.몬스터_수식값(전투상태, 몬스터, "10+매력보정치") == 11


def test_공격하면_라운드_끝까지_슈퍼아머다(monkeypatch):
    전투상태, [몬스터], _ = support.시험_전투(["헌터"])
    support.주사위고정(monkeypatch, 1)  # 1번 싸다구
    assert _내_차례(전투상태, 몬스터) == ["싸다구"]
    assert "슈퍼아머" in _이름들(몬스터)
    monster_actions.라운드종료_정리(전투상태)
    assert "슈퍼아머" not in _이름들(몬스터)


def test_공격이_명중하면_건강내성에_실패한_대상은_3턴_중독이다(monkeypatch):
    전투상태, [몬스터], 아군 = support.시험_전투(["헌터"])
    support.주사위고정(monkeypatch, 1)  # 내성굴림 1 - 실패
    trait_triggers.특성_공격명중시_발동(전투상태, 몬스터, 아군[0])
    중독 = [s for s in 아군[0]["상태이상"] if s["이름"] == "중독"]
    assert 중독 and 중독[0]["지속턴"] == 3


def test_도약은_슈퍼점프로_차징하고_밀린_차례에_내려찍는다(monkeypatch):
    전투상태, [몬스터], _ = support.시험_전투(["헌터"])
    support.주사위고정(monkeypatch, 6)  # 6번 도약
    assert _내_차례(전투상태, 몬스터) == []  # 차징 시작은 "비고" 줄이다
    assert 몬스터["캐스팅"]["밀림"]["우선도"] == -1
    assert "슈퍼점프" in _이름들(몬스터)
    assert status.상태이상_플래그(전투상태, 몬스터, "피해무효")
    assert status.상태이상_플래그(전투상태, 몬스터, "지정불가")
    assert ctl_battle.적_그림_파일(몬스터) is None
    assert _밀린_차례(전투상태, 몬스터)[0] == "도약"
    assert "슈퍼점프" not in _이름들(몬스터)
    assert ctl_battle.적_그림_파일(몬스터) == "asset_monster_hunter.webp"


def test_독웅덩이는_빗나가도_건강내성_15로_중독을_건다(monkeypatch):
    전투상태, [몬스터], 아군 = support.시험_전투(["알렉스"])
    _명중(monkeypatch, False)
    support.주사위고정(monkeypatch, 1)
    패턴 = 몬스터["원본"]["패턴"][5]
    assert 패턴["이름"] == "독웅덩이"
    monster_patterns.몬스터_패턴_실행(전투상태, 몬스터, 패턴, 아군[0])
    assert "중독" in _이름들(아군[0])


def test_강화_도약과_롤링_어택은_명중에_민첩보정치를_더한다():
    전투상태, [알렉스, 가레스], _ = support.시험_전투(["알렉스", "롤링헌터 가레스"])
    for 몬스터, 번호 in ((알렉스, 6), (가레스, 1)):
        패턴 = 몬스터["원본"]["패턴"][번호]
        assert monster_patterns.패턴_수치(전투상태, 몬스터, 패턴["명중보너스"]) == 4


@pytest.mark.parametrize("눈, 횟수", [(1, 3), (3, 5)])
def test_베누스의_환영은_3에서_5회_친다(monkeypatch, 눈, 횟수):
    전투상태, [몬스터], 아군 = support.시험_전투(["마스터헌터"])
    support.주사위고정(monkeypatch, 눈)
    패턴 = 몬스터["원본"]["패턴"][3]
    결과 = monster_patterns.몬스터_패턴_실행(전투상태, 몬스터, 패턴, 아군[0])
    assert len(결과["타격"]) == 횟수


def test_광룡의_외침은_넘어지면_곧바로_풀고_적_전체를_친다(monkeypatch):
    전투상태, [몬스터], 아군 = support.시험_전투(["알렉스"])
    _명중(monkeypatch, True)
    효과 = {"종류": "상태이상", "이름": "넘어짐", "지속턴": 1}
    traits.상태이상_효과_적용(전투상태, 아군[0], 몬스터, 효과, "시험")
    assert "넘어짐" not in _이름들(몬스터)
    assert len(전투상태["특성반격대기"]) == 4
    시작 = len(전투상태["로그"])
    reactions.특성반격_처리(전투상태)
    맞은 = [
        x["대상"] for x in 전투상태["로그"][시작:] if x.get("반응") == "광룡의 외침"
    ]
    assert sorted(맞은) == sorted(p["이름"] for p in 아군)
    # 넘어질 때마다 다시
    traits.상태이상_효과_적용(전투상태, 아군[0], 몬스터, 효과, "시험")
    assert len(전투상태["특성반격대기"]) == 4


def test_광룡의_외침은_공중에뜸이_끝나_넘어져도_나간다(monkeypatch):
    전투상태, [몬스터], 아군 = support.시험_전투(["마스터헌터"])
    _명중(monkeypatch, True)
    몬스터["상태이상"] = [{"이름": "공중에뜸", "지속턴": 1, "차례시작부터": True}]
    시작 = len(전투상태["로그"])
    flow.턴_종료_처리(전투상태, 몬스터)
    assert not {"공중에뜸", "넘어짐"} & set(_이름들(몬스터))
    맞은 = [
        x["대상"] for x in 전투상태["로그"][시작:] if x.get("반응") == "광룡의 외침"
    ]
    assert sorted(맞은) == sorted(p["이름"] for p in 아군)


def test_미의_여신의_저주는_3번_맞을_때마다_적_전체를_친다():
    전투상태, [몬스터], 아군 = support.시험_전투(["마스터헌터"])
    for _ in range(2):
        trait_triggers.특성_피격시_발동(전투상태, 아군[0], 몬스터)
    assert not 전투상태.get("특성반격대기")
    trait_triggers.특성_피격시_발동(전투상태, 아군[0], 몬스터)
    assert len(전투상태["특성반격대기"]) == 4


def test_마스터_헌터는_체력_30퍼센트_이하면_전투당_한_번_슈퍼_강화_도약을_두_번_쓴다(
    monkeypatch,
):
    전투상태, [몬스터], 아군 = support.시험_전투(["마스터헌터"])
    _명중(monkeypatch, True)
    support.주사위고정(monkeypatch, 1)
    몬스터["현재HP"] = int(stats.유효_최대HP(전투상태, 몬스터) * 0.3)
    _내_차례(전투상태, 몬스터)
    assert 몬스터["캐스팅"]["패턴"]["발사횟수"] == 2
    assert "슈퍼점프" in _이름들(몬스터)
    로그 = _밀린_차례(전투상태, 몬스터)
    # 한 번에 강화 도약 1 + 적 전체 화염 4 - 두 번
    assert 로그 == ["슈퍼 강화 도약"] * 10
    # 두 번째는 원래 패턴(1번 싸다구)
    assert _내_차례(전투상태, 몬스터) == ["싸다구"]


def test_GBL_신도는_체력_20퍼센트_이하면_타락의_제물이_되고_라운드_끝에_타락한_신도가_된다():
    전투상태, [신도], _ = support.시험_전투(["GBL 신도"])
    신도["현재HP"] = int(stats.유효_최대HP(전투상태, 신도) * 0.2)
    _내_차례(전투상태, 신도)
    assert "타락의 제물" in _이름들(신도)
    assert status.상태이상_면역(전투상태, 신도, "넘어짐")  # 슈퍼아머와 같다
    monster_actions.라운드종료_정리(전투상태)
    assert not 신도["생존"] and 신도["의식사망"] and 신도["칸비움"]
    [새것] = [p for p in 전투상태["참가자"] if p["진영"] == "적" and p["생존"]]
    assert 새것["원본"]["몬스터명"] == "타락한 신도"
    assert 새것["대형위치"] == 신도["대형위치"]
    assert 새것["현재HP"] == stats.유효_최대HP(전투상태, 새것)
    # 의식으로 죽은 신도는 처치 보상·도감에서 빠진다
    assert ctl_rewards._처치한_몬스터(전투상태) == []
    [줄] = [x for x in 전투상태["로그"] if x.get("변신")]
    assert ctl_battle_log._행동_문장(줄, 신도["이름"], None, None) == [
        "GBL 신도는 쓰러지고 타락한 신도가 나타났다!"
    ]


def test_타락의_제물은_행동불능이_되면_풀리고_타락하지_않는다():
    전투상태, [신도], _ = support.시험_전투(["GBL 신도"])
    신도["상태이상"] += [{"이름": "타락의 제물"}, {"이름": "기절", "지속턴": 1}]
    reactions.특성반격_처리(전투상태)
    assert "타락의 제물" not in _이름들(신도)
    monster_actions.라운드종료_정리(전투상태)
    assert 신도["생존"]
    assert all(
        p["원본"]["몬스터명"] == "GBL 신도"
        for p in 전투상태["참가자"]
        if p["진영"] == "적"
    )
