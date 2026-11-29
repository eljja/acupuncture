import json
import sqlite3
from pathlib import Path

import pytest

from acupuncture_db.builder import ValidationError, build_database


def _minimal_valid_dataset() -> dict:
    return {
        "taxonomy": {
            "traditions": [
                {
                    "code": "kht",
                    "name_ko": "고려수지침",
                    "name_en": "Koryo Hand Therapy",
                    "description": "손을 인체의 축소판으로 보는 수지침 체계",
                },
                {
                    "code": "tcm_acupressure",
                    "name_ko": "전신 경혈·지압",
                    "name_en": "TCM Acupressure",
                    "description": "WHO 표준 전신 경혈 체계",
                },
            ],
            "body_regions": [
                {
                    "code": "body",
                    "parent_code": None,
                    "name_ko": "전신",
                    "name_en": "Whole Body",
                    "region_level": 0,
                },
                {
                    "code": "upper_limb",
                    "parent_code": "body",
                    "name_ko": "상지",
                    "name_en": "Upper Limb",
                    "region_level": 1,
                },
                {
                    "code": "hand_palm",
                    "parent_code": "upper_limb",
                    "name_ko": "손바닥",
                    "name_en": "Palm",
                    "region_level": 2,
                },
                {
                    "code": "trunk_abdomen",
                    "parent_code": "body",
                    "name_ko": "복부",
                    "name_en": "Abdomen",
                    "region_level": 1,
                },
            ],
            "body_views": [
                {
                    "code": "hand_palm",
                    "name_ko": "손바닥(장측) 도판",
                    "name_en": "Hand Palmar View",
                    "coordinate_system": "normalized_2d",
                    "aspect_ratio": 0.75,
                    "landmarks": {
                        "middle_finger_tip": [0.50, 0.04],
                        "wrist_crease_center": [0.50, 0.88],
                    },
                    "description": "손바닥을 정면에서 바라본 정규화 좌표계",
                },
                {
                    "code": "body_front",
                    "name_ko": "인체 전면 도판",
                    "name_en": "Body Anterior View",
                    "coordinate_system": "normalized_2d",
                    "aspect_ratio": 0.45,
                    "landmarks": {"navel": [0.50, 0.46]},
                    "description": "인체 전면 정규화 좌표계",
                },
            ],
            "meridians": [
                {
                    "code": "CV",
                    "tradition_code": "tcm_acupressure",
                    "symbol": "CV",
                    "name_ko": "임맥",
                    "name_hanja": "任脈",
                    "name_en": "Conception Vessel",
                    "organ_system": "임맥",
                    "standard_point_count": 24,
                    "corresponding_meridian_code": None,
                    "flow_description": "회음에서 아랫입술 아래까지 전면 정중선",
                },
                {
                    "code": "KHT-A",
                    "tradition_code": "kht",
                    "symbol": "A",
                    "name_ko": "임기맥",
                    "name_hanja": "任氣脈",
                    "name_en": "KHT Conception Micromeridian",
                    "organ_system": "임맥 상응",
                    "standard_point_count": 33,
                    "corresponding_meridian_code": "CV",
                    "flow_description": "손바닥 정중선에서 중지 끝까지",
                },
            ],
            "symptoms": [
                {
                    "code": "indigestion",
                    "category": "소화기",
                    "name_ko": "소화불량",
                    "name_en": "Indigestion",
                    "keywords": ["체함", "더부룩함"],
                }
            ],
        },
        "points": [
            {
                "code": "KHT-A12",
                "tradition_code": "kht",
                "meridian_code": "KHT-A",
                "region_code": "hand_palm",
                "name_ko": "A12 (중완 상응점)",
                "name_hanja": "中脘相應點",
                "name_en": "KHT A12",
                "aliases": ["수지 중완"],
                "is_key_point": True,
                "anatomical_location": "손바닥 정중앙, A8과 A16의 중간 지점",
                "location_method": "손바닥 정중선에서 A1~A16을 16등분한 12번째 지점",
                "proportional_measure": "A1~A16의 3/4 지점",
                "stimulation_method": "압봉 부착 또는 1~2분간 지그시 지압",
                "cautions": "과도한 강도로 오래 누르지 않음",
                "summary": "위장 기능 활성화 및 급체·소화불량 완화 핵심 요혈",
                "coordinates": [
                    {
                        "view_code": "hand_palm",
                        "x": 0.50,
                        "y": 0.62,
                        "side": "bilateral",
                        "precision": "exact",
                        "anchor_landmark": "손바닥 정중앙",
                    }
                ],
                "effects": [
                    {
                        "symptom_code": "indigestion",
                        "relevance": 3,
                        "efficacy_detail": "위장 운동을 돕고 급체와 복부 팽만감을 완화",
                    }
                ],
            },
            {
                "code": "CV12",
                "tradition_code": "tcm_acupressure",
                "meridian_code": "CV",
                "region_code": "trunk_abdomen",
                "name_ko": "중완",
                "name_hanja": "中脘",
                "name_en": "Zhongwan",
                "aliases": ["위모혈"],
                "is_key_point": True,
                "anatomical_location": "배꼽과 명치의 정중앙",
                "location_method": "배꼽 위로 4촌",
                "proportional_measure": "제중 상방 4촌",
                "stimulation_method": "따뜻한 손으로 시계 방향 마사지 또는 부드러운 지압",
                "cautions": "식사 직후 강한 압박 피함",
                "summary": "위장 질환 전반에 쓰이는 복부 대표 요혈",
                "coordinates": [
                    {
                        "view_code": "body_front",
                        "x": 0.50,
                        "y": 0.40,
                        "side": "midline",
                        "precision": "exact",
                        "anchor_landmark": "배꼽 위 4촌",
                    }
                ],
                "effects": [
                    {
                        "symptom_code": "indigestion",
                        "relevance": 3,
                        "efficacy_detail": "위염, 소화불량, 속쓰림 완화에 대표적으로 활용",
                    }
                ],
            },
        ],
        "correspondences": [
            {
                "source_code": "CV12",
                "target_code": "KHT-A12",
                "relation_type": "kht_equivalent",
                "target_organ_or_area": "위장",
                "note": "전신 중완혈에 상응하는 수지침 A12",
            }
        ],
    }


