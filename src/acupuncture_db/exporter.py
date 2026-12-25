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

MAJOR_VESSEL_NERVE_POINTS_EN: dict[str, str] = {
    "ST9": "Adjacent to the carotid sinus — simultaneous bilateral pressure can trigger bradycardia, sudden hypotension, or syncope; never press firmly.",
    "GB20": "Near the suboccipital vertebral artery and medulla — avoid deep needling toward the brainstem; use gentle upward finger pressure only.",
    "GV15": "Adjacent to the medulla oblongata and cervical spinal cord — deep needling carries severe risk; limit home care to light fingertip touch.",
    "GV16": "Over the foramen magnum and medulla — deep needling is hazardous; apply only gentle superficial massage.",
    "PC6": "Directly over the median nerve — immediately reduce pressure if electric tingling radiates into the fingers.",
    "BL40": "Near the popliteal artery and tibial nerve — strong pressure or deep needling may cause hematoma or nerve irritation.",
    "LU9": "Adjacent to the radial artery pulse — avoid forceful direct compression over the vessel.",
    "HT7": "Adjacent to the ulnar artery and ulnar nerve — avoid pressure strong enough to provoke numbness or tingling.",
    "GB34": "Close to the common peroneal nerve — ease pressure immediately if numbness radiates to the dorsum of the foot.",
    "TE17": "Over the facial nerve trunk — excessive point pressure may cause facial discomfort or irritation.",
    "EX-HN5": "Over the superficial temporal artery and thin temporal bone — apply only gentle circular massage without deep force.",
}

SYMPTOM_CATEGORY_EN: dict[str, str] = {
    "근골격": "Musculoskeletal",
    "비뇨/생식": "Urogenital & Gynecology",
    "소화기": "Digestive",
    "순환기": "Cardiovascular & Circulation",
    "신경/정신": "Neurological & Mental",
    "안이비인후": "Eyes, ENT & Dental",
    "전신/면역": "Systemic & Immunity",
    "호흡기": "Respiratory",
}

RX_ROLE_EN: dict[str, str] = {
    "기본": "Foundation",
    "기본방": "Core Base",
    "뇌혈류점": "Cerebral Flow",
    "마무리": "Closing Point",
    "발반사구": "Foot Reflex",
    "배혈": "Supporting",
    "상응점": "Correspondence",
    "수지침": "KHT Hand",
    "실면부": "Sleep Zone",
    "원위혈": "Distal Point",
    "응급점": "Acute Relief",
    "이혈": "Auricular",
    "전신주혈": "Primary Body",
    "주혈": "Primary",
    "특효혈": "Empirical Key",
}

STIMULATION_EN_BY_TRADITION: dict[str, str] = {
    "tcm_acupressure": "Apply steady, comfortable thumb or fingertip pressure for 30 seconds to 2 minutes (5-second hold/release cycles) bilaterally.",
    "kht": "Apply gentle micro-pellet (pressure pellet) or fingertip stimulation on the corresponding hand point for 1–2 minutes; keep pellets on for up to 4–6 hours.",
    "foot_reflexology": "Warm the foot first, then glide or press the reflex zone with the thumb pad or reflexology stick for 1–2 minutes at comfortable intensity.",
    "auricular": "Gently press with a cotton swab, fingertip, or ear seed patch for 30–60 seconds; rotate or remove patches within 3–4 days.",
}

