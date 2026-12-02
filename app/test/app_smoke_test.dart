import 'package:cardscalping/app.dart';
import 'package:cardscalping/data/auth_service.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeAuth implements AuthService {
  FakeAuth(this.initial);
  final bool initial;

  @override
  Stream<bool> get signedIn => Stream.value(initial);

  @override
  Future<void> signIn(String email, String password) async {}

  @override
  Future<void> signOut() async {}
}

void main() {
  testWidgets('app shows login when signed out', (tester) async {
    await tester.pumpWidget(CardScalpingApp(
      auth: FakeAuth(false),
      homeBuilder: (_) => const Text('accueil'),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Connexion'), findsWidgets);
    expect(find.text('accueil'), findsNothing);
  });

  testWidgets('app shows home when signed in', (tester) async {
    await tester.pumpWidget(CardScalpingApp(
      auth: FakeAuth(true),
      homeBuilder: (_) => const Text('accueil'),
    ));
    await tester.pumpAndSettle();
    expect(find.text('accueil'), findsOneWidget);
  });
}
