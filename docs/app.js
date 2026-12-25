/* Interactive Acupuncture, KHT, Foot Reflexology & Auricular Atlas (Bilingual KO/EN) */

const VIEW_ORDER = [
  "body_front",
  "body_back",
  "hand_palm",
  "hand_dorsum",
  "foot_sole",
  "foot_dorsum",
  "head_face",
  "ear_lateral",
];

const BILATERAL_VIEWS = new Set(["body_front", "body_back", "head_face"]);

const I18N = {
  ko: {
    pageTitle: "수지침·경혈·지압 인터랙티브 인체 아틀라스",
    brandTitle: "경혈 · 수지침 · 지압 인체 아틀라스",
    loading: "데이터 로딩 중...",
    loadError: (msg) => `데이터 로드 오류: ${msg}`,
    headerStats: (st) =>
      `총 ${(st.acupoints || 0).toLocaleString()}혈 · ${st.body_views || 0}개 실사 도판 · ${(st.acupoint_indications || 0).toLocaleString()} 임상적응증 · ${(st.anatomical_relations || 0).toLocaleString()} 해부학 관계 · ${(st.pubmed_evidence || 0).toLocaleString()} PubMed 근거`,
    views: {
      body_front: "인체 전면",
      body_back: "인체 후면",
      hand_palm: "손바닥 (수지침)",
      hand_dorsum: "손등 (수지침)",
      foot_sole: "발바닥 (반사구)",
      foot_dorsum: "발등",
      head_face: "얼굴 · 두부",
      ear_lateral: "귀 (이혈)",
    },
    quickSymptoms: ["두통", "소화불량", "불면증", "어깨결림", "요통", "생리통", "비염", "피로"],
    mobileAtlas: "1. 자극 도판",
    mobileOrgan: "2. 오장육부",
    mobileInspector: "3. 상세 · 검색",
    kickerAtlas: "1. 자극 위치",
    kickerOrgan: "2. 효능 작용 부위 (오장육부)",
    modeKey: "핵심 요혈",
    modeKeyTitle: "핵심 요혈만 깔끔하게 표시",
    modeAll: "전체 보기",
    modeAllTitle: "현재 도판의 전체 혈자리 표시",
    toggleLines: "경맥선",
    toggleLinesTitle: "경맥/기맥 연결선 표시",
    toggleLabels: "라벨",
    toggleLabelsTitle: "혈자리 이름 라벨 표시",
    toggleBilateral: "양측",
    toggleBilateralTitle: "인체 양측 대칭 혈자리 표시",
    footAll: "양발",
    footRight: "오른발(간)",
    footLeft: "왼발(심장)",
    allMeridians: "전체 경맥 · 기맥",
    clearFilter: "필터 해제",
    zoomInTitle: "확대 (+)",
    zoomOutTitle: "축소 (-)",
    zoomReset: "맞춤",
    zoomResetTitle: "화면 맞춤 (0)",
    viewportHint: "휠/+/-: 확대 · 드래그: 이동 · /: 검색 · Esc: 해제",
    organRiskHigh: "⚠ 고주의",
    organReset: "장기 필터 해제",
    organSelectPrompt: "혈자리 선택",
    organClickToSearch: "장기 클릭으로 검색",
    organRelatedPoints: (name) => `${name} 관련 혈자리`,
    organHint: "장기를 클릭하면 왼쪽 도판에서 관련 혈자리를 바로 찾아줍니다",
    organClickTip: (name) => `${name} — 클릭하여 관련 혈자리 보기`,
    organPillTitle: (name) => `${name} 관련 혈자리 필터`,
    searchPlaceholder: "증상(두통, 체함, 불면), 혈자리(합곡, A12, 용천) 검색... (/)",
    tabDetail: "상세",
    tabSearch: "검색",
    tabRx: "처방",
    disclaimer:
      "본 아틀라스는 WHO 표준 경혈·고려수지침·족부 반사요법·이혈 및 공개 학술 지식그래프(AcuKG·PubMed) 참고 자료이며 의학적 진단이나 전문 치료를 대체하지 않습니다.",
    sideLeftOnly: " · 왼발 전용",
    sideRightOnly: " · 오른발 전용",
    riskHigh: "고주의 · 금기 확인 필수",
    riskModerate: "중간 주의",
    riskLow: "일반 주의",
    keyPointTag: "핵심 요혈",
    regionLabel: "부위",
    favSaved: "★ 즐겨찾기 저장됨",
    favAdd: "☆ 즐겨찾기",
    copyLink: "링크 복사",
    focusZoom: "위치 확대",
    toastFavRemoved: (name) => `${name} 즐겨찾기 해제`,
    toastFavAdded: (name) => `${name} 즐겨찾기에 저장됨`,
    toastLinkCopied: "현재 혈자리 링크가 복사되었습니다",
    toastLinkFallback: "주소창의 URL을 복사해 공유하세요",
    toastFavHighlighted: (n) => `즐겨찾기 ${n}혈을 도판에 표시했습니다`,
    toastLangSwitched: "한국어로 전환되었습니다",
    sexMale: "남성",
    sexFemale: "여성",
    pelvisMaleName: "전립선 · 골반(하복부)",
    pelvisMaleShort: "전립선·골반",
    pelvisMaleCat: "비뇨·생식(남성)",
    pelvisFemaleName: "자궁 · 난소 · 골반",
    pelvisFemaleShort: "자궁·골반",
    pelvisFemaleCat: "자궁·생식(여성)",
    secSexGuidance: "성별 맞춤 취혈 · 수지침 가이드",
    khtHandPriorityMale: "고려수지침 남좌여우 원칙: 남성은 왼손(좌수) 우선 자극, 양손 병행 권장 · 남성 제1기본방(A1·A3·A8·A12·A16).",
    khtHandPriorityFemale: "고려수지침 남좌여우 원칙: 여성은 오른손(우수) 우선 자극, 양손 병행 권장 · 여성 제1기본방(A1·A5·A6·A8·A12·A16).",
    rxBadgeMale: "남성 추천",
    rxBadgeFemale: "여성 추천",
    toastSexMale: "남성 인체 · 수지침 모드로 전환되었습니다",
    toastSexFemale: "여성 인체 · 수지침 모드로 전환되었습니다",
    secEffects: "주요 효능 및 증상별 적응",
    noEffects: "등록된 효능 정보가 없습니다.",
    relevanceTitle: (r) => `적응 핵심도 ${r}/3`,
    secSafety: "부작용 · 금기 · 안전 주의사항",
    subContra: "금기 · 피해야 할 경우",
    subSideEffects: "조사된 부작용 · 이상 반응 위험",
    subPrecautions: "안전 자극 주의사항",
    secLocation: "정확한 위치 · 취혈법 · 자극법",
    metaAnatLoc: "해부학적 위치",
    metaLocMethod: "찾는 법 (취혈법)",
    metaPropMeasure: "비례 치수 / 등분",
    metaStimMethod: "권장 자극법",
    secCrossCorr: "몸 · 손(수지침) · 발 · 귀 교차 상응 혈자리",
    tradShort: { kht: "수지침", foot_reflexology: "발반사구", auricular: "이혈", tcm_acupressure: "전신경혈" },
    secIndications: "세부 임상 적응증 (AcuKG 조사)",
    metaActions: "한의학 치료 작용 (Action Target)",
    secAnatomy: "현대 해부학 위치 온톨로지 (UBERON / SNOMED-CT)",
    secPubmed: "PubMed 의학 문헌 근거",
    pubmedTopics: (n) => `${n} 주제`,
    pubmedPapers: (n) => `${n}편`,
    secPointRx: "이 혈자리가 포함된 배합 처방",
    roleLabel: "역할",
    showOnAtlas: "도판 표시",
    secNear: "인접 경혈 (해부학 근접)",
    rxBannerTitle: (name, n) => `배합 처방: ${name} (${n}혈)`,
    closeBtn: "닫기 ×",
    rxPointUnit: (n) => `${n}혈`,
    rxMethodPrefix: "방법",
    rxCautionPrefix: "주의",
    favEmpty: "저장된 즐겨찾기가 없습니다. 혈자리 상세에서 <strong>☆ 즐겨찾기</strong>를 눌러 자주 보는 혈자리를 모아보세요.",
    favHighlightAll: (n) => `도판에 즐겨찾기 모두 표시 (${n})`,
    searchEmptyPrompt: "증상(예: 두통, 소화불량, 불면증), 혈자리명(합곡, A12, 용천), 영문 적응증(Migraine)을 검색해 보세요.",
    searchNoMatch: (q) => `"${q}"에 일치하는 혈자리를 찾지 못했습니다.`,
    organFilterSummary: (color, name, count) =>
      `<strong style="color:${color}">${name}</strong> 효능 관련 혈자리 <strong>${count}개</strong> (왼쪽 도판에 초록색으로 하이라이트됨)`,
  },
  en: {
    pageTitle: "Acupuncture, KHT & Acupressure Interactive Human Atlas",
    brandTitle: "Acupuncture · KHT · Acupressure Human Atlas",
    loading: "Loading atlas data...",
    loadError: (msg) => `Data load error: ${msg}`,
    headerStats: (st) =>
      `${(st.acupoints || 0).toLocaleString()} Points · ${st.body_views || 0} Realistic Views · ${(st.acupoint_indications || 0).toLocaleString()} Indications · ${(st.anatomical_relations || 0).toLocaleString()} Anatomical Links · ${(st.pubmed_evidence || 0).toLocaleString()} PubMed Topics`,
    views: {
      body_front: "Body Front",
      body_back: "Body Back",
      hand_palm: "Palm (KHT)",
      hand_dorsum: "Hand Back (KHT)",
      foot_sole: "Foot Sole",
      foot_dorsum: "Foot Top",
      head_face: "Head & Face",
      ear_lateral: "Ear (Auricular)",
    },
    quickSymptoms: ["Headache", "Indigestion", "Insomnia", "Neck Pain", "Low Back", "Menstrual", "Rhinitis", "Fatigue"],
    mobileAtlas: "1. Atlas",
    mobileOrgan: "2. Organs",
    mobileInspector: "3. Details",
    kickerAtlas: "1. Stimulation Site",
    kickerOrgan: "2. Target Organs & Systems",
    modeKey: "Key Points",
    modeKeyTitle: "Show high-priority key acupoints cleanly",
    modeAll: "All Points",
    modeAllTitle: "Show every point on the current view",
    toggleLines: "Meridians",
    toggleLinesTitle: "Toggle meridian connecting lines",
    toggleLabels: "Labels",
    toggleLabelsTitle: "Toggle point name labels",
    toggleBilateral: "Bilateral",
    toggleBilateralTitle: "Mirror bilateral points on both sides of the body",
    footAll: "Both Feet",
    footRight: "Right (Liver)",
    footLeft: "Left (Heart)",
    allMeridians: "All Meridians",
    clearFilter: "Clear Filter",
    zoomInTitle: "Zoom in (+)",
    zoomOutTitle: "Zoom out (-)",
    zoomReset: "Fit",
    zoomResetTitle: "Fit to view (0)",
    viewportHint: "Wheel/+/-: Zoom · Drag: Pan · /: Search · Esc: Clear",
    organRiskHigh: "⚠ High Caution",
    organReset: "Clear Organ",
    organSelectPrompt: "Select a point",
    organClickToSearch: "Click an organ to filter",
    organRelatedPoints: (name) => `${name} Points`,
    organHint: "Click any organ to highlight related acupoints on the atlas",
    organClickTip: (name) => `${name} — click to find related points`,
    organPillTitle: (name) => `Filter points targeting ${name}`,
    searchPlaceholder: "Search symptoms (headache, insomnia), points (LI4, A12)... (/)",
    tabDetail: "Details",
    tabSearch: "Search",
    tabRx: "Formulas",
    disclaimer:
      "Reference atlas compiled from WHO Standard Acupuncture Points, Koryo Hand Therapy (KHT), Foot Reflexology, Auriculotherapy, AcuKG, and PubMed. For educational reference only; not a substitute for professional medical diagnosis or treatment.",
    sideLeftOnly: " · Left Foot Only",
    sideRightOnly: " · Right Foot Only",
    riskHigh: "High Caution · Check Contraindications",
    riskModerate: "Moderate Caution",
    riskLow: "Standard Caution",
    keyPointTag: "Key Point",
    regionLabel: "Region",
    favSaved: "★ Bookmarked",
    favAdd: "☆ Bookmark",
    copyLink: "Copy Link",
    focusZoom: "Zoom to Point",
    toastFavRemoved: (name) => `Removed ${name} from bookmarks`,
    toastFavAdded: (name) => `Saved ${name} to bookmarks`,
    toastLinkCopied: "Direct point link copied to clipboard",
    toastLinkFallback: "Copy the URL from your browser address bar",
    toastFavHighlighted: (n) => `Highlighted ${n} bookmarked points on atlas`,
    toastLangSwitched: "Switched to English",
    sexMale: "Male",
    sexFemale: "Female",
    pelvisMaleName: "Pelvis & Prostate",
    pelvisMaleShort: "Pelvis/Prostate",
    pelvisMaleCat: "Male Urogenital",
    pelvisFemaleName: "Pelvis, Uterus & Ovaries",
    pelvisFemaleShort: "Uterus/Pelvis",
    pelvisFemaleCat: "Female Pelvic & Uterine",
    secSexGuidance: "Sex-Specific Clinical Guidance",
    khtHandPriorityMale: "KHT Hand Priority (Male): Stimulate the left hand first if unilateral; bilateral stimulation is recommended. Male Basic Formula: A1·A3·A8·A12·A16.",
    khtHandPriorityFemale: "KHT Hand Priority (Female): Stimulate the right hand first if unilateral; bilateral stimulation is recommended. Female Basic Formula: A1·A5·A6·A8·A12·A16.",
    rxBadgeMale: "Male Formula",
    rxBadgeFemale: "Female Formula",
    toastSexMale: "Switched to Male model & guidance",
    toastSexFemale: "Switched to Female model & guidance",
    secEffects: "Primary Indications & Symptom Efficacy",
    noEffects: "No structured symptom mappings recorded.",
    relevanceTitle: (r) => `Clinical relevance ${r}/3`,
    secSafety: "Side Effects · Contraindications · Safety",
    subContra: "Contraindications (Avoid When)",
    subSideEffects: "Documented Side Effects & Risks",
    subPrecautions: "Safe Stimulation Precautions",
    secLocation: "Anatomical Location & Stimulation",
    metaAnatLoc: "Anatomical Location",
    metaLocMethod: "Finding the Point",
    metaPropMeasure: "Proportional Measure",
    metaStimMethod: "Recommended Stimulation",
    secCrossCorr: "Cross-System Correspondences (Body · Hand · Foot · Ear)",
    tradShort: { kht: "KHT Hand", foot_reflexology: "Foot Reflex", auricular: "Auricular", tcm_acupressure: "Body WHO" },
    secIndications: "Granular Clinical Indications (AcuKG)",
    metaActions: "Traditional Therapeutic Actions",
    secAnatomy: "Modern Anatomical Ontology (UBERON / SNOMED-CT)",
    secPubmed: "PubMed Literature Evidence",
    pubmedTopics: (n) => `${n} topics`,
    pubmedPapers: (n) => `${n} papers`,
    secPointRx: "Formulas Including This Point",
    roleLabel: "Role",
    showOnAtlas: "Show on Map",
    secNear: "Anatomically Adjacent Points",
    rxBannerTitle: (name, n) => `Formula: ${name} (${n} pts)`,
    closeBtn: "Close ×",
    rxPointUnit: (n) => `${n} pts`,
    rxMethodPrefix: "Protocol",
    rxCautionPrefix: "Caution",
    favEmpty: "No bookmarks yet. Click <strong>☆ Bookmark</strong> on any point detail card to save favorites here.",
    favHighlightAll: (n) => `Highlight all bookmarks on atlas (${n})`,
    searchEmptyPrompt: "Search symptoms (e.g., Headache, Indigestion, Insomnia), point codes (LI4, ST36, KHT-A12), or Korean names.",
    searchNoMatch: (q) => `No acupoints matched "${q}".`,
    organFilterSummary: (color, name, count) =>
      `<strong>${count}</strong> acupoints targeting <strong style="color:${color}">${name}</strong> (highlighted in green on the atlas)`,
  },
};

