import json
from pathlib import Path

import pytest

from acupuncture_db.builder import build_database
from acupuncture_db.query import AcupunctureDB
from tests.test_builder import _minimal_valid_dataset, _write_dataset


@pytest.fixture()
def sample_db(tmp_path: Path) -> AcupunctureDB:
    payload = _minimal_valid_dataset()
    # Add a foot reflexology point to test cross-system and polygon queries
    payload["taxonomy"]["traditions"].append(
        {
            "code": "foot_reflexology",
            "name_ko": "발바닥 지압·반사구",
            "name_en": "Foot Reflexology",
            "description": "발바닥 상응 반사구 지압 체계",
        }
    )
    payload["taxonomy"]["body_regions"].append(
        {
            "code": "foot_sole",
            "parent_code": "body",
            "name_ko": "발바닥",
            "name_en": "Foot Sole",
            "region_level": 1,
        }
    )
    payload["taxonomy"]["body_views"].append(
        {
            "code": "foot_sole",
            "name_ko": "발바닥(족저) 도판",
            "name_en": "Foot Plantar View",
            "coordinate_system": "normalized_2d",
            "aspect_ratio": 0.48,
            "landmarks": {"big_toe_tip": [0.35, 0.06], "heel_center": [0.50, 0.90]},
            "description": "발바닥 정규화 도판",
        }
    )
    payload["taxonomy"]["meridians"].append(
        {
            "code": "FR",
            "tradition_code": "foot_reflexology",
            "symbol": "FR",
            "name_ko": "족부 반사구",
            "name_hanja": "足部反射區",
            "name_en": "Foot Reflexology Zones",
            "organ_system": "전신 상응 반사구",
            "standard_point_count": None,
            "corresponding_meridian_code": None,
            "flow_description": "발바닥 해부학 상응 구역",
        }
    )
    payload["points"].append(
        {
            "code": "FR-STOMACH",
            "tradition_code": "foot_reflexology",
            "meridian_code": "FR",
            "region_code": "foot_sole",
            "name_ko": "위 반사구",
            "name_hanja": "胃反射區",
            "name_en": "Stomach Reflex Zone",
            "aliases": ["발바닥 위장 구역"],
            "is_key_point": True,
            "anatomical_location": "발바닥 안쪽 아치 상부, 제1중족골 아래 함몰 부위",
            "location_method": "엄지발가락 아래 볼록한 부위 바로 밑 오목한 영역",
            "proportional_measure": "발바닥 길이 상단 35~45% 내측 영역",
            "stimulation_method": "엄지 지문으로 3~5초씩 부드럽게 밀어 지압",
            "cautions": "식후 30분 이내 강한 자극 지양",
            "summary": "위장 기능 촉진 및 소화불량·속더부룩함 완화 반사구",
            "coordinates": [
                {
                    "view_code": "foot_sole",
                    "x": 0.38,
                    "y": 0.42,
                    "side": "bilateral",
                    "precision": "zone",
                    "zone_polygon": [[0.32, 0.38], [0.45, 0.38], [0.45, 0.46], [0.32, 0.46]],
                    "anchor_landmark": "발바닥 내측 아치 상부",
                }
            ],
            "effects": [
                {
                    "symptom_code": "indigestion",
                    "relevance": 2,
                    "efficacy_detail": "위장 반사 자극으로 소화 촉진 및 복부 팽만 완화",
                }
            ],
        }
    )
    payload["correspondences"].append(
        {
            "source_code": "CV12",
            "target_code": "FR-STOMACH",
            "relation_type": "organ_reflex",
            "target_organ_or_area": "위장",
            "note": "전신 중완과 대응하는 발바닥 위 반사구",
        }
    )

    data_dir = tmp_path / "data"
    db_path = tmp_path / "acupuncture.db"
    _write_dataset(data_dir, payload)
    build_database(data_dir=data_dir, db_path=db_path)
    return AcupunctureDB(db_path)


def test_search_by_symptom_matches_name_and_synonym_ordered_by_relevance(
    sample_db: AcupunctureDB,
) -> None:
    results = sample_db.search_by_symptom("체함")
    codes = [r["code"] for r in results]
    assert set(codes) == {"KHT-A12", "CV12", "FR-STOMACH"}
    assert results[-1]["code"] == "FR-STOMACH"

    kht_only = sample_db.search_by_symptom("소화불량", tradition_code="kht")
    assert [r["code"] for r in kht_only] == ["KHT-A12"]


def test_get_points_by_view_returns_landmarks_and_polygon_coords(
    sample_db: AcupunctureDB,
) -> None:
    view_data = sample_db.get_points_by_view("foot_sole")
    assert view_data["view"]["code"] == "foot_sole"
    assert "big_toe_tip" in view_data["view"]["landmarks"]
    assert len(view_data["points"]) == 1
    pt = view_data["points"][0]
    assert pt["code"] == "FR-STOMACH"
    assert pt["x"] == pytest.approx(0.38)
    assert pt["y"] == pytest.approx(0.42)
    assert len(pt["zone_polygon"]) == 4


def test_get_points_by_region_supports_hierarchical_subtree(
    sample_db: AcupunctureDB,
) -> None:
    with_descendants = sample_db.get_points_by_region("upper_limb", include_descendants=True)
    assert [p["code"] for p in with_descendants] == ["KHT-A12"]

    exact_only = sample_db.get_points_by_region("upper_limb", include_descendants=False)
    assert exact_only == []


def test_get_point_detail_includes_bidirectional_correspondences(
    sample_db: AcupunctureDB,
) -> None:
    detail = sample_db.get_point_detail("KHT-A12")
    assert detail is not None
    assert detail["code"] == "KHT-A12"
    assert len(detail["coordinates"]) == 1
    assert len(detail["effects"]) == 1
    assert [c["related_code"] for c in detail["correspondences"]] == ["CV12"]

    cv12 = sample_db.get_point_detail("CV12")
    assert cv12 is not None
    assert set(c["related_code"] for c in cv12["correspondences"]) == {
        "KHT-A12",
        "FR-STOMACH",
    }
