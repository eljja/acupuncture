"""Generate crawlable static SEO pages and expanded sitemap.xml from docs/data/atlas.json.

Generates:
  - docs/ko/index.html              (dedicated Korean landing hub with self-referencing canonical)
  - docs/symptoms/index.html        (index of all 29 symptom acupressure & KHT guides)
  - docs/symptoms/<code>.html       (29 symptom-specific guide pages)
  - docs/points/index.html          (index of all 851 points grouped by system)
  - docs/points/<code>.html         (851 individual acupoint detail pages with internal links & JSON-LD)
  - docs/sitemap.xml                (all 884 crawlable URLs)
"""

from __future__ import annotations

import html
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ATLAS_PATH = DOCS / "data" / "atlas.json"

BASE_URL = "https://eljja.github.io/acupuncture"
GSC_TOKEN = "tQU4ms4HtuSSnlNO14YJO8OMyy59mqlFixqXl3Lhlbw"
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")

TRAD_LABELS_KO = {
    "tcm_acupressure": "전신 경혈·지압 (WHO)",
    "kht": "고려수지침 (KHT)",
    "foot_reflexology": "발바닥 반사구",
    "auricular": "귀 이혈 (Auricular)",
}


def esc(s: Any) -> str:
    return html.escape(str(s or ""), quote=True)


def page_shell(
    *,
    lang: str,
    title: str,
    description: str,
    canonical: str,
    rel_prefix: str,
    body_html: str,
    json_ld: dict[str, Any] | list[dict[str, Any]],
    extra_head: str = "",
) -> str:
    ld_str = json.dumps(json_ld, ensure_ascii=False, separators=(",", ":"))
    return f"""<!DOCTYPE html>
<html lang="{esc(lang)}">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="google-site-verification" content="{GSC_TOKEN}" />
  <meta name="theme-color" content="#0b1220" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}" />
  <meta name="robots" content="index, follow" />
  <link rel="canonical" href="{esc(canonical)}" />
  <link rel="icon" type="image/svg+xml" href="{rel_prefix}favicon.svg" />
  <link rel="icon" type="image/png" sizes="48x48" href="{rel_prefix}favicon-48x48.png" />
  <link rel="icon" href="{rel_prefix}favicon.ico" sizes="any" />
  <link rel="apple-touch-icon" sizes="180x180" href="{rel_prefix}apple-touch-icon.png" />
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(canonical)}" />
  <meta property="og:image" content="{BASE_URL}/assets/body_organs.jpg" />
  {extra_head}
  <script type="application/ld+json">{ld_str}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;600;700&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="{rel_prefix}seo.css" />
</head>
<body>
  <header class="seo-header">
    <div class="seo-header-inner">
      <a class="seo-brand" href="{rel_prefix}ko/">경혈 · 수지침 · 지압 인체 아틀라스</a>
      <nav class="seo-nav" aria-label="주요 탐색">
        <a href="{rel_prefix}?lang=ko">실사 아틀라스 (한글)</a>
        <a href="{rel_prefix}?lang=en">Atlas (EN)</a>
        <a href="{rel_prefix}symptoms/">증상별 가이드</a>
        <a href="{rel_prefix}points/">전체 851혈 색인</a>
      </nav>
    </div>
  </header>
  <main class="seo-main">
    {body_html}
    <footer class="seo-footer">
      본 페이지는 WHO 표준 361경혈·고려수지침 345혈·족부 반사구·이혈 및 공개 학술 자료(AcuKG·PubMed) 기반 참고 가이드이며, 의학적 진단이나 전문 치료를 대체하지 않습니다.
      <div style="margin-top:6px">
        <a href="{rel_prefix}?lang=ko">인터랙티브 아틀라스(한글)</a> ·
        <a href="{rel_prefix}">Interactive Atlas (EN)</a> ·
        <a href="{rel_prefix}symptoms/">증상별 혈자리</a> ·
        <a href="{rel_prefix}points/">851혈 전체 목록</a>
      </div>
    </footer>
  </main>
</body>
</html>
"""


