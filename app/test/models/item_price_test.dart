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
