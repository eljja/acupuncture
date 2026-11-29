# Acupuncture, KHT, Foot Reflexology & Auricular DB

고려수지침(**14기맥 345혈 전체**), 전신 경혈·지압(**WHO 표준 14경맥 361혈 + 경외기혈 49혈 전체**), 발바닥·발등 지압 반사구(**48구역 폴리곤**), 이혈·귀 지압(**43혈**)의 **위치·효능·임상 적응증·UBERON/SNOMED-CT 해부학 온톨로지·PubMed 문헌 근거·증상별 배합 처방**을 통합 구축한 SQLite 데이터베이스 및 Python 툴킷입니다.

## 데이터 출처 및 신뢰성

- **WHO 표준 361경혈 한글/한자/영문명**: Wikipedia `List of acupuncture points` + AcuKG 표준 코드 교차 검증
- **임상 적응증·치료 작용·해부학 온톨로지(UBERON/SNOMED-CT)·PubMed 근거**: [AcuKG](https://github.com/yimingli99/AcuKG-Knowledge-graph-for-medical-acupuncture) (Medical Acupuncture Knowledge Graph)
- **전신 3D 좌표 기반 투영**: [3d-acupoint-atlas](https://github.com/aicuc/3d-acupoint-atlas) (MIT License) + 14경맥 유주 보간
- **고려수지침 345혈·경외기혈 49혈·발반사구 48구역·이혈 43혈·배합 처방 28종**: 전통 수지침/경혈/반사요법 표준 체계 기반 구조화

## 디렉터리 구조

- `schema.sql` — 15개 정규화 테이블 + 제약조건 + 인덱스 스키마
- `sources/` — 재현 가능한 오픈소스 원본 데이터 캐시(AcuKG CSV, 3D Atlas, Wikipedia)
- `scripts/build_expanded_datasets.py` — 원본 데이터 파싱·정규화·한국어 분류 ETL 스크립트
- `data/` — 모듈화된 JSON 데이터셋
  - `taxonomy.json` — 4개 체계, 41개 해부학 부위 트리, 8개 2D 도판 및 랜드마크, 31개 경맥/기맥, 29개 증상 분류
  - `body_points_upper.json`, `body_points_lower.json`, `body_points_who_extended.json` — WHO 표준 361경혈 전체
  - `extra_points_who.json` — WHO 표준 경외기혈 49혈 전체
  - `kht_points.json`, `kht_points_extended.json` — 고려수지침 14기맥 345혈 전체
  - `foot_reflex_points.json`, `foot_reflex_points_extended.json` — 발바닥·발등 반사구 48구역(폴리곤 포함)
  - `auricular_points.json` — 이혈·귀 지압 43혈
  - `knowledge_graph.json` — AcuKG 임상 적응증·치료 작용·UBERON/SNOMED-CT 해부학 관계·PubMed 문헌 근거
  - `correspondences.json` — 몸 ↔ 손 ↔ 발 ↔ 귀 교차 상응 매핑 + 해부학 인접 경혈 그래프
  - `prescriptions.json` — 증상별 다중 혈자리 배합 처방 28종
- `src/acupuncture_db/` — 검증 빌더(`builder.py`), 조회 API(`query.py`), CLI(`cli.py`)
- `acupuncture.db` — 빌드 완료된 SQLite 데이터베이스
- `docs/LOCATION_MODEL.md` — 인체·손·발·귀 위치 DB화 3계층 모델 + 온톨로지 그래프 설계 문서

## 빠른 시작

```powershell
# 1. 오픈소스 원본에서 확장 JSON 재생성 (선택)
python scripts/build_expanded_datasets.py

# 2. JSON 데이터 검증 및 SQLite DB 빌드
$env:PYTHONPATH="src"; python -m acupuncture_db.cli build

# 3. 전체 통계 확인
$env:PYTHONPATH="src"; python -m acupuncture_db.cli stats

# 4. 증상(한국어·동의어) 검색
$env:PYTHONPATH="src"; python -m acupuncture_db.cli symptom 소화불량
$env:PYTHONPATH="src"; python -m acupuncture_db.cli symptom 두통 --tradition auricular

# 5. 세부 임상 적응증(영/한 AcuKG) 검색
$env:PYTHONPATH="src"; python -m acupuncture_db.cli indication Migraine

# 6. 해부학 랜드마크 / UBERON 코드로 주변 혈자리 역검색
$env:PYTHONPATH="src"; python -m acupuncture_db.cli anatomy UBERON_0000970

# 7. 증상별 혈자리 배합 처방 조회
$env:PYTHONPATH="src"; python -m acupuncture_db.cli prescriptions 불면

# 8. 특정 도판(손바닥/손등/발바닥/귀/인체) 시각화용 좌표 JSON 추출
$env:PYTHONPATH="src"; python -m acupuncture_db.cli view hand_palm
$env:PYTHONPATH="src"; python -m acupuncture_db.cli view foot_sole
$env:PYTHONPATH="src"; python -m acupuncture_db.cli view ear_lateral

# 9. 단일 혈자리 전체 상세 (효능·적응증·해부학·PubMed·교차상응·처방 포함)
$env:PYTHONPATH="src"; python -m acupuncture_db.cli point CV12

# 10. 전체 테스트 실행
python -m pytest -v
```

> **참고**: 본 DB의 효능 정보는 전통 수지침·경혈학·반사요법 및 공개 학술 지식그래프 참고 자료이며 의학적 진단이나 치료를 대체하지 않습니다. 임산부 금기 혈자리 등 `cautions` 필드를 반드시 확인하세요.
