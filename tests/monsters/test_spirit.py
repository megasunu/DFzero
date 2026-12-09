"""정령 계열 몬스터 - 소환사 소환수 정령 12종과 같은 이름의 몬스터.
종족:정령(잡기불가, 넘어짐·공중에뜸 면역, 무속성 피해 1 감소)과 화/수/명/암의 정령(저항·취약, 속성강화 1,
모든 공격이 그 속성), 주스탯 보정치가 붙는 패턴과 주스탯 판정 명중.

패턴 데이터 값은 전수 골든(test_combat_monsters)이 본다. 여기는 규칙을 정확한 값으로 본다.
"""

import pytest

import gameflow as gf
from game.data.buff.summon_40 import 마법사소환수목록 as 소환수목록
from game.system import monster_ai
from game.system.combat import (
    damage,
    element,
    flow,
    hit,
    monster_actions,
    stats,
    status,
    traits,
)
from tests import support

_능력치 = ("근력", "민첩", "건강", "지능", "지혜", "매력")

# 이름: (속성 정령 특성, 주스탯, 단계)
_정령 = {
    "아도르": ("화의 정령", "근력", "하급"),
    "나이아스": ("수의 정령", "지능", "하급"),
    "스토커": ("암의 정령", "민첩", "하급"),
    "위스프": ("명의 정령", "지혜", "하급"),
    "소울이터": ("화의 정령", "근력", "중급"),
    "쉬스케": ("수의 정령", "지능", "중급"),
    "글라리아": ("암의 정령", "민첩", "중급"),
    "페이튜스": ("명의 정령", "지혜", "중급"),
    "플레임 헐크": ("화의 정령", "근력", "상급"),
    "아퀘리스": ("수의 정령", "지능", "상급"),
    "데드 멀커": ("암의 정령", "민첩", "상급"),
    "글레어린": ("명의 정령", "지혜", "상급"),
    "애쉬리스": ("수의 정령", "지능", "상급"),
}
# 패턴을 가져온 소환수 - 중급은 몬스터 이름만 다르고, 애쉬리스는 아퀘리스와 같다.
_소환수 = {
    "소울이터": "샐리스트",
    "쉬스케": "라트리아",
    "글라리아": "셰이드",
    "페이튜스": "알리시아",
    "애쉬리스": "아퀘리스",
}
# 그림
_그림 = {
    "아도르": "asset_monster_spirit_ador.webp",
    "나이아스": "asset_monster_spirit_naias.webp",
    "스토커": "asset_monster_spirit_stalker.webp",
    "위스프": "asset_monster_spirit_wisp.webp",
    "소울이터": "asset_monster_spirit_souleater.webp",
    "쉬스케": "asset_monster_spirit_shiske.webp",
    "글라리아": "asset_monster_spirit_glaria.webp",
    "페이튜스": "asset_monster_spirit_feitus.webp",
    "플레임 헐크": "asset_monster_spirit_flame_hulk.webp",
    "아퀘리스": "asset_monster_spirit_aqueris.webp",
    "데드 멀커": "asset_monster_spirit_dead_mulker.webp",
    "글레어린": "asset_monster_spirit_glareen.webp",
    "애쉬리스": "asset_monster_spirit_ashris.webp",
}
# 단계: (주스탯, 나머지, 크기, 적등급)
_단계 = {
    "하급": (10, 8, "소형", "일반"),
    "중급": (14, 10, "소형", "엘리트"),
    "상급": (18, 12, "중형", "엘리트"),
}
# 정령 특성: (속성, 반대 속성)
_속성 = {
    "화의 정령": ("화속성", "수속성"),
    "수의 정령": ("수속성", "화속성"),
    "명의 정령": ("명속성", "암속성"),
    "암의 정령": ("암속성", "명속성"),
}


def _전장(이름):
    전투상태, 적, 아군 = support.시험_전투([이름])
    return 전투상태, 적[0], sorted(아군, key=lambda p: p["대형위치"])


