const String kPrismaTileUrlTemplate = String.fromEnvironment(
  'PRISMA_TILE_URL',
  defaultValue: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
);

const String kPrismaTileAttribution = '\u00a9 OpenStreetMap contributors';

const String kPrismaTileUserAgent = 'prisma_climate';

const String kPrismaGibsLayer = 'VIIRS_NOAA20_CorrectedReflectance_TrueColor';
const String kPrismaGibsTileMatrixSet = 'GoogleMapsCompatible_Level9';
const String kPrismaGibsFormat = 'jpg';
const int kPrismaGibsMaxNativeZoom = 9;
const int kPrismaGibsSafetyOffsetHours = 30;
const int kPrismaGibsMaxFallbackDays = 1;
final DateTime kPrismaGibsMinArchiveDate = DateTime.utc(2015, 11, 24);
const String kPrismaGibsAttribution = 'NASA GIBS / EOSDIS';
const String kPrismaGibsAttributionUrl = 'https://gibs.earthdata.nasa.gov/';
const String kPrismaGibsUrlOverride = String.fromEnvironment(
  'PRISMA_GIBS_TILE_URL',
  defaultValue: '',
);

/// A single NASA GIBS WMTS imagery candidate (layer identifier + extra day offset).
class GibsLayerCandidate {
  const GibsLayerCandidate({
    required this.layer,
    this.extraDaysBack = 0,
  });

  final String layer;
  final int extraDaysBack;
}

/// Ordered fallback sequence across active polar-orbiting TrueColor missions.
///
/// VIIRS_SNPP_CorrectedReflectance_TrueColor stopped updating in GIBS on
/// 2026-11-02; NOAA-20, NOAA-21 and MODIS Aqua remain active.
const List<GibsLayerCandidate> kPrismaGibsCandidates = [
  GibsLayerCandidate(layer: kPrismaGibsLayer, extraDaysBack: 0),
  GibsLayerCandidate(layer: kPrismaGibsLayer, extraDaysBack: 1),
  GibsLayerCandidate(
    layer: 'VIIRS_NOAA21_CorrectedReflectance_TrueColor',
    extraDaysBack: 0,
  ),
  GibsLayerCandidate(
    layer: 'VIIRS_NOAA21_CorrectedReflectance_TrueColor',
    extraDaysBack: 1,
  ),
  GibsLayerCandidate(
    layer: 'MODIS_Aqua_CorrectedReflectance_TrueColor',
    extraDaysBack: 1,
  ),
];

/// Resolves the target UTC date string (YYYY-MM-DD) for NASA GIBS TrueColor imagery.
///
/// VIIRS polar orbits require ~24 hours to sweep all longitudes plus ~3-5 hours
/// of processing latency. A safety offset of 30 hours ensures that between 00:00 and
/// 05:59 UTC date D-2 is fetched, and from 06:00 UTC onward date D-1 is fetched,
/// avoiding partial strips or 404 tile errors.
String resolveGibsDate([DateTime? now, int extraDaysBack = 0]) {
  final utcNow = (now ?? DateTime.now()).toUtc();
  final safeExtraDays = extraDaysBack < 0 ? 0 : extraDaysBack;
  var target = utcNow.subtract(
    Duration(hours: kPrismaGibsSafetyOffsetHours + (safeExtraDays * 24)),
  );
  if (target.isBefore(kPrismaGibsMinArchiveDate)) {
    target = kPrismaGibsMinArchiveDate;
  }
  final year = target.year.toString().padLeft(4, '0');
  final month = target.month.toString().padLeft(2, '0');
  final day = target.day.toString().padLeft(2, '0');
  return '$year-$month-$day';
}

/// Constructs the WMTS tile URL template for NASA GIBS EPSG:3857 TrueColor.
/// Note WMTS coordinate order: {z}/{y}/{x}.
String buildGibsTileUrlTemplate({
  DateTime? now,
  int extraDaysBack = 0,
  String layer = kPrismaGibsLayer,
}) {
  final date = resolveGibsDate(now, extraDaysBack);
  if (kPrismaGibsUrlOverride.isNotEmpty) {
    return kPrismaGibsUrlOverride
        .replaceAll('{date}', date)
        .replaceAll('{layer}', layer);
  }
  return 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/$layer/default/$date/$kPrismaGibsTileMatrixSet/{z}/{y}/{x}.$kPrismaGibsFormat';
}
