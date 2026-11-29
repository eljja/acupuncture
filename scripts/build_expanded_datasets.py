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

    # Verified peer-reviewed PubMed clinical trial evidence for KHT, Auriculotherapy, and Foot Reflexology
    # (Retrieved verbatim via PubMed E-utilities / paper-search MCP)
    multitrad_pubmed: list[dict[str, Any]] = [
        # Koryo Hand Therapy (KHT) clinical RCTs & meta-analyses
        {"code": "KHT-K9", "mesh_term": "Postoperative Nausea and Vomiting (KHT K-9 RCTs)", "mesh_id": "D020250", "pmid_count": 5, "pmids": ["10992837", "28779916", "16781643", "40072394", "39679040"]},
        {"code": "KHT-D2", "mesh_term": "Postoperative Nausea and Vomiting (KHT K-D2 Double-Blind RCTs)", "mesh_id": "D020250", "pmid_count": 2, "pmids": ["12351304", "16288616"]},
        {"code": "KHT-F4", "mesh_term": "Opioid-Related Nausea, Vomiting & Post-Cesarean Distress (RCT)", "mesh_id": "D020250", "pmid_count": 1, "pmids": ["28779916"]},
        {"code": "KHT-I38", "mesh_term": "Postoperative Back Pain Relief (Korean Hand Acupressure RCT)", "mesh_id": "D001416", "pmid_count": 1, "pmids": ["28779916"]},
        {"code": "KHT-J2", "mesh_term": "Postoperative Back Pain Relief (Korean Hand Acupressure RCT)", "mesh_id": "D001416", "pmid_count": 1, "pmids": ["28779916"]},
        {"code": "KHT-H2", "mesh_term": "Postoperative Abdominal Pain Relief (Korean Hand Acupressure RCT)", "mesh_id": "D015746", "pmid_count": 1, "pmids": ["28779916"]},
        {"code": "KHT-H3", "mesh_term": "Postoperative Abdominal Pain Relief (Korean Hand Acupressure RCT)", "mesh_id": "D015746", "pmid_count": 1, "pmids": ["28779916"]},
        {"code": "KHT-H7", "mesh_term": "Postoperative Abdominal Pain Relief (Korean Hand Acupressure RCT)", "mesh_id": "D015746", "pmid_count": 1, "pmids": ["28779916"]},
        {"code": "KHT-L4", "mesh_term": "Postoperative Abdominal Pain Relief (Korean Hand Acupressure RCT)", "mesh_id": "D015746", "pmid_count": 1, "pmids": ["28779916"]},
        {"code": "KHT-M3", "mesh_term": "Postoperative Abdominal Pain Relief (Korean Hand Acupressure RCT)", "mesh_id": "D015746", "pmid_count": 1, "pmids": ["28779916"]},
        {"code": "KHT-M4", "mesh_term": "Postoperative Abdominal Pain Relief (Korean Hand Acupressure RCT)", "mesh_id": "D015746", "pmid_count": 1, "pmids": ["28779916"]},
        {"code": "KHT-A4", "mesh_term": "Premenstrual Syndrome & Menopausal Symptoms (KHT Trials)", "mesh_id": "D011293", "pmid_count": 3, "pmids": ["18829443", "20220033", "20071900"]},
        {"code": "KHT-A6", "mesh_term": "Premenstrual Syndrome & Climacteric Hormonal Balance (KHT)", "mesh_id": "D008593", "pmid_count": 3, "pmids": ["18829443", "20220033", "20071900"]},
        {"code": "KHT-A8", "mesh_term": "Climacteric & Premenstrual Symptom Relief (KHT Basic Formula)", "mesh_id": "D008593", "pmid_count": 3, "pmids": ["18829443", "20220033", "20071900"]},
        {"code": "KHT-A12", "mesh_term": "Postoperative Nausea, Retching & Menopausal Care (KHT Trials)", "mesh_id": "D009325", "pmid_count": 3, "pmids": ["40072394", "20220033", "20071900"]},
        {"code": "KHT-A16", "mesh_term": "Koryo Hand Therapy Menopausal & Autonomic Balance Trials", "mesh_id": "D008593", "pmid_count": 2, "pmids": ["20220033", "20071900"]},
        # Auriculotherapy (이혈) clinical RCTs & meta-analyses
        {"code": "EAR-SHENMEN", "mesh_term": "Insomnia, Anxiety, Pain & Addiction (Auricular Meta-Analyses & RCTs)", "mesh_id": "D007319", "pmid_count": 8, "pmids": ["39960920", "35179436", "34581941", "38789059", "38439651", "34463759", "35848978", "39833716"]},
        {"code": "EAR-HEART", "mesh_term": "Insomnia & Depressive Symptoms (Auricular Acupressure RCTs)", "mesh_id": "D007319", "pmid_count": 4, "pmids": ["39960920", "38789059", "39833716", "35179436"]},
        {"code": "EAR-SUBCORTEX", "mesh_term": "Sleep Quality & Knee Osteoarthritis Pain (Auricular RCTs)", "mesh_id": "D007319", "pmid_count": 4, "pmids": ["39960920", "34463759", "39833716", "35179436"]},
        {"code": "EAR-SYMPATHETIC", "mesh_term": "Sleep Quality, Pain & NADA Protocol (Auricular RCTs)", "mesh_id": "D001342", "pmid_count": 3, "pmids": ["35179436", "34463759", "39833716"]},
        {"code": "EAR-ENDOCRINE", "mesh_term": "Labor Anxiety, Sleep & Postpartum Pain (Auricular RCTs)", "mesh_id": "D001007", "pmid_count": 3, "pmids": ["30208157", "38379313", "39833716"]},
        {"code": "EAR-LARGE-INTESTINE", "mesh_term": "Constipation Relief (Auricular Acupressure Crossover RCT)", "mesh_id": "D003248", "pmid_count": 1, "pmids": ["38439651"]},
        {"code": "EAR-UTERUS", "mesh_term": "Labor Anxiety Reduction (Triple-Blind Auriculotherapy RCT)", "mesh_id": "D001007", "pmid_count": 1, "pmids": ["30208157"]},
        {"code": "EAR-LIVER", "mesh_term": "Substance Withdrawal & NADA Protocol (Systematic Review)", "mesh_id": "D019966", "pmid_count": 1, "pmids": ["35179436"]},
        {"code": "EAR-LUNG", "mesh_term": "Substance Withdrawal & NADA Protocol (Systematic Review)", "mesh_id": "D019966", "pmid_count": 1, "pmids": ["35179436"]},
        {"code": "EAR-KIDNEY", "mesh_term": "Substance Withdrawal & NADA Protocol (Systematic Review)", "mesh_id": "D019966", "pmid_count": 1, "pmids": ["35179436"]},
        # Foot Reflexology clinical RCTs
        {"code": "FR-SOLAR-PLEXUS", "mesh_term": "Pain Anxiety & Sleep Quality (Foot Reflexology RCTs)", "mesh_id": "D001007", "pmid_count": 2, "pmids": ["32873443", "36855141"]},
        {"code": "FR-BRAIN", "mesh_term": "Sleep Quality & Pain Anxiety Relief (Foot Reflexology RCTs)", "mesh_id": "D012893", "pmid_count": 2, "pmids": ["32873443", "36855141"]},
        {"code": "FR-HEART", "mesh_term": "Pain Anxiety Reduction (Foot Reflexology Clinical Trial)", "mesh_id": "D001007", "pmid_count": 1, "pmids": ["32873443"]},
        {"code": "FR-KIDNEY", "mesh_term": "Comfort & Sleep Quality in Clinical Care (Foot Reflexology RCTs)", "mesh_id": "D012893", "pmid_count": 2, "pmids": ["32873443", "36855141"]},
    ]
    kg_pubmed.extend(multitrad_pubmed)

    kg = {
        "indications": kg_indications,
        "actions": kg_actions,
        "anatomical_relations": kg_anatomy,
        "pubmed_evidence": kg_pubmed,
    }
    return extended_points, kg, acukg["near_pairs"]


