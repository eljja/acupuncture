"""Query interface for the acupuncture SQLite database."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class AcupunctureDB:
    """Read-only query helper over ``acupuncture.db``."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def get_summary_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            counts: dict[str, Any] = {}
            for table in (
                "traditions",
                "body_regions",
                "body_views",
                "meridians",
                "symptoms",
                "acupoints",
                "point_coordinates",
                "acupoint_effects",
                "point_correspondences",
                "acupoint_indications",
                "acupoint_actions",
                "anatomical_relations",
                "pubmed_evidence",
                "prescriptions",
                "prescription_points",
            ):
                counts[table] = conn.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]

            by_tradition = conn.execute(
                """
                SELECT t.code, t.name_ko, COUNT(a.id) AS point_count
                FROM traditions t
                LEFT JOIN acupoints a ON a.tradition_code = t.code
                GROUP BY t.code, t.name_ko
                ORDER BY point_count DESC
                """
            ).fetchall()
            counts["by_tradition"] = [dict(r) for r in by_tradition]

            by_view = conn.execute(
                """
                SELECT v.code, v.name_ko, COUNT(pc.id) AS marker_count
                FROM body_views v
                LEFT JOIN point_coordinates pc ON pc.view_code = v.code
                GROUP BY v.code, v.name_ko
                ORDER BY marker_count DESC
                """
            ).fetchall()
            counts["by_view"] = [dict(r) for r in by_view]
            return counts

    def search_by_symptom(
        self, keyword: str, tradition_code: str | None = None
    ) -> list[dict[str, Any]]:
        pattern = f"%{keyword.strip()}%"
        sql = """
            SELECT
                a.code,
                a.name_ko,
                a.name_hanja,
                a.tradition_code,
                t.name_ko AS tradition_name_ko,
                a.meridian_code,
                m.name_ko AS meridian_name_ko,
                a.region_code,
                r.name_ko AS region_name_ko,
                a.is_key_point,
                a.summary,
                s.code AS symptom_code,
                s.name_ko AS symptom_name_ko,
                ae.relevance,
                ae.efficacy_detail
            FROM acupoint_effects ae
            JOIN acupoints a ON a.id = ae.acupoint_id
            JOIN symptoms s ON s.code = ae.symptom_code
            JOIN traditions t ON t.code = a.tradition_code
            JOIN meridians m ON m.code = a.meridian_code
            JOIN body_regions r ON r.code = a.region_code
            WHERE (
                s.name_ko LIKE ?
                OR s.name_en LIKE ?
                OR s.keywords_json LIKE ?
                OR ae.efficacy_detail LIKE ?
            )
        """
        params: list[Any] = [pattern, pattern, pattern, pattern]
        if tradition_code:
            sql += " AND a.tradition_code = ?"
            params.append(tradition_code)
        sql += " ORDER BY ae.relevance DESC, a.is_key_point DESC, a.code ASC"

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def search_indications(self, keyword: str) -> list[dict[str, Any]]:
        """Search granular clinical indications (Korean or English, including AcuKG)."""
        pattern = f"%{keyword.strip()}%"
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    a.code,
                    a.name_ko,
                    a.name_hanja,
                    a.tradition_code,
                    a.meridian_code,
                    ai.indication_en,
                    ai.indication_ko,
                    ai.source
                FROM acupoint_indications ai
                JOIN acupoints a ON a.id = ai.acupoint_id
                WHERE ai.indication_en LIKE ? OR COALESCE(ai.indication_ko, '') LIKE ?
                ORDER BY a.is_key_point DESC, a.code ASC
                """,
                (pattern, pattern),
            ).fetchall()
        return [dict(r) for r in rows]

    def find_by_anatomy(self, keyword_or_code: str) -> list[dict[str, Any]]:
        """Find acupoints spatially linked to an anatomical term, UBERON, or SNOMED-CT code."""
        pattern = f"%{keyword_or_code.strip()}%"
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    a.code,
                    a.name_ko,
                    a.name_hanja,
                    a.meridian_code,
                    ar.relation_type,
                    ar.relation_detail,
                    ar.anatomy_name,
                    ar.uberon_code,
                    ar.snomed_ct_code
                FROM anatomical_relations ar
                JOIN acupoints a ON a.id = ar.acupoint_id
                WHERE ar.anatomy_name LIKE ?
                   OR COALESCE(ar.uberon_code, '') LIKE ?
                   OR COALESCE(ar.snomed_ct_code, '') LIKE ?
                ORDER BY a.code ASC, ar.relation_type ASC
                """,
                (pattern, pattern, pattern),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_prescriptions(self, keyword: str | None = None) -> list[dict[str, Any]]:
        """Return practical multi-point prescriptions with ordered point lists."""
        with self._connect() as conn:
            if keyword:
                pattern = f"%{keyword.strip()}%"
                rx_rows = conn.execute(
                    """
                    SELECT * FROM prescriptions
                    WHERE name_ko LIKE ? OR COALESCE(name_en, '') LIKE ?
                       OR target_symptoms_json LIKE ? OR description LIKE ?
                    ORDER BY code ASC
                    """,
                    (pattern, pattern, pattern, pattern),
                ).fetchall()
            else:
                rx_rows = conn.execute(
                    "SELECT * FROM prescriptions ORDER BY code ASC"
                ).fetchall()

            results: list[dict[str, Any]] = []
            for rr in rx_rows:
                item = dict(rr)
                item["target_symptoms"] = json.loads(
                    item.pop("target_symptoms_json") or "[]"
                )
                pts = conn.execute(
                    """
                    SELECT
                        a.code,
                        a.name_ko,
                        a.name_en,
                        a.name_hanja,
                        a.tradition_code,
                        a.meridian_code,
                        pp.role,
                        pp.order_index
                    FROM prescription_points pp
                    JOIN acupoints a ON a.id = pp.acupoint_id
                    WHERE pp.prescription_code = ?
                    ORDER BY pp.order_index ASC, a.code ASC
                    """,
                    (item["code"],),
                ).fetchall()
                item["points"] = [dict(p) for p in pts]
                results.append(item)
        return results

    def get_points_by_view(self, view_code: str) -> dict[str, Any]:
        with self._connect() as conn:
            view_row = conn.execute(
                "SELECT * FROM body_views WHERE code = ?", (view_code,)
            ).fetchone()
            if view_row is None:
                raise KeyError(f"Unknown body view: {view_code}")
            view = dict(view_row)
            view["landmarks"] = json.loads(view.pop("landmarks_json") or "{}")

            rows = conn.execute(
                """
                SELECT
                    a.code,
                    a.name_ko,
                    a.name_hanja,
                    a.tradition_code,
                    a.meridian_code,
                    a.region_code,
                    a.is_key_point,
                    a.summary,
                    pc.x,
                    pc.y,
                    pc.z,
                    pc.side,
                    pc.precision,
                    pc.zone_polygon_json,
                    pc.anchor_landmark
                FROM point_coordinates pc
                JOIN acupoints a ON a.id = pc.acupoint_id
                WHERE pc.view_code = ?
                ORDER BY a.meridian_code ASC, a.code ASC
                """,
                (view_code,),
            ).fetchall()

        points: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            poly = item.pop("zone_polygon_json")
            item["zone_polygon"] = json.loads(poly) if poly else None
            item["is_key_point"] = bool(item["is_key_point"])
            points.append(item)

        return {"view": view, "points": points}

    def get_points_by_region(
        self, region_code: str, include_descendants: bool = True
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if include_descendants:
                rows = conn.execute(
                    """
                    WITH RECURSIVE region_tree(code) AS (
                        SELECT code FROM body_regions WHERE code = ?
                        UNION ALL
                        SELECT br.code
                        FROM body_regions br
                        JOIN region_tree rt ON br.parent_code = rt.code
                    )
                    SELECT
                        a.code,
                        a.name_ko,
                        a.name_hanja,
                        a.tradition_code,
                        a.meridian_code,
                        a.region_code,
                        r.name_ko AS region_name_ko,
                        a.is_key_point,
                        a.anatomical_location,
                        a.summary
                    FROM acupoints a
                    JOIN body_regions r ON r.code = a.region_code
                    WHERE a.region_code IN (SELECT code FROM region_tree)
                    ORDER BY a.tradition_code, a.code
                    """,
                    (region_code,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT
                        a.code,
                        a.name_ko,
                        a.name_hanja,
                        a.tradition_code,
                        a.meridian_code,
                        a.region_code,
                        r.name_ko AS region_name_ko,
                        a.is_key_point,
                        a.anatomical_location,
                        a.summary
                    FROM acupoints a
                    JOIN body_regions r ON r.code = a.region_code
                    WHERE a.region_code = ?
                    ORDER BY a.tradition_code, a.code
                    """,
                    (region_code,),
                ).fetchall()
        return [dict(r) for r in rows]

    def get_point_detail(self, code: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    a.*,
                    t.name_ko AS tradition_name_ko,
                    t.name_en AS tradition_name_en,
                    m.name_ko AS meridian_name_ko,
                    m.name_en AS meridian_name_en,
                    m.name_hanja AS meridian_name_hanja,
                    r.name_ko AS region_name_ko,
                    r.name_en AS region_name_en
                FROM acupoints a
                JOIN traditions t ON t.code = a.tradition_code
                JOIN meridians m ON m.code = a.meridian_code
                JOIN body_regions r ON r.code = a.region_code
                WHERE a.code = ?
                """,
                (code,),
            ).fetchone()
            if row is None:
                return None

            detail = dict(row)
            pid = detail["id"]
            detail["aliases"] = json.loads(detail.pop("aliases_json") or "[]")
            detail["is_key_point"] = bool(detail["is_key_point"])

            coord_rows = conn.execute(
                """
                SELECT
                    pc.view_code,
                    bv.name_ko AS view_name_ko,
                    bv.name_en AS view_name_en,
                    pc.x,
                    pc.y,
                    pc.z,
                    pc.side,
                    pc.precision,
                    pc.zone_polygon_json,
                    pc.anchor_landmark
                FROM point_coordinates pc
                JOIN body_views bv ON bv.code = pc.view_code
                WHERE pc.acupoint_id = ?
                ORDER BY pc.view_code
                """,
                (pid,),
            ).fetchall()
            coords: list[dict[str, Any]] = []
            for cr in coord_rows:
                c = dict(cr)
                poly = c.pop("zone_polygon_json")
                c["zone_polygon"] = json.loads(poly) if poly else None
                coords.append(c)
            detail["coordinates"] = coords

            effect_rows = conn.execute(
                """
                SELECT
                    s.code AS symptom_code,
                    s.category,
                    s.name_ko AS symptom_name_ko,
                    s.name_en AS symptom_name_en,
                    ae.relevance,
                    ae.efficacy_detail
                FROM acupoint_effects ae
                JOIN symptoms s ON s.code = ae.symptom_code
                WHERE ae.acupoint_id = ?
                ORDER BY ae.relevance DESC, s.code ASC
                """,
                (pid,),
            ).fetchall()
            detail["effects"] = [dict(er) for er in effect_rows]

            corr_rows = conn.execute(
                """
                SELECT
                    CASE
                        WHEN pc.source_point_id = ? THEN tgt.code
                        ELSE src.code
                    END AS related_code,
                    CASE
                        WHEN pc.source_point_id = ? THEN tgt.name_ko
                        ELSE src.name_ko
                    END AS related_name_ko,
                    CASE
                        WHEN pc.source_point_id = ? THEN tgt.name_en
                        ELSE src.name_en
                    END AS related_name_en,
                    CASE
                        WHEN pc.source_point_id = ? THEN tgt.tradition_code
                        ELSE src.tradition_code
                    END AS related_tradition_code,
                    pc.relation_type,
                    pc.target_organ_or_area,
                    pc.note
                FROM point_correspondences pc
                JOIN acupoints src ON src.id = pc.source_point_id
                JOIN acupoints tgt ON tgt.id = pc.target_point_id
                WHERE pc.source_point_id = ? OR pc.target_point_id = ?
                ORDER BY pc.relation_type, related_code
                """,
                (pid, pid, pid, pid, pid, pid),
            ).fetchall()
            detail["correspondences"] = [dict(cr) for cr in corr_rows]

            ind_rows = conn.execute(
                """
                SELECT indication_en, indication_ko, source
                FROM acupoint_indications
                WHERE acupoint_id = ?
                ORDER BY indication_en ASC
                """,
                (pid,),
            ).fetchall()
            detail["indications"] = [dict(ir) for ir in ind_rows]

            act_rows = conn.execute(
                """
                SELECT action_verb, target, source
                FROM acupoint_actions
                WHERE acupoint_id = ?
                ORDER BY action_verb ASC, target ASC
                """,
                (pid,),
            ).fetchall()
            detail["actions"] = [dict(ar) for ar in act_rows]

            anat_rows = conn.execute(
                """
                SELECT relation_type, relation_detail, anatomy_name, uberon_code, snomed_ct_code
                FROM anatomical_relations
                WHERE acupoint_id = ?
                ORDER BY relation_type ASC, anatomy_name ASC
                """,
                (pid,),
            ).fetchall()
            detail["anatomical_relations"] = [dict(ar) for ar in anat_rows]

            pm_rows = conn.execute(
                """
                SELECT mesh_term, mesh_id, pmid_count, pmids_json
                FROM pubmed_evidence
                WHERE acupoint_id = ?
                ORDER BY pmid_count DESC, mesh_term ASC
                """,
                (pid,),
            ).fetchall()
            pms: list[dict[str, Any]] = []
            for pr in pm_rows:
                p = dict(pr)
                p["pmids"] = json.loads(p.pop("pmids_json") or "[]")
                pms.append(p)
            detail["pubmed_evidence"] = pms

            rx_rows = conn.execute(
                """
                SELECT p.code, p.name_ko, p.name_en, pp.role
                FROM prescription_points pp
                JOIN prescriptions p ON p.code = pp.prescription_code
                WHERE pp.acupoint_id = ?
                ORDER BY p.code ASC
                """,
                (pid,),
            ).fetchall()
            detail["prescriptions"] = [dict(rr) for rr in rx_rows]

        return detail
