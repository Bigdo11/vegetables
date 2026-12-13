import 'dart:async';

import 'package:flutter/material.dart';

import '../models/item_price.dart';
import 'home_screen.dart';

/// 앱 진입 시 잠깐 보여주는 로딩/인트로 화면. 실제 데이터를 담고
/// 있지 않은 순수 브랜딩 화면이라 일정 시간 뒤 자동으로 홈으로 넘어간다.
class SplashScreen extends StatefulWidget {
  final Stream<List<ItemPrice>> Function() itemsStreamProvider;

  const SplashScreen({super.key, required this.itemsStreamProvider});

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen> {
  @override
  void initState() {
    super.initState();
    Timer(const Duration(seconds: 3), () {
      if (!mounted) return;
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(
          builder: (_) =>
              HomeScreen(itemsStreamProvider: widget.itemsStreamProvider),
        ),
      );
    });
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Scaffold(
      body: Column(
        children: [
          Expanded(
            flex: 5,
            child: SafeArea(
              bottom: false,
              child: Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    // mascot.png는 캐릭터(왼쪽)+글자(오른쪽)가 한 이미지에
                    // 합쳐져 있어서, 캐릭터 부분만 잘라 쓰고 이름은 아래에
                    // 별도 큰 텍스트로 둔다 (목업처럼 캐릭터-이름-부제 순서).
                    ClipRect(
                      child: Align(
                        alignment: Alignment.centerLeft,
                        widthFactor: 0.22,
                        child: Image.asset(
                          'assets/logo/mascot.png',
                          height: 130,
                          fit: BoxFit.fitHeight,
                        ),
                      ),
                    ),
                    const SizedBox(height: 20),
                    Text(
                      '배추도사',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: 30,
                        fontWeight: FontWeight.w800,
                        height: 1.2,
                        color: colors.primary,
                      ),
                    ),
                    Text(
                      '무도사',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: 30,
                        fontWeight: FontWeight.w800,
                        height: 1.2,
                        color: colors.primary,
                      ),
                    ),
                    const SizedBox(height: 12),
                    Text(
                      '농산물로 더 나은 일상을',
                      style: TextStyle(
                        fontSize: 14,
                        color: colors.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
          // landscape를 화면 아래쪽에 크게 깔고, 위쪽 모서리만 둥글게.
          Expanded(
            flex: 6,
            child: ClipRRect(
              borderRadius: const BorderRadius.only(
                topLeft: Radius.circular(28),
                topRight: Radius.circular(28),
              ),
              child: Stack(
                fit: StackFit.expand,
                children: [
                  Container(color: colors.primary),
                  Image.asset(
                    'assets/logo/landscape.png',
                    fit: BoxFit.cover,
                    alignment: Alignment.bottomCenter,
                  ),
                  const DecoratedBox(
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [Colors.black38, Colors.transparent],
                        stops: [0.0, 0.6],
                      ),
                    ),
                  ),
                  Positioned(
                    left: 24,
                    top: 28,
                    right: 24,
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 12,
                      ),
                      decoration: BoxDecoration(
                        color: Colors.black.withValues(alpha: 0.32),
                        borderRadius: BorderRadius.circular(14),
                      ),
                      child: const Text(
                        '좋은 식재료가\n좋은 하루를 만듭니다.',
                        style: TextStyle(
                          color: Colors.white,
                          fontWeight: FontWeight.w700,
                          fontSize: 18,
                          height: 1.4,
                        ),
                      ),
                    ),
                  ),
                  Positioned(
                    bottom: 24,
                    left: 0,
                    right: 0,
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: List.generate(3, (i) {
                        final active = i == 0;
                        return Container(
                          margin: const EdgeInsets.symmetric(horizontal: 3),
                          width: active ? 20 : 6,
                          height: 6,
                          decoration: BoxDecoration(
                            color: active ? Colors.white : Colors.white54,
                            borderRadius: BorderRadius.circular(3),
                          ),
                        );
                      }),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
