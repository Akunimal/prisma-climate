# Global METAR Operational Verification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend Phase 1 operational verification (`prisma.verify.run` and `site.yml` -> `leaderboard.json`) to score all 113 global METAR stations alongside the 19 SMN Argentina stations under a dated protocol amendment, backed by a batched ERA5 historical baseline mirrored on Hugging Face.

**Architecture:** Propagate per-station IANA timezones in `load_all_regions()`, parameterize `persistence_value()` and `score_pairs()` by station timezone and region adjustment mode (strict frozen table for Argentina; unadjusted `0.0` for non-Argentina METAR), and combine SMN observations with HF regional METAR daily aggregations (`quality_flag == "ok"`). Backfill `2018-01-01`–`2025-10-31` global ERA5 today via `era5_batch.py` (batch 1 of 3) and publish `baselines/openmeteo-era5-global.parquet` via GitHub Release + `hf-backfill.yml`.

**Tech Stack:** Python 3.12, pandas, numpy, pyarrow, pytest, ruff, Hugging Face Hub (`huggingface_hub`), Open-Meteo Archive API, GitHub Actions.

**Spec:** [2026-12-07-global-metar-verification-design.md](../specs/2026-12-07-global-metar-verification-design.md)

## Global Constraints

- Argentina's 19 SMN stations MUST retain frozen `smn_era5_adjustment.csv` behavior (missing month raises `ValueError`), `America/Argentina/Buenos_Aires` persistence, and `regtemp` > `observaciones` precedence.
- Non-Argentina METAR stations MUST use `station["timezone"]` for persistence cutoff, `quality_flag == "ok"` daily METAR observations only, and `0.0` ERA5 climatology adjustment with explicit disclosure in `leaderboard.md` and `leaderboard.json`.
- Precipitation remains unverified (`2026-11-12` amendment).
- `MIN_SAMPLE = 10` per `(location, variable, model, lead_day)` cell (`insufficient` below 10); zero spatial interpolation or imputation across stations.
- All unit/integration tests MUST remain 100% offline with zero live network or Hugging Face writes.

## Review Focus

- **Argentina missing-adjustment strictness:** `score_pairs` and `climatology_samples` must still raise `ValueError` if an Argentina station lacks a frozen adjustment month, while non-Argentina METAR stations default to `0.0`.
- **Per-station timezone boundary crossing:** Persistence cutoff for `Tokyo Haneda` (`Asia/Tokyo`) vs `Los Angeles International` (`America/Los_Angeles`) at the same UTC `issue_time` (`15:00Z`) resolves different local calendar dates.
- **Suspect METAR exclusion:** METAR rows with `quality_flag == "suspect"` must never enter `pair_forecasts_observations` or persistence.
- **Disjoint SMN/METAR station names & clean-workspace tests:** Single-region synthetic workspaces (`_e2e_workspace`) with zero METAR paths on HF must continue to produce identical Argentina-only metrics.
- **CI ERA5 baseline loading without 429:** `load_era5_reference` must load `baselines/openmeteo-era5-global.parquet` (or `baselines/openmeteo-era5.parquet`) from HF when local `data/raw/openmeteo-era5.parquet` is absent.

---

### Task 1: Propagate Per-Station Timezone in `load_all_regions()`

**Files:**
- Modify: `backend/src/prisma/ingest/base.py:112-126`
- Test: `backend/tests/test_regions.py`