const MERIDIAN_COLORS = {
  LU: "#38bdf8", LI: "#22d3ee", ST: "#fb923c", SP: "#facc15",
  HT: "#fb7185", SI: "#f472b6", BL: "#60a5fa", KI: "#4ade80",
  PC: "#c084fc", TE: "#a78bfa", GB: "#2dd4bf", LR: "#84cc16",
  CV: "#f97316", GV: "#e879f9", EX: "#fbbf24", FR: "#34d399", EAR: "#f472b6",
  "KHT-A": "#fb923c", "KHT-B": "#c084fc", "KHT-C": "#38bdf8", "KHT-D": "#22d3ee",
  "KHT-E": "#facc15", "KHT-F": "#a3e635", "KHT-G": "#fb7185", "KHT-H": "#f472b6",
  "KHT-I": "#60a5fa", "KHT-J": "#4ade80", "KHT-K": "#e879f9", "KHT-L": "#a78bfa",
  "KHT-M": "#2dd4bf", "KHT-N": "#84cc16",
};

const FAV_STORAGE_KEY = "acupuncture_atlas_favorites_v1";

function detectInitialLang() {
  const qp = new URLSearchParams(window.location.search);
  const qLang = (qp.get("lang") || "").toLowerCase();
  if (qLang === "ko" || qLang === "en") return qLang;

  const hp = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  const hLang = (hp.get("lang") || "").toLowerCase();
  if (hLang === "ko" || hLang === "en") return hLang;

  const ref = (document.referrer || "").toLowerCase();
  if (ref.includes("/suji")) return "ko";

  return "en";
}

function detectInitialSex() {
  const qp = new URLSearchParams(window.location.search);
  const qSex = (qp.get("sex") || "").toLowerCase();
  if (qSex === "male" || qSex === "female") return qSex;

  const hp = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  const hSex = (hp.get("sex") || "").toLowerCase();
  if (hSex === "male" || hSex === "female") return hSex;

  return "male";
}

const state = {
  lang: detectInitialLang(),
  explicitLang: new URLSearchParams(window.location.search).has("lang"),
  sex: detectInitialSex(),
  explicitSex: new URLSearchParams(window.location.search).has("sex"),
  data: null,
  currentView: "body_front",
  selectedCode: null,
  showAllPoints: false,
  showMeridianLines: true,
  showLabels: false,
  showBilateral: true,
  footSideFilter: "all",
  meridianFilter: "",
  highlightedCodes: new Set(),
  activeOrganFilter: null,
  activePrescriptionCode: null,
  favorites: new Set(),
  activeTab: "detail",
  scale: 1,
  minScale: 0.75,
  maxScale: 6.5,
  tx: 0,
  ty: 0,
  stageW: 500,
  stageH: 900,
  dragging: false,
  dragStartX: 0,
  dragStartY: 0,
  dragOriginTx: 0,
  dragOriginTy: 0,
  pointers: new Map(),
  pinchStartDist: 0,
  pinchStartScale: 1,
};

const els = {};
let toastTimer = null;

function $(id) {
  return document.getElementById(id);
}

function isEn() {
  return state.lang === "en";
}

function isFemale() {
  return state.sex === "female";
}

function coordX(coord) {
  return isFemale() && typeof coord.x_female === "number" ? coord.x_female : coord.x;
}

function coordY(coord) {
  return isFemale() && typeof coord.y_female === "number" ? coord.y_female : coord.y;
}

function organX(o) {
  return isFemale() && typeof o.x_female === "number" ? o.x_female : o.x;
}

function organY(o) {
  return isFemale() && typeof o.y_female === "number" ? o.y_female : o.y;
}

function getViewImage(view) {
  if (!view) return "";
  return isFemale() && view.image_female ? view.image_female : view.image;
}

function getOrganImage() {
  const ov = state.data && state.data.organ_view;
  if (!ov) return isFemale() ? "assets/body_organs_female.jpg" : "assets/body_organs.jpg";
  return isFemale() && ov.image_female ? ov.image_female : ov.image;
}

function t(key) {
  return I18N[state.lang][key];
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function ptName(pt) {
  return isEn() ? pt.name_en || pt.code : pt.name_ko;
}

function ptShortLabel(pt) {
  if (!isEn()) return pt.name_ko.split(" (")[0];
  let s = (pt.name_en || pt.code).split(" (")[0];
  s = s.replace(/\s+Reflex Zone$/i, "").replace(/^Auricular\s+/i, "");
  return s;
}

function ptTradName(pt) {
  return isEn() ? pt.tradition_name_en || pt.tradition_code : pt.tradition_name_ko;
}

function ptMeridianName(pt) {
  return isEn() ? pt.meridian_name_en || pt.meridian_code : pt.meridian_name_ko;
}

function ptRegionName(pt) {
  return isEn() ? pt.region_name_en || pt.region_code : pt.region_name_ko;
}

function ptSummary(pt) {
  return isEn() ? pt.summary_en || pt.summary : pt.summary;
}

function rxName(rx) {
  return isEn() ? rx.name_en || rx.name_ko : rx.name_ko;
}

function organName(o) {
  if (o.code === "pelvis_uterus") {
    return isFemale() ? t("pelvisFemaleName") : t("pelvisMaleName");
  }
  return isEn() ? o.name_en || o.name_ko : o.name_ko;
}

function organShort(o) {
  if (o.code === "pelvis_uterus") {
    return isFemale() ? t("pelvisFemaleShort") : t("pelvisMaleShort");
  }
  return isEn() ? o.short_en || o.short_ko : o.short_ko;
}

function organCategory(o) {
  if (o.code === "pelvis_uterus") {
    return isFemale() ? t("pelvisFemaleCat") : t("pelvisMaleCat");
  }
  return isEn() ? o.category_en || o.category : o.category;
}

function targetOrganName(tItem) {
  if (tItem.organ_code === "pelvis_uterus") {
    return isFemale() ? t("pelvisFemaleName") : t("pelvisMaleName");
  }
  return isEn() ? tItem.organ_name_en || tItem.organ_name_ko : tItem.organ_name_ko;
}

function targetOrganShort(tItem) {
  if (tItem.organ_code === "pelvis_uterus") {
    return isFemale() ? t("pelvisFemaleShort") : t("pelvisMaleShort");
  }
  return isEn() ? tItem.short_en || tItem.short_ko : tItem.short_ko;
}

function showToast(msg) {
  if (!els.toast) return;
  els.toast.textContent = msg;
  els.toast.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => els.toast.classList.add("hidden"), 2200);
}

