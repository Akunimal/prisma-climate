# Global Hindcast Full Download & Evaluation Plan (`localday-tz-v1`)

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Download the full 1-year global GEFS hindcast (`2025-11-11` → `2026-11-10`, `leads = 1, 3, 7, 10, 14`, `31` members, `132` stations) into `data/cache/hindcast/gefs_tmax_global.parquet`, run the rolling-45 Phase 2 global CRPSS evaluation (`results/hindcast_global/`), and audit whether global calibration passes the `CRPSS > 0` gate — **without** touching frozen Argentina `v0.1.0`/`v0.3.0` outputs or `data/skill.json`.

**Architecture:** Harden the existing `prisma.hindcast.gefs` and `prisma.calibrate.run_crpss` download path first (tiny, surgical, TDD edits: prefer `modern_ap5` for post-2020-09-23 dates to eliminate ~390k wasted 404 probes, atomic Parquet checkpoint writes, optional `--start` / `--end` / `--workers` flags for resumable staged downloads), then execute the fetch in staged lead/month batches with `--fetch-only`, then run full `rolling-45` scoring.

**Tech Stack:** Python 3 (`uv`, `cfgrib`/`eccodes`, `pandas`, `numpy`, `pyarrow`, `pytest`, `ruff`), NOAA GEFS PDS S3 (`https://noaa-gefs-pds.s3.amazonaws.com`), PowerShell 5.1 (Windows; use `;` instead of `&&`).

**Spec / Source of Truth:** `docs/design/HINDCAST.md` §11 (`localday-tz-v1`), `docs/EVALUATION_PROTOCOL.md` amendment `2026-12-09`.

## Scale & Baseline (Verified 2026-12-18)

| Item | Current | Target | Delta |
|---|---:|---:|---:|
| `data/cache/hindcast/iem_metar_global.parquet` | `120,822` rows (`112` stations, `120,303` `ok` rows; `AYPY` = `0` ok days) | Same | **Ready (0 downloads)** |
| `data/cache/hindcast/gefs_tmax_global.parquet` | `81,840` rows (`20` dates, `lead=[1]`, `132` stations, `487 KB`) | `~7,467,900` rows (`365` dates, `leads=[1,3,7,10,14]`, `132` stations, `~45 MB`) | **`345` dates + leads `3, 7, 10, 14` (`~55,955` member-lead jobs)** |
| Scoring design | `global_smoke` (`0/132` sufficient) | `rolling-45`, anti-leakage `t + L + 2 <= D`, `MIN_SAMPLE = 10` | **`660` cells (`132 × 5`)** |

## Global Constraints

1. **Shell:** Windows PowerShell 5.1. Prefix commands with `rtk` / `rtk run`. Never use `&&`/`||`.
2. **Isolation (DO NOT MODIFY):**
   - `data/cache/hindcast/gefs_tmax_station.parquet` (Argentina Run A/B)
   - `results/hindcast/` and `data/skill.json` (published Argentina Phase 2 scores — owner decision required before exporting global results)
   - `docs/EVALUATION_PROTOCOL.md` (frozen)
3. **Cache safety:** Never overwrite `gefs_tmax_global.parquet` non-atomically; write to `.tmp` and `os.replace()` so a Ctrl-C or network drop cannot corrupt hours of cached downloads.
4. **No silent failures:** Keep `required_members` (≥ 80% = 25/31) and `MIN_SAMPLE = 10` unchanged. Report failed S3 jobs explicitly and retry missing slots before scoring.
5. **No push without confirmation:** Commit code changes locally; keep raw Parquet caches gitignored (`data/cache/`).
6. **Honesty disclosure:** Label every artifact `hindcast` with `retrieved_at` UTC, `input_sha256`, and `AYPY` (`0` ok days in IEM ASOS).

## Review Focus

1. **`candidate_keys` 404 storm:** For modern dates (`issue >= 2020-09-23`, GEFS v12 launch), trying `flat` first causes an unnecessary HTTP 404 HEAD/GET per file (~390k wasted round-trips across 56k jobs). Keep `flat` first only for pre-`2020-09-23` dates (or fallback after `modern_ap5` fails).
2. **Non-atomic `save_cache`:** Currently `frame.to_parquet(path, index=False)` writes directly over the existing cache. A crash mid-flush destroys the entire accumulated cache.
3. **Memory / checkpoint cadence during 56k-job run:** `pd.concat` + `drop_duplicates` every `1000` jobs on a growing 7.5M-row frame gets slower unless flushed cleanly per staged batch (`--leads 1`, then `3`, `7`, `10`, `14`).
4. **Partial failed jobs:** `fetch_window` logs failures and continues; re-running the exact same `--fetch-only` command automatically retries only missing `(issue, lead, member, station_id)` slots.
5. **No `TMAX` truncation:** Keep `leads = (1, 3, 7, 10, 14)` (never `15`, per `HINDCAST.md` §11 `f384` ceiling).

---

### Task 1: Fast Key Ordering for Modern GEFS v12 Dates (`gefs.py`)

