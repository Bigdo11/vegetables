import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

/// 기본 텍스트 테마의 폰트 두께를 한 단계씩 올린다 (전체적으로 더 또렷하게).
TextTheme _bolden(TextTheme base) {
  TextStyle? bump(TextStyle? style) {
    if (style == null) return null;
    final weights = FontWeight.values;
    final index = style.fontWeight == null
        ? weights.indexOf(FontWeight.w400)
        : weights.indexOf(style.fontWeight!);
    return style.copyWith(
      fontWeight: weights[(index + 1).clamp(0, weights.length - 1)],
    );
  }

  return base.copyWith(
    displayLarge: bump(base.displayLarge),
    displayMedium: bump(base.displayMedium),
    displaySmall: bump(base.displaySmall),
    headlineLarge: bump(base.headlineLarge),
    headlineMedium: bump(base.headlineMedium),
    headlineSmall: bump(base.headlineSmall),
    titleLarge: bump(base.titleLarge),
    titleMedium: bump(base.titleMedium),
    titleSmall: bump(base.titleSmall),
    bodyLarge: bump(base.bodyLarge),
    bodyMedium: bump(base.bodyMedium),
    bodySmall: bump(base.bodySmall),
    labelLarge: bump(base.labelLarge),
    labelMedium: bump(base.labelMedium),
    labelSmall: bump(base.labelSmall),
  );
}

/// 가격 상승/하락 색상 및 배경 (목업 기준).
class PriceColors {
  static const up = Color(0xFFD32F2F);
  static const upContainer = Color(0xFFFFEBEE);
  static const down = Color(0xFF1976D2);
  static const downContainer = Color(0xFFE3F2FD);
}

class AppTheme {
  static const cardRadius = 12.0;

  static List<BoxShadow> get cardShadow => [
    BoxShadow(
      color: Colors.black.withValues(alpha: 0.06),
      blurRadius: 12,
      offset: const Offset(0, 2),
    ),
  ];

  static ThemeData light() {
    const colorScheme = ColorScheme(
      brightness: Brightness.light,
      primary: Color(0xFF00450D),
      onPrimary: Color(0xFFFFFFFF),
      primaryContainer: Color(0xFF1B5E20),
      onPrimaryContainer: Color(0xFF90D689),
      secondary: Color(0xFF006E1C),
      onSecondary: Color(0xFFFFFFFF),
      secondaryContainer: Color(0xFF91F78E),
      onSecondaryContainer: Color(0xFF00731E),
      tertiary: Color(0xFF393B3B),
      onTertiary: Color(0xFFFFFFFF),
      tertiaryContainer: Color(0xFF505252),
      onTertiaryContainer: Color(0xFFC4C5C5),
      error: Color(0xFFBA1A1A),
      onError: Color(0xFFFFFFFF),
      errorContainer: Color(0xFFFFDAD6),
      onErrorContainer: Color(0xFF93000A),
      surface: Color(0xFFFCF9F8),
      onSurface: Color(0xFF1B1C1C),
      surfaceContainerLowest: Color(0xFFFFFFFF),
      surfaceContainerLow: Color(0xFFF6F3F2),
      surfaceContainer: Color(0xFFF0EDED),
      surfaceContainerHigh: Color(0xFFEAE7E7),
      surfaceContainerHighest: Color(0xFFE5E2E1),
      onSurfaceVariant: Color(0xFF41493E),
      outline: Color(0xFF717A6D),
      outlineVariant: Color(0xFFC0C9BB),
      inverseSurface: Color(0xFF303030),
      onInverseSurface: Color(0xFFF3F0EF),
      inversePrimary: Color(0xFF91D78A),
      shadow: Color(0xFF000000),
      scrim: Color(0xFF000000),
      surfaceTint: Color(0xFF2A6B2C),
    );

    final textTheme = _bolden(GoogleFonts.notoSansKrTextTheme());

    return ThemeData(
      useMaterial3: true,
      colorScheme: colorScheme,
      scaffoldBackgroundColor: colorScheme.surface,
      textTheme: textTheme,
      appBarTheme: AppBarTheme(
        backgroundColor: colorScheme.surface,
        foregroundColor: colorScheme.primary,
        elevation: 0,
        scrolledUnderElevation: 1,
        titleTextStyle: GoogleFonts.notoSansKr(
          fontSize: 20,
          fontWeight: FontWeight.w700,
          color: colorScheme.primary,
        ),
      ),
      dividerColor: colorScheme.outlineVariant,
    );
  }
}
