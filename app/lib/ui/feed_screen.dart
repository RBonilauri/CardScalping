import 'package:flutter/material.dart';

import '../data/event_repository.dart';
import '../models/event_item.dart';
import '../url_opener.dart';
import 'event_card.dart';

class FeedScreen extends StatelessWidget {
  const FeedScreen({super.key, required this.repository, required this.openUrl});

  final EventRepository repository;
  final UrlOpener openUrl;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Flux')),
      body: StreamBuilder<List<EventItem>>(
        stream: repository.watchEvents(),
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return const Center(child: Text('Impossible de charger le flux'));
          }
          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final items = [...snapshot.data!]
            ..sort((a, b) => b.createdAt.compareTo(a.createdAt));
          if (items.isEmpty) {
            return const Center(child: Text('Aucune alerte pour l\'instant'));
          }
          return ListView.builder(
            itemCount: items.length,
            itemBuilder: (context, i) {
              final item = items[i];
              final url = item.product?.url;
              return EventCard(
                item: item,
                onTap: url == null ? null : () => openUrl(Uri.parse(url)),
              );
            },
          );
        },
      ),
    );
  }
}
