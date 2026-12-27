"""인챈트리스 - 퍼페티어, 흑마법 빗자루, 사악한 호기심, 인형 바구니, 인형 : 매드
(능력치·캐스터 행동·매디 가드·테러블 로어), 화끈한 애정(3차수 버프D군)·캐스팅속도, 하베스팅·리젝트 쏜. 규칙은 docs/game-rules.md
"마법사 2차 전직"."""

import pytest

import gameflow as gf
from game.system import dice_utils, rng
from game.system.combat import damage, hit, stats
from game.system.skill import skill_grant, skill_run
from tests import support


def _인챈트리스(monkeypatch, 빗자루=False, 퍽고르기=None, 둘=False, 레벨=8):
    """레벨 8 인챈트리스(스킬 전부 습득)[와 귀검사] 대 고블린 셋. 인챈트리스 차례, MP 999, 모두 HP 999,
    모든 주사위 20, 내성은 모두 실패."""
    rng.시드(5)
    파티 = [("", "마법사")] + ([("", "귀검사")] if 둘 else [])
    상태 = support.새게임(파티)
    c = 상태["파티"]["파티원"][0]
    support.성장(상태, c, 레벨, 전직="인챈트리스", 스킬습득=True, 퍽고르기=퍽고르기)
    상태["소지품"]["재료"]["무색 큐브 조각"] = 20
    if 빗자루:
        상태["소지품"]["장비"]["낡은 빗자루"] = 1
        gf.장비_교체(상태, c, "무기", "낡은 빗자루")
    gf.전투_시작(상태, ["고블린", "고블린", "고블린"], 레벨=1, 차수=1)
    support.반응_처리(상태)
    while not (gf.아군_차례인가(상태) and gf.현재_턴_참가자(상태)["원본"] is c):
        gf.턴_넘기기(상태)
    p = gf.현재_턴_참가자(상태)
    p["현재MP"] = 999
    for q in 상태["전투상태"]["참가자"]:
        q["현재HP"] = 999
    support.주사위고정(monkeypatch, 20)
    monkeypatch.setattr(
        dice_utils, "내성_굴림", lambda 보정치, 난이도, **kw: (False, 난이도)
    )
    적 = [q for q in 상태["전투상태"]["참가자"] if q["진영"] == "적"]
    return 상태, p, 적


def _특성_빼기(p, 이름):
    p["원본"]["보유특성"].remove(이름)


def test_퍼페티어면_저주에_걸리지_않는다(monkeypatch):
    상태, p, _ = _인챈트리스(monkeypatch)
    skill_grant.상태이상_부여(상태["전투상태"], p, "저주", 2)
    assert not any(s["이름"] == "저주" for s in p["상태이상"])
    _특성_빼기(p, "퍼페티어")
    skill_grant.상태이상_부여(상태["전투상태"], p, "저주", 2)
    assert any(s["이름"] == "저주" for s in p["상태이상"])


def test_흑마법_빗자루는_빗자루를_들면_AC를_2_올린다(monkeypatch):
    상태, p, _ = _인챈트리스(monkeypatch, 빗자루=True)
    전투상태 = 상태["전투상태"]
    있음 = stats.최종AC(전투상태, p)
    _특성_빼기(p, "흑마법 빗자루")
    assert 있음 - stats.최종AC(전투상태, p) == 2


def test_사악한_호기심은_치명타범위와_치명타주사위를_1씩_올린다(monkeypatch):
    상태, p, _ = _인챈트리스(monkeypatch)
    전투상태 = 상태["전투상태"]
    범위, 주사위 = (
        hit.유효_치명타범위(전투상태, p),
        stats.치명타_주사위수(전투상태, p),
    )
    _특성_빼기(p, "사악한 호기심")
    assert hit.유효_치명타범위(전투상태, p) - 범위 == 1  # 치명타가 나는 가장 낮은 눈
    assert 주사위 - stats.치명타_주사위수(전투상태, p) == 1