function loadFavorites() {
  try {
    const raw = localStorage.getItem(FAV_STORAGE_KEY);
    if (raw) {
      const arr = JSON.parse(raw);
      if (Array.isArray(arr)) state.favorites = new Set(arr);
    }
  } catch {
    // ignore storage restrictions
  }
}

function saveFavorites() {
  try {
    localStorage.setItem(FAV_STORAGE_KEY, JSON.stringify(Array.from(state.favorites)));
  } catch {
    // ignore
  }
  if (els.favCount) els.favCount.textContent = String(state.favorites.size);
}

function syncUrlState() {
  const qp = new URLSearchParams(window.location.search);
  if (state.explicitLang) {
    qp.set("lang", state.lang);
  }
  if (state.explicitSex) {
    qp.set("sex", state.sex);
  }
  const searchStr = qp.toString() ? `?${qp.toString()}` : "";

  const hp = new URLSearchParams();
  if (state.currentView) hp.set("view", state.currentView);
  if (state.selectedCode) hp.set("point", state.selectedCode);
  const hashStr = `#${hp.toString()}`;

  const nextUrl = `${window.location.pathname}${searchStr}${hashStr}`;
  const curUrl = `${window.location.pathname}${window.location.search}${window.location.hash}`;
  if (curUrl !== nextUrl) {
    history.replaceState(null, "", nextUrl);
  }
}

function parseUrlHash() {
  const hp = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  const qp = new URLSearchParams(window.location.search);
  return {
    view: hp.get("view") || qp.get("view") || null,
    point: hp.get("point") || qp.get("point") || null,
  };
}

function resolvePointCode(rawCode) {
  if (!rawCode || !state.data) return null;
  if (state.data.points[rawCode]) return rawCode;
  const upper = rawCode.toUpperCase();
  if (state.data.points[upper]) return upper;
  return null;
}

function applyHashNavigation() {
  if (!state.data) return;
  const hashState = parseUrlHash();
  const targetPoint = resolvePointCode(hashState.point) || "CV12";
  const pt = state.data.points[targetPoint];
  const explicitView = hashState.view && getViewMeta(hashState.view) ? hashState.view : null;
  const targetView = explicitView || (pt && pt.coordinates[0] ? pt.coordinates[0].view_code : "body_front");
  if (targetView !== state.currentView || targetPoint !== state.selectedCode) {
    switchView(targetView, targetPoint, false);
  }
}

function applyStaticLanguage() {
  document.documentElement.lang = state.lang;
  document.title = t("pageTitle");

  document.querySelectorAll(".lang-btn").forEach((btn) => {
    const active = btn.dataset.lang === state.lang;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", active ? "true" : "false");
  });

  $("sex-btn-male").textContent = t("sexMale");
  $("sex-btn-female").textContent = t("sexFemale");
  document.querySelectorAll(".sex-btn").forEach((btn) => {
    const active = btn.dataset.sex === state.sex;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", active ? "true" : "false");
  });

  $("brand-title").textContent = t("brandTitle");
  $("mobile-btn-atlas").textContent = t("mobileAtlas");
  $("mobile-btn-organ").textContent = t("mobileOrgan");
  $("mobile-btn-inspector").textContent = t("mobileInspector");

  $("pane-kicker-atlas").textContent = t("kickerAtlas");
  $("pane-kicker-organ").textContent = t("kickerOrgan");

  $("btn-mode-key").textContent = t("modeKey");
  $("btn-mode-key").title = t("modeKeyTitle");
  $("btn-mode-all").textContent = t("modeAll");
  $("btn-mode-all").title = t("modeAllTitle");
  $("btn-toggle-lines").textContent = t("toggleLines");
  $("btn-toggle-lines").title = t("toggleLinesTitle");
  $("btn-toggle-labels").textContent = t("toggleLabels");
  $("btn-toggle-labels").title = t("toggleLabelsTitle");
  $("btn-toggle-bilateral").textContent = t("toggleBilateral");
  $("btn-toggle-bilateral").title = t("toggleBilateralTitle");

  $("foot-btn-all").textContent = t("footAll");
  $("foot-btn-right").textContent = t("footRight");
  $("foot-btn-left").textContent = t("footLeft");

  $("btn-clear-highlight").textContent = t("clearFilter");
  $("btn-zoom-in").title = t("zoomInTitle");
  $("btn-zoom-out").title = t("zoomOutTitle");
  $("btn-zoom-reset").textContent = t("zoomReset");
  $("btn-zoom-reset").title = t("zoomResetTitle");
  $("viewport-hint").textContent = t("viewportHint");

  $("btn-organ-reset").textContent = t("organReset");
  $("organ-hint").textContent = t("organHint");

  $("search-input").placeholder = t("searchPlaceholder");
  $("tab-label-detail").textContent = t("tabDetail");
  $("tab-label-search").textContent = t("tabSearch");
  $("tab-label-rx").textContent = t("tabRx");
  $("disclaimer-text").textContent = t("disclaimer");

  renderQuickSymptoms();

  if (state.data) {
    els.headerStats.textContent = t("headerStats")(state.data.stats);
  } else {
    els.headerStats.textContent = t("loading");
  }
}

function renderQuickSymptoms() {
  if (!els.quickSymptoms) return;
  const list = t("quickSymptoms");
  els.quickSymptoms.innerHTML = list
    .map((s) => `<button class="sym-pill" type="button" data-sym="${escapeHtml(s)}">${escapeHtml(s)}</button>`)
    .join("");
  els.quickSymptoms.querySelectorAll(".sym-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      els.searchInput.value = btn.dataset.sym;
      runSearch(btn.dataset.sym);
    });
  });
}

function setLanguage(lang, { syncUrl = true, notify = false } = {}) {
  const next = lang === "ko" ? "ko" : "en";
  state.lang = next;
  if (syncUrl) {
    state.explicitLang = true;
    syncUrlState();
  }
  applyStaticLanguage();

  if (!state.data) return;

  renderViewTabs();
  populateMeridianFilter();
  const curView = getViewMeta(state.currentView);
  if (curView && els.atlasImage) {
    els.atlasImage.alt = isEn() ? curView.name_en || curView.name_ko : curView.name_ko;
  }
  renderSvgLayer();
  renderPrescriptionsTab();
  renderActiveRxBanner();
  if (state.activeOrganFilter) {
    filterByOrgan(state.activeOrganFilter);
  } else if (state.selectedCode && state.data.points[state.selectedCode]) {
    const pt = state.data.points[state.selectedCode];
    renderOrganEffectMap(pt);
    renderPointDetail(pt);
  }
  if (state.activeTab === "favorites") {
    renderFavoritesTab();
  } else if (state.activeTab === "search" && !state.activeOrganFilter && els.searchInput.value.trim()) {
    runSearch(els.searchInput.value);
  } else if (!els.searchInput.value.trim() && !state.activeOrganFilter) {
    els.tabSearch.innerHTML = `<div class="info-card"><div class="effect-desc">${t("searchEmptyPrompt")}</div></div>`;
  }

  if (notify) {
    showToast(t("toastLangSwitched"));
  }
}

function setSex(sex, { syncUrl = true, notify = false } = {}) {
  const next = sex === "female" ? "female" : "male";
  state.sex = next;
  if (syncUrl) {
    state.explicitSex = true;
    syncUrlState();
  }
  document.querySelectorAll(".sex-btn").forEach((btn) => {
    const active = btn.dataset.sex === state.sex;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", active ? "true" : "false");
  });

  if (!state.data) return;

  const curView = getViewMeta(state.currentView);
  if (curView && els.atlasImage) {
    els.atlasImage.src = getViewImage(curView);
  }
  if (els.organImage) {
    els.organImage.src = getOrganImage();
  }

  renderSvgLayer();
  renderPrescriptionsTab();
  if (state.activeOrganFilter) {
    filterByOrgan(state.activeOrganFilter);
  } else if (state.selectedCode && state.data.points[state.selectedCode]) {
    const pt = state.data.points[state.selectedCode];
    renderOrganEffectMap(pt);
    renderPointDetail(pt);
  }

  if (notify) {
    showToast(isFemale() ? t("toastSexFemale") : t("toastSexMale"));
  }
}

function colorForMeridian(code) {
  return MERIDIAN_COLORS[code] || "#38bdf8";
}

function getViewMeta(viewCode) {
  return state.data.views.find((v) => v.code === viewCode);
}

function getMarkersForView(viewCode) {
  const markers = [];
  for (const pt of Object.values(state.data.points)) {
    for (const c of pt.coordinates) {
      if (c.view_code === viewCode) {
        markers.push({ point: pt, coord: c });
      }
    }
  }
  return markers;
}

function extractPointNumber(code) {
  const m = code.match(/(\d+)$/);
  return m ? parseInt(m[1], 10) : 9999;
}

function applyTransform() {
  els.stage.style.transform = `translate(${state.tx}px, ${state.ty}px) scale(${state.scale})`;
  els.zoomReadout.textContent = `${Math.round(state.scale * 100)}%`;
  updateInverseScaledElements();
}

function updateInverseScaledElements() {
  const inv = 1 / Math.sqrt(state.scale);
  const autoLabels = state.showLabels || state.scale >= 2.15;
  els.atlasSvg.querySelectorAll(".point-dot").forEach((el) => {
    const baseR = parseFloat(el.dataset.baseR || "5.5");
    el.setAttribute("r", (baseR * inv).toFixed(2));
    el.style.strokeWidth = `${(1.7 * inv).toFixed(2)}px`;
  });
  els.atlasSvg.querySelectorAll(".point-hit").forEach((el) => {
    el.setAttribute("r", (13 * inv).toFixed(2));
  });
  els.atlasSvg.querySelectorAll(".point-halo").forEach((el) => {
    el.setAttribute("r", (12.5 * inv).toFixed(2));
  });
  els.atlasSvg.querySelectorAll(".point-highlight-ring").forEach((el) => {
    el.setAttribute("r", (10.5 * inv).toFixed(2));
  });
  els.atlasSvg.querySelectorAll(".point-label").forEach((el) => {
    const force = el.dataset.force === "1";
    el.style.display = autoLabels || force ? "block" : "none";
    el.style.fontSize = `${(11 * inv).toFixed(2)}px`;
    el.style.strokeWidth = `${(3.2 * inv).toFixed(2)}px`;
  });
  els.atlasSvg.querySelectorAll(".point-side-badge").forEach((el) => {
    el.style.fontSize = `${(7.5 * inv).toFixed(2)}px`;
  });
}

function fitStageToViewport() {
  const rect = els.viewport.getBoundingClientRect();
  const view = getViewMeta(state.currentView);
  if (!view || rect.width <= 0 || rect.height <= 0) return;

  const pad = 24;
  const availW = Math.max(120, rect.width - pad * 2);
  const availH = Math.max(120, rect.height - pad * 2);
  const ratio = view.aspect_ratio || 0.65;

  let w = availH * ratio;
  let h = availH;
  if (w > availW) {
    w = availW;
    h = w / ratio;
  }

  state.stageW = w;
  state.stageH = h;
  els.stage.style.width = `${w}px`;
  els.stage.style.height = `${h}px`;
  els.atlasSvg.setAttribute("viewBox", `0 0 ${w.toFixed(1)} ${h.toFixed(1)}`);

  state.scale = 1;
  state.tx = (rect.width - w) / 2;
  state.ty = (rect.height - h) / 2;
  applyTransform();
  renderSvgLayer();
}

