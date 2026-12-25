# =====================
# 전투 화면 - 전투화면(반응 선택 팝업 포함), 스킬 선택 팝업, 상태 박스
# =====================
# main.py가 game/screens/ 여섯 파일의 화면을 ScreenManager에 등록한다.

import os
import re
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.image import Image
from kivy.metrics import dp
from kivy.core.image import Image as CoreImage
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Rectangle

import gameflow
from game.screens.screens_common import (
    _테두리박스,
    _캐릭터이미지_경로,
    _에셋_경로,
    _도트_필터,
    뒤로키_버튼,
    아이템_이름_글_찾아서,
    고른간격줄,
    파티칸줄,
    상단_높이,
    하단_높이,
    정사각형_크기,
    그림줄_높이,
    하단_첫줄_높이,
    하단_나머지_높이,
    하단_좌우여백,
    줄_상자_채우기,
)
from game.screens.screens_battle_popups import (  # 옮긴 정의
    _대상선택팝업,
    _박스_테두리색,
    _스킬선택팝업,
    _탑승패턴팝업,
    _전투보상팝업,
    _행동선택팝업,
    _효과목록팝업,
)


# =====================================================
# 6. 전투 화면
# =====================================================

# 적/아군 상태·그래픽 박스를 몇 칸까지 고정으로 그릴지. 실제 참가자가 이보다 적으면 남는 칸은 빈 칸으로
# 둔다 - 모험단 프로필 그리드(_초상화_행목록)와 같은 방식.
_적슬롯_최대 = 5
_아군슬롯_최대 = 4  # 인형(인형사)을 부르면 맨 오른쪽에 한 칸 더 - 5
# 그림 칸 위에 겹치는 글(챔피언 버프) - 글자 크기와 칸 위 테두리에서 띄울 거리
_칸글_크기 = dp(8)
_칸글_여백 = dp(4)
# 그림 칸 오른쪽 아래의 상태 아이콘 - 원본(19x19) 1배 크기, 오른쪽 아래부터
# 위로 _아이콘_한줄개만큼 쌓고 넘치면 왼쪽 줄로. 개수 제한·중첩 수 표시 없음.
_아이콘_배율 = 1
_아이콘_한줄개 = 10
_아이콘_간격 = dp(1)


_텍스처_모음 = {}

# 공격 연출 - 공격 대상 그림 위에 공격 종류 그림(game/assets/attack/)을 잠깐 띄운다.
_연출_시간 = 1.0  # 초 - 떴다가 사라질 때까지
_연출_간격 = 0.15  # 한 번에 여러 타격이 쌓였으면 이만큼씩 늦춰 차례로 띄운다
_연출_첫지연 = 0.05  # 새로 만든 칸의 배치가 끝난 뒤 위치를 읽는다
_연출_칸비율 = (0.9, 0.6)  # 그림 칸 대비 최대 너비/높이
_연출_배율 = 3  # 칸에 맞춘 크기의 3배 - 칸 밖으로 넘친다
# 움직이는 몬스터 그림의 장면을 지금 시각에 맞추는 간격(초) - 장면 시간(보통 0.1초)보다 짧게
_장면_확인_간격 = 1 / 30


def _텍스처(경로):
    """몬스터 그림 텍스처(경로별로 한 번만 읽는다). 도트 그림이라 확대는 nearest."""
    if 경로 not in _텍스처_모음:
        텍스처 = CoreImage(경로).texture
        텍스처.mag_filter = "nearest"
        _텍스처_모음[경로] = 텍스처
    return _텍스처_모음[경로]


