# Phase 1 Closure & Docs Sync (Current Data) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Designed for direct, unambiguous execution by **Helium** (or any executor model) using **only data already archived locally / in `origin/main` / on GitHub Actions & Pages** — zero large downloads, zero external human dependencies.

**Goal:** Close every item in the repository that can be honestly closed with data already collected as of `2026-12-18`: formally verify and close the Phase 1 30-day unattended ingest gate, reconcile stale contradictions in `docs/ROADMAP.md` and `README.md`, record trigger provenance in `docs/OPERATIONS.md`, verify local test/lint suites, and audit cached hindcast readiness.

**Architecture:** Documentation and verification-only pass on `main` (or an isolated branch/worktree if preferred). Every numeric claim is verified directly from `results/ingest_status.json`, `gh run list --workflow ingest.yml`, `https://akunimal.github.io/prisma-climate/data/leaderboard.json`, and local `data/cache/hindcast/` before editing. No production Python/Dart code is modified; no frozen protocol or benchmark artifact is altered.

**Tech Stack:** Git, GitHub CLI (`gh`), Python 3 (`uv`, `ruff`, `pytest`, `pandas`), Flutter CLI (optional if installed), PowerShell 5.1 (Windows; use `;` instead of `&&` and check `$LASTEXITCODE`).

**Spec / Source of Truth:** `docs/ROADMAP.md` (Phase 1 & 2 checklists), `docs/OPERATIONS.md` (`PRISMA daily dispatch` record), `docs/EVALUATION_PROTOCOL.md` (frozen — read-only), `results/ingest_status.json` (at `origin/main` commit `911d2f1` or newer).

## Global Constraints

1. **Shell:** Windows PowerShell 5.1. Do NOT use `&&` or `||`; use `;` and verify `$LASTEXITCODE -eq 0`. Prefix commands with `rtk` / `rtk run` per global user rule.
2. **No large downloads:** Do NOT download GEFS hindcast files from AWS `noaa-gefs-pds` or run Open-Meteo ERA5 backfill batches.
3. **Read-only frozen files (DO NOT MODIFY):**
   - `docs/EVALUATION_PROTOCOL.md` (frozen protocol)
   - `results/verification/leaderboard.csv`, `results/verification/leaderboard.md`, `results/verification/leaderboard_by_issue_hour_stratum.csv` (committed `v0.3.0` snapshot)
   - `data/leaderboard.json` (committed `v0.3.0` snapshot; live updates are built by `.github/workflows/site.yml` directly into Pages with `contents: read`)
   - `data/skill.json` (published Argentina Phase 2 hindcast; global hindcast is NOT exported yet)
   - `results/hindcast_global/*` (smoke run artifacts)
   - `CITATION.cff` and `.zenodo.json` (no new release in this plan)
4. **Scientific honesty on the 30-day gate:** Never hide or conflate `event=schedule` vs `event=workflow_dispatch`. The owner's Windows Task Scheduler job `PRISMA daily dispatch` (`scripts/local_dispatch.ps1`, documented in `docs/OPERATIONS.md`) fires daily at `10:00 America/Argentina/Buenos_Aires` (`13:00 UTC`) as `event=workflow_dispatch`. Report **both** metrics clearly:
   - Total consecutive calendar days with `schedule_ok >= 3` and `0` missing dates (`2026-11-13` → `2026-12-18` = **36 days**).
   - Consecutive days since the single documented manual test (`2026-11-14T00:16:33Z`) (`2026-11-15` → `2026-12-18` = **34 days**).
   - Exact count of days where `PRISMA daily dispatch` / `workflow_dispatch` was the first successful run of the UTC day (`first_ok`), even though `event=schedule` also succeeded `>= 3` times on every single one of those days.
5. **No push without confirmation:** Create clean local commits. Do NOT run `git push` or create a GitHub Release unless the user explicitly asks.
6. **Freshness check:** If `git pull --ff-only` brings in newer `chore: ingest status` commits beyond `2026-12-18`, re-read `results/ingest_status.json` and the live `leaderboard.json` and update the date/counts accordingly rather than blindly pasting stale numbers.

## Review Focus