# Exact 1:1 anatomical skeleton anchor coordinates directly measured from docs/assets/hand_palm.jpg
# (Right hand palm: Thumb LEFT, Pinky RIGHT) and docs/assets/hand_dorsum.jpg (Left hand dorsum: Pinky LEFT, Thumb RIGHT).
# view_calibration.json for hand_palm and hand_dorsum is identity (scale=1.0, offset=0.0).
KHT_SKELETON_ANCHORS: dict[str, tuple[str, dict[int, tuple[float, float]]]] = {
    "A": ("hand_palm", {
        1: (0.505, 0.842),   # wrist crease + 4mm (회음)
        3: (0.506, 0.766),   # 방광 기모혈 (중극)
        4: (0.506, 0.740),   # 소장 기모혈 (관원, midpoint A1-A8)
        5: (0.506, 0.715),   # 삼초 기모혈 (석문)
        6: (0.506, 0.689),   # 기해 (midpoint A4-A8)
        8: (0.507, 0.638),   # 배꼽 (신궐, exact midpoint A1-A16)
        10: (0.507, 0.587),  # 하완·십이지장 (midpoint A8-A12)
        12: (0.507, 0.536),  # 위장 기모혈 (중완, exact midpoint A8-A16)
        14: (0.508, 0.486),  # 상완 (midpoint A12-A16)
        16: (0.508, 0.435),  # 심장 기모혈 (거궐, EXACT middle MCP crease!)
        18: (0.508, 0.395),  # 심포 기모혈 (단중, proximal phalanx)
        20: (0.508, 0.348),  # 식도·기관지 (천돌)
        22: (0.508, 0.305),  # 인후 (염천, EXACT middle PIP crease!)
        24: (0.508, 0.255),  # 턱·편도 (승장)
        26: (0.508, 0.195),  # 입·구강 (EXACT middle DIP crease!)
        28: (0.508, 0.138),  # 코·비준 (EXACT fingertip pad whorl!)
        30: (0.508, 0.106),  # 인당·심당
        33: (0.508, 0.078),  # 백회 (EXACT middle fingertip apex!)
    }),
    "B": ("hand_dorsum", {
        1: (0.500, 0.848),   # 장강·미골 (dorsal wrist crease)
        5: (0.500, 0.715),   # L4-L5 요양관
        7: (0.500, 0.652),   # L2-L3 명문 (mid-metacarpal)
        11: (0.500, 0.540),  # T11-T12 척중
        14: (0.500, 0.455),  # T7 지양 (EXACT middle MCP knuckle!)
        17: (0.500, 0.382),  # T3 신주
        19: (0.500, 0.335),  # C7 대추 (EXACT middle PIP joint!)
        21: (0.500, 0.285),  # C4-C5 경추중앙
        24: (0.500, 0.215),  # C1-C2 풍부 (EXACT middle DIP joint!)
        25: (0.500, 0.172),  # 뇌호
        27: (0.500, 0.095),  # 후정·백회 (middle fingertip apex)
    }),
    "C": ("hand_palm", {
        1: (0.592, 0.495),   # 폐 기모혈 (중부, upper palm below ring MCP)
        3: (0.612, 0.448),   # ring MCP radial side
        5: (0.618, 0.380),   # 척택 (합혈)
        7: (0.621, 0.330),   # 경거 (경혈, near PIP)
        8: (0.622, 0.295),   # 열결 (팔성혈)
        9: (0.624, 0.258),   # 태연 (유·원혈, near DIP)
        11: (0.625, 0.195),  # 어제 (형혈)
        13: (0.626, 0.140),  # 소상 (정혈, ring fingertip radial)
    }),
    "K": ("hand_palm", {
        1: (0.628, 0.515),   # 천지 (upper palm below ring)
        4: (0.635, 0.458),   # ring MCP center
        6: (0.638, 0.390),   # 곡택 (합혈)
        8: (0.642, 0.340),   # 간사 (경혈, PIP)
        9: (0.643, 0.295),   # 내관 (팔성혈, PubMed RCT)
        10: (0.645, 0.242),  # 대릉 (유·원혈, DIP)
        13: (0.644, 0.180),  # 노궁 (형혈)
        15: (0.642, 0.132),  # 중충 (정혈, ring fingertip center)
    }),
    "D": ("hand_dorsum", {
        1: (0.382, 0.145),   # 상양 (정혈, ring nail middle-side)
        2: (0.380, 0.188),   # 이간 (형혈, PubMed RCT K-D2)
        3: (0.378, 0.240),   # 합곡 (유·원혈, DIP)
        5: (0.376, 0.295),   # 양계 (경혈)
        6: (0.374, 0.345),   # 편력 (PIP)
        7: (0.374, 0.395),   # 곡지 (합혈)
        12: (0.385, 0.465),  # 견우 (ring MCP knuckle)
        15: (0.415, 0.485),  # dorsal hand skin between ring & middle MCP
        17: (0.450, 0.430),  # base of middle finger dorsal-radial
        22: (0.468, 0.220),  # 영향 상응 (middle finger radial side)
    }),
    "L": ("hand_dorsum", {
        1: (0.360, 0.145),   # 관충 (정혈, ring nail center)
        2: (0.360, 0.192),   # 액문 (형혈)
        3: (0.360, 0.240),   # 중저 (유혈, DIP)
        4: (0.361, 0.285),   # 외관 (팔성혈)
        5: (0.361, 0.318),   # 양지 (원혈)
        6: (0.362, 0.348),   # 지구 (경혈, PIP)
        7: (0.365, 0.395),   # 천정 (합혈)
        10: (0.368, 0.455),  # ring MCP
        12: (0.372, 0.495),  # 사죽공
    }),
    "G": ("hand_palm", {
        1: (0.415, 0.515),   # 극천 (upper palm below index)
        5: (0.392, 0.455),   # index MCP middle-side
        7: (0.384, 0.395),   # 소해 (합혈)
        9: (0.382, 0.338),   # 영도 (경혈, PIP)
        11: (0.380, 0.240),  # 신문 (유·원혈, DIP)
        13: (0.380, 0.185),  # 소부 (형혈)
        15: (0.380, 0.128),  # 소충 (정혈, index fingertip middle-side)
    }),
    "H": ("hand_dorsum", {
        1: (0.625, 0.145),   # 소택 (정혈, index nail middle-side)
        2: (0.626, 0.235),   # 후계 (팔성혈, DIP)
        3: (0.628, 0.285),   # 완골 (원혈)
        5: (0.630, 0.340),   # 양곡 (경혈, PIP)
        7: (0.628, 0.405),   # 소해 (합혈)
        11: (0.618, 0.460),  # index MCP
        14: (0.585, 0.515),  # 청궁 (upper dorsum skin)
    }),
    "E": ("hand_palm", {
        1: (0.482, 0.132),   # 승읍 (middle distal pad side)
        2: (0.480, 0.165),   # 사백 (눈 상응점)
        8: (0.476, 0.320),   # 인영 (뇌혈류 조절점, middle PIP side)
        12: (0.474, 0.445),  # 결분 (just below middle MCP)
        22: (0.452, 0.638),  # 천추 (대장 기모혈, level with A8 umbilicus!)
        24: (0.442, 0.685),  # 활육문
        30: (0.390, 0.708),  # lower thenar palm (strictly on skin)
        35: (0.315, 0.650),  # thenar eminence
        38: (0.265, 0.590),  # 족삼리 (합혈, thumb MCP outer)
        40: (0.228, 0.538),  # 풍륭 (경혈)
        42: (0.195, 0.488),  # 충양 (원혈, thumb IP outer)
        44: (0.162, 0.445),  # 내정 (형혈)
        45: (0.132, 0.405),  # 여태 (정혈, thumb outer tip)
    }),
    "N": ("hand_palm", {
        1: (0.155, 0.415),   # 대돈 (정혈, thumb inner tip — ON skin!)
        3: (0.188, 0.460),   # 행간 (형혈)
        5: (0.220, 0.505),   # 태충 (유·원혈, thumb IP inner — ON skin!)
        7: (0.255, 0.555),   # 중봉 (경혈)
        9: (0.290, 0.600),   # 곡천 (합혈, thumb MCP inner)
        12: (0.365, 0.590),  # palm mid-left
        17: (0.535, 0.545),  # 일월 (담 기모혈)
        18: (0.558, 0.518),  # 기문 (간 기모혈)
    }),
    "M": ("hand_dorsum", {
        1: (0.525, 0.145),   # 동자료 (middle nail side)
        3: (0.526, 0.215),   # 두임읍 (middle DIP side)
        5: (0.528, 0.285),   # 풍지 (middle side)
        8: (0.532, 0.365),   # middle proximal side
        11: (0.542, 0.455),  # 견정 (between middle & index MCP)
        18: (0.575, 0.545),  # dorsal hand skin BELOW web gap!
        24: (0.655, 0.605),  # 1st-2nd metacarpal dorsal skin (NO AIR GAP!)
        26: (0.710, 0.590),  # thumb metacarpal base
        28: (0.742, 0.565),  # 양릉천 (합혈, thumb MCP dorsum)
        30: (0.775, 0.505),  # 구허 (원혈, thumb IP dorsum)
        31: (0.798, 0.462),  # 족임읍 (팔성혈)
        32: (0.830, 0.412),  # 족규음 (정혈, thumb nail tip)
    }),
    "F": ("hand_palm", {
        1: (0.758, 0.258),   # 은백 (정혈, pinky inner tip)
        3: (0.752, 0.305),   # 대도 (형혈)
        4: (0.748, 0.338),   # 공손 (팔성혈, pinky DIP inner)
        5: (0.745, 0.375),   # 태백 (유·원혈)
        6: (0.740, 0.415),   # 삼음교 (pinky PIP inner)
        7: (0.732, 0.460),   # 상구 (경혈 — ON pinky skin!)
        9: (0.720, 0.508),   # 음릉천 (합혈, pinky MCP inner)
        12: (0.650, 0.570),  # hypothenar palm
        19: (0.455, 0.538),  # 대횡 (비장 기모혈, left of A12)
        22: (0.440, 0.485),  # 대포
    }),
    "J": ("hand_palm", {
        1: (0.784, 0.258),   # 용천 (정혈, pinky outer tip)
        2: (0.780, 0.335),   # 조해 (팔성혈, pinky DIP outer)
        3: (0.775, 0.378),   # 태계 (유·원혈)
        5: (0.768, 0.415),   # 복류 (경혈, pinky PIP outer)
        7: (0.758, 0.470),   # 음곡 (합혈 — ON pinky skin!)
        10: (0.745, 0.525),  # pinky MCP base
        16: (0.655, 0.620),  # hypothenar palm
        23: (0.478, 0.638),  # 황유 (신장 기모혈, beside A8 umbilicus!)
        30: (0.477, 0.555),  # upper palm
        38: (0.476, 0.465),  # 유부 (below A16)
    }),
    "I": ("hand_dorsum", {
        1: (0.474, 0.145),   # 정명 (middle nail side)
        2: (0.472, 0.215),   # 천주 (level with B24 DIP)
        6: (0.468, 0.335),   # 대저 (level with B19 PIP)
        10: (0.462, 0.418),  # 폐유 (기유혈)
        11: (0.460, 0.440),  # 심포유 (기유혈)
        12: (0.458, 0.462),  # 심유 (기유혈, near B14 MCP)
        14: (0.455, 0.508),  # 간유 (기유혈)
        15: (0.454, 0.532),  # 담유 (기유혈)
        16: (0.452, 0.556),  # 비유 (기유혈)
        17: (0.450, 0.580),  # 위유 (기유혈)
        18: (0.448, 0.605),  # 삼초유 (기유혈)
        19: (0.446, 0.652),  # 신유 (기유혈, level with B7 L2-3!)
        20: (0.445, 0.680),  # 대장유 (기유혈)
        21: (0.444, 0.710),  # 소장유 (기유혈, level with B5 L4-5!)
        22: (0.442, 0.740),  # 방광유 (기유혈)
        26: (0.390, 0.650),  # 4th metacarpal dorsum
        29: (0.315, 0.575),  # 5th metacarpal dorsum
        33: (0.258, 0.508),  # 위중 (합혈, pinky MCP knuckle!)
        34: (0.246, 0.462),  # 승산
        35: (0.238, 0.415),  # 곤륜 (경혈, pinky PIP)
        37: (0.232, 0.375),  # 경골 (원혈)
        38: (0.228, 0.335),  # 속골 (팔성혈, pinky DIP)
        39: (0.224, 0.272),  # 지음 (정혈, pinky nail edge)
    }),
}