# ------------------------------------------------------------- 데이터


@pytest.mark.parametrize("이름", list(_정령))
def test_정령은_분류_타입_크기_등급과_능력치가_정해져_있다(이름):
    특성, 주스탯, 단계 = _정령[이름]
    주값, 나머지, 크기, 등급 = _단계[단계]
    몬스터 = gf.몬스터목록[이름]
    assert 몬스터["분류"] == "정령"
    assert 몬스터["타입"] == ["정령형"]
    assert 몬스터["크기"] == 크기
    assert 몬스터["적등급"] == 등급
    assert 몬스터["특성"] == ["종족:정령", 특성]
    assert {k: 몬스터[k] for k in _능력치} == {
        k: 주값 if k == 주스탯 else 나머지 for k in _능력치
    }


@pytest.mark.parametrize("이름", list(_정령))
def test_정령_패턴은_소환수_행동표에_주스탯_보정치와_판정을_붙인_것(이름):
    _, 주스탯, _ = _정령[이름]
    소환수 = _소환수.get(이름, 이름)
    원본 = 소환수목록[소환수]["행동표"]
    패턴 = gf.몬스터목록[이름]["패턴"]
    assert set(패턴) == set(원본) == set(range(1, 7))
    for 번호, 행동 in 원본.items():
        p = 패턴[번호]
        assert p["이름"] == 행동["이름"].replace(소환수, 이름)
        assert p["타입"] == "공격패턴"
        assert p["타겟"] == 행동["타겟"]
        assert p["속성"] == 행동["속성"]
        assert p["공격타입"] == 행동["공격타입"]
        assert p["데미지"] == f"{행동['데미지']}+{주스탯}보정치"
        assert p["명중률"] == f"{주스탯}판정"
        assert p.get("공격횟수", 1) == 행동.get("공격횟수", 1)
        assert p.get("각공격명중굴림", False) == 행동.get("각공격명중굴림", False)


def test_정령은_그림이_연결된다():
    from pathlib import Path

    폴더 = Path(__file__).resolve().parents[2] / "game" / "assets" / "monster"
    정령 = {n: d["이미지"] for n, d in gf.몬스터목록.items() if d["분류"] == "정령"}
    assert 정령 == _그림
    for 이미지 in 정령.values():
        assert (폴더 / 이미지).is_file(), 이미지


def test_중급정령_몬스터는_소환수와_이름이_다르다():
    """소환 버프는 샐리스트·라트리아·셰이드·알리시아 그대로."""
    for 몬스터명 in ("소울이터", "쉬스케", "글라리아", "페이튜스"):
        소환수 = _소환수[몬스터명]
        assert 소환수 not in gf.몬스터목록
        assert 소환수 in 소환수목록
        assert gf.몬스터목록[몬스터명]["몬스터명"] == 몬스터명


def test_정령의_도감_출현장소는_배치된_던전이거나_미정이다():
    from game.data.collection.collection_monster import 도감_출현장소

    배치됨 = {
        "아도르": ["불타는 그락카락", "부유성"],
        "나이아스": ["프로스트 머크우드", "부유성"],
    }
    for 이름 in _정령:
        assert 도감_출현장소[이름] == 배치됨.get(이름, "미정"), 이름


# ------------------------------------------------------------- 종족:정령


def test_종족_정령은_잡기에_걸리지_않는다():
    전투상태, 몬스터, _ = _전장("아도르")
    assert status.특성_플래그(전투상태, 몬스터, "잡기불가")


@pytest.mark.parametrize("상태이상", ["넘어짐", "공중에뜸"])
def test_종족_정령은_넘어짐과_공중에뜸에_면역이다(상태이상):
    전투상태, 몬스터, _ = _전장("위스프")
    assert status.상태이상_면역(전투상태, 몬스터, 상태이상)


def test_종족_정령도_기절에는_걸린다():
    전투상태, 몬스터, _ = _전장("위스프")
    assert not status.상태이상_면역(전투상태, 몬스터, "기절")


