import 'dart:convert';

/// Replay only choices that the offline measurement already validated.
/// Energy prices, schedules and scores are never estimated by this server.
class DispatchStudy {
  DispatchStudy(String records)
    : _records = const LineSplitter()
          .convert(records)
          .map((line) => jsonDecode(line) as Map<String, dynamic>)
          .toList(growable: false) {
    final ids = _records.map((r) => r['challenge_digest']).toSet();
    if (ids.contains(null) || ids.length != 180 || _records.length != 180) {
      throw const FormatException('Expected the 180 distinct held-out cases');
    }
  }

  final List<Map<String, dynamic>> _records;
  static const _modes = {'competition', 'without_linear', 'without_both'};
  static const _references = {
    'LinearDispatch',
    'PowerX',
    'central_portfolio',
    'BusinessAsUsual',
    'competition',
  };
  static const _metrics = ['cost', 'peak', 'emissions', 'shed_kwh'];

  List<String> _categories(String key) =>
      _records.map((r) => r[key] as String).toSet().toList()..sort();

  Map<String, Object> compare(Map<String, String> query) {
    final site = query['site'] ?? 'all';
    final condition = query['condition'] ?? 'all';
    final mode = query['mode'] ?? 'competition';
    final reference = query['reference'] ?? 'LinearDispatch';
    final sites = _categories('building');
    final conditions = _categories('kind');
    if (query.keys.any(
          (k) => !{'site', 'condition', 'mode', 'reference'}.contains(k),
        ) ||
        (site != 'all' && !sites.contains(site)) ||
        (condition != 'all' && !conditions.contains(condition)) ||
        !_modes.contains(mode) ||
        !_references.contains(reference)) {
      throw const FormatException('Unknown comparison');
    }

    final selected = _records.where(
      (r) =>
          (site == 'all' || r['building'] == site) &&
          (condition == 'all' || r['kind'] == condition),
    );
    final wins = <String, int>{};
    final pairs = <Map<String, Object>>[];
    int total = 0, feasible = 0, unmet = 0;
    final costs = {for (final k in _metrics) k: 0.0};
    final baseline = {for (final k in _metrics) k: 0.0};
    for (final row in selected) {
      total++;
      final choices = row['choices'] as Map<String, dynamic>;
      final winner = choices[mode] as String?;
      final other = choices[reference] as String?;
      final results = row['rows'] as Map<String, dynamic>;
      if (winner == null || results[winner]['valid'] != true) continue;
      feasible++;
      final plan = results[winner];
      if (plan['shed_kwh'] > 0) unmet++;
      wins.update(winner, (n) => n + 1, ifAbsent: () => 1);
      // A missing reference has no bill or peak to subtract. Never count it as zero.
      if (other == null || results[other]['valid'] != true) continue;
      final comparison = results[other];
      for (final key in _metrics) {
        costs[key] = costs[key]! + (plan[key] as num);
        baseline[key] = baseline[key]! + (comparison[key] as num);
      }
      pairs.add({
        'site': row['building'] as String,
        'condition': row['kind'] as String,
        'id': (row['challenge_digest'] as String).substring(0, 10),
        'winner': winner,
        'reference': other,
        'cost': plan['cost'] as num,
        'delta': (plan['cost'] as num) - (comparison['cost'] as num),
      });
    }
    pairs.sort((a, b) => (a['delta'] as num).compareTo(b['delta'] as num));
    return {
      'provenance': 'offline-synthetic-holdout-v1',
      'sites': sites,
      'conditions': conditions,
      'selection': {
        'site': site,
        'condition': condition,
        'mode': mode,
        'reference': reference,
      },
      'total': total,
      'feasible': feasible,
      'unmet': unmet,
      'paired': pairs.length,
      'wins': wins,
      'means': {
        for (final key in _metrics)
          key: pairs.isEmpty
              ? null
              : {
                  'selected': costs[key]! / pairs.length,
                  'reference': baseline[key]! / pairs.length,
                  'delta': (costs[key]! - baseline[key]!) / pairs.length,
                },
      },
      'pairs': pairs,
    };
  }
}