1. **Frozen snapshot vs live Pages:** `README.md` lines 34–60 contain the frozen `v0.3.0` (`2026-11-25`, 15 issue dates, 19 SMN stations) unlock benchmark table. Do NOT overwrite those cells with the `131`-station global numbers — label them clearly as the initial `v0.3.0` unlock snapshot and add a separate sentence/bullet linking the live global Pages leaderboard.
2. **Literal gate wording vs `workflow_dispatch`:** If `gh run list` shows a day after `2026-12-18` with `schedule_ok == 0` or a manual rescue, record it honestly and do NOT fabricate a clean streak.
3. **PowerShell JSON quoting:** When parsing `gh` JSON output via Python inline, use a PowerShell single-quoted here-string (`@' ... '@ | python -`) to avoid quote-escaping syntax errors.
4. **Concurrent `ingest.yml` commit race:** `ingest.yml` commits to `main` automatically. If `git pull --ff-only` fails later because of a local commit, use `git pull --rebase` only on doc commits and verify `git status` is clean.
5. **Optional local tools (`flutter`, `graphify`):** If `flutter` or `graphify` is missing from `PATH`, report that explicitly and move on — do NOT claim they passed or install them silently.

---

### Task 1: Sync Repo & Audit the 30-Day Unattended Ingest Gate

**Files:**
- Read: `results/ingest_status.json`
- Modify: `docs/OPERATIONS.md` (append dated section after line 38)
- Modify: `docs/ROADMAP.md:13`, `docs/ROADMAP.md:48`, `docs/ROADMAP.md:58`, `docs/ROADMAP.md:62`, `docs/ROADMAP.md:65`

**Interfaces:**
- Consumes: `origin/main`, GitHub Actions `ingest.yml` history via `gh`, live Pages `leaderboard.json`
- Produces: Verified 30-day gate counts + `first_ok` provenance table used in `docs/OPERATIONS.md`, `docs/ROADMAP.md`, and Task 2 (`README.md`)

- [ ] **Step 1: Sync `main` and check `ingest_status.json`**

Run:
```powershell
rtk run git pull --ff-only; Get-Content results/ingest_status.json
```
Expected: `Already up to date.` (or fast-forward containing only `results/ingest_status.json`). Verify `status == "ok"`, `failures == []`, `missing_issue_dates == []`, `archived_issue_dates >= 38` (as of `2026-12-18`).

- [ ] **Step 2: Run the deterministic `ingest.yml` 30-day audit**

Run:
```powershell
$json = gh run list --workflow ingest.yml --limit 250 --json databaseId,createdAt,event,conclusion,status | Out-String
$json | Out-File -Encoding utf8 _tmp_ingest_runs.json
@'
import json, collections
runs = json.load(open('_tmp_ingest_runs.json', encoding='utf-8-sig'))
by_day = collections.defaultdict(lambda: {'sched_ok':0, 'disp_ok':0, 'first_ok': None})
for r in sorted(runs, key=lambda x: x['createdAt']):
    d = r['createdAt'][:10]
    ev, c = r['event'], r['conclusion']
    if c == 'success':
        if ev == 'schedule': by_day[d]['sched_ok'] += 1
        elif ev == 'workflow_dispatch': by_day[d]['disp_ok'] += 1
        if by_day[d]['first_ok'] is None:
            by_day[d]['first_ok'] = f"{ev}@{r['createdAt'][11:19]}Z"
days = sorted(d for d in by_day if d >= '2026-11-13')
no_sched = [d for d in days if by_day[d]['sched_ok'] == 0]
disp_first = [(d, by_day[d]['first_ok']) for d in days if by_day[d]['first_ok'] and by_day[d]['first_ok'].startswith('workflow_dispatch')]
print('days_since_2026-11-13:', len(days), 'range:', days[0], '..', days[-1])
print('min_sched_ok:', min(by_day[d]['sched_ok'] for d in days))
print('days_with_0_sched_ok:', no_sched)
print('days_with_dispatch_first:', len(disp_first), disp_first)
'@ | rtk run python -
Remove-Item _tmp_ingest_runs.json -ErrorAction SilentlyContinue
```
Expected (as of `2026-12-18`):
- `days_since_2026-11-13: 36` (`2026-11-13 .. 2026-12-18`)
- `min_sched_ok: 3`
- `days_with_0_sched_ok: []`
- `days_with_dispatch_first: 7` (`2026-11-14`, `2026-11-15`, `2026-11-16`, `2026-11-22`, `2026-11-23`, `2026-11-29`, `2026-12-18`)
*(If new days elapsed since `2026-12-18`, record the exact new numbers.)*

- [ ] **Step 3: Query the live Pages `leaderboard.json` summary**

