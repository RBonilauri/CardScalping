import 'package:cardscalping/push/channels.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('channel for maps types', () {
    expect(channelFor(type: 'NEW', priority: true), 'priority');
    expect(channelFor(type: 'BACK_IN_STOCK', priority: true), 'priority');
    expect(channelFor(type: 'NEW', priority: false), 'alerts');
    expect(channelFor(type: 'BACK_IN_STOCK', priority: false), 'alerts');
    expect(channelFor(type: 'SITE_DOWN', priority: true), 'system');
    expect(channelFor(type: 'INCONNU', priority: false), 'alerts');
  });

  test('channels declare the three android channels', () {
    expect(channels.map((c) => c.id), ['priority', 'alerts', 'system']);
    expect(channels.first.importance, ChannelImportance.max);
    expect(channels.last.importance, ChannelImportance.low);
  });
}
