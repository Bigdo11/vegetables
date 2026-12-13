import 'package:flutter/material.dart';

import '../models/item_price.dart';
import '../theme/app_theme.dart';
import '../widgets/item_list_row.dart';
import 'detail_screen.dart';

class HomeScreen extends StatefulWidget {
  final Stream<List<ItemPrice>> Function() itemsStreamProvider;

  const HomeScreen({super.key, required this.itemsStreamProvider});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  String _searchQuery = '';

  late Stream<List<ItemPrice>> _stream = widget.itemsStreamProvider();

  void _retry() {
    setState(() => _stream = widget.itemsStreamProvider());
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            const Text('배추도사 무도사'),
            const Spacer(),
            Image.asset(
              'assets/logo/slogan.png',
              height: 48,
              fit: BoxFit.contain,
            ),
          ],
        ),
      ),
      body: _buildHome(context),
    );
  }

  Widget _buildHome(BuildContext context) {
    return Column(
      children: [
        _SearchBar(
          query: _searchQuery,
          onChanged: (q) => setState(() => _searchQuery = q),
        ),
        Expanded(
          child: StreamBuilder<List<ItemPrice>>(
            stream: _stream,
            builder: (context, snapshot) {
              if (snapshot.hasError) {
                return _ErrorView(onRetry: _retry);
              }
              if (!snapshot.hasData) {
                return const Center(child: CircularProgressIndicator());
              }
              final items = snapshot.data!;
              final query = _searchQuery.trim();
              final filtered = query.isEmpty
                  ? items
                  : items
                        .where((i) => i.itemName.contains(query))
                        .toList();
              if (filtered.isEmpty) {
                return _EmptyView(
                  message: items.isEmpty ? '데이터가 아직 없습니다' : '검색 결과가 없습니다',
                );
              }
              return ListView.builder(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
                itemCount: filtered.length + 1,
                itemBuilder: (context, index) {
                  if (index == 0) {
                    return Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: _LastUpdatedRow(items: items),
                    );
                  }
                  final item = filtered[index - 1];
                  return ItemListRow(
                    item: item,
                    onTap: () {
                      Navigator.of(context).push(
                        MaterialPageRoute(
                          builder: (_) => DetailScreen(
                            item: item,
                            totalItemCount: items.length,
                          ),
                        ),
                      );
                    },
                  );
                },
              );
            },
          ),
        ),
      ],
    );
  }
}

class _LastUpdatedRow extends StatelessWidget {
  final List<ItemPrice> items;

  const _LastUpdatedRow({required this.items});

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final latest = items
        .map((i) => i.updatedAt)
        .fold<String?>(
          null,
          (acc, d) => acc == null || d.compareTo(acc) > 0 ? d : acc,
        );

    return Row(
      children: [
        Icon(Icons.schedule, size: 14, color: colors.onSurfaceVariant),
        const SizedBox(width: 4),
        Text(
          '마지막 업데이트: ${latest ?? '-'}',
          style: TextStyle(fontSize: 12, color: colors.onSurfaceVariant),
        ),
      ],
    );
  }
}

class _SearchBar extends StatefulWidget {
  final String query;
  final ValueChanged<String> onChanged;

  const _SearchBar({required this.query, required this.onChanged});

  @override
  State<_SearchBar> createState() => _SearchBarState();
}

class _SearchBarState extends State<_SearchBar> {
  late final _controller = TextEditingController(text: widget.query);

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
      child: Container(
        decoration: BoxDecoration(
          color: colors.surfaceContainerLowest,
          borderRadius: BorderRadius.circular(999),
          boxShadow: AppTheme.cardShadow,
        ),
        child: TextField(
          controller: _controller,
          onChanged: widget.onChanged,
          style: TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.w500,
            color: colors.onSurface,
          ),
          decoration: InputDecoration(
            hintText: '품목 검색',
            hintStyle: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w500,
              color: colors.onSurfaceVariant,
            ),
            prefixIcon: Icon(Icons.search, color: colors.onSurfaceVariant),
            suffixIcon: widget.query.isEmpty
                ? null
                : IconButton(
                    icon: Icon(Icons.close, color: colors.onSurfaceVariant),
                    onPressed: () {
                      _controller.clear();
                      widget.onChanged('');
                    },
                  ),
            border: InputBorder.none,
            contentPadding: const EdgeInsets.symmetric(vertical: 14),
          ),
        ),
      ),
    );
  }
}

class _EmptyView extends StatelessWidget {
  final String message;

  const _EmptyView({required this.message});

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          CircleAvatar(
            radius: 32,
            backgroundColor: colors.surfaceContainerHigh,
            child: Icon(Icons.search_off, color: colors.outline, size: 32),
          ),
          const SizedBox(height: 16),
          Text(message, style: TextStyle(color: colors.onSurfaceVariant)),
        ],
      ),
    );
  }
}

class _ErrorView extends StatelessWidget {
  final VoidCallback onRetry;

  const _ErrorView({required this.onRetry});

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          CircleAvatar(
            radius: 32,
            backgroundColor: colors.errorContainer,
            child: Icon(Icons.cloud_off, color: colors.error, size: 32),
          ),
          const SizedBox(height: 16),
          Text(
            '데이터를 불러오지 못했습니다',
            style: TextStyle(color: colors.onSurfaceVariant),
          ),
          const SizedBox(height: 16),
          FilledButton.icon(
            onPressed: onRetry,
            icon: const Icon(Icons.refresh),
            label: const Text('다시 시도'),
          ),
        ],
      ),
    );
  }
}