Run:
```powershell
@'
import urllib.request, json
url = 'https://akunimal.github.io/prisma-climate/data/leaderboard.json'
req = urllib.request.Request(url, headers={'User-Agent': 'prisma-audit'})
d = json.loads(urllib.request.urlopen(req, timeout=15).read())
print('generated_at:', d.get('generated_at'))
print('archived_issue_dates:', d.get('gate', {}).get('archived_issue_dates'))
print('summary:', d.get('summary'))
'@ | rtk run python -
```
Expected (as of `2026-12-18`): `archived_issue_dates: 38`, `n_cells: 8352`, `n_sufficient: 7894`, `mean_crpss_vs_climatology: 0.0429`, `mean_crpss_vs_persistence: 0.3347`.

- [ ] **Step 4: Append the 30-day gate verification note to `docs/OPERATIONS.md`**

After line 38 of `docs/OPERATIONS.md`, append a concise dated section `## Phase 1 — 30-day unattended ingest audit (2026-12-18)` documenting:
- Window `2026-11-11` → `2026-12-18`: `38` archived issue dates, `0` missing in `results/ingest_status.json`.
- Window `2026-11-13` → `2026-12-18`: `36` consecutive calendar days with `>= 3` successful `event=schedule` runs every single day (`0` days with `0` scheduled successes).
- Trigger nuance: `PRISMA daily dispatch` (`workflow_dispatch` at `13:00 UTC`, plus the documented `2026-11-14T00:16:33Z` manual test and `2026-11-23T16:57:41Z` dispatch) was the **first** successful run (`first_ok`) on 7 of those 36 days (`2026-11-14`, `2026-11-15`, `2026-11-16`, `2026-11-22`, `2026-11-23`, `2026-11-29`, `2026-12-18`). Excluding the `2026-11-14` manual test, `2026-11-15` → `2026-12-18` is `34` consecutive days with zero manual human rescues.

- [ ] **Step 5: Update `docs/ROADMAP.md`**

Make these 5 surgical edits using the verified numbers from Steps 1–3:
1. **Line 13:** Change `## Current status (Phase 1 operational gate unlocked)` to `## Current status (Phase 1 complete; Phase 2 Argentina gate passed)`.
2. **Line 48:** Update `27+ archived issue dates as of 2026-12-07` to keep the `2026-12-07` milestone text and append the `2026-12-18` count (`38 archived issue dates as of 2026-12-18; 0 missing; live Pages leaderboard at 8,352 cells, 7,894 sufficient, mean CRPSS +0.0429 vs climatology and +0.3347 vs persistence`).
3. **Line 58:** Change `- [ ] 30 consecutive days of unattended daily ingest...` to `- [x] 30 consecutive days of unattended daily ingest — **passed as of 2026-12-18**` and summarize the exact audit from Step 2 (36 consecutive days `2026-11-13..2026-12-18` with `schedule_ok >= 3` every day and `0` missing dates; 38 total archived issue dates; 34 days since the documented `2026-11-14` manual test; note `PRISMA daily dispatch` automated `workflow_dispatch` was `first_ok` on 7 days — see [`docs/OPERATIONS.md`](OPERATIONS.md)).
4. **Line 62:** Replace `Results kept in local hindcast cache; web skill screen pending owner export decision.` with `Exported to \`data/skill.json\` and live on the web Skill screen (global hindcast pipeline \`localday-tz-v1\` is smoke-tested only in \`results/hindcast_global/\` and is not exported yet).`
5. **Line 65:** Replace `it shows "not available" until hindcast results are committed or exported to Pages.` with `it displays the published Argentina Phase 2 hindcast (\`data/skill.json\`) and the live global operational leaderboard (\`data/leaderboard.json\`).`

- [ ] **Step 6: Verify diff and commit Task 1**

Run:
```powershell
rtk git diff docs/OPERATIONS.md docs/ROADMAP.md
rtk git add docs/OPERATIONS.md docs/ROADMAP.md
rtk git commit -m "docs(roadmap): close Phase 1 30-day ingest gate and reconcile skill export status"
```
Expected: Clean diff touching only the 2 files; commit succeeds.

---

### Task 2: Reconcile Stale Status Claims in `README.md`

**Files:**
- Modify: `README.md:36`, `README.md:66`, `README.md:76`, `README.md:77`, `README.md:80`, `README.md:102-103`, `README.md:150`

**Interfaces:**
- Consumes: Verified live Pages numbers and `ingest_status.json` counts from Task 1
- Produces: Internally consistent `README.md` (zero contradictions between the top sections and `## Status` / `## Global expansion status`)

- [ ] **Step 1: Inspect lines 34–105 and line 150 of `README.md` before editing**

