# Phase 2 hindcast CRPSS — calibrated vs raw ensemble

**Label:** `hindcast` — provider: NOAA GEFS (noaa-gefs-pds); retrieved_at: 2026-12-09T20:24:14Z; mode: `global_smoke`.

Protocol: `docs/EVALUATION_PROTOCOL.md` as amended; source design `docs/design/HINDCAST.md`. These numbers are **not** operational-archive scores and must never be mixed with the Phase 1 leaderboard series.

- Cells: 132 (sufficient: 0)
- Mean CRPSS EMOS vs raw: **nan**
- Mean CRPSS QM vs raw: **nan**

| Region | Stations | Sufficient cells | Mean EMOS CRPSS | Mean QM CRPSS |
|---|---:|---:|---:|---:|
| `africa` | 14 | 0/14 | nan | nan |
| `argentina` | 19 | 0/19 | nan | nan |
| `asia` | 18 | 0/18 | nan | nan |
| `europe` | 18 | 0/18 | nan | nan |
| `middle_east` | 12 | 0/12 | nan | nan |
| `north_america` | 18 | 0/18 | nan | nan |
| `oceania` | 16 | 0/16 | nan | nan |
| `south_america` | 17 | 0/17 | nan | nan |

A positive mean CRPSS is the Phase 2 exit-gate direction (`docs/ROADMAP.md`: CRPSS > 0 of calibrated vs raw ensemble) **on this hindcast sample only**. Cell-level `n_eval` and `insufficient` flags follow MIN_SAMPLE = 10 (2026-11-14 rules 4–5).
