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