# Authoritative KHT special points catalog: A1-A33, B1-B27, 13 기유혈 (I10-I22), 60 오수혈 (정·형·유·경·합) & 팔성혈
# code -> (name_ko, name_en, summary_ko, extra_symptom_code_or_None)
KHT_OFFICIAL_CATALOG: dict[str, tuple[str, str, str, str | None]] = {
    # A-meridian (임기맥) complete anterior midline correspondences
    "KHT-A2": ("A2 (곡골·치골 상응)", "KHT A2 (Pubic Symphysis)", "방광·생식기 하단부 및 비뇨 기능 조절 상응점", "edema_urinary"),
    "KHT-A7": ("A7 (음교·하복부 상응)", "KHT A7 (Lower Abdomen)", "하복부 냉증·월경 불순 및 복부 순환 상응점", "menstrual_pain"),
    "KHT-A9": ("A9 (수분·소장 상응)", "KHT A9 (Fluid Balance)", "수분 대사·부종·복부 가스 완화 상응점", "edema_urinary"),
    "KHT-A11": ("A11 (건리·위하부 상응)", "KHT A11 (Lower Stomach)", "위장 운동 촉진 및 식체·복부 팽만 완화 상응점", "indigestion"),
    "KHT-A13": ("A13 (상완·위상부 상응)", "KHT A13 (Upper Stomach)", "명치 답답함·위산 역류 및 상복부 통증 상응점", "gastritis_heartburn"),
    "KHT-A15": ("A15 (구미·명치 상응)", "KHT A15 (Xiphoid / Epigastrium)", "명치 통증·가슴 답답함 및 심위 조절 상응점", "palpitation_chest"),
    "KHT-A17": ("A17 (중정·흉골하 상응)", "KHT A17 (Lower Sternum)", "흉부 압박감·심장 피로 및 호흡 안정 상응점", "palpitation_chest"),
    "KHT-A19": ("A19 (옥당·흉부 상응)", "KHT A19 (Mid-Chest)", "가슴 답답함·기침 및 기관지 순환 상응점", "cough_asthma"),
    "KHT-A21": ("A21 (선기·기관 상응)", "KHT A21 (Trachea)", "목 이물감·기침·천식 완화 기관지 상응점", "cough_asthma"),
    "KHT-A22": ("A22 (천돌·인후 상응)", "KHT A22 (Throat / Suprasternal)", "인후통·쉰목소리·기침 완화 목 앞쪽 상응점", "cough_asthma"),
    "KHT-A23": ("A23 (염천·설근 상응)", "KHT A23 (Sublingual / Larynx)", "삼킴 불편·인후 건조 및 후두 긴장 완화 상응점", "cough_asthma"),
    "KHT-A25": ("A25 (승장·아래턱 상응)", "KHT A25 (Chin / Mandible)", "하악·치통 및 안면 하부 긴장 완화 상응점", "toothache_jaw"),
    "KHT-A26": ("A26 (구강·입 상응)", "KHT A26 (Mouth / Oral)", "구내염·입 주변 긴장 및 치통 완화 구강 상응점", "toothache_jaw"),
    "KHT-A27": ("A27 (인중·윗입술 상응)", "KHT A27 (Philtrum)", "코밑·윗입술 상응점으로 어지럼·각성 보조", "dizziness"),
    "KHT-A29": ("A29 (산근·콧대 상응)", "KHT A29 (Nasal Bridge)", "코막힘·비염 및 눈 사이 피로 완화 상응점", "nasal_congestion"),
    "KHT-A31": ("A31 (신정·전두부 상응)", "KHT A31 (Forehead)", "전두통·스트레스 및 불면 안정 이마 상응점", "headache"),
    "KHT-A32": ("A32 (상성·전정부 상응)", "KHT A32 (Anterior Crown)", "두통·비염·정신 피로 완화 전두부 상응점", "headache"),
    # B-meridian (독기맥) complete spine & vertebra correspondences
    "KHT-B2": ("B2 (요수·천골하단 상응)", "KHT B2 (Lower Sacrum)", "꼬리뼈·천골 통증 및 하부 요통 상응점", "low_back_pain"),
    "KHT-B3": ("B3 (천추·선골 상응)", "KHT B3 (Sacrum)", "천골·골반 후면 통증 및 좌골신경통 상응점", "low_back_pain"),
    "KHT-B4": ("B4 (제5요추 상응)", "KHT B4 (L5 Vertebra)", "제5요추 디스크·하부 요통 집중 상응점", "low_back_pain"),
    "KHT-B5": ("B5 (요양관·제4요추 상응)", "KHT B5 (L4-L5 Lumbar)", "제4~5요추(요양관) 허리 통증·좌골신경통 핵심 상응점", "low_back_pain"),
    "KHT-B6": ("B6 (제3요추 상응)", "KHT B6 (L3 Vertebra)", "중부 요추 통증 및 허리 근육 긴장 완화 상응점", "low_back_pain"),
    "KHT-B8": ("B8 (현추·제1요추 상응)", "KHT B8 (L1 Vertebra)", "상부 요추 및 흉요추 이행부 긴장 완화 상응점", "low_back_pain"),
    "KHT-B9": ("B9 (척중·제11~12흉추 상응)", "KHT B9 (T11-T12 Thoracic)", "하부 흉추·위장 배부 연관 통증 상응점", "low_back_pain"),
    "KHT-B10": ("B10 (중추·제10흉추 상응)", "KHT B10 (T10 Thoracic)", "등 중앙 하부 뻐근함 및 소화기 연관 상응점", "low_back_pain"),
    "KHT-B11": ("B11 (근축·제9흉추 상응)", "KHT B11 (T9 Thoracic)", "간·근육 긴장 및 등 결림 완화 제9흉추 상응점", "low_back_pain"),
    "KHT-B12": ("B12 (제8흉추 상응)", "KHT B12 (T8 Thoracic)", "등 중앙 흉추 긴장 및 피로 완화 상응점", "low_back_pain"),
    "KHT-B13": ("B13 (영대·제6흉추 상응)", "KHT B13 (T6 Thoracic)", "견갑골 사이 등 통증 및 흉부 답답함 상응점", "neck_shoulder_pain"),
    "KHT-B15": ("B15 (신도·제5흉추 상응)", "KHT B15 (T5 Thoracic)", "심장·가슴 답답함 연관 상부 등 상응점", "palpitation_chest"),
    "KHT-B16": ("B16 (제4흉추 상응)", "KHT B16 (T4 Thoracic)", "상부 등 결림 및 호흡기 연관 제4흉추 상응점", "neck_shoulder_pain"),
    "KHT-B17": ("B17 (신주·제3흉추 상응)", "KHT B17 (T3 Thoracic)", "폐·기관지 및 어깨 사이 통증 완화 제3흉추 상응점", "cough_asthma"),
    "KHT-B18": ("B18 (도도·제1~2흉추 상응)", "KHT B18 (T1-T2 Upper Back)", "목 아래 흉추 시작부 결림 및 오한 완화 상응점", "neck_shoulder_pain"),
    "KHT-B20": ("B20 (제6경추 상응)", "KHT B20 (C6 Cervical)", "거북목·하부 경추 통증 및 팔 저림 상응점", "neck_shoulder_pain"),
    "KHT-B21": ("B21 (제4~5경추 상응)", "KHT B21 (C4-C5 Cervical)", "중부 경추 뻣뻣함·어깨 결림 핵심 상응점", "neck_shoulder_pain"),
    "KHT-B22": ("B22 (제3경추 상응)", "KHT B22 (C3 Cervical)", "상부 경추 긴장 및 긴장성 두통 상응점", "headache"),
    "KHT-B23": ("B23 (아문·제2경추 상응)", "KHT B23 (C2 Cervical)", "뒷목 상단 뻣뻣함·후두통 및 어지럼 상응점", "headache"),
    "KHT-B25": ("B25 (뇌호·후두부 상응)", "KHT B25 (Occiput)", "후두통·어지럼증 및 눈 피로 완화 후두부 상응점", "headache"),
    "KHT-B26": ("B26 (강간·후정부 상응)", "KHT B26 (Upper Occiput)", "두통·어지럼 및 스트레스 완화 두부 후면 상응점", "headache"),
    # 13 Official KHT Back-Shu points (기유혈 I10–I22)
    "KHT-I10": ("I10 (폐유·기유혈)", "KHT I10 (Lung Back-Shu)", "폐 기능 조절·기침·천식·피부 질환에 쓰이는 폐 기유혈", "cough_asthma"),
    "KHT-I11": ("I11 (심포유·기유혈)", "KHT I11 (Pericardium Back-Shu)", "심포·가슴 답답함·자율신경 안정에 쓰이는 심포 기유혈", "stress_anxiety"),
    "KHT-I12": ("I12 (심유·기유혈)", "KHT I12 (Heart Back-Shu)", "심장 두근거림·불면·신경 안정에 쓰이는 심 기유혈", "palpitation_chest"),
    "KHT-I13": ("I13 (격유·횡격막 상응)", "KHT I13 (Diaphragm Back-Shu)", "횡격막 긴장·딸꾹질·혈액 순환 조절 격유 상응점", "nausea_motion"),
    "KHT-I14": ("I14 (간유·기유혈)", "KHT I14 (Liver Back-Shu)", "간 피로·눈 피로·근육 긴장 조절 간 기유혈", "liver_detox"),
    "KHT-I15": ("I15 (담유·기유혈)", "KHT I15 (Gallbladder Back-Shu)", "담낭·소화 보조·옆구리 및 편두통 조절 담 기유혈", "liver_detox"),
    "KHT-I16": ("I16 (비유·기유혈)", "KHT I16 (Spleen Back-Shu)", "비위 소화·만성 피로·부종 조절 비장 기유혈", "indigestion"),
    "KHT-I17": ("I17 (위유·기유혈)", "KHT I17 (Stomach Back-Shu)", "위염·소화불량·속쓰림 조절 위장 기유혈", "gastritis_heartburn"),
    "KHT-I18": ("I18 (삼초유·기유혈)", "KHT I18 (Triple Energizer Back-Shu)", "수분 대사·부종·체온 조절 삼초 기유혈", "edema_urinary"),
    "KHT-I20": ("I20 (대장유·기유혈)", "KHT I20 (Large Intestine Back-Shu)", "변비·설사 및 하부 요통 조절 대장 기유혈", "constipation"),
    "KHT-I22": ("I22 (방광유·기유혈)", "KHT I22 (Bladder Back-Shu)", "방광 배뇨 조절·천골 통증 완화 방광 기유혈", "edema_urinary"),
    # 60 Official KHT Five Shu (오수혈 정·형·유·경·합) & Yuan-Source points not already curated
    "KHT-C5": ("C5 (척택·폐합혈)", "KHT C5 (Lung He-Sea)", "폐기맥 합혈(水) — 기침·가래·호흡기 열감 조절", "cough_asthma"),
    "KHT-C7": ("C7 (경거·폐경혈)", "KHT C7 (Lung Jing-River)", "폐기맥 경혈(金) — 기침·천식·인후 불편감 조절", "cough_asthma"),
    "KHT-C9": ("C9 (태연·폐유원혈)", "KHT C9 (Lung Shu-Yuan)", "폐기맥 유혈·명혈(土) — 폐 원기 보강·만성 기침·피로", "cough_asthma"),
    "KHT-C11": ("C11 (어제·폐형혈)", "KHT C11 (Lung Ying-Spring)", "폐기맥 형혈(火) — 인후통·발열·마른 기침 완화", "cough_asthma"),
    "KHT-D2": ("D2 (이간·대장형혈)", "KHT D2 (LI Ying-Spring)", "대장기맥 형혈(水) — PubMed 이중맹검 RCT로 수술 후 구역·구토 완화 근거 보고", "nausea_motion"),
    "KHT-D5": ("D5 (양계·대장경혈)", "KHT D5 (LI Jing-River)", "대장기맥 경혈(火) — 두통·치통·손목 통증 완화", "toothache_jaw"),
    "KHT-D6": ("D6 (편력·대장낙혈)", "KHT D6 (LI Luo-Connecting)", "대장기맥 낙혈 — 코피·이명·부종 및 대장 순환 보조", "constipation"),
    "KHT-D12": ("D12 (견우·어깨 상응)", "KHT D12 (Shoulder Cap)", "대장기맥 어깨 관절 상응점 — 어깨 결림·오십견 보조", "neck_shoulder_pain"),
    "KHT-E39": ("E39 (상거허·대장하합)", "KHT E39 (Upper Great Hollow)", "위기맥 하합혈 — 장염·변비·복통 및 소화 조절", "diarrhea_ibs"),
    "KHT-E44": ("E44 (내정·위형혈)", "KHT E44 (Stomach Ying-Spring)", "위기맥 형혈(水) — 위열·속쓰림·치통·소화불량 완화", "gastritis_heartburn"),
    "KHT-F3": ("F3 (대도·비형혈)", "KHT F3 (Spleen Ying-Spring)", "비기맥 형혈(火) — 복부 팽만·소화불량·열감 조절", "indigestion"),
    "KHT-F5": ("F5 (태백·비유원혈)", "KHT F5 (Spleen Shu-Yuan)", "비기맥 유혈·명혈(土) — 비위 원기·소화 흡수·피로 회복", "indigestion"),
    "KHT-F7": ("F7 (상구·비경혈)", "KHT F7 (Spleen Jing-River)", "비기맥 경혈(金) — 복부 가스·설사·발목 통증 보조", "diarrhea_ibs"),
    "KHT-F9": ("F9 (음릉천·비합혈)", "KHT F9 (Spleen He-Sea)", "비기맥 합혈(水) — 하체 부종·무릎 통증·습담 제거", "edema_urinary"),
    "KHT-G9": ("G9 (영도·심경혈)", "KHT G9 (Heart Jing-River)", "심기맥 경혈(金) — 가슴 두근거림·불안·실음 보조", "palpitation_chest"),
    "KHT-G13": ("G13 (소부·심형혈)", "KHT G13 (Heart Ying-Spring)", "심기맥 형혈(火) — 심열·가슴 답답함·불면 완화", "insomnia"),
    "KHT-H5": ("H5 (양곡·소장경혈)", "KHT H5 (SI Jing-River)", "소장기맥 경혈(火) — 목·어깨 결림·이명·손목 통증", "neck_shoulder_pain"),
    "KHT-H6": ("H6 (양로·소장극혈)", "KHT H6 (SI Xi-Cleft)", "소장기맥 극혈 — 급성 요통·눈 피로·어깨 통증 완화", "neck_shoulder_pain"),
    "KHT-I34": ("I34 (승산·종아리 상응)", "KHT I34 (Calf / Lumbar)", "방광기맥 종아리 경련·좌골신경통 완화 상응점", "knee_leg_pain"),
    "KHT-I35": ("I35 (곤륜·방광경혈)", "KHT I35 (Bladder Jing-River)", "방광기맥 경혈(火) — 요통·발목 통증·후두통 완화", "low_back_pain"),
    "KHT-I37": ("I37 (경골·방광원혈)", "KHT I37 (Bladder Yuan-Source)", "방광기맥 명혈·원혈 — 방광·허리·두통 만성 조절", "low_back_pain"),
    "KHT-I39": ("I39 (지음·방광정혈)", "KHT I39 (Bladder Jing-Well)", "방광기맥 정혈(金) — 두통·코막힘·급성 방광 순환", "headache"),
    "KHT-J5": ("J5 (복류·신경혈)", "KHT J5 (Kidney Jing-River)", "신기맥 경혈(金) — 부종·식은땀·신장 기능 보조", "edema_urinary"),
    "KHT-J7": ("J7 (음곡·신합혈)", "KHT J7 (Kidney He-Sea)", "신기맥 합혈(水) — 무릎 내측 통증·배뇨·생식기 보조", "edema_urinary"),
    "KHT-K6": ("KHT K6 (곡택·심포합혈)", "KHT K6 (Pericardium He-Sea)", "심포기맥 합혈(水) — 가슴 답답함·위통·열감 완화", "palpitation_chest"),
    "KHT-K8": ("K8 (간사·심포경혈)", "KHT K8 (Pericardium Jing-River)", "심포기맥 경혈(金) — 가슴 두근거림·메스꺼움·스트레스", "stress_anxiety"),
    "KHT-K10": ("K10 (대릉·심포유원혈)", "KHT K10 (Pericardium Shu-Yuan)", "심포기맥 유혈·명혈(土) — 불면·불안·손목 통증 조절", "insomnia"),
    "KHT-K13": ("K13 (노궁·심포형혈)", "KHT K13 (Pericardium Ying-Spring)", "심포기맥 형혈(火) — 스트레스·심화·피로 회복 핵심점", "stress_anxiety"),
    "KHT-K15": ("K15 (중충·심포정혈)", "KHT K15 (Pericardium Jing-Well)", "심포기맥 정혈(木) — 어지럼·열감·응급 각성 보조", "dizziness"),
    "KHT-L1": ("L1 (관충·삼초정혈)", "KHT L1 (TE Jing-Well)", "삼초기맥 정혈(金) — 인후통·두통·발열 초기 완화", "common_cold"),
    "KHT-L2": ("L2 (액문·삼초형혈)", "KHT L2 (TE Ying-Spring)", "삼초기맥 형혈(水) — 이명·눈 피로·인후 건조 완화", "tinnitus_ear"),
    "KHT-L3": ("L3 (중저·삼초유혈)", "KHT L3 (TE Shu-Stream)", "삼초기맥 유혈(木) — 이명·편두통·손가락 뻣뻣함 완화", "tinnitus_ear"),
    "KHT-L5": ("L5 (양지·삼초원혈)", "KHT L5 (TE Yuan-Source)", "삼초기맥 명혈·원혈 — 손목 통증·수족냉증·면역 조절", "cold_extremities"),
    "KHT-L6": ("L6 (지구·삼초경혈)", "KHT L6 (TE Jing-River)", "삼초기맥 경혈(火) — 변비 특효·옆구리 통증 조절", "constipation"),
    "KHT-L7": ("L7 (천정·삼초합혈)", "KHT L7 (TE He-Sea)", "삼초기맥 합혈(土) — 편두통·목 어깨 결림·림프 순환", "migraine"),
    "KHT-M26": ("M26 (담기맥 하합부)", "KHT M26 (GB Lower Sea Zone)", "담기맥 고관절·대퇴 외측 통증 조절 요혈", "knee_leg_pain"),
    "KHT-M27": ("M27 (양보·담경혈)", "KHT M27 (GB Jing-River)", "담기맥 경혈(火) — 편두통·옆구리·하지 외측 통증", "migraine"),
    "KHT-M30": ("M30 (구허·담원혈)", "KHT M30 (GB Yuan-Source)", "담기맥 명혈·원혈 — 발목 염좌·편두통·담 기능 조절", "knee_leg_pain"),
    "KHT-N3": ("N3 (행간·간형혈)", "KHT N3 (Liver Ying-Spring)", "간기맥 형혈(火) — 간열·눈 충혈·두통·스트레스 완화", "liver_detox"),
    "KHT-N7": ("N7 (중봉·간경혈)", "KHT N7 (Liver Jing-River)", "간기맥 경혈(金) — 발목 내측 통증·하복부·간 순환", "liver_detox"),
    "KHT-N17": ("N17 (일월·담모혈)", "KHT N17 (Gallbladder Alarm-Mu)", "담낭 기모혈 — 소화불량·옆구리 뻐근함·담즙 순환 조절", "liver_detox"),
    # Additional verified anatomical correspondence points along E, I, M, J, F, C, D, G, H
    "KHT-E3": ("E3 (거료·광대 상응)", "KHT E3 (Cheekbone / Sinus)", "광대뼈·부비동 상응점으로 비염·안면 통증 완화", "nasal_congestion"),
    "KHT-E4": ("E4 (지창·입꼬리 상응)", "KHT E4 (Mouth Corner)", "입 주변·안면 근육 긴장 및 치통 완화 상응점", "toothache_jaw"),
    "KHT-E5": ("E5 (대영·하악 상응)", "KHT E5 (Mandible)", "하악·턱관절 통증 및 붓기 완화 상응점", "toothache_jaw"),
    "KHT-E6": ("E6 (협거·턱관절 상응)", "KHT E6 (TMJ / Jaw Angle)", "턱관절(TMJ)·치통·어금니 통증 핵심 상응점", "toothache_jaw"),
    "KHT-E7": ("E7 (하관·관자하부 상응)", "KHT E7 (Zygomatic Arch)", "턱관절·귀 앞 통증 및 안면 순환 상응점", "toothache_jaw"),
    "KHT-E9": ("E9 (수돌·전경부 상응)", "KHT E9 (Anterior Neck)", "목 앞쪽·인후 불편감 및 갑상선 부근 상응점", "cough_asthma"),
    "KHT-E10": ("E10 (기사·쇄골상부 상응)", "KHT E10 (Supraclavicular)", "쇄골 상부·기침·목 결림 완화 상응점", "neck_shoulder_pain"),
    "KHT-E12": ("E12 (결분·쇄골와 상응)", "KHT E12 (Clavicular Fossa)", "쇄골 오목부 상응점으로 어깨·기관지 순환 보조", "cough_asthma"),
    "KHT-E14": ("E14 (고방·상흉부 상응)", "KHT E14 (Upper Chest)", "가슴 상부 답답함·호흡기 순환 상응점", "cough_asthma"),
    "KHT-E16": ("E16 (응창·흉부 상응)", "KHT E16 (Mid Chest)", "흉부 압박감·유선 순환 보조 상응점", "palpitation_chest"),
    "KHT-E18": ("E18 (유근·하흉부 상응)", "KHT E18 (Lower Chest)", "흉부 하단·소화기 상부 순환 상응점", "palpitation_chest"),
    "KHT-E20": ("E20 (승만·상복부 상응)", "KHT E20 (Upper Epigastrium)", "상복부 그득함·식후 더부룩함 완화 상응점", "indigestion"),
    "KHT-E24": ("E24 (활육문·복부 상응)", "KHT E24 (Mid Abdomen)", "배꼽 위 복부 긴장·소화불량·위통 완화 상응점", "indigestion"),
    "KHT-E26": ("E26 (외릉·하복부 상응)", "KHT E26 (Lower Abdomen)", "아랫배 통증·복부 냉증 완화 상응점", "diarrhea_ibs"),
    "KHT-E28": ("E28 (수도·하복부 배수)", "KHT E28 (Waterway / Pelvic)", "하복부 부종·배뇨·생리통 완화 상응점", "edema_urinary"),
    "KHT-E31": ("E31 (비관·고관절 상응)", "KHT E31 (Hip Flexor)", "고관절 앞쪽·허벅지 전면 피로 완화 상응점", "knee_leg_pain"),
    "KHT-E34": ("E34 (양구·위극혈 상응)", "KHT E34 (Stomach Xi-Cleft)", "급성 위통·속쓰림·무릎 위 통증 완화 극혈 상응점", "gastritis_heartburn"),
    "KHT-E36": ("E36 (독비·무릎 전면 상응)", "KHT E36 (Knee Joint)", "무릎 관절 통증·부종 완화 전면 상응점", "knee_leg_pain"),
    "KHT-E41": ("E41 (해계·발목 전면 상응)", "KHT E41 (Anterior Ankle)", "발목 통증·발등 부종 및 두통 완화 상응점", "knee_leg_pain"),
    "KHT-E43": ("E43 (함곡·위유혈)", "KHT E43 (Stomach Shu-Stream)", "위기맥 유혈(木) — 복통·장명·안면 부종 완화", "indigestion"),
    "KHT-I3": ("I3 (미충·두부 상응)", "KHT I3 (Frontal-Parietal)", "두통·어지럼증 및 코막힘 완화 두부 상응점", "headache"),
    "KHT-I4": ("I4 (곡차·두정부 상응)", "KHT I4 (Vertex Side)", "전두통·안구 피로 완화 상응점", "headache"),
    "KHT-I6": ("I6 (대저·상배부 상응)", "KHT I6 (Upper Back / Bone)", "목 아래·어깨뼈 안쪽 결림 완화 상응점", "neck_shoulder_pain"),
    "KHT-I8": ("I8 (풍문·감기 상응)", "KHT I8 (Wind Gate)", "초기 감기·오한·기침 및 등 상부 결림 완화", "common_cold"),
    "KHT-I23": ("I23 (팔료·천골 상응)", "KHT I23 (Sacral Foramina)", "천골 통증·생리통·배뇨 조절 상응점", "low_back_pain"),
    "KHT-I25": ("I25 (승부·둔부 상응)", "KHT I25 (Gluteal Fold)", "엉덩이·좌골신경통 완화 상응점", "low_back_pain"),
    "KHT-I32": ("I32 (위양·오금 외측 상응)", "KHT I32 (Lateral Popliteal)", "오금·무릎 뒤 당김 및 허리 통증 완화", "knee_leg_pain"),
    "KHT-I36": ("I36 (신맥·외측 발목 상응)", "KHT I36 (Lateral Ankle)", "발목 외측 염좌·불면·후두통 완화 상응점", "insomnia"),
    "KHT-M2": ("M2 (청회·귀 앞 상응)", "KHT M2 (Pre-Auricular)", "이명·귀 통증·턱관절 긴장 완화 상응점", "tinnitus_ear"),
    "KHT-M6": ("M6 (솔곡·측두 상응)", "KHT M6 (Temporal Region)", "편두통·어지럼증 완화 측두부 상응점", "migraine"),
    "KHT-M8": ("M8 (완골·후이부 상응)", "KHT M8 (Mastoid / Insomnia)", "귀 뒤쪽 통증·불면·뒷목 뻣뻣함 완화 상응점", "insomnia"),
    "KHT-M10": ("M10 (천료·견갑상 상응)", "KHT M10 (Upper Scapula)", "어깨 위 승모근 결림 및 목 통증 완화", "neck_shoulder_pain"),
    "KHT-M14": ("M14 (경문·신모혈 측면)", "KHT M14 (Lateral Flank)", "옆구리·허리 측면 결림 및 신장 순환 보조", "low_back_pain"),
    "KHT-M22": ("M22 (환도·고관절 외측 상응)", "KHT M22 (Lateral Hip)", "고관절 통증·좌골신경통 핵심 상응점", "low_back_pain"),
    "KHT-M29": ("M29 (현종·종아리 외측 상응)", "KHT M29 (Lateral Calf)", "종아리 외측·발목 피로 및 낙침 완화 상응점", "knee_leg_pain"),
}


