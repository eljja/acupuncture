"""Validate JSON datasets and build the SQLite acupuncture database."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema.sql"


class ValidationError(ValueError):
    """Raised when input JSON datasets fail structural or referential validation."""


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValidationError(f"Required data file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Invalid JSON in {path}: {exc}") from exc


def _validate_unit_coord(value: Any, axis: str, context: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValidationError(f"{context}: coordinate {axis} must be a number")
    fval = float(value)
    if fval < 0.0 or fval > 1.0:
        raise ValidationError(
            f"{context}: coordinate {axis}={fval} must be within [0.0, 1.0]"
        )
    return fval


def _validate_polygon(polygon: Any, context: str) -> str | None:
    if polygon is None:
        return None
    if not isinstance(polygon, list) or len(polygon) < 3:
        raise ValidationError(
            f"{context}: zone_polygon must be a polygon with at least 3 [x, y] vertices"
        )
    cleaned: list[list[float]] = []
    for idx, vertex in enumerate(polygon):
        if not isinstance(vertex, list) or len(vertex) != 2:
            raise ValidationError(
                f"{context}: zone_polygon vertex {idx} must be [x, y]"
            )
        vx = _validate_unit_coord(vertex[0], f"polygon[{idx}].x", context)
        vy = _validate_unit_coord(vertex[1], f"polygon[{idx}].y", context)
        cleaned.append([vx, vy])
    return json.dumps(cleaned, ensure_ascii=False)


def _load_all_points(data_dir: Path) -> list[dict[str, Any]]:
    point_files = sorted(data_dir.glob("*points*.json"))
    if not point_files:
        raise ValidationError(f"No *points*.json files found in {data_dir}")
    all_points: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    for pf in point_files:
        items = _load_json(pf)
        if not isinstance(items, list):
            raise ValidationError(f"{pf}: expected a JSON list of acupoints")
        for item in items:
            code = item.get("code")
            if not code or not isinstance(code, str):
                raise ValidationError(f"{pf}: acupoint missing string 'code'")
            if code in seen_codes:
                raise ValidationError(f"Duplicate acupoint code: {code}")
            seen_codes.add(code)
            all_points.append(item)
    return all_points


def _order_regions_parent_first(regions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_code = {r["code"]: r for r in regions}
    ordered: list[dict[str, Any]] = []
    visited: set[str] = set()
    visiting: set[str] = set()

    def visit(code: str) -> None:
        if code in visited:
            return
        if code in visiting:
            raise ValidationError(f"Cycle detected in body_regions at '{code}'")
        visiting.add(code)
        region = by_code[code]
        parent = region.get("parent_code")
        if parent is not None:
            if parent not in by_code:
                raise ValidationError(
                    f"body_regions '{code}' references unknown parent '{parent}'"
                )
            visit(parent)
        visiting.remove(code)
        visited.add(code)
        ordered.append(region)

    for r in regions:
        visit(r["code"])
    return ordered


def _order_meridians(meridians: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_code = {m["code"]: m for m in meridians}
    ordered: list[dict[str, Any]] = []
    visited: set[str] = set()
    visiting: set[str] = set()

    def visit(code: str) -> None:
        if code in visited:
            return
        if code in visiting:
            raise ValidationError(f"Cycle detected in meridians at '{code}'")
        visiting.add(code)
        meridian = by_code[code]
        corr = meridian.get("corresponding_meridian_code")
        if corr is not None:
            if corr not in by_code:
                raise ValidationError(
                    f"meridians '{code}' references unknown corresponding meridian '{corr}'"
                )
            visit(corr)
        visiting.remove(code)
        visited.add(code)
        ordered.append(meridian)

    for m in meridians:
        visit(m["code"])
    return ordered


def build_database(
    data_dir: Path | str,
    db_path: Path | str,
    schema_path: Path | str = DEFAULT_SCHEMA_PATH,
) -> dict[str, int]:
    """Build a fresh SQLite database from JSON files in ``data_dir``."""
    data_dir = Path(data_dir)
    db_path = Path(db_path)
    schema_path = Path(schema_path)

    taxonomy = _load_json(data_dir / "taxonomy.json")
    points = _load_all_points(data_dir)
    corr_path = data_dir / "correspondences.json"
    correspondences: list[dict[str, Any]] = (
        _load_json(corr_path) if corr_path.exists() else []
    )
    kg_path = data_dir / "knowledge_graph.json"
    kg: dict[str, Any] = _load_json(kg_path) if kg_path.exists() else {}
    rx_path = data_dir / "prescriptions.json"
    prescriptions: list[dict[str, Any]] = (
        _load_json(rx_path) if rx_path.exists() else []
    )

    schema_sql = schema_path.read_text(encoding="utf-8")

    # Pre-validate points & coordinates before touching disk.
    for pt in points:
        code = pt["code"]
        coords = pt.get("coordinates", [])
        if not coords:
            raise ValidationError(f"Point '{code}' must define at least one coordinate")
        for idx, c in enumerate(coords):
            ctx = f"Point '{code}' coordinate[{idx}]"
            _validate_unit_coord(c.get("x"), "x", ctx)
            _validate_unit_coord(c.get("y"), "y", ctx)
            _validate_polygon(c.get("zone_polygon"), ctx)
        effects = pt.get("effects", [])
        if not effects:
            raise ValidationError(f"Point '{code}' must define at least one effect")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_db_path = db_path.with_suffix(db_path.suffix + ".tmp")
    if tmp_db_path.exists():
        tmp_db_path.unlink()

    try:
        conn = sqlite3.connect(tmp_db_path)
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.executescript(schema_sql)

            for t in taxonomy.get("traditions", []):
                conn.execute(
                    "INSERT INTO traditions (code, name_ko, name_en, description) VALUES (?, ?, ?, ?)",
                    (t["code"], t["name_ko"], t["name_en"], t.get("description")),
                )

            for r in _order_regions_parent_first(taxonomy.get("body_regions", [])):
                conn.execute(
                    """
                    INSERT INTO body_regions (code, parent_code, name_ko, name_en, region_level)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        r["code"],
                        r.get("parent_code"),
                        r["name_ko"],
                        r["name_en"],
                        r["region_level"],
                    ),
                )

            for v in taxonomy.get("body_views", []):
                conn.execute(
                    """
                    INSERT INTO body_views (
                        code, name_ko, name_en, coordinate_system,
                        aspect_ratio, landmarks_json, description
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        v["code"],
                        v["name_ko"],
                        v["name_en"],
                        v.get("coordinate_system", "normalized_2d"),
                        v["aspect_ratio"],
                        json.dumps(v.get("landmarks", {}), ensure_ascii=False),
                        v.get("description"),
                    ),
                )

            for m in _order_meridians(taxonomy.get("meridians", [])):
                conn.execute(
                    """
                    INSERT INTO meridians (
                        code, tradition_code, symbol, name_ko, name_hanja, name_en,
                        organ_system, standard_point_count, corresponding_meridian_code,
                        flow_description
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        m["code"],
                        m["tradition_code"],
                        m["symbol"],
                        m["name_ko"],
                        m.get("name_hanja"),
                        m.get("name_en"),
                        m.get("organ_system"),
                        m.get("standard_point_count"),
                        m.get("corresponding_meridian_code"),
                        m.get("flow_description"),
                    ),
                )

            for s in taxonomy.get("symptoms", []):
                conn.execute(
                    """
                    INSERT INTO symptoms (code, category, name_ko, name_en, keywords_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        s["code"],
                        s["category"],
                        s["name_ko"],
                        s.get("name_en"),
                        json.dumps(s.get("keywords", []), ensure_ascii=False),
                    ),
                )

            point_ids: dict[str, int] = {}
            coord_count = 0
            effect_count = 0

            for pt in points:
                cur = conn.execute(
                    """
                    INSERT INTO acupoints (
                        code, tradition_code, meridian_code, region_code,
                        name_ko, name_hanja, name_en, aliases_json, is_key_point,
                        anatomical_location, location_method, proportional_measure,
                        stimulation_method, cautions, summary
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pt["code"],
                        pt["tradition_code"],
                        pt["meridian_code"],
                        pt["region_code"],
                        pt["name_ko"],
                        pt.get("name_hanja"),
                        pt.get("name_en"),
                        json.dumps(pt.get("aliases", []), ensure_ascii=False),
                        1 if pt.get("is_key_point") else 0,
                        pt["anatomical_location"],
                        pt.get("location_method"),
                        pt.get("proportional_measure"),
                        pt.get("stimulation_method"),
                        pt.get("cautions"),
                        pt["summary"],
                    ),
                )
                pid = int(cur.lastrowid)
                point_ids[pt["code"]] = pid

                for idx, c in enumerate(pt["coordinates"]):
                    ctx = f"Point '{pt['code']}' coordinate[{idx}]"
                    polygon_json = _validate_polygon(c.get("zone_polygon"), ctx)
                    conn.execute(
                        """
                        INSERT INTO point_coordinates (
                            acupoint_id, view_code, x, y, z, side,
                            precision, zone_polygon_json, anchor_landmark
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            pid,
                            c["view_code"],
                            float(c["x"]),
                            float(c["y"]),
                            c.get("z"),
                            c.get("side", "bilateral"),
                            c.get("precision", "approximate"),
                            polygon_json,
                            c.get("anchor_landmark"),
                        ),
                    )
                    coord_count += 1

                for eff in pt["effects"]:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO acupoint_effects (
                            acupoint_id, symptom_code, relevance, efficacy_detail
                        )
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            pid,
                            eff["symptom_code"],
                            int(eff["relevance"]),
                            eff["efficacy_detail"],
                        ),
                    )
                    effect_count += 1

            corr_count = 0
            for corr in correspondences:
                src = corr["source_code"]
                tgt = corr["target_code"]
                if src not in point_ids:
                    raise ValidationError(
                        f"Correspondence references unknown source_code '{src}'"
                    )
                if tgt not in point_ids:
                    raise ValidationError(
                        f"Correspondence references unknown target_code '{tgt}'"
                    )
                if src == tgt:
                    continue
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO point_correspondences (
                        source_point_id, target_point_id, relation_type,
                        target_organ_or_area, note
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        point_ids[src],
                        point_ids[tgt],
                        corr["relation_type"],
                        corr.get("target_organ_or_area"),
                        corr.get("note"),
                    ),
                )
                if cur.rowcount:
                    corr_count += 1

            indication_count = 0
            for ind in kg.get("indications", []):
                pid = point_ids.get(ind["code"])
                if pid is None:
                    continue
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO acupoint_indications (
                        acupoint_id, indication_en, indication_ko, source
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        pid,
                        ind["indication_en"],
                        ind.get("indication_ko"),
                        ind.get("source", "AcuKG"),
                    ),
                )
                if cur.rowcount:
                    indication_count += 1

            action_count = 0
            for act in kg.get("actions", []):
                pid = point_ids.get(act["code"])
                if pid is None:
                    continue
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO acupoint_actions (
                        acupoint_id, action_verb, target, source
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        pid,
                        act["action_verb"],
                        act["target"],
                        act.get("source", "AcuKG"),
                    ),
                )
                if cur.rowcount:
                    action_count += 1

            anat_count = 0
            for rel in kg.get("anatomical_relations", []):
                pid = point_ids.get(rel["code"])
                if pid is None:
                    continue
                conn.execute(
                    """
                    INSERT INTO anatomical_relations (
                        acupoint_id, relation_type, relation_detail,
                        anatomy_name, uberon_code, snomed_ct_code
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        rel["relation_type"],
                        rel["relation_detail"],
                        rel["anatomy_name"],
                        rel.get("uberon_code") or None,
                        rel.get("snomed_ct_code") or None,
                    ),
                )
                anat_count += 1

            pubmed_count = 0
            for pm in kg.get("pubmed_evidence", []):
                pid = point_ids.get(pm["code"])
                if pid is None:
                    continue
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO pubmed_evidence (
                        acupoint_id, mesh_term, mesh_id, pmid_count, pmids_json
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        pm["mesh_term"],
                        pm.get("mesh_id") or None,
                        int(pm["pmid_count"]),
                        json.dumps(pm.get("pmids", []), ensure_ascii=False),
                    ),
                )
                if cur.rowcount:
                    pubmed_count += 1

            rx_count = 0
            for rx in prescriptions:
                conn.execute(
                    """
                    INSERT INTO prescriptions (
                        code, tradition_code, name_ko, name_en,
                        target_symptoms_json, description, protocol, cautions
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rx["code"],
                        rx.get("tradition_code"),
                        rx["name_ko"],
                        rx.get("name_en"),
                        json.dumps(rx.get("target_symptoms", []), ensure_ascii=False),
                        rx["description"],
                        rx.get("protocol"),
                        rx.get("cautions"),
                    ),
                )
                for idx, rpt in enumerate(rx.get("points", [])):
                    pcode = rpt["code"] if isinstance(rpt, dict) else rpt
                    role = rpt.get("role", "주혈") if isinstance(rpt, dict) else "주혈"
                    if pcode not in point_ids:
                        raise ValidationError(
                            f"Prescription '{rx['code']}' references unknown point '{pcode}'"
                        )
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO prescription_points (
                            prescription_code, acupoint_id, role, order_index
                        )
                        VALUES (?, ?, ?, ?)
                        """,
                        (rx["code"], point_ids[pcode], role, idx),
                    )
                rx_count += 1

            fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
            if fk_errors:
                raise ValidationError(f"Foreign key violations: {fk_errors}")

            conn.commit()
        except sqlite3.Error as exc:
            raise ValidationError(f"SQLite error while building database: {exc}") from exc
        finally:
            conn.close()

        tmp_db_path.replace(db_path)
    finally:
        if tmp_db_path.exists():
            tmp_db_path.unlink()

    return {
        "traditions": len(taxonomy.get("traditions", [])),
        "body_regions": len(taxonomy.get("body_regions", [])),
        "body_views": len(taxonomy.get("body_views", [])),
        "meridians": len(taxonomy.get("meridians", [])),
        "symptoms": len(taxonomy.get("symptoms", [])),
        "acupoints": len(points),
        "coordinates": coord_count,
        "effects": effect_count,
        "correspondences": corr_count,
        "indications": indication_count,
        "actions": action_count,
        "anatomical_relations": anat_count,
        "pubmed_evidence": pubmed_count,
        "prescriptions": rx_count,
    }