def build_ko_hub(atlas: dict[str, Any]) -> str:
    symptoms = atlas["symptoms"]
    points = atlas["points"]
    st = atlas["stats"]

    sym_cards = "".join(
        f"""<a class="link-card" href="../symptoms/{esc(s['code'])}.html">
          <div class="link-card-top">
            <span class="link-card-title">{esc(s['name_ko'])}</span>
            <span class="tag tag-muted">{esc(s['category'])}</span>
          </div>
          <div class="link-card-desc">{esc(s.get('name_en', ''))} · 관련 전신·수지침·발·이혈 보기 →</div>
        </a>"""
        for s in symptoms
    )

    by_trad: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for pt in points.values():
        if pt.get("is_key_point"):
            by_trad[pt["tradition_code"]].append(pt)

    key_sections = []
    for tcode in ("kht", "tcm_acupressure", "foot_reflexology", "auricular"):
        plist = sorted(by_trad[tcode], key=lambda p: p["code"])[:16]
        pills = "".join(
            f'<a class="pill" href="../points/{esc(p["code"])}.html">{esc(p["name_ko"].split(" (")[0])} ({esc(p["code"])})</a>'
            for p in plist
        )
        key_sections.append(
            f"""<div class="card">
              <h2>{esc(TRAD_LABELS_KO[tcode])} 대표 핵심 요혈</h2>
              <div class="pill-list">{pills}</div>
            </div>"""
        )

    body = f"""
    <section class="hero-card">
      <div class="badges">
        <span class="tag">총 {st['acupoints']}혈</span>
        <span class="tag tag-emerald">8개 실사 도판 + 오장육부 맵</span>
        <span class="tag tag-gold">PubMed {st['pubmed_evidence']} 주제</span>
      </div>
      <h1>경혈 · 고려수지침 · 지압 인터랙티브 인체 아틀라스</h1>
      <p class="hero-sub">WHO 표준 361경혈 · 경외기혈 49혈 · 고려수지침 14기맥 345혈 · 발바닥 반사구 48구역 · 귀 이혈 48혈</p>
      <p class="hero-summary">
        실사 인체·손바닥·손등·발바닥·얼굴·귀 도판에서 각 혈자리의 정확한 해부학 위치와 오장육부 효능 작용 부위, 부작용·금기사항, PubMed 학술 근거를 한눈에 탐색할 수 있습니다.
      </p>
      <div class="cta-row">
        <a class="cta-primary" href="../?lang=ko">인터랙티브 실사 아틀라스 바로 열기 (한국어) →</a>
        <a class="cta-secondary" href="../?lang=en">Open Interactive Atlas (English)</a>
        <a class="cta-secondary" href="../symptoms/">증상별 혈자리 가이드 (29종)</a>
        <a class="cta-secondary" href="../points/">전체 851혈 색인</a>
      </div>
    </section>

    <section class="card">
      <h2>고려수지침 남녀 위치 및 제1기본방 차이 가이드</h2>
      <p><strong>혈자리 해부학 위치 자체는 남녀가 동일합니다.</strong> 손 크기가 달라도 손목 가로주름(A1)~중지 첫째마디(A16) 비례 등분으로 취혈하기 때문입니다. 다만 고려수지침 임상에서는 하초 생식기 구조 차이에 따라 <strong>기본방 구성</strong>과 <strong>우선 시술 손(남좌여우)</strong>을 구분합니다.</p>
      <table class="meta-table">
        <tr><th>남성 제1기본방</th><td><a href="../points/KHT-A1.html">A1</a> · <a href="../points/KHT-A3.html">A3 (방광·전립선)</a> · <a href="../points/KHT-A8.html">A8 (배꼽)</a> · <a href="../points/KHT-A12.html">A12 (위장)</a> · <a href="../points/KHT-A16.html">A16 (심장)</a> — 한 손 우선 시 왼손</td></tr>
        <tr><th>여성 제1기본방</th><td><a href="../points/KHT-A1.html">A1</a> · <a href="../points/KHT-A5.html">A5</a> · <a href="../points/KHT-A6.html">A6 (자궁·하복부 보온)</a> · <a href="../points/KHT-A8.html">A8</a> · <a href="../points/KHT-A12.html">A12</a> · <a href="../points/KHT-A16.html">A16</a> — 한 손 우선 시 오른손 (양손 병행 권장)</td></tr>
      </table>
    </section>

    <section class="card">
      <h2>증상별 혈자리 · 수지침 · 지압 가이드 (29개 증상)</h2>
      <div class="grid-cards">{sym_cards}</div>
    </section>

    {''.join(key_sections)}
    """

    extra_head = f"""
  <link rel="alternate" hreflang="ko" href="{BASE_URL}/ko/" />
  <link rel="alternate" hreflang="en" href="{BASE_URL}/" />
  <link rel="alternate" hreflang="x-default" href="{BASE_URL}/" />"""

    json_ld = [
        {
            "@context": "https://schema.org",
            "@type": "MedicalWebPage",
            "name": "경혈 · 고려수지침 · 지압 인터랙티브 인체 아틀라스",
            "url": f"{BASE_URL}/ko/",
            "inLanguage": "ko",
            "description": "WHO 표준 361경혈, 고려수지침 345혈, 발바닥 반사구 48구역, 이혈 48혈의 위치·효능·오장육부·부작용·PubMed 근거 가이드",
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": "고려수지침 혈자리 위치는 남자와 여자가 같은가요?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": "혈자리의 해부학적 비례 위치(14기맥 345혈)는 남녀가 동일합니다. 다만 제1기본방에서 남성은 방광·전립선 중심의 A1·A3·A8·A12·A16을, 여성은 자궁·하복부 순환 중심의 A1·A5·A6·A8·A12·A16을 주로 활용합니다.",
                    },
                },
                {
                    "@type": "Question",
                    "name": "소화불량이나 급체 시 가장 대표적인 수지침·지압 혈자리는 어디인가요?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": "고려수지침에서는 손바닥 정중선의 A12(중완·위모혈)와 A8·A16·E45, 전신 지압에서는 중완(CV12)·족삼리(ST36)·내관(PC6)·합곡(LI4)이 대표적입니다.",
                    },
                },
            ],
        },
    ]

    return page_shell(
        lang="ko",
        title="경혈·고려수지침·지압 인체 아틀라스 — 851혈 위치·효능·부작용 가이드",
        description="WHO 표준 361경혈, 고려수지침 14기맥 345혈, 발바닥 반사구 48구역, 귀 이혈 48혈의 정확한 위치와 오장육부 효능·부작용·PubMed 근거를 제공하는 한국어 가이드.",
        canonical=f"{BASE_URL}/ko/",
        rel_prefix="../",
        body_html=body,
        json_ld=json_ld,
        extra_head=extra_head,
    )


