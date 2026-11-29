/* Interactive Acupuncture, KHT, Foot Reflexology & Auricular Atlas */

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

const VIEW_SHORT_LABELS = {
  body_front: "인체 전면",
  body_back: "인체 후면",
  hand_palm: "손바닥 (수지침)",
  hand_dorsum: "손등 (수지침)",
  foot_sole: "발바닥 (반사구)",
  foot_dorsum: "발등",
  head_face: "얼굴 · 두부",
  ear_lateral: "귀 (이혈)",
};

const QUICK_SYMPTOMS = ["두통", "소화불량", "불면증", "어깨결림", "요통", "생리통", "비염", "피로"];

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

const state = {
  data: null,
  currentView: "body_front",
  selectedCode: null,
  showAllPoints: false,
  showMeridianLines: true,
  showLabels: false,
  showBilateral: true,
  footSideFilter: "all", // all | right | left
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

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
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

function syncUrlHash() {
  const params = new URLSearchParams();
  if (state.currentView) params.set("view", state.currentView);
  if (state.selectedCode) params.set("point", state.selectedCode);
  const next = `#${params.toString()}`;
  if (window.location.hash !== next) {
    history.replaceState(null, "", next);
  }
}

function parseUrlHash() {
  const raw = window.location.hash.replace(/^#/, "");
  if (!raw) return {};
  const p = new URLSearchParams(raw);
  return {
    view: p.get("view") || null,
    point: p.get("point") || null,
  };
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
  const px = coord.x * state.stageW;
  const py = coord.y * state.stageH;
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
  els.viewTabs.innerHTML = VIEW_ORDER.map((vcode) => {
    const label = VIEW_SHORT_LABELS[vcode] || vcode;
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
  const options = ['<option value="">전체 경맥 · 기맥</option>'];
  for (const m of state.data.meridians) {
    if (presentMeridians.has(m.code)) {
      const sel = m.code === state.meridianFilter ? "selected" : "";
      options.push(`<option value="${escapeHtml(m.code)}" ${sel}>${escapeHtml(m.symbol)} · ${escapeHtml(m.name_ko)}</option>`);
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

  els.atlasImage.src = view.image;
  els.atlasImage.alt = view.name_ko;
  fitStageToViewport();

  if (selectCodeAfter && state.data.points[selectCodeAfter]) {
    selectPoint(selectCodeAfter, { switchViewIfNeeded: false, zoom: shouldZoom });
  } else {
    syncUrlHash();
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
        .map(({ coord }) => `${(coord.x * W).toFixed(1)},${(coord.y * H).toFixed(1)}`)
        .join(" ");
      const col = colorForMeridian(mc);
      parts.push(`<polyline class="meridian-line" points="${ptsAttr}" stroke="${col}"></polyline>`);

      if (allowMirror && mc !== "CV" && mc !== "GV") {
        const mirAttr = list
          .map(({ coord }) => `${((1 - coord.x) * W).toFixed(1)},${(coord.y * H).toFixed(1)}`)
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
    const cy = (coord.y * H).toFixed(1);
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
    const shortName = point.name_ko.split(" (")[0];

    parts.push(
      `<g class="point-group" data-code="${escapeHtml(point.code)}" opacity="${opacity}" tabindex="0" role="button" aria-label="${escapeHtml(point.name_ko)} (${escapeHtml(point.code)})">`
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
    drawPoint(point, coord, coord.x, false);
    if (allowMirror && coord.side === "bilateral" && Math.abs(coord.x - 0.5) > 0.015) {
      drawPoint(point, coord, 1 - coord.x, true);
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
        ? " · 왼발 전용"
        : " · 오른발 전용"
      : "";
  els.tooltip.innerHTML = `
    <div class="tooltip-title">${escapeHtml(pt.name_ko)}${escapeHtml(hanja)}</div>
    <div class="tooltip-sub">${escapeHtml(pt.code)} · ${escapeHtml(pt.meridian_name_ko)}${sideNote}</div>
    <div class="tooltip-desc">${escapeHtml(pt.summary)}</div>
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
  syncUrlHash();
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
        score: 100,
        symptoms: [om.category],
      },
    ];
  }
  const targetMap = new Map(targets.map((t, idx) => [t.organ_code, { ...t, rank: idx }]));

  els.btnOrganReset.classList.toggle("hidden", !focusedOrganCode);

  // Show high-risk warning pill right in the middle panel header when relevant
  const risk = pt && pt.safety ? pt.safety.risk_level : "low";
  if (!focusedOrganCode && risk === "high") {
    els.organRiskBadge.textContent = "⚠ 고주의";
    els.organRiskBadge.classList.remove("hidden");
  } else {
    els.organRiskBadge.classList.add("hidden");
  }

  if (focusedOrganCode && organByCode.has(focusedOrganCode)) {
    els.organActivePoint.textContent = `${organByCode.get(focusedOrganCode).name_ko} 관련 혈자리`;
  } else if (pt) {
    els.organActivePoint.textContent = `${pt.name_ko.split(" (")[0]} (${pt.code}) →`;
  } else {
    els.organActivePoint.textContent = "장기 클릭으로 검색";
  }

  els.organSummaryPills.innerHTML = targets
    .map((t) => {
      const meta = organByCode.get(t.organ_code);
      const col = meta ? meta.color : "#38bdf8";
      const syms = (t.symptoms || []).slice(0, 2).join(" · ");
      return `<button class="organ-pill" data-organ="${escapeHtml(t.organ_code)}" type="button" title="${escapeHtml(t.organ_name_ko)} 관련 혈자리 필터">
        <span class="organ-pill-dot" style="background:${col};box-shadow:0 0 8px ${col}"></span>
        <span>${escapeHtml(t.short_ko)}</span>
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
    const cx = (o.x * W).toFixed(1);
    const cy = (o.y * H).toFixed(1);
    if (!targetMap.has(o.code)) {
      layers.push(
        `<g class="organ-hotspot" data-organ="${escapeHtml(o.code)}" tabindex="0" role="button" aria-label="${escapeHtml(o.name_ko)}">
          <title>${escapeHtml(o.name_ko)} — 클릭하여 관련 혈자리 보기</title>
          <circle class="organ-idle-dot" cx="${cx}" cy="${cy}" r="8" fill="${o.color}" stroke="${o.color}"></circle>
        </g>`
      );
    }
  }

  const activeEntries = targets
    .map((t) => ({ target: t, meta: organByCode.get(t.organ_code) }))
    .filter((x) => x.meta);

  const leftSlots = [];
  const rightSlots = [];
  for (const entry of activeEntries) {
    if (entry.meta.x >= 0.50) rightSlots.push(entry);
    else leftSlots.push(entry);
  }

  function layoutSlotY(list) {
    list.sort((a, b) => a.meta.y - b.meta.y);
    const minGap = 86;
    let prevY = 38;
    for (const item of list) {
      let y = Math.max(54, Math.min(H - 68, item.meta.y * H));
      if (y < prevY + minGap) y = prevY + minGap;
      item.boxY = Math.min(H - 60, y);
      prevY = item.boxY;
    }
  }
  layoutSlotY(leftSlots);
  layoutSlotY(rightSlots);

  for (const { target, meta, boxY } of [...leftSlots, ...rightSlots]) {
    const cx = meta.x * W;
    const cy = meta.y * H;
    const glowR = Math.max(36, meta.r * W * 1.45);
    const isPrimary = target.rank === 0;
    const ringR = isPrimary ? 24 : 18;

    layers.push(
      `<g class="organ-hotspot" data-organ="${escapeHtml(meta.code)}">
        <title>${escapeHtml(meta.name_ko)}: ${escapeHtml((target.symptoms || []).join(", "))}</title>
        <circle class="organ-active-glow" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${glowR.toFixed(1)}" fill="url(#og-${meta.code})"></circle>
        <circle class="organ-active-ring" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${ringR}" stroke="${meta.color}"></circle>
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${isPrimary ? 7.5 : 5.5}" fill="${meta.color}" stroke="#0b1220" stroke-width="2"></circle>
      </g>`
    );

    const isRight = meta.x >= 0.50;
    const syms = (target.symptoms || []).slice(0, 2);
    const hasLine2 = syms.length >= 2;
    const boxW = 178;
    const boxH = hasLine2 ? 66 : 52;
    const boxX = isRight ? W - boxW - 6 : 6;
    const anchorX = isRight ? boxX : boxX + boxW;
    const elbowX = isRight ? Math.max(cx + 18, anchorX - 16) : Math.min(cx - 18, anchorX + 16);
    const line1 = syms[0] || meta.category;
    const line2 = syms[1] || "";

    layers.push(
      `<polyline class="organ-leader" points="${cx.toFixed(1)},${cy.toFixed(1)} ${elbowX.toFixed(1)},${boxY.toFixed(1)} ${anchorX.toFixed(1)},${boxY.toFixed(1)}" stroke="${meta.color}"></polyline>`
    );
    layers.push(
      `<g class="organ-hotspot" data-organ="${escapeHtml(meta.code)}">
        <rect class="organ-callout-box" x="${boxX}" y="${(boxY - boxH / 2).toFixed(1)}" width="${boxW}" height="${boxH}" stroke="${meta.color}"></rect>
        <text class="organ-callout-title" x="${boxX + 10}" y="${(boxY - (hasLine2 ? 12 : 4)).toFixed(1)}">${escapeHtml(meta.short_ko)}${isPrimary ? " ★" : ""}</text>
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
    const hit = (pt.target_organs || []).find((t) => t.organ_code === organCode);
    if (hit) matched.push({ pt, score: hit.score + (pt.is_key_point ? 15 : 0) });
  }
  matched.sort((a, b) => b.score - a.score || a.pt.code.localeCompare(b.pt.code));
  const top = matched.slice(0, 60);

  state.highlightedCodes = new Set(top.map((x) => x.pt.code));
  els.btnClearHighlight.classList.toggle("hidden", state.highlightedCodes.size === 0);
  els.searchInput.value = organ.name_ko;
  els.btnSearchClear.classList.remove("hidden");
  els.searchCount.textContent = String(matched.length);
  renderSvgLayer();
  renderOrganEffectMap(null, organCode);

  els.tabSearch.innerHTML = `
    <div class="info-card" style="padding:10px 12px">
      <div class="effect-desc"><strong style="color:${organ.color}">${escapeHtml(organ.name_ko)}</strong> 효능 관련 혈자리 <strong>${matched.length}개</strong> (왼쪽 도판에 초록색으로 하이라이트됨)</div>
    </div>
    ${top
      .map(
        ({ pt }) => `
        <button class="list-card" data-code="${escapeHtml(pt.code)}" type="button">
          <div class="list-card-head">
            <span class="list-card-title">${escapeHtml(pt.name_ko)} ${pt.name_hanja ? `<small style="color:var(--text-secondary)">${escapeHtml(pt.name_hanja)}</small>` : ""}</span>
            <span class="tag">${escapeHtml(pt.code)}</span>
          </div>
          <div class="list-card-desc">${escapeHtml(pt.tradition_name_ko)} · ${escapeHtml(pt.meridian_name_ko)} — ${escapeHtml(pt.summary)}</div>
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

  els.rxBanner.classList.remove("hidden");
  els.rxBanner.innerHTML = `
    <div class="rx-banner-top">
      <span class="rx-banner-title">배합 처방: ${escapeHtml(rx.name_ko)} (${rx.points.length}혈)</span>
      <button id="btn-rx-close" class="chip" type="button">닫기 ×</button>
    </div>
    ${rx.protocol ? `<div class="rx-banner-proto">${escapeHtml(rx.protocol)}</div>` : ""}
    <div class="rx-steps">
      ${rx.points
        .map((p, idx) => {
          const isAct = p.code === state.selectedCode ? "active" : "";
          return `<button class="rx-step-btn ${isAct}" data-rx-step="${escapeHtml(p.code)}" type="button">${idx + 1}. ${escapeHtml(p.name_ko.split(" (")[0])} (${escapeHtml(p.code)})</button>`;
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
  const safety = pt.safety || { risk_level: "low", side_effects: [], contraindications: [], precautions: [] };
  const riskLabel =
    safety.risk_level === "high"
      ? "고주의 · 금기 확인 필수"
      : safety.risk_level === "moderate"
      ? "중간 주의"
      : "일반 주의";
  const riskClass =
    safety.risk_level === "high"
      ? "tag-risk-high"
      : safety.risk_level === "moderate"
      ? "tag-risk-moderate"
      : "tag-emerald";
  const isFav = state.favorites.has(pt.code);

  const effectsHtml = (pt.effects || [])
    .map(
      (ef) => `
      <div class="effect-item">
        <div class="effect-head">
          <span>${escapeHtml(ef.symptom_name_ko)} <small style="color:var(--text-muted);font-weight:400">· ${escapeHtml(ef.category)}</small></span>
          <span class="stars" title="적응 핵심도 ${ef.relevance}/3">${"★".repeat(ef.relevance)}${"☆".repeat(3 - ef.relevance)}</span>
        </div>
        <div class="effect-desc">${escapeHtml(ef.efficacy_detail)}</div>
      </div>`
    )
    .join("");

  const contraHtml = safety.contraindications.length
    ? `<div class="safety-sub">금기 · 피해야 할 경우</div><ul class="safety-list">${safety.contraindications.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>`
    : "";
  const seHtml = safety.side_effects.length
    ? `<div class="safety-sub">조사된 부작용 · 이상 반응 위험</div><ul class="safety-list">${safety.side_effects.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>`
    : "";
  const preHtml = safety.precautions.length
    ? `<div class="safety-sub">안전 자극 주의사항</div><ul class="safety-list">${safety.precautions.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>`
    : "";

  const crossCorrs = (pt.correspondences || []).filter((c) => c.relation_type !== "near_acupoint");
  const nearCorrs = (pt.correspondences || []).filter((c) => c.relation_type === "near_acupoint");

  const corrHtml = crossCorrs.length
    ? `<div class="info-card">
        <h3>몸 · 손(수지침) · 발 · 귀 교차 상응 혈자리 <span>${crossCorrs.length}</span></h3>
        ${crossCorrs
          .map(
            (c) => `
            <button class="corr-btn" data-jump="${escapeHtml(c.related_code)}" type="button">
              <div>
                <strong>${escapeHtml(c.related_name_ko)}</strong>
                <small>${escapeHtml(c.related_code)} · ${escapeHtml(c.note || c.target_organ_or_area || "")}</small>
              </div>
              <span class="tag">${escapeHtml(c.related_tradition_code === "kht" ? "수지침" : c.related_tradition_code === "foot_reflexology" ? "발반사구" : c.related_tradition_code === "auricular" ? "이혈" : "전신경혈")} →</span>
            </button>`
          )
          .join("")}
      </div>`
    : "";

  const indicationsHtml = (pt.indications || []).length
    ? `<div class="info-card">
        <h3>세부 임상 적응증 (AcuKG 조사) <span>${pt.indications.length}</span></h3>
        <div class="chip-list">
          ${pt.indications
            .slice(0, 24)
            .map((ind) => {
              const label = ind.indication_ko ? `${ind.indication_ko} (${ind.indication_en})` : ind.indication_en;
              return `<span class="mini-pill">${escapeHtml(label)}</span>`;
            })
            .join("")}
        </div>
        ${
          (pt.actions || []).length
            ? `<div style="margin-top:10px"><span class="meta-label">한의학 치료 작용 (Action Target)</span><div class="chip-list">${pt.actions
                .slice(0, 12)
                .map((a) => `<span class="mini-pill">${escapeHtml(a.action_verb)} ${escapeHtml(a.target)}</span>`)
                .join("")}</div></div>`
            : ""
        }
      </div>`
    : "";

  const anatHtml = (pt.anatomical_relations || []).length
    ? `<div class="info-card">
        <h3>현대 해부학 위치 온톨로지 (UBERON / SNOMED-CT) <span>${pt.anatomical_relations.length}</span></h3>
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
        <h3>PubMed 의학 문헌 근거 <span>${pt.pubmed_evidence.length} 주제</span></h3>
        ${pt.pubmed_evidence
          .slice(0, 8)
          .map(
            (pm) => `
            <div class="pubmed-item">
              <div><strong>${escapeHtml(pm.mesh_term)}</strong> <small style="color:var(--text-muted)">(${pm.pmid_count}편)</small></div>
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
        <h3>이 혈자리가 포함된 배합 처방 <span>${pt.prescriptions.length}</span></h3>
        ${pt.prescriptions
          .map(
            (rx) => `
            <button class="corr-btn" data-rx="${escapeHtml(rx.code)}" type="button">
              <div><strong>${escapeHtml(rx.name_ko)}</strong><small>역할: ${escapeHtml(rx.role)}</small></div>
              <span class="tag tag-emerald">도판 표시</span>
            </button>`
          )
          .join("")}
      </div>`
    : "";

  const nearHtml = nearCorrs.length
    ? `<div class="info-card">
        <h3>인접 경혈 (해부학 근접)</h3>
        <div class="chip-list">
          ${nearCorrs
            .slice(0, 10)
            .map(
              (n) =>
                `<button class="sym-pill" data-jump="${escapeHtml(n.related_code)}" type="button">${escapeHtml(n.related_name_ko)} (${escapeHtml(n.related_code)})</button>`
            )
            .join("")}
        </div>
      </div>`
    : "";

  els.tabDetail.innerHTML = `
    <div class="point-hero">
      <div class="badge-row">
        <span class="tag">${escapeHtml(pt.code)}</span>
        <span class="tag tag-muted">${escapeHtml(pt.tradition_name_ko)}</span>
        <span class="tag tag-muted">${escapeHtml(pt.meridian_name_ko)}</span>
        ${pt.is_key_point ? '<span class="tag tag-gold">핵심 요혈</span>' : ""}
        <span class="tag ${riskClass}">${riskLabel}</span>
      </div>
      <h2 class="point-title">
        ${escapeHtml(pt.name_ko)}
        ${pt.name_hanja ? `<span class="point-hanja">${escapeHtml(pt.name_hanja)}</span>` : ""}
      </h2>
      <div class="point-en">${escapeHtml(pt.name_en || "")} · 부위: ${escapeHtml(pt.region_name_ko)}</div>
      <p class="point-summary">${escapeHtml(pt.summary)}</p>
      <div class="hero-actions">
        <button id="btn-toggle-fav" class="action-btn ${isFav ? "fav-active" : ""}" type="button">${isFav ? "★ 즐겨찾기 저장됨" : "☆ 즐겨찾기"}</button>
        <button id="btn-share-link" class="action-btn" type="button">링크 복사</button>
        <button id="btn-focus-zoom" class="action-btn" type="button">위치 확대</button>
      </div>
    </div>

    <div class="info-card">
      <h3>주요 효능 및 증상별 적응 <span>${(pt.effects || []).length}</span></h3>
      ${effectsHtml || '<div class="effect-desc">등록된 효능 정보가 없습니다.</div>'}
    </div>

    <div class="info-card safety-card risk-${safety.risk_level}">
      <h3>부작용 · 금기 · 안전 주의사항 <span>${riskLabel}</span></h3>
      ${contraHtml}
      ${seHtml}
      ${preHtml}
    </div>

    <div class="info-card">
      <h3>정확한 위치 · 취혈법 · 자극법</h3>
      <div class="meta-grid">
        <div><span class="meta-label">해부학적 위치</span>${escapeHtml(pt.anatomical_location)}</div>
        ${pt.location_method ? `<div><span class="meta-label">찾는 법 (취혈법)</span>${escapeHtml(pt.location_method)}</div>` : ""}
        ${pt.proportional_measure ? `<div><span class="meta-label">비례 치수 / 등분</span>${escapeHtml(pt.proportional_measure)}</div>` : ""}
        ${pt.stimulation_method ? `<div><span class="meta-label">권장 자극법</span>${escapeHtml(pt.stimulation_method)}</div>` : ""}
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
    if (state.favorites.has(pt.code)) {
      state.favorites.delete(pt.code);
      showToast(`${pt.name_ko.split(" (")[0]} 즐겨찾기 해제`);
    } else {
      state.favorites.add(pt.code);
      showToast(`${pt.name_ko.split(" (")[0]} 즐겨찾기에 저장됨`);
    }
    saveFavorites();
    renderPointDetail(pt);
  });

  els.tabDetail.querySelector("#btn-share-link").addEventListener("click", async () => {
    syncUrlHash();
    const url = window.location.href;
    try {
      await navigator.clipboard.writeText(url);
      showToast("현재 혈자리 링크가 복사되었습니다");
    } catch {
      showToast("주소창의 URL을 복사해 공유하세요");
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
    els.tabFavorites.innerHTML = `<div class="info-card"><div class="effect-desc">저장된 즐겨찾기가 없습니다. 혈자리 상세에서 <strong>☆ 즐겨찾기</strong>를 눌러 자주 보는 혈자리를 모아보세요.</div></div>`;
    return;
  }
  els.tabFavorites.innerHTML = `
    <button id="btn-highlight-favs" class="chip active" style="align-self:flex-start" type="button">도판에 즐겨찾기 모두 표시 (${favCodes.length})</button>
    ${favCodes
      .map((code) => {
        const pt = state.data.points[code];
        return `
        <button class="list-card" data-code="${escapeHtml(pt.code)}" type="button">
          <div class="list-card-head">
            <span class="list-card-title">★ ${escapeHtml(pt.name_ko)}</span>
            <span class="tag">${escapeHtml(pt.code)}</span>
          </div>
          <div class="list-card-desc">${escapeHtml(pt.tradition_name_ko)} · ${escapeHtml(pt.summary)}</div>
        </button>`;
      })
      .join("")}
  `;
  els.tabFavorites.querySelector("#btn-highlight-favs").addEventListener("click", () => {
    state.highlightedCodes = new Set(favCodes);
    els.btnClearHighlight.classList.remove("hidden");
    renderSvgLayer();
    showToast(`즐겨찾기 ${favCodes.length}혈을 도판에 표시했습니다`);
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
    els.tabSearch.innerHTML = `<div class="info-card"><div class="effect-desc">증상(예: 두통, 소화불량, 불면증), 혈자리명(합곡, A12, 용천), 영문 적응증(Migraine)을 검색해 보세요.</div></div>`;
    renderSvgLayer();
    if (state.selectedCode) renderOrganEffectMap(state.data.points[state.selectedCode]);
    return;
  }

  const matchedSymCodes = new Set();
  for (const sym of state.data.symptoms) {
    const hay = `${sym.name_ko} ${sym.name_en || ""} ${sym.category} ${(sym.keywords || []).join(" ")}`.toLowerCase();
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
    if ((pt.summary || "").toLowerCase().includes(q)) score += 35;

    for (const ef of pt.effects || []) {
      if (matchedSymCodes.has(ef.symptom_code) || ef.efficacy_detail.toLowerCase().includes(q)) {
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
    els.tabSearch.innerHTML = `<div class="info-card"><div class="effect-desc">"${escapeHtml(query)}"에 일치하는 혈자리를 찾지 못했습니다.</div></div>`;
  } else {
    els.tabSearch.innerHTML = top
      .map(
        ({ pt }) => `
        <button class="list-card" data-code="${escapeHtml(pt.code)}" type="button">
          <div class="list-card-head">
            <span class="list-card-title">${escapeHtml(pt.name_ko)} ${pt.name_hanja ? `<small style="color:var(--text-secondary)">${escapeHtml(pt.name_hanja)}</small>` : ""}</span>
            <span class="tag">${escapeHtml(pt.code)}</span>
          </div>
          <div class="list-card-desc">${escapeHtml(pt.tradition_name_ko)} · ${escapeHtml(pt.meridian_name_ko)} — ${escapeHtml(pt.summary)}</div>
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
  const list = state.data.prescriptions || [];
  els.rxCount.textContent = String(list.length);
  els.tabPrescriptions.innerHTML = list
    .map(
      (rx) => `
      <div class="list-card" data-rx="${escapeHtml(rx.code)}" role="button" tabindex="0">
        <div class="list-card-head">
          <span class="list-card-title">${escapeHtml(rx.name_ko)}</span>
          <span class="tag tag-emerald">${rx.points.length}혈</span>
        </div>
        <div class="list-card-desc" style="margin-bottom:8px">${escapeHtml(rx.description)}</div>
        <div class="chip-list">
          ${rx.points.map((p) => `<span class="mini-pill">${escapeHtml(p.name_ko.split(" (")[0])} (${escapeHtml(p.code)})</span>`).join("")}
        </div>
        ${rx.protocol ? `<div class="list-card-desc" style="margin-top:8px;color:#93c5fd">방법: ${escapeHtml(rx.protocol)}</div>` : ""}
        ${rx.cautions ? `<div class="list-card-desc" style="margin-top:4px;color:#fda4af">주의: ${escapeHtml(rx.cautions)}</div>` : ""}
      </div>`
    )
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

  // Global keyboard shortcuts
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

  loadFavorites();
  saveFavorites();

  const res = await fetch("data/atlas.json");
  if (!res.ok) throw new Error(`atlas.json load failed (${res.status})`);
  state.data = await res.json();

  const st = state.data.stats;
  els.headerStats.textContent = `총 ${(st.acupoints || 0).toLocaleString()}혈 · ${st.body_views || 0}개 실사 도판 · ${(st.acupoint_indications || 0).toLocaleString()} 임상적응증 · ${(st.anatomical_relations || 0).toLocaleString()} 해부학 관계 · ${(st.pubmed_evidence || 0).toLocaleString()} PubMed 근거`;

  els.quickSymptoms.innerHTML = QUICK_SYMPTOMS.map(
    (s) => `<button class="sym-pill" type="button" data-sym="${s}">${s}</button>`
  ).join("");
  els.quickSymptoms.querySelectorAll(".sym-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      els.searchInput.value = btn.dataset.sym;
      runSearch(btn.dataset.sym);
    });
  });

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

  // Mobile pane tabs
  document.querySelectorAll(".mobile-pane-btn").forEach((btn) => {
    btn.addEventListener("click", () => setMobilePane(btn.dataset.pane));
  });

  // Search & Panel Tabs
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

  // Deep-link restoration from URL hash (#view=...&point=...)
  const hashState = parseUrlHash();
  const initPoint = hashState.point && state.data.points[hashState.point] ? hashState.point : "CV12";
  const initView =
    hashState.view && getViewMeta(hashState.view)
      ? hashState.view
      : state.data.points[initPoint].coordinates[0].view_code;
  switchView(initView, initPoint, false);
}

init().catch((err) => {
  console.error(err);
  const el = $("header-stats");
  if (el) el.textContent = `데이터 로드 오류: ${err.message}`;
});
