import 'data/models.dart';

/// Operational verification status of a station under the evaluation protocol.
enum StationVerificationStatus {
  /// Verified cell with sufficient samples (n_pairs >= 10) and valid CRPSS.
  verified,

  /// Station has evaluation data but sample size is below threshold (n_pairs < 10).
  insufficient,

  /// Station has no operational verification cells for the requested slice.
  noData,
}

/// A resolved verification metric for a station marker.
class StationVerificationMetric {
  const StationVerificationMetric({
    required this.status,
    this.crpssVsClimatology,
    this.crpssVsPersistence,
    this.crpsRaw,
    this.nPairs = 0,
    this.model = 'ecmwf_ifs025',
    this.variable = 't2m_max',
    this.leadDay = 0,
  });

  final StationVerificationStatus status;
  final double? crpssVsClimatology;
  final double? crpssVsPersistence;
  final double? crpsRaw;
  final int nPairs;
  final String model;
  final String variable;
  final int leadDay;

  /// Compact text for map marker badges.
  String badgeText() {
    switch (status) {
      case StationVerificationStatus.verified:
        if (crpssVsClimatology == null) return '—';
        final pct = (crpssVsClimatology! * 100).round();
        return pct >= 0 ? '+$pct%' : '$pct%';
      case StationVerificationStatus.insufficient:
        return 'Insuf.';
      case StationVerificationStatus.noData:
        return '—';
    }
  }

  /// Informative tooltip message with full metadata.
  String tooltipText(String stationName) {
    switch (status) {
      case StationVerificationStatus.verified:
        final crpssStr = crpssVsClimatology != null
            ? (crpssVsClimatology! >= 0
                ? '+${(crpssVsClimatology! * 100).toStringAsFixed(1)}%'
                : '${(crpssVsClimatology! * 100).toStringAsFixed(1)}%')
            : '—';
        return '$stationName · CRPSS vs Climatology: $crpssStr ($model, $variable, lead $leadDay, n=$nPairs)';
      case StationVerificationStatus.insufficient:
        return '$stationName · Muestra insuficiente (n=$nPairs < 10) para $variable lead $leadDay';
      case StationVerificationStatus.noData:
        return '$stationName · Sin datos de verificación operativa';
    }
  }
}

/// Indexes and resolves deterministic verification metrics for each station location.
///
/// Canonical slice:
/// - variable: [variable] (default: 't2m_max')
/// - leadDay: [leadDay] (default: 0)
/// - preferredModel: [preferredModel] (default: 'ecmwf_ifs025', fallback: any valid model)
///
/// Missing cells, insufficient samples, and gaps are represented explicitly.
/// Never interpolates or fabricates values across neighboring stations.
Map<String, StationVerificationMetric> resolveStationVerificationMetrics(
  LeaderboardDocument? document, {
  String variable = 't2m_max',
  int leadDay = 0,
  String preferredModel = 'ecmwf_ifs025',
}) {
  if (document == null || document.cells.isEmpty) {
    return const {};
  }

  // Group cells by location
  final Map<String, List<LeaderboardCell>> byLocation = {};
  for (final cell in document.cells) {
    byLocation.putIfAbsent(cell.location, () => []).add(cell);
  }

  final Map<String, StationVerificationMetric> result = {};

  for (final entry in byLocation.entries) {
    final location = entry.key;
    final cells = entry.value;

    // Filter to the requested variable and lead day
    final matchingSlice = cells
        .where((c) => c.variable == variable && c.leadDay == leadDay)
        .toList();

    if (matchingSlice.isEmpty) {
      result[location] = const StationVerificationMetric(
        status: StationVerificationStatus.noData,
      );
      continue;
    }

    // Try preferred model first, then fallback to first available model for that slice
    final target = matchingSlice.firstWhere(
      (c) => c.model == preferredModel,
      orElse: () => matchingSlice.first,
    );

    if (target.insufficient) {
      result[location] = StationVerificationMetric(
        status: StationVerificationStatus.insufficient,
        nPairs: target.nPairs,
        model: target.model,
        variable: target.variable,
        leadDay: target.leadDay,
        crpsRaw: target.crpsRaw,
      );
    } else if (target.crpssVsClimatology != null) {
      result[location] = StationVerificationMetric(
        status: StationVerificationStatus.verified,
        crpssVsClimatology: target.crpssVsClimatology,
        crpssVsPersistence: target.crpssVsPersistence,
        crpsRaw: target.crpsRaw,
        nPairs: target.nPairs,
        model: target.model,
        variable: target.variable,
        leadDay: target.leadDay,
      );
    } else {
      result[location] = StationVerificationMetric(
        status: StationVerificationStatus.insufficient,
        nPairs: target.nPairs,
        model: target.model,
        variable: target.variable,
        leadDay: target.leadDay,
      );
    }
  }

  return result;
}
