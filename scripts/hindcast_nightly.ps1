# Automated nightly download for the global GEFS hindcast (localday-tz-v1).
#
# Runs daily at 02:00 local time (America/Argentina/Buenos_Aires, UTC-3) and
# stops starting new chunks at 04:45 local time — a 15-minute buffer before the
# router's daily ~05:00 reset. Processes 10-day chunks (~310 slots, ~4 min each)
# across leads (1, 3, 7, 10, 14) so progress flushes atomically every ~4 min.
#
# When all 365 issue dates x 5 leads reach >= 25/31 members, it runs the
# full rolling-45 CRPSS evaluation from local cache, writes a .done marker, and
# disables its own scheduled task.
#
# Log file (OUTSIDE the repository):
#   %LOCALAPPDATA%\prisma-climate\hindcast_nightly.log

param(
    [switch]$DryRun,
    [int]$Workers = 8,
    [int]$ChunkDays = 10,
    [int]$CutoffHour = 4,
    [int]$CutoffMinute = 45
)

$ErrorActionPreference = 'Continue'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$repoRoot = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $env:LOCALAPPDATA 'prisma-climate'
$logFile = Join-Path $logDir 'hindcast_nightly.log'
$doneMarker = Join-Path $logDir 'hindcast_nightly.done'
$taskName = 'PRISMA hindcast nightly'
$lockFile = Join-Path $logDir 'hindcast_nightly.lock'

if (-not (Test-Path -LiteralPath $logDir)) {
    New-Item -ItemType Directory -Path $logDir | Out-Null
}

function Write-NightlyLog {
    param([string]$Line)
    $stamp = (Get-Date).ToString('yyyy-MM-ddTHH:mm:ss')
    $msg = "{0} {1}" -f $stamp, $Line
    Write-Output $msg
    if (-not $DryRun) {
        Add-Content -LiteralPath $logFile -Value $msg -Encoding UTF8
    }
}

if (-not $DryRun -and (Test-Path -LiteralPath $doneMarker)) {
    Write-NightlyLog "DONE marker exists ($doneMarker); nothing to do."
    exit 0
}

