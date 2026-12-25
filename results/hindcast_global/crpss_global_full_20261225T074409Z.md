# Phase 2 hindcast CRPSS — calibrated vs raw ensemble

**Label:** `hindcast` — provider: NOAA GEFS (noaa-gefs-pds); retrieved_at: 2026-12-25T07:44:08Z; mode: `global_full`.

Protocol: `docs/EVALUATION_PROTOCOL.md` as amended; source design `docs/design/HINDCAST.md`. These numbers are **not** operational-archive scores and must never be mixed with the Phase 1 leaderboard series.

- Cells: 660 (sufficient: 655)
- Mean CRPSS EMOS vs raw: **0.2425**
- Mean CRPSS QM vs raw: **0.1151**

| Region | Stations | Sufficient cells | Mean EMOS CRPSS | Mean QM CRPSS |
|---|---:|---:|---:|---:|
| `africa` | 14 | 70/70 | 0.2601 | 0.1637 |
| `argentina` | 19 | 95/95 | 0.2216 | 0.0969 |
| `asia` | 18 | 90/90 | 0.3140 | 0.2033 |
| `europe` | 18 | 90/90 | 0.0598 | -0.0695 |
| `middle_east` | 12 | 60/60 | 0.2315 | 0.0436 |
| `north_america` | 18 | 90/90 | 0.1746 | 0.0288 |
| `oceania` | 16 | 75/80 | 0.3590 | 0.2436 |
| `south_america` | 17 | 85/85 | 0.3458 | 0.2262 |

A positive mean CRPSS is the Phase 2 exit-gate direction (`docs/ROADMAP.md`: CRPSS > 0 of calibrated vs raw ensemble) **on this hindcast sample only**. Cell-level `n_eval` and `insufficient` flags follow MIN_SAMPLE = 10 (2026-11-14 rules 4–5).
