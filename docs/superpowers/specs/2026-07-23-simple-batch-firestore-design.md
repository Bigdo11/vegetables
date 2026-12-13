# 농산물 가격 예측 배치 (단순화) 설계

- 날짜: 2026-07-23
- 상태: 승인됨 (구현 계획 대기)

## 배경

이전 세션에서 `batch/`(Cloud Run Job), `py/`(수집 스크립트), `docs/`, `tests/` 등 상당수 파일이
디스크에서 사라진 상태로 발견되었다(git엔 커밋 기록이 남아있었으나 워킹 디렉터리에는 없었음). 이번
세션에서 `.git`을 포함해 남은 빈 폴더들을 정리하고 저장소를 새로 초기화했다. 옛 `.git` 히스토리는
`vegetables-old-history.bundle`로 백업해두었다(로컬 백업, 저장소에는 포함하지 않음).

디스크에는 여전히 다음이 남아있다:
- `data/`: 수집 스크립트 7개(`kamis_collector.py`, `kamis_daily_collector.py`, `weather_collector.py`,
  `cpi_collector.py`, `production_collector.py`, `trade_collector.py`, `preprocessor.py`)
- `config/`: `config.yaml`(API 키 포함), `items.yaml`, `region_map.yaml`
- `saved_models/`: 24개 개별 품목 + `group_gourd`/`group_leafy` 그룹 모델, 품목/그룹당
  7종 모델(LightGBM, XGBoost, LSTM, GRU, TCN, Transformer, TiDE) x 3개 호라이즌(7/14/30일) = 589개 파일

이전 설계(`2026-07-22-veggie-price-app-design.md`, 현재 파일도 사라짐)는 Cloud Run Job + GCS 동기화 +
Docker 배포까지 포함해 복잡했다는 피드백에 따라, 이번 설계는 **로컬에서 스크립트 하나로 실행하는
단순한 버전**으로 범위를 좁힌다. Cloud Run/Docker/GCS 동기화는 다음 단계로 미룬다.

## 목표

기존에 학습된 모델(`saved_models/`)과 기존 예측 로직(백업에서 복원)을 재사용해서, 최신 데이터를
Firestore에 저장하고 품목별 현재가 + 7/14/30일 후 예측가를 확인할 수 있게 한다. Flutter 앱은
별도 설계/작업으로 분리한다(이 스펙의 범위 밖).

## 전체 흐름

```
[로컬 PC, 수동 실행: python predict/run_predict.py]

1. config/config.yaml 의 end_day/end_date 를 오늘 날짜로 갱신
2. 전체 기간 데이터 수집 (최초 실행이라 "어제치"가 아니라 2012~오늘 전체)
   - kamis_collector.py (소매), wholesale, weather_collector.py,
     cpi_collector.py, production_collector.py, trade_collector.py
3. preprocessor.py 실행 → data/processed/merged.parquet 생성
4. predictor.py: 품목별 7종 모델 앙상블 추론
   - 개별 모델 있으면 개별 모델, 없으면 config/item_groups.yaml 기준 그룹 모델로 대체
   - 그마저 없으면 predictions: null
5. firestore_writer.py: Firestore items/{item_code} 문서 upsert
```

## 폴더 구조 (변경분)

```
config/
  item_groups.yaml   # 백업에서 복원 (group_gourd/group_leafy 매핑)
predict/
  predictor.py         # 백업 batch/predictor.py 기반, MODELS_DIR 기본값을
                       # BASE_DIR/"models" -> BASE_DIR/"saved_models" 로 수정
  firestore_writer.py  # 백업 batch/firestore_writer.py 그대로
  run_predict.py       # 신규. Cloud Run 전용 코드(gcs_sync, render_config) 제외하고
                       # "config 날짜 갱신 -> 수집 -> 전처리 -> 예측 -> Firestore 쓰기"만 순서대로 실행
```

`batch/`, GCS 동기화, Docker, Cloud Scheduler는 이번 범위에서 제외한다(다음 단계).

## Firestore 데이터 모델 (기존과 동일)

```
items (collection)
└── {item_code} (doc, 예: "211")
    ├── item_name, category, unit
    ├── price_krw, change_pct, updated_at
    ├── history: [ {date, price}, ... ]        # 최근 90일
    └── predictions: { "7d": {price, change_pct}, "14d": {...}, "30d": {...} } | null
```

## Firebase 프로젝트

기존 프로젝트가 없으므로 새로 생성한다(Firestore 활성화). 로컬 스크립트에서 인증은
Application Default Credentials(`gcloud auth application-default login`) 사용을 기본으로 하고,
필요 시 서비스 계정 키 파일로 대체 가능하게 한다.

## 에러 처리

- 품목 하나의 모델 로드 실패/데이터 부족 → 해당 품목만 건너뛰고 계속 진행 (기존 `predictor.py` 로직 유지)
- 외부 API가 그날 응답 없으면 해당 소스만 스킵하고 나머지는 계속 진행
- Firestore 쓰기는 batch write (기존 `upsert_items` 로직 유지)

## 보안

`config/config.yaml`에 KAMIS/KOSIS/도매/기상청 API 키가 평문으로 들어있다. 로컬 전용 실행이므로
당장 Secret Manager로 옮기지는 않되, `.gitignore`에 `config/config.yaml`을 추가해 커밋되지 않게 한다
(`config/config.yaml.example`을 플레이스홀더로 별도 커밋).

## 테스트 계획

MVP 범위를 좁게 유지하기 위해 자동화 테스트는 최소화한다:
- `predictor.py`의 모델 해석(개별 모델 있음 / 그룹 대체 / 모델 없음) 3가지 케이스에 대한 단위 테스트만 작성
- 전체 파이프라인은 `run_predict.py` 1회 수동 실행으로 검증하고, Firestore 콘솔에서 문서 스키마와
  예측값이 실제 시세와 비슷한 범위인지 육안 확인

## 범위 밖 (다음 단계)

- Cloud Run Job, Docker, Cloud Scheduler를 통한 매일 자동 실행
- GCS를 통한 data/saved_models 동기화
- Flutter 앱 (별도 스펙)
- API 키 Secret Manager 이전
