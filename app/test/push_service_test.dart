import 'dart:async';

import 'package:cardscalping/push/channels.dart';
import 'package:cardscalping/push/push_service.dart';
import 'package:flutter_test/flutter_test.dart';

class FakePushGateway implements PushGateway {
  FakePushGateway({this.granted = true, this.initial});
  final bool granted;
  final PushMessage? initial;
  final foreground = StreamController<PushMessage>.broadcast();
  final opened = StreamController<PushMessage>.broadcast();
  final topics = <String>[];
  final shown = <(PushMessage, String)>[];
  var channelsCreated = false;

  @override
  Future<bool> requestPermission() async => granted;

  @override
  Future<void> createChannels(List<ChannelSpec> specs) async =>
      channelsCreated = specs.length == 3;

  @override
  Future<void> subscribeToTopic(String topic) async => topics.add(topic);

  @override
  Stream<PushMessage> get onForegroundMessage => foreground.stream;

  @override
  Stream<PushMessage> get onOpened => opened.stream;

  @override
  Future<PushMessage?> initialMessage() async => initial;

  @override
  Future<void> showLocal(PushMessage message, String channelId) async =>
      shown.add((message, channelId));
}

PushMessage msg({String url = 'https://example.test/p', bool priority = false}) =>
    PushMessage(
      title: 'Nouveau',
      body: 'Coffret — 215,99 €',
      data: {'type': 'NEW', 'url': url, 'priority': priority ? 'true' : 'false'},
    );

void main() {
  test('permission denied does not block feed', () async {
    final gw = FakePushGateway(granted: false);
    final service = PushService(gw, (_) async {});
    await service.start();
    expect(gw.channelsCreated, isTrue);
    expect(gw.topics, ['alerts']);
    service.dispose();
  });

  test('foreground message shown locally on the right channel', () async {
    final gw = FakePushGateway();
    final service = PushService(gw, (_) async {});
    await service.start();
    gw.foreground.add(msg(priority: true));
    await Future<void>.delayed(Duration.zero);
    expect(gw.shown.single.$2, 'priority');
    expect(gw.shown.single.$1.body, 'Coffret — 215,99 €');
    service.dispose();
  });

  test('opened notification opens url', () async {
    final opened = <Uri>[];
    final gw = FakePushGateway();
    final service = PushService(gw, (uri) async => opened.add(uri));
    await service.start();
    gw.opened.add(msg());
    await Future<void>.delayed(Duration.zero);
    expect(opened, [Uri.parse('https://example.test/p')]);
    service.dispose();
  });

  test('open with empty url does nothing', () async {
    final opened = <Uri>[];
    final gw = FakePushGateway();
    final service = PushService(gw, (uri) async => opened.add(uri));
    await service.start();
    gw.opened.add(msg(url: ''));
    await Future<void>.delayed(Duration.zero);
    expect(opened, isEmpty);
    service.dispose();
  });

  test('initial message opens url', () async {
    final opened = <Uri>[];
    final gw = FakePushGateway(initial: msg());
    final service = PushService(gw, (uri) async => opened.add(uri));
    await service.start();
    expect(opened, [Uri.parse('https://example.test/p')]);
    service.dispose();
  });
}
