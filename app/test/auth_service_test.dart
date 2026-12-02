import 'package:cardscalping/data/firebase_auth_service.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('wrong password gives french message', () {
    for (final code in ['wrong-password', 'invalid-credential', 'user-not-found']) {
      final failure = authFailureFromCode(code);
      expect(failure.message, 'E-mail ou mot de passe incorrect.');
    }
  });

  test('network error gives french message', () {
    expect(authFailureFromCode('network-request-failed').message,
        'Pas de connexion réseau.');
  });

  test('unknown code gives generic message containing the code', () {
    final failure = authFailureFromCode('quelque-chose');
    expect(failure.message, contains('quelque-chose'));
  });
}