# Sex-specific anatomical & KHT clinical guidance (location coordinates are identical by proportional measure)
SEX_GUIDANCE_BY_POINT: dict[str, dict[str, str]] = {
    "KHT-A1": {
        "male_ko": "남성: 회음·전립선·요도 하단 상응점. 남성 제1기본방(A1·A3·A8·A12·A16) 기점이며 한 손 우선 시 왼손(양손 병행 권장).",
        "male_en": "Male: Corresponds to perineum, prostate, and urethra. Starting point of KHT Male Basic Formula (A1·A3·A8·A12·A16); left hand primary if unilateral (bilateral recommended).",
        "female_ko": "여성: 회음·외음부·하초 상응점. 여성 제1기본방(A1·A5·A6·A8·A12·A16) 기점이며 한 손 우선 시 오른손(양손 병행 권장, 임신 중 강자극 금기).",
        "female_en": "Female: Corresponds to perineum and pelvic floor. Starting point of KHT Female Basic Formula (A1·A5·A6·A8·A12·A16); right hand primary if unilateral (avoid strong stimulation in pregnancy).",
    },
    "KHT-A3": {
        "male_ko": "남성 핵심: 방광·전립선·배뇨 조절을 위한 남성 제1기본방(A1·A3·A8·A12·A16) 핵심 혈자리.",
        "male_en": "Male Key Point: Core point in KHT Male Basic Formula (A1·A3·A8·A12·A16) for bladder, prostate, and urinary support.",
        "female_ko": "여성: 방광 기모혈(배뇨 조절). 여성 제1기본방에서는 A3 대신 자궁 상응점인 A5·A6을 주로 사용합니다.",
        "female_en": "Female: Bladder Alarm-Mu point for urinary comfort. KHT Female Basic Formula emphasizes A5 and A6 (uterus) instead of A3.",
    },
    "KHT-A4": {
        "male_ko": "남성: 단전(관원)·소장 기모혈 — 하복부 원기 보강 및 정력·배변 순환 보조.",
        "male_en": "Male: Lower Dantian / Small Intestine Alarm-Mu for lower abdominal vitality and bowel balance.",
        "female_ko": "여성 핵심: 자궁·하복부 중심 상응점. A4에서 좌우 양옆 4~5mm 지점이 양측 난소 상응 부위에 해당합니다 (임신 중 강자극 금기).",
        "female_en": "Female Key Point: Central uterus correspondence; 4–5 mm lateral on both sides of A4 corresponds to the ovaries (contraindicated for strong stimulation during pregnancy).",
    },
    "KHT-A5": {
        "male_ko": "남성: 삼초 기모혈(석문) — 하복부 수분 대사 및 부종 조절 보조.",
        "male_en": "Male: Triple Energizer Alarm-Mu for lower abdominal fluid metabolism.",
        "female_ko": "여성 핵심: 여성 제1기본방(A1·A5·A6·A8·A12·A16)의 핵심 자궁·하복부 보온 혈자리 (임신 중 강자극 금기).",
        "female_en": "Female Key Point: Core point in KHT Female Basic Formula (A1·A5·A6·A8·A12·A16) for uterine warmth and pelvic circulation (avoid during pregnancy).",
    },
    "KHT-A6": {
        "male_ko": "남성: 기해·부신 상응점 — 원기 회복 및 하복부 냉증 완화.",
        "male_en": "Male: Qihai / adrenal correspondence for vitality and abdominal warmth.",
        "female_ko": "여성 핵심: 여성 제1기본방(A1·A5·A6·A8·A12·A16)의 핵심 자궁·하복부 순환 및 생리통 완화 혈자리 (임신 중 강자극 금기).",
        "female_en": "Female Key Point: Core point in KHT Female Basic Formula (A1·A5·A6·A8·A12·A16) for pelvic warmth and menstrual comfort (avoid during pregnancy).",
    },
    "CV17": {
        "male_ko": "남성 취혈 기준: 양쪽 유두를 연결한 선과 앞정중선(흉골)이 만나는 제4늑간 높이.",
        "male_en": "Male Landmark: Midpoint between the nipples on the anterior midline (level with the 4th intercostal space).",
        "female_ko": "여성 취혈 기준: 유두 위치 변동이 크므로 흉골의 제4늑간(갈비뼈 4~5번 사이) 수평선과 앞정중선 교차점으로 정확히 취혈합니다.",
        "female_en": "Female Landmark: Locate strictly by skeletal anatomy at the 4th intercostal space on the anterior midline rather than nipple height.",
    },
    "ST17": {
        "male_ko": "남성: 제4늑간 유두 중앙(취혈 기준점, 침·뜸 금기).",
        "male_en": "Male: Center of the nipple at the 4th intercostal space (anatomical landmark only; contraindicated for needling/moxa).",
        "female_ko": "여성: 유방 중심부 기준점 — 흉부 취혈 시 골격(제4늑간)을 기준으로 삼으며 직접 침·강압 금지.",
        "female_en": "Female: Anatomical reference point only — use the 4th intercostal rib landmark and avoid direct needling or forceful pressure.",
    },
    "ST18": {
        "male_ko": "남성: 유두 바로 아래 제5늑간 부위.",
        "male_en": "Male: Directly below the nipple in the 5th intercostal space.",
        "female_ko": "여성: 유방 하연(밑주름) 제5늑간 부위 — 수유·유선 순환 보조 시 부드럽게 지압하며 깊은 자침 금지(기흉 주의).",
        "female_en": "Female: At the inframammary crease in the 5th intercostal space — use gentle superficial touch only (avoid deep needling due to pneumothorax risk).",
    },
}

