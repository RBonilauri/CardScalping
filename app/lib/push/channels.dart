enum ChannelImportance { max, high, low }

class ChannelSpec {
  const ChannelSpec(this.id, this.name, this.importance);
  final String id;
  final String name;
  final ChannelImportance importance;
}

const channels = <ChannelSpec>[
  ChannelSpec('priority', 'Alertes prioritaires', ChannelImportance.max),
  ChannelSpec('alerts', 'Alertes', ChannelImportance.high),
  ChannelSpec('system', 'Système', ChannelImportance.low),
];

/// Même règle que le worker (`build_push`) : SITE_DOWN → system, sinon priority/alerts.
String channelFor({required String type, required bool priority}) {
  if (type == 'SITE_DOWN') return 'system';
  return priority ? 'priority' : 'alerts';
}