def test_인형_바구니면_인형을_써도_소모품이_줄지_않고_인형이_효과를_얻는다(monkeypatch):
    상태, p, _ = _인챈트리스(monkeypatch)
    p["원본"]["보유특성"].append("인형 바구니")
    상태["소지품"]["소모품"]["28호"] = 1
    gf.인형_사용(상태, "28호")
    assert 상태["소지품"]["소모품"]["28호"] == 1
    assert "인형 바구니 효과" in 상태["파티"]["인형"]["보유특성"]


def _매드_부르기(상태):
    gf.아군_스킬사용(상태, "인형 : 매드")
    아군 = [q for q in 상태["전투상태"]["참가자"] if q["진영"] == "아군"]
    return 아군[-1]


def test_인형_매드는_아군_맨_뒤로_들어오고_부른_사람의_능력치를_쓴다(monkeypatch):
    상태, p, _ = _인챈트리스(monkeypatch, 둘=True)
    매드 = _매드_부르기(상태)
    assert 매드.get("인형") and 매드["원본"]["인형"] == "매드"
    assert 상태["파티"]["인형"] is 매드["원본"]
    for 능력치 in ("근력", "민첩", "지능", "지혜", "매력"):
        assert 매드["원본"][능력치] == p["원본"][능력치], 능력치
    assert "인형:매드" in 매드["원본"]["보유특성"]


def test_매드는_캐스터라_한_번_행동하고_매디_가드는_자신과_부른_사람에게_임시생명력(
    monkeypatch,
):
    상태, p, _ = _인챈트리스(monkeypatch, 둘=True)
    매드 = _매드_부르기(상태)
    전투상태 = 상태["전투상태"]
    support.주사위고정(monkeypatch, 3)  # 매디 가드
    시작 = len(전투상태["로그"])
    gf.인형_턴(상태, 매드)
    가드 = [e for e in 전투상태["로그"][시작:] if e.get("스킬") == "매디 가드"]
    assert len(가드) == 1  # 캐스터(#899) - 레벨 8(차수 2)이어도 한 번
    for q in (매드, p):
        (버프,) = [b for b in q["버프"] if b["이름"] == "매디 가드"]
        assert 버프["지속턴"] == 2


def test_테러블_로어는_적_전체를_친다(monkeypatch):
    상태, p, 적 = _인챈트리스(monkeypatch)
    매드 = _매드_부르기(상태)
    support.주사위고정(monkeypatch, 6)  # 테러블 로어
    gf.인형_턴(상태, 매드)
    assert all(q["현재HP"] < 999 for q in 적)


def test_화끈한_애정은_3차수_골드_버프D군_기동강화와_같은_효과():
    데이터 = gf.스킬데이터모음_생성()["화끈한 애정"]
    assert (데이터["습득방법"], 데이터["습득레벨"], 데이터["습득차수"]) == (
        "구매습득",
        11,
        3,
    )
    assert (
        "버프D군" in 데이터["타입"] and 데이터["지속턴"] == 3 and 데이터["MP소모"] == 10
    )
    from game.data.buff.job_buff import 직업버프목록

    assert 직업버프목록["화끈한 애정"]["효과"] == 직업버프목록["기동강화"]["효과"]


def test_캐스팅속도면_덜_밀리고_0이면_바로_쏜다(monkeypatch):
    상태, p, _ = _인챈트리스(monkeypatch, 둘=True)
    전투상태 = 상태["전투상태"]
    캐스팅 = {"타입": ["캐스팅"], "캐스트": {"이니셔티브": -6}}
    바로 = {"타입": ["캐스팅"], "캐스트": {"이니셔티브": -1}}
    차징 = {"타입": ["차징"], "차지": {"우선도": -1}}
    assert skill_run.캐스팅_밀림(전투상태, p, 캐스팅)["이니셔티브"] == -6
    assert not skill_run.캐스팅_바로쏨(전투상태, p, 바로)
    # 캐스팅속도 5(특성 법력강화 - 화끈한 애정이 기동강화 효과로 바뀌어 지금은 이것만 준다) = 이니셔티브 10 덜 밀린다
    p["원본"]["보유특성"].append("법력강화")
    assert skill_run.캐스팅_밀림(전투상태, p, 캐스팅) == {"우선도": 0, "이니셔티브": 0}
    assert skill_run.캐스팅_바로쏨(전투상태, p, 바로)
    # 차징에는 캐스팅속도가 들어가지 않는다
    assert skill_run.캐스팅_밀림(전투상태, p, 차징) == {"우선도": -1, "이니셔티브": 0}
    assert not skill_run.캐스팅_바로쏨(전투상태, p, 차징)


