import 'package:firebase_auth/firebase_auth.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';

import 'app.dart';
import 'data/firebase_auth_service.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp();
  runApp(CardScalpingApp(
    auth: FirebaseAuthService(FirebaseAuth.instance),
    homeBuilder: (_) => const Scaffold(body: Center(child: Text('Flux'))),
  ));
}
