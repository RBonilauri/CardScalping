import 'package:cardscalping/data/auth_service.dart';
import 'package:cardscalping/ui/login_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

class FailingAuth implements AuthService {
  @override
  Stream<bool> get signedIn => Stream.value(false);

  @override
  Future<void> signIn(String email, String password) async =>
      throw const AuthFailure('E-mail ou mot de passe incorrect.');

  @override
  Future<void> signOut() async {}
}

void main() {
  testWidgets('login shows error on failure', (tester) async {
    await tester.pumpWidget(MaterialApp(home: LoginScreen(auth: FailingAuth())));
    await tester.enterText(find.byType(TextField).first, 'a@b.fr');
    await tester.enterText(find.byType(TextField).last, 'mauvais');
    await tester.tap(find.text('Se connecter'));
    await tester.pumpAndSettle();
    expect(find.text('E-mail ou mot de passe incorrect.'), findsOneWidget);
  });
}