def build_symptom_pages(atlas: dict[str, Any]) -> list[str]:
    sym_dir = DOCS / "symptoms"
    sym_dir.mkdir(parents=True, exist_ok=True)
    points = atlas["points"]
    prescriptions = atlas["prescriptions"]
    urls: list[str] = []

    index_cards = []
    for sym in atlas["symptoms"]:
        scode = sym["code"]
        matched: list[tuple[int, dict[str, Any], dict[str, Any]]] = []
        for pt in points.values():
            for ef in pt.get("effects", []):
                if ef["symptom_code"] == scode:
                    score = ef["relevance"] * 20 + (15 if pt.get("is_key_point") else 0)
                    matched.append((score, pt, ef))
                    break
        matched.sort(key=lambda x: (-x[0], x[1]["code"]))

        by_trad: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
        for _, pt, ef in matched:
            by_trad[pt["tradition_code"]].append((pt, ef))

        sections = []
        for tcode in ("kht", "tcm_acupressure", "foot_reflexology", "auricular"):
            items = by_trad.get(tcode, [])[:12]
            if not items:
                continue
            cards = []
            for pt, ef in items:
                view_code = pt["coordinates"][0]["view_code"] if pt.get("coordinates") else "body_front"
                cards.append(
                    f"""<a class="link-card" href="../points/{esc(pt['code'])}.html">
                      <div class="link-card-top">
                        <span class="link-card-title">{esc(pt['name_ko'])}</span>
                        <span class="tag">{esc(pt['code'])}</span>
                      </div>
                      <div class="link-card-desc">{esc(ef['efficacy_detail'])}</div>
                    </a>"""
                )
            sections.append(
                f"""<section class="card">
                  <h2>{esc(TRAD_LABELS_KO[tcode])} 추천 혈자리 ({len(by_trad[tcode])}혈 중 상위 {len(items)}혈)</h2>
                  <div class="grid-cards">{''.join(cards)}</div>
                </section>"""
            )

        rel_rx = [rx for rx in prescriptions if scode in rx.get("target_symptoms", [])]
        rx_html = ""
        if rel_rx:
            rx_cards = []
            for rx in rel_rx:
                step_pills = "".join(
                    f'<a class="pill" href="../points/{esc(p["code"])}.html">{i + 1}. {esc(p["name_ko"].split(" (")[0])} ({esc(p["code"])})</a>'
                    for i, p in enumerate(rx["points"])
                )
                rx_cards.append(
                    f"""<div class="card">
                      <h3>{esc(rx['name_ko'])} ({esc(rx.get('name_en', ''))})</h3>
                      <p>{esc(rx['description'])}</p>
                      <div class="pill-list">{step_pills}</div>
                      {f'<p style="color:#93c5fd;font-size:13.5px;margin-top:10px">자극 방법: {esc(rx["protocol"])}</p>' if rx.get("protocol") else ''}
                      {f'<p style="color:#fda4af;font-size:13px">주의사항: {esc(rx["cautions"])}</p>' if rx.get("cautions") else ''}
                    </div>"""
                )
            rx_html = f'<section class="card"><h2>{esc(sym["name_ko"])} 배합 처방 ({len(rel_rx)}종)</h2>{"".join(rx_cards)}</section>'

        top_code = matched[0][1]["code"] if matched else "CV12"
        top_view = matched[0][1]["coordinates"][0]["view_code"] if matched and matched[0][1].get("coordinates") else "body_front"
        body = f"""
        <div class="breadcrumb"><a href="../ko/">홈</a> › <a href="./">증상별 가이드</a> › {esc(sym['name_ko'])}</div>
        <section class="hero-card">
          <div class="badges">
            <span class="tag">{esc(sym['category'])}</span>
            <span class="tag tag-emerald">관련 혈자리 {len(matched)}개</span>
          </div>
          <h1>{esc(sym['name_ko'])} 지압 · 고려수지침 · 경혈 혈자리 가이드</h1>
          <p class="hero-sub">{esc(sym.get('name_en', ''))} — Acupressure, Koryo Hand Therapy (KHT), Foot Reflexology &amp; Auricular Points</p>
          <p class="hero-summary">
            {esc(sym['name_ko'])}({esc(sym.get('name_en', ''))}) 완화에 활용되는 고려수지침·전신 경혈·발바닥 반사구·이혈 총 {len(matched)}개 혈자리와 배합 처방을 정리했습니다. 각 혈자리를 클릭하면 정확한 위치·부작용·PubMed 근거를 확인할 수 있습니다.
          </p>
          <div class="cta-row">
            <a class="cta-primary" href="../?lang=ko#view={esc(top_view)}&amp;point={esc(top_code)}">실사 아틀라스에서 대표 혈자리 보기 →</a>
            <a class="cta-secondary" href="../?lang=en#view={esc(top_view)}&amp;point={esc(top_code)}">Open in English Atlas</a>
          </div>
        </section>
        {rx_html}
        {''.join(sections)}
        """

        canonical = f"{BASE_URL}/symptoms/{scode}.html"
        json_ld = {
            "@context": "https://schema.org",
            "@type": "MedicalWebPage",
            "name": f"{sym['name_ko']} 지압·수지침 혈자리 가이드 ({sym.get('name_en', '')})",
            "url": canonical,
            "inLanguage": ["ko", "en"],
            "description": f"{sym['name_ko']}({sym.get('name_en', '')}) 완화에 활용되는 고려수지침, WHO 경혈, 발바닥 반사구, 이혈 {len(matched)}개 혈자리 위치·효능·배합 처방 안내.",
        }
        (sym_dir / f"{scode}.html").write_text(
            page_shell(
                lang="ko",
                title=f"{sym['name_ko']} 지압·수지침 혈자리 위치 및 효능 | {sym.get('name_en', '')} Acupressure",
                description=f"{sym['name_ko']}({sym.get('name_en', '')})에 쓰이는 고려수지침·WHO 전신경혈·발반사구·이혈 {len(matched)}혈의 위치, 효능, 배합 처방 및 주의사항.",
                canonical=canonical,
                rel_prefix="../",
                body_html=body,
                json_ld=json_ld,
            ),
            encoding="utf-8",
        )
        urls.append(canonical)
        index_cards.append(
            f"""<a class="link-card" href="{esc(scode)}.html">
              <div class="link-card-top">
                <span class="link-card-title">{esc(sym['name_ko'])}</span>
                <span class="tag tag-emerald">{len(matched)}혈</span>
              </div>
              <div class="link-card-desc">{esc(sym['category'])} · {esc(sym.get('name_en', ''))}</div>
            </a>"""
        )

    idx_body = f"""
    <div class="breadcrumb"><a href="../ko/">홈</a> › 증상별 가이드</div>
    <section class="hero-card">
      <h1>증상별 지압 · 고려수지침 · 경혈 가이드 (29개 증상)</h1>
      <p class="hero-sub">Acupressure &amp; Koryo Hand Therapy Guides by Symptom</p>
      <div class="cta-row">
        <a class="cta-primary" href="../?lang=ko">인터랙티브 아틀라스 열기 →</a>
      </div>
    </section>
    <div class="grid-cards">{''.join(index_cards)}</div>
    """
    (sym_dir / "index.html").write_text(
        page_shell(
            lang="ko",
            title="증상별 지압·수지침·경혈 혈자리 가이드 (29종) | Symptom Acupressure Guides",
            description="두통, 소화불량, 불면증, 어깨결림, 요통, 생리통, 비염 등 29개 주요 증상별 고려수지침·전신경혈·발바닥 반사구·이혈 혈자리 총정리.",
            canonical=f"{BASE_URL}/symptoms/",
            rel_prefix="../",
            body_html=idx_body,
            json_ld={"@context": "https://schema.org", "@type": "CollectionPage", "name": "증상별 혈자리 가이드", "url": f"{BASE_URL}/symptoms/"},
        ),
        encoding="utf-8",
    )
    return urls


