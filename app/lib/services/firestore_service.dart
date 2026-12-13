import 'package:cloud_firestore/cloud_firestore.dart';

import '../models/item_price.dart';

class FirestoreService {
  final FirebaseFirestore _db;

  FirestoreService({FirebaseFirestore? firestore})
      : _db = firestore ?? FirebaseFirestore.instance;

  // 과일류는 가격 이력이 아직 부족해 예측이 없어서 앱에서 숨긴다.
  static const hiddenCategories = {'과일류'};

  Stream<List<ItemPrice>> watchItems() {
    return _db.collection('items').snapshots().map((snapshot) {
      return snapshot.docs
          .map((doc) => ItemPrice.fromMap(doc.id, doc.data()))
          .where((item) => !hiddenCategories.contains(item.category))
          .toList();
    });
  }
}
