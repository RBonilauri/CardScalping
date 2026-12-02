import 'package:flutter/material.dart';

import '../models/event_item.dart';

String formatPrice(int? cents) {
  if (cents == null) return 'prix ?';
  final euros = cents ~/ 100;
  final rest = (cents % 100).toString().padLeft(2, '0');
  return '$euros,$rest €';
}

String timeAgo(DateTime at, DateTime now) {
  final diff = now.difference(at);
  if (diff.inMinutes < 1) return 'à l\'instant';
  if (diff.inMinutes < 60) return 'il y a ${diff.inMinutes} min';
  if (diff.inHours < 24) return 'il y a ${diff.inHours} h';
  return 'il y a ${diff.inDays} j';
}

String _badge(EventItem item) {
  if (item.product?.preorder ?? false) return 'Précommande';
  return item.type == EventType.backInStock ? 'Retour en stock' : 'Nouveau';
}

class EventCard extends StatelessWidget {
  const EventCard({super.key, required this.item, this.onTap, this.now});

  final EventItem item;
  final VoidCallback? onTap;
  final DateTime? now;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final product = item.product;
    final when = timeAgo(item.createdAt, now ?? DateTime.now());

    if (product == null) {
      return Card(
        color: scheme.surfaceContainerHighest,
        child: ListTile(
          leading: const Icon(Icons.cloud_off),
          title: Text('Site en panne : ${item.siteId}'),
          subtitle: Text(item.message ?? ''),
          trailing: Text(when),
        ),
      );
    }

    return Card(
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _Thumb(url: product.imageUrl),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      spacing: 8,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        Text(
                          _badge(item),
                          style: TextStyle(
                            color: scheme.primary,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        if (item.priority)
                          const Icon(Icons.star, size: 16, color: Colors.amber),
                        Text(item.siteId),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      product.title,
                      maxLines: 3,
                      overflow: TextOverflow.ellipsis,
                    ),
                    const SizedBox(height: 4),
                    Wrap(
                      spacing: 12,
                      children: [Text(formatPrice(product.priceCents)), Text(when)],
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Thumb extends StatelessWidget {
  const _Thumb({this.url});
  final String? url;

  @override
  Widget build(BuildContext context) {
    const size = 56.0;
    const fallback = SizedBox(
      width: size,
      height: size,
      child: Icon(Icons.style, size: 32),
    );
    if (url == null) return fallback;
    return SizedBox(
      width: size,
      height: size,
      child: Image.network(
        url!,
        fit: BoxFit.cover,
        errorBuilder: (_, __, ___) => fallback,
      ),
    );
  }
}
