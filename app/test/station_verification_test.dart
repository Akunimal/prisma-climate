import 'package:flutter_test/flutter_test.dart';
import 'package:prisma_app/src/data/models.dart';
import 'package:prisma_app/src/station_verification.dart';

void main() {
  group('StationVerificationMetric', () {
    test('verified positive formatting', () {
      const metric = StationVerificationMetric(
        status: StationVerificationStatus.verified,
        crpssVsClimatology: 0.3146,
        nPairs: 13,
        model: 'ecmwf_ifs025',
        variable: 't2m_max',
        leadDay: 0,
      );

      expect(metric.badgeText(), '+31%');
      expect(metric.tooltipText('Bahia Blanca Aero'), contains('+31.5%'));
      expect(metric.tooltipText('Bahia Blanca Aero'), contains('n=13'));
    });

    test('verified negative formatting', () {
      const metric = StationVerificationMetric(
        status: StationVerificationStatus.verified,
        crpssVsClimatology: -0.3786,
        nPairs: 13,
        model: 'ecmwf_ifs025',
        variable: 't2m_max',
        leadDay: 0,
      );

      expect(metric.badgeText(), '-38%');
      expect(metric.tooltipText('Buenos Aires Observatorio'), contains('-37.9%'));
    });

    test('insufficient formatting never fabricates a score', () {
      const metric = StationVerificationMetric(
        status: StationVerificationStatus.insufficient,
        nPairs: 7,
        model: 'ecmwf_ifs025',
        variable: 't2m_max',
        leadDay: 0,
      );

      expect(metric.badgeText(), 'Insuf.');
      expect(metric.tooltipText('Test Station'), contains('Muestra insuficiente (n=7 < 10)'));
    });

    test('noData formatting', () {
      const metric = StationVerificationMetric(
        status: StationVerificationStatus.noData,
      );

      expect(metric.badgeText(), '—');
      expect(metric.tooltipText('Test Station'), contains('Sin datos de verificación'));
    });
  });

  group('resolveStationVerificationMetrics', () {
    test('handles null or empty document gracefully', () {
      expect(resolveStationVerificationMetrics(null), isEmpty);

      const emptyDoc = LeaderboardDocument(
        schemaVersion: '1.0',
        generatedAt: '2026-11-28T00:00:00Z',
        protocol: 'docs/EVALUATION_PROTOCOL.md',
        gate: LeaderboardGate(
          status: 'unlocked',
          requiredIssueDates: 15,
          archivedIssueDates: 15,
          remainingIssueDates: 0,
          open: true,
          operationalLeaderboardPublished: true,
          note: 'Test gate note',
        ),
        cells: [],
      );
      expect(resolveStationVerificationMetrics(emptyDoc), isEmpty);
    });

    test('resolves verified, insufficient, and missing slices accurately', () {
      const doc = LeaderboardDocument(
        schemaVersion: '1.0',
        generatedAt: '2026-11-28T00:00:00Z',
        protocol: 'docs/EVALUATION_PROTOCOL.md',
        gate: LeaderboardGate(
          status: 'unlocked',
          requiredIssueDates: 15,
          archivedIssueDates: 15,
          remainingIssueDates: 0,
          open: true,
          operationalLeaderboardPublished: true,
          note: 'Test gate note',
        ),
        cells: [
          // Station A: Verified with preferred model
          LeaderboardCell(
            location: 'Station A',
            variable: 't2m_max',
            model: 'ecmwf_ifs025',
            leadDay: 0,
            nPairs: 15,
            nMissing: 0,
            insufficient: false,
            crpssVsClimatology: 0.45,
          ),
          // Station B: Insufficient sample size
          LeaderboardCell(
            location: 'Station B',
            variable: 't2m_max',
            model: 'ecmwf_ifs025',
            leadDay: 0,
            nPairs: 6,
            nMissing: 0,
            insufficient: true,
            crpssVsClimatology: null,
          ),
          // Station C: Missing t2m_max lead 0 slice (only has t2m_min)
          LeaderboardCell(
            location: 'Station C',
            variable: 't2m_min',
            model: 'ecmwf_ifs025',
            leadDay: 0,
            nPairs: 15,
            nMissing: 0,
            insufficient: false,
            crpssVsClimatology: 0.60,
          ),
          // Station D: Preferred model absent, fallback to gfs_seamless
          LeaderboardCell(
            location: 'Station D',
            variable: 't2m_max',
            model: 'gfs_seamless',
            leadDay: 0,
            nPairs: 12,
            nMissing: 0,
            insufficient: false,
            crpssVsClimatology: 0.28,
          ),
        ],
      );

      final metrics = resolveStationVerificationMetrics(doc);

      // Station A: verified
      expect(metrics['Station A']?.status, StationVerificationStatus.verified);
      expect(metrics['Station A']?.badgeText(), '+45%');

      // Station B: insufficient
      expect(metrics['Station B']?.status, StationVerificationStatus.insufficient);
      expect(metrics['Station B']?.badgeText(), 'Insuf.');
      expect(metrics['Station B']?.nPairs, 6);

      // Station C: noData for the requested t2m_max slice
      expect(metrics['Station C']?.status, StationVerificationStatus.noData);
      expect(metrics['Station C']?.badgeText(), '—');

      // Station D: fallback model verified
      expect(metrics['Station D']?.status, StationVerificationStatus.verified);
      expect(metrics['Station D']?.model, 'gfs_seamless');
      expect(metrics['Station D']?.badgeText(), '+28%');

      // Unknown station: absent from map
      expect(metrics['Unknown Station'], isNull);
    });
  });
}