function zoomAt(factor, clientX, clientY) {
  const rect = els.viewport.getBoundingClientRect();
  const vx = clientX - rect.left;
  const vy = clientY - rect.top;
  const newScale = Math.max(state.minScale, Math.min(state.maxScale, state.scale * factor));
  const actualFactor = newScale / state.scale;
  state.tx = vx - (vx - state.tx) * actualFactor;
  state.ty = vy - (vy - state.ty) * actualFactor;
  state.scale = newScale;
  applyTransform();
}

function focusOnPoint(code, targetScale = 2.3) {
  const pt = state.data.points[code];
  if (!pt) return;
  const coord = pt.coordinates.find((c) => c.view_code === state.currentView);
  if (!coord) return;

  const rect = els.viewport.getBoundingClientRect();
  const px = coordX(coord) * state.stageW;
  const py = coordY(coord) * state.stageH;
  state.scale = Math.max(state.scale, targetScale);
  state.tx = rect.width / 2 - px * state.scale;
  state.ty = rect.height / 2 - py * state.scale;
  applyTransform();
}

function renderViewTabs() {
  const counts = {};
  for (const row of state.data.stats.by_view) {
    counts[row.code] = row.marker_count;
  }
  const labels = t("views");
  els.viewTabs.innerHTML = VIEW_ORDER.map((vcode) => {
    const label = labels[vcode] || vcode;
    const active = vcode === state.currentView ? "active" : "";
    return `<button class="view-tab ${active}" data-view="${vcode}" type="button">${escapeHtml(label)} <small style="opacity:.7">(${counts[vcode] || 0})</small></button>`;
  }).join("");

  els.viewTabs.querySelectorAll(".view-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });
}

function populateMeridianFilter() {
  const markers = getMarkersForView(state.currentView);
  const presentMeridians = new Set(markers.map((m) => m.point.meridian_code));
  const options = [`<option value="">${escapeHtml(t("allMeridians"))}</option>`];
  for (const m of state.data.meridians) {
    if (presentMeridians.has(m.code)) {
      const sel = m.code === state.meridianFilter ? "selected" : "";
      const mLabel = isEn() ? m.name_en || m.name_ko : m.name_ko;
      options.push(`<option value="${escapeHtml(m.code)}" ${sel}>${escapeHtml(m.symbol)} · ${escapeHtml(mLabel)}</option>`);
    }
  }
  els.meridianFilter.innerHTML = options.join("");
}

function updateViewSpecificControls() {
  const isBilateralView = BILATERAL_VIEWS.has(state.currentView);
  els.btnBilateral.classList.toggle("hidden", !isBilateralView);
  els.footSideGroup.classList.toggle("hidden", state.currentView !== "foot_sole");
}

function switchView(viewCode, selectCodeAfter = null, shouldZoom = false) {
  state.currentView = viewCode;
  state.meridianFilter = "";
  const view = getViewMeta(viewCode);
  if (!view) return;

  renderViewTabs();
  populateMeridianFilter();
  updateViewSpecificControls();

  els.atlasImage.src = getViewImage(view);
  els.atlasImage.alt = isEn() ? view.name_en || view.name_ko : view.name_ko;
  fitStageToViewport();

  if (selectCodeAfter && state.data.points[selectCodeAfter]) {
    selectPoint(selectCodeAfter, { switchViewIfNeeded: false, zoom: shouldZoom });
  } else {
    syncUrlState();
  }
}

function renderSvgLayer() {
  const svg = els.atlasSvg;
  const W = state.stageW;
  const H = state.stageH;
  const markers = getMarkersForView(state.currentView);
  const hasHighlight = state.highlightedCodes.size > 0;
  const allowMirror = state.showBilateral && BILATERAL_VIEWS.has(state.currentView);

  const visible = markers.filter(({ point, coord }) => {
    if (state.currentView === "foot_sole" && state.footSideFilter !== "all") {
      if (coord.side !== "bilateral" && coord.side !== state.footSideFilter) {
        return false;
      }
    }
    if (state.meridianFilter && point.meridian_code !== state.meridianFilter) {
      return false;
    }
    if (point.code === state.selectedCode || state.highlightedCodes.has(point.code)) {
      return true;
    }
    if (state.showAllPoints) return true;
    if (state.currentView === "foot_sole" || state.currentView === "foot_dorsum" || state.currentView === "ear_lateral") {
      return true;
    }
    return point.is_key_point;
  });

  const parts = [];

  // 1. Reflexology zone polygons underneath dots
  for (const { point, coord } of visible) {
    if (coord.zone_polygon && coord.zone_polygon.length >= 3) {
      const ptsAttr = coord.zone_polygon
        .map(([px, py]) => `${(px * W).toFixed(1)},${(py * H).toFixed(1)}`)
        .join(" ");
      const col =
        coord.side === "left"
          ? "#fb7185"
          : coord.side === "right"
          ? "#a3e635"
          : colorForMeridian(point.meridian_code);
      const isSel = point.code === state.selectedCode ? "selected" : "";
      parts.push(
        `<polygon class="reflex-zone ${isSel}" data-code="${escapeHtml(point.code)}" points="${ptsAttr}" fill="${col}" stroke="${col}"></polygon>`
      );
    }
  }

  // 2. Meridian connecting polylines (including mirrored bilateral lines)
  if (state.showMeridianLines) {
    const byMeridian = new Map();
    for (const m of visible) {
      const mc = m.point.meridian_code;
      if (mc === "EX" || mc === "FR" || mc === "EAR") continue;
      if (!byMeridian.has(mc)) byMeridian.set(mc, []);
      byMeridian.get(mc).push(m);
    }
    for (const [mc, list] of byMeridian.entries()) {
      if (list.length < 2) continue;
      list.sort((a, b) => extractPointNumber(a.point.code) - extractPointNumber(b.point.code));
      const ptsAttr = list
        .map(({ coord }) => `${(coordX(coord) * W).toFixed(1)},${(coordY(coord) * H).toFixed(1)}`)
        .join(" ");
      const col = colorForMeridian(mc);
      parts.push(`<polyline class="meridian-line" points="${ptsAttr}" stroke="${col}"></polyline>`);

      if (allowMirror && mc !== "CV" && mc !== "GV") {
        const mirAttr = list
          .map(({ coord }) => `${((1 - coordX(coord)) * W).toFixed(1)},${(coordY(coord) * H).toFixed(1)}`)
          .join(" ");
        parts.push(`<polyline class="meridian-line" points="${mirAttr}" stroke="${col}" style="opacity:0.28"></polyline>`);
      }
    }
  }

  // 3. Acupoint dots (selected & highlighted rendered last on top)
  visible.sort((a, b) => {
    const score = (x) =>
      x.point.code === state.selectedCode ? 3 : state.highlightedCodes.has(x.point.code) ? 2 : x.point.is_key_point ? 1 : 0;
    return score(a) - score(b);
  });

  const drawPoint = (point, coord, xNorm, isMirror) => {
    const cx = (xNorm * W).toFixed(1);
    const cy = (coordY(coord) * H).toFixed(1);
    const isSelected = point.code === state.selectedCode;
    const isHighlighted = state.highlightedCodes.has(point.code);
    const isUnilateralFoot = state.currentView === "foot_sole" && (coord.side === "left" || coord.side === "right");
    const col = isSelected
      ? "#fbbf24"
      : isHighlighted
      ? "#34d399"
      : isUnilateralFoot
      ? coord.side === "left"
        ? "#fb7185"
        : "#a3e635"
      : colorForMeridian(point.meridian_code);
    const baseR = isSelected ? 7.4 : isHighlighted ? 6.5 : point.is_key_point ? 5.6 : 3.9;
    const opacity = hasHighlight && !isHighlighted && !isSelected ? 0.34 : isMirror ? 0.84 : 1;
    const shortName = ptShortLabel(point);

    parts.push(
      `<g class="point-group" data-code="${escapeHtml(point.code)}" opacity="${opacity}" tabindex="0" role="button" aria-label="${escapeHtml(ptName(point))} (${escapeHtml(point.code)})">`
    );
    if (isSelected) {
      parts.push(`<circle class="point-halo" cx="${cx}" cy="${cy}" r="12"></circle>`);
    } else if (isHighlighted) {
      parts.push(`<circle class="point-highlight-ring" cx="${cx}" cy="${cy}" r="10"></circle>`);
    }
    parts.push(`<circle class="point-hit" cx="${cx}" cy="${cy}" r="13"></circle>`);
    parts.push(
      `<circle class="point-dot" data-base-r="${baseR}" cx="${cx}" cy="${cy}" r="${baseR}" fill="${col}"></circle>`
    );
    if (isUnilateralFoot) {
      parts.push(
        `<text class="point-side-badge" x="${cx}" y="${cy}">${coord.side === "left" ? "L" : "R"}</text>`
      );
    }
    if (!isMirror) {
      parts.push(
        `<text class="point-label" data-force="${isSelected || isHighlighted ? "1" : "0"}" x="${(parseFloat(cx) + 8).toFixed(1)}" y="${(parseFloat(cy) + 3.5).toFixed(1)}">${escapeHtml(shortName)}</text>`
      );
    }
    parts.push(`</g>`);
  };

  for (const { point, coord } of visible) {
    const xBase = coordX(coord);
    drawPoint(point, coord, xBase, false);
    if (allowMirror && coord.side === "bilateral" && Math.abs(xBase - 0.5) > 0.015) {
      drawPoint(point, coord, 1 - xBase, true);
    }
  }

  svg.innerHTML = parts.join("");
  updateInverseScaledElements();

  svg.querySelectorAll("[data-code]").forEach((node) => {
    const code = node.dataset.code;
    node.addEventListener("mouseenter", (e) => showTooltip(code, e));
    node.addEventListener("mousemove", (e) => moveTooltip(e));
    node.addEventListener("mouseleave", hideTooltip);
    node.addEventListener("click", (e) => {
      e.stopPropagation();
      selectPoint(code, { switchViewIfNeeded: false, zoom: false });
    });
    node.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        selectPoint(code, { switchViewIfNeeded: false, zoom: false });
      }
    });
  });
}

function showTooltip(code, event) {
  const pt = state.data.points[code];
  if (!pt) return;
  const hanja = pt.name_hanja ? ` (${pt.name_hanja})` : "";
  const coord = pt.coordinates.find((c) => c.view_code === state.currentView);
  const sideNote =
    state.currentView === "foot_sole" && coord && coord.side !== "bilateral"
      ? coord.side === "left"
        ? t("sideLeftOnly")
        : t("sideRightOnly")
      : "";
  els.tooltip.innerHTML = `
    <div class="tooltip-title">${escapeHtml(ptName(pt))}${escapeHtml(hanja)}</div>
    <div class="tooltip-sub">${escapeHtml(pt.code)} · ${escapeHtml(ptMeridianName(pt))}${sideNote}</div>
    <div class="tooltip-desc">${escapeHtml(ptSummary(pt))}</div>
  `;
  els.tooltip.classList.remove("hidden");
  moveTooltip(event);
}

