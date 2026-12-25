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


def test_kht_exact_hand_proportions_and_zero_off_skin_points(tmp_path: Path) -> None:
    from PIL import Image

    _, atlas_path = _build_temp(tmp_path)
    atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
    pts = atlas["points"]

    # 1. KHT A-meridian exact proportions on hand_palm.jpg (MCP crease y=0.435, wrist y=0.842, tip y=0.078)
    a1 = pts["KHT-A1"]["coordinates"][0]
    a8 = pts["KHT-A8"]["coordinates"][0]
    a12 = pts["KHT-A12"]["coordinates"][0]
    a16 = pts["KHT-A16"]["coordinates"][0]
    a28 = pts["KHT-A28"]["coordinates"][0]
    a33 = pts["KHT-A33"]["coordinates"][0]
    assert abs(a16["y"] - 0.435) <= 0.02, f"A16 must sit on middle-finger MCP crease (~0.435), got {a16['y']}"
    assert abs(a8["y"] - (a1["y"] + a16["y"]) / 2) <= 0.015, f"A8 must be midpoint of A1-A16, got {a8['y']}"
    assert abs(a12["y"] - (a8["y"] + a16["y"]) / 2) <= 0.015, f"A12 must be midpoint of A8-A16, got {a12['y']}"
    assert abs(a28["y"] - 0.138) <= 0.025, f"A28 (nose) must sit on middle-finger pad whorl (~0.138), got {a28['y']}"
    assert abs(a33["y"] - 0.078) <= 0.02, f"A33 must sit near middle fingertip (~0.078), got {a33['y']}"

    # 2. KHT B-meridian exact joint alignment on hand_dorsum.jpg (MCP y=0.455, PIP y=0.335, DIP y=0.215)
    b14 = pts["KHT-B14"]["coordinates"][0]
    b19 = pts["KHT-B19"]["coordinates"][0]
    b24 = pts["KHT-B24"]["coordinates"][0]
    assert abs(b14["y"] - 0.455) <= 0.02, f"B14 must sit on middle MCP knuckle (~0.455), got {b14['y']}"
    assert abs(b19["y"] - 0.335) <= 0.02, f"B19 (C7) must sit on middle PIP joint (~0.335), got {b19['y']}"
    assert abs(b24["y"] - 0.215) <= 0.02, f"B24 (C1-2) must sit on middle DIP joint (~0.215), got {b24['y']}"

    # 3. ZERO points across ALL 8 views may float in dark navy #0b1220 background (r < 32 and b - r >= 8)
    off_skin: list[str] = []
    for vmeta in atlas["views"]:
        vcode = vmeta["code"]
        img = Image.open(ROOT / "docs" / vmeta["image"]).convert("RGB")
        W, H = img.size
        for code, pt in pts.items():
            for c in pt["coordinates"]:
                if c["view_code"] != vcode:
                    continue
                px = min(W - 1, max(0, int(c["x"] * W)))
                py = min(H - 1, max(0, int(c["y"] * H)))
                r, g, b = img.getpixel((px, py))
                if r < 32 and (b - r) >= 8:
                    off_skin.append(f"{vcode}:{code}@({c['x']:.3f},{c['y']:.3f}) rgb={(r,g,b)}")
    assert off_skin == [], f"{len(off_skin)} points floating in dark background: {off_skin[:15]}"

    # 4. ZERO points floating in dark navy background on female plates too (using x_female/y_female when present)
    off_skin_female: list[str] = []
    for vmeta in atlas["views"]:
        fem_img_rel = vmeta.get("image_female")
        if not fem_img_rel:
            continue
        vcode = vmeta["code"]
        img = Image.open(ROOT / "docs" / fem_img_rel).convert("RGB")
        W, H = img.size
        for code, pt in pts.items():
            for c in pt["coordinates"]:
                if c["view_code"] != vcode:
                    continue
                fx = c.get("x_female", c["x"])
                fy = c.get("y_female", c["y"])
                px = min(W - 1, max(0, int(fx * W)))
                py = min(H - 1, max(0, int(fy * H)))
                r, g, b = img.getpixel((px, py))
                if r < 32 and (b - r) >= 8:
                    off_skin_female.append(f"{vcode}_female:{code}@({fx:.3f},{fy:.3f}) rgb={(r,g,b)}")
    assert off_skin_female == [], f"{len(off_skin_female)} points floating on female plates: {off_skin_female[:15]}"


