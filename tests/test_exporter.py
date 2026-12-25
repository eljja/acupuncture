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


def test_export_web_atlas_includes_complete_bilingual_english_fields(tmp_path: Path) -> None:
    li4_safety = build_safety_profile(
        code="LI4",
        tradition_code="tcm_acupressure",
        region_code="hand_dorsum",
        base_caution="임산부는 자궁 수축 유발 우려가 있어 강한 자극 금기",
    )
    assert any("pregnan" in s.lower() for s in li4_safety.get("contraindications_en", []))
    assert len(li4_safety.get("side_effects_en", [])) >= 1
    assert len(li4_safety.get("precautions_en", [])) >= 1

    lu1_safety = build_safety_profile(
        code="LU1",
        tradition_code="tcm_acupressure",
        region_code="chest",
        base_caution="",
    )
    assert any("pneumothorax" in s.lower() for s in lu1_safety.get("side_effects_en", []))

    db_path = tmp_path / "acupuncture.db"
    out_path = tmp_path / "atlas.json"
    build_database(data_dir=DATA_DIR, db_path=db_path)
    export_web_atlas(db_path=db_path, out_path=out_path)
    payload = json.loads(out_path.read_text(encoding="utf-8"))

    # All 19 effect organs must have English labels
    for o in payload["effect_organs"]:
        assert o.get("name_en"), f"Missing organ name_en: {o['code']}"
        assert o.get("short_en"), f"Missing organ short_en: {o['code']}"
        assert o.get("category_en"), f"Missing organ category_en: {o['code']}"

    # Every point must have bilingual metadata, English summary, English target_organs & safety
    for code, pt in payload["points"].items():
        assert pt.get("name_en"), f"{code} missing name_en"
        assert pt.get("tradition_name_en"), f"{code} missing tradition_name_en"
        assert pt.get("meridian_name_en"), f"{code} missing meridian_name_en"
        assert pt.get("region_name_en"), f"{code} missing region_name_en"
        assert pt.get("summary_en"), f"{code} missing summary_en"
        assert pt.get("stimulation_method_en"), f"{code} missing stimulation_method_en"
        assert pt["safety"].get("side_effects_en") is not None
        assert pt["safety"].get("precautions_en") is not None
        for t in pt["target_organs"]:
            assert t.get("organ_name_en") and t.get("short_en")
            assert isinstance(t.get("symptoms_en"), list)
        for ef in pt["effects"]:
            assert ef.get("symptom_name_en") and ef.get("category_en")
        for c in pt["correspondences"]:
            assert c.get("related_name_en")

    # Every prescription must have English name, description, protocol, and point names/roles
    for rx in payload["prescriptions"]:
        assert rx.get("name_en"), f"{rx['code']} missing name_en"
        assert rx.get("description_en"), f"{rx['code']} missing description_en"
        assert rx.get("protocol_en"), f"{rx['code']} missing protocol_en"
        assert rx.get("sex_focus") in ("all", "male", "female")
        for rp in rx["points"]:
            assert rp.get("name_en") and rp.get("role_en")


def test_export_web_atlas_includes_sex_specific_formulas_guidance_and_assets(tmp_path: Path) -> None:
    db_path = tmp_path / "acupuncture.db"
    out_path = tmp_path / "atlas.json"
    build_database(data_dir=DATA_DIR, db_path=db_path)
    export_web_atlas(
        db_path=db_path,
        out_path=out_path,
        calibration_path=ROOT / "docs" / "data" / "view_calibration.json",
    )
    payload = json.loads(out_path.read_text(encoding="utf-8"))

    # 1. Female anatomical plate assets exist for body_front, body_back, and organ_view
    views_by_code = {v["code"]: v for v in payload["views"]}
    for vcode in ("body_front", "body_back"):
        fem_rel = views_by_code[vcode].get("image_female")
        assert fem_rel, f"{vcode} missing image_female"
        assert (ROOT / "docs" / fem_rel).exists(), f"Missing asset: {fem_rel}"
    organ_fem = payload["organ_view"].get("image_female")
    assert organ_fem and (ROOT / "docs" / organ_fem).exists()

    # 2. Official KHT Male & Female basic formulas with sex_focus
    rx_by_code = {r["code"]: r for r in payload["prescriptions"]}
    assert "RX-KHT-BASIC-MALE" in rx_by_code
    assert "RX-KHT-BASIC-FEMALE" in rx_by_code
    male_rx = rx_by_code["RX-KHT-BASIC-MALE"]
    fem_rx = rx_by_code["RX-KHT-BASIC-FEMALE"]
    assert male_rx["sex_focus"] == "male"
    assert fem_rx["sex_focus"] == "female"
    assert [p["code"] for p in male_rx["points"]] == ["KHT-A1", "KHT-A3", "KHT-A8", "KHT-A12", "KHT-A16"]
    assert [p["code"] for p in fem_rx["points"]] == ["KHT-A1", "KHT-A5", "KHT-A6", "KHT-A8", "KHT-A12", "KHT-A16"]

    # 3. Sex-specific clinical/anatomical guidance exported on key points
    for code in ("KHT-A1", "KHT-A3", "KHT-A5", "KHT-A6", "CV17", "ST17", "ST18"):
        sg = payload["points"][code].get("sex_guidance")
        assert sg, f"{code} missing sex_guidance"
        for field in ("male_ko", "male_en", "female_ko", "female_en"):
            assert sg.get(field), f"{code} sex_guidance missing {field}"


