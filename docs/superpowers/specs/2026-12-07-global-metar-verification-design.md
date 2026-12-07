# Design: Global METAR Operational Verification (Approach A)

**Date:** 2026-12-07
**Status:** Draft — awaiting owner approval

## Intent & Scope

Extend PRISMA's Phase 1 operational verification leaderboard (`prisma.verify.run` and `data/leaderboard.json`) from Argentina-only (19 SMN stations) to the full 132-station global network (19 SMN Argentina + 113 METAR global stations across 7 regions), while preserving Argentina's frozen SMN protocol untouched.

## Approaches Considered

1. **Approach A (Selected): Protocol amendment + global verification + batched ERA5 backfill.**
   Document a dated amendment in `docs/EVALUATION_PROTOCOL.md` covering METAR stations: per-station local timezone for persistence, continuous regional METAR aggregation (`observations/metar/<region>/2026/*.parquet`) as daily observation truth, and unadjusted ERA5 climatology (`mean_diff = 0.0`) until ≥ 1 year of METAR-ERA5 overlap exists. Backfill global ERA5 history (`1996-01-01`–`2025-10-31`) in daily quota-safe batches (`era5_batch.py`), starting with batch 1 (`2018-01-01`–`2025-10-31`) today, and publish global `SKILL` metrics on `leaderboard.json`.
   - *Trade-off:* Unlocks all 7 continents on the live map immediately with honest methodological labelling; global climatology lacks aerodrome bias correction initially and grows from 8 years (2018–2025) to 30 years (1996–2025) over 3 daily batches.
2. **Approach B: Persistence-only global verification.**
   Score METAR stations only against persistence (`crpss_vs_climatology = null`).
   - *Trade-off:* Zero Open-Meteo quota needed, but `app/lib/src/station_verification.dart` renders `crpssVsClimatology` on map `SKILL` badges, leaving global stations blank (`—`).
3. **Approach C: Full 30-year ERA5 backfill first, publish after 3 days.**
   Complete all 3 batches (`1996–2025`) before wiring global verification.
   - *Trade-off:* Delays global verification 3 days for marginal climatology sample difference (8 years × 31 days = 248 samples vs 30 years × 31 days = 930 samples).

## Architecture & Key Decisions

1. **Protocol Amendment (`docs/EVALUATION_PROTOCOL.md`):**
   - **Argentina leg unchanged:** The 19 SMN stations keep SMN `regtemp`/`observaciones` precedence, `America/Argentina/Buenos_Aires` persistence, and frozen `results/climatology_adjustment/smn_era5_adjustment.csv`.
   - **Global METAR observation reference:** Daily `t2m_max`/`t2m_min` aggregated via `aggregate_daily_records(..., day_convention="local_calendar")` from `observations/metar/<region>/<year>/<station_id>.parquet` (only `quality_flag == "ok"` used as verification truth; days with `< 18` hours remain missing and are never filled; Port Moresby `AYPY` with 1–3 h/day stays unverified rather than fabricated).
   - **Global issue-date gate:** Same 15-distinct-issue-date gate (`forecasts/` containing global stations since `2026-11-18`: 20 dates archived as of `2026-12-07`); `MIN_SAMPLE = 10` per cell (`insufficient` below 10).
   - **Per-station persistence:** Cutoff uses each station's IANA `timezone` (`America/Argentina/Buenos_Aires` for Argentina; explicit `station["timezone"]` for global stations, propagated in `load_all_regions`).
   - **Global climatology baseline:** ERA5 over `[1996-01-01, today - 400d]` with `adjustment = 0.0` for non-Argentina stations, explicitly flagged in `leaderboard.md` and `leaderboard.json` metadata until 1 full year of METAR-ERA5 overlap enables a frozen adjustment table.
2. **ERA5 Global Baseline Distribution (`baselines/openmeteo-era5-global.parquet` on HF):**
   - `era5_batch.py` backfills `2018-01-01`–`2025-10-31` today (~6,200 weighted calls, within Open-Meteo's 10,000/day limit) and merges with existing `data/raw/openmeteo-era5.parquet` (`2025-11-01`–`2026-12-01`).
   - Mirror the global ERA5 file to Hugging Face (`baselines/openmeteo-era5-global.parquet`) via GitHub Release + `hf-backfill.yml` so `site.yml` runs in CI without hitting Open-Meteo APIs (keeping `baselines/openmeteo-era5.parquet` untouched for Argentina).
   - Subsequent daily batches (`2007-01-01`–`2017-12-31` and `1996-01-01`–`2006-12-31`) update the baseline seamlessly with zero code changes.
3. **Verification Pipeline (`backend/src/prisma/verify/run.py`):**
   - `load_all_regions` propagates regional `timezone` to stations lacking per-station `timezone`.
   - `persistence_value` and `score_pairs` accept per-station `timezone_by_location: Mapping[str, str]`.
   - `climatology_samples` / `score_pairs` support `default_zero_for_missing: bool` (or explicit global zero-adjustment rows / mode) ONLY for non-Argentina METAR stations; Argentina stations continue to raise `ValueError` if any frozen adjustment month is missing.
   - `run_above_gate` scores both Argentina (SMN + adjusted ERA5) and global stations (HF regional METAR + global ERA5), writes combined `results/verification/leaderboard.csv` + `leaderboard_by_issue_hour_stratum.csv` + `leaderboard.md`, and feeds `scripts/export_site_data.py` -> `leaderboard.json`.
4. **App Compatibility (`app/lib/src/station_verification.dart`):**
   - Existing `resolveStationVerificationMetrics()` already indexes `leaderboard.json` cells by exact station `location` name (`t2m_max`, `lead_day = 0`, `ecmwf_ifs025`), showing `+XX%` for verified stations (`n >= 10`), `Insuf.` for `n < 10`, and `—` for unverified (`Port Moresby`). No Flutter schema breaking changes required.

## Non-Goals

- No METAR−ERA5 bias adjustment table yet (requires 365 days of METAR archive).
- No precipitation verification (`2026-11-12` amendment stays in force).
- No global Phase 2 hindcast calibration (remains Argentina-only per owner decision `2026-11-19`).

## Verification Criteria

- Unit/integration tests cover: per-station timezone persistence (Tokyo/LA/Buenos Aires boundaries), strict missing-adjustment error preserved for Argentina while unadjusted `0.0` works for global METAR, HF regional METAR loading inside `run_above_gate`, and clean-CI `export_site_data` producing `132` stations' cells (`131` with data + `Port Moresby` unverified).
- `ruff`, full `pytest`, `flutter test`, and live E2E `export_site_data` pass cleanly.
