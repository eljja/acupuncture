"""Ingest authoritative open datasets (WHO/Wikipedia, AcuKG, 3D Atlas) and expand KHT/EX datasets.

Generates:
  - data/body_points_who_extended.json  (all remaining WHO 361 meridian points)
  - data/extra_points_who.json          (all remaining WHO 48 extra points)
  - data/kht_points_extended.json       (all remaining KHT 345 micromeridian points)
  - data/knowledge_graph.json           (AcuKG indications, actions, UBERON/SNOMED relations, PubMed)
  - updates data/correspondences.json   (adds ear cross-mappings + AcuKG near_acupoint graph)
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "sources"
DATA_DIR = ROOT / "data"

# Canonical WHO meridian sizes (total = 361)
WHO_COUNTS: dict[str, int] = {
    "LU": 11, "LI": 20, "ST": 45, "SP": 21, "HT": 9, "SI": 19,
    "BL": 67, "KI": 27, "PC": 9, "TE": 23, "GB": 44, "LR": 14,
    "CV": 24, "GV": 28,
}

# Canonical KHT 14 micromeridian sizes (total = 345)
KHT_COUNTS: dict[str, int] = {
    "A": 33, "B": 27, "C": 13, "D": 22, "E": 45, "F": 22, "G": 15,
    "H": 14, "I": 39, "J": 38, "K": 15, "L": 12, "M": 32, "N": 18,
}

# Normalize noisy codes found in AcuKG / Wikipedia (e.g., HE7 -> HT7, RN12 -> CV12, gV17 -> GV17)
PREFIX_ALIASES = {
    "HE": "HT",
    "SJ": "TE",
    "TW": "TE",
    "RN": "CV",
    "REN": "CV",
    "DU": "GV",
    "LV": "LR",
    "UB": "BL",
    "P": "PC",
    "L": "LU",
    "LL": "LI",
}


def normalize_who_code(raw: str) -> str | None:
    s = raw.strip().upper().replace(" ", "").replace("_", "-")
    m = re.fullmatch(r"([A-Z]+)-?(\d+)", s)
    if not m:
        return None
    prefix, num_s = m.group(1), m.group(2)
    prefix = PREFIX_ALIASES.get(prefix, prefix)
    num = int(num_s)
    if prefix in WHO_COUNTS and 1 <= num <= WHO_COUNTS[prefix]:
        return f"{prefix}{num}"
    return None


# English indication keyword -> (Korean symptom_code, Korean indication label)
INDICATION_MAP: list[tuple[str, str, str]] = [
    ("headache", "headache", "두통"),
    ("migraine", "migraine", "편두통"),
    ("vertigo", "dizziness", "어지럼증·현기증"),
    ("dizziness", "dizziness", "어지럼증"),
    ("insomnia", "insomnia", "불면증"),
    ("anxiety", "stress_anxiety", "불안·긴장"),
    ("depression", "stress_anxiety", "우울·스트레스"),
    ("mania", "stress_anxiety", "정신 흥분·신경쇠약"),
    ("palpitation", "palpitation_chest", "가슴 두근거림"),
    ("chest pain", "palpitation_chest", "흉통·가슴 답답함"),
    ("chest fullness", "palpitation_chest", "흉부 팽만·답답함"),
    ("cough", "cough_asthma", "기침"),
    ("asthma", "cough_asthma", "천식·호흡곤란"),
    ("dyspnea", "cough_asthma", "숨참·호흡곤란"),
    ("sore throat", "cough_asthma", "인후통·목아픔"),
    ("phlegm", "cough_asthma", "가래·담음"),
    ("rhinitis", "nasal_congestion", "비염"),
    ("nasal", "nasal_congestion", "코막힘·비강 질환"),
    ("epistaxis", "nasal_congestion", "코피·비출혈"),
    ("sinusitis", "nasal_congestion", "축농증·부비동염"),
    ("common cold", "common_cold", "감기"),
    ("fever", "common_cold", "발열·열감"),
    ("febrile", "common_cold", "발열성 질환"),
    ("chills", "common_cold", "오한·몸살"),
    ("indigestion", "indigestion", "소화불량"),
    ("abdominal distension", "indigestion", "복부 팽만감"),
    ("appetite", "indigestion", "식욕부진"),
    ("gastr", "gastritis_heartburn", "위염·위통"),
    ("epigastric", "gastritis_heartburn", "명치·상복부 통증"),
    ("stomach", "gastritis_heartburn", "위통·위장 장애"),
    ("acid", "gastritis_heartburn", "속쓰림·위산역류"),
    ("nausea", "nausea_motion", "메스꺼움·구역"),
    ("vomit", "nausea_motion", "구토·울렁거림"),
    ("hiccup", "nausea_motion", "딸꾹질"),
    ("constipation", "constipation", "변비"),
    ("diarrhea", "diarrhea_ibs", "설사"),
    ("diarrhoea", "diarrhea_ibs", "설사"),
    ("abdominal pain", "diarrhea_ibs", "복통"),
    ("dysentery", "diarrhea_ibs", "장염·복통"),
    ("borborygmus", "diarrhea_ibs", "장명·복부 가스"),
    ("neck", "neck_shoulder_pain", "목 통증·뻣뻣함"),
    ("shoulder", "neck_shoulder_pain", "어깨 통증·결림"),
    ("scapula", "neck_shoulder_pain", "견갑부 결림"),
    ("back pain", "low_back_pain", "등·허리 통증"),
    ("lumbar", "low_back_pain", "요통·허리 통증"),
    ("low back", "low_back_pain", "요통"),
    ("sciatica", "low_back_pain", "좌골신경통"),
    ("knee", "knee_leg_pain", "무릎 통증"),
    ("leg", "knee_leg_pain", "다리 통증·저림"),
    ("ankle", "knee_leg_pain", "발목 통증"),
    ("heel", "knee_leg_pain", "발뒤꿈치 통증"),
    ("hip", "knee_leg_pain", "고관절 통증"),
    ("elbow", "arm_wrist_pain", "팔꿈치 통증"),
    ("wrist", "arm_wrist_pain", "손목 통증"),
    ("arm pain", "arm_wrist_pain", "팔 통증"),
    ("hand", "arm_wrist_pain", "손 저림·통증"),
    ("hypertension", "hypertension_support", "혈압 관리·고혈압 보조"),
    ("cold limbs", "cold_extremities", "수족냉증"),
    ("menstrua", "menstrual_pain", "생리불순·생리통"),
    ("dysmenorrhea", "menstrual_pain", "생리통"),
    ("uter", "menstrual_pain", "자궁·부인과 질환"),
    ("leukorrhea", "menstrual_pain", "대하·부인과 질환"),
    ("edema", "edema_urinary", "부종·붓기"),
    ("oedema", "edema_urinary", "부종"),
    ("urin", "edema_urinary", "배뇨 장애·빈뇨"),
    ("enuresis", "edema_urinary", "야뇨·배뇨 불편"),
    ("eye", "eye_fatigue", "안구 피로·안질환"),
    ("vision", "eye_fatigue", "시력 피로·침침함"),
    ("blurred", "eye_fatigue", "시야 흐림"),
    ("lacrimation", "eye_fatigue", "눈물 과다·안구 자극"),
    ("conjunctiv", "eye_fatigue", "눈 충혈·결막 불편"),
    ("tinnitus", "tinnitus_ear", "이명·귀울림"),
    ("deafness", "tinnitus_ear", "난청·귀 먹먹함"),
    ("ear", "tinnitus_ear", "귀 불편감"),
    ("toothache", "toothache_jaw", "치통"),
    ("jaw", "toothache_jaw", "턱관절 통증"),
    ("facial paralysis", "toothache_jaw", "안면 신경 마비 보조"),
    ("trigeminal", "toothache_jaw", "안면·삼차신경 통증"),
    ("fatigue", "fatigue_vitality", "피로회복·기력저하"),
    ("weakness", "fatigue_vitality", "허약·기력 저하"),
    ("jaundice", "liver_detox", "간·담 기능 및 황달 보조"),
    ("hypochondriac", "liver_detox", "옆구리 결림·간담 순환"),
    ("urticaria", "skin_allergy", "두드러기·알레르기"),
    ("pruritus", "skin_allergy", "피부 가려움"),
    ("eczema", "skin_allergy", "습진·피부 트러블"),
    ("skin", "skin_allergy", "피부 트러블"),
    ("obesity", "weight_appetite", "체중·대사 관리"),
]

MERIDIAN_FALLBACK_SYMPTOM: dict[str, tuple[str, str]] = {
    "LU": ("cough_asthma", "수태음폐경 유주에 따른 호흡기·기침·상지 순환 보조"),
    "LI": ("constipation", "수양명대장경 유주에 따른 대장·두면부·상지 통증 보조"),
    "ST": ("indigestion", "족양명위경 유주에 따른 소화기·안면·하지 순환 보조"),
    "SP": ("indigestion", "족태음비경 유주에 따른 비위 소화·부종·부인과 보조"),
    "HT": ("palpitation_chest", "수소음심경 유주에 따른 심신 안정·가슴 답답함 보조"),
    "SI": ("neck_shoulder_pain", "수태양소장경 유주에 따른 어깨·목·견갑 통증 보조"),
    "BL": ("low_back_pain", "족태양방광경 유주에 따른 척추·등·허리 및 배수혈 순환 보조"),
    "KI": ("fatigue_vitality", "족소음신경 유주에 따른 원기 보강·신장·부종 보조"),
    "PC": ("stress_anxiety", "수궐음심포경 유주에 따른 자율신경·흉부 답답함 보조"),
    "TE": ("migraine", "수소양삼초경 유주에 따른 측두·귀·어깨 순환 보조"),
    "GB": ("migraine", "족소양담경 유주에 따른 편두통·측면 근골격 순환 보조"),
    "LR": ("liver_detox", "족궐음간경 유주에 따른 간기 순환·스트레스·근육 이완 보조"),
    "CV": ("indigestion", "임맥 유주에 따른 전면 흉복부·내장기 조절 보조"),
    "GV": ("headache", "독맥 유주에 따른 척추·후두·뇌 순환 보조"),
}

ANATOMY_KO: dict[str, str] = {
    "head": "머리(두부)", "face": "안면부", "eye": "눈 주위", "orbit": "안와(눈뼈)",
    "eyebrow": "눈썹", "nose": "코", "mouth": "입 주위", "ear": "귀 주위",
    "neck": "목(경부)", "chest": "가슴(흉부)", "abdomen": "복부", "back": "등(배부)",
    "shoulder": "어깨", "arm": "상완(윗팔)", "elbow": "팔꿈치", "forearm": "전완(팔뚝)",
    "wrist": "손목", "hand": "손", "finger": "손가락", "thumb": "엄지손가락",
    "hip": "고관절·둔부", "thigh": "허벅지", "knee": "무릎", "leg": "종아리·정강이",
    "ankle": "발목", "foot": "발", "toe": "발가락", "clavicle": "쇄골",
    "sternum": "흉골", "rib": "갈비뼈", "scapula": "견갑골", "vertebra": "척추",
    "umbilicus": "배꼽", "patella": "슬개골", "tibia": "정강이뼈(경골)",
    "fibula": "종아리뼈(비골)", "malleolus": "복사뼈", "tendon": "힘줄",
}


def translate_indication(en: str) -> str | None:
    low = en.lower()
    for kw, _, ko in INDICATION_MAP:
        if kw in low:
            return ko
    return None


def parse_wikipedia_361() -> dict[str, dict[str, str]]:
    """Extract Korean Hangul, Hanja, Pinyin/English for all 361 WHO points."""
    wiki_raw = json.loads((SRC_DIR / "wiki_acupoints.json").read_text(encoding="utf-8"))
    wikitext = wiki_raw["parse"]["wikitext"]["*"]

    # Manual fallback for KI23 (known missing row on en.wiki) and any multi-line row
    result: dict[str, dict[str, str]] = {
        "KI23": {"name_ko": "신봉", "name_hanja": "神封", "name_en": "Shenfeng"},
    }

    # Split table rows cleanly on "|-"
    for block in wikitext.split("|-"):
        m_code = re.search(
            r"\|\s*(LU|LI|ST|SP|HT|HE|SI|BL|KI|PC|TE|SJ|GB|LR|CV|GV)[-\s]?(\d+)\b",
            block,
        )
        if not m_code:
            continue
        code = normalize_who_code(f"{m_code.group(1)}{m_code.group(2)}")
        if not code:
            continue

        # Hanja inside {{lang|zh|...}} or raw CJK chars
        hanja = ""
        m_zh = re.search(r"\{\{lang\|zh\|([^}]+)\}\}", block)
        if m_zh:
            hanja = re.sub(r"[^\u4e00-\u9fff]", "", m_zh.group(1))
        if not hanja:
            m_cjk = re.search(r"([\u4e00-\u9fff]{1,5})", block)
            if m_cjk:
                hanja = m_cjk.group(1)

        # Korean Hangul inside {{lang|ko|...}} or raw Hangul chars
        ko = ""
        m_ko = re.search(r"\{\{lang\|ko\|([^}]+)\}\}", block)
        if m_ko:
            ko = "".join(re.findall(r"[\uac00-\ud7a3]+", m_ko.group(1)))
        if not ko:
            hangul = re.findall(r"[\uac00-\ud7a3]{2,6}", block)
            if hangul:
                ko = hangul[0]

        # English/transliteration (3rd cell typically)
        cells = [c.strip() for c in re.split(r"\|\||\n\|", block) if c.strip()]
        en = ""
        for cell in cells[2:5]:
            clean = re.sub(r"\{\{[^}]+\}\}|\[\[|\]\]|'|\|", "", cell).strip()
            if clean and re.match(r"^[A-Za-z][A-Za-z\s'-]{1,30}$", clean):
                en = clean
                break

        result[code] = {
            "name_ko": ko or en or code,
            "name_hanja": hanja,
            "name_en": en or code,
        }

    # Backfill Chinese/Pinyin names from AcuKG if any field missed
    with open(SRC_DIR / "acukg_Chinesename.csv", encoding="utf-8-sig") as f:
        for row in list(csv.reader(f))[1:]:
            if len(row) < 3:
                continue
            c = normalize_who_code(row[0])
            if not c:
                continue
            result.setdefault(c, {"name_ko": c, "name_hanja": "", "name_en": c})
            if not result[c]["name_hanja"]:
                result[c]["name_hanja"] = row[2].strip()

    with open(SRC_DIR / "acukg_pinyinname.csv", encoding="utf-8-sig") as f:
        for row in list(csv.reader(f))[1:]:
            if len(row) < 3:
                continue
            c = normalize_who_code(row[0])
            if not c:
                continue
            if c in result and (not result[c]["name_en"] or result[c]["name_en"] == c):
                result[c]["name_en"] = row[2].strip()

    return result


def parse_atlas3d_coords() -> dict[str, tuple[float, float, float, str]]:
    """Return {WHO_CODE: (x3d, y3d, z3d, region_zh)} from MIT-licensed 3d-acupoint-atlas."""
    txt = (SRC_DIR / "atlas3d_points.js").read_text(encoding="utf-8")
    coords: dict[str, tuple[float, float, float, str]] = {}

    # initialPoints: ['百会','GV20','Bǎi huì','头颈','督脉',[0,7.91,0],...]
    for m in re.finditer(
        r"\['[^']+','([A-Z0-9-]+)','[^']*','([^']+)','[^']*',\[([-\d.]+),([-\d.]+),([-\d.]+)\]",
        txt,
    ):
        code = m.group(1).strip().upper()
        coords[code] = (float(m.group(3)), float(m.group(4)), float(m.group(5)), m.group(2))

    # extraPoints: ['LU1','中府','Zhongfu','躯干',.61,6.40,.28,'...']
    for m in re.finditer(
        r"\['([A-Z0-9-]+)','[^']+','[^']*','([^']+)',([-\d.]+),([-\d.]+),([-\d.]+),",
        txt,
    ):
        code = m.group(1).strip().upper()
        coords[code] = (float(m.group(3)), float(m.group(4)), float(m.group(5)), m.group(2))

    return coords


def project_3d_to_view(
    x3: float, y3: float, z3: float, meridian: str
) -> tuple[str, float, float, float, str]:
    """Project 3D atlas coordinate (height 0..8.0, width -2..2, depth -0.5..0.8) to normalized 2D view."""
    # Height y3: 0.0 (sole) -> 8.0 (crown), so 2D y = 0.96 - (y3 / 8.2) * 0.92
    ny = max(0.03, min(0.97, round(0.96 - (y3 / 8.2) * 0.92, 3)))
    # Side x3: 0 is midline (0.50); positive x3 goes toward viewer's left (0.50 - x3*0.18)
    nx = max(0.08, min(0.92, round(0.50 - x3 * 0.18, 3)))
    nz = round(z3, 3)

    if meridian in ("GV", "BL") and z3 < 0.0:
        view = "body_back"
    elif z3 < -0.10 and y3 < 7.2:
        view = "body_back"
    else:
        view = "body_front"

    side = "midline" if abs(x3) < 0.03 or meridian in ("CV", "GV") else "bilateral"
    return view, nx, ny, nz, side


def infer_region_from_anatomy_and_coord(
    anatomy_terms: list[str], meridian: str, y2d: float, view: str
) -> str:
    joined = " ".join(anatomy_terms).lower()
    checks = [
        ("ear", "ear"), ("auric", "ear"), ("eyebrow", "face"), ("eye", "face"),
        ("nose", "face"), ("mouth", "face"), ("lip", "face"), ("cheek", "face"),
        ("jaw", "face"), ("mandible", "face"), ("face", "face"),
        ("scalp", "head_top"), ("crown", "head_top"), ("parietal", "head_top"),
        ("temporal", "head_top"), ("occip", "neck"), ("neck", "neck"), ("cervical", "neck"),
        ("shoulder", "shoulder"), ("scapula", "upper_back"), ("clavicle", "chest"),
        ("sternum", "chest"), ("breast", "chest"), ("rib", "chest"), ("chest", "chest"),
        ("thorac", "upper_back" if view == "body_back" else "chest"),
        ("umbilic", "abdomen"), ("abdomen", "abdomen"), ("pubic", "abdomen"),
        ("lumbar", "lower_back"), ("sacr", "sacrum"), ("glute", "sacrum"), ("buttock", "sacrum"),
        ("elbow", "elbow"), ("cubital", "elbow"), ("forearm", "forearm"),
        ("wrist", "wrist"), ("palm", "hand_palm"), ("finger", "hand_dorsum"),
        ("thumb", "finger_thumb"), ("hand", "hand_dorsum"),
        ("hip", "hip"), ("femur", "thigh"), ("thigh", "thigh"),
        ("knee", "knee"), ("patella", "knee"), ("popliteal", "knee"),
        ("tibia", "lower_leg"), ("fibula", "lower_leg"), ("calf", "lower_leg"), ("leg", "lower_leg"),
        ("malleolus", "ankle"), ("ankle", "ankle"), ("heel", "foot_sole"),
        ("sole", "foot_sole"), ("metatarsal", "foot_dorsum"), ("toe", "foot_dorsum"), ("foot", "foot_dorsum"),
    ]
    for kw, reg in checks:
        if kw in joined:
            return reg

    # Fallback by height & meridian
    if y2d < 0.14:
        return "head_top" if view == "body_back" else "face"
    if y2d < 0.21:
        return "neck" if view == "body_back" else "shoulder"
    if y2d < 0.37:
        return "upper_back" if view == "body_back" else "chest"
    if y2d < 0.53:
        return "lower_back" if view == "body_back" else "abdomen"
    if y2d < 0.68:
        return "thigh"
    if y2d < 0.75:
        return "knee"
    if y2d < 0.89:
        return "lower_leg"
    return "foot_dorsum"


def interpolate_meridian_coord(meridian: str, num: int, total: int) -> tuple[str, float, float, str]:
    """Fallback anatomical trajectory when a WHO point is not in 3d-acupoint-atlas."""
    t = (num - 1) / max(1, total - 1)
    # Key waypoint polylines per meridian in normalized [0..1] body_front/body_back space
    paths: dict[str, tuple[str, list[tuple[float, float]]]] = {
        "LU": ("body_front", [(0.38, 0.24), (0.28, 0.30), (0.24, 0.36), (0.20, 0.48), (0.17, 0.54)]),
        "LI": ("body_front", [(0.17, 0.55), (0.19, 0.50), (0.23, 0.36), (0.32, 0.22), (0.44, 0.16), (0.48, 0.11)]),
        "ST": ("body_front", [(0.47, 0.10), (0.44, 0.14), (0.44, 0.26), (0.45, 0.46), (0.40, 0.65), (0.39, 0.78), (0.41, 0.94)]),
        "SP": ("body_front", [(0.44, 0.95), (0.44, 0.87), (0.44, 0.75), (0.44, 0.62), (0.43, 0.46), (0.39, 0.31)]),
        "HT": ("body_front", [(0.33, 0.27), (0.26, 0.36), (0.21, 0.50), (0.19, 0.56)]),
        "SI": ("body_back", [(0.19, 0.55), (0.23, 0.42), (0.34, 0.26), (0.41, 0.22), (0.44, 0.14)]),
        "BL": ("body_back", [(0.47, 0.08), (0.47, 0.15), (0.46, 0.26), (0.46, 0.43), (0.47, 0.52), (0.43, 0.63), (0.42, 0.73), (0.41, 0.85), (0.40, 0.95)]),
        "KI": ("body_front", [(0.43, 0.95), (0.44, 0.88), (0.45, 0.73), (0.48, 0.53), (0.48, 0.37), (0.46, 0.23)]),
        "PC": ("body_front", [(0.40, 0.30), (0.28, 0.33), (0.24, 0.38), (0.20, 0.48), (0.19, 0.56)]),
        "TE": ("body_back", [(0.18, 0.55), (0.20, 0.47), (0.25, 0.35), (0.34, 0.22), (0.43, 0.14), (0.45, 0.10)]),
        "GB": ("body_front", [(0.45, 0.10), (0.43, 0.09), (0.39, 0.19), (0.39, 0.36), (0.38, 0.53), (0.38, 0.74), (0.39, 0.91), (0.40, 0.95)]),
        "LR": ("body_front", [(0.43, 0.95), (0.44, 0.84), (0.45, 0.68), (0.45, 0.53), (0.42, 0.38)]),
        "CV": ("body_front", [(0.50, 0.57), (0.50, 0.46), (0.50, 0.30), (0.50, 0.19), (0.50, 0.13)]),
        "GV": ("body_back", [(0.50, 0.55), (0.50, 0.43), (0.50, 0.28), (0.50, 0.18), (0.50, 0.04), (0.50, 0.10)]),
    }
    view, pts = paths[meridian]
    seg_f = t * (len(pts) - 1)
    idx = min(int(seg_f), len(pts) - 2)
    frac = seg_f - idx
    x = round(pts[idx][0] + (pts[idx + 1][0] - pts[idx][0]) * frac, 3)
    y = round(pts[idx][1] + (pts[idx + 1][1] - pts[idx][1]) * frac, 3)
    side = "midline" if meridian in ("CV", "GV") else "bilateral"
    return view, x, y, side


def load_acukg() -> dict[str, Any]:
    indications_by_code: dict[str, list[str]] = defaultdict(list)
    actions_by_code: dict[str, list[tuple[str, str]]] = defaultdict(list)
    anat_by_code: dict[str, list[dict[str, str]]] = defaultdict(list)
    pubmed_by_code: dict[str, list[dict[str, Any]]] = defaultdict(list)
    near_pairs: list[tuple[str, str]] = []

    with open(SRC_DIR / "acukg_Indication.csv", encoding="utf-8-sig") as f:
        for row in list(csv.reader(f))[1:]:
            if len(row) >= 3:
                code = normalize_who_code(row[0])
                ind = row[2].strip()
                if code and ind and ind not in indications_by_code[code]:
                    indications_by_code[code].append(ind)

    with open(SRC_DIR / "acukg_Action_target.csv", encoding="utf-8-sig") as f:
        for row in list(csv.reader(f))[1:]:
            if len(row) >= 3:
                code = normalize_who_code(row[0])
                verb, target = row[1].strip(), row[2].strip()
                if code and verb and target:
                    pair = (verb, target)
                    if pair not in actions_by_code[code]:
                        actions_by_code[code].append(pair)

    for rel_type, fname in (
        ("located_near", "acukg_located_near.csv"),
        ("part_of", "acukg_part_of.csv"),
        ("direction_of", "acukg_direction_of.csv"),
        ("distance_of", "acukg_distance_of.csv"),
    ):
        with open(SRC_DIR / fname, encoding="utf-8-sig") as f:
            for row in list(csv.reader(f))[1:]:
                if len(row) >= 3:
                    code = normalize_who_code(row[0])
                    rel_detail = row[1].strip()
                    anatomy = row[2].strip()
                    uberon = row[3].strip() if len(row) > 3 else ""
                    snomed = row[4].strip() if len(row) > 4 else ""
                    if code and anatomy:
                        anat_by_code[code].append(
                            {
                                "code": code,
                                "relation_type": rel_type,
                                "relation_detail": rel_detail or rel_type,
                                "anatomy_name": anatomy,
                                "uberon_code": uberon,
                                "snomed_ct_code": snomed,
                            }
                        )

    with open(SRC_DIR / "acukg_PubMed.csv", encoding="utf-8-sig") as f:
        for row in list(csv.reader(f))[1:]:
            if len(row) >= 6:
                code = normalize_who_code(row[0])
                mesh_term = row[2].strip()
                mesh_id = row[3].strip()
                cnt = int(row[4].strip()) if row[4].strip().isdigit() else 1
                pmids = [p.strip() for p in row[5].split(",") if p.strip()]
                if code and mesh_term:
                    pubmed_by_code[code].append(
                        {
                            "code": code,
                            "mesh_term": mesh_term,
                            "mesh_id": mesh_id,
                            "pmid_count": max(1, cnt),
                            "pmids": pmids,
                        }
                    )

    with open(SRC_DIR / "acukg_near_acupoint.csv", encoding="utf-8-sig") as f:
        for row in list(csv.reader(f))[1:]:
            if len(row) >= 3:
                c1 = normalize_who_code(row[0])
                c2 = normalize_who_code(row[2])
                if c1 and c2 and c1 != c2:
                    near_pairs.append((c1, c2))

    return {
        "indications": indications_by_code,
        "actions": actions_by_code,
        "anatomy": anat_by_code,
        "pubmed": pubmed_by_code,
        "near_pairs": near_pairs,
    }


def build_who_extended_and_kg() -> tuple[list[dict[str, Any]], dict[str, Any], list[tuple[str, str]]]:
    existing_codes: set[str] = set()
    for fn in ("body_points_upper.json", "body_points_lower.json"):
        for pt in json.loads((DATA_DIR / fn).read_text(encoding="utf-8")):
            existing_codes.add(pt["code"])

    wiki = parse_wikipedia_361()
    atlas3d = parse_atlas3d_coords()
    acukg = load_acukg()

    extended_points: list[dict[str, Any]] = []
    for meridian, count in WHO_COUNTS.items():
        for num in range(1, count + 1):
            code = f"{meridian}{num}"
            if code in existing_codes:
                continue

            meta = wiki.get(code, {"name_ko": code, "name_hanja": "", "name_en": code})
            inds = acukg["indications"].get(code, [])
            anats = acukg["anatomy"].get(code, [])

            # Coordinates: prefer 3d-acupoint-atlas if present, else meridian interpolation
            if code in atlas3d:
                x3, y3, z3, _ = atlas3d[code]
                view, nx, ny, nz, side = project_3d_to_view(x3, y3, z3, meridian)
                precision = "approximate"
            else:
                view, nx, ny, side = interpolate_meridian_coord(meridian, num, count)
                nz = None
                precision = "approximate"

            anat_names = [a["anatomy_name"] for a in anats]
            region = infer_region_from_anatomy_and_coord(anat_names, meridian, ny, view)

            # Build Korean anatomical location from AcuKG UBERON landmarks + distance/direction
            ko_parts: list[str] = []
            seen_a: set[str] = set()
            for a in anats[:5]:
                an = a["anatomy_name"]
                if an.lower() in seen_a:
                    continue
                seen_a.add(an.lower())
                ko_name = ANATOMY_KO.get(an.lower(), an)
                if a["relation_type"] == "distance_of":
                    ko_parts.append(f"{ko_name}에서 {a['relation_detail']}")
                else:
                    ko_parts.append(ko_name)
            if ko_parts:
                anat_loc = f"WHO 표준 경혈 위치 — {', '.join(ko_parts[:4])} 인접 부위"
            else:
                anat_loc = f"WHO 표준 {meridian} 경맥 제{num}혈 유주선상 부위"

            dist_notes = [
                f"{a['anatomy_name']} {a['relation_detail']}"
                for a in anats
                if a["relation_type"] == "distance_of"
            ]
            prop_measure = "; ".join(dist_notes[:2]) if dist_notes else f"WHO 표준 {code} 비례 취혈"

            # Classify indications into our Korean symptoms
            effects_map: dict[str, list[str]] = defaultdict(list)
            ko_ind_list: list[str] = []
            for ind in inds:
                low = ind.lower()
                matched = False
                for kw, sym_code, ko_label in INDICATION_MAP:
                    if kw in low:
                        if ko_label not in effects_map[sym_code]:
                            effects_map[sym_code].append(ko_label)
                        if ko_label not in ko_ind_list:
                            ko_ind_list.append(ko_label)
                        matched = True
                        break
                if not matched and len(ko_ind_list) < 3:
                    pass

            effects: list[dict[str, Any]] = []
            for sym_code, labels in list(effects_map.items())[:5]:
                effects.append(
                    {
                        "symptom_code": sym_code,
                        "relevance": 2,
                        "efficacy_detail": f"WHO·AcuKG 적응증: {', '.join(labels[:3])}",
                    }
                )
            if not effects:
                fb_sym, fb_detail = MERIDIAN_FALLBACK_SYMPTOM[meridian]
                effects.append(
                    {"symptom_code": fb_sym, "relevance": 1, "efficacy_detail": fb_detail}
                )

            if ko_ind_list:
                summary = f"{', '.join(ko_ind_list[:4])} 등에 활용되는 {meridian} 경맥 표준 경혈"
            elif inds:
                summary = f"{', '.join(inds[:3])} 등에 쓰이는 {meridian} 경맥 표준 경혈"
            else:
                summary = MERIDIAN_FALLBACK_SYMPTOM[meridian][1]

            coord_entry: dict[str, Any] = {
                "view_code": view,
                "x": nx,
                "y": ny,
                "side": side,
                "precision": precision,
                "anchor_landmark": ko_parts[0] if ko_parts else f"{meridian} 경맥 {num}번 지점",
            }
            if nz is not None:
                coord_entry["z"] = nz

            extended_points.append(
                {
                    "code": code,
                    "tradition_code": "tcm_acupressure",
                    "meridian_code": meridian,
                    "region_code": region,
                    "name_ko": meta["name_ko"],
                    "name_hanja": meta["name_hanja"] or None,
                    "name_en": meta["name_en"],
                    "aliases": [f"{meridian}-{num}"],
                    "is_key_point": False,
                    "anatomical_location": anat_loc,
                    "location_method": f"WHO 표준 경혈 위치 기준 ({code})",
                    "proportional_measure": prop_measure,
                    "stimulation_method": "손끝이나 엄지로 3~5초씩 1분간 부드럽게 지압",
                    "cautions": "급성 염증·상처·주요 혈관·신경 부위 강한 압박 주의",
                    "summary": summary,
                    "coordinates": [coord_entry],
                    "effects": effects,
                }
            )

    # Flatten knowledge_graph.json across ALL 361 WHO points
    kg_indications: list[dict[str, Any]] = []
    for code, inds in sorted(acukg["indications"].items()):
        for ind in inds:
            kg_indications.append(
                {
                    "code": code,
                    "indication_en": ind,
                    "indication_ko": translate_indication(ind),
                    "source": "AcuKG",
                }
            )

    kg_actions: list[dict[str, Any]] = []
    for code, acts in sorted(acukg["actions"].items()):
        for verb, target in acts:
            kg_actions.append(
                {"code": code, "action_verb": verb, "target": target, "source": "AcuKG"}
            )

    kg_anatomy: list[dict[str, Any]] = []
    for code, rels in sorted(acukg["anatomy"].items()):
        kg_anatomy.extend(rels)

    kg_pubmed: list[dict[str, Any]] = []
    for code, pms in sorted(acukg["pubmed"].items()):
        kg_pubmed.extend(pms)

    kg = {
        "indications": kg_indications,
        "actions": kg_actions,
        "anatomical_relations": kg_anatomy,
        "pubmed_evidence": kg_pubmed,
    }
    return extended_points, kg, acukg["near_pairs"]


def build_who_extra_points() -> list[dict[str, Any]]:
    """All remaining WHO 48 standard Extra Points (skipping 5 already in upper/lower)."""
    existing: set[str] = set()
    for fn in ("body_points_upper.json", "body_points_lower.json"):
        for pt in json.loads((DATA_DIR / fn).read_text(encoding="utf-8")):
            existing.add(pt["code"])

    # (code, name_ko, hanja, name_en, region, view, x, y, side, loc, summary, [(sym, rel, detail)])
    specs = [
        ("EX-HN1", "사신총", "四神聰", "Sishencong", "head_top", "head_face", 0.50, 0.11, "bilateral", "백회(GV20) 전후좌우 각 1촌 네 지점", "불면증, 두통, 어지럼증, 기억력·집중력 보조 경외기혈", [("insomnia", 3, "백회와 병용해 불면·신경쇠약 완화"), ("headache", 3, "정수리 두통 및 어지럼증 완화")]),
        ("EX-HN2", "당양", "當陽", "Dangyang", "head_top", "head_face", 0.39, 0.25, "bilateral", "동공 수직선상 앞머리카락 경계 위로 1촌", "앞머리 두통, 어지럼증, 비염·코막힘 완화", [("headache", 2, "전두부 두통 완화"), ("nasal_congestion", 2, "코막힘 완화")]),
        ("EX-HN4", "어요", "魚腰", "Yuyao", "face", "head_face", 0.39, 0.41, "bilateral", "정면을 볼 때 동공 직상방 눈썹 정중앙 오목부", "눈의 피로, 눈꺼풀 떨림, 안구건조 완화 대표 기혈", [("eye_fatigue", 3, "안구 피로와 눈꺼풀 경련 완화")]),
        ("EX-HN6", "이첨", "耳尖", "Erjian", "ear", "ear_lateral", 0.48, 0.08, "bilateral", "귀를 앞으로 접었을 때 귓바퀴 최상단 정점", "눈 충혈, 편두통, 발열, 혈압 상승 안정", [("hypertension_support", 3, "상열감·혈압 상승 완화"), ("eye_fatigue", 2, "눈 충혈 완화")]),
        ("EX-HN7", "구후", "球後", "Qiuhou", "face", "head_face", 0.36, 0.50, "bilateral", "안와 하연 바깥쪽 1/4과 안쪽 3/4 경계점", "눈의 피로, 시야 흐림 및 안구 건조 보조", [("eye_fatigue", 3, "안구 주변 혈류 개선")]),
        ("EX-HN8", "상영향(비통)", "上迎香", "Shangyingxiang", "face", "head_face", 0.44, 0.56, "bilateral", "코뼈와 코연골 경계 부근 팔자주름 상단 끝", "알레르기 비염, 코막힘, 축농증 특효 경외기혈", [("nasal_congestion", 3, "비통혈로 불리며 코막힘 즉각 완화")]),
        ("EX-HN9", "내영향", "內迎香", "Neiyingxiang", "face", "head_face", 0.48, 0.60, "bilateral", "콧구멍 안쪽 점막(비연골 하단) 부위", "심한 코막힘, 열성 비염 및 눈 충혈 보조(지압은 외부 영향혈 권장)", [("nasal_congestion", 2, "비강 울혈 해소")]),
        ("EX-HN10", "취천", "聚泉", "Juquan", "face", "head_face", 0.50, 0.72, "midline", "혀 등 정중앙(구강 내 기혈)", "기침, 천식 및 구강 건조 보조", [("cough_asthma", 2, "기침·천식 보조")]),
        ("EX-HN11", "해천", "海泉", "Haiquan", "face", "head_face", 0.50, 0.73, "midline", "혀 아래 설소대 중앙(구강 내 기혈)", "구강 건조, 목마름 및 딸꾹질 보조", [("nausea_motion", 2, "딸꾹질·구역감 보조")]),
        ("EX-HN12", "금진", "金津", "Jinjin", "face", "head_face", 0.48, 0.74, "left", "혀 아래 좌측 정맥 부위", "구내염, 인후 부종 및 구토 보조", [("cough_asthma", 2, "인후 부종 보조")]),
        ("EX-HN13", "옥액", "玉液", "Yuye", "face", "head_face", 0.52, 0.74, "right", "혀 아래 우측 정맥 부위", "구내염, 갈증 및 인후 불편감 보조", [("cough_asthma", 2, "인후 불편감 보조")]),
        ("EX-HN14", "예명", "翳明", "Yiming", "neck", "body_back", 0.45, 0.14, "bilateral", "예풍(TE17)에서 뒤쪽으로 1촌, 유양돌기 하연", "불면증, 이명, 눈 피로 및 어지럼증 완화", [("insomnia", 3, "불면증과 신경 긴장 완화"), ("tinnitus_ear", 2, "이명·귀울림 완화"), ("eye_fatigue", 2, "눈 피로 개선")]),
        ("EX-HN15", "경백로", "頸百勞", "Jingbailao", "neck", "body_back", 0.48, 0.17, "bilateral", "대추(GV14) 위로 2촌, 정중선 양옆 1촌", "뒷목 뻣뻣함, 거북목, 기침 및 목 결림 완화", [("neck_shoulder_pain", 3, "뒷목 뻣뻣함과 경추 통증 완화"), ("cough_asthma", 2, "만성 기침 보조")]),
        ("EX-HN16", "안면", "安眠", "Anmian", "neck", "body_back", 0.44, 0.14, "bilateral", "예풍(TE17)과 풍지(GB20)의 정확히 중간 지점", "불면증, 두통, 어지럼증 및 스트레스 완화 대표 특효혈", [("insomnia", 3, "이름 그대로 편안한 수면을 돕는 불면증 특효 기혈"), ("stress_anxiety", 2, "불안·초조 완화"), ("headache", 2, "긴장성 두통 완화")]),

        ("EX-CA1", "자궁", "子宮", "Zigong", "abdomen", "body_front", 0.45, 0.54, "bilateral", "하복부 중극(CV3, 배꼽 아래 4촌) 양옆 3촌", "생리통, 생리불순 및 하복부 냉증 특효 경외기혈", [("menstrual_pain", 3, "자궁 순환을 돕는 생리통 대표 기혈")]),
        ("EX-CA2", "위상", "胃上", "Weishang", "abdomen", "body_front", 0.43, 0.42, "bilateral", "배꼽 위로 2촌(하완)에서 양옆 4촌", "위하수, 소화불량 및 복부 팽만 완화", [("indigestion", 2, "만성 소화불량과 복부 팽만 완화")]),
        ("EX-CA3", "삼각구", "三角灸", "Sanjiaojiu", "abdomen", "body_front", 0.47, 0.49, "bilateral", "배꼽을 정점으로 정삼각형을 그린 아래 양 꼭짓점", "냉복통, 장 산통 및 설사 보조(온열 자극)", [("diarrhea_ibs", 2, "아랫배 냉통 및 복통 완화")]),
        ("EX-CA4", "이뇨혈", "利尿穴", "Liniaoxue", "abdomen", "body_front", 0.50, 0.50, "midline", "배꼽과 치골결합 상연의 정중앙(배꼽 아래 2.5촌)", "배뇨 곤란, 빈뇨 및 하체 부종 보조", [("edema_urinary", 3, "배뇨 기능 및 부종 완화")]),
        ("EX-CA5", "기문(하복)", "氣門", "Qimen-Abdomen", "abdomen", "body_front", 0.45, 0.52, "bilateral", "관원(CV4, 배꼽 아래 3촌) 양옆 3촌", "하복부 냉증, 생리불순 및 원기 부족 보조", [("menstrual_pain", 2, "하복부 순환 보조")]),
        ("EX-CA6", "제탁", "提托", "Tituo", "abdomen", "body_front", 0.43, 0.53, "bilateral", "관원(CV4) 양옆 4촌 하복부 외측", "하복부 팽만, 생리통 및 골반 하수감 보조", [("menstrual_pain", 2, "하복부 묵직함 완화")]),

        ("EX-B1", "정천", "定喘", "Dingchuan", "upper_back", "body_back", 0.48, 0.19, "bilateral", "대추(GV14, 제7경추 아래)에서 양옆 0.5촌", "기침, 천식, 숨참 및 뒷목 결림 특효 경외기혈", [("cough_asthma", 3, "천식과 기침을 진정시키는 특효 기혈"), ("neck_shoulder_pain", 2, "목·어깨 상부 긴장 완화")]),
        ("EX-B2", "협척(화타협척)", "夾脊", "Jiaji", "upper_back", "body_back", 0.48, 0.34, "bilateral", "제1흉추부터 제5요추까지 각 척추 극돌기 아래 양옆 0.5촌(양측 34혈)", "척추 전반 통증, 요통, 등 결림 및 자율신경 조절 핵심 기혈", [("low_back_pain", 3, "척추 양옆 심부 근육 이완과 요통 완화"), ("neck_shoulder_pain", 2, "등·어깨 척추 긴장 해소")]),
        ("EX-B3", "위완하수", "胃脘下兪", "Weiwanxiashu", "upper_back", "body_back", 0.46, 0.31, "bilateral", "제8흉추 극돌기 아래 양옆 1.5촌", "위통, 소화불량, 갈증 및 췌장 대사 보조", [("gastritis_heartburn", 3, "위통·속쓰림 배후 특효혈"), ("indigestion", 2, "소화불량 완화")]),
        ("EX-B4", "비근", "痞根", "Pigen", "lower_back", "body_back", 0.43, 0.41, "bilateral", "제1요추 극돌기 아래 양옆 3.5촌", "허리 옆구리 통증, 소화 정체 및 복부 팽만 완화", [("low_back_pain", 2, "요추 상부·옆구리 통증 완화"), ("indigestion", 2, "만성 소화 정체 완화")]),
        ("EX-B5", "하극수", "下極兪", "Xiajishu", "lower_back", "body_back", 0.50, 0.45, "midline", "허리 제3요추 극돌기 바로 아래 정중선", "요통, 복통, 설사 및 배뇨 불편 완화", [("low_back_pain", 3, "요추 중앙 통증 완화"), ("diarrhea_ibs", 2, "장 기능 개선")]),

        ("EX-UE1", "주첨", "肘尖", "Zhoujian", "elbow", "body_back", 0.24, 0.37, "bilateral", "팔꿈치를 구부렸을 때 가장 뾰족하게 튀어나오는 척골 주두 정점", "팔꿈치 통증, 림프 부종 및 피부 종기 보조", [("arm_wrist_pain", 2, "팔꿈치 관절 불편감 완화")]),
        ("EX-UE2", "이백", "二白", "Erbai", "forearm", "body_front", 0.21, 0.44, "bilateral", "손목 안쪽 주름 위 4촌, 요측수근굴근건 양옆 두 지점", "전완 통증, 치질 순환 보조 및 흉부 답답함 완화", [("arm_wrist_pain", 2, "팔뚝 앞쪽 피로 완화")]),
        ("EX-UE3", "중천", "中泉", "Zhongquan", "wrist", "hand_dorsum", 0.60, 0.85, "bilateral", "손등 손목 가로주름 위 양계(LI5)와 양지(TE4) 사이 오목부", "손목 통증, 가슴 답답함 및 위통 보조", [("arm_wrist_pain", 3, "손목 관절 시큰거림 완화"), ("gastritis_heartburn", 2, "위경련 보조")]),
        ("EX-UE4", "중괴", "中魁", "Zhongkui", "finger_middle", "hand_dorsum", 0.50, 0.29, "bilateral", "중지 손등 중간 관절(PIP) 정중앙", "메스꺼움, 딸꾹질, 구토 및 치통 보조", [("nausea_motion", 2, "구역감과 딸꾹질 완화")]),
        ("EX-UE5", "대골공", "大骨空", "Dagukong", "finger_thumb", "hand_dorsum", 0.84, 0.54, "bilateral", "엄지손가락 손등 관절 가로주름 정중앙", "눈 피로, 눈 충혈 및 구토·설사 보조", [("eye_fatigue", 2, "눈 피로와 충혈 완화")]),
        ("EX-UE6", "소골공", "小骨空", "Xiaogukong", "finger_pinky", "hand_dorsum", 0.19, 0.34, "bilateral", "새끼손가락 손등 중간 관절(PIP) 정중앙", "눈 피로, 인후통 및 손가락 관절 통증 완화", [("eye_fatigue", 2, "눈 피로 보조"), ("arm_wrist_pain", 2, "손가락 뻣뻣함 완화")]),
        ("EX-UE7", "요통점", "腰痛點", "Yaotongxue", "hand_dorsum", "hand_dorsum", 0.58, 0.65, "bilateral", "손등 제2·3중수골 사이와 제4·5중수골 사이 중점 두 곳", "급성 요통(허리 삐끗함) 완화의 최대표 손등 특효 기혈", [("low_back_pain", 3, "급성 요추 염좌 시 즉각 활용하는 대표 특효 기혈")]),
        ("EX-UE8", "외노궁(낙침혈)", "外勞宮(落枕)", "Wailaogong", "hand_dorsum", "hand_dorsum", 0.59, 0.54, "bilateral", "손등 제2·3중수골 사이, 손가락 뿌리 관절에서 손목 쪽으로 0.5촌", "낙침(자고 일어난 뒤 목 안 돌아감), 어깨결림, 손 저림 특효 기혈", [("neck_shoulder_pain", 3, "낙침혈로 불리며 급성 목 뻣뻣함 완화의 최핵심 기혈"), ("arm_wrist_pain", 2, "손등·손가락 저림 완화")]),
        ("EX-UE10", "사봉", "四縫", "Sifeng", "hand_palm", "hand_palm", 0.50, 0.29, "bilateral", "검지·중지·약지·소지 손바닥 쪽 중간 관절 가로주름 정중앙(4개 지점)", "소화불량, 식욕부진, 만성 위장 허약 및 기침 완화 특효 기혈", [("indigestion", 3, "소화불량과 식욕부진 개선 대표 기혈"), ("cough_asthma", 2, "기침·가래 보조")]),

        ("EX-LE1", "관골", "髖骨", "Kuangu", "thigh", "body_front", 0.42, 0.67, "bilateral", "양구(ST34) 양옆 1.5촌(허벅지 하단 무릎 위)", "무릎 통증 및 하지 피로 완화", [("knee_leg_pain", 2, "무릎·허벅지 통증 완화")]),
        ("EX-LE2", "학정", "鶴頂", "Heding", "knee", "body_front", 0.42, 0.70, "bilateral", "무릎뼈(슬개골) 위쪽 테두리 정중앙 오목부", "무릎 관절 통증, 시큰거림 및 다리 힘 빠짐 완화 대표 기혈", [("knee_leg_pain", 3, "무릎 상부 통증 및 관절 기능 회복 대표 기혈")]),
        ("EX-LE3", "백충와", "百蟲窩", "Baichongwo", "thigh", "body_front", 0.44, 0.65, "bilateral", "혈해(SP10) 위로 1촌, 슬개골 내상연 위 3촌", "피부 가려움, 두드러기, 습진 및 무릎 통증 완화", [("skin_allergy", 3, "두드러기·가려움증 완화 대표 기혈"), ("knee_leg_pain", 2, "무릎 통증 보조")]),
        ("EX-LE4", "내슬안", "內膝眼", "Neixiyan", "knee", "body_front", 0.43, 0.72, "bilateral", "무릎을 굽혔을 때 슬개건 안쪽 오목한 보조개", "무릎 내측 관절 통증 및 부종 완화", [("knee_leg_pain", 3, "무릎 관절 통증 완화")]),
        ("EX-LE6", "담낭혈", "膽囊穴", "Dannangxue", "lower_leg", "body_front", 0.38, 0.78, "bilateral", "양릉천(GB34) 바로 아래 1~2촌 압통점", "옆구리 통증, 지방 소화불량 및 담낭 불편감 보조", [("indigestion", 2, "기름진 음식 소화불량 완화"), ("liver_detox", 2, "간담 순환 보조")]),
        ("EX-LE7", "난미혈", "闌尾穴", "Lanweixue", "lower_leg", "body_front", 0.39, 0.80, "bilateral", "족삼리(ST36) 바로 아래 약 2촌 압통점", "만성 복통, 소화불량 및 장 기능 조절(급성 충수염은 응급 수술 대상)", [("diarrhea_ibs", 2, "복통 및 장 기능 보조"), ("indigestion", 2, "소화불량 보조")]),
        ("EX-LE8", "내과첨", "內踝尖", "Neihuaijian", "ankle", "foot_dorsum", 0.28, 0.80, "bilateral", "안쪽 복사뼈 가장 높이 솟은 정점", "발목 내측 통증, 종아리 쥐 및 치통 보조", [("knee_leg_pain", 2, "발목·종아리 경련 완화")]),
        ("EX-LE9", "외과첨", "外踝尖", "Waihuaijian", "ankle", "foot_dorsum", 0.72, 0.80, "bilateral", "바깥쪽 복사뼈 가장 높이 솟은 정점", "발목 외측 피로, 종아리 쥐 및 요통 보조", [("knee_leg_pain", 2, "발목·다리 쥐 완화")]),
        ("EX-LE10", "팔풍", "八風", "Bafeng", "foot_dorsum", "foot_dorsum", 0.53, 0.25, "bilateral", "양발 발가락 사이 물갈퀴 4곳씩 총 8개 지점", "발 시림(수족냉증), 발 저림, 발등 부종 및 두통 완화 대표 기혈", [("cold_extremities", 3, "발끝 말초 혈류 촉진으로 수족냉증 완화"), ("knee_leg_pain", 2, "발 저림과 부종 완화")]),
    ]

    out: list[dict[str, Any]] = []
    for code, ko, hanja, en, reg, view, x, y, side, loc, summary, effs in specs:
        if code in existing:
            continue
        out.append(
            {
                "code": code,
                "tradition_code": "tcm_acupressure",
                "meridian_code": "EX",
                "region_code": reg,
                "name_ko": ko,
                "name_hanja": hanja,
                "name_en": en,
                "aliases": [en],
                "is_key_point": code in ("EX-HN1", "EX-HN4", "EX-HN8", "EX-HN16", "EX-CA1", "EX-B1", "EX-B2", "EX-UE7", "EX-UE8", "EX-UE10", "EX-LE2", "EX-LE10"),
                "anatomical_location": loc,
                "location_method": loc,
                "proportional_measure": f"WHO 표준 경외기혈 {code}",
                "stimulation_method": "손끝이나 지압봉으로 30초~1분간 부드럽게 지압",
                "cautions": "눈·구강·임산부 복부 등 민감 부위는 과도한 자극 금지",
                "summary": summary,
                "coordinates": [
                    {
                        "view_code": view,
                        "x": x,
                        "y": y,
                        "side": side,
                        "precision": "exact",
                        "anchor_landmark": ko,
                    }
                ],
                "effects": [
                    {"symptom_code": s, "relevance": r, "efficacy_detail": d}
                    for s, r, d in effs
                ],
            }
        )
    return out


def build_kht_345_extended() -> list[dict[str, Any]]:
    """Generate all remaining points of the 345 Koryo Hand Therapy 14 micromeridians."""
    existing_kht = json.loads((DATA_DIR / "kht_points.json").read_text(encoding="utf-8"))
    existing_codes = {p["code"] for p in existing_kht}

    # Polyline trajectories on canonical hand_palm / hand_dorsum matching taxonomy.json landmarks
    # (view, region_segments, organ_ko, sym_list, waypoints)
    kht_paths: dict[str, tuple[str, str, str, list[tuple[str, str]], list[tuple[float, float]]]] = {
        "A": ("hand_palm", "임기맥(전면 정중선)", "전면 내장기·두면부", [("indigestion", "임기맥 전면 복부·흉부·두면 조절"), ("fatigue_vitality", "원기 순환 보조")], [(0.50, 0.86), (0.50, 0.70), (0.50, 0.53), (0.50, 0.42), (0.50, 0.28), (0.50, 0.16), (0.50, 0.05)]),
        "B": ("hand_dorsum", "독기맥(척추·후두 정중선)", "척추·뇌·후두부", [("low_back_pain", "독기맥 척추·요추 조절"), ("neck_shoulder_pain", "경추·흉추 긴장 완화")], [(0.50, 0.86), (0.50, 0.71), (0.50, 0.56), (0.50, 0.43), (0.50, 0.21), (0.50, 0.05)]),
        "C": ("hand_palm", "폐기맥(약지 내측)", "폐·기관지·호흡기", [("cough_asthma", "폐기맥 호흡기·기침·기관지 조절"), ("common_cold", "호흡기 감기 보조")], [(0.60, 0.53), (0.63, 0.43), (0.65, 0.28), (0.66, 0.14)]),
        "D": ("hand_dorsum", "대장기맥(약지 배측 외측)", "대장·두면부·상지", [("constipation", "대장기맥 장운동·배변 조절"), ("headache", "두면부·치통·비염 보조")], [(0.35, 0.14), (0.35, 0.28), (0.37, 0.44), (0.41, 0.58), (0.45, 0.35)]),
        "E": ("hand_palm", "위기맥(중지·손바닥·검지)", "위장·소화기·안면·하지", [("indigestion", "위기맥 소화기·위장 기능 조절"), ("gastritis_heartburn", "위통·속쓰림 보조")], [(0.47, 0.13), (0.46, 0.35), (0.44, 0.56), (0.43, 0.72), (0.36, 0.44), (0.34, 0.32), (0.31, 0.14)]),
        "F": ("hand_palm", "비기맥(검지 내측·손바닥)", "비장·췌장·부인과", [("indigestion", "비기맥 비위 소화·대사 조절"), ("menstrual_pain", "부인과·하복부 순환 보조")], [(0.34, 0.14), (0.36, 0.34), (0.38, 0.48), (0.41, 0.62), (0.42, 0.51)]),
        "G": ("hand_palm", "심기맥(소지 내측)", "심장·혈액순환·정신", [("palpitation_chest", "심기맥 심장 순환·두근거림 조절"), ("insomnia", "심신 안정·불면 보조")], [(0.74, 0.54), (0.78, 0.38), (0.79, 0.30), (0.81, 0.22)]),
        "H": ("hand_dorsum", "소장기맥(소지 배측)", "소장·어깨·견갑·자궁", [("neck_shoulder_pain", "소장기맥 목·어깨·견갑 통증 조절"), ("arm_wrist_pain", "상지 외측 순환 보조")], [(0.18, 0.21), (0.20, 0.34), (0.23, 0.48), (0.32, 0.52), (0.43, 0.25)]),
        "I": ("hand_dorsum", "방광기맥(중지·손등 양옆·소지)", "방광·척추 양옆 배수혈·하지", [("low_back_pain", "방광기맥 척추 배수혈·요통 조절"), ("edema_urinary", "방광·배뇨 순환 보조")], [(0.46, 0.16), (0.45, 0.40), (0.44, 0.58), (0.44, 0.76), (0.34, 0.62), (0.22, 0.44), (0.20, 0.22)]),
        "J": ("hand_palm", "신기맥(소지 외측·손바닥 하부)", "신장·원기·부종·비뇨생식", [("fatigue_vitality", "신기맥 원기 보강·피로 회복"), ("edema_urinary", "신장 배설·부종 조절")], [(0.84, 0.22), (0.82, 0.34), (0.78, 0.52), (0.58, 0.74), (0.44, 0.74), (0.46, 0.54)]),
        "K": ("hand_palm", "심포기맥(약지 전면 중앙)", "심포·자율신경·스트레스", [("stress_anxiety", "심포기맥 자율신경·스트레스 조절"), ("nausea_motion", "흉복부 답답함·울렁거림 완화")], [(0.62, 0.54), (0.67, 0.42), (0.67, 0.30), (0.67, 0.13)]),
        "L": ("hand_dorsum", "삼초기맥(약지 배측 중앙)", "삼초·면역·귀·상지", [("migraine", "삼초기맥 측두·이명·상지 조절"), ("common_cold", "체온·면역 순환 보조")], [(0.33, 0.13), (0.33, 0.30), (0.33, 0.44), (0.35, 0.54)]),
        "M": ("hand_dorsum", "담기맥(중지 측면·손등·검지)", "담낭·편두통·목어깨·측면근육", [("migraine", "담기맥 편두통·측두 통증 조절"), ("neck_shoulder_pain", "승모근·목·측면 근육 이완")], [(0.46, 0.10), (0.45, 0.24), (0.56, 0.43), (0.62, 0.55), (0.65, 0.42), (0.67, 0.28), (0.68, 0.14)]),
        "N": ("hand_palm", "간기맥(검지 외측·손바닥 간 상응)", "간·피로·눈·근육·스트레스", [("liver_detox", "간기맥 간 피로·해독 순환 조절"), ("eye_fatigue", "눈 피로·스트레스 보조")], [(0.29, 0.14), (0.30, 0.26), (0.32, 0.40), (0.46, 0.60), (0.58, 0.57)]),
    }

    def infer_kht_region(sym: str, view: str, y: float) -> str:
        if sym in ("A", "B"):
            return "finger_middle" if y < 0.43 else ("hand_palm" if view == "hand_palm" else "hand_dorsum")
        if sym in ("C", "D", "K", "L"):
            return "finger_ring" if y < 0.45 else ("hand_palm" if view == "hand_palm" else "hand_dorsum")
        if sym in ("G", "H"):
            return "finger_pinky" if y < 0.47 else ("hand_palm" if view == "hand_palm" else "hand_dorsum")
        if sym in ("F", "N"):
            return "finger_index" if y < 0.45 else "hand_palm"
        if sym == "E":
            return "finger_middle" if y < 0.40 else ("finger_index" if y < 0.44 else "hand_palm")
        if sym == "I":
            return "finger_pinky" if y < 0.45 else "hand_dorsum"
        if sym == "J":
            return "finger_pinky" if y < 0.45 else "hand_palm"
        if sym == "M":
            return "finger_index" if y < 0.42 else "hand_dorsum"
        return "hand_palm" if view == "hand_palm" else "hand_dorsum"

    extended: list[dict[str, Any]] = []
    for sym, total in KHT_COUNTS.items():
        view, m_label, organ, sym_list, waypoints = kht_paths[sym]
        for num in range(1, total + 1):
            code = f"KHT-{sym}{num}"
            if code in existing_codes:
                continue
            t = (num - 1) / max(1, total - 1)
            seg_f = t * (len(waypoints) - 1)
            idx = min(int(seg_f), len(waypoints) - 2)
            frac = seg_f - idx
            nx = round(waypoints[idx][0] + (waypoints[idx + 1][0] - waypoints[idx][0]) * frac, 3)
            ny = round(waypoints[idx][1] + (waypoints[idx + 1][1] - waypoints[idx][1]) * frac, 3)
            reg = infer_kht_region(sym, view, ny)

            extended.append(
                {
                    "code": code,
                    "tradition_code": "kht",
                    "meridian_code": f"KHT-{sym}",
                    "region_code": reg,
                    "name_ko": f"{sym}{num} ({m_label} 제{num}혈)",
                    "name_hanja": None,
                    "name_en": f"KHT {sym}{num}",
                    "aliases": [f"{sym}{num}"],
                    "is_key_point": False,
                    "anatomical_location": f"고려수지침 {m_label} 유주선상 {num}/{total} 지점 ({'손바닥' if view == 'hand_palm' else '손등'} 측)",
                    "location_method": f"{sym}기맥 전체 {total}혈 중 {num}번째 비례 등분 지점(압통점 탐색 병행)",
                    "proportional_measure": f"{sym}1~{sym}{total} 구간 {num}/{total} 등분",
                    "stimulation_method": "압진봉으로 압통 반응 확인 후 서암봉·압봉 부착 또는 30초~1분 지압",
                    "cautions": "피부 상처 부위 부착 피하고 임산부는 강자극 지양",
                    "summary": f"{organ} 기능 조절에 쓰이는 고려수지침 {m_label} 제{num}혈",
                    "coordinates": [
                        {
                            "view_code": view,
                            "x": nx,
                            "y": ny,
                            "side": "bilateral",
                            "precision": "approximate",
                            "anchor_landmark": f"{sym}기맥 {num}/{total} 지점",
                        }
                    ],
                    "effects": [
                        {"symptom_code": sc, "relevance": 1, "efficacy_detail": ed}
                        for sc, ed in sym_list
                    ],
                }
            )
    return extended


def update_correspondences(near_pairs: list[tuple[str, str]]) -> list[dict[str, Any]]:
    existing = json.loads((DATA_DIR / "correspondences.json").read_text(encoding="utf-8"))
    # Keep existing non-near_acupoint curated correspondences
    curated = [c for c in existing if c.get("relation_type") != "near_acupoint"]
    seen = {(c["source_code"], c["target_code"], c["relation_type"]) for c in curated}

    ear_links = [
        ("CV12", "EAR-STOMACH", "organ_reflex", "위장", "전신 중완혈 ↔ 이혈 위(CO4)"),
        ("KHT-A12", "EAR-STOMACH", "organ_reflex", "위장", "수지침 A12 ↔ 이혈 위(CO4)"),
        ("HT7", "EAR-SHENMEN", "organ_reflex", "신경안정·불면", "전신 신문혈 ↔ 이혈 신문(TF4)"),
        ("HT7", "EAR-HEART", "organ_reflex", "심장", "전신 신문혈 ↔ 이혈 심(CO15)"),
        ("LU1", "EAR-LUNG", "organ_reflex", "폐·기관지", "전신 중부혈 ↔ 이혈 폐(CO14)"),
        ("LR14", "EAR-LIVER", "organ_reflex", "간", "전신 기문혈 ↔ 이혈 간(CO12)"),
        ("KI1", "EAR-KIDNEY", "organ_reflex", "신장", "전신 용천혈 ↔ 이혈 신(CO10)"),
        ("ST25", "EAR-LARGE-INTESTINE", "organ_reflex", "대장", "전신 천추혈 ↔ 이혈 대장(CO7)"),
        ("LI20", "EAR-INNER-NOSE", "organ_reflex", "코·비강", "전신 영향혈 ↔ 이혈 내비(TG4)"),
        ("BL1", "EAR-EYE", "organ_reflex", "눈", "전신 정명혈 ↔ 이혈 눈(LO5)"),
        ("GB20", "EAR-CERVICAL", "organ_reflex", "경추·목", "전신 풍지혈 ↔ 이혈 경추(AH13)"),
        ("GB21", "EAR-SHOULDER", "organ_reflex", "어깨", "전신 견정혈 ↔ 이혈 어깨(SF4/5)"),
        ("BL23", "EAR-LUMBOSACRAL", "organ_reflex", "요추·허리", "전신 신수혈 ↔ 이혈 요천추(AH9)"),
        ("CV4", "EAR-UTERUS", "organ_reflex", "자궁·생식기", "전신 관원혈 ↔ 이혈 자궁(TF2)"),
        ("GV20", "EAR-APEX", "organ_reflex", "두부·혈압", "전신 백회혈 ↔ 이혈 이첨(HX6/7)"),
        ("EX-HN5", "EAR-TEMPLE", "organ_reflex", "측두·편두통", "전신 태양혈 ↔ 이혈 태양(AT2)"),
        ("TE17", "EAR-INNER-EAR", "organ_reflex", "귀·평형", "전신 예풍혈 ↔ 이혈 내이(LO6)"),
        ("GB30", "EAR-SCIATIC", "organ_reflex", "좌골신경", "전신 환도혈 ↔ 이혈 좌골신경(AH6)"),
        ("EX-LE5", "EAR-KNEE", "organ_reflex", "무릎", "전신 슬안혈 ↔ 이혈 무릎(AH4)"),
    ]
    for src, tgt, rel, area, note in ear_links:
        if (src, tgt, rel) not in seen:
            curated.append(
                {
                    "source_code": src,
                    "target_code": tgt,
                    "relation_type": rel,
                    "target_organ_or_area": area,
                    "note": note,
                }
            )
            seen.add((src, tgt, rel))

    for c1, c2 in near_pairs:
        key = (c1, c2, "near_acupoint")
        if key not in seen:
            curated.append(
                {
                    "source_code": c1,
                    "target_code": c2,
                    "relation_type": "near_acupoint",
                    "target_organ_or_area": "해부학 인접 경혈",
                    "note": f"AcuKG 해부학적 인접 경혈 관계 ({c1} ↔ {c2})",
                }
            )
            seen.add(key)
    return curated


def main() -> None:
    who_ext, kg, near_pairs = build_who_extended_and_kg()
    extra_pts = build_who_extra_points()
    kht_ext = build_kht_345_extended()
    corrs = update_correspondences(near_pairs)

    (DATA_DIR / "body_points_who_extended.json").write_text(
        json.dumps(who_ext, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA_DIR / "extra_points_who.json").write_text(
        json.dumps(extra_pts, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA_DIR / "kht_points_extended.json").write_text(
        json.dumps(kht_ext, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA_DIR / "knowledge_graph.json").write_text(
        json.dumps(kg, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA_DIR / "correspondences.json").write_text(
        json.dumps(corrs, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(
        json.dumps(
            {
                "body_points_who_extended": len(who_ext),
                "extra_points_who": len(extra_pts),
                "kht_points_extended": len(kht_ext),
                "kg_indications": len(kg["indications"]),
                "kg_actions": len(kg["actions"]),
                "kg_anatomical_relations": len(kg["anatomical_relations"]),
                "kg_pubmed_evidence": len(kg["pubmed_evidence"]),
                "correspondences": len(corrs),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