function moveTooltip(event) {
  const rect = els.viewport.getBoundingClientRect();
  const x = Math.min(rect.width - 260, Math.max(10, event.clientX - rect.left + 14));
  const y = Math.min(rect.height - 100, Math.max(10, event.clientY - rect.top - 12));
  els.tooltip.style.left = `${x}px`;
  els.tooltip.style.top = `${y}px`;
}

function hideTooltip() {
  els.tooltip.classList.add("hidden");
}

function setActiveTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll(".panel-tab").forEach((btn) => {
    const isAct = btn.dataset.tab === tabName;
    btn.classList.toggle("active", isAct);
    btn.setAttribute("aria-selected", isAct ? "true" : "false");
  });
  els.tabDetail.classList.toggle("hidden", tabName !== "detail");
  els.tabSearch.classList.toggle("hidden", tabName !== "search");
  els.tabPrescriptions.classList.toggle("hidden", tabName !== "prescriptions");
  els.tabFavorites.classList.toggle("hidden", tabName !== "favorites");
  if (tabName === "favorites") renderFavoritesTab();
}

function selectPoint(code, { switchViewIfNeeded = true, zoom = false } = {}) {
  const pt = state.data.points[code];
  if (!pt) return;
  state.selectedCode = code;
  state.activeOrganFilter = null;

  const onCurrent = pt.coordinates.some((c) => c.view_code === state.currentView);
  if (switchViewIfNeeded && !onCurrent && pt.coordinates.length > 0) {
    switchView(pt.coordinates[0].view_code, code, zoom);
    return;
  }

  renderSvgLayer();
  if (zoom) {
    focusOnPoint(code, 2.3);
  }
  renderOrganEffectMap(pt);
  renderPointDetail(pt);
  renderActiveRxBanner();
  setActiveTab("detail");
  syncUrlState();
}

function renderOrganEffectMap(pt, focusedOrganCode = null) {
  if (!state.data || !els.organSvg) return;
  const organs = state.data.effect_organs || [];
  const organByCode = new Map(organs.map((o) => [o.code, o]));
  let targets = (pt && pt.target_organs) || [];
  if (focusedOrganCode && organByCode.has(focusedOrganCode)) {
    const om = organByCode.get(focusedOrganCode);
    targets = [
      {
        organ_code: om.code,
        organ_name_ko: om.name_ko,
        short_ko: om.short_ko,
        organ_name_en: om.name_en,
        short_en: om.short_en,
        score: 100,
        symptoms: [om.category],
        symptoms_en: [om.category_en || om.category],
      },
    ];
  }
  const targetMap = new Map(targets.map((tItem, idx) => [tItem.organ_code, { ...tItem, rank: idx }]));

  els.btnOrganReset.classList.toggle("hidden", !focusedOrganCode);

  const risk = pt && pt.safety ? pt.safety.risk_level : "low";
  if (!focusedOrganCode && risk === "high") {
    els.organRiskBadge.textContent = t("organRiskHigh");
    els.organRiskBadge.classList.remove("hidden");
  } else {
    els.organRiskBadge.classList.add("hidden");
  }

  if (focusedOrganCode && organByCode.has(focusedOrganCode)) {
    els.organActivePoint.textContent = t("organRelatedPoints")(organName(organByCode.get(focusedOrganCode)));
  } else if (pt) {
    els.organActivePoint.textContent = `${ptShortLabel(pt)} (${pt.code}) →`;
  } else {
    els.organActivePoint.textContent = t("organClickToSearch");
  }

  els.organSummaryPills.innerHTML = targets
    .map((tItem) => {
      const meta = organByCode.get(tItem.organ_code);
      const col = meta ? meta.color : "#38bdf8";
      const oName = targetOrganName(tItem);
      const oShort = targetOrganShort(tItem);
      const symsArr = isEn() ? tItem.symptoms_en || tItem.symptoms || [] : tItem.symptoms || [];
      const syms = symsArr.slice(0, 2).join(" · ");
      return `<button class="organ-pill" data-organ="${escapeHtml(tItem.organ_code)}" type="button" title="${escapeHtml(t("organPillTitle")(oName))}">
        <span class="organ-pill-dot" style="background:${col};box-shadow:0 0 8px ${col}"></span>
        <span>${escapeHtml(oShort)}</span>
        ${syms ? `<small style="color:#94a3b8;font-weight:400">${escapeHtml(syms)}</small>` : ""}
      </button>`;
    })
    .join("");

  els.organSummaryPills.querySelectorAll("[data-organ]").forEach((btn) => {
    btn.addEventListener("click", () => filterByOrgan(btn.dataset.organ));
  });

  const W = 560;
  const H = 1000;
  const defs = [];
  const layers = [];

  for (const o of organs) {
    defs.push(
      `<radialGradient id="og-${o.code}" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stop-color="${o.color}" stop-opacity="0.88" />
        <stop offset="55%" stop-color="${o.color}" stop-opacity="0.32" />
        <stop offset="100%" stop-color="${o.color}" stop-opacity="0" />
      </radialGradient>`
    );
  }
  layers.push(`<defs>${defs.join("")}</defs>`);

  for (const o of organs) {
    const cx = (organX(o) * W).toFixed(1);
    const cy = (organY(o) * H).toFixed(1);
    const oLabel = organName(o);
    if (!targetMap.has(o.code)) {
      layers.push(
        `<g class="organ-hotspot" data-organ="${escapeHtml(o.code)}" tabindex="0" role="button" aria-label="${escapeHtml(oLabel)}">
          <title>${escapeHtml(t("organClickTip")(oLabel))}</title>
          <circle class="organ-idle-dot" cx="${cx}" cy="${cy}" r="8" fill="${o.color}" stroke="${o.color}"></circle>
        </g>`
      );
    }
  }

  const activeEntries = targets
    .map((tItem) => ({ target: tItem, meta: organByCode.get(tItem.organ_code) }))
    .filter((x) => x.meta);

  const leftSlots = [];
  const rightSlots = [];
  for (const entry of activeEntries) {
    if (organX(entry.meta) >= 0.50) rightSlots.push(entry);
    else leftSlots.push(entry);
  }

  function layoutSlotY(list) {
    list.sort((a, b) => organY(a.meta) - organY(b.meta));
    const minGap = 86;
    let prevY = 38;
    for (const item of list) {
      let y = Math.max(54, Math.min(H - 68, organY(item.meta) * H));
      if (y < prevY + minGap) y = prevY + minGap;
      item.boxY = Math.min(H - 60, y);
      prevY = item.boxY;
    }
  }
  layoutSlotY(leftSlots);
  layoutSlotY(rightSlots);

  for (const { target, meta, boxY } of [...leftSlots, ...rightSlots]) {
    const cx = organX(meta) * W;
    const cy = organY(meta) * H;
    const glowR = Math.max(36, meta.r * W * 1.45);
    const isPrimary = target.rank === 0;
    const ringR = isPrimary ? 24 : 18;
    const symsRaw = isEn() ? target.symptoms_en || target.symptoms || [] : target.symptoms || [];
    const syms = symsRaw.slice(0, 2);

    layers.push(
      `<g class="organ-hotspot" data-organ="${escapeHtml(meta.code)}">
        <title>${escapeHtml(organName(meta))}: ${escapeHtml(symsRaw.join(", "))}</title>
        <circle class="organ-active-glow" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${glowR.toFixed(1)}" fill="url(#og-${meta.code})"></circle>
        <circle class="organ-active-ring" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${ringR}" stroke="${meta.color}"></circle>
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${isPrimary ? 7.5 : 5.5}" fill="${meta.color}" stroke="#0b1220" stroke-width="2"></circle>
      </g>`
    );

    const isRight = organX(meta) >= 0.50;
    const hasLine2 = syms.length >= 2;
    const boxW = 186;
    const boxH = hasLine2 ? 66 : 52;
    const boxX = isRight ? W - boxW - 6 : 6;
    const anchorX = isRight ? boxX : boxX + boxW;
    const elbowX = isRight ? Math.max(cx + 18, anchorX - 16) : Math.min(cx - 18, anchorX + 16);
    const clip = (s) => (s.length > 26 ? `${s.slice(0, 25)}…` : s);
    const line1 = clip(syms[0] || organCategory(meta));
    const line2 = syms[1] ? clip(syms[1]) : "";

    layers.push(
      `<polyline class="organ-leader" points="${cx.toFixed(1)},${cy.toFixed(1)} ${elbowX.toFixed(1)},${boxY.toFixed(1)} ${anchorX.toFixed(1)},${boxY.toFixed(1)}" stroke="${meta.color}"></polyline>`
    );
    layers.push(
      `<g class="organ-hotspot" data-organ="${escapeHtml(meta.code)}">
        <rect class="organ-callout-box" x="${boxX}" y="${(boxY - boxH / 2).toFixed(1)}" width="${boxW}" height="${boxH}" stroke="${meta.color}"></rect>
        <text class="organ-callout-title" x="${boxX + 10}" y="${(boxY - (hasLine2 ? 12 : 4)).toFixed(1)}">${escapeHtml(organShort(meta))}${isPrimary ? " ★" : ""}</text>
        <text class="organ-callout-sub" x="${boxX + 10}" y="${(boxY + (hasLine2 ? 6 : 14)).toFixed(1)}">${escapeHtml(line1)}</text>
        ${hasLine2 ? `<text class="organ-callout-sub" x="${boxX + 10}" y="${(boxY + 21).toFixed(1)}">${escapeHtml(line2)}</text>` : ""}
      </g>`
    );
  }

  els.organSvg.innerHTML = layers.join("");
  els.organSvg.querySelectorAll("[data-organ]").forEach((el) => {
    el.addEventListener("click", () => filterByOrgan(el.dataset.organ));
  });
}

function filterByOrgan(organCode) {
  const organ = (state.data.effect_organs || []).find((o) => o.code === organCode);
  if (!organ) return;

  state.activeOrganFilter = organCode;
  state.activePrescriptionCode = null;
  renderActiveRxBanner();

  const matched = [];
  for (const pt of Object.values(state.data.points)) {
    const hit = (pt.target_organs || []).find((ti) => ti.organ_code === organCode);
    if (hit) matched.push({ pt, score: hit.score + (pt.is_key_point ? 15 : 0) });
  }
  matched.sort((a, b) => b.score - a.score || a.pt.code.localeCompare(b.pt.code));
  const top = matched.slice(0, 60);

  state.highlightedCodes = new Set(top.map((x) => x.pt.code));
  els.btnClearHighlight.classList.toggle("hidden", state.highlightedCodes.size === 0);
  els.searchInput.value = organName(organ);
  els.btnSearchClear.classList.remove("hidden");
  els.searchCount.textContent = String(matched.length);
  renderSvgLayer();
  renderOrganEffectMap(null, organCode);

  els.tabSearch.innerHTML = `
    <div class="info-card" style="padding:10px 12px">
      <div class="effect-desc">${t("organFilterSummary")(organ.color, escapeHtml(organName(organ)), matched.length)}</div>
    </div>
    ${top
      .map(
        ({ pt }) => `
        <button class="list-card" data-code="${escapeHtml(pt.code)}" type="button">
          <div class="list-card-head">
            <span class="list-card-title">${escapeHtml(ptName(pt))} ${pt.name_hanja ? `<small style="color:var(--text-secondary)">${escapeHtml(pt.name_hanja)}</small>` : ""}</span>
            <span class="tag">${escapeHtml(pt.code)}</span>
          </div>
          <div class="list-card-desc">${escapeHtml(ptTradName(pt))} · ${escapeHtml(ptMeridianName(pt))} — ${escapeHtml(ptSummary(pt))}</div>
        </button>`
      )
      .join("")}
  `;
  els.tabSearch.querySelectorAll(".list-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectPoint(btn.dataset.code, { switchViewIfNeeded: true, zoom: true });
    });
  });
  setActiveTab("search");
}

