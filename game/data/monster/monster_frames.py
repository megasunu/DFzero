"""움직이는 몬스터 그림의 장면 정보 - tools/npc_sheet.py가 만든다(손으로 고치지 않는다).
여기 없는 몬스터 그림은 장면이 하나인 정지 그림이다(전투 화면 screens_battle가 장면을 넘긴다).

{그림 파일명: {"가로": 장면 가로, "세로": 장면 세로, "시간": [장면별 표시 시간(밀리초), ...]}}
그림은 장면을 격자로 이어 붙인 정지 웹피다(한 줄의 장면 수는 quest_system.장면_열수).
"""

장면정보 = {
    "asset_monster_alex.webp": {
        "가로": 214,
        "세로": 127,
        "시간": [100, 100, 100, 100, 100, 100, 100, 100],
    },
    "asset_monster_battle_ingram.webp": {
        "가로": 157,
        "세로": 94,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_catapult.webp": {
        "가로": 131,
        "세로": 95,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_corrupted_believer.webp": {
        "가로": 214,
        "세로": 102,
        "시간": [100, 100, 100, 100, 100, 100, 100, 100],
    },
    "asset_monster_dark_preacher.webp": {
        "가로": 68,
        "세로": 107,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_dawn_preacher.webp": {
        "가로": 68,
        "세로": 107,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_dendroid.webp": {
        "가로": 164,
        "세로": 160,
        "시간": [100, 100, 100, 100, 100, 100, 100, 100],
    },
    "asset_monster_devourer.webp": {
        "가로": 77,
        "세로": 39,
        "시간": [100, 100, 100, 100, 100, 100],
    },
    "asset_monster_disguised_goliden.webp": {
        "가로": 164,
        "세로": 160,
        "시간": [100, 100, 100, 100, 100, 100, 100],
    },
    "asset_monster_dornier.webp": {
        "가로": 211,
        "세로": 145,
        "시간": [400, 100, 200, 100],
    },
    "asset_monster_dornier_ex.webp": {
        "가로": 211,
        "세로": 145,
        "시간": [400, 100, 200, 100],
    },
    "asset_monster_dornier_rtx1.webp": {
        "가로": 211,
        "세로": 152,
        "시간": [400, 100, 200, 100],
    },
    "asset_monster_dusk_preacher.webp": {
        "가로": 68,
        "세로": 107,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_elder_dendroid.webp": {
        "가로": 178,
        "세로": 192,
        "시간": [100, 100, 100, 100, 100, 100, 100, 100],
    },
    "asset_monster_flame_catapult.webp": {
        "가로": 131,
        "세로": 95,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_gbl_believer_a.webp": {
        "가로": 68,
        "세로": 107,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_gbl_bishop.webp": {
        "가로": 68,
        "세로": 107,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_gbl_cleric.webp": {
        "가로": 68,
        "세로": 107,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_gbl_female_believer.webp": {
        "가로": 71,
        "세로": 107,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_gbl_priest.webp": {
        "가로": 68,
        "세로": 107,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_goliden.webp": {
        "가로": 164,
        "세로": 160,
        "시간": [100, 100, 100, 100, 100, 100, 100, 100],
    },
    "asset_monster_great_tentacle.webp": {
        "가로": 77,
        "세로": 39,
        "시간": [100, 100, 100, 100, 100, 100],
    },
    "asset_monster_hunter.webp": {
        "가로": 214,
        "세로": 114,
        "시간": [100, 100, 100, 100, 100, 100, 100, 100],
    },
    "asset_monster_ink_tentacle.webp": {
        "가로": 77,
        "세로": 39,
        "시간": [100, 100, 100, 100, 100, 100],
    },
    "asset_monster_laser_catapult.webp": {
        "가로": 131,
        "세로": 95,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_light_preacher.webp": {
        "가로": 68,
        "세로": 107,
        "시간": [100, 100, 100, 100],
    },
    "asset_monster_master_hunter.webp": {
        "가로": 214,
        "세로": 129,
        "시간": [100, 100, 100, 100, 100, 100, 100, 100],
    },
    "asset_monster_rodinglo.webp": {
        "가로": 164,
        "세로": 160,
        "시간": [100, 100, 100, 100, 100, 100, 100, 100],
    },
    "asset_monster_rolling_hunter_gares.webp": {
        "가로": 214,
        "세로": 127,
        "시간": [100, 100, 100, 100, 100, 100, 100, 100],
    },
    "asset_monster_rukuku.webp": {
        "가로": 77,
        "세로": 39,
        "시간": [100, 100, 100, 100, 100, 100],
    },
    "asset_monster_tentacle.webp": {
        "가로": 77,
        "세로": 39,
        "시간": [100, 100, 100, 100, 100, 100],
    },
    "asset_monster_woody_plant.webp": {
        "가로": 261,
        "세로": 228,
        "시간": [100, 100, 100, 100, 100, 100, 100, 100],
    },
}
