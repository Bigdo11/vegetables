import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../models/item_price.dart';
import '../theme/app_theme.dart';
import '../widgets/item_icon.dart';
import '../widgets/prediction_card.dart';

class DetailScreen extends StatefulWidget {
  final ItemPrice item;
  final int? totalItemCount;

  const DetailScreen({super.key, required this.item, this.totalItemCount});

  @override
  State<DetailScreen> createState() => _DetailScreenState();
}

class _DetailScreenState extends State<DetailScreen> {
  int _rangeDays = 90;

  @override
  Widget build(BuildContext context) {
    final item = widget.item;
    final colors = Theme.of(context).colorScheme;
    final isUp = item.changePct >= 0;
    final changeColor = isUp ? PriceColors.up : PriceColors.down;
    final changeContainer = isUp
        ? PriceColors.upContainer
        : PriceColors.downContainer;

    final rangedHistory = item.history.length > _rangeDays
        ? item.history.sublist(item.history.length - _rangeDays)
        : item.history;

    final baseDate = DateTime.tryParse(item.updatedAt) ?? DateTime.now();

    return Scaffold(
      appBar: AppBar(),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                ItemIcon(itemCode: item.itemCode, size: 72),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        item.itemName,
                        style: const TextStyle(
                          fontSize: 22,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      Text(
                        '${item.category} · 전국 평균',
                        style: TextStyle(
                          fontSize: 13,
                          color: colors.onSurfaceVariant,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            // 현재가
            Text.rich(
              TextSpan(
                children: [
                  TextSpan(
                    text: item.priceKrw.toStringAsFixed(0),
                    style: const TextStyle(
                      fontSize: 32,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const TextSpan(text: '원'),
                  TextSpan(
                    text: ' / ${item.unit}',
                    style: TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w500,
                      color: colors.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
              style: const TextStyle(fontSize: 32, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 6,
                  ),
                  decoration: BoxDecoration(
                    color: changeContainer,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        isUp ? Icons.arrow_drop_up : Icons.arrow_drop_down,
                        size: 18,
                        color: changeColor,
                      ),
                      Text(
                        '${isUp ? '+' : ''}${item.changePct.toStringAsFixed(1)}%',
                        style: TextStyle(
                          fontWeight: FontWeight.w700,
                          color: changeColor,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 12),
                Text(
                  '전주 대비',
                  style: TextStyle(color: colors.onSurfaceVariant),
                ),
              ],
            ),
            const SizedBox(height: 24),

            // 가격 추이 차트 카드
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: colors.surfaceContainerLowest,
                borderRadius: BorderRadius.circular(AppTheme.cardRadius),
                boxShadow: AppTheme.cardShadow,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        '가격 추이',
                        style: TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w700,
                          color: colors.onSurface,
                        ),
                      ),
                      _RangeToggle(
                        selectedDays: _rangeDays,
                        onChanged: (d) => setState(() => _rangeDays = d),
                      ),
                    ],
                  ),
                  const SizedBox(height: 16),
                  if (item.history.isEmpty)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 32),
                      child: Center(
                        child: Text(
                          '가격 이력 정보가 없습니다',
                          style: TextStyle(color: colors.onSurfaceVariant),
                        ),
                      ),
                    )
                  else ...[
                    SizedBox(
                      height: 200,
                      child: _HistoryChart(history: rangedHistory),
                    ),
                    const SizedBox(height: 16),
                    _StatsRow(history: rangedHistory),
                  ],
                ],
              ),
            ),
            const SizedBox(height: 24),

            // 예측 정보
            Row(
              children: [
                Icon(Icons.query_stats, color: colors.primary, size: 20),
                const SizedBox(width: 8),
                Text(
                  '가격 예측 정보',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    color: colors.onSurface,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: PredictionCard(
                    label: '7일 후',
                    targetDate: _formatDate(baseDate.add(const Duration(days: 7))),
                    prediction: item.predictions?['7d'],
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: PredictionCard(
                    label: '14일 후',
                    targetDate: _formatDate(baseDate.add(const Duration(days: 14))),
                    prediction: item.predictions?['14d'],
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: PredictionCard(
                    label: '30일 후',
                    targetDate: _formatDate(baseDate.add(const Duration(days: 30))),
                    prediction: item.predictions?['30d'],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 24),
            _ModelInfoCard(totalItemCount: widget.totalItemCount),
          ],
        ),
      ),
    );
  }
}

String _formatDate(DateTime d) {
  return '${d.month.toString().padLeft(2, '0')}.${d.day.toString().padLeft(2, '0')}';
}

class _RangeToggle extends StatelessWidget {
  final int selectedDays;
  final ValueChanged<int> onChanged;

