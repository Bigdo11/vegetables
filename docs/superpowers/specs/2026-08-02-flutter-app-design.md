# 농산물 가격 예측 Flutter 앱 설계

- 날짜: 2026-08-02
- 상태: 승인됨 (구현 계획 대기)

## 배경

백엔드(`predict/run_predict.py`)가 로컬에서 데이터 수집 -> 전처리 -> 앙상블 예측(LightGBM/XGBoost) ->
Firestore 저장까지 정상 동작하는 상태다(`docs/superpowers/specs/2026-07-23-simple-batch-firestore-design.md`,
`docs/superpowers/plans/2026-07-23-simple-batch-firestore.md` 참고). Firestore `items` 컬렉션에
품목별 현재가/등락률/90일 히스토리/7·14·30일 예측이 실제로 채워지고 있으므로, 이제 이 데이터를
보여주는 Flutter 모바일 앱을 만든다.

## 목표

Firestore `items` 컬렉션을 읽어서 품목 목록과 상세(가격 추이 차트 + 예측)를 보여주는 Android 앱.
MVP 범위는 "현재가 + 예측 조회"로 한정한다. 알림/즐겨찾기/로그인/지역별 비교는 범위 밖.

## Firestore 데이터 모델 (기존 그대로, 변경 없음)

```
items (collection)
└── {item_code} (doc, 예: "211")
    ├── item_name: "배추"
    ├── category: "채소류" | "식량작물" | "과일류" | "기타"
    ├── unit: "1kg"
    ├── price_krw: 4111
    ├── change_pct: -2.4          // 전주 대비
    ├── updated_at: "2026-08-02"
    ├── history: [ {date, price}, ... ]   // 최근 90일
    └── predictions: {
          "7d":  {price, change_pct},
          "14d": {price, change_pct},
          "30d": {price, change_pct}
        } | null   // 모델 없는 품목은 null (마늘/생강 등)
```

## 아키텍처

앱은 자체 API 서버 없이 FlutterFire SDK로 Firestore를 직접 읽는다. 상태관리 패키지 없이
Flutter 기본 `StreamBuilder`를 쓴다 — 화면이 목록/상세 2개뿐이고 각각 스트림 하나만 구독하면
충분해서, Riverpod 등을 추가하는 건 이 규모에 과하다.

```
lib/
├── main.dart                         # Firebase.initializeApp() + MaterialApp
├── models/
│   └── item_price.dart               # Firestore 문서 <-> Dart 모델(fromFirestore)
├── services/
│   └── firestore_service.dart        # items 컬렉션 스트림 (Stream<List<ItemPrice>>)
├── screens/
│   ├── home_screen.dart              # 목록 + 카테고리 필터
│   └── detail_screen.dart            # 90일 차트 + 예측 카드 3개
└── widgets/
    ├── item_card.dart                # 목록의 개별 카드(이름, 현재가, 등락률)
    └── prediction_card.dart          # 예측 카드(가격, 변동률) — null이면 "예측 준비중" 배지
```

의존성: `firebase_core`, `cloud_firestore`, `fl_chart` (차트).

## 데이터 흐름

1. `home_screen`이 `firestore_service.watchItems()`(`items` 컬렉션 전체 스트림)를 `StreamBuilder`로
   구독 -> `ItemCard` 목록 렌더링. 상단 카테고리 필터(전체/식량작물/채소류/과일류/기타)는 로컬에서
   `List.where`로 필터링(별도 쿼리 없음).
2. 카드 탭 -> 이미 로드된 `ItemPrice` 객체(문서 전체, history/predictions 포함)를 그대로
   `detail_screen`에 전달 -> 재조회 없이 바로 렌더링.
3. `detail_screen`: `fl_chart` `LineChart`로 `history`(최근 90일) 라인차트, 그 아래 7/14/30일
   `PredictionCard` 3개.

## 에러 / 빈 상태 처리

- **Firestore 연결 실패**: `StreamBuilder`의 `snapshot.hasError`일 때 재시도 버튼이 있는 에러
  위젯 표시. Firestore SDK는 기본적으로 오프라인 캐시를 사용하므로, 캐시된 데이터가 있으면
  에러 이전에 마지막으로 받은 데이터가 먼저 표시된다(SDK 기본 동작, 별도 구현 불필요).
- **품목 자체가 비어있음**(배치가 아직 한 번도 안 돈 경우): "데이터가 아직 없습니다" 안내 문구.
- **`predictions == null`인 품목**: 크래시 없이 예측 카드 대신 "예측 준비중" 배지만 표시
  (`predict/firestore_writer.py`가 모델 없는 품목에 대해 실제로 `null`을 쓰고 있음, 확인됨 —
  마늘/생강/무/대파).
- **`history`가 비어있음**: 차트 대신 "히스토리 없음" 문구, 예측 카드는 정상 표시.

## Firebase 연동

- 기존 프로젝트 `veggie-price-predict` 재사용 (Firestore 이미 활성화됨)
- Android 앱을 `com.veggie.price_predict` 패키지명으로 신규 등록, `google-services.json`을
  `android/app/`에 배치
- 인증 없음(앱은 읽기 전용, Firestore 보안 규칙으로 `items` 컬렉션 공개 읽기만 허용 — 쓰기는
  배치 스크립트의 서비스 계정만 가능하도록 별도 규칙 필요, 구현 계획에서 다룸)

## 테스트 계획

MVP 범위를 좁게 유지하기 위해 자동화 테스트는 최소화한다:
- `models/item_price.dart`의 `fromFirestore` 파싱에 대한 단위 테스트(정상 케이스, `predictions
  == null` 케이스, `history` 빈 케이스)
- 에뮬레이터(Android)에서 수동으로 목록 -> 상세 골든 패스 확인, "예측 준비중" 배지가 실제로
  마늘/생강/무/대파에서 보이는지 확인

## 범위 밖 (다음 단계)

- 가격 알림/푸시 알림
- 즐겨찾기
- 지역별 도매시장 시세 비교
- 사용자 계정/로그인
- iOS 빌드(Android 우선, iOS는 나중에 필요 시)