function renderActiveRxBanner() {
  if (!state.activePrescriptionCode) {
    els.rxBanner.classList.add("hidden");
    els.rxBanner.innerHTML = "";
    return;
  }
  const rx = state.data.prescriptions.find((r) => r.code === state.activePrescriptionCode);
  if (!rx) {
    els.rxBanner.classList.add("hidden");
    return;
  }

  const proto = isEn() ? rx.protocol_en || rx.protocol : rx.protocol;
  els.rxBanner.classList.remove("hidden");
  els.rxBanner.innerHTML = `
    <div class="rx-banner-top">
      <span class="rx-banner-title">${escapeHtml(t("rxBannerTitle")(rxName(rx), rx.points.length))}</span>
      <button id="btn-rx-close" class="chip" type="button">${escapeHtml(t("closeBtn"))}</button>
    </div>
    ${proto ? `<div class="rx-banner-proto">${escapeHtml(proto)}</div>` : ""}
    <div class="rx-steps">
      ${rx.points
        .map((p, idx) => {
          const isAct = p.code === state.selectedCode ? "active" : "";
          const pLabel = isEn() ? (p.name_en || p.code).split(" (")[0] : p.name_ko.split(" (")[0];
          return `<button class="rx-step-btn ${isAct}" data-rx-step="${escapeHtml(p.code)}" type="button">${idx + 1}. ${escapeHtml(pLabel)} (${escapeHtml(p.code)})</button>`;
        })
        .join("")}
    </div>
  `;

  els.rxBanner.querySelector("#btn-rx-close").addEventListener("click", clearHighlightsAndRx);
  els.rxBanner.querySelectorAll("[data-rx-step]").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectPoint(btn.dataset.rxStep, { switchViewIfNeeded: true, zoom: true });
    });
  });
}

function renderPointDetail(pt) {
  const safety = pt.safety || {
    risk_level: "low",
    side_effects: [],
    contraindications: [],
    precautions: [],
    side_effects_en: [],
    contraindications_en: [],
    precautions_en: [],
  };
  const riskLabel =
    safety.risk_level === "high"
      ? t("riskHigh")
      : safety.risk_level === "moderate"
      ? t("riskModerate")
      : t("riskLow");
  const riskClass =
    safety.risk_level === "high"
      ? "tag-risk-high"
      : safety.risk_level === "moderate"
      ? "tag-risk-moderate"
      : "tag-emerald";
  const isFav = state.favorites.has(pt.code);

  const effectsHtml = (pt.effects || [])
    .map((ef) => {
      const sName = isEn() ? ef.symptom_name_en || ef.symptom_name_ko : ef.symptom_name_ko;
      const cat = isEn() ? ef.category_en || ef.category : ef.category;
      const desc = isEn() ? ef.efficacy_detail_en || ef.efficacy_detail : ef.efficacy_detail;
      return `
      <div class="effect-item">
        <div class="effect-head">
          <span>${escapeHtml(sName)} <small style="color:var(--text-muted);font-weight:400">· ${escapeHtml(cat)}</small></span>
          <span class="stars" title="${escapeHtml(t("relevanceTitle")(ef.relevance))}">${"★".repeat(ef.relevance)}${"☆".repeat(3 - ef.relevance)}</span>
        </div>
        <div class="effect-desc">${escapeHtml(desc)}</div>
      </div>`;
    })
    .join("");

  const contraArr = isEn() ? safety.contraindications_en || [] : safety.contraindications || [];
  const seArr = isEn() ? safety.side_effects_en || [] : safety.side_effects || [];
  const preArr = isEn() ? safety.precautions_en || [] : safety.precautions || [];

  const contraHtml = contraArr.length
    ? `<div class="safety-sub">${escapeHtml(t("subContra"))}</div><ul class="safety-list">${contraArr.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>`
    : "";
  const seHtml = seArr.length
    ? `<div class="safety-sub">${escapeHtml(t("subSideEffects"))}</div><ul class="safety-list">${seArr.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>`
    : "";
  const preHtml = preArr.length
    ? `<div class="safety-sub">${escapeHtml(t("subPrecautions"))}</div><ul class="safety-list">${preArr.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>`
    : "";

  const crossCorrs = (pt.correspondences || []).filter((c) => c.relation_type !== "near_acupoint");
  const nearCorrs = (pt.correspondences || []).filter((c) => c.relation_type === "near_acupoint");
  const tradShortMap = t("tradShort");

  const corrHtml = crossCorrs.length
    ? `<div class="info-card">
        <h3>${escapeHtml(t("secCrossCorr"))} <span>${crossCorrs.length}</span></h3>
        ${crossCorrs
          .map((c) => {
            const relName = isEn() ? c.related_name_en || c.related_name_ko : c.related_name_ko;
            const relNote = isEn() ? c.relation_label_en || "Related Point" : c.note || c.target_organ_or_area || "";
            const badge = tradShortMap[c.related_tradition_code] || tradShortMap.tcm_acupressure;
            return `
            <button class="corr-btn" data-jump="${escapeHtml(c.related_code)}" type="button">
              <div>
                <strong>${escapeHtml(relName)}</strong>
                <small>${escapeHtml(c.related_code)} · ${escapeHtml(relNote)}</small>
              </div>
              <span class="tag">${escapeHtml(badge)} →</span>
            </button>`;
          })
          .join("")}
      </div>`
    : "";

  const indicationsHtml = (pt.indications || []).length
    ? `<div class="info-card">
        <h3>${escapeHtml(t("secIndications"))} <span>${pt.indications.length}</span></h3>
        <div class="chip-list">
          ${pt.indications
            .slice(0, 24)
            .map((ind) => {
              const label = isEn()
                ? ind.indication_en
                : ind.indication_ko
                ? `${ind.indication_ko} (${ind.indication_en})`
                : ind.indication_en;
              return `<span class="mini-pill">${escapeHtml(label)}</span>`;
            })
            .join("")}
        </div>
        ${
          (pt.actions || []).length
            ? `<div style="margin-top:10px"><span class="meta-label">${escapeHtml(t("metaActions"))}</span><div class="chip-list">${pt.actions
                .slice(0, 12)
                .map((a) => `<span class="mini-pill">${escapeHtml(a.action_verb)} ${escapeHtml(a.target)}</span>`)
                .join("")}</div></div>`
            : ""
        }
      </div>`
    : "";

  const anatHtml = (pt.anatomical_relations || []).length
    ? `<div class="info-card">
        <h3>${escapeHtml(t("secAnatomy"))} <span>${pt.anatomical_relations.length}</span></h3>
        <div class="chip-list">
          ${pt.anatomical_relations
            .slice(0, 14)
            .map((ar) => {
              const codeTag = ar.uberon_code ? ` · ${ar.uberon_code}` : "";
              return `<span class="mini-pill">${escapeHtml(ar.relation_detail)} <strong>${escapeHtml(ar.anatomy_name)}</strong>${escapeHtml(codeTag)}</span>`;
            })
            .join("")}
        </div>
      </div>`
    : "";

  const pubmedHtml = (pt.pubmed_evidence || []).length
    ? `<div class="info-card">
        <h3>${escapeHtml(t("secPubmed"))} <span>${escapeHtml(t("pubmedTopics")(pt.pubmed_evidence.length))}</span></h3>
        ${pt.pubmed_evidence
          .slice(0, 8)
          .map(
            (pm) => `
            <div class="pubmed-item">
              <div><strong>${escapeHtml(pm.mesh_term)}</strong> <small style="color:var(--text-muted)">(${escapeHtml(t("pubmedPapers")(pm.pmid_count))})</small></div>
              <div class="pmid-links">
                ${(pm.pmids || [])
                  .slice(0, 5)
                  .map(
                    (id) =>
                      `<a href="https://pubmed.ncbi.nlm.nih.gov/${encodeURIComponent(id)}/" target="_blank" rel="noopener noreferrer">PMID ${escapeHtml(id)} ↗</a>`
                  )
                  .join("")}
              </div>
            </div>`
          )
          .join("")}
      </div>`
    : "";

  const rxHtml = (pt.prescriptions || []).length
    ? `<div class="info-card">
        <h3>${escapeHtml(t("secPointRx"))} <span>${pt.prescriptions.length}</span></h3>
        ${pt.prescriptions
          .map((rx) => {
            const roleTxt = isEn() ? rx.role_en || rx.role : rx.role;
            return `
            <button class="corr-btn" data-rx="${escapeHtml(rx.code)}" type="button">
              <div><strong>${escapeHtml(rxName(rx))}</strong><small>${escapeHtml(t("roleLabel"))}: ${escapeHtml(roleTxt)}</small></div>
              <span class="tag tag-emerald">${escapeHtml(t("showOnAtlas"))}</span>
            </button>`;
          })
          .join("")}
      </div>`
    : "";

  const nearHtml = nearCorrs.length
    ? `<div class="info-card">
        <h3>${escapeHtml(t("secNear"))}</h3>
        <div class="chip-list">
          ${nearCorrs
            .slice(0, 10)
            .map((n) => {
              const nName = isEn() ? n.related_name_en || n.related_name_ko : n.related_name_ko;
              return `<button class="sym-pill" data-jump="${escapeHtml(n.related_code)}" type="button">${escapeHtml(nName)} (${escapeHtml(n.related_code)})</button>`;
            })
            .join("")}
        </div>
      </div>`
    : "";

  const secondarySubtitle = isEn()
    ? `${pt.name_ko} · ${t("regionLabel")}: ${ptRegionName(pt)}`
    : `${pt.name_en || ""} · ${t("regionLabel")}: ${ptRegionName(pt)}`;

  const locationMetaHtml = isEn()
    ? `
      <div><span class="meta-label">${escapeHtml(t("metaAnatLoc"))}</span>${escapeHtml(pt.anatomical_location_en || pt.anatomical_location)}</div>
      <div><span class="meta-label">${escapeHtml(t("metaStimMethod"))}</span>${escapeHtml(pt.stimulation_method_en || "")}</div>
    `
    : `
      <div><span class="meta-label">${escapeHtml(t("metaAnatLoc"))}</span>${escapeHtml(pt.anatomical_location)}</div>
      ${pt.location_method ? `<div><span class="meta-label">${escapeHtml(t("metaLocMethod"))}</span>${escapeHtml(pt.location_method)}</div>` : ""}
      ${pt.proportional_measure ? `<div><span class="meta-label">${escapeHtml(t("metaPropMeasure"))}</span>${escapeHtml(pt.proportional_measure)}</div>` : ""}
      ${pt.stimulation_method ? `<div><span class="meta-label">${escapeHtml(t("metaStimMethod"))}</span>${escapeHtml(pt.stimulation_method)}</div>` : ""}
    `;

  const sg = pt.sex_guidance || null;
  const sgText = sg
    ? isFemale()
      ? isEn()
        ? sg.female_en
        : sg.female_ko
      : isEn()
      ? sg.male_en
      : sg.male_ko
    : "";
  const khtPriorityNote =
    pt.tradition_code === "kht"
      ? isFemale()
        ? t("khtHandPriorityFemale")
        : t("khtHandPriorityMale")
      : "";
  const sexGuidanceHtml =
    sgText || khtPriorityNote
      ? `<div class="info-card sex-guidance-card ${isFemale() ? "sex-female" : ""}">
          <h3>${escapeHtml(t("secSexGuidance"))} <span class="tag ${isFemale() ? "tag-sex-female" : "tag-sex-male"}">${escapeHtml(isFemale() ? t("sexFemale") : t("sexMale"))}</span></h3>
          ${sgText ? `<p class="sex-guidance-note">${escapeHtml(sgText)}</p>` : ""}
          ${khtPriorityNote ? `<div class="${sgText ? "sex-guidance-sub" : "sex-guidance-note"}">${escapeHtml(khtPriorityNote)}</div>` : ""}
        </div>`
      : "";

  els.tabDetail.innerHTML = `
    <div class="point-hero">
      <div class="badge-row">
        <span class="tag">${escapeHtml(pt.code)}</span>
        <span class="tag tag-muted">${escapeHtml(ptTradName(pt))}</span>
        <span class="tag tag-muted">${escapeHtml(ptMeridianName(pt))}</span>
        ${pt.is_key_point ? `<span class="tag tag-gold">${escapeHtml(t("keyPointTag"))}</span>` : ""}
        <span class="tag ${riskClass}">${escapeHtml(riskLabel)}</span>
      </div>
      <h2 class="point-title">
        ${escapeHtml(ptName(pt))}
        ${pt.name_hanja ? `<span class="point-hanja">${escapeHtml(pt.name_hanja)}</span>` : ""}
      </h2>
      <div class="point-en">${escapeHtml(secondarySubtitle)}</div>
      <p class="point-summary">${escapeHtml(ptSummary(pt))}</p>
      <div class="hero-actions">
        <button id="btn-toggle-fav" class="action-btn ${isFav ? "fav-active" : ""}" type="button">${escapeHtml(isFav ? t("favSaved") : t("favAdd"))}</button>
        <button id="btn-share-link" class="action-btn" type="button">${escapeHtml(t("copyLink"))}</button>
        <button id="btn-focus-zoom" class="action-btn" type="button">${escapeHtml(t("focusZoom"))}</button>
      </div>
    </div>

    ${sexGuidanceHtml}

    <div class="info-card">
      <h3>${escapeHtml(t("secEffects"))} <span>${(pt.effects || []).length}</span></h3>
      ${effectsHtml || `<div class="effect-desc">${escapeHtml(t("noEffects"))}</div>`}
    </div>

    <div class="info-card safety-card risk-${safety.risk_level}">
      <h3>${escapeHtml(t("secSafety"))} <span>${escapeHtml(riskLabel)}</span></h3>
      ${contraHtml}
      ${seHtml}
      ${preHtml}
    </div>

    <div class="info-card">
      <h3>${escapeHtml(t("secLocation"))}</h3>
      <div class="meta-grid">
        ${locationMetaHtml}
      </div>
    </div>

    ${corrHtml}
    ${rxHtml}
    ${indicationsHtml}
    ${anatHtml}
    ${pubmedHtml}
    ${nearHtml}
  `;

  els.tabDetail.querySelector("#btn-toggle-fav").addEventListener("click", () => {
    const label = ptShortLabel(pt);
    if (state.favorites.has(pt.code)) {
      state.favorites.delete(pt.code);
      showToast(t("toastFavRemoved")(label));
    } else {
      state.favorites.add(pt.code);
      showToast(t("toastFavAdded")(label));
    }
    saveFavorites();
    renderPointDetail(pt);
  });

  els.tabDetail.querySelector("#btn-share-link").addEventListener("click", async () => {
    state.explicitLang = true;
    syncUrlState();
    const url = window.location.href;
    try {
      await navigator.clipboard.writeText(url);
      showToast(t("toastLinkCopied"));
    } catch {
      showToast(t("toastLinkFallback"));
    }
  });

  els.tabDetail.querySelector("#btn-focus-zoom").addEventListener("click", () => {
    selectPoint(pt.code, { switchViewIfNeeded: true, zoom: true });
    setMobilePane("atlas");
  });

  els.tabDetail.querySelectorAll("[data-jump]").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectPoint(btn.dataset.jump, { switchViewIfNeeded: true, zoom: true });
    });
  });

  els.tabDetail.querySelectorAll("[data-rx]").forEach((btn) => {
    btn.addEventListener("click", () => applyPrescriptionHighlight(btn.dataset.rx));
  });
}

