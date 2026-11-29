"""Data-quality & relational audit for acupuncture.db + docs/data/atlas.json.

Prints a JSON report of findings. Exit code 0 always (report tool, not a gate).
Usage:  PYTHONPATH=src python scripts/audit.py [--db acupuncture.db] [--atlas docs/data/atlas.json]
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

VIEW_ALLOWED = {
    "kht": {"hand_palm", "hand_dorsum"},
    "foot_reflexology": {"foot_sole", "foot_dorsum"},
    "auricular": {"ear_lateral"},
    "tcm_acupressure": {"body_front", "body_back", "head_face", "hand_palm", "hand_dorsum", "foot_sole", "foot_dorsum", "ear_lateral"},
}

# KHT homunculus principle: middle finger = head, index/ring = arms, thumb/little = legs.
KHT_HAND_MERIDIANS = {"KHT-C", "KHT-D", "KHT-G", "KHT-H", "KHT-K", "KHT-L"}  # LU LI HT SI PC TE
KHT_FOOT_MERIDIANS = {"KHT-E", "KHT-F", "KHT-I", "KHT-J", "KHT-M", "KHT-N"}  # ST SP BL KI GB LR
ARM_FINGERS = {"finger_index", "finger_ring"}
LEG_FINGERS = {"finger_thumb", "finger_pinky"}

SUSPICIOUS_SUBSTRINGS = ["ear", "eye", "hip", "leg", "hand", "uter", "acid", "neck", "skin"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "acupuncture.db"))
    ap.add_argument("--atlas", default=str(ROOT / "docs" / "data" / "atlas.json"))
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)
    conn.row_factory = sqlite3.Row
    rep: dict[str, object] = {}

    rep["integrity"] = conn.execute("PRAGMA integrity_check").fetchone()[0]
    rep["fk_violations"] = len(conn.execute("PRAGMA foreign_key_check").fetchall())

    pts = [dict(r) for r in conn.execute("SELECT * FROM acupoints")]
    coords = [dict(r) for r in conn.execute("SELECT pc.*, a.code, a.tradition_code, a.region_code, a.meridian_code FROM point_coordinates pc JOIN acupoints a ON a.id=pc.acupoint_id")]

    # 1. View vs tradition consistency
    bad_view = [c["code"] + "@" + c["view_code"] for c in coords if c["view_code"] not in VIEW_ALLOWED[c["tradition_code"]]]
    rep["view_tradition_mismatch"] = bad_view[:30]
    rep["view_tradition_mismatch_count"] = len(bad_view)

    # 2. Region vs view consistency (e.g. region hand_* but plotted on body_front only)
    region_view_issue = []
    by_code_views = defaultdict(set)
    for c in coords:
        by_code_views[c["code"]].add(c["view_code"])
    for p in pts:
        vs = by_code_views[p["code"]]
        r = p["region_code"]
        if r.startswith("finger_") or r in ("hand_palm", "hand_dorsum"):
            if p["tradition_code"] == "tcm_acupressure" and not (vs & {"hand_palm", "hand_dorsum", "body_front", "body_back"}):
                region_view_issue.append(p["code"])
        if r.startswith("ear") and p["tradition_code"] == "tcm_acupressure" and "head_face" not in vs and "ear_lateral" not in vs and "body_front" not in vs and "body_back" not in vs:
            region_view_issue.append(p["code"])
    rep["region_view_issue"] = region_view_issue[:30]

    # 3. Overlapping dots (same view, same rounded x,y — separating same-side vs opposite-side)
    overlap = defaultdict(list)
    overlap_same_side = defaultdict(list)
    for c in coords:
        overlap[(c["view_code"], round(c["x"], 3), round(c["y"], 3))].append(c["code"])
        overlap_same_side[(c["view_code"], c["side"], round(c["x"], 3), round(c["y"], 3))].append(c["code"])
    dup = {f"{k[0]}:{k[1]},{k[2]}": v for k, v in overlap.items() if len(v) > 1}
    dup_same_side = {f"{k[0]}({k[1]}):{k[2]},{k[3]}": v for k, v in overlap_same_side.items() if len(v) > 1}
    rep["exact_overlap_groups"] = len(dup)
    rep["exact_overlap_same_side_groups"] = len(dup_same_side)
    rep["exact_overlap_examples"] = dict(list(dup.items())[:12])

    # near-overlaps (< 0.006 normalized) within same view
    near = 0
    by_view = defaultdict(list)
    for c in coords:
        by_view[c["view_code"]].append(c)
    near_examples = []
    for v, lst in by_view.items():
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                a, b = lst[i], lst[j]
                if abs(a["x"] - b["x"]) < 0.006 and abs(a["y"] - b["y"]) < 0.006:
                    near += 1
                    if len(near_examples) < 15:
                        near_examples.append(f"{v}:{a['code']}~{b['code']}")
    rep["near_overlap_pairs"] = near
    rep["near_overlap_examples"] = near_examples

    # 4. Bilateral points rendered on only one side of body views
    bilateral_body = sum(1 for c in coords if c["view_code"] in ("body_front", "body_back", "head_face") and c["side"] == "bilateral")
    rep["bilateral_body_points_single_side_rendered"] = bilateral_body

    # 5. Name quality
    rep["name_ko_equals_code"] = [p["code"] for p in pts if p["name_ko"].strip() in (p["code"], "")][:30]
    rep["name_ko_without_hangul"] = [p["code"] for p in pts if not re.search(r"[\uac00-\ud7a3]", p["name_ko"])][:30]
    rep["name_hanja_missing_tcm"] = [p["code"] for p in pts if p["tradition_code"] == "tcm_acupressure" and not p["name_hanja"]][:30]
    rep["kht_generic_names"] = sum(1 for p in pts if p["tradition_code"] == "kht" and "제" in p["name_ko"] and "혈)" in p["name_ko"])

    # 6. KHT homunculus rule violations (hand meridians must be on index/ring, foot meridians on thumb/little)
    violations = []
    for p in pts:
        if p["tradition_code"] != "kht":
            continue
        reg = p["region_code"]
        if p["meridian_code"] in KHT_HAND_MERIDIANS and reg in LEG_FINGERS:
            violations.append(f"{p['code']}({reg})")
        if p["meridian_code"] in KHT_FOOT_MERIDIANS and reg in ARM_FINGERS:
            violations.append(f"{p['code']}({reg})")
    rep["kht_homunculus_violations_count"] = len(violations)
    rep["kht_homunculus_violations"] = violations[:40]

    # 7. Effects quality
    eff_rows = [dict(r) for r in conn.execute("SELECT a.code, a.tradition_code, ae.symptom_code, ae.relevance, ae.efficacy_detail FROM acupoint_effects ae JOIN acupoints a ON a.id=ae.acupoint_id")]
    eff_by_code = defaultdict(list)
    for e in eff_rows:
        eff_by_code[e["code"]].append(e)
    rep["points_only_relevance1"] = sum(1 for c, lst in eff_by_code.items() if all(e["relevance"] == 1 for e in lst))
    rep["symptoms_without_points"] = [r[0] for r in conn.execute("SELECT s.code FROM symptoms s LEFT JOIN acupoint_effects ae ON ae.symptom_code=s.code WHERE ae.symptom_code IS NULL")]

    # 8. Keyword false positives in indication -> symptom mapping (substring bugs)
    ind = [dict(r) for r in conn.execute("SELECT a.code, ai.indication_en, ai.indication_ko FROM acupoint_indications ai JOIN acupoints a ON a.id=ai.acupoint_id")]
    BAD_PAIRS = [
        ("outer canthus", "자궁"),
        ("hemiplegia", "다리"),
        ("glossoplegia", "다리"),
        ("paraplegia", "다리 통증"),
        ("heart", "귀"),
        ("clear", "귀"),
        ("near", "귀"),
        ("fear", "귀"),
        ("acid", "위산"),  # checked only when not acid reflux / hyperacidity
    ]
    fp = []
    for r in ind:
        en = r["indication_en"].lower()
        ko = r["indication_ko"] or ""
        for en_sub, bad_ko in BAD_PAIRS:
            if en_sub == "acid" and ("reflux" in en or "acidity" in en or "regurgitation" in en):
                continue
            if en_sub in en and bad_ko in ko:
                fp.append(f"{r['code']}: '{r['indication_en']}' -> '{ko}'")
                break
    rep["indication_ko_false_positive_count"] = len(set(fp))
    rep["indication_ko_false_positive_examples"] = sorted(set(fp))[:25]
    rep["indications_without_ko"] = sum(1 for r in ind if not r["indication_ko"])
    rep["indications_total"] = len(ind)
    rep["indications_ko_coverage_pct"] = round(100.0 * (len(ind) - rep["indications_without_ko"]) / max(len(ind), 1), 1)

    # 9. Correspondences sanity
    corr = [dict(r) for r in conn.execute("SELECT pc.relation_type, s.code sc, s.tradition_code st, t.code tc, t.tradition_code tt FROM point_correspondences pc JOIN acupoints s ON s.id=pc.source_point_id JOIN acupoints t ON t.id=pc.target_point_id")]
    rep["corr_by_type"] = dict(Counter(c["relation_type"] for c in corr))
    rep["corr_kht_equivalent_wrong_trad"] = [f"{c['sc']}->{c['tc']}" for c in corr if c["relation_type"] == "kht_equivalent" and "kht" not in (c["st"], c["tt"])]
    rep["corr_near_cross_trad"] = [f"{c['sc']}->{c['tc']}" for c in corr if c["relation_type"] == "near_acupoint" and c["st"] != c["tt"]]
    linked = {c["sc"] for c in corr} | {c["tc"] for c in corr}
    rep["key_points_without_any_correspondence"] = [p["code"] for p in pts if p["is_key_point"] and p["code"] not in linked][:40]
    rep["key_points_without_any_correspondence_count"] = sum(1 for p in pts if p["is_key_point"] and p["code"] not in linked)

    # 10. Prescriptions sanity (tradition_code IS NULL explicitly denotes integrated multi-tradition formulas)
    rx = [dict(r) for r in conn.execute("SELECT p.code, p.tradition_code, a.code pcode, a.tradition_code ptrad FROM prescription_points pp JOIN prescriptions p ON p.code=pp.prescription_code JOIN acupoints a ON a.id=pp.acupoint_id")]
    rep["rx_point_tradition_mixed"] = sorted({f"{r['code']}:{r['pcode']}" for r in rx if r["tradition_code"] is not None and r["tradition_code"] != r["ptrad"]})
    rep["rx_count"] = conn.execute("SELECT COUNT(*) FROM prescriptions").fetchone()[0]

    # 11. KG coverage
    rep["who_points_with_indications"] = conn.execute("SELECT COUNT(DISTINCT acupoint_id) FROM acupoint_indications").fetchone()[0]
    rep["points_with_pubmed"] = conn.execute("SELECT COUNT(DISTINCT acupoint_id) FROM pubmed_evidence").fetchone()[0]

    # 12. Atlas-level checks
    atlas_path = Path(args.atlas)
    if atlas_path.exists():
        atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
        ap_ = atlas["points"]
        rep["atlas_bytes"] = atlas_path.stat().st_size
        rep["atlas_points_without_target_organs"] = [c for c, p in ap_.items() if not p.get("target_organs")][:30]
        rep["atlas_points_without_target_organs_count"] = sum(1 for p in ap_.values() if not p.get("target_organs"))
        rep["atlas_risk_distribution"] = dict(Counter(p["safety"]["risk_level"] for p in ap_.values()))
        rep["atlas_views_missing_image"] = [v["code"] for v in atlas["views"] if not (ROOT / "docs" / v["image"]).exists()]
        organs = {o["code"]: o for o in atlas.get("effect_organs", [])}
        oc = Counter(t["organ_code"] for p in ap_.values() for t in p.get("target_organs", [])[:1])
        rep["primary_organ_distribution"] = dict(oc.most_common())
        rep["organs_never_primary"] = [o for o in organs if o not in oc]

    print(json.dumps(rep, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
