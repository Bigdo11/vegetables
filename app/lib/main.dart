import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';

import 'screens/splash_screen.dart';
import 'services/firestore_service.dart';
import 'theme/app_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp();
  runApp(const VeggiePriceApp());
}

class VeggiePriceApp extends StatelessWidget {
  const VeggiePriceApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: '배추도사 무도사',
      theme: AppTheme.light(),
      home: SplashScreen(
        itemsStreamProvider: () => FirestoreService().watchItems(),
      ),
    );
  }
}
