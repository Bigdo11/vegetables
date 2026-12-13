# Flutter 앱 (Firestore 예측값 조회) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Firestore `items` 컬렉션을 읽어서 품목 목록(카테고리 필터)과 상세(90일 가격 차트 + 7/14/30일
예측 카드)를 보여주는 Android Flutter 앱을 만든다.

**Architecture:** 상태관리 패키지 없이 `StreamBuilder`로 Firestore를 직접 구독한다. 화면은
목록(`HomeScreen`)과 상세(`DetailScreen`) 2개뿐이고, 상세 화면은 목록에서 이미 받아온 문서 객체를
그대로 전달받아 재조회하지 않는다.

**Tech Stack:** Flutter 3.38.5 / Dart 3.10.4, `firebase_core`, `cloud_firestore`, `fl_chart`, Android
전용(MVP, iOS는 범위 밖)

## Global Constraints

- 스펙 문서: `docs/superpowers/specs/2026-08-02-flutter-app-design.md`
- Firestore 문서 스키마는 `predict/firestore_writer.py`가 실제로 쓰고 있는 필드명 그대로 사용한다:
  `item_name`, `category`, `unit`, `price_krw`, `change_pct`, `updated_at`, `history`(`date`,`price`),
  `predictions`(키 `"7d"`/`"14d"`/`"30d"`, 값 `price`/`change_pct`, 문서 자체가 `null`일 수 있음)
- 상태관리 패키지(Riverpod 등) 추가하지 않는다 — `StreamBuilder`만 사용
- Firebase 프로젝트는 기존 `veggie-price-predict`를 재사용한다(새로 만들지 않음)
- 알림/즐겨찾기/로그인/지역별 비교/iOS 빌드는 범위 밖

---

## Task 1: Flutter 프로젝트 스캐폴딩 + Firebase 연동 (완료됨)