Confirm the exact wording matches:
- Line 34–60: frozen `v0.3.0` (`2026-11-25`) 15-issue-date, 19-SMN-station table (**keep numbers untouched**).
- Line 66: `15 of 15 distinct issue dates archived`
- Line 76: `no numbers published until the 15-issue-date gate`
- Line 77: `140 representative stations`, `14,888 places`, `operational gate closed until 15 issue dates`
- Line 80: `staged under evaluation`
- Lines 102–103: `It does NOT mean operational forecast verification or hindcast calibration yet` / `Live operational verification and hindcast calibration scores currently apply to the 19 Argentina stations`
- Line 150: `committed gazetteer data/places/ar.json`

- [ ] **Step 2: Apply surgical edits to `README.md`**

1. **Line 36 (add clarity, do NOT touch the table numbers below):** Append `(initial \`v0.3.0\` unlock snapshot; live global leaderboard with 131/132 stations and 38 archived issue dates as of 2026-12-18 is published on GitHub Pages at \`data/leaderboard.json\`).`
2. **Line 66:** Update to: `Current gate status: **UNLOCKED** (38 distinct issue dates archived as of 2026-12-18; 36 consecutive days with scheduled ingest since 2026-11-13, 0 missing — Phase 1 30-day ingest gate closed, see [\`docs/OPERATIONS.md\`](docs/OPERATIONS.md)). Live operational verification covers 131/132 global stations (8,352 cells, 7,894 sufficient; mean CRPSS +0.0429 vs climatology, +0.3347 vs persistence as of 2026-12-18; \`AYPY\` omitted honestly due to <18h/day METAR).`
3. **Line 76:** Replace `; no numbers published until the 15-issue-date gate in [\`docs/EVALUATION_PROTOCOL.md\`](docs/EVALUATION_PROTOCOL.md).` with `; operational leaderboard unlocked and published automatically via [\`site.yml\`](.github/workflows/site.yml).`
4. **Line 77:** Update:
   - `140 representative stations` → `132 vetted stations`
   - `(14,888 places)` → `(23,179 places in \`data/places/global.json\`; 14,888 in \`data/places/ar.json\`)`
   - `shows only hindcast-labelled calibration scores with the operational gate closed until 15 issue dates` → `shows both the Argentina Phase 2 hindcast-labelled calibration scores and the live unlocked global operational leaderboard`
5. **Line 80:** Replace `staged under evaluation` with `active (132 vetted stations total)`.
6. **Lines 102–103:** Replace the stale "NOT operational forecast verification yet" wording with:
   - `active` + `2026-12-07` amendment means operational raw-ensemble verification is **live** for 131/132 global stations (19 SMN + 112 METAR; `AYPY` unverified due to `< 18` hourly obs/day) against ERA5 2018–2026 climatology (unadjusted, `mean_diff = 0.0`) and persistence.
   - **Hindcast calibration remains Argentina-only** in published outputs (`data/skill.json`); the global hindcast pipeline (`localday-tz-v1`) is implemented and smoke-tested only in `results/hindcast_global/`.
7. **Line 150:** Mention both `data/places/ar.json` (14,888 places) and `data/places/global.json` (23,179 places).

- [ ] **Step 3: Verify no stale contradictions remain & commit Task 2**

Run:
```powershell
rtk run git grep -n -E "140 representative|staged under evaluation|closed until 15|no numbers published until|15 of 15" README.md docs/ROADMAP.md
rtk git diff README.md
rtk git add README.md
rtk git commit -m "docs(readme): sync operational status with 38-day global archive"
```
Expected: `git grep` returns **0** matches. `README.md` `v0.3.0` benchmark table rows (lines 25–27, 48–49, 55–58) are untouched.

---

### Task 3: Verify Local Suites, Audit Cached Hindcast Readiness & Refresh Graphify

**Files:**
- Read-only verification on `backend/`, `app/`, `data/cache/hindcast/`, `results/hindcast_global/`
- Optional update: `graphify-out/` (if `graphify` CLI is installed and `graphify-out/` is stale relative to `3be1a5a`)

**Interfaces:**
- Consumes: Clean repo with Tasks 1–2 committed
- Produces: Verified pass/fail status for backend, Flutter (if installed), cached hindcast delta report, and Graphify status

- [ ] **Step 1: Run backend lint & tests**

Run:
```powershell
rtk run uv run --project backend ruff check backend scripts; $r1 = $LASTEXITCODE; rtk run uv run --project backend pytest; $r2 = $LASTEXITCODE; Write-Host "ruff=$r1 pytest=$r2"
```
Expected: `ruff=0 pytest=0`. (If `ruff` or `pytest` fails, stop and report the exact failure; do NOT silently skip or weaken tests.)

