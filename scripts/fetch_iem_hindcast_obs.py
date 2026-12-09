"""Fetch and cache 1-year historical global METAR observations from IEM ASOS.

Builds ``data/cache/hindcast/iem_metar_global.parquet`` (gitignored) and a
sibling ``.meta.json`` with per-region and per-station coverage statistics for
global hindcast calibration (``docs/EVALUATION_PROTOCOL.md`` amendment
2026-12-09).

Usage::

    uv run --project backend python scripts/fetch_iem_hindcast_obs.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from prisma.ingest.base import find_repo_root, load_all_regions
from prisma.ingest.metar import fetch_iem_history

DEFAULT_START = date(2025, 11, 11)
DEFAULT_END = date(2026, 11, 10)
DEFAULT_OUT = Path("data") / "cache" / "hindcast" / "iem_metar_global.parquet"


def build_coverage_summary(frame: pd.DataFrame, stations: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Summarize total, >=18h, and ok days per station and per region."""
    tmax = frame[frame["variable"] == "t2m_max"] if not frame.empty else pd.DataFrame()
    by_region: dict[str, dict[str, Any]] = {}
    station_rows: list[dict[str, Any]] = []

    for s in stations:
        reg = str(s.get("region", "unknown"))
        icao = str(s.get("icao", ""))
        sid = str(s.get("id", ""))
        loc = str(s.get("name", ""))
        sub = tmax[tmax["location"] == loc] if not tmax.empty else pd.DataFrame()
        n_ge18 = len(sub)
        n_ok = int((sub["quality_flag"] == "ok").sum()) if n_ge18 else 0
        station_rows.append(
            {
                "region": reg,
                "station_id": sid,
                "icao": icao,
                "location": loc,
                "ok_days": n_ok,
                "ge18h_days": n_ge18,
            }
        )
        reg_entry = by_region.setdefault(
            reg,
            {"stations": 0, "stations_ge300_ok": 0, "stations_ge200_ok": 0, "ok_days": []},
        )
        reg_entry["stations"] += 1
        if n_ok >= 300:
            reg_entry["stations_ge300_ok"] += 1
        if n_ok >= 200:
            reg_entry["stations_ge200_ok"] += 1
        reg_entry["ok_days"].append(n_ok)

    for reg_entry in by_region.values():
        counts = sorted(reg_entry.pop("ok_days"))
        reg_entry["min_ok_days"] = counts[0] if counts else 0
        reg_entry["median_ok_days"] = counts[len(counts) // 2] if counts else 0
        reg_entry["max_ok_days"] = counts[-1] if counts else 0

    return {
        "total_stations": len(stations),
        "stations_ge300_ok": sum(1 for r in station_rows if r["ok_days"] >= 300),
        "stations_ge200_ok": sum(1 for r in station_rows if r["ok_days"] >= 200),
        "by_region": by_region,
        "low_coverage_stations": [r for r in station_rows if r["ok_days"] < 300],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, default=DEFAULT_START)
    parser.add_argument("--end", type=date.fromisoformat, default=DEFAULT_END)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--batch-size", type=int, default=6)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)

    root = find_repo_root()
    out_path = args.out if args.out.is_absolute() else root / args.out
    meta_path = out_path.with_suffix(".meta.json")

    if out_path.is_file() and meta_path.is_file() and not args.refresh:
        print(f"reusing cached IEM observations at {out_path}")
        return 0

    all_regions = load_all_regions(root)
    stations = [
        dict(s)
        for s in all_regions.get("stations", [])
        if s.get("region") != "argentina" and "icao" in s
    ]
    print(
        f"fetching IEM ASOS history {args.start}..{args.end} for {len(stations)} stations "
        f"(batch_size={args.batch_size})",
        flush=True,
    )
    frame = fetch_iem_history(stations, args.start, args.end, batch_size=args.batch_size)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(out_path, index=False)

    summary = build_coverage_summary(frame, stations)
    meta = {
        "source": "IEM ASOS (mesonet.agron.iastate.edu/cgi-bin/request/asos.py)",
        "retrieved_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window_start": args.start.isoformat(),
        "window_end": args.end.isoformat(),
        "day_convention": "local_calendar",
        "rows": len(frame),
        "sha256_parquet": hashlib.sha256(out_path.read_bytes()).hexdigest(),
        "coverage": summary,
    }
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(
        f"wrote {out_path} ({len(frame)} rows, "
        f"{summary['stations_ge300_ok']}/{summary['total_stations']} stations >=300 ok days)",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