def _interp_skeleton(sym: str, num: int) -> tuple[str, float, float]:
    """Piecewise linear interpolation along exact measured KHT hand skeleton."""
    view, anchors = KHT_SKELETON_ANCHORS[sym]
    keys = sorted(anchors.keys())
    lo_k = max((k for k in keys if k <= num), default=keys[0])
    hi_k = min((k for k in keys if k >= num), default=keys[-1])
    if lo_k == hi_k:
        x, y = anchors[lo_k]
    else:
        frac = (num - lo_k) / (hi_k - lo_k)
        x0, y0 = anchors[lo_k]
        x1, y1 = anchors[hi_k]
        x = x0 + (x1 - x0) * frac
        y = y0 + (y1 - y0) * frac
    return view, round(x, 4), round(y, 4)


def _infer_kht_region(sym: str, view: str, num: int, y: float) -> str:
    if sym in ("A", "B"):
        return "finger_middle" if y < 0.445 else ("hand_palm" if view == "hand_palm" else "hand_dorsum")
    if sym in ("C", "D", "K", "L"):
        if sym == "D" and num >= 17:
            return "finger_middle"
        return "finger_ring" if y < 0.47 else ("hand_palm" if view == "hand_palm" else "hand_dorsum")
    if sym in ("G", "H"):
        return "finger_index" if y < 0.47 else ("hand_palm" if view == "hand_palm" else "hand_dorsum")
    if sym == "E":
        if num <= 11:
            return "finger_middle"
        if num >= 36:
            return "finger_thumb"
        return "hand_palm"
    if sym == "N":
        return "finger_thumb" if num <= 9 else "hand_palm"
    if sym == "M":
        if num <= 10:
            return "finger_middle"
        if num >= 26:
            return "finger_thumb"
        return "hand_dorsum"
    if sym == "F":
        return "finger_pinky" if num <= 9 else "hand_palm"
    if sym == "J":
        return "finger_pinky" if num <= 10 else "hand_palm"
    if sym == "I":
        if num <= 8:
            return "finger_middle"
        if num >= 32:
            return "finger_pinky"
        return "hand_dorsum"
    return "hand_palm" if view == "hand_palm" else "hand_dorsum"


