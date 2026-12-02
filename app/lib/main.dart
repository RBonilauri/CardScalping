import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';

import 'app.dart';
import 'data/auth_service.dart';

/// Remplacé par FirebaseAuthService à la tâche 4.
class _SignedOutAuth implements AuthService {
  @override
  Stream<bool> get signedIn => Stream.value(false);

  @override
  Future<void> signIn(String email, String password) async =>
      throw const AuthFailure('Connexion pas encore configurée');

  @override
  Future<void> signOut() async {}
}

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp();
  runApp(CardScalpingApp(
    auth: _SignedOutAuth(),
    homeBuilder: (_) => const Scaffold(body: Center(child: Text('Flux'))),
  ));
}
