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

    expect(find.text('가격 이력 정보가 없습니다'), findsOneWidget);
    expect(find.text('예측 준비중'), findsNWidgets(3));
  });
}
