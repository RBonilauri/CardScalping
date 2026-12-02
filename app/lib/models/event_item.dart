import 'package:cloud_firestore/cloud_firestore.dart';

enum EventType { newProduct, backInStock, siteDown }

EventType _parseType(Object? raw) {
  switch (raw) {
    case 'NEW':
      return EventType.newProduct;
    case 'BACK_IN_STOCK':
      return EventType.backInStock;
    case 'SITE_DOWN':
      return EventType.siteDown;
  }
  throw FormatException('Type d\'événement inconnu : $raw');
}

DateTime _parseDate(Object? raw) {
  if (raw is Timestamp) return raw.toDate();
  if (raw is DateTime) return raw;
  throw FormatException('Date invalide : $raw');
}

class EventProduct {
  const EventProduct({
    required this.key,
    required this.title,
    required this.url,
    this.priceCents,
    this.preorder = false,
    this.imageUrl,
  });

  factory EventProduct.fromMap(Map<String, dynamic> map) => EventProduct(
        key: map['key'] as String,
        title: map['title'] as String,
        url: map['url'] as String,
        priceCents: (map['price_cents'] as num?)?.toInt(),
        preorder: (map['preorder'] as bool?) ?? false,
        imageUrl: map['image_url'] as String?,
      );

  final String key;
  final String title;
  final String url;
  final int? priceCents;
  final bool preorder;
  final String? imageUrl;
}

class EventItem {
  const EventItem({
    required this.id,
    required this.type,
    required this.siteId,
    required this.priority,
    required this.createdAt,
    this.message,
    this.product,
  });

  /// Lève [FormatException] si le document est inexploitable (type inconnu, date absente).
  factory EventItem.fromMap(String id, Map<String, dynamic> map) {
    final product = map['product'];
    return EventItem(
      id: id,
      type: _parseType(map['type']),
      siteId: map['site_id'] as String,
      priority: (map['priority'] as bool?) ?? false,
      createdAt: _parseDate(map['created_at']),
      message: map['message'] as String?,
      product: product is Map<String, dynamic> ? EventProduct.fromMap(product) : null,
    );
  }

  final String id;
  final EventType type;
  final String siteId;
  final bool priority;
  final DateTime createdAt;
  final String? message;
  final EventProduct? product;
}
