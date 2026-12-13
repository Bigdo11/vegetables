import 'package:flutter/material.dart';

import '../models/item_price.dart';
import '../theme/app_theme.dart';

class PredictionCard extends StatelessWidget {
  final String label;
  final String targetDate;
  final PredictionValue? prediction;

  const PredictionCard({
    super.key,
    required this.label,
    required this.targetDate,
    required this.prediction,
  });

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final value = prediction;

    if (value == null) {
      return Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: colors.surfaceContainerLowest,
          borderRadius: BorderRadius.circular(AppTheme.cardRadius),
          boxShadow: AppTheme.cardShadow,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.hourglass_empty, color: colors.outline, size: 28),
            const SizedBox(height: 8),
            Text(
              label,
              style: TextStyle(fontSize: 12, color: colors.onSurfaceVariant),
            ),
            Text(
              targetDate,
              style: TextStyle(fontSize: 10, color: colors.outline),
            ),
            const SizedBox(height: 4),
            Text(
              '예측 준비중',
              style: TextStyle(
                fontSize: 14,
                fontWeight: FontWeight.w700,
                color: colors.onSurfaceVariant,
              ),
            ),
          ],
        ),
      );
    }

    final isUp = value.changePct >= 0;
    final changeColor = isUp ? PriceColors.up : PriceColors.down;

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: colors.surfaceContainerLowest,
        borderRadius: BorderRadius.circular(AppTheme.cardRadius),
        boxShadow: AppTheme.cardShadow,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            label,
            style: TextStyle(fontSize: 12, color: colors.onSurfaceVariant),
          ),
          Text(
            targetDate,
            style: TextStyle(fontSize: 10, color: colors.outline),
          ),
          const SizedBox(height: 8),
          Text(
            '${value.price.toStringAsFixed(0)}원',
            style: TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.w700,
              color: colors.onSurface,
            ),
          ),
          const SizedBox(height: 4),
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                isUp ? Icons.trending_up : Icons.trending_down,
                size: 16,
                color: changeColor,
              ),
              Text(
                '${isUp ? '+' : ''}${value.changePct.toStringAsFixed(1)}%',
                style: TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  color: changeColor,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