# Prevent overlapping runs
if (-not $DryRun -and (Test-Path -LiteralPath $lockFile)) {
    $lockPid = (Get-Content -LiteralPath $lockFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($lockPid -and (Get-Process -Id $lockPid -ErrorAction SilentlyContinue)) {
        Write-NightlyLog "SKIP already running (PID=$lockPid)."
        exit 0
    }
}
if (-not $DryRun) {
    Set-Content -LiteralPath $lockFile -Value $PID -Encoding ASCII
}

try {
    Push-Location $repoRoot

    # Compute pending 10-day chunks from local Parquet cache
    $planJson = @'
import json
from datetime import date, timedelta
from pathlib import Path
import pandas as pd

cache = Path("data/cache/hindcast/gefs_tmax_global.parquet")
start_all = date(2025, 11, 11)
end_all = date(2026, 11, 10)
leads = [1, 3, 7, 10, 14]
chunk_days = int(CHUNK_DAYS_PLACEHOLDER)
min_members = 25

have_counts = {}
if cache.is_file():
    df = pd.read_parquet(cache, columns=["lead_day", "issue_date", "member"])
    grp = df.groupby(["lead_day", "issue_date"])["member"].nunique()
    have_counts = {(int(l), str(d)): int(c) for (l, d), c in grp.items()}

pending = []
for lead in leads:
    cur = start_all
    while cur <= end_all:
        c_end = min(cur + timedelta(days=chunk_days - 1), end_all)
        d = cur
        need = False
        while d <= c_end:
            if have_counts.get((lead, d.isoformat()), 0) < min_members:
                need = True
                break
            d += timedelta(days=1)
        if need:
            pending.append({
                "lead": lead,
                "start": cur.isoformat(),
                "end": c_end.isoformat(),
            })
        cur = c_end + timedelta(days=1)

print(json.dumps({"pending_chunks": len(pending), "chunks": pending}))
'@ -replace 'CHUNK_DAYS_PLACEHOLDER', [string]$ChunkDays

    $rawPlan = $planJson | uv run --project backend python - 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) {
        Write-NightlyLog "ERROR computing pending chunks: $($rawPlan -replace '\s+', ' ')"
        exit 1
    }
    $plan = $rawPlan | ConvertFrom-Json
    $pending = @($plan.chunks)

    Write-NightlyLog ("START pending_chunks={0} workers={1} chunk_days={2} cutoff={3:D2}:{4:D2}" -f $pending.Count, $Workers, $ChunkDays, $CutoffHour, $CutoffMinute)

    if ($DryRun) {
        $estMin = [math]::Round($pending.Count * ($ChunkDays * 31 * 0.77 / 60.0), 1)
        Write-NightlyLog ("DRYRUN first_chunk={0} last_chunk={1} est_total_min={2}" -f ($pending | Select-Object -First 1 | ConvertTo-Json -Compress), ($pending | Select-Object -Last 1 | ConvertTo-Json -Compress), $estMin)
        exit 0
    }

    # Build cutoff timestamp for this run
    $now = Get-Date
    $cutoff = Get-Date -Hour $CutoffHour -Minute $CutoffMinute -Second 0
    if ($now.Hour -ge 12) {
        # If launched manually in the afternoon/evening, target next morning 04:45
        $cutoff = $cutoff.AddDays(1)
    }

    $ran = 0
    foreach ($chunk in $pending) {
        if ((Get-Date) -ge $cutoff) {
            Write-NightlyLog ("STOP cutoff reached ({0}); ran={1} remaining={2}" -f $cutoff.ToString('HH:mm'), $ran, ($pending.Count - $ran))
            exit 0
        }
        Write-NightlyLog ("FETCH lead={0} {1}..{2}" -f $chunk.lead, $chunk.start, $chunk.end)
        $out = uv run --project backend python -m prisma.calibrate.run_crpss --scope global --leads $chunk.lead --start $chunk.start --end $chunk.end --workers $Workers --fetch-only 2>&1 | Out-String
        if ($LASTEXITCODE -ne 0) {
            $summary = ($out -replace '\s+', ' ').Trim()
            if ($summary.Length -gt 350) { $summary = $summary.Substring($summary.Length - 350) }
            Write-NightlyLog ("WARN lead={0} {1}..{2} exit={3} {4}" -f $chunk.lead, $chunk.start, $chunk.end, $LASTEXITCODE, $summary)
        } else {
            $ran += 1
            Write-NightlyLog ("OK lead={0} {1}..{2} ({3}/{4})" -f $chunk.lead, $chunk.start, $chunk.end, $ran, $pending.Count)
        }
    }

    # Re-check completeness and run final rolling-45 scoring if done
    $recheckRaw = $planJson | uv run --project backend python - 2>&1 | Out-String
    $recheck = $recheckRaw | ConvertFrom-Json
    if ($recheck.pending_chunks -eq 0) {
        Write-NightlyLog "ALL CHUNKS COMPLETE — running rolling-45 global evaluation"
        $scoreOut = uv run --project backend python -m prisma.calibrate.run_crpss --scope global --leads 1 3 7 10 14 --rolling 2>&1 | Out-String
        if ($LASTEXITCODE -eq 0) {
            Set-Content -LiteralPath $doneMarker -Value ((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')) -Encoding ASCII
            Write-NightlyLog "COMPLETE global hindcast scored; wrote done marker; disabling scheduled task."
            Disable-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue | Out-Null
        } else {
            Write-NightlyLog ("ERROR scoring exit={0} {1}" -f $LASTEXITCODE, (($scoreOut -replace '\s+', ' ').Trim()))
        }
    } else {
        Write-NightlyLog ("FINISH pass with {0} chunks still pending (will retry next night)." -f $recheck.pending_chunks)
    }
}
finally {
    Pop-Location -ErrorAction SilentlyContinue
    if (-not $DryRun) {
        Remove-Item -LiteralPath $lockFile -ErrorAction SilentlyContinue
    }
}
