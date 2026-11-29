from pathlib import Path

from acupuncture_db.builder import build_database
from acupuncture_db.query import AcupunctureDB

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


def test_production_dataset_builds_and_meets_full_scale_coverage(tmp_path: Path) -> None:
    db_path = tmp_path / "acupuncture.db"
    stats = build_database(data_dir=DATA_DIR, db_path=db_path)

    assert stats["traditions"] == 4
    assert stats["meridians"] >= 31  # 14 KHT + 14 TCM + EX + FR + EAR
    assert stats["acupoints"] >= 800
    assert stats["indications"] >= 2000
    assert stats["actions"] >= 1000
    assert stats["anatomical_relations"] >= 2000
    assert stats["pubmed_evidence"] >= 400
    assert stats["prescriptions"] >= 25
    assert stats["correspondences"] >= 50

    db = AcupunctureDB(db_path)
    summary = db.get_summary_stats()

    by_trad = {row["code"]: row["point_count"] for row in summary["by_tradition"]}
    assert by_trad["kht"] == 345
    assert by_trad["tcm_acupressure"] >= 409  # 361 WHO + 48+ EX
    assert by_trad["foot_reflexology"] >= 45
    assert by_trad["auricular"] >= 40

    by_view = {row["code"]: row["marker_count"] for row in summary["by_view"]}
    for required_view in (
        "hand_palm",
        "hand_dorsum",
        "body_front",
        "body_back",
        "head_face",
        "foot_sole",
        "foot_dorsum",
        "ear_lateral",
    ):
        assert by_view.get(required_view, 0) > 0, f"View {required_view} has no markers"


def test_all_361_who_and_345_kht_points_present(tmp_path: Path) -> None:
    db_path = tmp_path / "acupuncture.db"
    build_database(data_dir=DATA_DIR, db_path=db_path)
    db = AcupunctureDB(db_path)

    who_expected = {
        "LU": 11, "LI": 20, "ST": 45, "SP": 21, "HT": 9, "SI": 19,
        "BL": 67, "KI": 27, "PC": 9, "TE": 23, "GB": 44, "LR": 14,
        "CV": 24, "GV": 28,
    }
    for prefix, count in who_expected.items():
        for num in range(1, count + 1):
            code = f"{prefix}{num}"
            assert db.get_point_detail(code) is not None, f"Missing WHO point {code}"

    kht_expected = {
        "A": 33, "B": 27, "C": 13, "D": 22, "E": 45, "F": 22, "G": 15,
        "H": 14, "I": 39, "J": 38, "K": 15, "L": 12, "M": 32, "N": 18,
    }
    for sym, count in kht_expected.items():
        for num in range(1, count + 1):
            code = f"KHT-{sym}{num}"
            assert db.get_point_detail(code) is not None, f"Missing KHT point {code}"


def test_foot_reflexology_points_have_polygons(tmp_path: Path) -> None:
    db_path = tmp_path / "acupuncture.db"
    build_database(data_dir=DATA_DIR, db_path=db_path)
    db = AcupunctureDB(db_path)

    sole = db.get_points_by_view("foot_sole")
    reflex_points = [p for p in sole["points"] if p["tradition_code"] == "foot_reflexology"]
    assert len(reflex_points) >= 40
    for pt in reflex_points:
        assert pt["zone_polygon"] is not None, f"{pt['code']} missing zone_polygon"
        assert len(pt["zone_polygon"]) >= 3


def test_common_symptoms_return_cross_tradition_results(tmp_path: Path) -> None:
    db_path = tmp_path / "acupuncture.db"
    build_database(data_dir=DATA_DIR, db_path=db_path)
    db = AcupunctureDB(db_path)

    for kw in ("두통", "소화불량", "불면증", "어깨결림", "요통", "피로"):
        results = db.search_by_symptom(kw)
        traditions = {r["tradition_code"] for r in results}
        assert len(traditions) >= 3, f"Symptom '{kw}' only found in {traditions}"


def test_knowledge_graph_enrichment_queries_work(tmp_path: Path) -> None:
    db_path = tmp_path / "acupuncture.db"
    build_database(data_dir=DATA_DIR, db_path=db_path)
    db = AcupunctureDB(db_path)

    li4 = db.get_point_detail("LI4")
    assert li4 is not None
    assert len(li4["indications"]) > 0
    assert len(li4["actions"]) > 0
    assert len(li4["anatomical_relations"]) > 0
    assert len(li4["pubmed_evidence"]) > 0

    eye_points = db.find_by_anatomy("UBERON_0000970")
    assert any(p["code"] == "BL1" for p in eye_points)

    migraine_hits = db.search_indications("Migraine")
    assert len(migraine_hits) >= 3

    rx_list = db.list_prescriptions("소화")
    assert len(rx_list) >= 1
    assert len(rx_list[0]["points"]) >= 2


def test_cross_system_correspondence_links_body_hand_foot_and_ear(tmp_path: Path) -> None:
    db_path = tmp_path / "acupuncture.db"
    build_database(data_dir=DATA_DIR, db_path=db_path)
    db = AcupunctureDB(db_path)

    cv12 = db.get_point_detail("CV12")
    assert cv12 is not None
    related = {c["related_code"] for c in cv12["correspondences"]}
    assert "KHT-A12" in related
    assert "FR-STOMACH" in related
    assert "EAR-STOMACH" in related
