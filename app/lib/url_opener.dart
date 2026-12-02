import 'package:url_launcher/url_launcher.dart';

typedef UrlOpener = Future<void> Function(Uri uri);

/// Ouvre l'URL dans le navigateur (ou l'app du marchand si Android la propose).
Future<void> launchExternal(Uri uri) async {
  await launchUrl(uri, mode: LaunchMode.externalApplication);
}