def test_kht_special_points_and_multitradition_pubmed_evidence(tmp_path: Path) -> None:
    db_path, _ = _build_temp(tmp_path)
    with sqlite3.connect(db_path) as conn:
        # KHT generic placeholder names should be significantly reduced (A1-A33, B1-B27, I10-I22, 60 오수혈 enriched)
        generic_kht = conn.execute(
            "SELECT COUNT(*) FROM acupoints WHERE tradition_code='kht' AND name_ko LIKE '%제%혈%'"
        ).fetchone()[0]
        assert generic_kht <= 160, f"Too many generic KHT names left: {generic_kht}"

        # Key KHT Back-Shu (기유혈 I10..I22) must have authentic Korean names
        i10_name = conn.execute("SELECT name_ko FROM acupoints WHERE code='KHT-I10'").fetchone()[0]
        i14_name = conn.execute("SELECT name_ko FROM acupoints WHERE code='KHT-I14'").fetchone()[0]
        assert "폐유" in i10_name, f"KHT-I10 should be 폐유, got {i10_name}"
        assert "간유" in i14_name, f"KHT-I14 should be 간유, got {i14_name}"

        # Verified PubMed clinical evidence must now cover ALL 4 traditions (not just TCM!)
        trads_with_pm = {
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT a.tradition_code FROM pubmed_evidence pe JOIN acupoints a ON a.id = pe.acupoint_id"
            ).fetchall()
        }
        assert trads_with_pm == {"tcm_acupressure", "kht", "foot_reflexology", "auricular"}, (
            f"PubMed evidence missing traditions: {trads_with_pm}"
        )


def test_search_console_and_seo_assets_valid() -> None:
    import xml.etree.ElementTree as ET

    docs_dir = ROOT / "docs"
    html = (docs_dir / "index.html").read_text(encoding="utf-8")
    assert '<meta name="google-site-verification" content="tQU4ms4HtuSSnlNO14YJO8OMyy59mqlFixqXl3Lhlbw" />' in html
    assert 'rel="canonical"' in html
    assert 'hreflang="ko"' in html and 'hreflang="en"' in html and 'hreflang="x-default"' in html
    assert 'application/ld+json' in html
    assert 'href="favicon.svg"' in html and 'href="favicon.ico"' in html and 'href="apple-touch-icon.png"' in html
    for fname in ("favicon.svg", "favicon.ico", "favicon-48x48.png", "apple-touch-icon.png", "site.webmanifest"):
        assert (docs_dir / fname).exists() and (docs_dir / fname).stat().st_size > 0, f"Missing {fname}"

    robots = (docs_dir / "robots.txt").read_text(encoding="utf-8")
    assert "User-agent: *" in robots
    assert "Sitemap: https://eljja.github.io/acupuncture/sitemap.xml" in robots

    sitemap_text = (docs_dir / "sitemap.xml").read_text(encoding="utf-8")
    tree = ET.fromstring(sitemap_text)
    locs = [el.text for el in tree.iter() if el.tag.endswith("loc")]
    assert "https://eljja.github.io/acupuncture/" in locs
    assert "https://eljja.github.io/acupuncture/ko/" in locs
    assert len(locs) >= 880, f"Expected >= 880 crawlable URLs in sitemap, got {len(locs)}"

    ko_html = (docs_dir / "ko" / "index.html").read_text(encoding="utf-8")
    assert '<html lang="ko">' in ko_html
    assert 'href="https://eljja.github.io/acupuncture/ko/"' in ko_html

    for rel in (
        "symptoms/index.html",
        "symptoms/headache.html",
        "symptoms/indigestion.html",
        "points/index.html",
        "points/LI4.html",
        "points/KHT-A12.html",
        "points/EAR-SHENMEN.html",
        "points/FR-SOLAR-PLEXUS.html",
    ):
        p = docs_dir / rel
        assert p.exists() and p.stat().st_size > 1500, f"Missing or thin SEO page: {rel}"