def _장면_텍스처들(경로, 장면):
    """몬스터 그림의 장면 텍스처 목록. 움직이는 그림은 장면을 격자로 이어 붙인 정지 그림이라
    (게임은 움직이는 웹피를 열지 못한다) 장면 정보(gameflow.적_그림_장면)대로 잘라 쓴다. 정지 그림이면 [그림 하나]."""
    전체 = _텍스처(경로)
    if not 장면:
        return [전체]
    가로, 세로, 열 = 장면["가로"], 장면["세로"], 장면["열"]
    # 텍스처 좌표는 아래에서 위로 센다 - 그림의 첫 줄이 텍스처의 맨 위다
    return [
        전체.get_region(
            (번호 % 열) * 가로, 전체.height - (번호 // 열 + 1) * 세로, 가로, 세로
        )
        for 번호 in range(len(장면["시간"]))
    ]


def _전리품_글(게임상태, 줄들):
    """전투 종료 팝업 글 - 아이템 줄("이름" / "이름 xN")은 레어도 색으로."""
    return "\n".join(
        아이템_이름_글_찾아서(게임상태, re.sub(r" x\d+$", "", 줄), 줄) for 줄 in 줄들
    )


# 아군 그림 크기 - 보통 크기 캐릭터 그림을 칸에 꽉 맞춘 크기 대비(2/3,
# 칸 바닥에 붙인다). 도트 하나의 크기는 모든 직업이 같다(gameflow.캐릭터_도트배율).
_아군그림_배율 = 2 / 3


def _상태아이콘_그리기(칸, 아이콘목록):
    """지금 캔버스에 칸 오른쪽 아래부터 상태 아이콘을 쌓아 그린다 - 위로 _아이콘_한줄개, 넘치면 왼쪽 줄.
    그린 것 [(이름, (x, y, w, h)), ...]을 돌려준다(화면 스모크가 확인한다)."""
    그린 = []
    for 번호, (이름, 파일) in enumerate(아이콘목록):
        경로 = _에셋_경로("status", 파일)
        if not 경로:
            continue
        텍스처 = _텍스처(경로)
        w, h = (크기 * _아이콘_배율 for 크기 in 텍스처.size)
        줄, 단 = divmod(번호, _아이콘_한줄개)
        x = 칸.right - _칸글_여백 - w - 줄 * (w + _아이콘_간격)
        y = 칸.y + _칸글_여백 + 단 * (h + _아이콘_간격)
        Rectangle(texture=텍스처, pos=(x, y), size=(w, h))
        그린.append((이름, (x, y, w, h)))
    return 그린


def _아군그림_맞추기(틀, 이미지):
    tw, th = 이미지.texture_size
    if not tw or not th:
        return
    도트 = gameflow.캐릭터_도트배율(틀.width, 틀.height, _아군그림_배율)
    이미지.size = (tw * 도트, th * 도트)  # 칸을 넘는 그림은 넘는 대로
    이미지.pos = (틀.center_x - 이미지.width / 2, 틀.y)


def _감옥그림_맞추기(틀, 이미지):
    """감옥 그림(얼음감옥/운석)은 칸에 꽉 맞춘 크기로 칸 바닥 가운데에 붙인다(캐릭터와 같은 바닥)."""
    tw, th = 이미지.texture_size
    if not tw or not th:
        return
    맞춤 = min(틀.width / tw, 틀.height / th)
    이미지.size = (tw * 맞춤, th * 맞춤)
    이미지.pos = (틀.center_x - 이미지.width / 2, 틀.y)


class 전투화면(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.선택모드 = None
        self._행동지불 = None  # 행동 선택 팝업에서 고른 수단(스킬 실행 때 넘긴다)
        self._자동진행_예약 = Clock.create_trigger(self._자동진행, 0.4)
        self._효과목록팝업 = None  # 상태 칸을 눌러 연 효과 목록 창
        self._엔진중 = False
        self.자동전투 = False  # [자동전투] 켜짐 - 이 전투 동안만(끝나면 꺼진다)
        self._그림칸 = {}  # 참가자 id -> 그 참가자의 그림 칸(공격 연출 위치)
        self._떠있는_연출 = {}  # 참가자 id -> 지금 떠 있는 연출 그림(새 것이 뜨면 바꾼다)

        # 상단(1170): 1줄 적 정사각형, 2줄 몬스터 그림, 3줄 파티원 그림, 4줄 파티원 정사각형.
        # 하단(1170): 1줄 전투 기록, 2~4줄 안내/행동 버튼 - screens_common "화면 배치".
        # 적 칸은 수가 다르면 간격이 바뀐다(고른간격줄), 아군 칸은 4명 기준 폭(파티칸줄). 그림 칸은 위아래 칸과 가운데가 맞는다.
        루트 = BoxLayout(orientation="vertical")
        상단 = BoxLayout(orientation="vertical", size_hint=(1, None), height=상단_높이)
        self.적상태틀 = 고른간격줄(size_hint=(1, None), height=정사각형_크기)
        상단.add_widget(self.적상태틀)
        self.적그래픽행 = 고른간격줄(넓힘=True, size_hint=(1, None), height=그림줄_높이)
        상단.add_widget(self.적그래픽행)
        self.아군그래픽행 = 파티칸줄(size_hint=(1, None), height=그림줄_높이)
        상단.add_widget(self.아군그래픽행)
        self.아군상태틀 = 파티칸줄(size_hint=(1, None), height=정사각형_크기)
        상단.add_widget(self.아군상태틀)
        루트.add_widget(상단)

        하단 = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            height=하단_높이,
            padding=(하단_좌우여백, 0, 하단_좌우여백, 하단_좌우여백),
            spacing=6,
        )
        self.로그스크롤 = ScrollView(size_hint=(1, 하단_첫줄_높이 / 하단_높이))
        self.로그라벨 = Label(
            text="",
            size_hint_y=None,
            halign="left",
            valign="top",
            font_size="14sp",
        )
        self.로그라벨.bind(
            texture_size=lambda inst, size: setattr(inst, "height", size[1]),
            width=lambda inst, w: setattr(inst, "text_size", (w, None)),
            # 새 문장이 붙어 길어지면 맨 아래(가장 최근 행동)로 내린다(#935)
            height=lambda *_: setattr(self.로그스크롤, "scroll_y", 0),
        )
        self.로그스크롤.add_widget(self.로그라벨)
        하단.add_widget(self.로그스크롤)
        나머지 = BoxLayout(
            orientation="vertical",
            size_hint=(1, 하단_나머지_높이 / 하단_높이),
            spacing=6,
        )
        self.안내라벨 = Label(text="", size_hint=(1, 0.1), font_size="14sp")
        나머지.add_widget(self.안내라벨)
        # 액션 버튼 - 일반공격/스킬, 아이템/도망, 자동전투/턴 넘기기.
        self.액션틀 = BoxLayout(orientation="vertical", size_hint=(1, 0.9), spacing=4)
        나머지.add_widget(self.액션틀)
        하단.add_widget(나머지)
        루트.add_widget(하단)

        self.add_widget(루트)

    # -------------------------------------------------
    # 상태/그래픽 박스 - 공용 라벨 생성 헬퍼
    # -------------------------------------------------

    def _중앙정렬_라벨(self, 문자열):
        """칸 글 - 줄마다 가로맞춤 라벨(긴 이름은 줄바꿈 대신 가로로 눌러 칸 폭에 맞춘다)."""
        틀 = BoxLayout(orientation="vertical", padding=dp(4))
        줄_상자_채우기(틀, 문자열.split("\n"), font_size="13sp")
        return 틀

    # -------------------------------------------------
    # 화면 갱신
    # -------------------------------------------------

    def 갱신(self, 신규=False):
        앱 = App.get_running_app()
        게임상태 = 앱.게임상태
        self.선택모드 = None

        if 신규:
            self.로그라벨.text = ""
            self.자동전투 = False

        if 게임상태 is None or 게임상태["전투상태"] is None:
            return

        참가자 = self._표시_갱신(게임상태)

        # 던전에서 전투가 시작되며 미뤄 둔 전투시작 반응(패스티스트 건)을 먼저
        # 처리한다(반응 선택 팝업을 띄워야 하므로 전투 화면에서 처리).
        if gameflow.전투시작_반응_대기중(게임상태):
            self._엔진_실행(
                lambda: gameflow.전투시작_반응_처리(게임상태), lambda _: self.갱신()
            )
            return

        if gameflow.전투_종료됨(게임상태):
            self.자동전투 = False
            self._전투종료_처리()
            return

        아군차례 = gameflow.아군_차례인가(게임상태)
        self._행동버튼_갱신(아군차례, 참가자)

        if 아군차례 and self.자동전투:
            self.안내라벨.text = f"{참가자['이름']}의 턴 (자동전투 중...)"
            # 0초 뒤 - 그 사이 [자동전투 중지] 입력을 받을 수 있게 한 턴씩 끊는다
            Clock.schedule_once(self._자동전투_진행, 0)
        elif 아군차례:
            self.안내라벨.text = f"{참가자['이름']}의 턴 - 행동을 선택하세요."
            채널링 = gameflow.채널링_확인대기(게임상태)
            if 채널링:  # 넨가드 - 쓴 다음 턴 시작에 유지할지 묻는다
                self._채널링_팝업(참가자, 채널링)
            elif gameflow.탑승_중인가(
                게임상태, 참가자
            ):  # 게이볼그 조종사 - 패턴 팝업을 바로 연다
                self._탑승_팝업_열기(참가자)
        else:
            self.안내라벨.text = f"{참가자['이름']}의 턴 (자동 진행 중...)"
            self._자동진행_예약()  # 이미 예약돼 있으면 더하지 않는다

    def _표시_갱신(self, 게임상태):
        """상태 박스와 새 로그만 다시 그린다(반응 팝업 직전에도 쓴다)."""
        참가자 = gameflow.현재_턴_참가자(게임상태)
        self._적_박스_갱신(게임상태, 참가자)
        self._아군_박스_갱신(게임상태, 참가자)
        for 로그항목 in gameflow.새_로그_가져오기(게임상태):
            for 문장 in gameflow.로그_문장들(로그항목):
                self.로그라벨.text += 문장 + "\n"
        self._공격연출_띄우기(gameflow.새_공격연출_가져오기(게임상태))
        return 참가자

    # -------------------------------------------------
    # 공격 연출
    # -------------------------------------------------

    def _공격연출_띄우기(self, 연출목록):
        for 번호, 연출 in enumerate(연출목록):
            Clock.schedule_once(
                lambda _dt, 연출=연출: self._공격연출_하나(연출),
                _연출_첫지연 + 번호 * _연출_간격,
            )

    def _공격연출_하나(self, 연출):
        """대상의 그림 칸 가로 가운데, 대상 크기(소형/중형/대형) 그림의 세로 가운데에 종류 그림을
        칸에 맞춰 띄우고(칸 바닥 아래로는 안 감 - gameflow.공격연출_바닥) _연출_시간 뒤 지운다.
        그 사이 칸이 다시 만들어졌으면(갱신) 띄우지 않는다."""
        칸 = self._그림칸.get(연출["대상id"])
        경로 = _에셋_경로("attack", gameflow.공격연출_그림파일(연출["종류"]))
        if 칸 is None or 칸.parent is None or not 경로:
            return
        텍스처 = _텍스처(경로)
        tw, th = 텍스처.size
        맞춤 = _연출_배율 * min(
            칸.width * _연출_칸비율[0] / tw, 칸.height * _연출_칸비율[1] / th
        )
        w, h = tw * 맞춤, th * 맞춤
        x, y = self.to_widget(*칸.to_window(칸.center_x, 칸.y), relative=True)
        배율 = gameflow.공격연출_크기배율(
            App.get_running_app().게임상태, 연출["대상id"]
        )
        y += gameflow.공격연출_바닥(칸.height, h, 배율)
        self._연출_지우기(연출["대상id"])
        그림 = Image(
            texture=텍스처,
            allow_stretch=True,
            size_hint=(None, None),
            size=(w, h),
            pos=(x - w / 2, y),
        )
        그림.공격연출 = 연출["종류"]  # 화면 스모크가 띄운 종류를 확인한다
        self.add_widget(그림)
        self._떠있는_연출[연출["대상id"]] = 그림
        Clock.schedule_once(
            lambda _dt: self._연출_지우기(연출["대상id"], 그림), _연출_시간
        )

    def _연출_지우기(self, 대상id, 그림=None):
        """대상의 떠 있는 연출을 지운다. 그림을 주면 그것이 아직 떠 있을 때만."""
        떠있는 = self._떠있는_연출.get(대상id)
        if 떠있는 is None or (그림 is not None and 떠있는 is not 그림):
            return
        del self._떠있는_연출[대상id]
        self.remove_widget(떠있는)

    # -------------------------------------------------
    # 반응 선택
    # -------------------------------------------------
    # 반응 자동 사용이나 연계 자동 사용이 꺼져 있으면 전투 동작(공격/스킬/턴 넘기기/적 턴/도망/
    # 전투시작 반응)을 작업 스레드에서 실행한다. 엔진이 반응 후보나 연계스킬을 만나면
    # 전투상태["반응선택"](= _반응_묻기)/["연계선택"](= _연계_묻기)을 부르고, 이 함수가 화면 스레드에
    # 팝업을 띄운 뒤 고를 때까지 작업 스레드를 기다리게 한다. 작업 중에는
    # 화면 입력을 막는다. 둘 다 켜져 있으면 화면 스레드에서 바로 실행하고 자동으로 쓴다.

    def _엔진_실행(self, 작업, 완료=None):
        if self._엔진중:
            return
        게임상태 = App.get_running_app().게임상태
        전투상태 = 게임상태["전투상태"]
        전투상태["반응선택"] = None if gameflow.반응_자동_여부() else self._반응_묻기
        전투상태["연계선택"] = None if gameflow.연계_자동_여부() else self._연계_묻기
        if 전투상태["반응선택"] is None and 전투상태["연계선택"] is None:
            결과 = 작업()
            if 완료:
                완료(결과)
            return
        self._엔진중 = True
        self.disabled = True

        def 끝(결과, 오류):
            self._엔진중 = False
            self.disabled = False
            전투상태["반응선택"] = None
            전투상태["연계선택"] = None
            if isinstance(오류, ValueError):
                self.안내라벨.text = str(오류)
                self.갱신()
                return
            if 오류 is not None:
                raise 오류
            if 완료:
                완료(결과)

        def 일():
            try:
                결과, 오류 = 작업(), None
            except Exception as 예외:  # 모두 받아 메인 스레드의 끝()에서 다시 던진다
                결과, 오류 = None, 예외
            Clock.schedule_once(lambda dt: 끝(결과, 오류))

        threading.Thread(target=일, daemon=True).start()

    def _반응_묻기(self, 참가자, 후보, 상황, 제목=None):
        """작업 스레드에서 불린다 - 팝업 결과(후보 번호 또는 None)를 기다렸다 돌려준다."""
        이벤트 = threading.Event()
        결과 = {}

        def 열기(dt):
            게임상태 = App.get_running_app().게임상태
            self._표시_갱신(게임상태)
            self._반응_팝업(
                참가자,
                후보,
                상황,
                lambda 번호: (결과.update(값=번호), 이벤트.set()),
                제목,
            )

        Clock.schedule_once(열기)
        이벤트.wait()
        return 결과.get("값")

    def _연계_묻기(self, 참가자, 후보, 상황):
        """연계스킬(수플렉스 썬더·귀참드라이브)을 쓸지 묻는다 - 반응 팝업과 같은 창, 제목만 다르다."""
        보조행동 = 참가자.get("행동자원", {}).get("보조행동", 0)
        return self._반응_묻기(
            참가자, 후보, 상황, f"연계 - {참가자['이름']} (보조행동 {보조행동})"
        )

    def _반응_팝업(self, 참가자, 후보, 상황, 끝, 제목=None):
        본문 = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12))
        상황라벨 = Label(text=상황, halign="left", valign="middle", size_hint=(1, 0.3))
        상황라벨.bind(size=lambda inst, size: setattr(inst, "text_size", size))
        본문.add_widget(상황라벨)
        반응행동 = 참가자.get("행동자원", {}).get("반응행동", 0)
        팝업 = Popup(
            title=제목 or f"반응 - {참가자['이름']} (반응행동 {반응행동})",
            content=본문,
            size_hint=(0.92, None),
            height=dp(200 + 64 * len(후보)),
            auto_dismiss=False,
        )

        def 선택(번호):
            팝업.dismiss(animation=False)
            끝(번호)

        목록 = BoxLayout(orientation="vertical", spacing=dp(6))
        for 번호, (이름, 설명) in enumerate(후보):
            버튼 = Button(
                text=f"{이름}  -  {설명}",
                halign="center",
                valign="middle",
                background_normal="",
                background_color=(0.22, 0.56, 0.86, 1),
            )
            버튼.bind(
                size=lambda inst, size: setattr(
                    inst, "text_size", (size[0] - dp(12), None)
                )
            )
            버튼.bind(on_release=lambda inst, n=번호: 선택(n))
            목록.add_widget(버튼)
        안함 = Button(
            text="사용 안 함",
            background_normal="",
            background_color=(0.3, 0.31, 0.35, 1),
        )
        안함.bind(on_release=lambda *_: 선택(None))
        목록.add_widget(안함)
        본문.add_widget(목록)
        팝업.open()

    def _적_박스_갱신(self, 게임상태, 현재참가자):
        적목록 = gameflow.적_칸_목록(게임상태)[:_적슬롯_최대]

        상태박스목록 = []
        그래픽박스목록 = []
        for 적 in 적목록:
            상태박스 = _테두리박스(_박스_테두리색)
            상태박스.add_widget(
                self._중앙정렬_라벨(
                    f"{gameflow.적_이름표(적)}\n{gameflow.적_HP표시(게임상태, 적)}"
                    + (
                        ""
                        if 적["생존"]
                        else ("\n(도망)" if 적.get("도망") else "\n(쓰러짐)")
                    )
                )
            )
            상태박스.disabled = not 적["생존"]
            상태박스.현재턴_표시(적 is 현재참가자)
            # 적 대상은 팝업에서 고르므로 칸 누르기는 효과 목록만
            상태박스.bind(on_release=lambda inst, p=적: self._효과목록_열기(p))
            상태박스목록.append(상태박스)

            그래픽박스 = _테두리박스(_박스_테두리색)
            그래픽박스.bind(pos=self._적그림_예약, size=self._적그림_예약)
            그래픽박스.bind(on_release=lambda inst, p=적: self._효과목록_열기(p))
            그래픽박스목록.append(그래픽박스)
            self._그림칸[적["id"]] = 그래픽박스

        self._챔피언버프목록 = [
            (그래픽박스목록[번호], gameflow.적_챔피언버프(적))
            for 번호, 적 in enumerate(적목록)
        ]
        self._적아이콘목록 = [
            (그래픽박스목록[번호], gameflow.상태_아이콘(게임상태, 적))
            for 번호, 적 in enumerate(적목록)
        ]

        # 적이 5마리보다 적으면 칸 사이 간격이 넓어져 가운데로 모인다.
        self.적상태틀.clear_widgets()
        self.적그래픽행.clear_widgets()
        for 상태박스, 그래픽박스 in zip(상태박스목록, 그래픽박스목록):
            self.적상태틀.add_widget(상태박스)
            self.적그래픽행.add_widget(그래픽박스)

        # 그림은 칸 안이 아니라 적 그래픽 줄 위층(canvas.after)에 그린다 - 대형이 옆 칸을
        # 넘을 수 있고, 그리는 순서로 앞뒤를 정한다(gameflow.적_그리기_순서).
        self._적그림목록 = [
            (
                그래픽박스목록[번호],
                # 도망친 적은 그림을 지운다(칸은 남긴다)
                None
                if 적.get("도망")
                else _에셋_경로("monster", gameflow.적_그림_파일(적)),
                gameflow.적_표시_배율(적),
            )
            for 번호, 적 in gameflow.적_그리기_순서(적목록)
        ]
        self._적그림_예약()

    def _적그림_예약(self, *_):
        Clock.unschedule(self._적그림_그리기)
        Clock.schedule_once(self._적그림_그리기, 0)

    def _적그림_그리기(self, *_):
        """몬스터 그림을 칸에 꽉 맞춘 크기(대형 1배)에 크기 배율을 곱해, 칸 바닥
        가운데(발바닥)에 맞춰 그린다. 지정이 없거나 파일이 없으면 빈 칸."""
        캔버스 = self.적그래픽행.canvas.after
        캔버스.clear()
        Clock.unschedule(self._적그림_장면_넘기기)
        # 움직이는 그림: (사각형, 장면 텍스처들, 장면별 시간(초)) - 장면을 넘길 때 사각형의 텍스처만 바꾼다
        self._적그림_움직임 = []
        self._적그림_장면번호 = []
        with 캔버스:
            Color(1, 1, 1, 1)
            for 칸, 경로, 배율 in getattr(self, "_적그림목록", []):
                if not 경로:
                    continue
                장면 = gameflow.적_그림_장면(os.path.basename(경로))
                장면들 = _장면_텍스처들(경로, 장면)
                텍스처 = 장면들[0]
                tw, th = 텍스처.size
                맞춤 = min(칸.width / tw, 칸.height / th) * 배율
                w, h = tw * 맞춤, th * 맞춤
                사각형 = Rectangle(
                    texture=텍스처, pos=(칸.center_x - w / 2, 칸.y), size=(w, h)
                )
                if len(장면들) > 1:
                    시간 = [밀리초 / 1000 for 밀리초 in 장면["시간"]]
                    self._적그림_움직임.append((사각형, 장면들, 시간))
            self._칸글_그리기()
        if self._적그림_움직임:
            self._적그림_장면_넘기기()
            Clock.schedule_interval(self._적그림_장면_넘기기, _장면_확인_간격)

    def _적그림_장면_넘기기(self, *_):
        """움직이는 몬스터 그림의 장면을 지금 시각에 맞춘다 - 그림마다 장면별 시간을 돌아 반복한다
        (모든 적이 같은 시계를 쓴다). 화면 스모크가 보도록 그림마다 지금 장면 번호를 남긴다."""
        지금 = Clock.get_boottime()
        self._적그림_장면번호 = []
        for 사각형, 장면들, 시간 in self._적그림_움직임:
            남은 = 지금 % sum(시간)
            번호 = 0
            while 남은 >= 시간[번호] and 번호 < len(시간) - 1:
                남은 -= 시간[번호]
                번호 += 1
            if 사각형.texture is not 장면들[번호]:
                사각형.texture = 장면들[번호]
            self._적그림_장면번호.append(번호)

    def on_leave(self, *args):
        Clock.unschedule(self._적그림_장면_넘기기)

    def _칸글_그리기(self):
        """그림 칸 위에 겹치는 글 - 몬스터 그림보다 나중에 그려 언제나 보인다.
        챔피언 버프: 칸 위쪽부터 한 줄에 하나씩, 흰 글자 가운데 정렬,
        배경 없음. 칸 오른쪽 아래는 상태 아이콘 자리다."""
        self._그린_칸글 = []  # (칸, 글, (x, y, w, h)) - 화면 스모크가 확인한다
        self._그린_적아이콘 = [  # (칸, 이름, (x, y, w, h)) - 화면 스모크가 확인한다
            (칸, 이름, 자리)
            for 칸, 목록 in getattr(self, "_적아이콘목록", [])
            for 이름, 자리 in _상태아이콘_그리기(칸, 목록)
        ]
        for 칸, 버프목록 in getattr(self, "_챔피언버프목록", []):
            y = 칸.top - _칸글_여백
            for 이름 in 버프목록:
                글 = CoreLabel(text=이름, font_size=_칸글_크기)
                글.refresh()
                tw, th = 글.texture.size
                y -= th
                x = 칸.center_x - tw / 2
                Rectangle(texture=글.texture, pos=(x, y), size=(tw, th))
                self._그린_칸글.append((칸, 이름, (x, y, tw, th)))

    def _아군_박스_갱신(self, 게임상태, 현재참가자):
        self.아군상태틀.clear_widgets()
        self.아군그래픽행.clear_widgets()

        아군목록 = gameflow.아군_목록(게임상태)
        캐릭터들 = [a for a in 아군목록 if not a.get("인형")][:_아군슬롯_최대]
        인형들 = [a for a in 아군목록 if a.get("인형")][:1]
        칸수 = _아군슬롯_최대 + len(인형들)
        self.아군상태틀.칸수 = self.아군그래픽행.칸수 = 칸수
        self._아군아이콘목록 = []
        for 아군 in 캐릭터들 + 인형들:
            상태박스 = _테두리박스(_박스_테두리색)
            음주 = gameflow.음주_표시(아군["상태이상"])
            상태 = "\n(쓰러짐)" if not 아군["생존"] else (f"\n({음주})" if 음주 else "")
            최대HP = gameflow.캐릭터_최대HP(게임상태, 아군["원본"])
            # 인형은 MP가 없다 - 이름과 HP만
            MP줄 = (
                ""
                if 아군.get("인형")
                else f"\nMP {아군['현재MP']}/{gameflow.캐릭터_최대MP(게임상태, 아군['원본'])}"
            )
            상태박스.add_widget(
                self._중앙정렬_라벨(
                    f"{아군['이름']}\nHP {아군['현재HP']}/{최대HP}{MP줄}{상태}"
                )
            )
            # 아군단일 스킬 대상 선택용, 대상을 고르는 중이 아니면 효과 목록.
            상태박스.bind(on_release=lambda inst, p=아군: self._아군_선택(p))
            상태박스.현재턴_표시(아군 is 현재참가자)
            self.아군상태틀.add_widget(상태박스)

            그래픽박스 = _테두리박스(_박스_테두리색)
            # 캐릭터별 직업 기반 초상화(gameflow.초상화_코드) - 던전
            # 지도용 "플레이어 초상화"와는 별개다. 칸에 꽉 맞춘 크기의
            # _아군그림_배율로 줄여 칸 바닥 가운데에 붙인다.
            틀 = FloatLayout()
            # 감옥(얼음감옥/운석)에 갇혔으면 감옥 그림을 캐릭터 뒤(뒤)와 위(앞)에 겹친다
            감옥뒤, 감옥앞 = gameflow.감옥_그림(게임상태, 아군)
            감옥그림들 = []

            def 감옥그림(파일):
                그림 = Image(
                    allow_stretch=True,
                    size_hint=(None, None),
                    source=_에셋_경로("monster", 파일),
                )
                그림.감옥그림 = 파일  # 스모크가 겹친 순서를 확인한다
                감옥그림들.append(그림)
                틀.add_widget(그림)

            if 감옥뒤:
                감옥그림(감옥뒤)
            이미지 = Image(
                allow_stretch=True,
                size_hint=(None, None),
                # 인형 그림은 아직 없다 - 칸만 두고 비운다
                source=""
                if 아군.get("인형")
                else _캐릭터이미지_경로(gameflow.초상화_코드(아군["원본"])),
                opacity=0 if 아군.get("인형") else 1,
            )
            _도트_필터(이미지)
            틀.add_widget(이미지)
            if 감옥앞:
                감옥그림(감옥앞)

            def 맞추기(*_, 틀=틀, 이미지=이미지, 감옥그림들=감옥그림들):
                _아군그림_맞추기(틀, 이미지)
                for 그림 in 감옥그림들:
                    _감옥그림_맞추기(틀, 그림)

            틀.bind(pos=맞추기, size=맞추기)
            이미지.bind(texture_size=맞추기)
            for 그림 in 감옥그림들:
                그림.bind(texture_size=맞추기)
            그래픽박스.add_widget(틀)
            그래픽박스.칸번호 = len(self.아군그래픽행.children)  # 파티칸줄 배치 순서
            그래픽박스.그림폭 = 이미지.texture_size[0]
            self.아군그래픽행.add_widget(그래픽박스)
            self._그림칸[아군["id"]] = 그래픽박스
            그래픽박스.bind(on_release=lambda inst, p=아군: self._효과목록_열기(p))
            # 상태 아이콘은 아군 그래픽 줄 위층에 - 캐릭터·감옥 그림보다 위
            self._아군아이콘목록.append(
                (그래픽박스, gameflow.상태_아이콘(게임상태, 아군))
            )
            그래픽박스.bind(pos=self._아군아이콘_예약, size=self._아군아이콘_예약)
        self._아군그림_겹침순서()
        self._아군아이콘_예약()

    def _아군그림_겹침순서(self):
        """칸을 넘는 넓은 그림을 먼저(뒤에) 그려 이웃 캐릭터 뒤로 가려지게 한다.
        자리는 칸번호로 정해지므로(파티칸줄) 위젯을 다시 넣어도 위치는 그대로다."""
        박스들 = sorted(self.아군그래픽행.children, key=lambda w: w.칸번호)
        순서 = gameflow.캐릭터_그리는_순서([w.그림폭 for w in 박스들])
        self.아군그래픽행.clear_widgets()
        for 번호 in 순서:
            self.아군그래픽행.add_widget(박스들[번호])

    def _아군아이콘_예약(self, *_):
        Clock.unschedule(self._아군아이콘_그리기)
        Clock.schedule_once(self._아군아이콘_그리기, 0)

    def _아군아이콘_그리기(self, *_):
        캔버스 = self.아군그래픽행.canvas.after
        캔버스.clear()
        with 캔버스:
            Color(1, 1, 1, 1)
            self._그린_아군아이콘 = [  # (칸, 이름, (x, y, w, h)) - 화면 스모크가 확인한다
                (칸, 이름, 자리)
                for 칸, 목록 in getattr(self, "_아군아이콘목록", [])
                for 이름, 자리 in _상태아이콘_그리기(칸, 목록)
            ]

    def _자동진행(self, *args):
        앱 = App.get_running_app()
        게임상태 = 앱.게임상태
        if (
            게임상태 is None
            or 게임상태["전투상태"] is None
            or self._엔진중
            or gameflow.전투_종료됨(게임상태)
            or gameflow.아군_차례인가(
                게임상태
            )  # 그 사이 아군 차례가 됐으면 넘기지 않는다
        ):
            return
        self._엔진_실행(lambda: gameflow.턴_넘기기(게임상태), lambda _: self.갱신())

    # -------------------------------------------------
    # 행동 버튼 (좌상 일반공격/우상 스킬/중좌 아이템/
    # 중우 도망/하단 전체 턴 넘기기)
    # -------------------------------------------------

    def _행동버튼_갱신(self, 아군차례, 참가자):
        self.액션틀.clear_widgets()

        행1 = BoxLayout(orientation="horizontal", spacing=4)
        일반공격버튼 = Button(text="일반공격")
        일반공격버튼.disabled = not (
            아군차례
            and gameflow.일반공격_가능여부(App.get_running_app().게임상태, 참가자)
        )
        일반공격버튼.bind(on_release=lambda *_: self._일반공격_클릭())
        행1.add_widget(일반공격버튼)

        스킬버튼 = Button(text="스킬")
        스킬버튼.disabled = not 아군차례
        스킬버튼.bind(on_release=lambda *_: self._스킬_버튼_클릭(참가자))
        행1.add_widget(스킬버튼)
        self.액션틀.add_widget(행1)

        행2 = BoxLayout(orientation="horizontal", spacing=4)
        아이템버튼 = Button(text="아이템")
        아이템버튼.disabled = not 아군차례
        아이템버튼.bind(on_release=lambda *_: self._아이템_클릭())
        행2.add_widget(아이템버튼)

        도망버튼 = Button(text="도망")
        도망버튼.disabled = not 아군차례
        도망버튼.bind(on_release=lambda *_: self._도망_클릭())
        행2.add_widget(도망버튼)
        self.액션틀.add_widget(행2)

        행3 = BoxLayout(orientation="horizontal", spacing=4)
        자동전투버튼 = Button(text="자동전투 중지" if self.자동전투 else "자동전투")
        자동전투버튼.bind(on_release=lambda *_: self._자동전투_클릭())
        행3.add_widget(자동전투버튼)

        턴넘기기버튼 = Button(text="턴 넘기기")
        턴넘기기버튼.disabled = not 아군차례 or self.자동전투
        턴넘기기버튼.bind(on_release=lambda *_: self._턴넘기기_클릭())
        행3.add_widget(턴넘기기버튼)
        self.액션틀.add_widget(행3)

        if 아군차례 and gameflow.탑승_중인가(App.get_running_app().게임상태, 참가자):
            # 게이볼그 조종사 - [게이볼그]가 패턴 팝업을 다시 열고, 아이템·도망은 쓰지 않는다
            스킬버튼.text = "게이볼그"
            아이템버튼.disabled = 도망버튼.disabled = True

        if self.자동전투:  # 자동전투 중에는 [자동전투 중지]만 누를 수 있다
            for 버튼 in (일반공격버튼, 스킬버튼, 아이템버튼, 도망버튼):
                버튼.disabled = True

    def _탑승_팝업_열기(self, 참가자):
        """게이볼그 조종사의 패턴 팝업 - 자기 부위 패턴만 누를 수 있고, [턴 종료]는 차례를 넘긴다."""
        선택지 = gameflow.탑승_패턴_선택지(App.get_running_app().게임상태, 참가자)
        self.안내라벨.text = f"{참가자['이름']}의 턴 - 게이볼그 패턴을 고르세요."
        self._탑승팝업 = _탑승패턴팝업(  # 화면 스모크가 확인한다
            선택지, self._탑승_패턴_고름, self._턴넘기기_클릭
        )
        self._탑승팝업.open()

    def _탑승_패턴_고름(self, 패턴):
        self.선택모드 = ("탑승", 패턴)
        self.안내라벨.text = f"'{패턴}' 대상을 선택하세요."
        self._대상_팝업_열기(f"'{패턴}' 대상")

    def _스킬_버튼_클릭(self, 참가자):
        """ "스킬" 버튼 - 보유 스킬 목록을 팝업(_스킬선택팝업)으로 띄운다. 게이볼그 조종사면 패턴 팝업."""
        앱 = App.get_running_app()
        게임상태 = 앱.게임상태
        if gameflow.탑승_중인가(게임상태, 참가자):
            self._탑승_팝업_열기(참가자)
            return
        스킬데이터모음 = 게임상태["스킬데이터모음"]

        항목목록 = []
        for 이름 in 참가자["원본"].get("보유스킬", []):
            스킬데이터 = 스킬데이터모음.get(이름)
            if 스킬데이터 is None:
                continue
            # 이름 | 남은 횟수 | MP | 지금 낼 행동 - 반응스킬은 [반응]으로 보이되 누를 수 없다
            줄 = gameflow.스킬_팝업_줄(게임상태, 참가자, 이름)
            항목목록.append((이름, 스킬데이터, 줄["가능"], 줄))

        if not 항목목록:
            self.안내라벨.text = "사용할 수 있는 스킬이 없습니다."
            return

        _스킬선택팝업(항목목록, self._스킬_클릭).open()

    def _일반공격_클릭(self):
        self.선택모드 = ("일반공격",)
        self.안내라벨.text = "일반공격할 대상을 선택하세요."
        self._대상_팝업_열기("일반공격 대상")

    def _대상_팝업_열기(self, 제목):
        """적 대상 고르기 팝업(_대상선택팝업)을 연다. 고르면 _대상_선택으로 넘긴다.
        살아 있는 적과 감옥(얼음감옥/운석 - 아군이 때려 부술 수 있다)이 나온다."""
        적목록 = gameflow.공격대상_목록(App.get_running_app().게임상태)
        _대상선택팝업(제목, 적목록, self._대상_선택, self._대상선택_취소).open()

    def _대상선택_취소(self):
        self.선택모드 = None
        self._행동지불 = None
        참가자 = gameflow.현재_턴_참가자(App.get_running_app().게임상태)
        self.안내라벨.text = f"{참가자['이름']}의 턴 - 행동을 선택하세요."

    def _실제_타겟(self, 스킬데이터):
        """스킬의 실제 타겟 종류(gameflow.스킬_실제_타겟 참고)."""
        return gameflow.스킬_실제_타겟(App.get_running_app().게임상태, 스킬데이터)

    def _스킬_클릭(self, 이름, 스킬데이터):
        """일반행동을 낼 수단이 둘 이상이면(쇼타임행동/일반행동/보조행동) 먼저
        행동 선택 팝업을 띄우고, 고른 수단은 실행할 때 넘긴다(self._행동지불)."""
        self._행동지불 = None
        앱 = App.get_running_app()
        참가자 = gameflow.현재_턴_참가자(앱.게임상태)
        선택지 = gameflow.스킬_행동선택지(앱.게임상태, 참가자, 이름)
        if len(선택지) < 2:
            self._스킬_대상_고르기(이름, 스킬데이터)
            return

        def 고름(수단):
            self._행동지불 = 수단
            self._스킬_대상_고르기(이름, 스킬데이터)

        self.안내라벨.text = f"'{이름}'에 사용할 행동을 선택하세요."
        _행동선택팝업(
            f"'{이름}' 사용 행동",
            [
                (수단, f"{수단} (남은 {gameflow.행동수단_남은수(참가자, 수단)})")
                for 수단 in 선택지
            ],
            고름,
            self._대상선택_취소,
        ).open()

    def _스킬_대상_고르기(self, 이름, 스킬데이터):
        타겟 = self._실제_타겟(스킬데이터)
        if 타겟 == "적단일":
            self.선택모드 = ("스킬", 이름)
            self.안내라벨.text = f"'{이름}' 사용 대상을 선택하세요."
            self._대상_팝업_열기(f"'{이름}' 대상")
        elif 타겟 == "적3체":
            self.선택모드 = ("스킬", 이름)
            self.안내라벨.text = (
                f"'{이름}' 중심 대상을 선택하세요 (양옆 1체씩 함께 맞습니다)."
            )
            self._대상_팝업_열기(f"'{이름}' 중심 대상")
        elif 타겟 == "적또는아군단일":
            # 채찍질 - 적과 아군을 한 팝업에서 고른다(적이면 공격, 아군이면 버프)
            self.선택모드 = ("스킬", 이름)
            self.안내라벨.text = f"'{이름}' 대상(적 또는 아군)을 선택하세요."
            _대상선택팝업(
                f"'{이름}' 대상",
                gameflow.양쪽대상_목록(App.get_running_app().게임상태),
                self._대상_선택,
                self._대상선택_취소,
            ).open()
        elif 타겟 == "아군단일":
            self.선택모드 = ("스킬아군", 이름)
            self.안내라벨.text = f"'{이름}'을(를) 사용할 아군을 선택하세요."
        elif 타겟 == "적반복지정":
            # 타격 횟수만큼 대상 팝업에서 적을 차례로 고른다. 다 고르면 실행.
            앱 = App.get_running_app()
            횟수 = max(
                1, gameflow.현재참가자_수치(앱.게임상태, 스킬데이터.get("공격횟수", 1))
            )
            self.선택모드 = ("반복지정", 이름, 횟수, [])
            self.안내라벨.text = f"'{이름}' 대상을 {횟수}번 선택하세요 (1/{횟수})."
            self._대상_팝업_열기(f"'{이름}' 대상 (1/{횟수})")
        else:
            self._스킬_실행(이름, None)

    def _효과목록_열기(self, 참가자):
        """칸을 누르면 그 참가자에게 적용 중인 효과 목록 팝업을 연다."""
        게임상태 = App.get_running_app().게임상태
        이름 = 참가자["이름"].replace("\n", " ")
        self._효과목록팝업 = _효과목록팝업(  # 화면 스모크가 확인한다
            f"{이름} - 적용 중인 효과", gameflow.상태_목록(게임상태, 참가자)
        )
        self._효과목록팝업.open()

    def _아군_선택(self, 아군참가자):
        if self.선택모드 is None:
            self._효과목록_열기(아군참가자)
            return
        if self.선택모드[0] != "스킬아군":
            return
        if not 아군참가자["생존"]:
            self.안내라벨.text = "쓰러진 아군은 대상으로 고를 수 없습니다."
            return
        _, 이름 = self.선택모드
        self.선택모드 = None
        self._스킬_실행(이름, 아군참가자)

    def _대상_선택(self, 적참가자):
        if self.선택모드 is None or not 적참가자["생존"]:
            return
        종류 = self.선택모드[0]
        if 종류 == "반복지정":
            self._반복지정_선택(적참가자)
            return
        if 종류 == "일반공격":
            self.선택모드 = None
            self._일반공격_실행(적참가자)
        elif 종류 == "탑승":  # 게이볼그 패턴 - 쓰면 조종사 차례가 끝난다
            _, 패턴 = self.선택모드
            self.선택모드 = None
            앱 = App.get_running_app()
            self._오류표시_실행(
                lambda: gameflow.탑승_패턴사용(앱.게임상태, 패턴, 적참가자)
            )
        elif 종류 == "스킬":
            _, 이름 = self.선택모드
            self.선택모드 = None
            self._스킬_실행(이름, 적참가자)
        elif 종류 == "투척":
            _, 이름 = self.선택모드
            self.선택모드 = None
            앱 = App.get_running_app()
            self._오류표시_실행(
                lambda: gameflow.아군_투척아이템사용(앱.게임상태, 이름, 적참가자)
            )

    def _반복지정_선택(self, 적참가자):
        """ "적반복지정" 스킬의 대상을 한 번 추가한다. 은신(지정불가) 대상은
        고를 수 없고, "중복지정가능"이 False면 같은 적을 두 번 고를 수 없으며,
        "대상당피격제한"이 있으면 그 횟수를 넘길 수 없다."""
        _, 이름, 횟수, 목록 = self.선택모드
        거부 = self._반복지정_거부사유(이름, 목록, 적참가자)
        if 거부 is None:
            목록.append(적참가자)
            if len(목록) >= 횟수:
                self.선택모드 = None
                self._스킬_실행(이름, 목록[0], 지정대상목록=list(목록))
                return
            self.안내라벨.text = (
                f"'{이름}' 대상을 선택하세요 ({len(목록) + 1}/{횟수}) - "
                f"고른 대상: {', '.join(p['이름'] for p in 목록)}"
            )
        else:
            self.안내라벨.text = 거부
        # 다 고를 때까지(또는 [취소]까지) 대상 팝업을 다시 연다
        self._대상_팝업_열기(f"'{이름}' 대상 ({len(목록) + 1}/{횟수})")

    def _반복지정_거부사유(self, 이름, 목록, 적참가자):
        """이 적을 반복지정 대상으로 더 고를 수 없으면 그 안내 문구, 고를 수 있으면 None."""
        앱 = App.get_running_app()
        스킬데이터 = 앱.게임상태["스킬데이터모음"][이름]
        if gameflow.지정불가_상태인가(앱.게임상태, 적참가자):
            return f"{적참가자['이름']}은(는) 지정할 수 없는 상태입니다."
        이미 = sum(1 for p in 목록 if p is 적참가자)
        if 이미 and not 스킬데이터.get("중복지정가능", True):
            return "같은 적을 두 번 고를 수 없습니다."
        제한 = 스킬데이터.get("대상당피격제한")
        if 제한 is not None:
            제한 = gameflow.현재참가자_수치(앱.게임상태, 제한)
            if 이미 >= 제한:
                return f"한 적은 최대 {제한}번까지 고를 수 있습니다."
        return None

    def _일반공격_실행(self, 대상):
        앱 = App.get_running_app()
        self._오류표시_실행(lambda: gameflow.아군_일반공격(앱.게임상태, 대상))

    def _스킬_실행(self, 이름, 대상, 지정대상목록=None):
        앱 = App.get_running_app()
        행동지불, self._행동지불 = self._행동지불, None

        def 쓰기():
            결과 = gameflow.아군_스킬사용(
                앱.게임상태,
                이름,
                대상,
                지정대상목록=지정대상목록,
                행동지불=행동지불,
            )
            if isinstance(결과, dict) and 결과.get("캐스팅"):
                # 축염포 - 쓰는 순간 턴이 끝나고 밀린 차례까지 진행한다
                gameflow.턴_넘기기(앱.게임상태)
            return 결과

        self._오류표시_실행(쓰기)

    def _오류표시_실행(self, 작업):
        """ValueError(자원 부족 등)는 안내 문구로 보여주고 화면은 그대로 둔다."""

        def 감싼작업():
            try:
                return 작업(), None
            except ValueError as 오류:
                return None, 오류

        def 완료(결과):
            _, 오류 = 결과
            if 오류 is not None:
                self.안내라벨.text = str(오류)
                return
            self.갱신()

        self._엔진_실행(감싼작업, 완료)

    # -------------------------------------------------
    # 자동전투 - 아군 차례마다 무작위 적을 일반공격, 못 하면 턴 넘기기.
    # 반응은 자동 사용, 대기 없이 한 턴씩 이어서 진행한다.
    # -------------------------------------------------

    def _자동전투_클릭(self):
        self.자동전투 = not self.자동전투
        self.선택모드 = None
        self.갱신()

    def _자동전투_진행(self, *_):
        앱 = App.get_running_app()
        게임상태 = 앱.게임상태
        if (
            not self.자동전투
            or self._엔진중
            or 게임상태 is None
            or 게임상태["전투상태"] is None
            or gameflow.전투_종료됨(게임상태)
            or not gameflow.아군_차례인가(게임상태)
        ):
            return
        게임상태["전투상태"]["반응선택"] = None  # 반응 자동 사용
        게임상태["전투상태"]["연계선택"] = None  # 연계 자동 사용
        try:
            gameflow.자동전투_한_턴(게임상태)
        except ValueError as 오류:
            self.자동전투 = False
            self.안내라벨.text = str(오류)
        self.갱신()

    def _턴넘기기_클릭(self):
        앱 = App.get_running_app()
        self._엔진_실행(lambda: gameflow.턴_넘기기(앱.게임상태), lambda _: self.갱신())

    def _아이템_클릭(self):
        """ "아이템" 버튼 - 소지품의 회복포션, 버프포션, 소환 아이템, 주류는 보조행동 1개로
        자신에게 쓴다(주류는 취기가 쌓인다). 투척 아이템은 일반행동 1개로 적에게 던진다."""
        게임상태 = App.get_running_app().게임상태
        항목목록 = [
            (
                (종류, 이름),
                None,
                사유 is None,
                f"{이름} x{개수}"
                + (" (일반행동)" if 종류 == "투척 아이템" else "")
                + (" (행동 없음)" if 종류 == "인형" else "")
                + (f"\n({사유})" if 사유 else ""),
            )
            for 종류, 목록 in (
                ("포션", gameflow.아군_회복포션_목록(게임상태)),
                ("버프포션", gameflow.아군_버프포션_목록(게임상태)),
                ("소환 아이템", gameflow.아군_소환아이템_목록(게임상태)),
                ("주류", gameflow.아군_주류_목록(게임상태)),
                ("부여", gameflow.아군_부여아이템_목록(게임상태)),
                ("투척 아이템", gameflow.아군_투척아이템_목록(게임상태)),
                ("인형", gameflow.아군_인형_목록(게임상태)),
            )
            for 이름, 개수, 사유 in 목록
        ]
        if not 항목목록:
            self.안내라벨.text = "사용할 수 있는 아이템이 없습니다."
            return
        _스킬선택팝업(
            항목목록,
            lambda 키, _: self._아이템_실행(*키),
            제목="아이템 (보조행동, 투척은 일반행동)",
        ).open()

    def _아이템_실행(self, 종류, 이름):
        앱 = App.get_running_app()
        if 종류 == "투척 아이템":
            self.선택모드 = ("투척", 이름)
            if gameflow.투척아이템_타겟(이름) == "적3체":
                self.안내라벨.text = (
                    f"'{이름}' 중심 대상을 선택하세요 (양옆 1체씩 함께 맞습니다)."
                )
                self._대상_팝업_열기(f"'{이름}' 중심 대상")
            else:
                self.안내라벨.text = f"'{이름}'을(를) 던질 대상을 선택하세요."
                self._대상_팝업_열기(f"'{이름}' 대상")
            return
        if 종류 == "주류":
            self._오류표시_실행(lambda: gameflow.아군_주류사용(앱.게임상태, 이름))
            return
        if 종류 == "인형":
            self._오류표시_실행(lambda: gameflow.인형_사용(앱.게임상태, 이름))
            return
        if 종류 == "소환 아이템":
            self._오류표시_실행(lambda: gameflow.아군_소환아이템사용(앱.게임상태, 이름))
            return
        if 종류 == "버프포션":
            self._오류표시_실행(lambda: gameflow.아군_버프포션사용(앱.게임상태, 이름))
            return
        if 종류 == "부여":  # 속성 플라스크
            self._오류표시_실행(lambda: gameflow.아군_부여아이템사용(앱.게임상태, 이름))
            return
        self._오류표시_실행(lambda: gameflow.아군_포션사용(앱.게임상태, 이름))

    # -------------------------------------------------
    # 도망
    # -------------------------------------------------

    def _도망_클릭(self):
        막힘 = gameflow.도망_막는_상태이상(App.get_running_app().게임상태)
        if 막힘:
            self._도망불가_팝업(막힘)
            return
        확인라벨 = Label(text="도망치시겠습니까?")

        버튼틀 = BoxLayout(orientation="horizontal", size_hint=(1, 0.3), spacing=8)
        예버튼 = Button(text="예")
        아니오버튼 = Button(text="아니오")
        뒤로키_버튼(아니오버튼)
        버튼틀.add_widget(예버튼)
        버튼틀.add_widget(아니오버튼)

        본문 = BoxLayout(orientation="vertical", spacing=12, padding=12)
        본문.add_widget(확인라벨)
        본문.add_widget(버튼틀)

        팝업 = Popup(
            title="도망", content=본문, size_hint=(0.7, 0.35), auto_dismiss=False
        )
        예버튼.bind(on_release=lambda *_: self._도망_확인(팝업))
        아니오버튼.bind(on_release=lambda *_: 팝업.dismiss())
        팝업.open()

    def _채널링_팝업(self, 참가자, 이름들):
        """채널링(넨가드)을 유지할지 묻는다. 유지하면 이번 턴이 끝날 때까지 남지만 다른 행동을 하면 풀린다."""
        목록 = ", ".join(이름들)
        안내 = Label(
            text=f"{목록} 채널링을 유지할까요?\n유지해도 이번 턴에 다른 행동을 하면 풀립니다.",
            halign="center",
        )
        본문 = BoxLayout(orientation="vertical", spacing=12, padding=12)
        본문.add_widget(안내)
        팝업 = Popup(
            title=f"채널링 - {참가자['이름']}",
            content=본문,
            size_hint=(0.85, 0.4),
            auto_dismiss=False,
        )

        def 고름(유지):
            팝업.dismiss(animation=False)
            gameflow.채널링_선택(App.get_running_app().게임상태, 유지=유지)
            self.갱신()

        버튼줄 = BoxLayout(spacing=12, size_hint=(1, 0.4))
        for 글, 유지 in (("유지", True), ("해제", False)):
            버튼 = Button(text=글)
            버튼.bind(on_release=lambda *_, 유지=유지: 고름(유지))
            if 유지:
                뒤로키_버튼(버튼)  # [뒤로] 키는 유지(아무것도 바꾸지 않는 쪽)
            버튼줄.add_widget(버튼)
        본문.add_widget(버튼줄)
        팝업.open()

    def _도망불가_팝업(self, 막힘):
        """파티 중 누가 어떤 상태이상 때문에 도망칠 수 없는지 보여준다.
        [확인]은 닫기만 한다(턴은 그대로)."""
        줄들 = ["도망 칠 수 없습니다."]
        for 이름, 상태이상들 in 막힘:
            줄들.append(f"대상 : {이름}")
            줄들.append(f"상태이상 : {', '.join(상태이상들)}")
        안내라벨 = Label(text="\n".join(줄들), halign="center")

        확인버튼 = Button(text="확인", size_hint=(1, 0.3))
        뒤로키_버튼(확인버튼)

        본문 = BoxLayout(orientation="vertical", spacing=12, padding=12)
        본문.add_widget(안내라벨)
        본문.add_widget(확인버튼)

        팝업 = Popup(
            title="도망", content=본문, size_hint=(0.7, 0.4), auto_dismiss=False
        )
        확인버튼.bind(on_release=lambda *_: 팝업.dismiss())
        팝업.open()

    def _도망_확인(self, 팝업):
        팝업.dismiss()
        앱 = App.get_running_app()
        self._엔진_실행(
            lambda: gameflow.아군_도망시도(앱.게임상태), lambda _: self.갱신()
        )

    # -------------------------------------------------
    # 전투 종료
    # -------------------------------------------------

    def _전투종료_처리(self):
        """전투가 끝나면 결과를 정리하고(승리면 전리품 지급) 결과 팝업을 띄운다.
        [확인]을 누르면 마을/던전으로 돌아간다."""
        앱 = App.get_running_app()
        결과 = gameflow.전투_결과_정리(앱.게임상태)
        줄들 = gameflow.전투_종료_문구(앱.게임상태, 결과)
        if self._효과목록팝업:  # 열어 둔 채 끝나면 던전/마을까지 남는다
            self._효과목록팝업.dismiss(animation=False)
        self.안내라벨.text = 줄들[0]
        self.액션틀.clear_widgets()
        if 결과 == "연속전투":
            self._연속전투_팝업(줄들)
            return

        안내 = Label(text=_전리품_글(앱.게임상태, 줄들), halign="center", markup=True)
        확인버튼 = Button(text="확인", size_hint=(1, None), height=dp(48))
        뒤로키_버튼(확인버튼)
        본문 = BoxLayout(orientation="vertical", spacing=12, padding=12)
        본문.add_widget(안내)

        # 승리하면 [확인] 위에 [전투 보상] - 받거나 포기하기 전에는 [확인]을 잠근다
        보상대기 = gameflow.전투_보상_대기중(앱.게임상태)
        if 보상대기:
            보상버튼 = Button(text="전투 보상", size_hint=(1, None), height=dp(48))
            확인버튼.disabled = True

            def 보상끝():
                # 연속전투면 보상이 하나 더 남는다 - 그때는 [전투 보상]을 한 번 더 누른다
                if not gameflow.전투_보상_대기중(앱.게임상태):
                    보상버튼.disabled = True
                    확인버튼.disabled = False
                # 받은 보상 아이템을 전리품 줄에 더해 다시 쓴다(포기면 그대로)
                새줄들 = gameflow.전투_종료_문구(앱.게임상태, 결과)
                안내.text = _전리품_글(앱.게임상태, 새줄들)
                팝업.size_hint_y = 팝업높이(새줄들)

            보상버튼.bind(
                on_release=lambda *_: _전투보상팝업(
                    gameflow.전투_보상_칸(앱.게임상태), 보상끝
                ).open()
            )
            본문.add_widget(보상버튼)
        본문.add_widget(확인버튼)

        def 팝업높이(줄목록):
            return min(0.85, 0.25 + 0.05 * len(줄목록) + (0.08 if 보상대기 else 0))

        팝업 = Popup(
            title="전투 종료",
            content=본문,
            size_hint=(0.7, 팝업높이(줄들)),
            auto_dismiss=False,
        )

        def 확인(*_):
            팝업.dismiss()
            self._전투종료_이동(결과)

        확인버튼.bind(on_release=확인)
        팝업.open()

    def _연속전투_팝업(self, 줄들):
        """공어 연속전투 - 보상 전에 공왕 크로쿠타가 나타났다고 알리고 [전투 시작]으로 바로 싸운다."""
        앱 = App.get_running_app()
        본문 = BoxLayout(orientation="vertical", spacing=12, padding=12)
        본문.add_widget(Label(text="\n".join(줄들), halign="center"))
        시작버튼 = Button(text="전투 시작", size_hint=(1, None), height=dp(48))
        뒤로키_버튼(시작버튼)
        본문.add_widget(시작버튼)
        팝업 = Popup(
            title="연속전투",
            content=본문,
            size_hint=(0.7, 0.35),
            auto_dismiss=False,
        )

        def 시작(*_):
            팝업.dismiss()
            gameflow.연속전투_시작(앱.게임상태)
            self.갱신(신규=True)

        시작버튼.bind(on_release=시작)
        팝업.open()

    def _전투종료_이동(self, 결과):
        앱 = App.get_running_app()
        if 결과 == "적승리":
            # 이번 프로토타입에는 별도의 부활/페널티 시스템이 없다
            # (town_system.휴식_처리의 주석 참고 - "마을에 도착한 것
            # 자체를 무사히 돌아왔다로 취급"하는 임시 가정). 그래서 파티가
            # 전멸하면 HP/MP를 전부 회복시켜 마을로 돌려보낸다.
            gameflow.패배_귀환(앱.게임상태)  # 휴식 + 자동 저장
            self.manager.get_screen("마을").갱신()
            self.manager.current = "마을"
        else:
            self.manager.get_screen("던전").갱신()
            self.manager.current = "던전"