def build_point_pages(atlas: dict[str, Any]) -> list[tuple[str, bool]]:
    pts_dir = DOCS / "points"
    pts_dir.mkdir(parents=True, exist_ok=True)
    points = atlas["points"]
    urls: list[tuple[str, bool]] = []

    by_trad: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for code, pt in sorted(points.items()):
        by_trad[pt["tradition_code"]].append(pt)
        view_code = pt["coordinates"][0]["view_code"] if pt.get("coordinates") else "body_front"
        hanja = f" ({pt['name_hanja']})" if pt.get("name_hanja") else ""
        safety = pt.get("safety", {})
        risk = safety.get("risk_level", "low")
        risk_badge = (
            '<span class="tag tag-rose">고주의 · 금기 확인 필수</span>'
            if risk == "high"
            else '<span class="tag tag-gold">중간 주의</span>'
            if risk == "moderate"
            else '<span class="tag tag-emerald">일반 주의</span>'
        )

        organ_pills = "".join(
            f'<span class="pill">{esc(o["organ_name_ko"])} ({esc(o.get("organ_name_en", ""))})</span>'
            for o in pt.get("target_organs", [])
        )

        eff_items = "".join(
            f"""<li><a href="../symptoms/{esc(ef['symptom_code'])}.html"><strong>{esc(ef['symptom_name_ko'])}</strong> ({esc(ef.get('symptom_name_en', ''))})</a> — {esc(ef['efficacy_detail'])}</li>"""
            for ef in pt.get("effects", [])
        )

        def ul_block(heading: str, items: list[str]) -> str:
            if not items:
                return ""
            lis = "".join(f"<li>{esc(x)}</li>" for x in items)
            return f"<h3>{esc(heading)}</h3><ul>{lis}</ul>"

        safety_html = (
            ul_block("금기 · 피해야 할 경우 (Contraindications)", safety.get("contraindications", []))
            + ul_block("조사된 부작용 및 위험 (Side Effects)", safety.get("side_effects", []))
            + ul_block("안전 자극 주의사항 (Precautions)", safety.get("precautions", []))
        )

        corrs = pt.get("correspondences", [])
        corr_html = ""
        if corrs:
            corr_pills = "".join(
                f'<a class="pill" href="{esc(c["related_code"])}.html">{esc(c["related_name_ko"])} ({esc(c["related_code"])})</a>'
                for c in corrs[:18]
            )
            corr_html = f'<section class="card"><h2>교차 상응 및 인접 혈자리 ({len(corrs)})</h2><div class="pill-list">{corr_pills}</div></section>'

        inds = pt.get("indications", [])
        ind_html = ""
        if inds:
            ind_pills = "".join(
                f'<span class="pill">{esc(i["indication_ko"] + " (" + i["indication_en"] + ")" if i.get("indication_ko") else i["indication_en"])}</span>'
                for i in inds[:24]
            )
            ind_html = f'<section class="card"><h2>세부 임상 적응증 (AcuKG · {len(inds)}건)</h2><div class="pill-list">{ind_pills}</div></section>'

        anats = pt.get("anatomical_relations", [])
        anat_html = ""
        if anats:
            anat_pills = "".join(
                f'<span class="pill">{esc(a["relation_detail"])} <strong>{esc(a["anatomy_name"])}</strong>{esc(" · " + a["uberon_code"] if a.get("uberon_code") else "")}</span>'
                for a in anats[:14]
            )
            anat_html = f'<section class="card"><h2>현대 해부학 위치 온톨로지 (UBERON / SNOMED-CT)</h2><div class="pill-list">{anat_pills}</div></section>'

        pms = pt.get("pubmed_evidence", [])
        pm_html = ""
        if pms:
            pm_rows = []
            for pm in pms[:8]:
                links = " ".join(
                    f'<a class="pill" href="https://pubmed.ncbi.nlm.nih.gov/{esc(pid)}/" target="_blank" rel="noopener noreferrer">PMID {esc(pid)} ↗</a>'
                    for pid in pm.get("pmids", [])[:5]
                )
                pm_rows.append(f'<div style="margin-bottom:10px"><strong>{esc(pm["mesh_term"])}</strong> ({pm["pmid_count"]}편)<div class="pill-list" style="margin-top:4px">{links}</div></div>')
            pm_html = f'<section class="card"><h2>PubMed 의학 문헌 근거 ({len(pms)} 주제)</h2>{"".join(pm_rows)}</section>'

        body = f"""
        <div class="breadcrumb"><a href="../ko/">홈</a> › <a href="./">전체 851혈</a> › {esc(pt['name_ko'])} ({esc(code)})</div>
        <section class="hero-card">
          <div class="badges">
            <span class="tag">{esc(code)}</span>
            <span class="tag tag-muted">{esc(pt['tradition_name_ko'])}</span>
            <span class="tag tag-muted">{esc(pt['meridian_name_ko'])}</span>
            {'<span class="tag tag-gold">핵심 요혈</span>' if pt.get('is_key_point') else ''}
            {risk_badge}
          </div>
          <h1>{esc(pt['name_ko'])}{esc(hanja)} — 위치 · 효능 · 부작용</h1>
          <p class="hero-sub">{esc(pt.get('name_en', ''))} · {esc(pt.get('tradition_name_en', ''))} · {esc(pt.get('meridian_name_en', ''))} · 부위: {esc(pt['region_name_ko'])} ({esc(pt.get('region_name_en', ''))})</p>
          <p class="hero-summary">{esc(pt['summary'])}</p>
          <p class="hero-sub" style="margin-top:-8px">{esc(pt.get('summary_en', ''))}</p>
          <div class="cta-row">
            <a class="cta-primary" href="../?lang=ko#view={esc(view_code)}&amp;point={esc(code)}">실사 도판에서 {esc(code)} 위치 확대 보기 (한국어) →</a>
            <a class="cta-secondary" href="../?lang=en#view={esc(view_code)}&amp;point={esc(code)}">View {esc(code)} on Interactive Atlas (EN)</a>
          </div>
        </section>

        <div class="grid-2">
          <section class="card">
            <h2>정확한 위치 · 취혈법 · 자극법</h2>
            <table class="meta-table">
              <tr><th>해부학적 위치</th><td>{esc(pt['anatomical_location'])}<br/><small style="color:var(--muted)">{esc(pt.get('anatomical_location_en', ''))}</small></td></tr>
              {f"<tr><th>찾는 법 (취혈법)</th><td>{esc(pt['location_method'])}</td></tr>" if pt.get("location_method") else ""}
              {f"<tr><th>비례 치수 / 등분</th><td>{esc(pt['proportional_measure'])}</td></tr>" if pt.get("proportional_measure") else ""}
              <tr><th>권장 자극법</th><td>{esc(pt.get('stimulation_method', ''))}<br/><small style="color:var(--muted)">{esc(pt.get('stimulation_method_en', ''))}</small></td></tr>
            </table>
          </section>

          <section class="card">
            <h2>효능 작용 부위 (오장육부)</h2>
            <div class="pill-list" style="margin-bottom:14px">{organ_pills}</div>
            <h2>주요 효능 및 증상별 적응</h2>
            <ul>{eff_items or '<li>등록된 증상 매핑 정보가 없습니다.</li>'}</ul>
          </section>
        </div>

        <section class="card {'safety-high' if risk == 'high' else ''}">
          <h2>부작용 · 금기 · 안전 주의사항</h2>
          {safety_html}
        </section>

        {corr_html}
        {ind_html}
        {anat_html}
        {pm_html}
        """

        canonical = f"{BASE_URL}/points/{code}.html"
        json_ld = [
            {
                "@context": "https://schema.org",
                "@type": "MedicalWebPage",
                "name": f"{pt['name_ko']} ({code}) 위치·효능·부작용 | {pt.get('name_en', code)}",
                "url": canonical,
                "inLanguage": ["ko", "en"],
                "description": f"{pt['name_ko']}({code}, {pt.get('name_en', '')}): {pt['summary']} 위치: {pt['anatomical_location']}",
            },
            {
                "@context": "https://schema.org",
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{BASE_URL}/ko/"},
                    {"@type": "ListItem", "position": 2, "name": "전체 851혈", "item": f"{BASE_URL}/points/"},
                    {"@type": "ListItem", "position": 3, "name": f"{pt['name_ko']} ({code})", "item": canonical},
                ],
            },
        ]

        (pts_dir / f"{code}.html").write_text(
            page_shell(
                lang="ko",
                title=f"{pt['name_ko']} ({code}) 위치·효능·부작용 | {pt.get('name_en', code)} Acupoint",
                description=f"{pt['name_ko']}{hanja}({code}) 정확한 해부학 위치({pt['anatomical_location']}), 주요 효능({pt['summary']}), 부작용·금기 및 PubMed 근거.",
                canonical=canonical,
                rel_prefix="../",
                body_html=body,
                json_ld=json_ld,
            ),
            encoding="utf-8",
        )
        urls.append((canonical, bool(pt.get("is_key_point"))))

    # Build docs/points/index.html grouped by tradition
    sections = []
    for tcode in ("kht", "tcm_acupressure", "foot_reflexology", "auricular"):
        plist = sorted(by_trad[tcode], key=lambda p: p["code"])
        pills = "".join(
            f'<a class="pill" href="{esc(p["code"])}.html">{esc(p["code"])} · {esc(p["name_ko"].split(" (")[0])}</a>'
            for p in plist
        )
        sections.append(
            f"""<section class="card">
              <h2>{esc(TRAD_LABELS_KO[tcode])} ({len(plist)}혈)</h2>
              <div class="pill-list">{pills}</div>
            </section>"""
        )

    idx_body = f"""
    <div class="breadcrumb"><a href="../ko/">홈</a> › 전체 851혈 색인</div>
    <section class="hero-card">
      <h1>전체 851혈 색인 — 고려수지침 345혈 · WHO 361경혈 · 경외기혈 · 발반사구 · 이혈</h1>
      <p class="hero-sub">Complete Index of 851 Acupoints &amp; Reflexology Zones (KHT, WHO Standard, Foot, Auricular)</p>
      <div class="cta-row">
        <a class="cta-primary" href="../?lang=ko">인터랙티브 실사 아틀라스 열기 →</a>
        <a class="cta-secondary" href="../symptoms/">증상별 가이드 (29종)</a>
      </div>
    </section>
    {''.join(sections)}
    """
    (pts_dir / "index.html").write_text(
        page_shell(
            lang="ko",
            title="전체 851혈 색인 — 고려수지침 345혈·WHO 361경혈·발반사구·이혈 | Complete Acupoint Index",
            description="고려수지침 14기맥 345혈, WHO 표준 361경혈, 경외기혈 49혈, 발바닥 반사구 48구역, 이혈 48혈 전체 목록 및 개별 위치·효능·부작용 상세 페이지.",
            canonical=f"{BASE_URL}/points/",
            rel_prefix="../",
            body_html=idx_body,
            json_ld={"@context": "https://schema.org", "@type": "CollectionPage", "name": "전체 851혈 색인", "url": f"{BASE_URL}/points/"},
        ),
        encoding="utf-8",
    )
    return urls


