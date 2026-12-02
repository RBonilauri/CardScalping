import 'dart:async';

import 'package:firebase_auth/firebase_auth.dart';
import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import 'app.dart';
import 'data/event_repository.dart';
import 'data/firebase_auth_service.dart';
import 'push/firebase_push_gateway.dart';
import 'push/push_service.dart';
import 'ui/feed_screen.dart';
import 'url_opener.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp();
  runApp(CardScalpingApp(
    auth: FirebaseAuthService(FirebaseAuth.instance),
    homeBuilder: (_) => FeedScreen(
      repository: FirestoreEventRepository(FirebaseFirestore.instance),
      openUrl: launchExternal,
    ),
  ));
  unawaited(_startPush().catchError((Object e) {
    debugPrint('Notifications push indisponibles : $e');
  }));
}

Future<void> _startPush() async {
  final gateway = FirebasePushGateway(
    FirebaseMessaging.instance,
    FlutterLocalNotificationsPlugin(),
  );
  await gateway.init();
  await PushService(gateway, launchExternal).start();
}
