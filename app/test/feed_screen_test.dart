import 'package:cardscalping/data/event_repository.dart';
import 'package:cardscalping/models/event_item.dart';
import 'package:cardscalping/ui/feed_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeRepo implements EventRepository {
  FakeRepo(this.items);
  final List<EventItem> items;

  @override
  Stream<List<EventItem>> watchEvents({int limit = 100}) => Stream.value(items);
}

EventItem item(
  String id, {
  EventType type = EventType.newProduct,
  DateTime? at,
  String title = 'Coffret ETB',
  int? price = 21599,
  String? image,
  bool priority = false,
  bool preorder = false,
  bool withProduct = true,
}) {
  return EventItem(
    id: id,
    type: type,
    siteId: 'kingjouet',
    priority: priority,
    createdAt: at ?? DateTime.now().subtract(const Duration(minutes: 5)),
    message: withProduct ? null : '5 échecs consécutifs',
    product: withProduct
        ? EventProduct(
            key: 'kingjouet__$id',
            title: title,
            url: 'https://example.test/$id',
            priceCents: price,
            preorder: preorder,
            imageUrl: image,
          )
        : null,
  );
}

Future<List<Uri>> pumpFeed(WidgetTester tester, List<EventItem> items) async {
  final opened = <Uri>[];
  await tester.pumpWidget(MaterialApp(
    home: FeedScreen(
      repository: FakeRepo(items),
      openUrl: (uri) async => opened.add(uri),
    ),
  ));
  await tester.pumpAndSettle();
  return opened;
}

void main() {
  testWidgets('feed shows events newest first', (tester) async {
    final now = DateTime.now();
    await pumpFeed(tester, [
      item('old', title: 'Ancien', at: now.subtract(const Duration(hours: 3))),
      item('new', title: 'Récent', at: now.subtract(const Duration(minutes: 1))),
    ]);
    final recent = tester.getTopLeft(find.text('Récent')).dy;
    final ancien = tester.getTopLeft(find.text('Ancien')).dy;
    expect(recent, lessThan(ancien));
  });

  testWidgets('feed card without price or image', (tester) async {
    await pumpFeed(tester, [item('a', price: null, image: null)]);
    expect(find.text('prix ?'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('feed card long title no overflow', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    await pumpFeed(tester, [item('a', title: 'Coffret ' * 40)]);
    expect(tester.takeException(), isNull);
  });

  testWidgets('feed card badges', (tester) async {
    await pumpFeed(tester, [
      item('1', type: EventType.newProduct),
      item('2', type: EventType.backInStock),
      item('3', type: EventType.newProduct, preorder: true),
    ]);
    expect(find.text('Nouveau'), findsOneWidget);
    expect(find.text('Retour en stock'), findsOneWidget);
    expect(find.text('Précommande'), findsOneWidget);
  });

  testWidgets('tap opens product url', (tester) async {
    final opened = await pumpFeed(tester, [item('a', title: 'Cliquable')]);
    await tester.tap(find.text('Cliquable'));
    await tester.pump();
    expect(opened, [Uri.parse('https://example.test/a')]);
  });

  testWidgets('site down card has no tap', (tester) async {
    final opened = await pumpFeed(tester, [
      item('d', type: EventType.siteDown, withProduct: false),
    ]);
    expect(find.text('5 échecs consécutifs'), findsOneWidget);
    await tester.tap(find.text('5 échecs consécutifs'));
    await tester.pump();
    expect(opened, isEmpty);
  });

  testWidgets('feed empty state message', (tester) async {
    await pumpFeed(tester, []);
    expect(find.text('Aucune alerte pour l\'instant'), findsOneWidget);
  });
}