RX_SEX_FOCUS: dict[str, str] = {
    "RX-KHT-BASIC-MALE": "male",
    "RX-KHT-BASIC-FEMALE": "female",
    "RX-KHT-MENSTRUAL": "female",
    "RX-TCM-MENSTRUAL": "female",
}

# Anatomical target organs & body systems plotted on the translucent 오장육부 body_organs map
EFFECT_ORGANS: list[dict[str, Any]] = [
    {
        "code": "brain_nerve",
        "name_ko": "뇌 · 자율신경",
        "short_ko": "뇌·신경",
        "category": "두부·신경",
        "name_en": "Brain & Autonomic Nerves",
        "short_en": "Brain & Nerve",
        "category_en": "Neurological",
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
        "name_en": "Eyes & Vision",
        "short_en": "Eyes",
        "category_en": "Sensory / ENT",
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
        "name_en": "Nose & Sinuses",
        "short_en": "Nose & Sinus",
        "category_en": "Respiratory / ENT",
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
        "name_en": "Ears & Balance",
        "short_en": "Ears",
        "category_en": "Sensory / ENT",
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
        "name_en": "Teeth & Jaw (TMJ)",
        "short_en": "Jaw & Teeth",
        "category_en": "Dental / ENT",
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
        "name_en": "Neck & Shoulders",
        "short_en": "Neck & Shoulder",
        "category_en": "Musculoskeletal",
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
        "name_en": "Lungs & Bronchi",
        "short_en": "Lungs",
        "category_en": "Zang Organ (Lung)",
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
        "name_en": "Heart & Circulation",
        "short_en": "Heart",
        "category_en": "Zang Organ (Heart)",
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
        "name_en": "Liver & Gallbladder",
        "short_en": "Liver & GB",
        "category_en": "Zang-Fu (Liver/GB)",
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
        "name_en": "Stomach",
        "short_en": "Stomach",
        "category_en": "Fu Organ (Stomach)",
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
        "name_en": "Spleen & Pancreas",
        "short_en": "Spleen/Pancreas",
        "category_en": "Zang Organ (Spleen)",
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
        "name_en": "Kidneys & Bladder",
        "short_en": "Kidney/Bladder",
        "category_en": "Zang-Fu (Kidney)",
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
        "name_en": "Small Intestine",
        "short_en": "Small Intestine",
        "category_en": "Fu Organ (SI)",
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
        "name_en": "Large Intestine (Colon)",
        "short_en": "Colon",
        "category_en": "Fu Organ (LI)",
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
        "name_en": "Lower Back & Spine",
        "short_en": "Spine & Back",
        "category_en": "Musculoskeletal",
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
        "name_en": "Pelvis & Uterus",
        "short_en": "Pelvis/Uterus",
        "category_en": "Reproductive",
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
        "name_en": "Arms, Wrists & Hands",
        "short_en": "Arms & Hands",
        "category_en": "Upper Limb",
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
        "name_en": "Knees, Legs & Feet",
        "short_en": "Knees & Legs",
        "category_en": "Lower Limb",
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
        "name_en": "Systemic Immunity & Skin",
        "short_en": "Immunity/Skin",
        "category_en": "Systemic",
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
    sym_names_en_by_organ: dict[str, list[str]] = {}

    for ef in detail.get("effects", []):
        sc = ef["symptom_code"]
        rel = int(ef.get("relevance", 1))
        sname = ef.get("symptom_name_ko", sc)
        sname_en = ef.get("symptom_name_en") or sc.replace("_", " ").title()
        primaries = SYMPTOM_PRIMARY_ORGAN.get(sc, [])
        for idx, ocode in enumerate(primaries):
            weight = rel * (10 if idx == 0 else 5)
            scores[ocode] = scores.get(ocode, 0) + weight
            lst = sym_names_by_organ.setdefault(ocode, [])
            if sname not in lst:
                lst.append(sname)
            lst_en = sym_names_en_by_organ.setdefault(ocode, [])
            if sname_en not in lst_en:
                lst_en.append(sname_en)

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
        sym_names_en_by_organ.setdefault(eo, ["Spleen & Pancreas Digestion"])
    elif hint:
        if hint in scores:
            scores[hint] += 18 if hint == "spleen_pancreas" else 5
        elif hint == "spleen_pancreas":
            scores[hint] = 16
            sym_names_by_organ.setdefault(hint, ["비위 소화·대사"])
            sym_names_en_by_organ.setdefault(hint, ["Digestive & Metabolic Balance"])

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
    out: list[dict[str, Any]] = []
    for ocode, sc_val in ranked:
        meta = organ_meta[ocode]
        out.append(
            {
                "organ_code": ocode,
                "organ_name_ko": meta["name_ko"],
                "short_ko": meta["short_ko"],
                "organ_name_en": meta["name_en"],
                "short_en": meta["short_en"],
                "score": sc_val,
                "symptoms": sym_names_by_organ.get(ocode, [])[:3],
                "symptoms_en": sym_names_en_by_organ.get(ocode, [])[:3],
            }
        )
    return out


def build_safety_profile(
    code: str,
    tradition_code: str,
    region_code: str,
    base_caution: str | None = None,
) -> dict[str, Any]:
    """Return structured safety, side-effects, contraindications, and precautions (KO & EN)."""
    side_effects: list[str] = []
    contraindications: list[str] = []
    precautions: list[str] = []
    side_effects_en: list[str] = []
    contraindications_en: list[str] = []
    precautions_en: list[str] = []
    risk_level = "low"

    if base_caution and base_caution.strip():
        precautions.append(base_caution.strip())

    # 1. High-risk anatomical / clinical rules
    if code in PREGNANCY_CONTRAINDICATED:
        risk_level = "high"
        contraindications.append("임산부 금기(자궁 수축·유산/조산 유발 우려가 보고된 혈자리)")
        side_effects.append("임신 중 강한 자극 시 하복부 수축감 또는 불편감 유발 가능")
        contraindications_en.append("Contraindicated during pregnancy (reported risk of stimulating uterine contractions).")
        side_effects_en.append("Strong stimulation during pregnancy may provoke lower-abdominal cramping or uterine contractions.")

    if code in PNEUMOTHORAX_RISK_POINTS:
        risk_level = "high"
        side_effects.append("심부 침술 시 기흉(폐 천공) 및 흉막 자극 위험이 보고된 흉·배부 영역")
        precautions.append("가정에서는 피부 표면의 부드러운 손지압·온찜질만 안전하게 시행")
        side_effects_en.append("Thoracic/dorsal region with documented risk of pneumothorax or pleural injury under deep needling.")
        precautions_en.append("For home care, use only gentle superficial finger acupressure or warm compresses.")

    if code in PERIORBITAL_POINTS:
        risk_level = "high"
        side_effects.append("안구 직접 압박 또는 심부 침 자극 시 안와 내 출혈·멍·안구 손상 위험")
        contraindications.append("급성 안질환·안과 수술 직후 직접 자극 금지")
        precautions.append("눈알(안구)을 절대 누르지 말고 눈 주위 뼈 가장자리만 부드럽게 압박")
        side_effects_en.append("Direct pressure on the eyeball or deep needling risks orbital hematoma, bruising, or ocular injury.")
        contraindications_en.append("Avoid direct stimulation with acute eye infections or recent ophthalmic surgery.")
        precautions_en.append("Never press the eyeball itself; apply gentle pressure only along the bony orbital rim.")

    if code in MAJOR_VESSEL_NERVE_POINTS:
        if risk_level != "high":
            risk_level = "high" if code in ("ST9", "GV15", "GV16", "GB20") else "moderate"
        side_effects.append(MAJOR_VESSEL_NERVE_POINTS[code])
        side_effects_en.append(MAJOR_VESSEL_NERVE_POINTS_EN[code])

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
        side_effects_en.extend([
            "Micro-needling may cause localized minor bleeding, bruising, or brief stinging.",
            "Excessive stimulation, fasting, or severe fatigue may trigger vasovagal dizziness, cold sweat, or nausea.",
            "Prolonged wear of pressure pellets can cause contact dermatitis, redness, or skin irritation.",
        ])
        contraindications_en.extend([
            "Do not stimulate over infected, lacerated, eczematous, or burned skin on the hand.",
            "Individuals with diabetic peripheral neuropathy, bleeding disorders, or anticoagulant therapy should use non-invasive acupressure rather than needling.",
        ])
        precautions_en.extend([
            "Always use single-use sterile hand needles and alcohol skin disinfection when needling.",
            "Remove adhesive pressure pellets after 4–6 hours to let the skin recover.",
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
            contraindications_en.append("Avoid leg massage if deep vein thrombosis (DVT) or acute phlebitis is suspected.")
        precautions.append("지압은 1회 30초~2분 내외, '시원하게 뻐근한' 적정 강도 유지")
        side_effects_en.extend([
            "Excessive finger pressure may cause localized bruising, myofascial soreness, or temporary tenderness.",
            "Acupuncture rarely reports vasovagal dizziness, minor subcutaneous bleeding, or infection if non-sterile.",
        ])
        contraindications_en.extend([
            "Avoid deep pressure if taking anticoagulants, having bleeding disorders, or over infection, swelling, or fractures.",
        ])
        precautions_en.append("Keep acupressure to 30 seconds–2 minutes per point at a comfortable 'firm-yet-pleasant' intensity.")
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
        side_effects_en.extend([
            "Overly forceful pressure can irritate the plantar fascia, cause local bruising, or leave brief post-session fatigue.",
            "Strong foot massage within 30 minutes after a heavy meal may cause digestive discomfort.",
        ])
        contraindications_en.extend([
            "Contraindicated in diabetic foot neuropathy/ulcers, acute gout flare, DVT, or acute ankle sprain/fracture.",
            "Avoid stiff reflexology sticks during acute plantar fasciitis flares.",
        ])
        precautions_en.append("Drink warm water after foot reflexology to support hydration and comfort.")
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
        side_effects_en.extend([
            "Ear cartilage has limited blood supply; non-sterile needling or prolonged excessive pressure risks auricular perichondritis.",
            "Long-term ear-seed adhesives can cause contact dermatitis, itching, or irritation near the ear canal.",
        ])
        contraindications_en.extend([
            "Do not apply ear seeds or patches over open skin wounds, otitis externa, frostbite, or eczema.",
        ])
        precautions_en.extend([
            "Prevent patches from slipping into the ear canal and remove/rotate within 3–4 days.",
            "Because auricular skin and cartilage are thin, stimulate gently with a fingertip or cotton swab.",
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
        "side_effects_en": dedup(side_effects_en),
        "contraindications_en": dedup(contraindications_en),
        "precautions_en": dedup(precautions_en),
    }


def _enrich_point_english(detail: dict[str, Any]) -> None:
    """Add natural, self-contained English summary, location, effect, and role labels."""
    trad_en = detail.get("tradition_name_en") or detail["tradition_code"]
    merid_en = detail.get("meridian_name_en") or detail["meridian_code"]
    reg_en = detail.get("region_name_en") or detail["region_code"]

    # Enrich each effect with English category and clean English detail
    top_syms_en: list[str] = []
    for ef in detail.get("effects", []):
        ef["category_en"] = SYMPTOM_CATEGORY_EN.get(ef.get("category", ""), "General")
        sname_en = ef.get("symptom_name_en") or ef["symptom_code"].replace("_", " ").title()
        if sname_en not in top_syms_en:
            top_syms_en.append(sname_en)
        rel = int(ef.get("relevance", 1))
        rel_phrase = "Primary clinical target" if rel == 3 else "Key supportive target" if rel == 2 else "Adjunctive reference target"
        ef["efficacy_detail_en"] = f"{rel_phrase} for {sname_en.lower()} along the {merid_en}."

    # Enrich English summary from clinical indications + top symptoms
    top_inds_en = [ind["indication_en"] for ind in detail.get("indications", [])[:4] if ind.get("indication_en")]
    focus_items = top_syms_en[:3] or top_inds_en[:3]
    if focus_items:
        focus_str = ", ".join(focus_items)
        detail["summary_en"] = f"{trad_en} point on the {merid_en} ({reg_en}), commonly used for {focus_str}."
    else:
        detail["summary_en"] = f"{trad_en} point located along the {merid_en} in the {reg_en} region."

    # Enrich English anatomical location using UBERON/SNOMED-CT relations when available
    anat_rels = detail.get("anatomical_relations", [])
    if anat_rels:
        anat_phrases = [
            f"{ar['relation_detail']} {ar['anatomy_name']}"
            for ar in anat_rels[:4]
            if ar.get("anatomy_name")
        ]
        detail["anatomical_location_en"] = (
            f"Located in the {reg_en} region along the {merid_en} — " + "; ".join(anat_phrases) + "."
        )
    else:
        coords = detail.get("coordinates", [])
        view_en = coords[0].get("view_name_en", reg_en) if coords else reg_en
        side = coords[0].get("side", "bilateral") if coords else "bilateral"
        side_txt = "left side" if side == "left" else "right side" if side == "right" else "midline" if side == "midline" else "bilateral"
        detail["anatomical_location_en"] = (
            f"{merid_en} point in the {reg_en} area ({view_en}, {side_txt}). See the interactive atlas marker for exact placement."
        )

    detail["stimulation_method_en"] = STIMULATION_EN_BY_TRADITION.get(
        detail["tradition_code"],
        "Apply gentle, steady finger acupressure for 30–60 seconds.",
    )

    # Enrich correspondence relation labels and prescription roles
    corr_type_en = {
        "kht_equivalent": "KHT Hand Equivalent",
        "organ_reflex": "Cross-System Organ Reflex",
        "synergistic_pair": "Synergistic Clinical Pair",
        "near_acupoint": "Adjacent Anatomical Point",
    }
    for c in detail.get("correspondences", []):
        c["relation_label_en"] = corr_type_en.get(c.get("relation_type", ""), "Related Point")
    for rx in detail.get("prescriptions", []):
        rx["role_en"] = RX_ROLE_EN.get(rx.get("role", ""), rx.get("role", "Point"))


def _enrich_prescription_english(rx: dict[str, Any], symptoms_by_code: dict[str, dict[str, Any]]) -> None:
    """Populate clean English description, protocol, cautions, and point roles for each prescription."""
    for p in rx.get("points", []):
        p["role_en"] = RX_ROLE_EN.get(p.get("role", ""), p.get("role", "Point"))

    pt_labels = [f"{p.get('name_en') or p['code']} ({p['code']})" for p in rx.get("points", [])]
    sym_labels = [
        symptoms_by_code[sc]["name_en"]
        for sc in rx.get("target_symptoms", [])
        if sc in symptoms_by_code and symptoms_by_code[sc].get("name_en")
    ]
    target_str = ", ".join(sym_labels) if sym_labels else "general wellness and balance"
    trad = rx.get("tradition_code")
    trad_label = {
        "kht": "Koryo Hand Therapy (KHT)",
        "tcm_acupressure": "WHO Standard Acupressure",
        "foot_reflexology": "Foot Reflexology",
        "auricular": "Auriculotherapy",
    }.get(trad, "4-System Integrated (Body + Hand + Foot + Ear)")

    rx["description_en"] = (
        f"{trad_label} combination targeting {target_str}, pairing {', '.join(pt_labels[:4])}"
        + (f" and {len(pt_labels) - 4} more." if len(pt_labels) > 4 else ".")
    )
    rx["protocol_en"] = {
        "kht": "Stimulate each hand point sequentially for 1–2 minutes with fingertips or pressure pellets (remove pellets after 4–6 hours).",
        "tcm_acupressure": "Press each point bilaterally in numbered order for 30–60 seconds with steady, comfortable thumb pressure.",
        "foot_reflexology": "Warm the feet first, then massage each reflex zone in sequence for 1–2 minutes; drink warm water afterward.",
        "auricular": "Gently press each auricular point with a fingertip, cotton swab, or ear seed patch for 30–60 seconds.",
    }.get(
        trad,
        "Stimulate the body, hand (KHT), foot reflex, and auricular points in numbered sequence for 30–60 seconds each.",
    )
    has_preg = any(p["code"] in PREGNANCY_CONTRAINDICATED for p in rx.get("points", []))
    rx["cautions_en"] = (
        "Contains points contraindicated during pregnancy — avoid strong stimulation if pregnant or consult a clinician."
        if has_preg
        else "Keep stimulation gentle and stop immediately if dizziness, pain, or skin irritation occurs."
    )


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


ARM_MERIDIANS = {"LU", "LI", "PC", "HT", "SI", "TE"}
FEMALE_ORGAN_OFFSETS: dict[str, tuple[float, float]] = {
    "neck_shoulder": (0.352, 0.212),
    "arms_hands": (0.232, 0.508),
    "whole_body_immune": (0.652, 0.256),
}


def _compute_female_coord(
    view_code: str,
    meridian_code: str,
    x: float,
    y: float,
    img: Any | None = None,
) -> tuple[float, float]:
    """Map calibrated male body coordinates onto the narrower-shoulder female anatomical plate."""
    fx, fy = x, y
    if view_code == "body_front":
        if meridian_code in ARM_MERIDIANS and y >= 0.20 and x < 0.38:
            fx = 0.50 - (0.50 - x) * 0.76
            fy = y + 0.015 * max(0.0, (y - 0.22) / 0.30)
        elif 0.16 <= y <= 0.22 and x < 0.45:
            fx = 0.50 - (0.50 - x) * 0.65
    elif view_code == "body_back":
        if meridian_code in ARM_MERIDIANS and y >= 0.20 and x < 0.38:
            fx = 0.50 - (0.50 - x) * 0.78
            fy = y + 0.012 * max(0.0, (y - 0.22) / 0.30)
        elif 0.16 <= y <= 0.22 and x < 0.45:
            fx = 0.50 - (0.50 - x) * 0.68

    if img is not None:
        w, h = img.size

        def is_bg(nx: float, ny: float) -> bool:
            px = min(w - 1, max(0, int(nx * w)))
            py = min(h - 1, max(0, int(ny * h)))
            r, _g, b = img.getpixel((px, py))
            return r < 32 and (b - r) >= 8

        if is_bg(fx, fy):
            step = 0.004
            for k in range(1, 20):
                moved = False
                for dx in (k * step, -k * step):
                    cand_x = fx + dx if fx < 0.50 else fx - dx
                    if 0.05 <= cand_x <= 0.95 and not is_bg(cand_x, fy):
                        fx = cand_x
                        moved = True
                        break
                if moved:
                    break

    return round(max(0.02, min(0.98, fx)), 4), round(max(0.02, min(0.98, fy)), 4)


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
    female_images: dict[str, Any] = {}
    if calibration_path and Path(calibration_path).exists():
        cal_path = Path(calibration_path)
        calibrations = json.loads(cal_path.read_text(encoding="utf-8"))
        docs_root = cal_path.parent.parent
        try:
            from PIL import Image

            for vcode in ("body_front", "body_back"):
                fem_rel = calibrations.get(vcode, {}).get("image_female")
                if fem_rel and (docs_root / fem_rel).exists():
                    female_images[vcode] = Image.open(docs_root / fem_rel).convert("RGB")
        except ImportError:
            pass

    stats = db.get_summary_stats()

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        traditions = [dict(r) for r in conn.execute("SELECT * FROM traditions ORDER BY code").fetchall()]
        meridians = [dict(r) for r in conn.execute("SELECT * FROM meridians ORDER BY tradition_code, code").fetchall()]
        symptoms = []
        for r in conn.execute("SELECT * FROM symptoms ORDER BY category, code").fetchall():
            item = dict(r)
            item["category_en"] = SYMPTOM_CATEGORY_EN.get(item.get("category", ""), "General")
            item["keywords"] = json.loads(item.pop("keywords_json") or "[]")
            symptoms.append(item)
        symptoms_by_code = {s["code"]: s for s in symptoms}

        views = []
        for r in conn.execute("SELECT * FROM body_views ORDER BY code").fetchall():
            v = dict(r)
            v["landmarks"] = json.loads(v.pop("landmarks_json") or "{}")
            cal = calibrations.get(v["code"], {})
            v["image"] = cal.get("image", f"assets/{v['code']}.jpg")
            if "image_female" in cal:
                v["image_female"] = cal["image_female"]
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
            vcode = coord["view_code"]
            cal = calibrations.get(vcode)
            if cal:
                coord["x"], coord["y"] = _apply_calibration(coord["x"], coord["y"], cal)
                if coord.get("zone_polygon"):
                    coord["zone_polygon"] = [
                        list(_apply_calibration(vx, vy, cal))
                        for vx, vy in coord["zone_polygon"]
                    ]
                if vcode in ("body_front", "body_back") and cal.get("image_female"):
                    fx, fy = _compute_female_coord(
                        vcode,
                        detail.get("meridian_code", ""),
                        coord["x"],
                        coord["y"],
                        female_images.get(vcode),
                    )
                    if fx != coord["x"] or fy != coord["y"]:
                        coord["x_female"] = fx
                        coord["y_female"] = fy
        detail["safety"] = build_safety_profile(
            code=detail["code"],
            tradition_code=detail["tradition_code"],
            region_code=detail["region_code"],
            base_caution=detail.get("cautions"),
        )
        detail["target_organs"] = compute_target_organs(detail)
        _enrich_point_english(detail)
        if code in SEX_GUIDANCE_BY_POINT:
            detail["sex_guidance"] = SEX_GUIDANCE_BY_POINT[code]
        points_map[code] = detail

    prescriptions = db.list_prescriptions()
    for rx in prescriptions:
        _enrich_prescription_english(rx, symptoms_by_code)
        rx["sex_focus"] = RX_SEX_FOCUS.get(rx["code"], "all")

    organ_cal = calibrations.get("body_organs", {})
    effect_organs = []
    for o in EFFECT_ORGANS:
        ox, oy = _apply_calibration(o["x"], o["y"], organ_cal)
        item = {**o, "x": ox, "y": oy}
        if o["code"] in FEMALE_ORGAN_OFFSETS:
            item["x_female"], item["y_female"] = FEMALE_ORGAN_OFFSETS[o["code"]]
        effect_organs.append(item)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stats": stats,
        "traditions": traditions,
        "views": views,
        "organ_view": {
            "image": organ_cal.get("image", "assets/body_organs.jpg"),
            "image_female": organ_cal.get("image_female", "assets/body_organs_female.jpg"),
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