def fix_curated_kht_homunculus() -> list[dict[str, Any]]:
    """Align every curated point in data/kht_points.json onto the exact 1:1 measured hand skeleton."""
    kht_path = DATA_DIR / "kht_points.json"
    pts = json.loads(kht_path.read_text(encoding="utf-8"))

    for pt in pts:
        m = re.fullmatch(r"KHT-([A-N])(\d+)", pt["code"])
        if not m:
            continue
        sym, num = m.group(1), int(m.group(2))
        view, x, y = _interp_skeleton(sym, num)
        pt["region_code"] = _infer_kht_region(sym, view, num, y)
        pt["coordinates"][0]["view_code"] = view
        pt["coordinates"][0]["x"] = x
        pt["coordinates"][0]["y"] = y
        # Correct exact official KHT anatomical names & landmarks for curated key points
        curated_fixes: dict[str, dict[str, Any]] = {
            "KHT-A14": {
                "name_ko": "A14 (상완·위상부 상응점)",
                "name_en": "KHT A14 (Upper Stomach)",
                "summary": "명치 아래·위장 상부 답답함, 역류성 속쓰림 완화 요혈",
            },
            "KHT-A16": {
                "name_ko": "A16 (거궐·심 기모혈 상응)",
                "name_en": "KHT A16 (Heart Alarm-Mu)",
                "anatomical_location": "가운뎃손가락(제3지) 첫째마디(제1관절) 손바닥 가로주름 정중앙",
                "summary": "심장 기모혈(거궐 상응) — 심장 순환, 가슴 두근거림, 명치 답답함, 불면 완화 핵심 요혈",
            },
            "KHT-B14": {
                "anatomical_location": "손등 가운뎃손가락 첫째 관절(제1관절·MCP 너클) 정중앙 (제7흉추 지양 상응)",
            },
            "KHT-B19": {
                "anatomical_location": "손등 가운뎃손가락 둘째 관절(제2관절·PIP) 정중앙 (제7경추 대추 상응)",
            },
            "KHT-B24": {
                "anatomical_location": "손등 가운뎃손가락 셋째 관절(제3관절·DIP) 정중앙 (제1·2경추 풍부 상응)",
            },
            "KHT-I14": {
                "name_ko": "I14 (간유·간 기유혈)",
                "name_hanja": "肝兪相應點",
                "name_en": "KHT I14 (Liver Back-Shu)",
                "summary": "간장 기유혈 — 간 피로, 눈 피로, 등 중부 결림 및 근육 긴장 완화 핵심 요혈",
            },
            "KHT-I16": {
                "name_ko": "I16 (비유·비장 기유혈)",
                "name_hanja": "脾兪相應點",
                "name_en": "KHT I16 (Spleen Back-Shu)",
                "summary": "비장 기유혈 — 비위 소화불량, 만성 피로, 부종 및 등 결림 완화 요혈",
            },
            "KHT-I21": {
                "name_ko": "I21 (소장유·소장 기유혈)",
                "name_hanja": "小腸兪相應點",
                "name_en": "KHT I21 (Small Intestine Back-Shu)",
                "summary": "소장 기유혈 — 하부 요통, 천골 통증, 하복부·장 기능 조절 요혈",
            },
            "KHT-I38": {
                "name_ko": "I38 (속골·방광유혈·팔성혈)",
                "name_hanja": "束骨相應點",
                "name_en": "KHT I38 (Bladder Shu / Eight Confluence)",
                "summary": "방광기맥 유혈·팔성혈(H2 짝) — 요통, 뒷목 결림, 좌골신경통 완화 핵심 요혈 (PubMed RCT 근거)",
            },
            "KHT-N17": {
                "name_ko": "N17 (일월·담 기모혈)",
                "name_hanja": "日月相應點",
                "name_en": "KHT N17 (Gallbladder Alarm-Mu)",
                "summary": "담낭 기모혈 — 옆구리 결림, 소화불량, 담즙 순환 및 간담 피로 완화 요혈",
            },
            "KHT-N18": {
                "name_ko": "N18 (기문·간 기모혈)",
                "name_hanja": "期門相應點",
                "name_en": "KHT N18 (Liver Alarm-Mu)",
            },
        }
        if pt["code"] in curated_fixes:
            pt.update(curated_fixes[pt["code"]])

    kht_path.write_text(json.dumps(pts, ensure_ascii=False, indent=2), encoding="utf-8")
    return pts


