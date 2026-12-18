# Operations

Run-level forensics for the archive workflows. The day-to-day description of where archives live stays in [`DATA_SOURCES.md`](DATA_SOURCES.md); this file holds the observed schedule history and residual-risk notes moved verbatim out of the README on 2026-11-13.

## Daily forecast archive — schedule forensics

**Schedule status as of 2026-11-12: proven, but every run that day started hours late.** The first `event=schedule` run completed on 2026-11-12 15:37 UTC ([run 43249798026](https://github.com/Akunimal/prisma-climate/actions/runs/43249798026), `event=schedule`, conclusion `success`, headSha `1e82b23`); two more schedule runs started that day at 19:52 UTC ([run 43294532842](https://github.com/Akunimal/prisma-climate/actions/runs/43294532842)) and 23:44 UTC ([run 43331372851](https://github.com/Akunimal/prisma-climate/actions/runs/43331372851)), both `success`. GitHub does not expose which cron produced which run, so the mapping is **inferred** (usual reading: the 12:17 slot ran ~3h20m late at 15:37 and the 18:31 slot ~1h21m late at 19:52, leaving the 06:47 slot to have run at 23:44, ~16h57m late; `docs/DATA_SOURCES.md` lists every admitted reading) — under **every** one-to-one reading the closest any run came to its slot was ~1h21m, so no run that day was on time. The 06:47 slot had produced no run by that morning, so the 2026-11-12 issue date was archived by a manual `workflow_dispatch` rescue at 08:31 UTC ([run 43183607191](https://github.com/Akunimal/prisma-climate/actions/runs/43183607191)); no Release fallback was used for it. All three scheduled runs were data no-ops for the archive (the canonical file already existed; they only left the ingest status heartbeat commits). The archive path itself is proven: both issue dates to date were uploaded successfully (2026-11-11 via backfill, 2026-11-12 via dispatch), and a later same-day run is a tested no-op that never overwrites the canonical file.

**Residual risk, stated plainly.** GitHub's schedule is best-effort: a slot can be delayed by hours or dropped, and a UTC day whose slots all fail to produce a successful run is **lost verification data** — nothing self-heals. `scripts/archive_watchdog.py` (run by the workflow, visibility only) records missing days under `archive_watchdog` in [`results/ingest_status.json`](../results/ingest_status.json); it never repairs anything, and it reads the archive through a Hugging Face repository listing that can be cache-prone — a reported missing day may be a false positive and should be verified against the dataset before acting. Following the delays observed on 2026-11-12, the slots were redesigned on 2026-11-13 to **06:47, 09:47, 12:17, 14:43 and 18:31 UTC**: the original 06:47 attempt kept for spread (for dropped rather than delayed slots, more spread-out attempts hedge better, and 06:47 plus a multi-hour delay still lands inside the same UTC day), three attempts inside 09:00–15:00 UTC, where a multi-hour delay still lands inside the same UTC day (the issue date is the fetch date), plus 18:31 as the last chance of the day.

## Owner-side daily dispatch (registered 2026-11-14 UTC)

**What it is.** [`scripts/local_dispatch.ps1`](../scripts/local_dispatch.ps1) runs `gh workflow run ingest.yml` and `gh workflow run observations.yml` on branch `main` using the owner's existing `gh` login (no token in the script, no stored password, nothing Hugging Face related), and appends a timestamped line per dispatch — or per error — to `%LOCALAPPDATA%\prisma-climate\local_dispatch.log`, a log file **outside the repository**. Both workflows are idempotent: when the day is already archived the run is a data no-op (an ingest run may still leave its status heartbeat commit).

**Scheduled task.** The script is registered in Windows Task Scheduler as **`PRISMA daily dispatch`**: daily at **10:00 America/Argentina/Buenos_Aires** (the machine is on `Argentina Standard Time`, UTC−3), principal = the current user with logon type Interactive (**no stored password**, `RunLevel=Limited`), and **"run as soon as possible after a scheduled start is missed"** enabled (`StartWhenAvailable=True`, registered between 2026-11-14T00:18:53Z and 00:20:40Z; next run observed as 2026-11-14 10:00 local). Its action is `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\WORK\Climate Prediction\scripts\local_dispatch.ps1"`.

**What its runs look like.** Every run it triggers appears in GitHub Actions with **`event=workflow_dispatch`**, never as `schedule`; the GitHub cron history is therefore not mixed with these owner-side runs. The GitHub crons stay exactly as they are — this is a second, owner-side attempt for a workflow day GitHub's scheduler may have dropped, not a replacement for it.

**Limits, stated plainly.** It only works while the owner's PC is **on and logged in** (Interactive logon): a run missed while the PC is off starts as soon as possible after the PC is next available, not in the cloud. It holds no secrets of its own — `gh` supplies the token — and it never touches Hugging Face credentials.

**How to disable / enable / remove** (PowerShell):

```powershell
Disable-ScheduledTask -TaskName 'PRISMA daily dispatch'    # keep, stop firing
Enable-ScheduledTask  -TaskName 'PRISMA daily dispatch'    # re-enable
Unregister-ScheduledTask -TaskName 'PRISMA daily dispatch' -Confirm:$false   # remove
```

Disabling the task does not touch the script or the log; the log (`%LOCALAPPDATA%\prisma-climate\local_dispatch.log`) records every dispatch with a UTC timestamp.

**Test execution (2026-11-14, owner-authorized, exactly one manual run of the script).** Both dispatches queued at 2026-11-14T00:16:33Z / 00:16:36Z: ingest [run 43533076811](https://github.com/Akunimal/prisma-climate/actions/runs/43533076811) concluded **success**; observations [run 43533080727](https://github.com/Akunimal/prisma-climate/actions/runs/43533080727) concluded **failure** — both daily payloads (datohorario, observaciones) came back carrying no parseable `FECHA` value at 00:16Z (SMN-side content at fetch time), the workflow's failure path reported "A capture failed; that payload is lost for the day (no backfill)", and the gap-visibility step ran successfully for the first time. The `regtemp` capture step in that run concluded success.

## Issue date 2026-11-14 — provenance of the canonical forecast file

**What archived it.** The 2026-11-14 issue date was archived by the owner-side dispatch test above: `ingest.yml` [run 43533076811](https://github.com/Akunimal/prisma-climate/actions/runs/43533076811), queued 2026-11-14T00:16:33Z and concluded `success`, wrote `forecasts/2026-11-14/openmeteo-ensemble_2026-11-14.parquet` (sha256 `00fe47d5212da955f042ebf4b8036c168a456f1d40054ab6027e5e6a1c0e00ac`, 111,598 bytes, 74,784 rows). The file's own `issue_time` column reads **2026-11-14 00:16:46 UTC** — 13 s after the dispatch was queued. Under the "first archive of an issue date is canonical and frozen" rule this midnight file is the file of record for the day.

**Why the hour matters.** The three earlier issue dates carry issue times 2026-11-11 16:27:24, 2026-11-12 08:31:23 and 2026-11-13 16:24:08 UTC; 00:16:46 is a **fourth, distinct issue hour** and the first midnight fetch, so the issue-hour distribution now holds two dates per protocol section 3.2.2 band (`results/archive_issue_hours/`). This is provenance for **sample metadata only**: no CRPS, Brier or reliability value is computed, printed, logged or written on real data here (the 15-issue-date gate stood at 4/15 on 2026-11-14; earliest open 2026-11-25).

## Phase 1 — 30-day unattended ingest audit (2026-12-18)

Verified directly from `results/ingest_status.json` (`archived_issue_dates = 38`, `missing_issue_dates = []`, `status = "ok"`, `failures = []`) and `gh run list --workflow ingest.yml --limit 250`:

- **Total archive window (`2026-11-11` → `2026-12-18`):** `38` archived issue dates, `0` missing.
- **Scheduled ingest window (`2026-11-13` → `2026-12-18`):** `36` consecutive calendar days with `>= 3` successful `event=schedule` runs every single day (`min_sched_ok = 3`, `0` days with `0` scheduled successes).
- **Trigger nuance (`first_ok`):** On **7 of those 36 days**, an `event=workflow_dispatch` run was the **first** successful run of the UTC day (even though `event=schedule` also succeeded `>= 3` times on each of those days):
  - `2026-11-14` (`00:16:33Z`, documented manual test above)
  - `2026-11-15` (`13:00:04Z`, `PRISMA daily dispatch`)
  - `2026-11-16` (`13:00:04Z`, `PRISMA daily dispatch`)
  - `2026-11-22` (`13:00:03Z`, `PRISMA daily dispatch`)
  - `2026-11-23` (`16:57:41Z`, `workflow_dispatch`)
  - `2026-11-29` (`13:00:04Z`, `PRISMA daily dispatch`)
  - `2026-12-18` (`13:00:04Z`, `PRISMA daily dispatch`)
- **Since the documented `2026-11-14` manual test (`2026-11-15` → `2026-12-18`):** `34` consecutive calendar days with zero manual human rescues.

## Global hindcast nightly downloader (`PRISMA hindcast nightly`)

Registered on `2026-12-18` to complete `data/cache/hindcast/gefs_tmax_global.parquet` (`2025-11-11` → `2026-11-10`, `leads = 1, 3, 7, 10, 14`, `132` stations) inside the owner's nightly window without hitting the daily ~05:00 router reset:

- **Script:** `scripts/hindcast_nightly.ps1` (supports `-DryRun`).
- **Schedule:** daily at **`02:00` local** (`America/Argentina/Buenos_Aires`, UTC−3); stops starting new chunks at **`04:45` local** (15-min buffer before router reset). `StartWhenAvailable = $false`, `ExecutionTimeLimit = 3h10m`, `MultipleInstances = IgnoreNew`.
- **Chunking:** `10`-day chunks (`~310` slots, `~4 min` each at measured `0.77 s/slot` with `modern_ap5` first + `requests.Session()` keep-alive), atomic `.tmp` + `os.replace()` cache writes after every chunk.
- **Auto-finish:** when all `365 × 5` issue-lead slots reach `>= 25/31` members, runs `run_crpss --scope global --leads 1 3 7 10 14 --rolling`, writes `%LOCALAPPDATA%\prisma-climate\hindcast_nightly.done`, and disables the scheduled task.
- **Log:** `%LOCALAPPDATA%\prisma-climate\hindcast_nightly.log` (outside the repository).
- **Control (PowerShell):**
  ```powershell
  Disable-ScheduledTask -TaskName 'PRISMA hindcast nightly'
  Enable-ScheduledTask  -TaskName 'PRISMA hindcast nightly'
  Unregister-ScheduledTask -TaskName 'PRISMA hindcast nightly' -Confirm:$false
  ```



