# 인체·손·발·귀 혈자리 위치 DB 모델 설계 (`LOCATION_MODEL`)

사람의 몸은 키·체형·손 크기·화면 해상도가 모두 다르고, **전신 경혈(361혈+경외기혈 49혈)**, **고려수지침(345혈)**, **발바닥 반사구(48구역 폴리곤)**, **이혈·귀 지압(43혈)**이 서로 다른 좌표 체계를 가집니다.
이 프로젝트는 향후 **인체 전면/후면·손바닥·손등·얼굴·발바닥·발등·귀 UI 시각화** 및 **의학 해부학 온톨로지 검색**까지 모두 지원하도록 **3계층(3-Layer) 위치 모델 + 해부학 지식그래프**로 DB를 설계했습니다.

---

## 1. 핵심 3계층 위치 모델 + 온톨로지 그래프

### Layer 1 — 계층적 해부학 부위 트리 (`body_regions`)
- `parent_code` 자기참조 트리로 41개 해부학 부위의 포함 관계를 표현합니다.
  - 예: `body → upper_limb → hand → hand_palm / finger_middle`
  - 예: `body → lower_limb → foot → foot_sole / foot_dorsum`
  - 예: `body → head_neck → ear → ear_helix / ear_concha / ear_lobe`
- SQLite 재귀 CTE(`WITH RECURSIVE`)로 `"hand"`, `"foot"`, `"ear"`, `"head_neck"` 단위 일괄 조회가 가능합니다.

### Layer 2 — 도판(View)별 정규화 2D/3D 좌표 & 폴리곤 (`body_views` + `point_coordinates`)
- **8개 표준 도판 (`body_views`)**:
  - `hand_palm` (손바닥), `hand_dorsum` (손등), `body_front` (인체 전면), `body_back` (인체 후면), `head_face` (두부·안면 확대), `foot_sole` (발바닥), `foot_dorsum` (발등·발목), `ear_lateral` (귀 측면)
- **해상도 독립 정규화 좌표 `(x, y)` + 3D `z`**:
  - 모든 2D 좌표는 `[0.0, 1.0]` 정규화 좌표이며, 3D 아틀라스(`3d-acupoint-atlas`) 기반 혈자리는 `z` 깊이 값까지 함께 보관합니다.
- **점(Point) + 면적 구역(Zone Polygon) 통합**:
  - 전신·수지침·이혈은 점 `(x, y)`로, 발바닥·발등 반사구(`FR-*`)는 중심점 `(x, y)`와 외곽 다각형 `zone_polygon_json`을 함께 저장합니다.
- **랜드마크 캘리브레이션 (`body_views.landmarks_json`)**:
  - 각 도판마다 손가락 끝·손목·배꼽·뒤꿈치·이륜 정점 등 앵커 랜드마크 좌표를 함께 보관해, 어떤 SVG/일러스트 이미지로 교체해도 기준점 정렬만으로 전체 혈자리 좌표가 자동 보정됩니다.

### Layer 3 — 전통 취혈법 · UBERON/SNOMED-CT 온톨로지 · 교차 상응 (`acupoints`, `anatomical_relations`, `point_correspondences`)
- **표준 의학 해부학 온톨로지 (`anatomical_relations`)**:
  - AcuKG의 `located_near`, `part_of`, `direction_of`, `distance_of` 2,700+ 관계를 **UBERON / SNOMED-CT 코드**와 함께 저장합니다.
  - 예: `UBERON_0000970`(눈/eye)을 조회하면 눈 주변 경혈(`BL1`, `ST1`, `GB1` 등)과 정확한 방향(`superior and medial to`)·거리(`0.1 B-cun`)가 즉시 반환됩니다.
- **몸 ↔ 손 ↔ 발 ↔ 귀 4원 교차 상응 (`point_correspondences`)**:
  - 예: `CV12`(복부 중완) ↔ `KHT-A12`(손바닥 위모혈) ↔ `FR-STOMACH`(발바닥 위 반사구) ↔ `EAR-STOMACH`(귀 위점)
  - 추가로 AcuKG의 `near_acupoint` 인접 경혈 그래프까지 함께 연결되어 있습니다.

---

## 2. 데이터베이스 ERD

```mermaid
erDiagram
    traditions ||--o{ meridians : defines
    traditions ||--o{ acupoints : classifies
    meridians ||--o{ acupoints : contains
    meridians ||--o{ meridians : corresponds_to
    body_regions ||--o{ body_regions : parent_of
    body_regions ||--o{ acupoints : locates
    acupoints ||--o{ point_coordinates : plotted_on
    body_views ||--o{ point_coordinates : displays
    acupoints ||--o{ acupoint_effects : relieves
    symptoms ||--o{ acupoint_effects : targeted_by
    acupoints ||--o{ point_correspondences : links
    acupoints ||--o{ acupoint_indications : treats_clinical
    acupoints ||--o{ acupoint_actions : tcm_action
    acupoints ||--o{ anatomical_relations : uberon_snomed
    acupoints ||--o{ pubmed_evidence : cited_in
    prescriptions ||--o{ prescription_points : includes
    acupoints ||--o{ prescription_points : member_of
```
