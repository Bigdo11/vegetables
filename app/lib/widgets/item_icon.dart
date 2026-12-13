import 'package:flutter/material.dart';

/// 실사 이미지가 있는 품목 코드 (assets/photos/{code}.png로 준비된 20개).
const Set<String> kItemCodesWithIcon = {
  '111', '112', '141', '142', '151', '152',
  '211', '212', '213', '214', '223', '224',
  '225', '226', '231', '241', '245', '246',
  '247', '258',
};

/// 품목 이미지. 이미지가 없는 품목(과일류 등 추가 예정 카테고리)은
/// 중립적인 자리표시 아이콘을 보여준다.
class ItemIcon extends StatelessWidget {
  final String itemCode;

  /// 고정 정사각형 크기. null이면 부모(예: AspectRatio)가 정해주는
  /// 영역을 그대로 채운다 — 그리드 타일처럼 이미지가 셀을 꽉 채워야
  /// 할 때 쓴다.
  final double? size;
  final BoxFit fit;

  const ItemIcon({
    super.key,
    required this.itemCode,
    this.size = 40,
    this.fit = BoxFit.contain,
  });

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;

    final content = kItemCodesWithIcon.contains(itemCode)
        ? Image.asset('assets/photos/$itemCode.png', fit: fit)
        : Icon(
            Icons.eco_outlined,
            size: (size ?? 40) * 0.8,
            color: colors.outline,
          );

    final resolvedSize = size;
    if (resolvedSize == null) return content;
    return SizedBox(width: resolvedSize, height: resolvedSize, child: content);
  }
}