@pytest.mark.parametrize("속성, 감소", [("무속성", 1), ("명속성", 0), (None, 0)])
def test_종족_정령은_무속성_공격_피해를_1_덜_받는다(속성, 감소):
    # 아도르(화의 정령)는 명속성에 저항도 취약도 없다
    전투상태, 몬스터, _ = _전장("아도르")
    방어력 = stats.유효_방어력(전투상태, 몬스터)
    HP전 = 몬스터["현재HP"]
    damage.피해_적용(전투상태, 몬스터, 10, 속성=속성)
    assert HP전 - 몬스터["현재HP"] == 10 - 방어력 - 감소


def test_속성방어력은_특성이_없으면_0():
    전투상태, 몬스터, _ = _전장("진흙 골렘")
    assert traits.속성_방어력(전투상태, 몬스터, "무속성") == 0


# ------------------------------------------------------------- 화/수/명/암의 정령


@pytest.mark.parametrize("이름", ["아도르", "쉬스케", "데드 멀커", "글레어린"])
def test_속성_정령은_자기_속성_저항_반대_속성_취약(이름):
    속성, 반대 = _속성[_정령[이름][0]]
    전투상태, 몬스터, _ = _전장(이름)
    assert element.속성_피해배율(전투상태, 몬스터, 속성) == 0.5
    assert element.속성_피해배율(전투상태, 몬스터, 반대) == 2


@pytest.mark.parametrize("이름", ["아도르", "쉬스케", "데드 멀커", "글레어린"])
def test_속성_정령은_자기_속성_강화_1(이름):
    속성, _ = _속성[_정령[이름][0]]
    전투상태, 몬스터, 아군 = _전장(이름)
    assert element.속성_최종배율(전투상태, 몬스터, 아군[0], 속성) == pytest.approx(1.1)


@pytest.mark.parametrize("이름", ["나이아스", "플레임 헐크"])
def test_속성_정령의_공격은_모두_자기_속성이다(monkeypatch, 이름):
    속성, _ = _속성[_정령[이름][0]]
    전투상태, 몬스터, _ = _전장(이름)
    무속성패턴 = dict(gf.몬스터목록[이름]["패턴"][1], 속성="무속성", 타겟="적단일")
    받은 = []
    원래 = damage.피해_적용

    def 기록(*a, **k):
        받은.append(k.get("속성"))
        return 원래(*a, **k)

    monkeypatch.setattr(damage, "피해_적용", 기록)
    monkeypatch.setattr(monster_ai, "행동_선택", lambda p: 무속성패턴)
    monkeypatch.setattr(
        hit,
        "명중_판정",
        lambda *a, **k: {
            "성공": True,
            "자연눈": 15,
            "치명타": False,
            "자동실패": False,
        },
    )
    전투상태["현재턴"] = 전투상태["참가자"].index(몬스터)
    flow.턴_시작_처리(전투상태, 몬스터)
    monster_actions.몬스터_턴_실행(전투상태, 몬스터)
    assert 받은 and set(받은) == {속성}


@pytest.mark.parametrize(
    "소환수, 기대",
    [("샐리스트", "샐리스트의 일격"), ("고블린", "고블린의 몽둥이질")],
)
def test_소환수_행동_이름은_소환수_이름을_한_번만_붙인다(monkeypatch, 소환수, 기대):
    """행동 이름에 이미 "소환수이름의 "가 있으면(정령의 일격) 다시 붙이지 않는다."""
    from game.data.buff import summon_00
    from game.system.skill import skill_run

    전투상태, 적, 아군 = support.시험_전투(["고블린"])
    support.주사위고정(monkeypatch, 15)
    행동표 = summon_00.소환수목록[소환수]["행동표"]
    눈 = next(k for k, h in 행동표.items() if 기대.endswith(h["이름"]))
    skill_run.소환수_한번_행동(전투상태, 아군[3], 소환수, 행동표, 눈=눈)
    assert 전투상태["로그"][-1]["스킬"] == 기대
