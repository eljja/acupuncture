"""Command-line interface for building and querying the acupuncture database."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .builder import build_database
from .exporter import export_web_atlas
from .query import AcupunctureDB

DEFAULT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = DEFAULT_ROOT / "data"
DEFAULT_DB_PATH = DEFAULT_ROOT / "acupuncture.db"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="acupuncture-db",
        description="Build and query the KHT / TCM acupressure / Foot Reflexology / Auricular DB",
    )
    parser.add_argument(
        "--db", type=Path, default=DEFAULT_DB_PATH, help="Path to SQLite DB file"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Validate JSON datasets and build SQLite DB")
    p_build.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)

    sub.add_parser("stats", help="Show summary statistics for the database")

    p_symptom = sub.add_parser("symptom", help="Search acupoints by symptom keyword")
    p_symptom.add_argument("keyword", help="Korean/English symptom keyword")
    p_symptom.add_argument("--tradition", default=None, help="Filter by tradition code")

    p_ind = sub.add_parser("indication", help="Search granular clinical indications (AcuKG)")
    p_ind.add_argument("keyword", help="English or Korean clinical indication")

    p_anat = sub.add_parser("anatomy", help="Find acupoints by anatomical term or UBERON/SNOMED code")
    p_anat.add_argument("keyword", help="e.g. eye, UBERON_0000970, clavicle")

    p_rx = sub.add_parser("prescriptions", help="List multi-point symptom prescriptions")
    p_rx.add_argument("keyword", nargs="?", default=None, help="Optional filter keyword")

    p_view = sub.add_parser("view", help="Export all points & normalized coords for a 2D view")
    p_view.add_argument(
        "view_code",
        help="e.g. hand_palm, hand_dorsum, body_front, body_back, head_face, foot_sole, foot_dorsum, ear_lateral",
    )

    p_region = sub.add_parser("region", help="List acupoints in an anatomical region")
    p_region.add_argument("region_code", help="e.g. hand, head_neck, foot_sole, ear")
    p_region.add_argument("--exact", action="store_true", help="Exclude child regions")

    p_point = sub.add_parser("point", help="Inspect full detail for a single acupoint")
    p_point.add_argument("code", help="Acupoint code, e.g. LI4, KHT-A12, FR-STOMACH, EAR-SHENMEN")

    p_export = sub.add_parser("export-web", help="Export static JSON atlas for GitHub Pages")
    p_export.add_argument("--out", type=Path, default=DEFAULT_ROOT / "docs" / "data" / "atlas.json")
    p_export.add_argument("--calibration", type=Path, default=DEFAULT_ROOT / "docs" / "data" / "view_calibration.json")

    args = parser.parse_args(argv)

    if args.command == "build":
        stats = build_database(data_dir=args.data_dir, db_path=args.db)
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        return 0

    db = AcupunctureDB(args.db)
    if args.command == "stats":
        print(json.dumps(db.get_summary_stats(), ensure_ascii=False, indent=2))
    elif args.command == "symptom":
        print(
            json.dumps(
                db.search_by_symptom(args.keyword, tradition_code=args.tradition),
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "indication":
        print(
            json.dumps(
                db.search_indications(args.keyword),
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "anatomy":
        print(
            json.dumps(
                db.find_by_anatomy(args.keyword),
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "prescriptions":
        print(
            json.dumps(
                db.list_prescriptions(args.keyword),
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "view":
        print(json.dumps(db.get_points_by_view(args.view_code), ensure_ascii=False, indent=2))
    elif args.command == "region":
        print(
            json.dumps(
                db.get_points_by_region(
                    args.region_code, include_descendants=not args.exact
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "point":
        detail = db.get_point_detail(args.code)
        if detail is None:
            print(f"Point not found: {args.code}", file=sys.stderr)
            return 1
        print(json.dumps(detail, ensure_ascii=False, indent=2))
    elif args.command == "export-web":
        meta = export_web_atlas(
            db_path=args.db,
            out_path=args.out,
            calibration_path=args.calibration,
        )
        print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