**Files:**
- Modify: `backend/src/prisma/hindcast/gefs.py:84-90`
- Test: `backend/tests/test_hindcast.py`

**Interfaces:**
- Produces: `candidate_keys(issue: date, member: str, hour: int) -> list[GefsKey]` — returns `modern_ap5`, `modern_sp25`, `flat` when `issue >= date(2020, 9, 23)`; keeps `flat`, `modern_ap5`, `modern_sp25` for earlier dates.

- [ ] **Step 1: Write failing unit tests in `backend/tests/test_hindcast.py`**

Add two tests:
- `test_candidate_keys_prefers_modern_ap5_for_gefs_v12()`: for `date(2026, 5, 12)`, assert `[k.layout for k in candidate_keys(...)] == ["modern_ap5", "modern_sp25", "flat"]`.
- `test_candidate_keys_keeps_flat_first_for_legacy_dates()`: for `date(2017, 1, 1)`, assert `[k.layout for k in candidate_keys(...)] == ["flat", "modern_ap5", "modern_sp25"]`.

- [ ] **Step 2: Run targeted test to confirm FAIL**

Run: `rtk run uv run --project backend pytest backend/tests/test_hindcast.py -k candidate_keys -v`
Expected: FAIL on `test_candidate_keys_prefers_modern_ap5_for_gefs_v12`.

- [ ] **Step 3: Implement date-aware ordering in `candidate_keys` (`backend/src/prisma/hindcast/gefs.py`)**

Add constant `GEFS_V12_START = date(2020, 9, 23)` and return `[ap5, sp25, flat]` if `issue >= GEFS_V12_START`, else `[flat, ap5, sp25]`.

- [ ] **Step 4: Run tests & lint, then commit**

Run:
```powershell
rtk run uv run --project backend pytest backend/tests/test_hindcast.py -v; rtk run uv run --project backend ruff check backend/src/prisma/hindcast/gefs.py backend/tests/test_hindcast.py
rtk git add backend/src/prisma/hindcast/gefs.py backend/tests/test_hindcast.py
rtk git commit -m "perf(hindcast): probe modern_ap5 first for GEFS v12 dates"
```
Expected: All `test_hindcast.py` tests pass; `ruff` clean; committed.

---

### Task 2: Atomic Cache Writes & Staged CLI Flags (`run_crpss.py`)

**Files:**
- Modify: `backend/src/prisma/calibrate/run_crpss.py:322-328`, `backend/src/prisma/calibrate/run_crpss.py:1000-1091`
- Test: `backend/tests/test_run_crpss.py`

**Interfaces:**
- Produces:
  - `save_cache(root: Path, frame: pd.DataFrame, filename: str = "gefs_tmax_station.parquet") -> None` writes to `path.with_suffix(path.suffix + ".tmp")` then calls `os.replace(tmp, path)`.
  - CLI flags on `python -m prisma.calibrate.run_crpss`:
    - `--start YYYY-MM-DD` (optional lower bound on `window`)
    - `--end YYYY-MM-DD` (optional upper bound on `window`)
    - `--workers N` (default `8`, passed as `max_workers=args.workers` to `fetch_window`)

- [ ] **Step 1: Write failing unit tests in `backend/tests/test_run_crpss.py`**

Add tests verifying:
- `save_cache` writes cleanly and leaves no `.tmp` file behind (`not path.with_suffix(path.suffix + ".tmp").exists()`).
- Existing `test_run_crpss.py` window slicing still works; add a helper test verifying `--start`/`--end` date filtering rejects `start > end` or out-of-range empty windows with a clear `ValueError`.

- [ ] **Step 2: Run targeted test to confirm FAIL**

Run: `rtk run uv run --project backend pytest backend/tests/test_run_crpss.py -v`
Expected: New tests fail until implemented.

- [ ] **Step 3: Implement atomic `save_cache` and `--start`/`--end`/`--workers` in `run_crpss.py`**

Keep diff minimal:
- Use `tmp = path.with_suffix(path.suffix + ".tmp")`, `frame.to_parquet(tmp, index=False)`, `os.replace(tmp, path)`.
- Add `--start`, `--end`, `--workers` (int, default `8`) to `argparse` in `main()`. Filter `window` only when `--start` or `--end` is given; raise `ValueError` if resulting window is empty. Pass `max_workers=args.workers` to `fetch_window`.

- [ ] **Step 4: Run tests & lint, then commit**

Run:
```powershell
rtk run uv run --project backend pytest backend/tests/test_run_crpss.py -v; rtk run uv run --project backend ruff check backend/src/prisma/calibrate/run_crpss.py backend/tests/test_run_crpss.py
rtk git add backend/src/prisma/calibrate/run_crpss.py backend/tests/test_run_crpss.py
rtk git commit -m "feat(hindcast): atomic cache writes and --start/--end/--workers flags"
```
Expected: All `test_run_crpss.py` tests pass; `ruff` clean; committed.

---

### Task 3: Benchmark One Batch & Estimate Wall-Clock Time

