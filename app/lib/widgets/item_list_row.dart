import 'package:flutter/material.dart';

import '../models/item_price.dart';
import '../theme/app_theme.dart';
import 'item_icon.dart';
import 'sparkline.dart';

/// 전체 목록 화면에서 쓰는 가로형 행 카드.
class ItemListRow extends StatelessWidget {
  final ItemPrice item;
  final VoidCallback onTap;

  const ItemListRow({super.key, required this.item, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final isUp = item.changePct >= 0;
    final changeColor = isUp ? PriceColors.up : PriceColors.down;
    final sign = isUp ? '+' : '';

    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Container(
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(AppTheme.cardRadius),
          boxShadow: AppTheme.cardShadow,
        ),
        child: Material(
          color: colors.surfaceContainerLowest,
          borderRadius: BorderRadius.circular(AppTheme.cardRadius),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: onTap,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(
                children: [
                  ItemIcon(itemCode: item.itemCode, size: 64),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          item.itemName,
                          style: TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.w700,
                            color: colors.onSurface,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          '${item.category} · ${item.unit}',
                          style: TextStyle(
                            fontSize: 12,
                            color: colors.onSurfaceVariant,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Text(
                        '${item.priceKrw.toStringAsFixed(0)}원',
                        style: TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.w700,
                          color: colors.onSurface,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Row(
                        children: [
                          Icon(
                            isUp ? Icons.arrow_drop_up : Icons.arrow_drop_down,
                            size: 16,
                            color: changeColor,
                          ),
                          Text(
                            '$sign${item.changePct.toStringAsFixed(1)}%',
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w500,
                              color: changeColor,
                            ),
                          ),
                        ],
                      ),
                      if (item.history.length >= 2) ...[
                        const SizedBox(height: 6),
                        SizedBox(
                          width: 56,
                          height: 20,
                          child: Sparkline(
                            history: item.history,
                            color: changeColor,
                          ),
                        ),
                      ],
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
