import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from acupuncture_db.builder import build_database
from acupuncture_db.exporter import export_web_atlas

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"

KHT_HAND_MERIDIANS = {"KHT-C", "KHT-D", "KHT-G", "KHT-H", "KHT-K", "KHT-L"}
KHT_FOOT_MERIDIANS = {"KHT-E", "KHT-F", "KHT-I", "KHT-J", "KHT-M", "KHT-N"}


def _build_temp(tmp_path: Path) -> tuple[Path, Path]:
    db_path = tmp_path / "acupuncture.db"
    atlas_path = tmp_path / "atlas.json"
    build_database(data_dir=DATA_DIR, db_path=db_path)
    export_web_atlas(
        db_path=db_path,
        out_path=atlas_path,
        calibration_path=ROOT / "docs" / "data" / "view_calibration.json",
    )
    return db_path, atlas_path


def test_no_substring_false_positives_and_high_ko_coverage(tmp_path: Path) -> None:
    db_path, _ = _build_temp(tmp_path)
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT indication_en, indication_ko FROM acupoint_indications"
        ).fetchall()

    total = len(rows)
    translated = sum(1 for _, ko in rows if ko)
    assert translated / total >= 0.90, f"Only {translated}/{total} ({translated/total:.1%}) translated"

    for en, ko in rows:
        low = en.lower()
        ko_s = ko or ""
        if "outer canthus" in low:
            assert "자궁" not in ko_s, f"False positive: {en} -> {ko_s}"
        if "hemiplegia" in low or "glossoplegia" in low:
            assert "다리" not in ko_s, f"False positive: {en} -> {ko_s}"


def test_kht_homunculus_finger_anatomy_has_zero_violations(tmp_path: Path) -> None:
    db_path, _ = _build_temp(tmp_path)
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT code, meridian_code, region_code FROM acupoints WHERE tradition_code = 'kht'"
        ).fetchall()

    violations = []
    for code, mer, reg in rows:
        if mer in KHT_HAND_MERIDIANS and reg in ("finger_thumb", "finger_pinky"):
            violations.append(f"{code}({reg})")
        if mer in KHT_FOOT_MERIDIANS and reg in ("finger_index", "finger_ring"):
            violations.append(f"{code}({reg})")
    assert violations == [], f"KHT homunculus violations: {violations[:15]}"


def test_no_unintended_exact_coordinate_overlaps(tmp_path: Path) -> None:
    db_path, _ = _build_temp(tmp_path)
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT a.code, pc.view_code, pc.x, pc.y, pc.side
            FROM point_coordinates pc
            JOIN acupoints a ON a.id = pc.acupoint_id
            """
        ).fetchall()

    buckets: dict[tuple[str, str, float, float], list[str]] = defaultdict(list)
    for code, view, x, y, side in rows:
        buckets[(view, side, round(x, 3), round(y, 3))].append(code)

    overlaps = {k: v for k, v in buckets.items() if len(v) > 1}
    assert overlaps == {}, f"Exact same-side coordinate overlaps found: {overlaps}"


def test_all_effect_organs_have_primary_acupoints(tmp_path: Path) -> None:
    _, atlas_path = _build_temp(tmp_path)
    atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
    organ_codes = {o["code"] for o in atlas["effect_organs"]}
    primary_counts = Counter(
        p["target_organs"][0]["organ_code"]
        for p in atlas["points"].values()
        if p.get("target_organs")
    )
    missing = [oc for oc in sorted(organ_codes) if primary_counts[oc] < 2]
    assert missing == [], f"Organs with <2 primary acupoints: {missing}"


def test_prescriptions_and_key_point_correspondences(tmp_path: Path) -> None:
    db_path, _ = _build_temp(tmp_path)
    with sqlite3.connect(db_path) as conn:
        mixed = conn.execute(
            """
            SELECT p.code, a.code
            FROM prescription_points pp
            JOIN prescriptions p ON p.code = pp.prescription_code
            JOIN acupoints a ON a.id = pp.acupoint_id
            WHERE p.tradition_code IS NOT NULL AND p.tradition_code != a.tradition_code
            """
        ).fetchall()
        assert mixed == [], f"Single-tradition prescriptions contain other traditions: {mixed}"

        unlinked_key = conn.execute(
            """
            SELECT a.code
            FROM acupoints a
            WHERE a.is_key_point = 1
              AND a.id NOT IN (
                  SELECT source_point_id FROM point_correspondences
                  UNION
                  SELECT target_point_id FROM point_correspondences
              )
            """
        ).fetchall()
        assert len(unlinked_key) <= 15, f"Too many unlinked key points ({len(unlinked_key)}): {[r[0] for r in unlinked_key[:20]]}"