def _write_dataset(data_dir: Path, payload: dict) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "taxonomy.json").write_text(
        json.dumps(payload["taxonomy"], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (data_dir / "points.json").write_text(
        json.dumps(payload["points"], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (data_dir / "correspondences.json").write_text(
        json.dumps(payload["correspondences"], ensure_ascii=False, indent=2), encoding="utf-8"
    )


def test_build_database_creates_tables_and_populates_records(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    db_path = tmp_path / "acupuncture.db"
    _write_dataset(data_dir, _minimal_valid_dataset())

    stats = build_database(data_dir=data_dir, db_path=db_path)

    assert db_path.exists()
    assert stats["acupoints"] == 2
    assert stats["coordinates"] == 2
    assert stats["effects"] == 2
    assert stats["correspondences"] == 1

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        assert fk_errors == []
        row = conn.execute(
            "SELECT name_ko, proportional_measure FROM acupoints WHERE code = 'KHT-A12'"
        ).fetchone()
        assert row == ("A12 (중완 상응점)", "A1~A16의 3/4 지점")


def test_build_database_rejects_out_of_range_coordinates(tmp_path: Path) -> None:
    payload = _minimal_valid_dataset()
    payload["points"][0]["coordinates"][0]["x"] = 1.25
    data_dir = tmp_path / "data"
    _write_dataset(data_dir, payload)

    with pytest.raises(ValidationError, match="x"):
        build_database(data_dir=data_dir, db_path=tmp_path / "out.db")


def test_build_database_rejects_invalid_polygon_zone(tmp_path: Path) -> None:
    payload = _minimal_valid_dataset()
    payload["points"][0]["coordinates"][0]["precision"] = "zone"
    payload["points"][0]["coordinates"][0]["zone_polygon"] = [[0.1, 0.2], [0.3, 0.4]]
    data_dir = tmp_path / "data"
    _write_dataset(data_dir, payload)

    with pytest.raises(ValidationError, match="polygon"):
        build_database(data_dir=data_dir, db_path=tmp_path / "out.db")


def test_build_database_rejects_duplicate_point_codes(tmp_path: Path) -> None:
    payload = _minimal_valid_dataset()
    payload["points"].append(dict(payload["points"][0]))
    data_dir = tmp_path / "data"
    _write_dataset(data_dir, payload)

    with pytest.raises(ValidationError, match="Duplicate"):
        build_database(data_dir=data_dir, db_path=tmp_path / "out.db")


def test_build_database_rejects_unknown_correspondence_point(tmp_path: Path) -> None:
    payload = _minimal_valid_dataset()
    payload["correspondences"][0]["target_code"] = "NON-EXISTENT"
    data_dir = tmp_path / "data"
    _write_dataset(data_dir, payload)

    with pytest.raises(ValidationError, match="NON-EXISTENT"):
        build_database(data_dir=data_dir, db_path=tmp_path / "out.db")
