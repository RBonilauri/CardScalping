import 'package:cloud_firestore/cloud_firestore.dart';

import '../models/event_item.dart';

abstract interface class EventRepository {
  /// Événements, du plus récent au plus ancien.
  Stream<List<EventItem>> watchEvents({int limit = 100});
}

class FirestoreEventRepository implements EventRepository {
  FirestoreEventRepository(this._db);
  final FirebaseFirestore _db;

  @override
  Stream<List<EventItem>> watchEvents({int limit = 100}) {
    return _db
        .collection('events')
        .orderBy('created_at', descending: true)
        .limit(limit)
        .snapshots()
        .map((snapshot) {
      final items = <EventItem>[];
      for (final doc in snapshot.docs) {
        try {
          items.add(EventItem.fromMap(doc.id, doc.data()));
        } on FormatException {
          // Document inexploitable : on l'ignore plutôt que de casser le flux.
        } on TypeError {
          // Champ obligatoire absent ou de mauvais type : idem.
        }
      }
      return items;
    });
  }
}