def write_sitemap(symptom_urls: list[str], point_urls: list[tuple[str, bool]]) -> int:
    entries: list[str] = [
        f"""  <url>
    <loc>{BASE_URL}/</loc>
    <xhtml:link rel="alternate" hreflang="en" href="{BASE_URL}/" />
    <xhtml:link rel="alternate" hreflang="ko" href="{BASE_URL}/ko/" />
    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE_URL}/" />
    <lastmod>{TODAY}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>""",
        f"""  <url>
    <loc>{BASE_URL}/ko/</loc>
    <xhtml:link rel="alternate" hreflang="ko" href="{BASE_URL}/ko/" />
    <xhtml:link rel="alternate" hreflang="en" href="{BASE_URL}/" />
    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE_URL}/" />
    <lastmod>{TODAY}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>""",
        f"""  <url>
    <loc>{BASE_URL}/symptoms/</loc>
    <lastmod>{TODAY}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.9</priority>
  </url>""",
        f"""  <url>
    <loc>{BASE_URL}/points/</loc>
    <lastmod>{TODAY}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.9</priority>
  </url>""",
    ]

    for u in symptom_urls:
        entries.append(
            f"""  <url>
    <loc>{esc(u)}</loc>
    <lastmod>{TODAY}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.85</priority>
  </url>"""
        )

    for u, is_key in point_urls:
        entries.append(
            f"""  <url>
    <loc>{esc(u)}</loc>
    <lastmod>{TODAY}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>{'0.8' if is_key else '0.65'}</priority>
  </url>"""
        )

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )
    (DOCS / "sitemap.xml").write_text(xml, encoding="utf-8")
    return len(entries)


def main() -> None:
    atlas = json.loads(ATLAS_PATH.read_text(encoding="utf-8"))
    ko_dir = DOCS / "ko"
    ko_dir.mkdir(parents=True, exist_ok=True)
    (ko_dir / "index.html").write_text(build_ko_hub(atlas), encoding="utf-8")

    sym_urls = build_symptom_pages(atlas)
    pt_urls = build_point_pages(atlas)
    total_urls = write_sitemap(sym_urls, pt_urls)
    print(
        json.dumps(
            {
                "ko_hub": "docs/ko/index.html",
                "symptom_pages": len(sym_urls),
                "point_pages": len(pt_urls),
                "sitemap_total_urls": total_urls,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
