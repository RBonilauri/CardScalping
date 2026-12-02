/// Erreur de connexion lisible par l'utilisateur (message en français).
class AuthFailure implements Exception {
  const AuthFailure(this.message);
  final String message;

  @override
  String toString() => message;
}

/// Connexion de l'utilisateur. Implémentation Firebase ajoutée à la tâche 4.
abstract interface class AuthService {
  Stream<bool> get signedIn;
  Future<void> signIn(String email, String password);
  Future<void> signOut();
}