**Files:**
- Read-only / cache-building (no git changes)

- [ ] **Step 1: Run a 5-day timing probe on `lead=1` (`--fetch-only`)**

Run:
```powershell
Measure-Command {
  rtk run uv run --project backend python -m prisma.calibrate.run_crpss --scope global --leads 1 --start 2026-05-07 --end 2026-05-11 --workers 8 --fetch-only
}
```
Expected: `155` member-lead slots downloaded, `0` failures. Record elapsed seconds `T_5d` and compute projected full time:
`est_total_hours ≈ (T_5d / 155) * 55955 / 3600`.
*(Note: `eccodes` decoding is serialized via `_DECODE_LOCK`, so increasing `--workers` past `8–12` mainly overlaps S3 HTTP latency, not decode CPU.)*

- [ ] **Step 2: Confirm disk & cache integrity**

Run:
```powershell
Get-Item data\cache\hindcast\gefs_tmax_global.parquet | Select-Object Name,Length,LastWriteTime
```
Expected: File size increases smoothly; no `.tmp` leftover.

---

### Task 4: Staged Full Download (`--fetch-only`, Resume-Safe)

Run one lead at a time (each stage = `365 × 31 = 11,315` slots, ~`10,695` for `lead=1`). Run in background or overnight terminal — every `1000` slots flushes atomically to `gefs_tmax_global.parquet`.

- [ ] **Step 1: Fetch `lead=1`**
  ```powershell
  rtk run uv run --project backend python -m prisma.calibrate.run_crpss --scope global --leads 1 --workers 10 --fetch-only
  ```
- [ ] **Step 2: Fetch `lead=3`**
  ```powershell
  rtk run uv run --project backend python -m prisma.calibrate.run_crpss --scope global --leads 3 --workers 10 --fetch-only
  ```
- [ ] **Step 3: Fetch `lead=7`**
  ```powershell
  rtk run uv run --project backend python -m prisma.calibrate.run_crpss --scope global --leads 7 --workers 10 --fetch-only
  ```
- [ ] **Step 4: Fetch `lead=10`**
  ```powershell
  rtk run uv run --project backend python -m prisma.calibrate.run_crpss --scope global --leads 10 --workers 10 --fetch-only
  ```
- [ ] **Step 5: Fetch `lead=14`**
  ```powershell
  rtk run uv run --project backend python -m prisma.calibrate.run_crpss --scope global --leads 14 --workers 10 --fetch-only
  ```
- [ ] **Step 6: Verify cache completeness & retry any skipped slots**

Run:
```powershell
@'
import pandas as pd
df = pd.read_parquet('data/cache/hindcast/gefs_tmax_global.parquet')
print('rows:', len(df), 'dates:', df['issue_date'].nunique(), 'leads:', sorted(df['lead_day'].unique().tolist()), 'stations:', df['station_id'].nunique())
counts = df.groupby(['lead_day', 'issue_date'])['member'].nunique()
incomplete = counts[counts < 25]
print('issue-lead slots with <25 members:', len(incomplete))
if len(incomplete): print(incomplete.head(20))
'@ | rtk run python -
```
Expected: `365` dates, `leads: [1, 3, 7, 10, 14]`, `132` stations, `issue-lead slots with <25 members: 0` (or re-run the affected `--leads <L>` command once to retry transient S3 errors).

---

### Task 5: Full Global Rolling-45 Evaluation & Gate Audit

- [ ] **Step 1: Run full scoring from local cache (zero downloads)**

Run:
```powershell
rtk run uv run --project backend python -m prisma.calibrate.run_crpss --scope global --leads 1 3 7 10 14 --rolling
```
Expected: Writes `crpss_global_full_<timestamp>.{csv,md,meta.json,cases.parquet}` into `results/hindcast_global/` (note: all pending slots = `0` so no network requests happen).

- [ ] **Step 2: Audit results honestly (per region & per lead)**

Check in the generated `.md` and `.csv`:
- Total cells (`660` = `132 × 5`), sufficient cells (`n_eval >= 10`; `AYPY` = `0` sufficient expected).
- Mean CRPSS EMOS vs raw and QM vs raw overall, by region (8 regions), and by lead (`1, 3, 7, 10, 14`).
- Fraction of stations with `CRPSS > 0` (compare against Argentina Run B's `63.2%` / `>= 60%` benchmark, and note bootstrap CI if computed).
- Verify `data/skill.json` and `results/hindcast/` were **not** modified (`git status`).

- [ ] **Step 3: Document & commit metadata/results (no raw Parquet caches)**

- Record results (positive or negative!) in `docs/ROADMAP.md` and `docs/design/HINDCAST.md` §11.
- Commit `results/hindcast_global/crpss_global_full_*.{csv,md,meta.json}` (do **not** commit `.cases.parquet` if gitignored or large; check `.gitignore` first).
- Refresh `graphify-out/` if code changed (`rtk run graphify update .`).
- **Owner decision gate:** Ask before exporting global hindcast results to `data/skill.json` / GitHub Pages or pushing.
