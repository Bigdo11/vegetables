import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../models/item_price.dart';

/// 최근 가격 흐름을 보여주는 작은 미니 차트 (축/그리드 없음).
class Sparkline extends StatelessWidget {
  final List<HistoryPoint> history;
  final Color color;

  const Sparkline({super.key, required this.history, required this.color});

  @override
  Widget build(BuildContext context) {
    final spots = <FlSpot>[
      for (var i = 0; i < history.length; i++)
        FlSpot(i.toDouble(), history[i].price),
    ];

    return LineChart(
      LineChartData(
        titlesData: const FlTitlesData(show: false),
        gridData: const FlGridData(show: false),
        borderData: FlBorderData(show: false),
        lineTouchData: const LineTouchData(enabled: false),
        lineBarsData: [
          LineChartBarData(
            spots: spots,
            isCurved: true,
            color: color,
            barWidth: 1.5,
            dotData: const FlDotData(show: false),
          ),
        ],
      ),
    );
  }
}
