import 'package:cardscalping/models/event_item.dart';
import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final created = DateTime.utc(2026, 12, 2, 10);

  test('event item from map: new product', () {
    final item = EventItem.fromMap('abc', {
      'type': 'NEW',
      'site_id': 'kingjouet',
      'priority': true,
      'created_at': Timestamp.fromDate(created),
      'message': null,
      'product': {
        'key': 'kingjouet__123',
        'title': 'Coffret Pokémon ETB',
        'url': 'https://example.test/p/123',
        'price_cents': 21599,
        'preorder': false,
        'image_url': 'https://example.test/i.jpg',
      },
    });
    expect(item.id, 'abc');
    expect(item.type, EventType.newProduct);
    expect(item.priority, isTrue);
    expect(item.createdAt.toUtc(), created);
    expect(item.product!.priceCents, 21599);
    expect(item.product!.title, 'Coffret Pokémon ETB');
  });

  test('event item without product (site down)', () {
    final item = EventItem.fromMap('x', {
      'type': 'SITE_DOWN',
      'site_id': 'joueclub',
      'priority': false,
      'created_at': created,
      'message': '5 échecs consécutifs',
    });
    expect(item.type, EventType.siteDown);
    expect(item.product, isNull);
    expect(item.message, '5 échecs consécutifs');
  });

  test('event item with missing optional product fields', () {
    final item = EventItem.fromMap('y', {
      'type': 'BACK_IN_STOCK',
      'site_id': 'kingjouet',
      'created_at': created,
      'product': {
        'key': 'k',
        'title': 't',
        'url': 'https://example.test',
        'price_cents': null,
        'image_url': null,
      },
    });
    expect(item.priority, isFalse);
    expect(item.product!.priceCents, isNull);
    expect(item.product!.imageUrl, isNull);
    expect(item.product!.preorder, isFalse);
  });

  test('event item with unknown type throws FormatException', () {
    expect(
      () => EventItem.fromMap('z', {
        'type': 'MYSTERE',
        'site_id': 's',
        'created_at': created,
      }),
      throwsFormatException,
    );
  });
}