**Interfaces:**
- Produces: `load_all_regions(root: Path) -> dict[str, Any]` where every station dict carries `"timezone"` (its own or its region's IANA timezone).

- [ ] **Step 1: Write the failing test in `backend/tests/test_regions.py`**

```python
def test_load_all_regions_propagates_timezone_to_every_station() -> None:
    global_reg = load_all_regions(ROOT)
    assert len(global_reg["stations"]) == 132
    missing = [s["name"] for s in global_reg["stations"] if not s.get("timezone")]
    assert missing == []
    ar_station = next(s for s in global_reg["stations"] if s.get("region") == "argentina")
    assert ar_station["timezone"] == "America/Argentina/Cordoba"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run --project backend pytest backend/tests/test_regions.py -k "propagates_timezone" -v`
Expected: FAIL (`assert ['La Quiaca Observatorio', ...] == []`).

- [ ] **Step 3: Implement timezone propagation in `backend/src/prisma/ingest/base.py`**

In `load_all_regions`, add `st_copy.setdefault("timezone", reg.get("timezone"))` alongside `st_copy.setdefault("region", reg.get("id"))`.

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run --project backend pytest backend/tests/test_regions.py -v`
Expected: PASS.

---

### Task 2: Per-Station Timezone Persistence & Unadjusted Global Climatology in `prisma.verify.run`

**Files:**
- Modify: `backend/src/prisma/verify/run.py:185-450`
- Test: `backend/tests/test_verify_run.py`

**Interfaces:**
- Consumes: `load_all_regions(root)` station `"timezone"` and `"region"`.
- Produces:
  - `persistence_value(observations, location, variable, issue_time, *, tz_name: str = LOCAL_TZ) -> float`
  - `climatology_samples(..., allow_missing_adjustment: bool = False) -> np.ndarray`
  - `score_pairs(..., timezone_by_location: Mapping[str, str] | None = None, unadjusted_locations: set[str] | None = None) -> pd.DataFrame`

- [ ] **Step 1: Write failing tests in `backend/tests/test_verify_run.py`**

Add three tests covering Review Focus items 1 & 2:
1. `test_persistence_value_uses_station_local_timezone`: `issue_time = "2026-11-25T16:00:00Z"` -> `Asia/Tokyo` (`2026-11-26` local -> target `2026-11-25`), `America/Los_Angeles` (`2026-11-25` local -> target `2026-11-24`).
2. `test_score_pairs_allows_unadjusted_global_locations_but_strict_for_argentina`:
   - Station in `unadjusted_locations` with empty `adjustment` table scores climatology with `0.0` shift.
   - Station NOT in `unadjusted_locations` (Argentina) with empty `adjustment` raises `ValueError("no frozen adjustment")`.
3. `test_score_pairs_uses_timezone_by_location_for_persistence`: two stations scored in one `score_pairs` call at `2026-11-25T16:00:00Z` pick their respective local `target_day` persistence values.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --project backend pytest backend/tests/test_verify_run.py -k "uses_station_local_timezone or unadjusted_global_locations or uses_timezone_by_location" -v`
Expected: FAIL (`TypeError` for unexpected keyword arguments).

- [ ] **Step 3: Implement per-station timezone and `unadjusted_locations` in `backend/src/prisma/verify/run.py`**

- Add `tz_name: str = LOCAL_TZ` parameter to `persistence_value()` (using `ZoneInfo` / `tz_convert(tz_name)`).
- Add `allow_missing_adjustment: bool = False` to `climatology_samples()` (if `True`, fill missing adjustment entries with `0.0`; if `False`, keep `ValueError`).
- Add `timezone_by_location: Mapping[str, str] | None = None` and `unadjusted_locations: set[str] | None = None` to `score_pairs()`:
  - In persistence lookup: resolve `tz_name = (timezone_by_location or {}).get(str(location), LOCAL_TZ)`.
  - In climatology adjustment lookup: if `unadjusted_locations` contains `str(location)`, use `0.0` for any month absent from `adj_map`; otherwise keep strict `ValueError`.

- [ ] **Step 4: Run `test_verify_run.py` to verify all pass**

Run: `uv run --project backend pytest backend/tests/test_verify_run.py -v`
Expected: PASS.

---

### Task 3: Wire Global METAR Observations & Global ERA5 Baseline into `run_above_gate` + Protocol Amendment

**Files:**
- Modify: `backend/src/prisma/verify/run.py` (`HF_GLOBAL_ERA5_REL`, `load_era5_reference`, `run_above_gate`, `write_results`)
- Modify: `backend/src/prisma/verify/leaderboard_doc.py` (protocol/global note when global cells present)
- Modify: `docs/EVALUATION_PROTOCOL.md` (add `### 2026-12-07 — Global METAR operational verification` amendment)
- Test: `backend/tests/test_verify_run.py`, `backend/tests/test_verify_gate_drill.py`

**Interfaces:**
- Consumes: `load_metar_from_hf` from `prisma.report.metar_discrepancies`, `load_all_regions` from `prisma.ingest.base`, `load_era5_reference`.
- Produces: Combined SMN + `ok`-only METAR verification across all active regions in `run_above_gate`.

- [ ] **Step 1: Write failing tests in `backend/tests/test_verify_run.py` & `test_verify_gate_drill.py`**

1. `test_run_above_gate_scores_global_metar_stations_and_excludes_suspect` (`test_verify_run.py`):
   - Workspace has `configs/regions/argentina.yaml` (`Alfa`) and `configs/regions/asia.yaml` (`Beta`, `Asia/Tokyo`).
   - Listing includes `forecasts/...` (both `Alfa` and `Beta`), SMN zips for `Alfa`, and `observations/metar/asia/2026/beta.parquet` with `ok` days and one `suspect` day (`< 20` h or outside peak window).
   - `baselines/openmeteo-era5-global.parquet` holds ERA5 for both `Alfa` and `Beta`; `smn_era5_adjustment.csv` only has `Alfa`.
   - Assert `run_above_gate` scores both `Alfa` (adjusted) and `Beta` (`0.0` adjustment, `Asia/Tokyo` persistence), excludes `Beta`'s `suspect` day, and mentions global unadjusted climatology in `leaderboard.md`.
2. `test_export_site_data_includes_global_metar_cells` (`test_verify_gate_drill.py`):
   - Clean CI workspace with `argentina.yaml` + `asia.yaml` + `baselines/openmeteo-era5-global.parquet` + `observations/metar/asia/2026/beta.parquet` verifies `leaderboard.json` exposes both stations cleanly.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --project backend pytest backend/tests/test_verify_run.py backend/tests/test_verify_gate_drill.py -k "global_metar" -v`
Expected: FAIL (`Beta` not scored / global ERA5 not loaded).

- [ ] **Step 3: Implement global METAR & ERA5 wiring in `run.py`, `leaderboard_doc.py`, and document amendment in `docs/EVALUATION_PROTOCOL.md`**

- In `run.py`:
  - Add `HF_GLOBAL_ERA5_REL = "baselines/openmeteo-era5-global.parquet"`.
  - In `load_era5_reference`: prefer local `ERA5_REL`; else if `HF_GLOBAL_ERA5_REL` in `hf_paths`, download it; else if `HF_ERA5_REL` in `hf_paths`, download it; else `_default_fetch_era5`.
  - In `run_above_gate`: load `all_regions = load_all_regions(root)` alongside `ar_region = load_region(root / REGION_REL)`. Build `ar_locations = {str(s["name"]) for s in ar_region["stations"]}`, `all_locations = {str(s["name"]) for s in all_regions["stations"]}`, `timezone_by_location` (mapping Argentina stations to `LOCAL_TZ` and global stations to `station.get("timezone", LOCAL_TZ)`), and `unadjusted_locations = all_locations - ar_locations`.
  - Filter `forecasts` by `all_locations`.
  - Build `smn_obs, product_diffs = observations_long(payload_frames, ar_region, catalogue)`.
  - If any `observations/metar/` regional `.parquet` exists in `paths`, call `load_metar_from_hf(global_stations, list_files=lambda: paths, download=fetch, repo=repo)`, filter `quality_flag == "ok"` and `["location", "variable", "time", "value"]`, and concat with `smn_obs` (`drop_duplicates(["location", "variable", "time"], keep="first")`).
  - Pass `timezone_by_location` and `unadjusted_locations` to `score_pairs`.
  - Update `write_results` Markdown note to document global METAR reference (`quality_flag == ok`) and unadjusted ERA5 climatology (`mean_diff = 0.0`) when global cells are scored.
- Append dated amendment `### 2026-12-07 — Global METAR operational verification` to `docs/EVALUATION_PROTOCOL.md`.

- [ ] **Step 4: Run full `ruff`, `pytest`, and `flutter test`**

Run:
- `uv run --project backend ruff check backend/src backend/tests scripts backend/scripts`
- `uv run --project backend pytest -q`
- `flutter test` (under `app/`)
Expected: All checks pass.

---

### Task 4: Backfill Global ERA5 Batch 1 (`2018-01-01`–`2025-10-31`) & Mirror to Hugging Face

**Files:**
- Modify: `.github/workflows/hf-backfill.yml` (add/update job or release asset check for `baselines/openmeteo-era5-global.parquet`)

- [ ] **Step 1: Run `era5_batch.py` for batch 1 (`2018-01-01`–`2025-10-31`)**

Run: `uv run --project backend python -m prisma.ingest.era5_batch --scope global --start-date 2018-01-01 --end-date 2025-10-31 --sleep-seconds 2.5`
Expected: `status: completed`, merged into `data/raw/openmeteo-era5.parquet` (`132` locations, `2018-01-01`–`2026-12-01` for global, `1996-01-01`–`2026-11-05` for Argentina).

- [ ] **Step 2: Publish `baseline-era5-global` GitHub Release and mirror via `hf-backfill.yml`**

- Create/upload `data/raw/openmeteo-era5.parquet` (or global+AR merged parquet) to Release `baseline-era5-global` with pinned sha256.
- Add `era5_global_baseline` job in `.github/workflows/hf-backfill.yml` mirroring to `baselines/openmeteo-era5-global.parquet` (with `--replace` or versioned sha256 verification).

- [ ] **Step 3: Refresh Graphify, commit, push, run `hf-backfill.yml`, run `site.yml`, and verify live `leaderboard.json`**

- Run `graphify update .`, commit, and push to `main`.
- Trigger `hf-backfill.yml` and wait for `success`.
- Trigger `site.yml` and verify `https://akunimal.github.io/prisma-climate/data/leaderboard.json` publishes `131+` stations across all 8 regions with `operational_leaderboard_published == true`.
