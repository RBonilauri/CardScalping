import 'package:firebase_auth/firebase_auth.dart';

import 'auth_service.dart';

AuthFailure authFailureFromCode(String code) {
  switch (code) {
    case 'wrong-password':
    case 'invalid-credential':
    case 'user-not-found':
      return const AuthFailure('E-mail ou mot de passe incorrect.');
    case 'invalid-email':
      return const AuthFailure('Adresse e-mail invalide.');
    case 'user-disabled':
      return const AuthFailure('Ce compte est désactivé.');
    case 'too-many-requests':
      return const AuthFailure('Trop de tentatives, réessaie plus tard.');
    case 'network-request-failed':
      return const AuthFailure('Pas de connexion réseau.');
  }
  return AuthFailure('Connexion impossible ($code).');
}

class FirebaseAuthService implements AuthService {
  FirebaseAuthService(this._auth);
  final FirebaseAuth _auth;

  @override
  Stream<bool> get signedIn => _auth.authStateChanges().map((u) => u != null);

  @override
  Future<void> signIn(String email, String password) async {
    try {
      await _auth.signInWithEmailAndPassword(email: email, password: password);
    } on FirebaseAuthException catch (e) {
      throw authFailureFromCode(e.code);
    }
  }

  @override
  Future<void> signOut() => _auth.signOut();
}