function renderFavoritesTab() {
  const favCodes = Array.from(state.favorites).filter((c) => state.data.points[c]);
  if (!favCodes.length) {
    els.tabFavorites.innerHTML = `<div class="info-card"><div class="effect-desc">${t("favEmpty")}</div></div>`;
    return;
  }
  els.tabFavorites.innerHTML = `
    <button id="btn-highlight-favs" class="chip active" style="align-self:flex-start" type="button">${escapeHtml(t("favHighlightAll")(favCodes.length))}</button>
    ${favCodes
      .map((code) => {
        const pt = state.data.points[code];
        return `
        <button class="list-card" data-code="${escapeHtml(pt.code)}" type="button">
          <div class="list-card-head">
            <span class="list-card-title">★ ${escapeHtml(ptName(pt))}</span>
            <span class="tag">${escapeHtml(pt.code)}</span>
          </div>
          <div class="list-card-desc">${escapeHtml(ptTradName(pt))} · ${escapeHtml(ptSummary(pt))}</div>
        </button>`;
      })
      .join("")}
  `;
  els.tabFavorites.querySelector("#btn-highlight-favs").addEventListener("click", () => {
    state.highlightedCodes = new Set(favCodes);
    els.btnClearHighlight.classList.remove("hidden");
    renderSvgLayer();
    showToast(t("toastFavHighlighted")(favCodes.length));
  });
  els.tabFavorites.querySelectorAll(".list-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectPoint(btn.dataset.code, { switchViewIfNeeded: true, zoom: true });
    });
  });
}

function runSearch(query) {
  const q = query.trim().toLowerCase();
  els.btnSearchClear.classList.toggle("hidden", !q);
  state.activeOrganFilter = null;
  state.activePrescriptionCode = null;
  renderActiveRxBanner();

  if (!q) {
    state.highlightedCodes.clear();
    els.btnClearHighlight.classList.add("hidden");
    els.searchCount.textContent = "0";
    els.tabSearch.innerHTML = `<div class="info-card"><div class="effect-desc">${t("searchEmptyPrompt")}</div></div>`;
    renderSvgLayer();
    if (state.selectedCode) renderOrganEffectMap(state.data.points[state.selectedCode]);
    return;
  }

  const matchedSymCodes = new Set();
  for (const sym of state.data.symptoms) {
    const hay = `${sym.name_ko} ${sym.name_en || ""} ${sym.category} ${sym.category_en || ""} ${(sym.keywords || []).join(" ")}`.toLowerCase();
    if (hay.includes(q)) matchedSymCodes.add(sym.code);
  }

  const scored = [];
  for (const pt of Object.values(state.data.points)) {
    let score = 0;
    const codeLow = pt.code.toLowerCase();
    const nameLow = `${pt.name_ko} ${pt.name_hanja || ""} ${pt.name_en || ""} ${(pt.aliases || []).join(" ")}`.toLowerCase();
    if (codeLow === q) score += 120;
    else if (codeLow.includes(q)) score += 70;
    if (nameLow.includes(q)) score += 65;
    if ((pt.summary || "").toLowerCase().includes(q) || (pt.summary_en || "").toLowerCase().includes(q)) score += 35;

    for (const ef of pt.effects || []) {
      if (
        matchedSymCodes.has(ef.symptom_code) ||
        (ef.efficacy_detail || "").toLowerCase().includes(q) ||
        (ef.efficacy_detail_en || "").toLowerCase().includes(q)
      ) {
        score += 20 + ef.relevance * 14;
      }
    }
    for (const ind of pt.indications || []) {
      if (
        ind.indication_en.toLowerCase().includes(q) ||
        (ind.indication_ko || "").toLowerCase().includes(q)
      ) {
        score += 18;
        break;
      }
    }
    if (score > 0) {
      if (pt.is_key_point) score += 10;
      scored.push({ pt, score });
    }
  }

  scored.sort((a, b) => b.score - a.score || a.pt.code.localeCompare(b.pt.code));
  const top = scored.slice(0, 60);

  state.highlightedCodes = new Set(top.map((x) => x.pt.code));
  els.btnClearHighlight.classList.toggle("hidden", state.highlightedCodes.size === 0);
  els.searchCount.textContent = String(scored.length);
  renderSvgLayer();

  if (!top.length) {
    els.tabSearch.innerHTML = `<div class="info-card"><div class="effect-desc">${escapeHtml(t("searchNoMatch")(query))}</div></div>`;
  } else {
    els.tabSearch.innerHTML = top
      .map(
        ({ pt }) => `
        <button class="list-card" data-code="${escapeHtml(pt.code)}" type="button">
          <div class="list-card-head">
            <span class="list-card-title">${escapeHtml(ptName(pt))} ${pt.name_hanja ? `<small style="color:var(--text-secondary)">${escapeHtml(pt.name_hanja)}</small>` : ""}</span>
            <span class="tag">${escapeHtml(pt.code)}</span>
          </div>
          <div class="list-card-desc">${escapeHtml(ptTradName(pt))} · ${escapeHtml(ptMeridianName(pt))} — ${escapeHtml(ptSummary(pt))}</div>
        </button>`
      )
      .join("");

    els.tabSearch.querySelectorAll(".list-card").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectPoint(btn.dataset.code, { switchViewIfNeeded: true, zoom: true });
      });
    });
  }
  setActiveTab("search");
}

function renderPrescriptionsTab() {
  const rawList = state.data.prescriptions || [];
  const list = [...rawList].sort((a, b) => {
    const rank = (r) => {
      const f = r.sex_focus || "all";
      if (f === state.sex) return 0;
      if (f === "all") return 1;
      return 2;
    };
    return rank(a) - rank(b);
  });
  els.rxCount.textContent = String(list.length);
  els.tabPrescriptions.innerHTML = list
    .map((rx) => {
      const desc = isEn() ? rx.description_en || rx.description : rx.description;
      const proto = isEn() ? rx.protocol_en || rx.protocol : rx.protocol;
      const caut = isEn() ? rx.cautions_en || rx.cautions : rx.cautions;
      const sexBadge =
        rx.sex_focus === "male"
          ? `<span class="tag tag-sex-male">${escapeHtml(t("rxBadgeMale"))}</span>`
          : rx.sex_focus === "female"
          ? `<span class="tag tag-sex-female">${escapeHtml(t("rxBadgeFemale"))}</span>`
          : "";
      return `
      <div class="list-card" data-rx="${escapeHtml(rx.code)}" role="button" tabindex="0">
        <div class="list-card-head">
          <span class="list-card-title">${escapeHtml(rxName(rx))}</span>
          <span style="display:inline-flex;gap:5px;align-items:center;flex-shrink:0">
            ${sexBadge}
            <span class="tag tag-emerald">${escapeHtml(t("rxPointUnit")(rx.points.length))}</span>
          </span>
        </div>
        <div class="list-card-desc" style="margin-bottom:8px">${escapeHtml(desc)}</div>
        <div class="chip-list">
          ${rx.points
            .map((p) => {
              const pLbl = isEn() ? (p.name_en || p.code).split(" (")[0] : p.name_ko.split(" (")[0];
              return `<span class="mini-pill">${escapeHtml(pLbl)} (${escapeHtml(p.code)})</span>`;
            })
            .join("")}
        </div>
        ${proto ? `<div class="list-card-desc" style="margin-top:8px;color:#93c5fd">${escapeHtml(t("rxMethodPrefix"))}: ${escapeHtml(proto)}</div>` : ""}
        ${caut ? `<div class="list-card-desc" style="margin-top:4px;color:#fda4af">${escapeHtml(t("rxCautionPrefix"))}: ${escapeHtml(caut)}</div>` : ""}
      </div>`;
    })
    .join("");

  els.tabPrescriptions.querySelectorAll("[data-rx]").forEach((card) => {
    card.addEventListener("click", () => applyPrescriptionHighlight(card.dataset.rx));
  });
}