이 작업은 계획 수립 중 검증을 위해 이미 실행하고 커밋했다(커밋: "feat: scaffold Flutter Android
app with Firebase wiring"). 재실행할 필요 없음 — 아래는 실제로 한 작업의 기록이다.

**Files:**
- Created: `app/` 전체(Flutter 프로젝트, `flutter create --org com.veggie --project-name
  price_predict --platforms=android app`)
- Modified: `app/android/settings.gradle.kts` — `plugins {}` 블록에
  `id("com.google.gms.google-services") version "4.4.2" apply false` 추가
- Modified: `app/android/app/build.gradle.kts` — `plugins {}` 블록에
  `id("com.google.gms.google-services")` 추가
- Created: `app/android/app/google-services.json` (Firebase MCP `firebase_get_sdk_config`
  android로 받은 내용 그대로)
- Created: `firebase.json`, `firestore.rules`, `firestore.indexes.json`, `.firebaserc`
  (repo 루트, `firebase_init`/`firebase_deploy` MCP 도구로 생성 및 배포)

**firestore.rules 내용** (배포 완료, `items` 공개 읽기 / 클라이언트 쓰기 금지):
```
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /items/{itemCode} {
      allow read: if true;
      allow write: if false;
    }
  }
}
```

**의존성** (`cd app && flutter pub add firebase_core cloud_firestore fl_chart`로 추가됨):
`firebase_core ^4.12.1`, `cloud_firestore ^6.7.1`, `fl_chart ^1.2.0` (pubspec.yaml/pubspec.lock에 반영됨)

**검증**: `flutter build apk --debug`로 실제 디버그 APK 빌드 성공 확인함(`Firebase.initializeApp()`
포함). 현재 `app/lib/main.dart`는 이 검증용 임시 코드(Firebase 초기화 확인용 "Firebase OK" 텍스트만
표시)이고, Task 6에서 실제 `HomeScreen` 연결로 교체한다.

**Interfaces:**
- Produces: `app/` Flutter 프로젝트(패키지명 `price_predict`, Dart import는
  `package:price_predict/...`), Firebase 연동 완료 상태, Firestore 공개 읽기 규칙 배포 완료.
  이후 모든 태스크는 `app/` 안에서 작업한다.

- [x] (완료 — 기록용, 재실행 불필요)

---

## Task 2: 데이터 모델 (`item_price.dart`)

Firestore 문서를 파싱하는 순수 Dart 모델. Firebase 없이(진짜 Map 데이터로) 단위 테스트 가능하다.

**Files:**
- Create: `app/lib/models/item_price.dart`
- Test: `app/test/models/item_price_test.dart`

**Interfaces:**
- Produces: `class HistoryPoint { final String date; final double price; }`
- Produces: `class PredictionValue { final double price; final double changePct; }`
- Produces: `class ItemPrice { final String itemCode, itemName, category, unit, updatedAt; final
  double priceKrw, changePct; final List<HistoryPoint> history; final Map<String,
  PredictionValue>? predictions; }`
- Produces: `ItemPrice.fromMap(String itemCode, Map<String, dynamic> map)` 팩토리 생성자 —
  Task 3(`firestore_service.dart`)이 이 생성자를 그대로 호출한다.

- [ ] **Step 1: 실패하는 테스트 작성**

`app/test/models/item_price_test.dart`:

```dart
import 'package:flutter_test/flutter_test.dart';
import 'package:price_predict/models/item_price.dart';

void main() {
  group('ItemPrice.fromMap', () {
    test('parses a full document with predictions and history', () {
      final map = {
        'item_name': '배추',
        'category': '채소류',
        'unit': '1kg',
        'price_krw': 4111,
        'change_pct': -2.4,
        'updated_at': '2026-08-02',
        'history': [
          {'date': '2026-08-01', 'price': 4100},
          {'date': '2026-08-02', 'price': 4111},
        ],
        'predictions': {
          '7d': {'price': 4709, 'change_pct': 14.5},
          '14d': {'price': 5492, 'change_pct': 33.6},
          '30d': {'price': 5994, 'change_pct': 45.8},
        },
      };

      final item = ItemPrice.fromMap('211', map);

      expect(item.itemCode, '211');
      expect(item.itemName, '배추');
      expect(item.category, '채소류');
      expect(item.priceKrw, 4111.0);
      expect(item.history.length, 2);
      expect(item.history[1].price, 4111.0);
      expect(item.predictions, isNotNull);
      expect(item.predictions!['7d']!.price, 4709.0);
      expect(item.predictions!['7d']!.changePct, 14.5);
    });

    test('predictions is null when the document has no models', () {
      final map = {
        'item_name': '마늘',
        'category': '채소류',
        'unit': '1kg',
        'price_krw': 3442,
        'change_pct': 0.0,
        'updated_at': '2026-08-02',
        'history': <Map<String, dynamic>>[],
        'predictions': null,
      };

      final item = ItemPrice.fromMap('232', map);

      expect(item.predictions, isNull);
      expect(item.history, isEmpty);
    });
  });
}
```

- [ ] **Step 2: 테스트 실행해서 실패 확인**

Run (`app/` 디렉터리에서): `flutter test test/models/item_price_test.dart`
Expected: FAIL — `package:price_predict/models/item_price.dart` 파일이 없어 컴파일 에러

- [ ] **Step 3: `app/lib/models/item_price.dart` 작성**

```dart
class HistoryPoint {
  final String date;
  final double price;

  const HistoryPoint({required this.date, required this.price});

  factory HistoryPoint.fromMap(Map<String, dynamic> map) {
    return HistoryPoint(
      date: map['date'] as String,
      price: (map['price'] as num).toDouble(),
    );
  }
}

class PredictionValue {
  final double price;
  final double changePct;

  const PredictionValue({required this.price, required this.changePct});

  factory PredictionValue.fromMap(Map<String, dynamic> map) {
    return PredictionValue(
      price: (map['price'] as num).toDouble(),
      changePct: (map['change_pct'] as num).toDouble(),
    );
  }
}

class ItemPrice {
  final String itemCode;
  final String itemName;
  final String category;
  final String unit;
  final double priceKrw;
  final double changePct;
  final String updatedAt;
  final List<HistoryPoint> history;
  final Map<String, PredictionValue>? predictions;

  const ItemPrice({
    required this.itemCode,
    required this.itemName,
    required this.category,
    required this.unit,
    required this.priceKrw,
    required this.changePct,
    required this.updatedAt,
    required this.history,
    required this.predictions,
  });

  factory ItemPrice.fromMap(String itemCode, Map<String, dynamic> map) {
    final rawHistory = (map['history'] as List<dynamic>?) ?? [];
    final history = rawHistory
        .map((e) => HistoryPoint.fromMap(e as Map<String, dynamic>))
        .toList();

    final rawPredictions = map['predictions'] as Map<String, dynamic>?;
    final predictions = rawPredictions == null
        ? null
        : rawPredictions.map(
            (key, value) => MapEntry(
              key,
              PredictionValue.fromMap(value as Map<String, dynamic>),
            ),
          );

    return ItemPrice(
      itemCode: itemCode,
      itemName: map['item_name'] as String,
      category: map['category'] as String,
      unit: map['unit'] as String,
      priceKrw: (map['price_krw'] as num).toDouble(),
      changePct: (map['change_pct'] as num).toDouble(),
      updatedAt: map['updated_at'] as String,
      history: history,
      predictions: predictions,
    );
  }
}
```

- [ ] **Step 4: 테스트 실행해서 통과 확인**

Run: `flutter test test/models/item_price_test.dart`
Expected: PASS (2 tests)

- [ ] **Step 5: 커밋**

```bash
git add app/lib/models/item_price.dart app/test/models/item_price_test.dart
git commit -m "feat: add ItemPrice model parsing Firestore documents"
```

---

## Task 3: Firestore 서비스 (`firestore_service.dart`)

Firestore `items` 컬렉션을 `Stream<List<ItemPrice>>`로 감싸는 얇은 래퍼. Firestore 접속이 필요해
자동 테스트 대상에서 제외하고(스펙의 테스트 계획과 동일한 범위), Task 6에서 에뮬레이터로 수동 확인한다.

**Files:**
- Create: `app/lib/services/firestore_service.dart`

**Interfaces:**
- Consumes: `ItemPrice.fromMap(String, Map<String, dynamic>)` (Task 2)
- Produces: `class FirestoreService { FirestoreService({FirebaseFirestore? firestore});
  Stream<List<ItemPrice>> watchItems(); }` — Task 4(`main.dart`)가 `FirestoreService().watchItems()`를
  `HomeScreen`의 `itemsStream`으로 전달한다.

- [ ] **Step 1: `app/lib/services/firestore_service.dart` 작성**

```dart
import 'package:cloud_firestore/cloud_firestore.dart';

import '../models/item_price.dart';

class FirestoreService {
  final FirebaseFirestore _db;

  FirestoreService({FirebaseFirestore? firestore})
      : _db = firestore ?? FirebaseFirestore.instance;

  Stream<List<ItemPrice>> watchItems() {
    return _db.collection('items').snapshots().map((snapshot) {
      return snapshot.docs
          .map((doc) => ItemPrice.fromMap(doc.id, doc.data()))
          .toList();
    });
  }
}
```

- [ ] **Step 2: 정적 분석으로 컴파일 확인 (Firestore 접속 없이)**

Run: `flutter analyze lib/services/firestore_service.dart`
Expected: `No issues found!`

- [ ] **Step 3: 커밋**

```bash
git add app/lib/services/firestore_service.dart
git commit -m "feat: add FirestoreService streaming the items collection"
```

---

## Task 4: 홈 화면 (목록 + 카테고리 필터)

**Files:**
- Create: `app/lib/widgets/item_card.dart`
- Create: `app/lib/screens/home_screen.dart`
- Create: `app/lib/screens/detail_screen.dart` (Task 5에서 내용을 채우기 전까지 쓸 최소 스텁 —
  `HomeScreen`이 이걸 참조해야 컴파일되므로 이 태스크에서 자리만 만든다)
- Test: `app/test/screens/home_screen_test.dart`

**Interfaces:**
- Consumes: `ItemPrice`, `HistoryPoint`, `PredictionValue` (Task 2)
- Produces: `class ItemCard extends StatelessWidget { const ItemCard({required ItemPrice item,
  required VoidCallback onTap}); }`
- Produces: `class HomeScreen extends StatefulWidget { const HomeScreen({required
  Stream<List<ItemPrice>> itemsStream}); }` — Task 6(`main.dart`)이 `itemsStream:
  FirestoreService().watchItems()`로 생성한다.
- Produces (스텁, Task 5가 실제 구현으로 교체): `class DetailScreen extends StatelessWidget {
  const DetailScreen({required ItemPrice item}); }`

- [ ] **Step 1: 실패하는 테스트 작성**

`app/test/screens/home_screen_test.dart`:

```dart
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:price_predict/models/item_price.dart';
import 'package:price_predict/screens/home_screen.dart';

ItemPrice _makeItem(String code, String name, String category) {
  return ItemPrice(
    itemCode: code,
    itemName: name,
    category: category,
    unit: '1kg',
    priceKrw: 1000,
    changePct: 1.0,
    updatedAt: '2026-08-02',
    history: const [],
    predictions: null,
  );
}

void main() {
  testWidgets('shows items from the stream', (tester) async {
    final items = [
      _makeItem('211', '배추', '채소류'),
      _makeItem('111', '쌀', '식량작물'),
    ];

    await tester.pumpWidget(MaterialApp(
      home: HomeScreen(itemsStream: Stream.value(items)),
    ));
    await tester.pump();

    expect(find.text('배추'), findsOneWidget);
    expect(find.text('쌀'), findsOneWidget);
  });

  testWidgets('filters items by selected category', (tester) async {
    final items = [
      _makeItem('211', '배추', '채소류'),
      _makeItem('111', '쌀', '식량작물'),
    ];

    await tester.pumpWidget(MaterialApp(
      home: HomeScreen(itemsStream: Stream.value(items)),
    ));
    await tester.pump();

    await tester.tap(find.widgetWithText(ChoiceChip, '채소류'));
    await tester.pump();

    expect(find.text('배추'), findsOneWidget);
    expect(find.text('쌀'), findsNothing);
  });

  testWidgets('shows empty message when there are no items', (tester) async {
    await tester.pumpWidget(MaterialApp(
      home: HomeScreen(itemsStream: Stream.value(const [])),
    ));
    await tester.pump();

    expect(find.text('데이터가 아직 없습니다'), findsOneWidget);
  });
}
```

- [ ] **Step 2: 테스트 실행해서 실패 확인**

Run: `flutter test test/screens/home_screen_test.dart`
Expected: FAIL — `package:price_predict/screens/home_screen.dart` 없어서 컴파일 에러

- [ ] **Step 3: `app/lib/widgets/item_card.dart` 작성**

```dart
import 'package:flutter/material.dart';

import '../models/item_price.dart';

class ItemCard extends StatelessWidget {
  final ItemPrice item;
  final VoidCallback onTap;

  const ItemCard({super.key, required this.item, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final isUp = item.changePct >= 0;
    final changeColor = isUp ? Colors.red : Colors.blue;
    final sign = isUp ? '+' : '';

    return ListTile(
      onTap: onTap,
      title: Text(item.itemName),
      subtitle: Text(item.category),
      trailing: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          Text('${item.priceKrw.toStringAsFixed(0)}원 / ${item.unit}'),
          Text(
            '$sign${item.changePct.toStringAsFixed(1)}%',
            style: TextStyle(color: changeColor),
          ),
        ],
      ),
    );
  }
}
```

- [ ] **Step 4: `app/lib/screens/detail_screen.dart` 최소 스텁 작성**

```dart
import 'package:flutter/material.dart';

import '../models/item_price.dart';

class DetailScreen extends StatelessWidget {
  final ItemPrice item;

  const DetailScreen({super.key, required this.item});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(item.itemName)),
      body: const Center(child: Text('TODO: Task 5')),
    );
  }
}
```

- [ ] **Step 5: `app/lib/screens/home_screen.dart` 작성**

```dart
import 'package:flutter/material.dart';

import '../models/item_price.dart';
import '../widgets/item_card.dart';
import 'detail_screen.dart';

const List<String> kCategories = ['전체', '식량작물', '채소류', '과일류', '기타'];

class HomeScreen extends StatefulWidget {
  final Stream<List<ItemPrice>> itemsStream;

  const HomeScreen({super.key, required this.itemsStream});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  String _selectedCategory = '전체';

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('농산물 가격')),
      body: Column(
        children: [
          _CategoryFilter(
            selected: _selectedCategory,
            onSelected: (c) => setState(() => _selectedCategory = c),
          ),
          Expanded(
            child: StreamBuilder<List<ItemPrice>>(
              stream: widget.itemsStream,
              builder: (context, snapshot) {
                if (snapshot.hasError) {
                  return _ErrorView(onRetry: () => setState(() {}));
                }
                if (!snapshot.hasData) {
                  return const Center(child: CircularProgressIndicator());
                }
                final items = snapshot.data!;
                if (items.isEmpty) {
                  return const Center(child: Text('데이터가 아직 없습니다'));
                }
                final filtered = _selectedCategory == '전체'
                    ? items
                    : items
                        .where((i) => i.category == _selectedCategory)
                        .toList();
                return ListView.builder(
                  itemCount: filtered.length,
                  itemBuilder: (context, index) {
                    final item = filtered[index];
                    return ItemCard(
                      item: item,
                      onTap: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => DetailScreen(item: item),
                          ),
                        );
                      },
                    );
                  },
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}

class _CategoryFilter extends StatelessWidget {
  final String selected;
  final ValueChanged<String> onSelected;

  const _CategoryFilter({required this.selected, required this.onSelected});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 48,
      child: ListView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 8),
        children: kCategories.map((c) {
          return Padding(
            padding: const EdgeInsets.symmetric(horizontal: 4),
            child: ChoiceChip(
              label: Text(c),
              selected: selected == c,
              onSelected: (_) => onSelected(c),
            ),
          );
        }).toList(),
      ),
    );
  }
}

class _ErrorView extends StatelessWidget {
  final VoidCallback onRetry;

  const _ErrorView({required this.onRetry});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Text('데이터를 불러오지 못했습니다'),
          const SizedBox(height: 8),
          ElevatedButton(onPressed: onRetry, child: const Text('다시 시도')),
        ],
      ),
    );
  }
}
```

- [ ] **Step 6: 테스트 실행해서 통과 확인**

Run: `flutter test test/screens/home_screen_test.dart`
Expected: PASS (3 tests)

- [ ] **Step 7: 커밋**

```bash
git add app/lib/widgets/item_card.dart app/lib/screens/home_screen.dart app/lib/screens/detail_screen.dart app/test/screens/home_screen_test.dart
git commit -m "feat: add home screen with category filter and item list"
```

---

## Task 5: 상세 화면 (차트 + 예측 카드)

**Files:**
- Create: `app/lib/widgets/prediction_card.dart`
- Modify: `app/lib/screens/detail_screen.dart` (Task 4의 스텁을 실제 구현으로 교체)
- Test: `app/test/screens/detail_screen_test.dart`

**Interfaces:**
- Consumes: `ItemPrice`, `HistoryPoint`, `PredictionValue` (Task 2)
- Produces: `class PredictionCard extends StatelessWidget { const PredictionCard({required String
  label, required PredictionValue? prediction}); }`

- [ ] **Step 1: 실패하는 테스트 작성**

`app/test/screens/detail_screen_test.dart`:

```dart
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:price_predict/models/item_price.dart';
import 'package:price_predict/screens/detail_screen.dart';

void main() {
  testWidgets('shows a prediction card for each horizon with predictions',
      (tester) async {
    final item = ItemPrice(
      itemCode: '211',
      itemName: '배추',
      category: '채소류',
      unit: '1kg',
      priceKrw: 4111,
      changePct: -2.4,
      updatedAt: '2026-08-02',
      history: const [
        HistoryPoint(date: '2026-08-01', price: 4100),
        HistoryPoint(date: '2026-08-02', price: 4111),
      ],
      predictions: const {
        '7d': PredictionValue(price: 4709, changePct: 14.5),
      },
    );

    await tester.pumpWidget(MaterialApp(home: DetailScreen(item: item)));

    expect(find.text('7일 후'), findsOneWidget);
    expect(find.text('4709원'), findsOneWidget);
    // predictions 맵에 14d/30d가 없으므로 "예측 준비중"이 2번 나와야 한다.
    expect(find.text('예측 준비중'), findsNWidgets(2));
  });

  testWidgets('shows history-empty message and all-null predictions badges',
      (tester) async {
    final item = ItemPrice(
      itemCode: '232',
      itemName: '마늘',
      category: '채소류',
      unit: '1kg',
      priceKrw: 3442,
      changePct: 0,
      updatedAt: '2026-08-02',
      history: const [],
      predictions: null,
    );

    await tester.pumpWidget(MaterialApp(home: DetailScreen(item: item)));

    expect(find.text('히스토리 없음'), findsOneWidget);
    expect(find.text('예측 준비중'), findsNWidgets(3));
  });
}
```

- [ ] **Step 2: 테스트 실행해서 실패 확인**

Run: `flutter test test/screens/detail_screen_test.dart`
Expected: FAIL — 현재 `detail_screen.dart`는 "TODO: Task 5"만 표시하므로
`find.text('7일 후')` 등이 `findsOneWidget`을 만족하지 못함 (0개 발견)

- [ ] **Step 3: `app/lib/widgets/prediction_card.dart` 작성**

```dart
import 'package:flutter/material.dart';

import '../models/item_price.dart';

class PredictionCard extends StatelessWidget {
  final String label;
  final PredictionValue? prediction;

  const PredictionCard({
    super.key,
    required this.label,
    required this.prediction,
  });

  @override
  Widget build(BuildContext context) {
    final value = prediction;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(label, style: Theme.of(context).textTheme.titleSmall),
            const SizedBox(height: 4),
            if (value == null)
              const Text('예측 준비중')
            else ...[
              Text('${value.price.toStringAsFixed(0)}원'),
              Text(
                '${value.changePct >= 0 ? '+' : ''}${value.changePct.toStringAsFixed(1)}%',
                style: TextStyle(
                  color: value.changePct >= 0 ? Colors.red : Colors.blue,
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
```

- [ ] **Step 4: `app/lib/screens/detail_screen.dart`를 실제 구현으로 교체**

```dart
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../models/item_price.dart';
import '../widgets/prediction_card.dart';

class DetailScreen extends StatelessWidget {
  final ItemPrice item;

  const DetailScreen({super.key, required this.item});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(item.itemName)),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '${item.priceKrw.toStringAsFixed(0)}원 / ${item.unit}',
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const SizedBox(height: 16),
            if (item.history.isEmpty)
              const Text('히스토리 없음')
            else
              SizedBox(
                height: 200,
                child: _HistoryChart(history: item.history),
              ),
            const SizedBox(height: 24),
            Row(
              children: [
                Expanded(
                  child: PredictionCard(
                    label: '7일 후',
                    prediction: item.predictions?['7d'],
                  ),
                ),
                Expanded(
                  child: PredictionCard(
                    label: '14일 후',
                    prediction: item.predictions?['14d'],
                  ),
                ),
                Expanded(
                  child: PredictionCard(
                    label: '30일 후',
                    prediction: item.predictions?['30d'],
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _HistoryChart extends StatelessWidget {
  final List<HistoryPoint> history;

  const _HistoryChart({required this.history});

  @override
  Widget build(BuildContext context) {
    final spots = <FlSpot>[
      for (var i = 0; i < history.length; i++)
        FlSpot(i.toDouble(), history[i].price),
    ];

    return LineChart(
      LineChartData(
        titlesData: const FlTitlesData(show: false),
        gridData: const FlGridData(show: false),
        borderData: FlBorderData(show: false),
        lineBarsData: [
          LineChartBarData(
            spots: spots,
            isCurved: true,
            dotData: const FlDotData(show: false),
          ),
        ],
      ),
    );
  }
}
```

- [ ] **Step 5: 테스트 실행해서 통과 확인**

Run: `flutter test test/screens/detail_screen_test.dart`
Expected: PASS (2 tests)

- [ ] **Step 6: 커밋**

```bash
git add app/lib/widgets/prediction_card.dart app/lib/screens/detail_screen.dart app/test/screens/detail_screen_test.dart
git commit -m "feat: add detail screen with price history chart and prediction cards"
```

---

## Task 6: `main.dart` 연결 + 에뮬레이터 수동 검증

**Files:**
- Modify: `app/lib/main.dart` (Task 1의 임시 Firebase 확인 코드를 실제 앱으로 교체)
- Modify/Delete: `app/test/widget_test.dart` (`flutter create`가 만든 기본 카운터 앱 테스트 —
  더 이상 존재하지 않는 위젯을 테스트하므로 삭제)

**Interfaces:**
- Consumes: `FirestoreService` (Task 3), `HomeScreen` (Task 4)

- [ ] **Step 1: 기본 카운터 테스트 삭제**

`app/test/widget_test.dart` 삭제 (flutter create의 기본 템플릿 테스트로, `MyHomePage` 카운터
위젯을 테스트하는데 Step 2에서 `main.dart`를 교체하면 더 이상 존재하지 않는 위젯이라 컴파일 에러가 남).

- [ ] **Step 2: `app/lib/main.dart`를 실제 앱으로 교체**

```dart
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';

import 'screens/home_screen.dart';
import 'services/firestore_service.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp();
  runApp(const VeggiePriceApp());
}

class VeggiePriceApp extends StatelessWidget {
  const VeggiePriceApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: '농산물 가격 예측',
      theme: ThemeData(colorSchemeSeed: Colors.green, useMaterial3: true),
      home: HomeScreen(itemsStream: FirestoreService().watchItems()),
    );
  }
}
```

- [ ] **Step 3: 전체 위젯 테스트 스위트 실행**

Run (`app/` 디렉터리에서): `flutter test`
Expected: 모든 테스트 PASS (Task 2/4/5에서 작성한 테스트 전부, `widget_test.dart` 삭제로 카운터
테스트는 더 이상 실행되지 않음)

- [ ] **Step 4: 정적 분석**

Run: `flutter analyze`
Expected: `No issues found!`

- [ ] **Step 5: 커밋**

```bash
git add app/lib/main.dart
git rm app/test/widget_test.dart
git commit -m "feat: wire main.dart to HomeScreen backed by live Firestore data"
```

- [ ] **Step 6: Android 에뮬레이터 실행**

Run: `flutter emulators --launch Medium_Phone`
Expected: 에뮬레이터 창이 뜬다 (부팅에 1~2분 소요될 수 있음)

- [ ] **Step 7: 에뮬레이터에서 앱 실행**

Run (`app/` 디렉터리에서, 에뮬레이터 부팅 완료 후): `flutter run -d emulator-5554`
(정확한 디바이스 ID는 `flutter devices`로 확인)
Expected: 앱이 설치/실행되고 홈 화면에 품목 목록이 뜬다(백엔드가 이미 Firestore에 20개 품목을
써놓은 상태 — `docs/superpowers/plans/2026-07-23-simple-batch-firestore.md` 실행 결과).

- [ ] **Step 8: 골든 패스 수동 확인**

에뮬레이터에서 직접 확인:
- 카테고리 칩(전체/식량작물/채소류/과일류/기타)을 눌러서 필터링되는지 확인
- 배추(211) 카드를 탭해서 상세 화면 진입 -> 가격 추이 차트와 7/14/30일 예측 카드 3개가 보이는지 확인
- 마늘(232) 또는 생강(233) 카드를 탭해서 상세 화면 진입 -> 예측 카드 3개가 전부 "예측 준비중"으로
  뜨는지 확인 (크래시 없어야 함)
- 기기 설정에서 네트워크를 끄고 앱을 다시 열어 마지막으로 받은 데이터가 캐시로 표시되는지 확인
  (Firestore SDK 기본 오프라인 캐싱)

---

## 이번 계획 범위 밖

- 가격 알림/푸시 알림, 즐겨찾기, 지역별 도매시장 시세 비교, 사용자 계정/로그인
- iOS 빌드
- 상태관리 패키지(Riverpod 등) 도입