@pytest.mark.parametrize(("스킬", "맞는수"), [("하베스팅", 1), ("리젝트 쏜", 3)])
def test_하베스팅과_리젝트_쏜은_암속성_관통(monkeypatch, 스킬, 맞는수):
    상태, p, 적 = _인챈트리스(monkeypatch)
    데이터 = 상태["스킬데이터모음"][스킬]
    assert (데이터["속성"], 데이터["공격타입"]) == ("암속성", "관통")
    gf.아군_스킬사용(상태, 스킬, 중심대상=적[1])
    assert sum(q["현재HP"] < 999 for q in 적) == 맞는수
    if 스킬 == "리젝트 쏜":
        for q in 적:
            (몹몰이,) = [s for s in q["상태이상"] if s["이름"] == "몹몰이"]
            assert 몹몰이["지속턴"] == 2


# ------------------------------------------------------------------ 3차수 - 점핑 베어 프레스·매드 더 빅


def test_점핑_베어_프레스는_인형_매드가_있어야_레벨11부터_150골드():
    rng.시드(5)
    상태 = support.새게임([("", "마법사")])
    (c,) = 상태["파티"]["파티원"]
    support.성장(상태, c, 10, 전직="인챈트리스", 스킬습득=True)
    assert "인형 : 매드" in c["보유스킬"]
    assert "점핑 베어 프레스" not in {n for n, _, _ in gf.캐릭터_습득가능_스킬(c)}
    support.성장(상태, c, 11)
    비용 = {n: 비용 for n, 비용, _ in gf.캐릭터_습득가능_스킬(c)}
    assert 비용["점핑 베어 프레스"] == 150
    c["보유스킬"].remove("인형 : 매드")
    assert "점핑 베어 프레스" not in {n for n, _, _ in gf.캐릭터_습득가능_스킬(c)}


def test_매드_더_빅은_레벨13에_얻고_인형_매드가_없으면_살_때까지_미룬다():
    from game.data.job_level import job_level_045f_enchantress as 표

    assert 표.레벨업테이블[13]["획득"]["획득스킬"] == ["매드 더 빅"]
    rng.시드(5)
    상태 = support.새게임([("", "마법사"), ("", "마법사")])
    c, d = 상태["파티"]["파티원"]
    support.성장(상태, c, 13, 전직="인챈트리스", 스킬습득=True)
    assert "매드 더 빅" in c["보유스킬"]
    support.성장(상태, d, 13, 전직="인챈트리스")
    assert "인형 : 매드" not in d["보유스킬"] and "매드 더 빅" not in d["보유스킬"]
    상태["소지품"]["골드"] = 9999
    gf.캐릭터_스킬_습득(상태, d, "인형 : 매드")
    assert "매드 더 빅" in d["보유스킬"]
    assert "매드 더 빅" not in {n for n, _, _ in gf.캐릭터_습득가능_스킬(d)}


def test_매드_더_빅은_플레이어가_쓰면_MP30_큐브조각5개(monkeypatch):
    상태, p, 적 = _인챈트리스(monkeypatch, 레벨=13)
    gf.아군_스킬사용(상태, "매드 더 빅", 적[0])
    assert p["현재MP"] == 969 and 상태["소지품"]["재료"]["무색 큐브 조각"] == 15
    assert sum(1 for q in 적 if q["현재HP"] < 999) == 1


