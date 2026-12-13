import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:price_predict/models/item_price.dart';
import 'package:price_predict/screens/home_screen.dart';

// changePct는 0.0으로 고정한다 — 0이 아니면 "급등/급락 TOP3" 섹션에도
// 같은 이름이 한 번 더 나타나서 findsOneWidget 류의 검증이 깨진다.
ItemPrice _makeItem(String code, String name, String category) {
  return ItemPrice(
    itemCode: code,
    itemName: name,
    category: category,
    unit: '1kg',
    priceKrw: 1000,
    changePct: 0.0,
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

    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(itemsStreamProvider: () => Stream.value(items)),
      ),
    );
    await tester.pump();

    expect(find.text('배추'), findsOneWidget);
    expect(find.text('쌀'), findsOneWidget);
  });

  testWidgets('filters items by search query', (tester) async {
    final items = [
      _makeItem('211', '배추', '채소류'),
      _makeItem('111', '쌀', '식량작물'),
    ];

    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(itemsStreamProvider: () => Stream.value(items)),
      ),
    );
    await tester.pump();

    await tester.enterText(find.byType(TextField), '배추');
    await tester.pump();

    expect(find.text('채소류 · 1kg'), findsOneWidget);
    expect(find.text('식량작물 · 1kg'), findsNothing);
  });

  testWidgets('shows empty message when there are no items', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(itemsStreamProvider: () => Stream.value(const [])),
      ),
    );
    await tester.pump();

    expect(find.text('데이터가 아직 없습니다'), findsOneWidget);
  });

  testWidgets('shows message when no items match the search query', (
    tester,
  ) async {
    final items = [_makeItem('211', '배추', '채소류')];

    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(itemsStreamProvider: () => Stream.value(items)),
      ),
    );
    await tester.pump();

    await tester.enterText(find.byType(TextField), '없는품목');
    await tester.pump();

    expect(find.text('검색 결과가 없습니다'), findsOneWidget);
    expect(find.text('배추'), findsNothing);
  });

  testWidgets('shows error view and recovers after retry', (tester) async {
    var callCount = 0;
    Stream<List<ItemPrice>> provider() {
      callCount++;
      if (callCount == 1) {
        return Stream<List<ItemPrice>>.error('boom');
      }
      return Stream.value([_makeItem('211', '배추', '채소류')]);
    }

    await tester.pumpWidget(
      MaterialApp(home: HomeScreen(itemsStreamProvider: provider)),
    );
    await tester.pump();

    expect(find.text('데이터를 불러오지 못했습니다'), findsOneWidget);
    expect(find.text('다시 시도'), findsOneWidget);

    await tester.tap(find.text('다시 시도'));
    await tester.pump();

    expect(callCount, 2); // proves the provider was actually re-invoked

    // StreamBuilder's afterDisconnected() carries the old error forward
    // through ConnectionState.waiting until the new stream's first event
    // arrives, so a second pump is needed to observe that event.
    await tester.pump();

    expect(find.text('데이터를 불러오지 못했습니다'), findsNothing);
    expect(find.text('배추'), findsOneWidget);
  });
}