- [ ] **Step 2: Run Flutter analyze & tests (if installed)**

Run:
```powershell
if (Get-Command flutter -ErrorAction SilentlyContinue) {
  Push-Location app; rtk run flutter analyze; $f1 = $LASTEXITCODE; rtk run flutter test; $f2 = $LASTEXITCODE; Pop-Location; Write-Host "analyze=$f1 test=$f2"
} else {
  Write-Host "flutter not installed locally — CI run 48410746493 (2026-12-09) passed"
}
```
Expected: `analyze=0 test=0` (or explicit notice that Flutter is not installed locally).

- [ ] **Step 3: Audit cached hindcast readiness (read-only, zero downloads)**

Run:
```powershell
@'
import pandas as pd, json, os
iem = pd.read_parquet('data/cache/hindcast/iem_metar_global.parquet')
gefs = pd.read_parquet('data/cache/hindcast/gefs_tmax_global.parquet')
smoke = pd.read_csv('results/hindcast_global/crpss_global_smoke_20261209T202414Z.csv')
print('IEM_METAR:', iem.shape, 'stations:', iem['station_id'].nunique(), 'ok_rows:', (iem['quality_flag']=='ok').sum())
print('GEFS_GLOBAL:', gefs.shape, 'issue_dates:', gefs['issue_date'].nunique(), 'leads:', sorted(gefs['lead_day'].unique().tolist()), 'stations:', gefs['station_id'].nunique())
print('SMOKE_CSV:', smoke.shape, 'sufficient:', int((~smoke['insufficient']).sum()) if 'insufficient' in smoke.columns else 'n/a')
target_dates = 365
print('MISSING_GEFS_DATES_FOR_1Y:', target_dates - gefs['issue_date'].nunique(), '| MISSING_LEADS:', [l for l in [1,3,7,10,14] if l not in gefs['lead_day'].unique()])
'@ | rtk run python -
```
Expected: Prints exact readiness delta confirming IEM ASOS is already cached (`113` stations, `2025-11-11..2026-11-10`), while `gefs_tmax_global.parquet` has `20` issue dates at `lead=1` only (`345` dates + leads `3, 7, 10, 14` remaining).

- [ ] **Step 4: Refresh `graphify-out/` if `graphify` CLI is available**

Run:
```powershell
if (Get-Command graphify -ErrorAction SilentlyContinue) {
  rtk run graphify update .
} else {
  Write-Host "graphify CLI not found on PATH — graphify-out/ remains from 2026-12-09 16:56 (before commit 3be1a5a)"
}
rtk git status
```
Note: If `graphify-out/` is tracked in git and changes, commit only if it is tracked (do not force-add gitignored files). Verify `git status` is clean.

- [ ] **Step 5: Final report to user**

Report concisely:
1. Commits created (hashes + files touched) and note they are **local only** (not pushed).
2. Exact 30-day gate audit result (including the `PRISMA daily dispatch` `first_ok` nuance).
3. Test/lint results (`ruff`, `pytest`, `flutter` if installed, `graphify`).
4. Cached hindcast delta (`IEM` ready, `GEFS` needs 345 dates + leads `3, 7, 10, 14`).
5. Explicit list of items **not** closed in this pass (see below).

---

## Explicitly Out of Scope (Cannot Be Closed With Current Data)

| Item | Why blocked / what is needed |
|---|---|
| **Full global hindcast CRPSS** (`leads=1,3,7,10,14`, `2025-11-11..2026-11-10`) | `iem_metar_global.parquet` is ready, but `gefs_tmax_global.parquet` only holds 20 days at `lead=1`. Needs downloading ~345 dates × 5 leads × 31 members from AWS `noaa-gefs-pds` (separate long-running plan). |
| **Export global hindcast to `data/skill.json` / Pages** | Blocked on full global hindcast run + owner decision. |
| **ERA5 global backfill `1996–2017`** | Requires multi-day Open-Meteo API quota batches (currently `2018-01-01..2026-12-01`). |
| **Refresh committed `v0.3.0` `data/leaderboard.json` snapshot** | Intentionally frozen; live Pages updates automatically via `site.yml`. Only refresh on a new release (`v0.4.0`). |
| **National connectors (INMET, DMC, DWD, AEMET)** | New connector engineering + source vetting. |
| **Phase 3 (S2S ML, ENSO, app screens 4–5)** | New modeling + Flutter UI development. |
| **Phase 4 (preprint, institutional outreach) / Android APK / `v0.4.0` Release** | Requires owner authoring/outreach or release packaging. |
