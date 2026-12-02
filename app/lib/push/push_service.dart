import 'dart:async';

import '../url_opener.dart';
import 'channels.dart';

class PushMessage {
  const PushMessage({this.title = '', this.body = '', this.data = const {}});
  final String title;
  final String body;
  final Map<String, String> data;
}

/// Surface minimale sur firebase_messaging + flutter_local_notifications.
abstract interface class PushGateway {
  Future<bool> requestPermission();
  Future<void> createChannels(List<ChannelSpec> specs);
  Future<void> subscribeToTopic(String topic);
  Stream<PushMessage> get onForegroundMessage;
  Stream<PushMessage> get onOpened;
  Future<PushMessage?> initialMessage();
  Future<void> showLocal(PushMessage message, String channelId);
}

class PushService {
  PushService(this._gateway, this._openUrl);

  final PushGateway _gateway;
  final UrlOpener _openUrl;
  final _subscriptions = <StreamSubscription<PushMessage>>[];

  Future<void> start() async {
    await _gateway.createChannels(channels);
    // Permission refusée : on continue (le Flux marche sans notifications).
    try {
      await _gateway.requestPermission();
    } catch (_) {}
    await _gateway.subscribeToTopic('alerts');
    _subscriptions
      ..add(_gateway.onForegroundMessage.listen(_showForeground))
      ..add(_gateway.onOpened.listen(_open));
    final initial = await _gateway.initialMessage();
    if (initial != null) await _open(initial);
  }

  void dispose() {
    for (final s in _subscriptions) {
      s.cancel();
    }
    _subscriptions.clear();
  }

  Future<void> _showForeground(PushMessage message) {
    final channel = channelFor(
      type: message.data['type'] ?? '',
      priority: message.data['priority'] == 'true',
    );
    return _gateway.showLocal(message, channel);
  }

  Future<void> _open(PushMessage message) async {
    final url = message.data['url'] ?? '';
    if (url.isEmpty) return;
    final uri = Uri.tryParse(url);
    if (uri == null) return;
    await _openUrl(uri);
  }
}
