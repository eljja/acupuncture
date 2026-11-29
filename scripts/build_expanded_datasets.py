"""Ingest authoritative open datasets (WHO/Wikipedia, AcuKG, 3D Atlas) and expand KHT/EX datasets.

Generates/updates:
  - data/kht_points.json               (normalizes curated KHT homunculus finger coordinates)
  - data/body_points_who_extended.json (all remaining WHO 361 meridian points, de-overlapped)
  - data/extra_points_who.json         (all remaining WHO 48 extra points)
  - data/kht_points_extended.json      (all remaining KHT 345 points via piecewise anchor interpolation)
  - data/knowledge_graph.json          (AcuKG indications with strict word-boundary Korean translation, actions, UBERON/SNOMED, PubMed)
  - data/correspondences.json          (expanded body <-> hand <-> foot <-> ear + AcuKG near_acupoint graph)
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

WHO_COUNTS: dict[str, int] = {
    "LU": 11, "LI": 20, "ST": 45, "SP": 21, "HT": 9, "SI": 19,
    "BL": 67, "KI": 27, "PC": 9, "TE": 23, "GB": 44, "LR": 14,
    "CV": 24, "GV": 28,
}

KHT_COUNTS: dict[str, int] = {
    "A": 33, "B": 27, "C": 13, "D": 22, "E": 45, "F": 22, "G": 15,
    "H": 14, "I": 39, "J": 38, "K": 15, "L": 12, "M": 32, "N": 18,
}

PREFIX_ALIASES = {
    "HE": "HT", "SJ": "TE", "TW": "TE", "RN": "CV", "REN": "CV",
    "DU": "GV", "LV": "LR", "UB": "BL", "P": "PC", "L": "LU", "LL": "LI",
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


# Exact phrase translations checked FIRST (case-insensitive) for high precision
EXACT_INDICATION_KO: dict[str, tuple[str, str]] = {
    "outer canthus pain": ("eye_fatigue", "눈꼬리(외안각) 통증"),
    "inner canthus pain": ("eye_fatigue", "눈 앞머리(내안각) 통증"),
    "hemiplegia": ("fatigue_vitality", "반신마비·편마비 회복 보조"),
    "glossoplegia": ("toothache_jaw", "혀 마비·언어 장애 보조"),
    "epilepsy": ("headache", "간질·경련 발작 보조"),
    "hypochondrium pain": ("liver_detox", "옆구리 통증·협통"),
    "hypochondrium fullness": ("liver_detox", "옆구리 그득함·간담 울체"),
    "hernia": ("diarrhea_ibs", "탈장·하복부 산통 보조"),
    "cardiac pain": ("palpitation_chest", "심장통·흉통"),
    "nocturnal emission": ("fatigue_vitality", "유정·신허 증상"),
    "dysuria": ("edema_urinary", "배뇨곤란·소변불리"),
    "mental disorder": ("stress_anxiety", "정신·신경 안정 보조"),
    "impotence": ("fatigue_vitality", "발기부전·원기 저하"),
    "muscular atrophy": ("knee_leg_pain", "근위축·근력 저하"),
    "low extremity motor impairment": ("knee_leg_pain", "하지 운동장애·보행 불편"),
    "low extremity pain": ("knee_leg_pain", "하지(다리) 통증"),
    "low extremity numbness": ("knee_leg_pain", "하지(다리) 저림"),
    "low extremity paralysis": ("knee_leg_pain", "하지 마비·무력감"),
    "mastitis": ("palpitation_chest", "유선염·유방 통증"),
    "scrofula": ("neck_shoulder_pain", "경부 림프절 종대·결핵성 임파선염 보조"),
    "back stiffness": ("low_back_pain", "등·척추 뻣뻣함"),
    "rhinorrhea": ("nasal_congestion", "콧물·비루"),
    "infantile convulsion": ("stress_anxiety", "소아 경풍·경련 보조"),
    "mouth deviation": ("toothache_jaw", "구안와사·입 돌아감"),
    "cheek swelling": ("toothache_jaw", "볼 부음·안면 부종"),
    "face paralysis": ("toothache_jaw", "안면 신경 마비"),
    "face swelling": ("edema_urinary", "안면 부종·얼굴 붓기"),
    "beriberi": ("knee_leg_pain", "각기·하지 무력감"),
    "anorexia": ("indigestion", "식욕부진"),
    "hemorrhoids": ("constipation", "치질·항문 순환 장애"),
    "thigh pain": ("knee_leg_pain", "허벅지 통증"),
    "hemoptysis": ("cough_asthma", "각혈·기침"),
    "low abdomen pain": ("diarrhea_ibs", "하복부 통증·아랫배 통증"),
    "malaria": ("common_cold", "한열왕래·오한발열"),
    "goiter": ("neck_shoulder_pain", "갑상선 종대·목 앞 부종"),
    "blood spitting": ("cough_asthma", "객혈·폐열 기침"),
    "night sweat": ("fatigue_vitality", "도한·식은땀"),
    "swallow difficulty": ("cough_asthma", "연하곤란·삼킴 불편"),
    "pain": ("fatigue_vitality", "국소 통증 완화"),
    "convulsion": ("stress_anxiety", "경련·근육 떨림"),
    "ophthalmalgia": ("eye_fatigue", "안구 통증"),
    "arm motor impairment": ("arm_wrist_pain", "상지(팔) 운동장애"),
    "consciousness loss": ("dizziness", "의식 저하·실신 각성 보조"),
    "irritability": ("stress_anxiety", "짜증·신경과민·화병"),
    "backache": ("low_back_pain", "등·허리 통증"),
    "voice sudden hoarseness": ("cough_asthma", "갑작스러운 쉰 목소리"),
    "voice sudden loss": ("cough_asthma", "실음·목소리 잠김"),
    "aphasia": ("headache", "실어증·언어 장애 보조"),
    "tongue stiffness": ("toothache_jaw", "혀 뻣뻣함"),
    "apoplexy": ("dizziness", "중풍·뇌졸중 후유증 회복 보조"),
    "amenorrhea": ("menstrual_pain", "무월경·생리불순"),
    "insufficient lactation": ("palpitation_chest", "유즙 부족·산후 유선 순환"),
    "gum swelling": ("toothache_jaw", "잇몸 부음·치은염"),
    "dorsum of foot swelling": ("knee_leg_pain", "발등 부종"),
    "tidal fever": ("common_cold", "조열·오후 열감"),
    "syncope": ("dizziness", "실신·어지럼증"),
    "coma": ("dizziness", "혼수·의식 저하 응급 보조"),
    "prolapse of rectum": ("constipation", "탈항·직장 하수"),
    "rectal prolapse": ("constipation", "탈항·직장 하수"),
    "uterus prolapse": ("menstrual_pain", "자궁하수·골반 저하"),
    "uterine bleeding": ("menstrual_pain", "부정출혈·자궁 출혈 보조"),
    "irregular menstruation": ("menstrual_pain", "생리불순"),
    "dysmenorrhea": ("menstrual_pain", "생리통"),
    "eyelid twitching": ("eye_fatigue", "눈꺼풀 떨림"),
    "eyelid ptosis": ("eye_fatigue", "안검하수·눈꺼풀 처짐"),
    "red eye": ("eye_fatigue", "눈 충혈"),
    "eye redness": ("eye_fatigue", "눈 충혈"),
    "eye pain": ("eye_fatigue", "안구 통증"),
    "dry eye": ("eye_fatigue", "안구건조"),
    "blurred vision": ("eye_fatigue", "시야 흐림"),
    "myopia": ("eye_fatigue", "근시·시력 피로"),
    "optic atrophy": ("eye_fatigue", "시신경 위축 보조"),
    "night blindness": ("eye_fatigue", "야맹증·시력 저하 보조"),
    "torticollis": ("neck_shoulder_pain", "사경·낙침(목 뻣뻣함)"),
    "stiff neck": ("neck_shoulder_pain", "뒷목 뻣뻣함·거북목"),
    "neck rigidity": ("neck_shoulder_pain", "목 경직·뻣뻣함"),
    "shoulder and back pain": ("neck_shoulder_pain", "어깨·등 통증"),
    "upper extremity paralysis": ("arm_wrist_pain", "상지 마비·팔 무력감"),
    "upper extremity pain": ("arm_wrist_pain", "상지(팔) 통증"),
    "finger numbness": ("arm_wrist_pain", "손가락 저림"),
    "wrist pain": ("arm_wrist_pain", "손목 통증"),
    "elbow pain": ("arm_wrist_pain", "팔꿈치 통증"),
    "lumbar pain": ("low_back_pain", "요통·허리 통증"),
    "lumbago": ("low_back_pain", "요통·허리 통증"),
    "sacral pain": ("low_back_pain", "천골·꼬리뼈 통증"),
    "sciatica": ("low_back_pain", "좌골신경통"),
    "knee pain": ("knee_leg_pain", "무릎 통증"),
    "ankle pain": ("knee_leg_pain", "발목 통증"),
    "heel pain": ("knee_leg_pain", "발뒤꿈치 통증"),
    "calf cramp": ("knee_leg_pain", "종아리 쥐·경련"),
    "spasm": ("knee_leg_pain", "근육 경련·쥐"),
    "palpitation": ("palpitation_chest", "가슴 두근거림"),
    "angina pectoris": ("palpitation_chest", "협심증·흉통 보조"),
    "chest tightness": ("palpitation_chest", "가슴 답답함"),
    "shortness of breath": ("cough_asthma", "숨참·호흡곤란"),
    "wheezing": ("cough_asthma", "천명·기관지 쌕쌕거림"),
    "bronchitis": ("cough_asthma", "기관지염"),
    "tonsillitis": ("cough_asthma", "편도선염·목 통증"),
    "laryngitis": ("cough_asthma", "후두염·목 쉼"),
    "pharyngitis": ("cough_asthma", "인두염·목 아픔"),
    "mumps": ("toothache_jaw", "이하선염·볼거리 부종"),
    "dental caries": ("toothache_jaw", "치통·잇몸 통증"),
    "trismus": ("toothache_jaw", "개구장애·턱 경직"),
    "gastralgia": ("gastritis_heartburn", "위통·명치 통증"),
    "gastritis": ("gastritis_heartburn", "위염"),
    "gastric ulcer": ("gastritis_heartburn", "위궤양 보조"),
    "acid regurgitation": ("gastritis_heartburn", "위산 역류·속쓰림"),
    "belching": ("indigestion", "트림·소화불량"),
    "flatulence": ("indigestion", "복부 가스·팽만"),
    "enteritis": ("diarrhea_ibs", "장염·설사"),
    "colitis": ("diarrhea_ibs", "대장염·복통"),
    "cholecystitis": ("liver_detox", "담낭염·옆구리 통증 보조"),
    "hepatitis": ("liver_detox", "간 기능 저하·간염 보조"),
    "nephritis": ("edema_urinary", "신장염·부종 보조"),
    "cystitis": ("edema_urinary", "방광염·배뇨 불편 보조"),
    "retention of urine": ("edema_urinary", "요폐·배뇨곤란"),
    "frequent urination": ("edema_urinary", "빈뇨"),
    "incontinence": ("edema_urinary", "요실금·배뇨 조절"),
    "diabetes": ("weight_appetite", "소갈·당 대사 관리 보조"),
    "hypertension": ("hypertension_support", "고혈압 관리 보조"),
    "hypotension": ("dizziness", "저혈압·어지럼증 보조"),
    "anemia": ("fatigue_vitality", "빈혈·기력 저하 보조"),
    "neurasthenia": ("insomnia", "신경쇠약·불면·피로"),
    "hysteria": ("stress_anxiety", "히스테리·정서 불안"),
    "schizophrenia": ("stress_anxiety", "정신 긴장·신경 안정 보조"),
    "amnesia": ("brain_nerve" if False else "fatigue_vitality", "건망증·기억력 저하"),
    "poor memory": ("fatigue_vitality", "기억력 저하·건망증"),
    "dementia": ("fatigue_vitality", "인지 기능 저하 보조"),
    "stroke": ("dizziness", "뇌졸중 후유증 회복 보조"),
    "heatstroke": ("common_cold", "일사병·열사병 응급 보조"),
    "sunstroke": ("common_cold", "일사병·열감"),
    "allergy": ("skin_allergy", "알레르기 반응"),
    "acne": ("skin_allergy", "여드름·피부 트러블"),
    "herpes zoster": ("skin_allergy", "대상포진 후 신경통 보조"),
    "erysipelas": ("skin_allergy", "피부 염증·발적"),
    "boil": ("skin_allergy", "종기·피부 염증"),
    "furuncle": ("skin_allergy", "종기·피부 트러블"),
    "psoriasis": ("skin_allergy", "건선·피부 질환 보조"),
    "alopecia": ("fatigue_vitality", "탈모·두피 순환 보조"),
    "sweating": ("fatigue_vitality", "다한·식은땀 조절"),
    "spontaneous sweating": ("fatigue_vitality", "자한·기허 땀"),
    "cold": ("common_cold", "감기·오한"),
    "influenza": ("common_cold", "독감·몸살 보조"),
    "throat swelling": ("cough_asthma", "인후 부종·목 통증"),
    "earache": ("tinnitus_ear", "이통·귀 통증"),
    "otitis": ("tinnitus_ear", "중이염·귀 불편감 보조"),
    "deaf-mutism": ("tinnitus_ear", "청력 저하 보조"),
    "vertigo": ("dizziness", "현기증·어지럼증"),
    "dizziness": ("dizziness", "어지럼증"),
    "headache": ("headache", "두통"),
    "migraine": ("migraine", "편두통"),
    "insomnia": ("insomnia", "불면증"),
    "dream-disturbed sleep": ("insomnia", "다몽·수면 장애"),
    "restlessness": ("stress_anxiety", "초조·불안"),
    "depression": ("stress_anxiety", "우울감·스트레스"),
    "anxiety": ("stress_anxiety", "불안·긴장"),
    "mania": ("stress_anxiety", "정신 흥분·신경 과민"),
    "asthma": ("cough_asthma", "천식"),
    "cough": ("cough_asthma", "기침"),
    "dyspnea": ("cough_asthma", "호흡곤란·숨참"),
    "epistaxis": ("nasal_congestion", "코피·비출혈"),
    "nasal obstruction": ("nasal_congestion", "코막힘"),
    "rhinitis": ("nasal_congestion", "비염"),
    "sinusitis": ("nasal_congestion", "축농증·부비동염"),
    "anosmia": ("nasal_congestion", "후각 저하"),
    "toothache": ("toothache_jaw", "치통"),
    "sore throat": ("cough_asthma", "인후통·목 아픔"),
    "stomachache": ("gastritis_heartburn", "위통·속쓰림"),
    "vomiting": ("nausea_motion", "구토·메스꺼움"),
    "nausea": ("nausea_motion", "메스꺼움·구역"),
    "hiccup": ("nausea_motion", "딸꾹질"),
    "abdominal pain": ("diarrhea_ibs", "복통"),
    "abdominal distension": ("indigestion", "복부 팽만감"),
    "diarrhea": ("diarrhea_ibs", "설사"),
    "diarrhoea": ("diarrhea_ibs", "설사"),
    "constipation": ("constipation", "변비"),
    "dysentery": ("diarrhea_ibs", "장염·이질"),
    "borborygmus": ("diarrhea_ibs", "장명·복부 가스"),
    "jaundice": ("liver_detox", "황달·간담 기능 보조"),
    "edema": ("edema_urinary", "부종·붓기"),
    "oedema": ("edema_urinary", "부종·붓기"),
    "enuresis": ("edema_urinary", "야뇨증"),
    "leukorrhea": ("menstrual_pain", "대하·부인과 질환"),
    "leucorrhea": ("menstrual_pain", "대하·부인과 질환"),
    "febrile disease": ("common_cold", "발열성 질환"),
    "fever": ("common_cold", "발열"),
    "urticaria": ("skin_allergy", "두드러기"),
    "eczema": ("skin_allergy", "습진"),
    "pruritus": ("skin_allergy", "피부 가려움증"),
}

# Strict word-boundary regex fallback patterns (NO naked substring bugs!)
INDICATION_REGEX_MAP: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"\bmigraine\b", re.I), "migraine", "편두통"),
    (re.compile(r"\bheadache\b|\bcephalalgia\b", re.I), "headache", "두통"),
    (re.compile(r"\bvertigo\b|\bdizziness\b|\bsyncope\b", re.I), "dizziness", "어지럼증·현기증"),
    (re.compile(r"\binsomnia\b|\bsleepless", re.I), "insomnia", "불면증"),
    (re.compile(r"\banxiety\b|\bdepression\b|\bmania\b|\birritab|\bmental\b|\bdepressive\b|\bpalpitat", re.I), "stress_anxiety", "스트레스·신경 불안"),
    (re.compile(r"\bcardiac\b|\bchest pain\b|\bchest fullness\b|\bangina\b|\bthoracic pain\b|\bbreast\b|\bmastitis\b", re.I), "palpitation_chest", "흉부·심장 불편감"),
    (re.compile(r"\bcough\b|\basthma\b|\bdyspnea\b|\bsore throat\b|\bphlegm\b|\bthroat\b|\bbronch|\blaryng|\btonsill|\bhoarseness\b|\bhemoptysis\b|\bwheez", re.I), "cough_asthma", "기침·호흡기·인후"),
    (re.compile(r"\brhinitis\b|\bnasal\b|\bepistaxis\b|\bsinusitis\b|\bnose\b|\brhinorrhea\b|\bsneez", re.I), "nasal_congestion", "코막힘·비염"),
    (re.compile(r"\bcommon cold\b|\bfever\b|\bfebrile\b|\bchills\b|\bmalaria\b|\bheat\s?stroke\b", re.I), "common_cold", "감기·발열·오한"),
    (re.compile(r"\bindigestion\b|\babdominal disten|\bappetite\b|\banorexia\b|\bbelch|\bflatulen|\bdyspepsia\b", re.I), "indigestion", "소화불량·복부팽만"),
    (re.compile(r"\bgastr|\bepigastr|\bstomach|\bacid\b|\bheartburn\b|\bpeptic\b", re.I), "gastritis_heartburn", "위염·위통·속쓰림"),
    (re.compile(r"\bnausea\b|\bvomit|\bhiccup|\bregurgitat", re.I), "nausea_motion", "메스꺼움·구토"),
    (re.compile(r"\bconstipation\b|\bhemorrhoid|\bprolapse\b|\brectal\b|\banal\b", re.I), "constipation", "변비·대장·항문 순환"),
    (re.compile(r"\bdiarrh|\babdominal pain\b|\babdomen\b|\bdysentery\b|\bborborygmus\b|\bhernia\b|\benteritis\b|\bcolitis\b|\bintestin", re.I), "diarrhea_ibs", "설사·복통·장 질환"),
    (re.compile(r"\bneck\b|\bshoulder\b|\bscapula|\bcervical\b|\btorticollis\b|\bgoiter\b|\bscrofula\b", re.I), "neck_shoulder_pain", "목·어깨 통증·결림"),
    (re.compile(r"\bback\b|\blumbar\b|\blumbago\b|\bsacral\b|\bsciatica\b|\bspine\b|\bcoccyx\b", re.I), "low_back_pain", "요통·등·척추 통증"),
    (re.compile(r"\bknee\b|\bleg\b|\blegs\b|\bankle\b|\bheel\b|\bhip\b|\bthigh\b|\bfoot\b|\bfeet\b|\btoe\b|\bcalf\b|\bextremit|\bberiberi\b|\batrophy\b|\bcramp\b|\bparalysis\b", re.I), "knee_leg_pain", "하지·무릎·다리 통증"),
    (re.compile(r"\belbow\b|\bwrist\b|\barm\b|\barms\b|\bforearm\b|\bhand\b|\bhands\b|\bfinger\b|\bthumb\b|\bupper limb\b", re.I), "arm_wrist_pain", "팔·손목·상지 통증"),
    (re.compile(r"\bhypertension\b|\bblood pressure\b", re.I), "hypertension_support", "혈압 관리·순환"),
    (re.compile(r"\bcold limb|\bcold feet|\bcold hand", re.I), "cold_extremities", "수족냉증"),
    (re.compile(r"\bmenstrua|\bdysmenorrhea\b|\bamenorrhea\b|\buterus\b|\buterine\b|\bleukorrhea\b|\bleucorrhea\b|\bvaginal\b|\bpelvic\b|\bgynecol|\blabor\b|\bpostpartum\b", re.I), "menstrual_pain", "생리통·부인과 질환"),
    (re.compile(r"\bedema\b|\boedema\b|\burin|\bdysuria\b|\benuresis\b|\bbladder\b|\bkidney\b|\bnephritis\b|\bprostat|\bseminal\b|\bemission\b", re.I), "edema_urinary", "부종·배뇨·비뇨기"),
    (re.compile(r"\beye\b|\beyes\b|\bvision\b|\bvisual\b|\bcanthus\b|\beyelid\b|\bophthal|\blacrima|\bconjunctiv|\boptic\b|\bmyopia\b|\bblindness\b|\bglaucoma\b|\bcataract\b", re.I), "eye_fatigue", "안구 피로·안질환"),
    (re.compile(r"\btinnitus\b|\bdeaf|\bear\b|\bears\b|\bearache\b|\botitis\b|\bhearing\b", re.I), "tinnitus_ear", "이명·귀 질환"),
    (re.compile(r"\btooth|\bteeth\b|\bjaw\b|\bmandib|\bcheek\b|\bface\b|\bfacial\b|\bmouth\b|\bgum\b|\btongue\b|\btrigeminal\b|\bmumps\b|\btrismus\b", re.I), "toothache_jaw", "치통·턱·안면 질환"),
    (re.compile(r"\bfatigue\b|\bweakness\b|\bsweat|\bimpoten|\bdeficien|\bexhaust|\bmemory\b|\bconvuls|\bepilep|\bapoplex|\bhemiplegia\b", re.I), "fatigue_vitality", "피로·원기·신경 회복"),
    (re.compile(r"\bjaundice\b|\bhypochondri|\bliver\b|\bhepat|\bgallbladder\b|\bcholecyst|\bbiliary\b|\bflank\b|\brib\b", re.I), "liver_detox", "간·담·옆구리 순환"),
    (re.compile(r"\burticaria\b|\bpruritus\b|\beczema\b|\bskin\b|\bitch|\brash\b|\bacne\b|\bherpes\b|\bboil\b|\bdermat|\ballerg|\bswelling\b", re.I), "skin_allergy", "피부·부종·알레르기"),
    (re.compile(r"\bobesity\b|\bdiabetes\b|\bweight\b|\bthirst\b", re.I), "weight_appetite", "대사·체중·식욕 조절"),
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


def classify_indication(en: str) -> tuple[str | None, str | None]:
    """Return (symptom_code, indication_ko) using exact phrase match first, then strict word-boundary regex."""
    low = en.strip().lower()
    if low in EXACT_INDICATION_KO:
        return EXACT_INDICATION_KO[low]
    for pattern, sym_code, ko_label in INDICATION_REGEX_MAP:
        if pattern.search(low):
            return sym_code, ko_label
    return None, None


def parse_wikipedia_361() -> dict[str, dict[str, str]]:
    wiki_raw = json.loads((SRC_DIR / "wiki_acupoints.json").read_text(encoding="utf-8"))
    wikitext = wiki_raw["parse"]["wikitext"]["*"]

    result: dict[str, dict[str, str]] = {
        "KI23": {"name_ko": "신봉", "name_hanja": "神封", "name_en": "Shenfeng"},
    }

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

        hanja = ""
        m_zh = re.search(r"\{\{lang\|zh\|([^}]+)\}\}", block)
        if m_zh:
            hanja = re.sub(r"[^\u4e00-\u9fff]", "", m_zh.group(1))
        if not hanja:
            m_cjk = re.search(r"([\u4e00-\u9fff]{1,5})", block)
            if m_cjk:
                hanja = m_cjk.group(1)

        ko = ""
        m_ko = re.search(r"\{\{lang\|ko\|([^}]+)\}\}", block)
        if m_ko:
            ko = "".join(re.findall(r"[\uac00-\ud7a3]+", m_ko.group(1)))
        if not ko:
            hangul = re.findall(r"[\uac00-\ud7a3]{2,6}", block)
            if hangul:
                ko = hangul[0]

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
    txt = (SRC_DIR / "atlas3d_points.js").read_text(encoding="utf-8")
    coords: dict[str, tuple[float, float, float, str]] = {}

    for m in re.finditer(
        r"\['[^']+','([A-Z0-9-]+)','[^']*','([^']+)','[^']*',\[([-\d.]+),([-\d.]+),([-\d.]+)\]",
        txt,
    ):
        code = m.group(1).strip().upper()
        coords[code] = (float(m.group(3)), float(m.group(4)), float(m.group(5)), m.group(2))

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
    ny = max(0.03, min(0.97, round(0.96 - (y3 / 8.2) * 0.92, 3)))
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
    t = (num - 1) / max(1, total - 1)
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


def _deoverlap_coord(
    occupied: set[tuple[str, str, float, float]],
    view: str,
    side: str,
    x: float,
    y: float,
) -> tuple[float, float]:
    """Nudge slightly if exact (view, side, round(x,3), round(y,3)) is already occupied."""
    rx, ry = round(x, 3), round(y, 3)
    if (view, side, rx, ry) not in occupied:
        occupied.add((view, side, rx, ry))
        return rx, ry
    for step in range(1, 20):
        delta = round(step * 0.004, 3)
        for dx, dy in ((0, -delta), (0, delta), (delta, 0), (-delta, 0), (delta, delta)):
            cx = round(max(0.03, min(0.97, rx + dx)), 3)
            cy = round(max(0.03, min(0.97, ry + dy)), 3)
            if (view, side, cx, cy) not in occupied:
                occupied.add((view, side, cx, cy))
                return cx, cy
    return rx, ry


def build_who_extended_and_kg() -> tuple[list[dict[str, Any]], dict[str, Any], list[tuple[str, str]]]:
    existing_codes: set[str] = set()
    occupied: set[tuple[str, str, float, float]] = set()
    for fn in ("body_points_upper.json", "body_points_lower.json", "foot_reflex_points.json", "foot_reflex_points_extended.json", "auricular_points.json"):
        for pt in json.loads((DATA_DIR / fn).read_text(encoding="utf-8")):
            existing_codes.add(pt["code"])
            for c in pt.get("coordinates", []):
                occupied.add((c["view_code"], c.get("side", "bilateral"), round(c["x"], 3), round(c["y"], 3)))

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

            if code in atlas3d:
                x3, y3, z3, _ = atlas3d[code]
                view, nx, ny, nz, side = project_3d_to_view(x3, y3, z3, meridian)
                precision = "approximate"
            else:
                view, nx, ny, side = interpolate_meridian_coord(meridian, num, count)
                nz = None
                precision = "approximate"

            nx, ny = _deoverlap_coord(occupied, view, side, nx, ny)
            anat_names = [a["anatomy_name"] for a in anats]
            region = infer_region_from_anatomy_and_coord(anat_names, meridian, ny, view)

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

            effects_map: dict[str, list[str]] = defaultdict(list)
            ko_ind_list: list[str] = []
            for ind in inds:
                sym_code, ko_label = classify_indication(ind)
                if sym_code and ko_label:
                    if ko_label not in effects_map[sym_code]:
                        effects_map[sym_code].append(ko_label)
                    if ko_label not in ko_ind_list:
                        ko_ind_list.append(ko_label)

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

    kg_indications: list[dict[str, Any]] = []
    for code, inds in sorted(acukg["indications"].items()):
        for ind in inds:
            _, ko_label = classify_indication(ind)
            kg_indications.append(
                {
                    "code": code,
                    "indication_en": ind,
                    "indication_ko": ko_label,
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


def fix_curated_kht_homunculus() -> list[dict[str, Any]]:
    """Ensure curated kht_points.json strictly obeys KHT homunculus anatomy:
      - Middle (제3지): A, B (+ upper head/neck E, I, M)
      - Index (제2지, arm): G (palm), H (dorsum)
      - Ring  (제4지, arm): C, K (palm), D, L (dorsum)
      - Thumb (제1지, leg): E lower, N (palm), M lower (dorsum)
      - Pinky (제5지, leg): F, J (palm), I lower (dorsum)
    """
    kht_path = DATA_DIR / "kht_points.json"
    pts = json.loads(kht_path.read_text(encoding="utf-8"))

    # Exact homunculus corrections for curated key points
    # (code -> (region_code, view_code, x, y, anatomical_location_prefix))
    overrides: dict[str, tuple[str, str, float, float, str]] = {
        # G (심기맥, 팔) -> 제2지(검지) 손바닥 중지측
        "KHT-G7": ("finger_index", "hand_palm", 0.355, 0.37, "검지(제2지) 손바닥 쪽 중지 방향 측면, 첫째 마디 상단 (팔 상응)"),
        "KHT-G11": ("finger_index", "hand_palm", 0.345, 0.28, "검지(제2지) 손바닥 쪽 중지 방향 측면, 둘째 마디 관절 부근 (심원혈 상응)"),
        "KHT-G15": ("finger_index", "hand_palm", 0.335, 0.14, "검지(제2지) 끝마디 중지 방향 손톱 모서리 (심정혈 상응)"),
        # H (소장기맥, 팔) -> 제2지(검지) 손등 중지측
        "KHT-H1": ("finger_index", "hand_dorsum", 0.665, 0.14, "손등 쪽 검지(제2지) 끝단 중지 방향 손톱 모서리 (소장정혈 상응)"),
        "KHT-H2": ("finger_index", "hand_dorsum", 0.660, 0.25, "손등 쪽 검지(제2지) 둘째 마디 측면 (후계 상응)"),
        "KHT-H3": ("finger_index", "hand_dorsum", 0.655, 0.34, "손등 쪽 검지(제2지) 첫째~둘째 관절 부근 (완골 상응)"),
        "KHT-H7": ("hand_dorsum", "hand_dorsum", 0.630, 0.48, "손등 검지 뿌리 관절(제2MCP) 바로 아래 (견갑 상응)"),
        # E lower (위기맥 다리) -> 제1지(엄지) 손바닥 외측
        "KHT-E38": ("finger_thumb", "hand_palm", 0.235, 0.56, "엄지(제1지) 손바닥 쪽 첫째 마디 하단 외측 (족삼리 상응)"),
        "KHT-E40": ("finger_thumb", "hand_palm", 0.205, 0.52, "엄지(제1지) 손바닥 쪽 첫째~둘째 관절 외측 (풍륭 상응)"),
        "KHT-E42": ("finger_thumb", "hand_palm", 0.175, 0.48, "엄지(제1지) 손바닥 쪽 둘째 마디 외측 (충양 상응)"),
        "KHT-E45": ("finger_thumb", "hand_palm", 0.145, 0.43, "엄지(제1지) 끝마디 바깥쪽 선단부 (여태·위정혈 상응)"),
        # N (간기맥 다리) -> 제1지(엄지) 손바닥 내측
        "KHT-N1": ("finger_thumb", "hand_palm", 0.165, 0.41, "엄지(제1지) 끝마디 검지 방향(내측) 선단부 (대돈·간정혈 상응)"),
        "KHT-N5": ("finger_thumb", "hand_palm", 0.215, 0.47, "엄지(제1지) 손바닥 쪽 내측 관절 부근 (태충·간원혈 상응)"),
        "KHT-N9": ("finger_thumb", "hand_palm", 0.265, 0.53, "엄지(제1지) 손바닥 쪽 내측 뿌리 관절 부근 (곡천 상응)"),
        # M lower (담기맥 다리) -> 제1지(엄지) 손등
        "KHT-M28": ("finger_thumb", "hand_dorsum", 0.775, 0.54, "손등 쪽 엄지(제1지) 뿌리 관절 상단 중앙선 (양릉천 상응)"),
        "KHT-M31": ("finger_thumb", "hand_dorsum", 0.815, 0.47, "손등 쪽 엄지(제1지) 끝관절 부근 중앙선 (족임읍 상응)"),
        "KHT-M32": ("finger_thumb", "hand_dorsum", 0.855, 0.41, "손등 쪽 엄지(제1지) 끝단 손톱 중앙 아래 (족규음·담정혈 상응)"),
        # F (비기맥 다리) -> 제5지(소지) 손바닥 중앙/내측
        "KHT-F1": ("finger_pinky", "hand_palm", 0.805, 0.22, "소지(제5지) 끝마디 약지 방향(내측) 손톱 모서리 (은백·비정혈 상응)"),
        "KHT-F4": ("finger_pinky", "hand_palm", 0.790, 0.30, "소지(제5지) 손바닥 쪽 약지 방향 둘째 마디 측면 (공손 상응)"),
        "KHT-F6": ("finger_pinky", "hand_palm", 0.775, 0.38, "소지(제5지) 손바닥 쪽 약지 방향 첫째 마디 중앙 (삼음교 상응)"),
    }

    for pt in pts:
        code = pt["code"]
        if code in overrides:
            reg, view, x, y, loc = overrides[code]
            pt["region_code"] = reg
            pt["anatomical_location"] = loc
            pt["coordinates"][0]["view_code"] = view
            pt["coordinates"][0]["x"] = x
            pt["coordinates"][0]["y"] = y

    kht_path.write_text(json.dumps(pts, ensure_ascii=False, indent=2), encoding="utf-8")
    return pts


def build_kht_345_extended(curated_kht: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Generate all remaining points of the 345 KHT 14 micromeridians via piecewise anchor interpolation."""
    existing_codes = {p["code"] for p in curated_kht}
    occupied: set[tuple[str, str, float, float]] = set()

    # Collect curated anchor coordinates per meridian keyed by point number
    anchors_by_sym: dict[str, dict[int, tuple[float, float]]] = defaultdict(dict)
    for p in curated_kht:
        m = re.fullmatch(r"KHT-([A-N])(\d+)", p["code"])
        c = p["coordinates"][0]
        occupied.add((c["view_code"], c.get("side", "bilateral"), round(c["x"], 3), round(c["y"], 3)))
        if m:
            anchors_by_sym[m.group(1)][int(m.group(2))] = (float(c["x"]), float(c["y"]))

    # Endpoint defaults & metadata strictly following KHT homunculus anatomy
    kht_meta: dict[str, tuple[str, str, str, list[tuple[str, str]], tuple[float, float], tuple[float, float]]] = {
        "A": ("hand_palm", "임기맥(전면 정중선)", "전면 내장기·두면부", [("indigestion", "임기맥 전면 복부·흉부·두면 조절"), ("fatigue_vitality", "원기 순환 보조")], (0.50, 0.86), (0.50, 0.05)),
        "B": ("hand_dorsum", "독기맥(척추·후두 정중선)", "척추·뇌·후두부", [("low_back_pain", "독기맥 척추·요추 조절"), ("neck_shoulder_pain", "경추·흉추 긴장 완화")], (0.50, 0.86), (0.50, 0.05)),
        "C": ("hand_palm", "폐기맥(약지 내측)", "폐·기관지·호흡기", [("cough_asthma", "폐기맥 호흡기·기침·기관지 조절"), ("common_cold", "호흡기 감기 보조")], (0.60, 0.53), (0.66, 0.14)),
        "D": ("hand_dorsum", "대장기맥(약지 배측 외측)", "대장·두면부·상지", [("constipation", "대장기맥 장운동·배변 조절"), ("headache", "두면부·치통·비염 보조")], (0.35, 0.14), (0.45, 0.35)),
        "E": ("hand_palm", "위기맥(중지·손바닥·엄지)", "위장·소화기·안면·하지", [("indigestion", "위기맥 소화기·위장 기능 조절"), ("gastritis_heartburn", "위통·속쓰림 보조")], (0.47, 0.11), (0.145, 0.43)),
        "F": ("hand_palm", "비기맥(소지 내측·손바닥)", "비장·췌장·부인과", [("indigestion", "비기맥 비위 소화·대사 조절"), ("menstrual_pain", "부인과·하복부 순환 보조")], (0.805, 0.22), (0.42, 0.52)),
        "G": ("hand_palm", "심기맥(검지 내측)", "심장·혈액순환·정신", [("palpitation_chest", "심기맥 심장 순환·두근거림 조절"), ("insomnia", "심신 안정·불면 보조")], (0.41, 0.52), (0.335, 0.14)),
        "H": ("hand_dorsum", "소장기맥(검지 배측)", "소장·어깨·견갑·자궁", [("neck_shoulder_pain", "소장기맥 목·어깨·견갑 통증 조절"), ("arm_wrist_pain", "상지 외측 순환 보조")], (0.665, 0.14), (0.54, 0.34)),
        "I": ("hand_dorsum", "방광기맥(중지·손등 양옆·소지)", "방광·척추 양옆 배수혈·하지", [("low_back_pain", "방광기맥 척추 배수혈·요통 조절"), ("edema_urinary", "방광·배뇨 순환 보조")], (0.46, 0.16), (0.195, 0.22)),
        "J": ("hand_palm", "신기맥(소지 외측·손바닥 하부)", "신장·원기·부종·비뇨생식", [("fatigue_vitality", "신기맥 원기 보강·피로 회복"), ("edema_urinary", "신장 배설·부종 조절")], (0.84, 0.22), (0.46, 0.54)),
        "K": ("hand_palm", "심포기맥(약지 전면 중앙)", "심포·자율신경·스트레스", [("stress_anxiety", "심포기맥 자율신경·스트레스 조절"), ("nausea_motion", "흉복부 답답함·울렁거림 완화")], (0.62, 0.54), (0.67, 0.13)),
        "L": ("hand_dorsum", "삼초기맥(약지 배측 중앙)", "삼초·면역·귀·상지", [("migraine", "삼초기맥 측두·이명·상지 조절"), ("common_cold", "체온·면역 순환 보조")], (0.33, 0.13), (0.35, 0.54)),
        "M": ("hand_dorsum", "담기맥(중지 측면·손등·엄지)", "담낭·편두통·목어깨·측면근육", [("migraine", "담기맥 편두통·측두 통증 조절"), ("neck_shoulder_pain", "승모근·목·측면 근육 이완")], (0.46, 0.09), (0.855, 0.41)),
        "N": ("hand_palm", "간기맥(엄지 내측·손바닥 간 상응)", "간·피로·눈·근육·스트레스", [("liver_detox", "간기맥 간 피로·해독 순환 조절"), ("eye_fatigue", "눈 피로·스트레스 보조")], (0.165, 0.41), (0.58, 0.57)),
    }

    def infer_kht_region(sym: str, view: str, num: int, y: float) -> str:
        if sym in ("A", "B"):
            return "finger_middle" if y < 0.43 else ("hand_palm" if view == "hand_palm" else "hand_dorsum")
        if sym in ("C", "D", "K", "L"):
            return "finger_ring" if y < 0.45 else ("hand_palm" if view == "hand_palm" else "hand_dorsum")
        if sym in ("G", "H"):
            return "finger_index" if y < 0.45 else ("hand_palm" if view == "hand_palm" else "hand_dorsum")
        if sym == "E":
            if num <= 10:
                return "finger_middle"
            if num >= 35:
                return "finger_thumb"
            return "hand_palm"
        if sym == "N":
            return "finger_thumb" if num <= 10 else "hand_palm"
        if sym == "M":
            if num <= 8:
                return "finger_middle"
            if num >= 26:
                return "finger_thumb"
            return "hand_dorsum"
        if sym == "F":
            return "finger_pinky" if num <= 10 else "hand_palm"
        if sym == "J":
            return "finger_pinky" if num <= 10 else "hand_palm"
        if sym == "I":
            if num <= 6:
                return "finger_middle"
            if num >= 30:
                return "finger_pinky"
            return "hand_dorsum"
        return "hand_palm" if view == "hand_palm" else "hand_dorsum"

    extended: list[dict[str, Any]] = []
    for sym, total in KHT_COUNTS.items():
        view, m_label, organ, sym_list, start_pt, end_pt = kht_meta[sym]
        anchors = dict(anchors_by_sym[sym])
        anchors.setdefault(1, start_pt)
        anchors.setdefault(total, end_pt)
        sorted_keys = sorted(anchors.keys())

        for num in range(1, total + 1):
            code = f"KHT-{sym}{num}"
            if code in existing_codes:
                continue

            # Piecewise linear interpolation between surrounding curated anchor numbers
            lo_k = max((k for k in sorted_keys if k <= num), default=sorted_keys[0])
            hi_k = min((k for k in sorted_keys if k >= num), default=sorted_keys[-1])
            if lo_k == hi_k:
                nx, ny = anchors[lo_k]
            else:
                frac = (num - lo_k) / (hi_k - lo_k)
                x0, y0 = anchors[lo_k]
                x1, y1 = anchors[hi_k]
                nx = x0 + (x1 - x0) * frac
                ny = y0 + (y1 - y0) * frac

            nx, ny = _deoverlap_coord(occupied, view, "bilateral", nx, ny)
            reg = infer_kht_region(sym, view, num, ny)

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
    curated = [c for c in existing if c.get("relation_type") != "near_acupoint"]
    seen = {(c["source_code"], c["target_code"], c["relation_type"]) for c in curated}

    # Comprehensive cross-system links covering remaining key WHO, EX, KHT, Foot, and Ear points
    additional_links = [
        # Extra points <-> KHT / Foot / Ear / WHO
        ("EX-HN1", "GV20", "synergistic_pair", "정수리·수면·두통", "사신총(백회 사방 1촌) ↔ 백회 배합"),
        ("EX-HN1", "KHT-A33", "organ_reflex", "정수리·대뇌", "전신 사신총 ↔ 수지침 A33"),
        ("EX-HN4", "BL2", "synergistic_pair", "눈·안구 피로", "어요 ↔ 찬죽 안구 주위 배합"),
        ("EX-HN4", "KHT-E2", "organ_reflex", "눈", "전신 어요 ↔ 수지침 E2 (눈 상응점)"),
        ("EX-HN8", "LI20", "synergistic_pair", "코·비염", "상영향(비통) ↔ 영향 비염 특효 배합"),
        ("EX-HN8", "FR-NOSE", "organ_reflex", "코", "전신 상영향 ↔ 발바닥 코 반사구"),
        ("EX-HN16", "HT7", "synergistic_pair", "불면증", "안면혈 ↔ 신문 숙면 배합"),
        ("EX-HN16", "EAR-SUBCORTEX", "organ_reflex", "수면·대뇌피질", "전신 안면혈 ↔ 이혈 피질하(AT4)"),
        ("EX-CA1", "CV4", "synergistic_pair", "자궁·생리통", "자궁혈 ↔ 관원 부인과 배합"),
        ("EX-CA1", "EAR-UTERUS", "organ_reflex", "자궁", "전신 자궁혈 ↔ 이혈 자궁(TF2)"),
        ("EX-B1", "BL13", "synergistic_pair", "기침·천식", "정천 ↔ 폐수 호흡기 배합"),
        ("EX-B1", "KHT-A20", "organ_reflex", "기관지·천식", "전신 정천 ↔ 수지침 A20"),
        ("EX-B2", "BL23", "synergistic_pair", "척추·요통", "화타협척 ↔ 신수 척추 이완 배합"),
        ("EX-B2", "KHT-B14", "organ_reflex", "척추", "전신 화타협척 ↔ 수지침 B14"),
        ("EX-B7", "BL23", "synergistic_pair", "허리·요통", "요안 ↔ 신수 허리 배합"),
        ("EX-B7", "KHT-I19", "organ_reflex", "허리·요추", "전신 요안 ↔ 수지침 I19"),
        ("EX-UE7", "KHT-B7", "organ_reflex", "급성 요통", "손등 요통점 ↔ 수지침 B7"),
        ("EX-UE8", "GB20", "synergistic_pair", "낙침·뒷목", "외노궁(낙침혈) ↔ 풍지 뒷목 배합"),
        ("EX-UE9", "EX-LE10", "synergistic_pair", "수족냉증·말초순환", "팔사(손가락 사이) ↔ 팔풍(발가락 사이) 말초순환 배합"),
        ("EX-UE10", "KHT-A12", "organ_reflex", "소화불량", "사봉 ↔ 수지침 A12 소화 배합"),
        ("EX-UE11", "KHT-A33", "organ_reflex", "두뇌 각성·말초순환", "십선 ↔ 수지침 A33"),
        ("EX-LE2", "EX-LE5", "synergistic_pair", "무릎 관절", "학정 ↔ 슬안 무릎 집중 배합"),
        ("EX-LE2", "FR-KNEE-JOINT", "organ_reflex", "무릎", "전신 학정 ↔ 발 외측 무릎 반사구"),
        ("EX-LE5", "FR-KNEE-JOINT", "organ_reflex", "무릎", "전신 슬안 ↔ 발 외측 무릎 반사구"),
        # Key WHO points <-> KHT / Foot / Ear
        ("LU5", "KHT-C5", "kht_equivalent", "폐·팔꿈치", "전신 척택 ↔ 수지침 C5"),
        ("LU11", "KHT-C13", "kht_equivalent", "폐·인후", "전신 소상 ↔ 수지침 C13"),
        ("LI15", "KHT-D12", "kht_equivalent", "어깨", "전신 견우 ↔ 수지침 D12"),
        ("LI15", "FR-SHOULDER-JOINT", "organ_reflex", "어깨관절", "전신 견우 ↔ 발 외측 어깨관절 반사구"),
        ("ST2", "KHT-E2", "kht_equivalent", "눈", "전신 사백 ↔ 수지침 E2"),
        ("ST40", "KHT-E40", "kht_equivalent", "담음·가래·어지럼", "전신 풍륭 ↔ 수지침 E40"),
        ("SP4", "KHT-F4", "kht_equivalent", "비위·소화", "전신 공손 ↔ 수지침 F4"),
        ("SP4", "PC6", "synergistic_pair", "위장·흉복부", "공손 + 내관 팔맥교회혈 소화·흉부 배합"),
        ("SP9", "FR-LYMPH-LOWER", "organ_reflex", "하체 부종·림프", "전신 음릉천 ↔ 발등 하반신 림프 반사구"),
        ("SP10", "SP6", "synergistic_pair", "혈액순환·생리통", "혈해 + 삼음교 부인과 배합"),
        ("SI3", "KHT-H2", "kht_equivalent", "목·허리", "전신 후계 ↔ 수지침 H2"),
        ("SI11", "KHT-H7", "kht_equivalent", "견갑·어깨", "전신 천종 ↔ 수지침 H7"),
        ("BL2", "FR-EYE", "organ_reflex", "눈·이마", "전신 찬죽 ↔ 발바닥 눈 반사구"),
        ("BL10", "KHT-I2", "kht_equivalent", "후두·뒷목", "전신 천주 ↔ 수지침 I2"),
        ("BL13", "KHT-C1", "organ_reflex", "폐·호흡기", "전신 폐수 ↔ 수지침 C1"),
        ("BL13", "FR-LUNG", "organ_reflex", "폐·기관지", "전신 폐수 ↔ 발볼 폐 반사구"),
        ("BL18", "KHT-I16", "kht_equivalent", "간·등", "전신 간수 ↔ 수지침 I16"),
        ("BL21", "KHT-A12", "organ_reflex", "위장", "전신 위수 ↔ 수지침 A12"),
        ("BL25", "KHT-I21", "kht_equivalent", "하부 요통·대장", "전신 대장수 ↔ 수지침 I21"),
        ("BL57", "BL40", "synergistic_pair", "종아리·요통", "승산 + 위중 하지·허리 배합"),
        ("KI6", "HT7", "synergistic_pair", "불면증", "조해 + 신문 불면 배합"),
        ("PC8", "KHT-A16", "organ_reflex", "심포·피로회복", "전신 노궁 ↔ 수지침 A16"),
        ("GB41", "KHT-M31", "kht_equivalent", "편두통·이명", "전신 족임읍 ↔ 수지침 M31"),
        ("GB41", "TE5", "synergistic_pair", "편두통", "족임읍 + 외관 편두통 대표 배합"),
        ("GV26", "KHT-A28", "organ_reflex", "인중·각성", "전신 인중 ↔ 수지침 A28"),
        # Remaining Key Foot & Ear reflexology zones
        ("FR-BLADDER", "KHT-A3", "organ_reflex", "방광·배뇨", "발바닥 방광 반사구 ↔ 수지침 A3 (방광모혈)"),
        ("FR-SMALL-INTESTINE", "KHT-A4", "organ_reflex", "소장", "발바닥 소장 반사구 ↔ 수지침 A4 (소장모혈)"),
        ("FR-NOSE", "KHT-A28", "organ_reflex", "코·비염", "발바닥 코 반사구 ↔ 수지침 A28"),
        ("FR-PITUITARY", "EAR-ENDOCRINE", "organ_reflex", "호르몬·내분비", "발바닥 뇌하수체 반사구 ↔ 이혈 내분비(CO18)"),
        ("FR-THYROID", "EAR-ENDOCRINE", "organ_reflex", "갑상선·대사", "발바닥 갑상선 반사구 ↔ 이혈 내분비(CO18)"),
        ("FR-ADRENAL", "EAR-ADRENAL", "organ_reflex", "부신·피로·알레르기", "발바닥 부신 반사구 ↔ 이혈 부신점"),
        ("FR-LYMPH-UPPER", "EAR-WIND-STREAM", "organ_reflex", "면역·알레르기", "발등 상반신 림프 ↔ 이혈 풍계(알레르기점)"),
        ("EAR-SYMPATHETIC", "PC6", "organ_reflex", "자율신경", "이혈 교감 ↔ 전신 내관(PC6)"),
        ("EAR-HUNGER", "ST36", "organ_reflex", "식욕·위장 대사", "이혈 기점(식욕억제) ↔ 전신 족삼리"),
        ("EAR-HYPERTENSION-POINT", "LI11", "organ_reflex", "혈압 관리", "이혈 강압점 ↔ 전신 곡지"),
        ("EAR-HYPERTENSION-GROOVE", "GB20", "organ_reflex", "혈압·상열감", "이혈 강압구 ↔ 전신 풍지"),
        ("EAR-OCCIPUT", "KHT-B24", "organ_reflex", "후두·멀미", "이혈 침(AT3) ↔ 수지침 B24"),
        ("KHT-A1", "CV4", "organ_reflex", "하초·원기", "수지침 A1 ↔ 전신 관원"),
        ("KHT-A8", "ST25", "organ_reflex", "배꼽·복부", "수지침 A8 ↔ 전신 천추"),
        ("KHT-A14", "CV12", "organ_reflex", "명치·심위", "수지침 A14 ↔ 전신 중완"),
        ("KHT-A16", "HT7", "organ_reflex", "심장", "수지침 A16 ↔ 전신 신문"),
        ("KHT-A20", "LU1", "organ_reflex", "기관지·폐", "수지침 A20 ↔ 전신 중부"),
        ("KHT-D1", "LI4", "organ_reflex", "대장·치통", "수지침 D1 ↔ 전신 합곡"),
        ("KHT-E8", "GB20", "organ_reflex", "뇌혈류·두통", "수지침 E8 ↔ 전신 풍지"),
        ("KHT-E45", "ST36", "organ_reflex", "위장·급체", "수지침 E45 ↔ 전신 족삼리"),
        ("KHT-F19", "SP4", "organ_reflex", "비장·췌장", "수지침 F19 ↔ 전신 공손"),
        ("KHT-G15", "HT7", "organ_reflex", "심장·순환", "수지침 G15 ↔ 전신 신문"),
        ("KHT-J23", "BL23", "organ_reflex", "신장", "수지침 J23 (신모혈) ↔ 전신 신수"),
    ]
    for src, tgt, rel, area, note in additional_links:
        if (src, tgt, rel) not in seen and (tgt, src, rel) not in seen:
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
    curated_kht = fix_curated_kht_homunculus()
    who_ext, kg, near_pairs = build_who_extended_and_kg()
    kht_ext = build_kht_345_extended(curated_kht)
    corrs = update_correspondences(near_pairs)

    (DATA_DIR / "body_points_who_extended.json").write_text(
        json.dumps(who_ext, ensure_ascii=False, indent=2), encoding="utf-8"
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

    translated = sum(1 for i in kg["indications"] if i.get("indication_ko"))
    total_ind = len(kg["indications"])
    print(
        json.dumps(
            {
                "body_points_who_extended": len(who_ext),
                "kht_points_curated": len(curated_kht),
                "kht_points_extended": len(kht_ext),
                "kg_indications": total_ind,
                "kg_indications_translated": translated,
                "kg_indications_ko_pct": round(100 * translated / max(1, total_ind), 1),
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
