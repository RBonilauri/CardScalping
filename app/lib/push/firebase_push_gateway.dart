import 'dart:async';

import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import 'channels.dart';
import 'push_service.dart';

Importance _importance(ChannelImportance i) => switch (i) {
      ChannelImportance.max => Importance.max,
      ChannelImportance.high => Importance.high,
      ChannelImportance.low => Importance.low,
    };

PushMessage _convert(RemoteMessage m) => PushMessage(
      title: m.notification?.title ?? '',
      body: m.notification?.body ?? '',
      data: m.data.map((k, v) => MapEntry(k, '$v')),
    );

class FirebasePushGateway implements PushGateway {
  FirebasePushGateway(this._messaging, this._local);

  final FirebaseMessaging _messaging;
  final FlutterLocalNotificationsPlugin _local;
  final _opened = StreamController<PushMessage>.broadcast();

  AndroidFlutterLocalNotificationsPlugin? get _android => _local
      .resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();

  Future<void> init() async {
    await _local.initialize(
      const InitializationSettings(
        android: AndroidInitializationSettings('@mipmap/ic_launcher'),
      ),
      onDidReceiveNotificationResponse: (response) {
        final url = response.payload;
        if (url != null && url.isNotEmpty) {
          _opened.add(PushMessage(data: {'url': url}));
        }
      },
    );
    FirebaseMessaging.onMessageOpenedApp.listen((m) => _opened.add(_convert(m)));
  }

  @override
  Future<bool> requestPermission() async =>
      await _android?.requestNotificationsPermission() ?? false;

  @override
  Future<void> createChannels(List<ChannelSpec> specs) async {
    for (final spec in specs) {
      await _android?.createNotificationChannel(AndroidNotificationChannel(
        spec.id,
        spec.name,
        importance: _importance(spec.importance),
      ));
    }
  }

  @override
  Future<void> subscribeToTopic(String topic) => _messaging.subscribeToTopic(topic);

  @override
  Stream<PushMessage> get onForegroundMessage =>
      FirebaseMessaging.onMessage.map(_convert);

  @override
  Stream<PushMessage> get onOpened => _opened.stream;

  @override
  Future<PushMessage?> initialMessage() async {
    final m = await _messaging.getInitialMessage();
    return m == null ? null : _convert(m);
  }

  @override
  Future<void> showLocal(PushMessage message, String channelId) {
    final spec = channels.firstWhere((c) => c.id == channelId, orElse: () => channels[1]);
    return _local.show(
      DateTime.now().millisecondsSinceEpoch ~/ 1000,
      message.title,
      message.body,
      NotificationDetails(
        android: AndroidNotificationDetails(
          spec.id,
          spec.name,
          importance: _importance(spec.importance),
          priority: spec.importance == ChannelImportance.low
              ? Priority.low
              : Priority.high,
        ),
      ),
      payload: message.data['url'],
    );
  }
}
