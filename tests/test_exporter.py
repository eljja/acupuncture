import json
from pathlib import Path

from acupuncture_db.builder import build_database
from acupuncture_db.exporter import build_safety_profile, export_web_atlas

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


def test_build_safety_profile_identifies_pregnancy_and_pneumothorax_risks() -> None:
    li4_safety = build_safety_profile(
        code="LI4",
        tradition_code="tcm_acupressure",
        region_code="hand_dorsum",
        base_caution="임산부는 자궁 수축 유발 우려가 있어 강한 자극 금기",
    )
    assert li4_safety["risk_level"] == "high"
    assert any("임산부" in item for item in li4_safety["contraindications"])
    assert len(li4_safety["side_effects"]) >= 1

    lu1_safety = build_safety_profile(
        code="LU1",
        tradition_code="tcm_acupressure",
        region_code="chest",
        base_caution="깊은 침 자극 주의",
    )
    assert lu1_safety["risk_level"] == "high"
    assert any("기흉" in item for item in lu1_safety["side_effects"])

    kht_safety = build_safety_profile(
        code="KHT-A12",
        tradition_code="kht",
        region_code="hand_palm",
        base_caution="",
    )
    assert kht_safety["risk_level"] in ("low", "moderate")
    assert any("소독" in item or "피부" in item for item in kht_safety["precautions"])


def test_export_web_atlas_generates_complete_static_json(tmp_path: Path) -> None:
    db_path = tmp_path / "acupuncture.db"
    out_path = tmp_path / "atlas.json"
    build_database(data_dir=DATA_DIR, db_path=db_path)

    meta = export_web_atlas(db_path=db_path, out_path=out_path)

    assert out_path.exists()
    assert meta["points"] >= 850
    payload = json.loads(out_path.read_text(encoding="utf-8"))
    assert set(payload.keys()) >= {
        "generated_at",
        "stats",
        "traditions",
        "views",
        "effect_organs",
        "meridians",
        "symptoms",
        "prescriptions",
        "points",
    }
    assert len(payload["views"]) == 8
    assert len(payload["effect_organs"]) >= 16
    for stat_key in ("acupoints", "body_views", "acupoint_indications", "anatomical_relations", "pubmed_evidence"):
        assert isinstance(payload["stats"][stat_key], int) and payload["stats"][stat_key] > 0
    li4 = payload["points"]["LI4"]
    assert "safety" in li4
    assert li4["safety"]["risk_level"] == "high"
    assert len(li4["target_organs"]) >= 1
    kht_a12 = payload["points"]["KHT-A12"]
    assert any(t["organ_code"] == "stomach" for t in kht_a12["target_organs"])
    assert len(li4["indications"]) > 0
    assert len(li4["pubmed_evidence"]) > 0
    assert len(li4["coordinates"]) >= 1
    assert 0.0 <= li4["coordinates"][0]["x"] <= 1.0
    assert 0.0 <= li4["coordinates"][0]["y"] <= 1.0