function applyPrescriptionHighlight(rxCode) {
  const rx = state.data.prescriptions.find((r) => r.code === rxCode);
  if (!rx) return;
  const codes = rx.points.map((p) => p.code);
  state.activePrescriptionCode = rxCode;
  state.activeOrganFilter = null;
  state.highlightedCodes = new Set(codes);
  els.btnClearHighlight.classList.remove("hidden");
  renderActiveRxBanner();

  const viewHits = new Map();
  for (const code of codes) {
    const pt = state.data.points[code];
    if (!pt) continue;
    for (const c of pt.coordinates) {
      viewHits.set(c.view_code, (viewHits.get(c.view_code) || 0) + 1);
    }
  }
  let bestView = state.currentView;
  let bestCount = -1;
  for (const [vc, cnt] of viewHits.entries()) {
    if (cnt > bestCount) {
      bestCount = cnt;
      bestView = vc;
    }
  }
  if (bestView !== state.currentView) {
    switchView(bestView, codes[0], false);
  } else {
    selectPoint(codes[0], { switchViewIfNeeded: false, zoom: false });
  }
  setMobilePane("atlas");
}

function clearHighlightsAndRx() {
  state.highlightedCodes.clear();
  state.activeOrganFilter = null;
  state.activePrescriptionCode = null;
  els.searchInput.value = "";
  els.btnSearchClear.classList.add("hidden");
  els.btnClearHighlight.classList.add("hidden");
  renderActiveRxBanner();
  renderSvgLayer();
  if (state.selectedCode && state.data.points[state.selectedCode]) {
    renderOrganEffectMap(state.data.points[state.selectedCode]);
  }
}

function setMobilePane(paneName) {
  if (!els.workspace) return;
  els.workspace.dataset.mobilePane = paneName;
  document.querySelectorAll(".mobile-pane-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.pane === paneName);
  });
  if (paneName === "atlas") {
    requestAnimationFrame(fitStageToViewport);
  }
}

function bindViewportInteractions() {
  const vp = els.viewport;

  vp.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.16 : 1 / 1.16;
      zoomAt(factor, e.clientX, e.clientY);
    },
    { passive: false }
  );

  vp.addEventListener("dblclick", (e) => {
    if (e.target.closest(".zoom-bar, button")) return;
    zoomAt(1.6, e.clientX, e.clientY);
  });

  vp.addEventListener("pointerdown", (e) => {
    if (e.target.closest("[data-code], .zoom-bar, button, select, input")) return;
    vp.setPointerCapture(e.pointerId);
    state.pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

    if (state.pointers.size === 1) {
      state.dragging = true;
      state.dragStartX = e.clientX;
      state.dragStartY = e.clientY;
      state.dragOriginTx = state.tx;
      state.dragOriginTy = state.ty;
    } else if (state.pointers.size === 2) {
      state.dragging = false;
      const [p1, p2] = Array.from(state.pointers.values());
      state.pinchStartDist = Math.hypot(p2.x - p1.x, p2.y - p1.y);
      state.pinchStartScale = state.scale;
    }
  });

  vp.addEventListener("pointermove", (e) => {
    if (!state.pointers.has(e.pointerId)) return;
    state.pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

    if (state.pointers.size === 2 && state.pinchStartDist > 0) {
      const [p1, p2] = Array.from(state.pointers.values());
      const dist = Math.hypot(p2.x - p1.x, p2.y - p1.y);
      const midX = (p1.x + p2.x) / 2;
      const midY = (p1.y + p2.y) / 2;
      const desired = state.pinchStartScale * (dist / state.pinchStartDist);
      zoomAt(desired / state.scale, midX, midY);
    } else if (state.dragging && state.pointers.size === 1) {
      state.tx = state.dragOriginTx + (e.clientX - state.dragStartX);
      state.ty = state.dragOriginTy + (e.clientY - state.dragStartY);
      applyTransform();
    }
  });

  const endPointer = (e) => {
    state.pointers.delete(e.pointerId);
    if (state.pointers.size < 2) state.pinchStartDist = 0;
    if (state.pointers.size === 0) state.dragging = false;
  };
  vp.addEventListener("pointerup", endPointer);
  vp.addEventListener("pointercancel", endPointer);

  $("btn-zoom-in").addEventListener("click", () => {
    const r = vp.getBoundingClientRect();
    zoomAt(1.3, r.left + r.width / 2, r.top + r.height / 2);
  });
  $("btn-zoom-out").addEventListener("click", () => {
    const r = vp.getBoundingClientRect();
    zoomAt(1 / 1.3, r.left + r.width / 2, r.top + r.height / 2);
  });
  $("btn-zoom-reset").addEventListener("click", fitStageToViewport);

  window.addEventListener("keydown", (e) => {
    const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName || "");
    if (e.key === "/" && !typing) {
      e.preventDefault();
      els.searchInput.focus();
      els.searchInput.select();
    } else if (e.key === "Escape") {
      clearHighlightsAndRx();
      if (typing) document.activeElement.blur();
    } else if (!typing && (e.key === "+" || e.key === "=")) {
      const r = vp.getBoundingClientRect();
      zoomAt(1.25, r.left + r.width / 2, r.top + r.height / 2);
    } else if (!typing && e.key === "-") {
      const r = vp.getBoundingClientRect();
      zoomAt(1 / 1.25, r.left + r.width / 2, r.top + r.height / 2);
    } else if (!typing && e.key === "0") {
      fitStageToViewport();
    }
  });

  window.addEventListener("resize", fitStageToViewport);
}

async function init() {
  els.workspace = document.querySelector(".workspace");
  els.headerStats = $("header-stats");
  els.viewTabs = $("view-tabs");
  els.viewport = $("viewport");
  els.stage = $("stage");
  els.atlasImage = $("atlas-image");
  els.atlasSvg = $("atlas-svg");
  els.organImage = $("organ-image");
  els.organSvg = $("organ-svg");
  els.organActivePoint = $("organ-active-point");
  els.organSummaryPills = $("organ-summary-pills");
  els.organRiskBadge = $("organ-risk-badge");
  els.btnOrganReset = $("btn-organ-reset");
  els.rxBanner = $("rx-banner");
  els.tooltip = $("hover-tooltip");
  els.zoomReadout = $("zoom-readout");
  els.btnBilateral = $("btn-toggle-bilateral");
  els.footSideGroup = $("foot-side-group");
  els.meridianFilter = $("meridian-filter");
  els.btnClearHighlight = $("btn-clear-highlight");
  els.searchInput = $("search-input");
  els.btnSearchClear = $("btn-search-clear");
  els.quickSymptoms = $("quick-symptoms");
  els.tabDetail = $("tab-detail");
  els.tabSearch = $("tab-search");
  els.tabPrescriptions = $("tab-prescriptions");
  els.tabFavorites = $("tab-favorites");
  els.searchCount = $("search-count");
  els.rxCount = $("rx-count");
  els.favCount = $("fav-count");
  els.toast = $("toast");

  // Apply detected initial language immediately before data arrives
  applyStaticLanguage();

  // Language switcher buttons
  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.lang !== state.lang) {
        setLanguage(btn.dataset.lang, { syncUrl: true, notify: true });
      }
    });
  });

  // Sex switcher buttons (Male / Female)
  document.querySelectorAll(".sex-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.sex !== state.sex) {
        setSex(btn.dataset.sex, { syncUrl: true, notify: true });
      }
    });
  });

  loadFavorites();
  saveFavorites();

  const res = await fetch("data/atlas.json");
  if (!res.ok) throw new Error(`atlas.json load failed (${res.status})`);
  state.data = await res.json();

  if (els.organImage) {
    els.organImage.src = getOrganImage();
  }

  els.headerStats.textContent = t("headerStats")(state.data.stats);

  $("btn-mode-key").addEventListener("click", () => {
    state.showAllPoints = false;
    $("btn-mode-key").classList.add("active");
    $("btn-mode-all").classList.remove("active");
    renderSvgLayer();
  });
  $("btn-mode-all").addEventListener("click", () => {
    state.showAllPoints = true;
    $("btn-mode-all").classList.add("active");
    $("btn-mode-key").classList.remove("active");
    renderSvgLayer();
  });
  $("btn-toggle-lines").addEventListener("click", (e) => {
    state.showMeridianLines = !state.showMeridianLines;
    e.currentTarget.classList.toggle("active", state.showMeridianLines);
    renderSvgLayer();
  });
  $("btn-toggle-labels").addEventListener("click", (e) => {
    state.showLabels = !state.showLabels;
    e.currentTarget.classList.toggle("active", state.showLabels);
    updateInverseScaledElements();
  });
  els.btnBilateral.addEventListener("click", (e) => {
    state.showBilateral = !state.showBilateral;
    e.currentTarget.classList.toggle("active", state.showBilateral);
    renderSvgLayer();
  });
  els.footSideGroup.querySelectorAll("[data-foot-side]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.footSideFilter = btn.dataset.footSide;
      els.footSideGroup.querySelectorAll("[data-foot-side]").forEach((b) => {
        b.classList.toggle("active", b.dataset.footSide === state.footSideFilter);
      });
      renderSvgLayer();
    });
  });
  els.meridianFilter.addEventListener("change", (e) => {
    state.meridianFilter = e.target.value;
    if (state.meridianFilter) {
      state.showAllPoints = true;
      $("btn-mode-all").classList.add("active");
      $("btn-mode-key").classList.remove("active");
    }
    renderSvgLayer();
  });
  els.btnClearHighlight.addEventListener("click", clearHighlightsAndRx);
  els.btnOrganReset.addEventListener("click", clearHighlightsAndRx);

  document.querySelectorAll(".mobile-pane-btn").forEach((btn) => {
    btn.addEventListener("click", () => setMobilePane(btn.dataset.pane));
  });

  let searchTimer = null;
  els.searchInput.addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => runSearch(e.target.value), 120);
  });
  els.btnSearchClear.addEventListener("click", () => {
    els.searchInput.value = "";
    runSearch("");
    setActiveTab("detail");
  });
  document.querySelectorAll(".panel-tab").forEach((btn) => {
    btn.addEventListener("click", () => setActiveTab(btn.dataset.tab));
  });

  bindViewportInteractions();
  renderPrescriptionsTab();

  window.addEventListener("hashchange", applyHashNavigation);
  applyHashNavigation();
}

init().catch((err) => {
  console.error(err);
  const el = $("header-stats");
  if (el) el.textContent = t("loadError")(err.message);
});