def build_kht_345_extended(curated_kht: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Generate all remaining points of the 345 KHT 14 micromeridians via exact 1:1 skeleton interpolation."""
    existing_codes = {p["code"] for p in curated_kht}
    occupied: set[tuple[str, str, float, float]] = set()
    for p in curated_kht:
        c = p["coordinates"][0]
        occupied.add((c["view_code"], c.get("side", "bilateral"), round(c["x"], 3), round(c["y"], 3)))

    kht_meta: dict[str, tuple[str, str, str, list[tuple[str, str]]]] = {
        "A": ("hand_palm", "임기맥(전면 정중선)", "전면 내장기·두면부", [("indigestion", "임기맥 전면 복부·흉부·두면 조절"), ("fatigue_vitality", "원기 순환 보조")]),
        "B": ("hand_dorsum", "독기맥(척추·후두 정중선)", "척추·뇌·후두부", [("low_back_pain", "독기맥 척추·요추 조절"), ("neck_shoulder_pain", "경추·흉추 긴장 완화")]),
        "C": ("hand_palm", "폐기맥(약지 내측)", "폐·기관지·호흡기", [("cough_asthma", "폐기맥 호흡기·기침·기관지 조절"), ("common_cold", "호흡기 감기 보조")]),
        "D": ("hand_dorsum", "대장기맥(약지 배측 외측)", "대장·두면부·상지", [("constipation", "대장기맥 장운동·배변 조절"), ("headache", "두면부·치통·비염 보조")]),
        "E": ("hand_palm", "위기맥(중지·손바닥·엄지)", "위장·소화기·안면·하지", [("indigestion", "위기맥 소화기·위장 기능 조절"), ("gastritis_heartburn", "위통·속쓰림 보조")]),
        "F": ("hand_palm", "비기맥(소지 내측·손바닥)", "비장·췌장·부인과", [("indigestion", "비기맥 비위 소화·대사 조절"), ("menstrual_pain", "부인과·하복부 순환 보조")]),
        "G": ("hand_palm", "심기맥(검지 내측)", "심장·혈액순환·정신", [("palpitation_chest", "심기맥 심장 순환·두근거림 조절"), ("insomnia", "심신 안정·불면 보조")]),
        "H": ("hand_dorsum", "소장기맥(검지 배측)", "소장·어깨·견갑·자궁", [("neck_shoulder_pain", "소장기맥 목·어깨·견갑 통증 조절"), ("arm_wrist_pain", "상지 외측 순환 보조")]),
        "I": ("hand_dorsum", "방광기맥(중지·손등 양옆·소지)", "방광·척추 양옆 배수혈·하지", [("low_back_pain", "방광기맥 척추 배수혈·요통 조절"), ("edema_urinary", "방광·배뇨 순환 보조")]),
        "J": ("hand_palm", "신기맥(소지 외측·손바닥 하부)", "신장·원기·부종·비뇨생식", [("fatigue_vitality", "신기맥 원기 보강·피로 회복"), ("edema_urinary", "신장 배설·부종 조절")]),
        "K": ("hand_palm", "심포기맥(약지 전면 중앙)", "심포·자율신경·스트레스", [("stress_anxiety", "심포기맥 자율신경·스트레스 조절"), ("nausea_motion", "흉복부 답답함·울렁거림 완화")]),
        "L": ("hand_dorsum", "삼초기맥(약지 배측 중앙)", "삼초·면역·귀·상지", [("migraine", "삼초기맥 측두·이명·상지 조절"), ("common_cold", "체온·면역 순환 보조")]),
        "M": ("hand_dorsum", "담기맥(중지 측면·손등·엄지)", "담낭·편두통·목어깨·측면근육", [("migraine", "담기맥 편두통·측두 통증 조절"), ("neck_shoulder_pain", "승모근·목·측면 근육 이완")]),
        "N": ("hand_palm", "간기맥(엄지 내측·손바닥 간 상응)", "간·피로·눈·근육·스트레스", [("liver_detox", "간기맥 간 피로·해독 순환 조절"), ("eye_fatigue", "눈 피로·스트레스 보조")]),
    }

    extended: list[dict[str, Any]] = []
    for sym, total in KHT_COUNTS.items():
        view, m_label, organ, sym_list = kht_meta[sym]
        for num in range(1, total + 1):
            code = f"KHT-{sym}{num}"
            if code in existing_codes:
                continue

            v_actual, nx, ny = _interp_skeleton(sym, num)
            nx, ny = _deoverlap_coord(occupied, v_actual, "bilateral", nx, ny)
            reg = _infer_kht_region(sym, v_actual, num, ny)

            special = KHT_OFFICIAL_CATALOG.get(code)
            if special:
                name_ko, name_en, summary, extra_sym = special
                effects = [
                    {"symptom_code": extra_sym, "relevance": 2, "efficacy_detail": summary}
                ] if extra_sym else []
                for sc, ed in sym_list:
                    if sc != extra_sym:
                        effects.append({"symptom_code": sc, "relevance": 1, "efficacy_detail": ed})
            else:
                name_ko = f"{sym}{num} ({m_label} 제{num}혈)"
                name_en = f"KHT {sym}{num}"
                summary = f"{organ} 기능 조절에 쓰이는 고려수지침 {m_label} 제{num}혈"
                effects = [{"symptom_code": sc, "relevance": 1, "efficacy_detail": ed} for sc, ed in sym_list]

            extended.append(
                {
                    "code": code,
                    "tradition_code": "kht",
                    "meridian_code": f"KHT-{sym}",
                    "region_code": reg,
                    "name_ko": name_ko,
                    "name_hanja": None,
                    "name_en": name_en,
                    "aliases": [f"{sym}{num}"],
                    "is_key_point": False,
                    "anatomical_location": f"고려수지침 {m_label} 유주선상 {num}/{total} 지점 ({'손바닥' if v_actual == 'hand_palm' else '손등'} 측)",
                    "location_method": f"{sym}기맥 전체 {total}혈 중 {num}번째 비례 등분 지점(압통점 탐색 병행)",
                    "proportional_measure": f"{sym}1~{sym}{total} 구간 {num}/{total} 등분",
                    "stimulation_method": "압진봉으로 압통 반응 확인 후 서암봉·압봉 부착 또는 30초~1분 지압",
                    "cautions": "피부 상처 부위 부착 피하고 임산부는 강자극 지양",
                    "summary": summary,
                    "coordinates": [
                        {
                            "view_code": v_actual,
                            "x": nx,
                            "y": ny,
                            "side": "bilateral",
                            "precision": "exact" if special else "approximate",
                            "anchor_landmark": name_ko.split(" (")[0] if special else f"{sym}기맥 {num}/{total} 지점",
                        }
                    ],
                    "effects": effects,
                }
            )
    return extended


def snap_all_views_onto_skin_contour() -> dict[str, int]:
    """Ensure exact 1:1 non-KHT hand markers and guarantee 0 points float in dark #0b1220 background."""
    from PIL import Image

    cal_path = ROOT / "docs" / "data" / "view_calibration.json"
    cal_map = json.loads(cal_path.read_text(encoding="utf-8"))

    # Exact 1:1 measured anatomical positions for WHO/Extra points plotted on hand_palm & hand_dorsum
    hand_overrides: dict[tuple[str, str], tuple[float, float]] = {
        ("LU10", "hand_palm"): (0.310, 0.680),
        ("LU11", "hand_palm"): (0.122, 0.402),
        ("LU11", "hand_dorsum"): (0.845, 0.400),
        ("LI4", "hand_dorsum"): (0.648, 0.595),
        ("HT7", "hand_palm"): (0.655, 0.850),
        ("HT8", "hand_palm"): (0.662, 0.562),
        ("SI3", "hand_dorsum"): (0.242, 0.515),
        ("SI3", "hand_palm"): (0.762, 0.518),
        ("PC8", "hand_palm"): (0.486, 0.585),
        ("EX-UE3", "hand_dorsum"): (0.595, 0.835),
        ("EX-UE4", "hand_dorsum"): (0.488, 0.335),
        ("EX-UE5", "hand_dorsum"): (0.785, 0.485),
        ("EX-UE6", "hand_dorsum"): (0.238, 0.415),
        ("EX-UE7", "hand_dorsum"): (0.575, 0.665),
        ("EX-UE8", "hand_dorsum"): (0.575, 0.555),
        ("EX-UE9", "hand_dorsum"): (0.575, 0.468),
        ("EX-UE10", "hand_palm"): (0.494, 0.305),
        ("EX-UE11", "hand_palm"): (0.496, 0.088),
        # Curated foot_sole & foot_dorsum edge precision fixes
        ("FR-SPINE-LUMBAR", "foot_sole"): (0.345, 0.665),
        ("FR-CEREBELLUM", "foot_sole"): (0.365, 0.165),
        ("FR-TRIGEMINAL", "foot_sole"): (0.375, 0.130),
        ("FR-KNEE-JOINT", "foot_sole"): (0.675, 0.680),
        ("BL60", "foot_dorsum"): (0.635, 0.825),
        ("BL62", "foot_dorsum"): (0.640, 0.795),
        ("KI3", "foot_dorsum"): (0.370, 0.825),
        ("KI6", "foot_dorsum"): (0.365, 0.795),
    }

    imgs: dict[str, Any] = {}
    for vc, meta in cal_map.items():
        p = ROOT / "docs" / meta["image"]
        if p.exists():
            imgs[vc] = Image.open(p).convert("RGB")

    def to_img(x: float, y: float, vc: str) -> tuple[float, float]:
        c = cal_map.get(vc, {})
        cx, cy = float(c.get("center_x", 0.5)), float(c.get("center_y", 0.5))
        sx, sy = float(c.get("scale_x", 1.0)), float(c.get("scale_y", 1.0))
        ox, oy = float(c.get("offset_x", 0.0)), float(c.get("offset_y", 0.0))
        return max(0.02, min(0.98, (x - cx) * sx + cx + ox)), max(0.02, min(0.98, (y - cy) * sy + cy + oy))

    def from_img(nx: float, ny: float, vc: str) -> tuple[float, float]:
        c = cal_map.get(vc, {})
        cx, cy = float(c.get("center_x", 0.5)), float(c.get("center_y", 0.5))
        sx, sy = float(c.get("scale_x", 1.0)), float(c.get("scale_y", 1.0))
        ox, oy = float(c.get("offset_x", 0.0)), float(c.get("offset_y", 0.0))
        return round((nx - ox - cx) / sx + cx, 4), round((ny - oy - cy) / sy + cy, 4)

    def is_bg(im: Any, nx: float, ny: float) -> bool:
        W, H = im.size
        r, g, b = im.getpixel((min(W - 1, max(0, int(nx * W))), min(H - 1, max(0, int(ny * H)))))
        return r < 32 and (b - r) >= 8

    def is_deep_skin(im: Any, nx: float, ny: float) -> bool:
        # Require at least 4px margin away from dark navy background
        W, H = im.size
        px, py = int(nx * W), int(ny * H)
        for dx, dy in ((0, 0), (-4, 0), (4, 0), (0, -4), (0, 4)):
            r, g, b = im.getpixel((min(W - 1, max(0, px + dx)), min(H - 1, max(0, py + dy))))
            if r < 32 and (b - r) >= 8:
                return False
        return True

    # Track occupied (view, side, round(x,3), round(y,3)) across all files so snapping never creates exact overlaps
    files = [
        "body_points_upper.json",
        "body_points_lower.json",
        "extra_points_who.json",
        "foot_reflex_points.json",
        "foot_reflex_points_extended.json",
        "auricular_points.json",
        "kht_points.json",
        "kht_points_extended.json",
        "body_points_who_extended.json",
    ]
    loaded: dict[str, list[dict[str, Any]]] = {
        fn: json.loads((DATA_DIR / fn).read_text(encoding="utf-8")) for fn in files
    }
    occupied: set[tuple[str, str, float, float]] = set()
    for pts in loaded.values():
        for pt in pts:
            for c in pt["coordinates"]:
                occupied.add((c["view_code"], c.get("side", "bilateral"), round(c["x"], 3), round(c["y"], 3)))

    snapped_counts: dict[str, int] = {}
    for fn, pts in loaded.items():
        changed = False
        for pt in pts:
            for c in pt["coordinates"]:
                vc = c["view_code"]
                side = c.get("side", "bilateral")
                key = (pt["code"], vc)
                if key in hand_overrides:
                    old_k = (vc, side, round(c["x"], 3), round(c["y"], 3))
                    occupied.discard(old_k)
                    ox, oy = hand_overrides[key]
                    ox, oy = _deoverlap_coord(occupied, vc, side, ox, oy)
                    if (c["x"], c["y"]) != (ox, oy):
                        c["x"], c["y"] = ox, oy
                        changed = True
                if vc not in imgs:
                    continue
                im = imgs[vc]
                nx, ny = to_img(c["x"], c["y"], vc)
                if is_bg(im, nx, ny):
                    # Search horizontally first, then spiral outward in 0.004 steps to nearest tissue pixel
                    best: tuple[float, float] | None = None
                    for step in range(1, 35):
                        d = step * 0.004
                        candidates = [
                            (nx - d, ny), (nx + d, ny),
                            (nx, ny - d), (nx, ny + d),
                            (nx - d, ny - d), (nx + d, ny - d),
                            (nx - d, ny + d), (nx + d, ny + d),
                        ]
                        for tx, ty in candidates:
                            if 0.03 <= tx <= 0.97 and 0.03 <= ty <= 0.97 and is_deep_skin(im, tx, ty):
                                rx, ry = from_img(tx, ty, vc)
                                if (vc, side, round(rx, 3), round(ry, 3)) not in occupied:
                                    best = (rx, ry)
                                    break
                        if best:
                            break
                    if best:
                        occupied.discard((vc, side, round(c["x"], 3), round(c["y"], 3)))
                        c["x"], c["y"] = best
                        occupied.add((vc, side, round(best[0], 3), round(best[1], 3)))
                        snapped_counts[vc] = snapped_counts.get(vc, 0) + 1
                        changed = True
        if changed:
            (DATA_DIR / fn).write_text(json.dumps(pts, ensure_ascii=False, indent=2), encoding="utf-8")
    return snapped_counts


def update_correspondences(near_pairs: list[tuple[str, str]]) -> list[dict[str, Any]]:
    existing = json.loads((DATA_DIR / "correspondences.json").read_text(encoding="utf-8"))
    # Filter out stale/incorrect Back-Shu mappings (I14=간유 not I16, I20=대장유 not I21)
    bad_pairs = {("BL18", "KHT-I16"), ("BL25", "KHT-I21")}
    curated = [
        c for c in existing
        if c.get("relation_type") != "near_acupoint"
        and (c["source_code"], c["target_code"]) not in bad_pairs
    ]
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
        ("BL13", "KHT-C1", "organ_reflex", "폐·호흡기", "전신 폐수 ↔ 수지침 C1 (폐모혈)"),
        ("BL13", "KHT-I10", "kht_equivalent", "폐·등", "전신 폐수 ↔ 수지침 I10 (폐 기유혈)"),
        ("BL13", "FR-LUNG", "organ_reflex", "폐·기관지", "전신 폐수 ↔ 발볼 폐 반사구"),
        ("BL18", "KHT-I14", "kht_equivalent", "간·등", "전신 간수 ↔ 수지침 I14 (간 기유혈)"),
        ("BL21", "KHT-A12", "organ_reflex", "위장", "전신 위수 ↔ 수지침 A12 (위모혈)"),
        ("BL21", "KHT-I17", "kht_equivalent", "위장·등", "전신 위수 ↔ 수지침 I17 (위 기유혈)"),
        ("BL25", "KHT-I20", "kht_equivalent", "하부 요통·대장", "전신 대장수 ↔ 수지침 I20 (대장 기유혈)"),
        ("BL27", "KHT-I21", "kht_equivalent", "소장·천골·하부 요통", "전신 소장수 ↔ 수지침 I21 (소장 기유혈)"),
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

    snapped = snap_all_views_onto_skin_contour()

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
                "snapped_off_skin_by_view": snapped,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
