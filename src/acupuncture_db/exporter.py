"""Export acupuncture.db into a calibrated, safety-enriched static JSON atlas for GitHub Pages."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .query import AcupunctureDB

# Anatomically & clinically documented high-risk / contraindicated point sets
PREGNANCY_CONTRAINDICATED = {
    "LI4", "SP6", "GB21", "BL60", "BL67", "BL31", "BL32", "BL33", "BL34",
    "CV3", "CV4", "CV5", "CV6", "CV7", "ST25", "ST26", "ST27", "ST28", "ST29", "ST30",
    "EX-CA1", "EX-CA3", "EX-CA4", "EX-CA5", "EX-CA6",
    "KHT-A1", "KHT-A2", "KHT-A3", "KHT-A4", "KHT-A5", "KHT-A6",
    "KHT-D3", "KHT-F6", "KHT-M11", "KHT-I38",
    "FR-REPRODUCTIVE", "FR-SACRUM-COCCYX",
    "EAR-UTERUS", "EAR-PELVIS", "EAR-ENDOCRINE",
}

PNEUMOTHORAX_RISK_POINTS = {
    "LU1", "LU2", "GB21", "PC1", "LR13", "LR14", "EX-B1", "EX-B2", "EX-B3",
    *{f"ST{n}" for n in range(11, 19)},
    *{f"SP{n}" for n in range(17, 22)},
    *{f"KI{n}" for n in range(22, 28)},
    *{f"GB{n}" for n in range(22, 26)},
    *{f"CV{n}" for n in range(15, 23)},
    *{f"BL{n}" for n in range(11, 22)},
    *{f"BL{n}" for n in range(41, 51)},
}

PERIORBITAL_POINTS = {"BL1", "BL2", "ST1", "ST2", "GB1", "TE23", "EX-HN4", "EX-HN7"}

MAJOR_VESSEL_NERVE_POINTS: dict[str, str] = {
    "ST9": "경동맥동(Carotid sinus) 인접 부위 — 양측 동시 압박 시 서맥·혈압 급강하·실신 위험이 있어 절대 강압 금지",
    "GB20": "후두하 추골동맥·연수 방향 인접 — 침술 시 깊은 방향 주의, 지압은 부드럽게 상방 압박",
    "GV15": "연수·경추 척수 인접 — 깊은 침 자극 위험, 가정에서는 가벼운 손끝 지압만 권장",
    "GV16": "대후두공·연수 인접 — 깊은 침 자극 위험, 부드러운 표면 마사지만 권장",
    "PC6": "정중신경(Median nerve) 바로 위 — 손가락으로 찌릿한 전기 통증이 오면 즉시 강도를 낮춤",
    "BL40": "슬와동맥·경골신경 인접 — 강한 찌르기나 깊은 압박 시 혈종·신경 자극 가능",
    "LU9": "요골동맥(맥박 부위) 인접 — 혈관 직접 강압 피함",
    "HT7": "척골동맥·척골신경 인접 — 저림 증상 유발 강도 지양",
    "GB34": "총비골신경 인접 — 발등 저림이 생기면 압박 강도 완화",
    "TE17": "안면신경 줄기 인접 — 강한 점압 시 안면 불쾌감 유발 가능",
    "EX-HN5": "측두동맥 및 얇은 관자놀이 뼈 — 세게 누르지 않고 부드럽게 원형 마사지",
}

# Anatomical target organs & body systems plotted on the translucent 오장육부 body_organs map
EFFECT_ORGANS: list[dict[str, Any]] = [
    {
        "code": "brain_nerve",
        "name_ko": "뇌 · 자율신경",
        "short_ko": "뇌·신경",
        "category": "두부·신경",
        "x": 0.500,
        "y": 0.080,
        "r": 0.052,
        "color": "#c084fc",
        "symptoms": ["headache", "migraine", "insomnia", "stress_anxiety", "dizziness"],
    },
    {
        "code": "eyes",
        "name_ko": "눈 (안구)",
        "short_ko": "눈",
        "category": "안이비인후",
        "x": 0.458,
        "y": 0.104,
        "r": 0.026,
        "color": "#38bdf8",
        "symptoms": ["eye_fatigue"],
    },
    {
        "code": "nose_sinus",
        "name_ko": "코 · 부비동",
        "short_ko": "코·비강",
        "category": "호흡·이비인후",
        "x": 0.500,
        "y": 0.118,
        "r": 0.025,
        "color": "#22d3ee",
        "symptoms": ["nasal_congestion"],
    },
    {
        "code": "ears",
        "name_ko": "귀 · 평형기관",
        "short_ko": "귀",
        "category": "안이비인후",
        "x": 0.572,
        "y": 0.114,
        "r": 0.025,
        "color": "#f472b6",
        "symptoms": ["tinnitus_ear", "dizziness"],
    },
    {
        "code": "jaw_teeth",
        "name_ko": "치아 · 턱관절",
        "short_ko": "치아·턱",
        "category": "안이비인후",
        "x": 0.500,
        "y": 0.142,
        "r": 0.027,
        "color": "#fbbf24",
        "symptoms": ["toothache_jaw"],
    },
    {
        "code": "neck_shoulder",
        "name_ko": "목 · 어깨 (승모근)",
        "short_ko": "목·어깨",
        "category": "근골격",
        "x": 0.340,
        "y": 0.208,
        "r": 0.048,
        "color": "#2dd4bf",
        "symptoms": ["neck_shoulder_pain"],
    },
    {
        "code": "lungs_bronchi",
        "name_ko": "폐 · 기관지",
        "short_ko": "폐·기관지",
        "category": "오장(肺)",
        "x": 0.435,
        "y": 0.268,
        "r": 0.056,
        "color": "#60a5fa",
        "symptoms": ["cough_asthma", "common_cold", "nasal_congestion"],
    },
    {
        "code": "heart_vessels",
        "name_ko": "심장 · 혈액순환",
        "short_ko": "심장",
        "category": "오장(心)",
        "x": 0.516,
        "y": 0.282,
        "r": 0.044,
        "color": "#fb7185",
        "symptoms": ["palpitation_chest", "hypertension_support", "stress_anxiety", "insomnia"],
    },
    {
        "code": "liver_gallbladder",
        "name_ko": "간 · 담낭(쓸개)",
        "short_ko": "간·담",
        "category": "오장육부(肝膽)",
        "x": 0.445,
        "y": 0.340,
        "r": 0.050,
        "color": "#a3e635",
        "symptoms": ["liver_detox", "migraine", "eye_fatigue", "stress_anxiety"],
    },
    {
        "code": "stomach",
        "name_ko": "위장",
        "short_ko": "위장",
        "category": "육부(胃)",
        "x": 0.545,
        "y": 0.355,
        "r": 0.048,
        "color": "#fb923c",
        "symptoms": ["indigestion", "gastritis_heartburn", "nausea_motion", "weight_appetite"],
    },
    {
        "code": "spleen_pancreas",
        "name_ko": "비장 · 췌장",
        "short_ko": "비·췌장",
        "category": "오장(脾)",
        "x": 0.595,
        "y": 0.352,
        "r": 0.036,
        "color": "#facc15",
        "symptoms": ["indigestion", "fatigue_vitality", "weight_appetite"],
    },
    {
        "code": "kidneys_bladder",
        "name_ko": "신장 · 방광",
        "short_ko": "신장·방광",
        "category": "오장육부(腎膀胱)",
        "x": 0.500,
        "y": 0.510,
        "r": 0.044,
        "color": "#34d399",
        "symptoms": ["edema_urinary", "fatigue_vitality", "hypertension_support"],
    },
    {
        "code": "small_intestine",
        "name_ko": "소장",
        "short_ko": "소장",
        "category": "육부(小腸)",
        "x": 0.500,
        "y": 0.440,
        "r": 0.052,
        "color": "#f59e0b",
        "symptoms": ["diarrhea_ibs", "indigestion"],
    },
    {
        "code": "large_intestine",
        "name_ko": "대장 (결장)",
        "short_ko": "대장",
        "category": "육부(大腸)",
        "x": 0.585,
        "y": 0.425,
        "r": 0.048,
        "color": "#eab308",
        "symptoms": ["constipation", "diarrhea_ibs", "skin_allergy"],
    },
    {
        "code": "lumbar_spine",
        "name_ko": "허리 · 척추(요추)",
        "short_ko": "허리·척추",
        "category": "근골격",
        "x": 0.500,
        "y": 0.398,
        "r": 0.044,
        "color": "#818cf8",
        "symptoms": ["low_back_pain"],
    },
    {
        "code": "pelvis_uterus",
        "name_ko": "자궁 · 골반(하복부)",
        "short_ko": "자궁·골반",
        "category": "비뇨·생식",
        "x": 0.500,
        "y": 0.532,
        "r": 0.046,
        "color": "#f472b6",
        "symptoms": ["menstrual_pain", "edema_urinary"],
    },
    {
        "code": "arms_hands",
        "name_ko": "팔 · 손목 · 말초순환",
        "short_ko": "팔·손",
        "category": "상지·순환",
        "x": 0.175,
        "y": 0.488,
        "r": 0.046,
        "color": "#22d3ee",
        "symptoms": ["arm_wrist_pain", "cold_extremities"],
    },
    {
        "code": "knees_legs",
        "name_ko": "무릎 · 다리 · 발",
        "short_ko": "무릎·다리",
        "category": "하지·순환",
        "x": 0.415,
        "y": 0.700,
        "r": 0.052,
        "color": "#4ade80",
        "symptoms": ["knee_leg_pain", "cold_extremities"],
    },
    {
        "code": "whole_body_immune",
        "name_ko": "전신 면역 · 피부",
        "short_ko": "전신·면역",
        "category": "전신",
        "x": 0.665,
        "y": 0.258,
        "r": 0.042,
        "color": "#a78bfa",
        "symptoms": ["fatigue_vitality", "common_cold", "skin_allergy"],
    },
]

# Primary symptom -> primary organ boost so secondary organs don't overshadow exact matches
SYMPTOM_PRIMARY_ORGAN: dict[str, list[str]] = {
    "indigestion": ["stomach", "spleen_pancreas"],
    "gastritis_heartburn": ["stomach"],
    "nausea_motion": ["stomach", "brain_nerve"],
    "constipation": ["large_intestine"],
    "diarrhea_ibs": ["small_intestine", "large_intestine"],
    "headache": ["brain_nerve"],
    "migraine": ["brain_nerve", "liver_gallbladder"],
    "insomnia": ["brain_nerve", "heart_vessels"],
    "stress_anxiety": ["brain_nerve", "heart_vessels", "liver_gallbladder"],
    "dizziness": ["brain_nerve", "ears"],
    "neck_shoulder_pain": ["neck_shoulder"],
    "low_back_pain": ["lumbar_spine"],
    "knee_leg_pain": ["knees_legs"],
    "arm_wrist_pain": ["arms_hands"],
    "nasal_congestion": ["nose_sinus", "lungs_bronchi"],
    "cough_asthma": ["lungs_bronchi"],
    "common_cold": ["lungs_bronchi", "whole_body_immune"],
    "hypertension_support": ["heart_vessels", "kidneys_bladder"],
    "cold_extremities": ["arms_hands", "knees_legs", "heart_vessels"],
    "palpitation_chest": ["heart_vessels"],
    "menstrual_pain": ["pelvis_uterus"],
    "edema_urinary": ["kidneys_bladder"],
    "eye_fatigue": ["eyes", "liver_gallbladder"],
    "tinnitus_ear": ["ears"],
    "toothache_jaw": ["jaw_teeth"],
    "fatigue_vitality": ["whole_body_immune", "kidneys_bladder"],
    "liver_detox": ["liver_gallbladder"],
    "weight_appetite": ["stomach", "spleen_pancreas"],
    "skin_allergy": ["whole_body_immune", "large_intestine"],
}

MERIDIAN_ORGAN_HINT: dict[str, str] = {
    "LU": "lungs_bronchi", "KHT-C": "lungs_bronchi",
    "LI": "large_intestine", "KHT-D": "large_intestine",
    "ST": "stomach", "KHT-E": "stomach",
    "SP": "spleen_pancreas", "KHT-F": "spleen_pancreas",
    "HT": "heart_vessels", "KHT-G": "heart_vessels",
    "SI": "small_intestine", "KHT-H": "small_intestine",
    "BL": "lumbar_spine", "KHT-I": "lumbar_spine",
    "KI": "kidneys_bladder", "KHT-J": "kidneys_bladder",
    "PC": "heart_vessels", "KHT-K": "heart_vessels",
    "GB": "liver_gallbladder", "KHT-M": "liver_gallbladder",
    "LR": "liver_gallbladder", "KHT-N": "liver_gallbladder",
}


def compute_target_organs(detail: dict[str, Any]) -> list[dict[str, Any]]:
    """Derive prioritized internal organ / body effect targets for a point."""
    organ_meta = {o["code"]: o for o in EFFECT_ORGANS}
    scores: dict[str, int] = {}
    sym_names_by_organ: dict[str, list[str]] = {}

    for ef in detail.get("effects", []):
        sc = ef["symptom_code"]
        rel = int(ef.get("relevance", 1))
        sname = ef.get("symptom_name_ko", sc)
        primaries = SYMPTOM_PRIMARY_ORGAN.get(sc, [])
        for idx, ocode in enumerate(primaries):
            weight = rel * (10 if idx == 0 else 5)
            scores[ocode] = scores.get(ocode, 0) + weight
            lst = sym_names_by_organ.setdefault(ocode, [])
            if sname not in lst:
                lst.append(sname)

    # Boost exact meridian-organ or explicit point-organ affinity
    hint = MERIDIAN_ORGAN_HINT.get(detail.get("meridian_code", ""))
    code = detail.get("code", "")
    explicit_organ_codes = {
        "FR-PANCREAS": "spleen_pancreas",
        "FR-SPLEEN": "spleen_pancreas",
        "EAR-SPLEEN": "spleen_pancreas",
        "KHT-F19": "spleen_pancreas",
        "BL20": "spleen_pancreas",
    }
    if code in explicit_organ_codes:
        eo = explicit_organ_codes[code]
        scores[eo] = scores.get(eo, 0) + 45
        sym_names_by_organ.setdefault(eo, ["비장·췌장 소화 대사"])
    elif hint:
        if hint in scores:
            scores[hint] += 18 if hint == "spleen_pancreas" else 5
        elif hint == "spleen_pancreas":
            scores[hint] = 16
            sym_names_by_organ.setdefault(hint, ["비위 소화·대사"])

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
    out: list[dict[str, Any]] = []
    for ocode, sc_val in ranked:
        meta = organ_meta[ocode]
        out.append(
            {
                "organ_code": ocode,
                "organ_name_ko": meta["name_ko"],
                "short_ko": meta["short_ko"],
                "score": sc_val,
                "symptoms": sym_names_by_organ.get(ocode, [])[:3],
            }
        )
    return out


def build_safety_profile(
    code: str,
    tradition_code: str,
    region_code: str,
    base_caution: str | None = None,
) -> dict[str, Any]:
    """Return structured safety, side-effects, contraindications, and precautions."""
    side_effects: list[str] = []
    contraindications: list[str] = []
    precautions: list[str] = []
    risk_level = "low"

    if base_caution and base_caution.strip():
        precautions.append(base_caution.strip())

    # 1. High-risk anatomical / clinical rules
    if code in PREGNANCY_CONTRAINDICATED:
        risk_level = "high"
        contraindications.append("임산부 금기(자궁 수축·유산/조산 유발 우려가 보고된 혈자리)")
        side_effects.append("임신 중 강한 자극 시 하복부 수축감 또는 불편감 유발 가능")

    if code in PNEUMOTHORAX_RISK_POINTS:
        risk_level = "high"
        side_effects.append("심부 침술 시 기흉(폐 천공) 및 흉막 자극 위험이 보고된 흉·배부 영역")
        precautions.append("가정에서는 피부 표면의 부드러운 손지압·온찜질만 안전하게 시행")

    if code in PERIORBITAL_POINTS:
        risk_level = "high"
        side_effects.append("안구 직접 압박 또는 심부 침 자극 시 안와 내 출혈·멍·안구 손상 위험")
        contraindications.append("급성 안질환·안과 수술 직후 직접 자극 금지")
        precautions.append("눈알(안구)을 절대 누르지 말고 눈 주위 뼈 가장자리만 부드럽게 압박")

    if code in MAJOR_VESSEL_NERVE_POINTS:
        if risk_level != "high":
            risk_level = "high" if code in ("ST9", "GV15", "GV16", "GB20") else "moderate"
        side_effects.append(MAJOR_VESSEL_NERVE_POINTS[code])

    # 2. Tradition-specific evidence-based side effects & precautions
    if tradition_code == "kht":
        side_effects.extend([
            "수지침(미세침) 자침 시 국소 미세출혈·멍·일시적 따끔거림 발생 가능",
            "과도한 자극·공복·극심한 피로 상태에서 훈침(어지럼·식은땀·메스꺼움) 발생 가능",
            "압봉·서암봉 장시간 부착 시 접촉성 피부염·발적·물집 가능",
        ])
        contraindications.extend([
            "손 부위 피부 감염·열상·습진·화상 부위 직접 자극 금지",
            "당뇨병성 말초혈관장애·혈액응고장애·항응고제 복용자는 침(출혈) 자극 대신 비침습 지압 권장",
        ])
        precautions.extend([
            "수지침 도구 사용 시 반드시 일회용 멸균침 및 알코올 소독 준수",
            "압봉은 4~6시간 부착 후 제거하고 피부 휴식 시간을 둠",
        ])
    elif tradition_code == "tcm_acupressure":
        side_effects.extend([
            "강한 지압 시 근막 미세손상·국소 멍·일시적 근육통(압통 악화) 발생 가능",
            "침술 시 드물게 훈침(미주신경성 어지럼)·피하출혈·비멸균 시 감염 보고",
        ])
        contraindications.extend([
            "항응고제 복용자·출혈성 질환자·감염/부종/골절 부위 강한 압박 금지",
        ])
        if region_code in ("lower_leg", "thigh", "knee", "foot_sole"):
            contraindications.append("하지 심부정맥혈전증(DVT)·급성 정맥류 염증 의심 시 마사지 금지")
        precautions.append("지압은 1회 30초~2분 내외, '시원하게 뻐근한' 적정 강도 유지")
    elif tradition_code == "foot_reflexology":
        side_effects.extend([
            "과도한 압박 시 족저 근막 자극·국소 멍·지압 후 일시적 피로감 가능",
            "식사 직후 30분 이내 강한 발 마사지 시 소화 불편감 유발 가능",
        ])
        contraindications.extend([
            "당뇨병성 족부병변(감각 저하·궤양)·급성 통풍 발작·심부정맥혈전·발목 골절/염좌 급성기 금지",
            "급성 족저근막염 통증이 심한 시기에는 강한 지압봉 자극 지양",
        ])
        precautions.append("지압 후 노폐물 순환을 돕기 위해 미지근한 물을 충분히 섭취")
    elif tradition_code == "auricular":
        side_effects.extend([
            "귀 연골은 혈류가 적어 비멸균 침·장시간 강압 시 이개 연골막염(감염·부종) 위험",
            "이압패치 장기 부착 시 접촉성 피부염·가려움·외이도 자극 가능",
        ])
        contraindications.extend([
            "귀 피부 상처·외이도염·동상·습진 부위 패치 부착 금지",
        ])
        precautions.extend([
            "패치가 귓구멍(외이도) 안으로 떨어지지 않도록 주의하고 3~4일 이내 교체·휴식",
            "귀는 연골과 피부가 얇으므로 면봉·손끝으로 약하고 부드럽게 자극",
        ])

    # Deduplicate while preserving order
    def dedup(items: list[str]) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for it in items:
            if it not in seen:
                seen.add(it)
                out.append(it)
        return out

    return {
        "risk_level": risk_level,
        "side_effects": dedup(side_effects),
        "contraindications": dedup(contraindications),
        "precautions": dedup(precautions),
    }


def _apply_calibration(
    x: float,
    y: float,
    cal: dict[str, Any] | None,
) -> tuple[float, float]:
    """Map canonical normalized [0,1] coords to image-calibrated [0,1] coords."""
    if not cal:
        return x, y
    sx = float(cal.get("scale_x", 1.0))
    sy = float(cal.get("scale_y", 1.0))
    ox = float(cal.get("offset_x", 0.0))
    oy = float(cal.get("offset_y", 0.0))
    cx = float(cal.get("center_x", 0.5))
    cy = float(cal.get("center_y", 0.5))
    nx = (x - cx) * sx + cx + ox
    ny = (y - cy) * sy + cy + oy
    return round(max(0.02, min(0.98, nx)), 4), round(max(0.02, min(0.98, ny)), 4)


def export_web_atlas(
    db_path: Path | str,
    out_path: Path | str,
    calibration_path: Path | str | None = None,
) -> dict[str, Any]:
    """Export all tables & safety profiles into a single static JSON for GitHub Pages."""
    db_path = Path(db_path)
    out_path = Path(out_path)
    db = AcupunctureDB(db_path)

    calibrations: dict[str, Any] = {}
    if calibration_path and Path(calibration_path).exists():
        calibrations = json.loads(Path(calibration_path).read_text(encoding="utf-8"))

    stats = db.get_summary_stats()

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        traditions = [dict(r) for r in conn.execute("SELECT * FROM traditions ORDER BY code").fetchall()]
        meridians = [dict(r) for r in conn.execute("SELECT * FROM meridians ORDER BY tradition_code, code").fetchall()]
        symptoms = []
        for r in conn.execute("SELECT * FROM symptoms ORDER BY category, code").fetchall():
            item = dict(r)
            item["keywords"] = json.loads(item.pop("keywords_json") or "[]")
            symptoms.append(item)

        views = []
        for r in conn.execute("SELECT * FROM body_views ORDER BY code").fetchall():
            v = dict(r)
            v["landmarks"] = json.loads(v.pop("landmarks_json") or "{}")
            cal = calibrations.get(v["code"], {})
            v["image"] = cal.get("image", f"assets/{v['code']}.jpg")
            if "aspect_ratio" in cal:
                v["aspect_ratio"] = cal["aspect_ratio"]
            views.append(v)

        codes = [r[0] for r in conn.execute("SELECT code FROM acupoints ORDER BY id").fetchall()]

    points_map: dict[str, Any] = {}
    for code in codes:
        detail = db.get_point_detail(code)
        if not detail:
            continue
        detail.pop("id", None)
        # Apply per-view coordinate calibration if present
        for coord in detail["coordinates"]:
            cal = calibrations.get(coord["view_code"])
            if cal:
                coord["x"], coord["y"] = _apply_calibration(coord["x"], coord["y"], cal)
                if coord.get("zone_polygon"):
                    coord["zone_polygon"] = [
                        list(_apply_calibration(vx, vy, cal))
                        for vx, vy in coord["zone_polygon"]
                    ]
        detail["safety"] = build_safety_profile(
            code=detail["code"],
            tradition_code=detail["tradition_code"],
            region_code=detail["region_code"],
            base_caution=detail.get("cautions"),
        )
        detail["target_organs"] = compute_target_organs(detail)
        points_map[code] = detail

    prescriptions = db.list_prescriptions()

    organ_cal = calibrations.get("body_organs", {})
    effect_organs = []
    for o in EFFECT_ORGANS:
        ox, oy = _apply_calibration(o["x"], o["y"], organ_cal)
        effect_organs.append({**o, "x": ox, "y": oy})

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stats": stats,
        "traditions": traditions,
        "views": views,
        "organ_view": {
            "image": organ_cal.get("image", "assets/body_organs.jpg"),
            "aspect_ratio": organ_cal.get("aspect_ratio", 0.558),
        },
        "effect_organs": effect_organs,
        "meridians": meridians,
        "symptoms": symptoms,
        "prescriptions": prescriptions,
        "points": points_map,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    return {
        "out_path": str(out_path),
        "bytes": out_path.stat().st_size,
        "points": len(points_map),
        "views": len(views),
        "prescriptions": len(prescriptions),
    }
