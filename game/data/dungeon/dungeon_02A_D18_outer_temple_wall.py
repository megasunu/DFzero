# =====================
# 신전 외곽 (소형지도)
# =====================
# dungeon_format.py 양식을 따른다.
# 2차수 던전, 마을 베히모스에서 들어간다. 방(5x5)이 가로 6(A~F) x 세로 3(1~3)으로 놓이고, 방 사이는 한 칸 벽에
# 길이 있는 곳만 벽 가운데 한 칸이 뚫려 있다. A2와 C3은 방이 없다. 방 사이 길(그림 기준):
#   1행: A1-B1-C1-D1-E1-F1 / 세로: B1-B2, E1-E2, B2-B3, D2-D3, E2-E3, F2-F3
#   2행: B2-C2-D2-E2-F2 / 3행: A3-B3
# 시작은 A1, A3 방 가운데 중 무작위("입장좌표후보"). 보스는 C1, F1, F3 방 가운데 중 하나만 무작위로 남고
# 나머지 둘은 빈 방이 된다("보스후보"). 보스를 이기면 그 칸이 베히모스로 나가는 길이 된다.

_보스전투 = {
    "분류": "이벤트",
    "타입": "보스전투",
    "이름": "GBL 대주교",
    "설명": "신전 외곽을 지키는 GBL교의 대주교와 대사제. 이겨야 마을로 돌아갈 수 있다.",
    "발동방식": "말걸기",
    "전투몬스터": [
        {"이름": "GBL 대주교", "칭호": "보스"},
        {"이름": "GBL 대사제", "칭호": "보스"},
        {"이름": "GBL 신도"},
        {"이름": "GBL 신도"},
        {"이름": "GBL 신도"},
    ],
    "레벨": 9,
    "차수": 2,
    "클리어시": "연결지역화",
}

_마을로 = {
    "연결맵": "town_02A_T04_behemoth",
    "진입좌표": None,  # 마을은 좌표가 없다
}

맵정보 = {
    "지도명": "신전 외곽",
    "상세지역": ["아라드", "벨마이어 공국 남부"],
    "지도": [
        "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX",
        "XOOOOOXOOOOOXOOOOOXOOOOOXOOOOOXOOOOOX",
        "XOOOOOXOOOOOXOOOOOXOOOOOXOOOOOXOOOOOX",
        "XOOOOOOOOOOOOOO@OOOOOOOOOOOOOOOOO@OOX",
        "XOOOOOXOOOOOXOOOOOXOOOOOXOOOOOXOOOOOX",
        "XOOOOOXOOOOOXOOOOOXOOOOOXOOOOOXOOOOOX",
        "XXXXXXXXXOXXXXXXXXXXXXXXXXXOXXXXXXXXX",
        "XXXXXXXOOOOOXOOOOOXOOOOOXOOOOOXOOOOOX",
        "XXXXXXXOOOOOXOOOOOXOOOOOXOOOOOXOOOOOX",
        "XXXXXXXOOOOOOOOOOOOOOOOOOOOOOOOOOOOOX",
        "XXXXXXXOOOOOXOOOOOXOOOOOXOOOOOXOOOOOX",
        "XXXXXXXOOOOOXOOOOOXOOOOOXOOOOOXOOOOOX",
        "XXXXXXXXXOXXXXXXXXXXXOXXXXXOXXXXXOXXX",
        "XOOOOOXOOOOOXXXXXXXOOOOOXOOOOOXOOOOOX",
        "XOOOOOXOOOOOXXXXXXXOOOOOXOOOOOXOOOOOX",
        "XOOOOOOOOOOOXXXXXXXOOOOOXOOOOOXOO@OOX",
        "XOOOOOXOOOOOXXXXXXXOOOOOXOOOOOXOOOOOX",
        "XOOOOOXOOOOOXXXXXXXOOOOOXOOOOOXOOOOOX",
        "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX",
    ],
    # A1, A3 방 가운데
    "입장좌표후보": [(3, 3), (3, 15)],
    # C1, F1, F3 방 가운데 - 들어올 때 하나만 보스로 남는다
    "보스후보": [(15, 3), (33, 3), (33, 15)],
    "오브젝트": {
        (15, 3): dict(_보스전투),
        (33, 3): dict(_보스전투),
        (33, 15): dict(_보스전투),
    },
    "드랍표": [
        {"이름": "커먼장비군", "발동확률": 0.3},
        {"이름": "언커먼장비군", "발동확률": 0.3},
        {"이름": "레어장비군", "발동확률": 0.3},
        # 보석군 - 모든 던전 기본보석군
        {"이름": "기본보석군", "발동확률": 1.0},
    ],
    # 보스를 이기면 열리는 출구(클리어시 연결지역화) - 후보 셋 모두 미리 등록한다
    "연결지역": {
        (15, 3): dict(_마을로),
        (33, 3): dict(_마을로),
        (33, 15): dict(_마을로),
    },
    # 가중치: 일반 0.3, 엘리트 0.2, APC(로터스의 꼭두각시) 0.1. 네임드와 APC는 한 전투에 같은 몬스터가
    # 한 마리만 나온다(dungeon_system.인카운트_판정). 마리수·인카운트 빈도는 다른 던전과 같다.
    "인카운트": {
        "출현그룹": [
            {
                "그룹확률": 1.0,
                "출현몬스터": {
                    "캐터펄트": 0.3,
                    "GBL 신도": 0.3,
                    "GBL 여신도": 0.3,
                    "텐타클": 0.3,
                    "GBL교 신관": 0.2,
                    "새벽의 전도사": 0.2,
                    "로터스의 꼭두각시": 0.1,
                },
            },
        ],
        "출현마리수": (2, 4),
        "레벨": 9,
        "차수": 2,
        "인카운트확률": {
            "안전걸음": 5,
            "걸음당증가율": 0.1,
        },
    },
}
