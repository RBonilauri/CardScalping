import 'package:flutter/material.dart';

import 'data/auth_service.dart';
import 'ui/login_screen.dart';

class CardScalpingApp extends StatelessWidget {
  const CardScalpingApp({
    super.key,
    required this.auth,
    required this.homeBuilder,
  });

  final AuthService auth;
  final WidgetBuilder homeBuilder;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'CardScalping',
      theme: ThemeData(colorSchemeSeed: Colors.deepPurple, useMaterial3: true),
      home: StreamBuilder<bool>(
        stream: auth.signedIn,
        builder: (context, snapshot) {
          if (!snapshot.hasData) {
            return const Scaffold(body: Center(child: CircularProgressIndicator()));
          }
          return snapshot.data! ? homeBuilder(context) : LoginScreen(auth: auth);
        },
      ),
    );
  }
}