  const _RangeToggle({required this.selectedDays, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    const options = [30, 90];

    return Container(
      decoration: BoxDecoration(
        color: colors.surfaceContainer,
        borderRadius: BorderRadius.circular(8),
      ),
      padding: const EdgeInsets.all(2),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: options.map((d) {
          final selected = d == selectedDays;
          return InkWell(
            onTap: () => onChanged(d),
            borderRadius: BorderRadius.circular(6),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
              decoration: BoxDecoration(
                color: selected ? colors.surface : Colors.transparent,
                borderRadius: BorderRadius.circular(6),
              ),
              child: Text(
                '$d일',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: selected ? colors.onSurface : colors.onSurfaceVariant,
                ),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }
}

class _StatsRow extends StatelessWidget {
  final List<HistoryPoint> history;

  const _StatsRow({required this.history});

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;

    var maxPoint = history.first;
    var minPoint = history.first;
    var sum = 0.0;
    for (final p in history) {
      if (p.price > maxPoint.price) maxPoint = p;
      if (p.price < minPoint.price) minPoint = p;
      sum += p.price;
    }
    final avg = sum / history.length;

    Widget stat(String label, String value, String? sub) {
      return Expanded(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              label,
              style: TextStyle(fontSize: 11, color: colors.onSurfaceVariant),
            ),
            const SizedBox(height: 2),
            Text(
              value,
              style: TextStyle(
                fontSize: 14,
                fontWeight: FontWeight.w700,
                color: colors.onSurface,
              ),
            ),
            if (sub != null)
              Text(
                sub,
                style: TextStyle(fontSize: 10, color: colors.outline),
              ),
          ],
        ),
      );
    }

    return Row(
      children: [
        stat('최고가', '${maxPoint.price.toStringAsFixed(0)}원', maxPoint.date),
        stat('최저가', '${minPoint.price.toStringAsFixed(0)}원', minPoint.date),
        stat('평균가', '${avg.toStringAsFixed(0)}원', null),
      ],
    );
  }
}

class _ModelInfoCard extends StatelessWidget {
  final int? totalItemCount;

  const _ModelInfoCard({required this.totalItemCount});

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: colors.surfaceContainerLowest,
        borderRadius: BorderRadius.circular(AppTheme.cardRadius),
        boxShadow: AppTheme.cardShadow,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(Icons.info_outline, size: 16, color: colors.onSurfaceVariant),
              const SizedBox(width: 6),
              Text(
                '예측 모델 정보',
                style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  color: colors.onSurfaceVariant,
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            'LightGBM · XGBoost 앙상블 모델'
            '${totalItemCount != null ? ' · 전체 $totalItemCount개 품목' : ''}',
            style: TextStyle(fontSize: 12, color: colors.onSurfaceVariant),
          ),
        ],
      ),
    );
  }
}

class _HistoryChart extends StatelessWidget {
  final List<HistoryPoint> history;

  const _HistoryChart({required this.history});

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final spots = <FlSpot>[
      for (var i = 0; i < history.length; i++)
        FlSpot(i.toDouble(), history[i].price),
    ];
    final lastIndex = (history.length - 1).toDouble();

    return LineChart(
      LineChartData(
        titlesData: FlTitlesData(
          show: true,
          topTitles: const AxisTitles(),
          rightTitles: const AxisTitles(),
          leftTitles: const AxisTitles(),
          bottomTitles: AxisTitles(
            sideTitles: SideTitles(
              showTitles: true,
              reservedSize: 24,
              interval: lastIndex > 0 ? lastIndex / 3 : 1,
              getTitlesWidget: (value, meta) {
                final index = value.round().clamp(0, history.length - 1);
                final date = DateTime.tryParse(history[index].date);
                final label = date == null ? '' : _formatDate(date);
                return Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    label,
                    style: TextStyle(
                      fontSize: 11,
                      color: colors.onSurfaceVariant,
                    ),
                  ),
                );
              },
            ),
          ),
        ),
        gridData: FlGridData(
          show: true,
          drawVerticalLine: false,
          horizontalInterval:
              (spots.map((s) => s.y).reduce((a, b) => a > b ? a : b) -
                  spots.map((s) => s.y).reduce((a, b) => a < b ? a : b)) /
                  4 +
              1,
          getDrawingHorizontalLine: (value) =>
              FlLine(color: colors.outlineVariant, strokeWidth: 1),
        ),
        borderData: FlBorderData(show: false),
        lineTouchData: LineTouchData(
          touchTooltipData: LineTouchTooltipData(
            getTooltipColor: (_) => colors.inverseSurface,
            getTooltipItems: (touchedSpots) => touchedSpots.map((spot) {
              final index = spot.x.round().clamp(0, history.length - 1);
              final date = DateTime.tryParse(history[index].date);
              final label = date == null ? '' : _formatDate(date);
              return LineTooltipItem(
                '$label\n${spot.y.toStringAsFixed(0)}원',
                TextStyle(
                  color: colors.onInverseSurface,
                  fontWeight: FontWeight.w600,
                  fontSize: 12,
                ),
              );
            }).toList(),
          ),
        ),
        lineBarsData: [
          LineChartBarData(
            spots: spots,
            isCurved: true,
            color: colors.primary,
            barWidth: 3,
            dotData: const FlDotData(show: false),
            belowBarData: BarAreaData(
              show: true,
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [
                  colors.primary.withValues(alpha: 0.25),
                  colors.primary.withValues(alpha: 0.0),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