@pytest.mark.parametrize(("눈", "스킬"), [(4, "점핑 베어 프레스"), (5, "매드 더 빅")])
def test_매드의_4_5번_패턴은_부른_사람이_배웠을_때만_쓰고_아니면_매드매드_슬래쉬(
    monkeypatch, 눈, 스킬
):
    상태, p, _ = _인챈트리스(monkeypatch)
    매드 = _매드_부르기(상태)
    전투상태 = 상태["전투상태"]

    def 쓴_스킬():
        support.주사위고정(monkeypatch, 눈)
        시작 = len(전투상태["로그"])
        gf.인형_턴(상태, 매드)
        return {
            e.get("스킬")
            for e in 전투상태["로그"][시작:]
            if e.get("공격자") == 매드["이름"]
        }

    assert 쓴_스킬() == {"매드매드 슬래쉬"}
    p["원본"]["보유스킬"].append(스킬)
    MP, 조각 = 매드.get("현재MP"), 상태["소지품"]["재료"]["무색 큐브 조각"]
    assert 쓴_스킬() == {스킬}
    assert 매드.get("현재MP") == MP and 상태["소지품"]["재료"]["무색 큐브 조각"] == 조각


# ---------------------- 인형 : 매드는 소환스킬(#822)


def test_인형_매드는_소환스킬이고_습득_비용은_반값이_아니다():
    데이터 = gf.스킬데이터모음_생성()["인형 : 매드"]
    assert 데이터["분류"] == "소환스킬"
    assert (
        "소환스킬" not in 데이터["타입"]
    )  # 마법사 소환 스킬의 반값(타입)은 받지 않는다 - 주인 결정
    from game.system import skill_learn_system

    assert skill_learn_system.스킬습득_비용(2, 데이터) == 100


def test_자동전투는_부른_매드가_없을_때만_인형_매드를_부른다(monkeypatch):
    from game.controller import ctl_autobattle

    상태, p, _ = _인챈트리스(monkeypatch, 둘=True)
    데이터 = 상태["스킬데이터모음"]["인형 : 매드"]
    assert not gf.부른_인형_있나(상태, p)
    assert (
        ctl_autobattle._전력전투_단계(데이터) == "버프스킬"
    )  # 버프와 같은 단계에서 겨룬다
    assert ctl_autobattle._전력전투_쓸만한가(상태, p, "인형 : 매드", 데이터)
    매드 = _매드_부르기(상태)
    assert gf.부른_인형_있나(상태, p)
    assert not ctl_autobattle._전력전투_쓸만한가(상태, p, "인형 : 매드", 데이터)
    매드["생존"] = False
    assert ctl_autobattle._전력전투_쓸만한가(상태, p, "인형 : 매드", 데이터)


def test_자동전투는_다른_아군이_부른_인형도_매드로_밀어내지_않는다(monkeypatch):
    """게이볼그나 다른 인챈트리스의 매드가 나와 있으면 부르지 않는다 - 전에는 자기가 부른 것만 봤다."""
    from game.controller import ctl_autobattle

    상태, p, _ = _인챈트리스(monkeypatch, 둘=True)
    데이터 = 상태["스킬데이터모음"]["인형 : 매드"]
    매드 = _매드_부르기(상태)
    매드["원본"]["소환자"] = "다른 사람"
    assert not gf.부른_인형_있나(상태, p)
    assert gf.부른_인형_있나(상태)
    assert not ctl_autobattle._전력전투_쓸만한가(상태, p, "인형 : 매드", 데이터)
    호출 = 상태["스킬데이터모음"]["게이볼그 호출"]
    monkeypatch.setattr(ctl_autobattle, "_보스전인가", lambda _: True)
    assert ctl_autobattle._전력전투_쓸만한가(상태, p, "게이볼그 호출", 호출)


def test_새_인형으로_바꾸면_파티_끝_사람의_옆_칸은_새_인형이다(monkeypatch):
    """바뀐 옛 인형이 칸을 지켜 범위 공격이 새 인형을 빠뜨렸다."""
    상태, p, _ = _인챈트리스(monkeypatch)
    for _i in range(2):
        상태["소지품"]["소모품"]["28호"] = 1
        p["행동자원"]["보조행동"] = p["행동자원"]["일반행동"] = 1
        gf.인형_사용(상태, "28호")
    전투상태 = 상태["전투상태"]
    인형들 = [q for q in 전투상태["참가자"] if q.get("인형")]
    assert [bool(q.get("교체됨")) for q in 인형들] == [True, False]
    끝 = max(
        (q for q in 전투상태["참가자"] if q["진영"] == "아군" and not q.get("인형")),
        key=lambda q: q["대형위치"],
    )
    assert 인형들[1] in damage.양옆_이웃(전투상태, 끝)
