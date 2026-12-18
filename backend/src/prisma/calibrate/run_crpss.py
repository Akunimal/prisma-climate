"""Phase 2 CRPSS runner: calibrated vs raw GEFS ensemble (hindcast-labelled).

Usage::

    python -m prisma.calibrate.run_crpss            # full default window
    python -m prisma.calibrate.run_crpss --smoke    # tiny real-data path
    python -m prisma.calibrate.run_crpss --synthetic # offline synthetic only

Implements docs/design/HINDCAST.md and docs/EVALUATION_PROTOCOL.md as
amended. Every artifact is labelled ``hindcast`` with provider and
retrieval date (2026-11-11 amendment). This command does **not** write
operational-archive leaderboard numbers; the 15-issue-date gate still
gates Phase 1 publication and is not overridden here.

Train/eval are strictly split by issue date; EMOS and quantile mapping
are fitted on train only (protocol §3, §8 ablation on train window).

Forecast → local-day mapping (amendment 2026-11-15 §2b, ``CACHE_RULE``):
the verifying local day is V = t + L (America/Argentina/Buenos_Aires,
UTC−3). The cached t2m_max is the max of the TMAX period messages whose
idx labels state periods fully inside [03Z V, 03Z V+1) — 06-12, 12-18
and 18-24 UTC of V — and t2m_min the min of the TMIN messages for
06-12 and 12-18 UTC of V. Legacy single-message rows (Run A) stay in the
same cache file with ``rule`` NaN so Run A remains reproducible.

Two training designs (protocol amendment, Run A vs Run B):

* default — one chronological split (``--n-train``) over the whole window;
* ``--rolling`` — per issue date D, fit on the ``ROLLING_WINDOW`` most
  recent issue dates whose verifying local day ended at least one full
  day before D (``t + L + 2 ≤ D``: issue 00Z on D is 21:00 local on D−1,
  so local day D−1 has not ended at issue time). No information from D or
  later is ever used for fitting.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..hindcast.gefs import (
    GLOBAL_CACHE_RULE,
    HINDCAST_LABEL,
    LEAD_DAYS_DEFAULT,
    MEMBERS,
    PROVIDER,
    StationPoint,
    fetch_member_local_day,
    fetch_member_local_day_global,
    hindcast_metadata,
    issue_dates_between,
    local_day_utc_bounds,
    split_train_eval,
)
from ..ingest.base import find_repo_root, load_all_regions, load_yaml
from ..verify.metrics import crps_ensemble, crpss
from .emos import MIN_TRAINING, fit_emos_gaussian
from .quantile_mapping import fit_quantile_mapping

# regtemp capture: 365 local days ending 2026-11-10 (see HINDCAST.md §7).
# Train/eval must fit inside that observation window.
DEFAULT_N_TRAIN = 180
DEFAULT_N_EVAL = 180
# 2026-11-14 rules 4–5: fewer training pairs than this ⇒ insufficient.
MIN_SAMPLE = 10
# Fixed by the amendment before any Run B numbers were seen; never tuned.
ROLLING_WINDOW = 45
# Corrected local-day mapping (amendment 2026-11-15 §2b): rows with this
# rule are the Run B forecast values; legacy single-message rows (Run A)
# keep rule NaN in the same cache file and are never scored by evaluate_*.
CACHE_RULE = "localday-3p-v1"
GLOBAL_LEADS_DEFAULT = (1, 3, 7, 10, 14)
OUT_DIR_REL = Path("results") / "hindcast"
GLOBAL_OUT_DIR_REL = Path("results") / "hindcast_global"
CACHE_REL = Path("data") / "cache" / "hindcast"
IEM_CACHE_REL = CACHE_REL / "iem_metar_global.parquet"
REGTEMP_REL = Path("data") / "smn_probe" / "regtemp" / "registro_temperatura365d_smn.txt"
CATALOGUE_REL = Path("data") / "smn_probe" / "estaciones" / "estaciones_smn.txt"
REGION_REL = Path("configs") / "regions" / "argentina.yaml"


def load_stations(root: Path) -> list[StationPoint]:
    region = load_yaml(root / REGION_REL)
    return [
        StationPoint(station_id=str(s["id"]), lat=float(s["lat"]), lon=float(s["lon"]))
        for s in region["stations"]
    ]


def load_global_stations(root: Path, *, include_argentina: bool = True) -> list[StationPoint]:
    """Load vetted stations across all active regions with IANA timezones."""
    all_regions = load_all_regions(root)
    out: list[StationPoint] = []
    for s in all_regions.get("stations", []):
        reg = str(s.get("region", "argentina"))
        if not include_argentina and reg == "argentina":
            continue
        out.append(
            StationPoint(
                station_id=str(s["id"]),
                lat=float(s["lat"]),
                lon=float(s["lon"]),
                timezone=str(s.get("timezone", "UTC")),
                region=reg,
            )
        )
    return out


def global_station_locations(root: Path, *, include_argentina: bool = True) -> dict[str, str]:
    """Map station_id -> human-readable location name across configured regions."""
    all_regions = load_all_regions(root)
    return {
        str(s["id"]): str(s["name"])
        for s in all_regions.get("stations", [])
        if include_argentina or str(s.get("region", "argentina")) != "argentina"
    }


def load_observations(root: Path) -> pd.DataFrame:
    """Long frame location × variable × time from the regtemp capture."""
    from ..report.smn_leg import (
        build_smn_frame,
        parse_catalogue_nro_names,
        parse_regtemp,
        resolve_region_stations,
    )

    regtemp_path = root / REGTEMP_REL
    catalogue_path = root / CATALOGUE_REL
    region = load_yaml(root / REGION_REL)
    if not regtemp_path.is_file():
        raise FileNotFoundError(f"regtemp capture missing: {regtemp_path}")
    if not catalogue_path.is_file():
        raise FileNotFoundError(f"SMN catalogue missing: {catalogue_path}")
    regtemp = parse_regtemp(regtemp_path)
    catalogue = parse_catalogue_nro_names(catalogue_path)
    resolution = resolve_region_stations(region, catalogue, set(regtemp["regtemp_name"]))
    frame = build_smn_frame(regtemp, resolution)
    if frame.empty:
        raise ValueError("no resolved station-days in regtemp capture")
    return frame


def load_global_observations(
    root: Path,
    *,
    iem_parquet: Path | None = None,
    include_argentina: bool = True,
) -> pd.DataFrame:
    """Load quality-ok global observations (IEM METAR + optional SMN regtemp)."""
    iem_path = iem_parquet if iem_parquet is not None else root / IEM_CACHE_REL
    if not iem_path.is_file():
        raise FileNotFoundError(
            f"global IEM METAR cache missing: {iem_path} "
            "(run scripts/fetch_iem_hindcast_obs.py first)"
        )
    iem = pd.read_parquet(iem_path)
    if not iem.empty and "quality_flag" in iem.columns:
        iem = iem[iem["quality_flag"] == "ok"].copy()
    frames = [iem[["location", "variable", "time", "value"]]] if not iem.empty else []
    if include_argentina:
        smn = load_observations(root)
        frames.append(smn[["location", "variable", "time", "value"]])
    if not frames:
        raise ValueError("no valid global observations found")
    return pd.concat(frames, ignore_index=True)


def obs_lookup(frame: pd.DataFrame) -> dict[tuple[str, str, date], float]:
    out: dict[tuple[str, str, date], float] = {}
    for row in frame.itertuples(index=False):
        key = (str(row.location), str(row.variable), pd.Timestamp(row.time).date())
        out[key] = float(row.value)
    return out


def location_to_station_id(root: Path) -> dict[str, str]:
    region = load_yaml(root / REGION_REL)
    return {str(s["name"]): str(s["id"]) for s in region["stations"]}


def score_case(
    members: np.ndarray,
    observation: float,
    *,
    emos_params: Any | None,
    qm: Any | None,
) -> dict[str, float]:
    """Raw fair CRPS + calibrated CRPS for one (members, obs) case."""
    raw = crps_ensemble(members, observation)
    out = {"crps_raw": raw}
    if emos_params is not None:
        ens_mean = float(members.mean())
        ens_std = float(members.std(ddof=1)) if members.size > 1 else 0.0
        mu, sigma = emos_params.predict(ens_mean, ens_std)
        from .emos import crps_gaussian

        out["crps_emos"] = crps_gaussian(observation, mu, sigma)
    if qm is not None:
        mapped = qm.apply(members)
        out["crps_qm"] = crps_ensemble(mapped, observation)
    return out


def aggregate_crpss(raw: np.ndarray, cal: np.ndarray) -> float:
    both = np.isfinite(raw) & np.isfinite(cal)
    if not both.any():
        return float("nan")
    return float(crpss(cal[both], raw[both]))


def fit_calibrators(
    train_members: np.ndarray,
    train_obs: np.ndarray,
) -> tuple[Any, Any]:
    """Fit EMOS on member matrix (n_cases, n_members) and QM on ens_mean."""
    emos = fit_emos_gaussian(train_members, train_obs)
    qm = fit_quantile_mapping(train_members.mean(axis=1), train_obs)
    return emos, qm


def synthetic_dataset(
    n_train: int = 120,
    n_eval: int = 120,
    n_members: int = 31,
    n_stations: int = 3,
    seed: int = 7,
    bias: float = 2.5,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Biased, under-dispersed ensemble → calibration should help (CRPSS > 0)."""
    rng = np.random.default_rng(seed)
    # obs: seasonal-ish + noise
    t = np.arange(n_train + n_eval)
    obs_all = 18.0 + 8.0 * np.sin(2 * np.pi * t / 365.0) + rng.normal(0, 2.0, size=t.size)
    # members around biased truth
    members_all = (
        obs_all[:, None]
        + bias
        + rng.normal(0.0, 1.0, size=(t.size, n_members))
        + rng.normal(0.0, 0.8, size=(t.size, 1))  # common under-dispersion noise
    )
    # tile stations with small offsets
    train_m = np.repeat(members_all[:n_train][None, :, :], n_stations, axis=0)
    eval_m = np.repeat(members_all[n_train:][None, :, :], n_stations, axis=0)
    train_o = np.repeat(obs_all[:n_train][None, :], n_stations, axis=0)
    eval_o = np.repeat(obs_all[n_train:][None, :], n_stations, axis=0)
    # station offsets on obs only (forecast already noisy)
    offsets = np.linspace(-1.0, 1.0, n_stations)[:, None]
    train_o = train_o + offsets
    eval_o = eval_o + offsets
    return train_m, train_o, eval_m, eval_o


def run_synthetic() -> dict[str, Any]:
    train_m, train_o, eval_m, eval_o = synthetic_dataset()
    # train_m: (n_stations, n_train, n_members)
    rows = []
    for si in range(train_m.shape[0]):
        emos, qm = fit_calibrators(train_m[si], train_o[si])
        raw_scores = []
        emos_scores = []
        qm_scores = []
        for j in range(eval_m.shape[1]):
            members = eval_m[si, j]
            obs = float(eval_o[si, j])
            scored = score_case(members, obs, emos_params=emos, qm=qm)
            raw_scores.append(scored["crps_raw"])
            emos_scores.append(scored["crps_emos"])
            qm_scores.append(scored["crps_qm"])
        raw = np.asarray(raw_scores)
        rows.append(
            {
                "station_index": si,
                "n_eval": int(raw.size),
                "crps_raw": float(raw.mean()),
                "crps_emos": float(np.mean(emos_scores)),
                "crps_qm": float(np.mean(qm_scores)),
                "crpss_emos_vs_raw": aggregate_crpss(raw, np.asarray(emos_scores)),
                "crpss_qm_vs_raw": aggregate_crpss(raw, np.asarray(qm_scores)),
            }
        )
    df = pd.DataFrame(rows)
    meta = hindcast_metadata()
    meta["mode"] = "synthetic"
    meta["note"] = "synthetic biased ensemble — not a GEFS score; unit-path only"
    return {"metadata": meta, "cells": df.to_dict(orient="records")}


def _cache_path(root: Path, filename: str = "gefs_tmax_station.parquet") -> Path:
    return root / CACHE_REL / filename


def load_cache(root: Path, filename: str = "gefs_tmax_station.parquet") -> pd.DataFrame:
    path = _cache_path(root, filename)
    if path.is_file():
        return pd.read_parquet(path)
    return pd.DataFrame(
        columns=[
            "issue_date",
            "lead_day",
            "member",
            "station_id",
            "value_c",
            "layout",
            "key",
            "rule",
            "tmin_c",
        ]
    )


def save_cache(
    root: Path, frame: pd.DataFrame, filename: str = "gefs_tmax_station.parquet"
) -> None:
    path = _cache_path(root, filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    frame.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def filter_window_dates(
    dates: Sequence[date],
    *,
    start: date | None = None,
    end: date | None = None,
) -> list[date]:
    """Filter issue dates to inclusive [start, end], raising ValueError if invalid/empty."""
    if start is not None and end is not None and start > end:
        raise ValueError(f"start after end: {start} > {end}")
    out = [
        d
        for d in dates
        if (start is None or d >= start) and (end is None or d <= end)
    ]
    if not out:
        raise ValueError(f"filtered window is empty (start={start}, end={end})")
    return out


def _rule_filter(cache: pd.DataFrame, rule: str = CACHE_RULE) -> pd.DataFrame:
    """Keep only rows matching ``rule``."""
    if "rule" not in cache.columns:
        return cache
    selected = cache[cache["rule"] == rule]
    if selected.empty:
        raise ValueError(
            f"cache has no rows for rule {rule!r} — fetch the "
            "local-day window before scoring"
        )
    return selected


def fetch_window(
    root: Path,
    dates: Sequence[date],
    leads: Sequence[int],
    stations: Sequence[StationPoint],
    *,
    refresh: bool = False,
    progress: bool = True,
    max_workers: int = 8,
    cache_filename: str = "gefs_tmax_station.parquet",
    cache_rule: str = CACHE_RULE,
    fetch_fn: Any = fetch_member_local_day,
) -> pd.DataFrame:
    """Fetch (or reuse cache) member × station values for the window.

    Rows carry ``rule = cache_rule`` (local-day t2m_max in ``value_c``).
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    cache = load_cache(root, cache_filename)
    if refresh and not cache.empty and "rule" in cache.columns:
        cache = cache[cache["rule"] != cache_rule].reset_index(drop=True)
    have = set()
    if not cache.empty:
        rules = (
            cache["rule"]
            if "rule" in cache.columns
            else pd.Series(np.nan, index=cache.index)
        )
        have = {
            (
                pd.Timestamp(issue).date(),
                int(lead),
                str(member),
                str(station),
                None if pd.isna(rule) else str(rule),
            )
            for issue, lead, member, station, rule in zip(
                cache["issue_date"],
                cache["lead_day"],
                cache["member"],
                cache["station_id"],
                rules,
                strict=False,
            )
        }
    jobs: list[tuple[date, int, str, list[StationPoint]]] = []
    for issue in dates:
        for lead in leads:
            for member in MEMBERS:
                needed = [
                    st
                    for st in stations
                    if (issue, lead, member, st.station_id, cache_rule) not in have
                ]
                if needed:
                    jobs.append((issue, lead, member, needed))
    total = len(jobs)
    if progress:
        print(f"  pending member-lead slots: {total}", flush=True)
    new_rows: list[dict[str, Any]] = []
    done = 0
    lock_free_append = new_rows.append

    def _one(job: tuple[date, int, str, list[StationPoint]]) -> list[dict[str, Any]]:
        issue, lead, member, needed = job
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                fc = fetch_fn(issue, member, lead, needed)
                break
            except Exception as exc:  # flaky S3 must not kill the whole run
                last_exc = exc
                time.sleep(1 + attempt)
        else:
            raise RuntimeError(
                f"{issue.isoformat()} lead={lead} {member}: {last_exc!r}"
            ) from last_exc
        if fc is None:
            return []
        tmin = fc.values_min_c or {}
        return [
            {
                "issue_date": issue.isoformat(),
                "lead_day": lead,
                "member": member,
                "station_id": sid,
                "value_c": val,
                "layout": fc.layout,
                "key": fc.key,
                "rule": cache_rule,
                "tmin_c": tmin.get(sid, np.nan),
            }
            for sid, val in fc.values_c.items()
        ]

    failures = 0

    def _flush_cache() -> None:
        nonlocal cache
        if not new_rows:
            return
        cache = pd.concat([cache, pd.DataFrame(new_rows)], ignore_index=True)
        cache = cache.drop_duplicates(
            subset=["issue_date", "lead_day", "member", "station_id", "rule"],
            keep="last",
        )
        new_rows.clear()
        save_cache(root, cache, cache_filename)

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_one, job): job for job in jobs}
        for fut in as_completed(futures):
            job = futures[fut]
            try:
                rows = fut.result()
            except Exception as exc:  # noqa: BLE001 — log and keep going
                failures += 1
                rows = []
                print(
                    f"  job failed {job[0].isoformat()} lead={job[1]} "
                    f"{job[2]}: {exc!r}",
                    flush=True,
                )
            for row in rows:
                lock_free_append(row)
            done += 1
            if progress and done % 50 == 0:
                print(f"  fetched {done}/{total} member-lead slots", flush=True)
            if done % 1000 == 0:
                _flush_cache()
    if failures:
        print(f"  {failures} of {total} jobs failed and were skipped", flush=True)
    _flush_cache()
    return cache


def _evaluate_variable(
    cache: pd.DataFrame,
    obs: pd.DataFrame,
    stations: Sequence[StationPoint],
    *,
    n_train: int,
    leads: Sequence[int],
    variable: str,
    value_column: str,
) -> pd.DataFrame:
    """Fit on train dates, score eval dates; one row per station × lead.

    ``value_column`` is the cache column holding the forecast for
    ``variable`` (``value_c`` = local-day t2m_max, ``tmin_c`` = t2m_min).
    """
    if cache.empty:
        raise ValueError("empty hindcast cache — nothing to score")
    cache = _rule_filter(cache)
    loc_map = location_to_station_id(find_repo_root())
    # invert: station_id -> location name (region station name)
    id_to_loc = {v: k for k, v in loc_map.items()}
    obs_idx = obs_lookup(obs)

    dates = sorted({pd.Timestamp(d).date() for d in cache["issue_date"].unique()})
    # restrict to dates that have observations for scoring
    train_dates, eval_dates = split_train_eval(dates, n_train)

    station_ids = [st.station_id for st in stations]
    records: list[dict[str, Any]] = []

    for lead in leads:
        for sid in station_ids:
            # build matrices over dates
            def members_on(day: date, _lead: int = lead, _sid: str = sid) -> np.ndarray | None:
                sub = cache[
                    (cache["lead_day"] == _lead)
                    & (cache["station_id"] == _sid)
                    & (cache["issue_date"] == day.isoformat())
                ]
                by = {
                    str(r.member): float(getattr(r, value_column))
                    for r in sub.itertuples(index=False)
                }
                if len(by) < int(np.ceil(len(MEMBERS) * 4 / 5)):
                    return None
                present = [by[m] for m in MEMBERS if m in by]
                return np.asarray(present, dtype=float)

            def obs_on(
                day: date,
                variable: str,
                _lead: int = lead,
                _sid: str = sid,
            ) -> float | None:
                loc = id_to_loc.get(_sid)
                if loc is None:
                    return None
                # valid time for lead L from issue D is D+L (local calendar day)
                valid = day + timedelta(days=_lead)
                return obs_idx.get((loc, variable, valid))

            train_pairs: list[tuple[np.ndarray, float]] = []
            for day in train_dates:
                m = members_on(day)
                o = obs_on(day, variable)
                if m is None or o is None or not np.isfinite(o):
                    continue
                train_pairs.append((m, float(o)))
            if len(train_pairs) < MIN_TRAINING:
                records.append(
                    {
                        "label": HINDCAST_LABEL,
                        "station_id": sid,
                        "variable": variable,
                        "lead_day": lead,
                        "n_train": len(train_pairs),
                        "n_eval": 0,
                        "insufficient": True,
                        "crps_raw": np.nan,
                        "crps_emos": np.nan,
                        "crps_qm": np.nan,
                        "crpss_emos_vs_raw": np.nan,
                        "crpss_qm_vs_raw": np.nan,
                    }
                )
                continue

            # stack train to (n_cases, n_members) — members may differ in count if
            # some dates missing a few; require common length
            lengths = {m.shape[0] for m, _ in train_pairs}
            if len(lengths) != 1:
                # drop pairs that don't match the modal length
                def _count(L: int, pairs: list[tuple[np.ndarray, float]] = train_pairs) -> int:
                    return sum(1 for m, _ in pairs if m.shape[0] == L)

                modal = max(lengths, key=_count)
                train_pairs = [(m, o) for m, o in train_pairs if m.shape[0] == modal]
            train_members = np.stack([m for m, _ in train_pairs], axis=0)
            train_obs_arr = np.asarray([o for _, o in train_pairs], dtype=float)
            try:
                emos, qm = fit_calibrators(train_members, train_obs_arr)
            except ValueError:
                records.append(
                    {
                        "label": HINDCAST_LABEL,
                        "station_id": sid,
                        "variable": variable,
                        "lead_day": lead,
                        "n_train": len(train_pairs),
                        "n_eval": 0,
                        "insufficient": True,
                        "crps_raw": np.nan,
                        "crps_emos": np.nan,
                        "crps_qm": np.nan,
                        "crpss_emos_vs_raw": np.nan,
                        "crpss_qm_vs_raw": np.nan,
                    }
                )
                continue

            raw_list: list[float] = []
            emos_list: list[float] = []
            qm_list: list[float] = []
            for day in eval_dates:
                m = members_on(day)
                o = obs_on(day, variable)
                if m is None or o is None or not np.isfinite(o):
                    continue
                if m.shape[0] != train_members.shape[1]:
                    continue
                scored = score_case(m, float(o), emos_params=emos, qm=qm)
                raw_list.append(scored["crps_raw"])
                emos_list.append(scored["crps_emos"])
                qm_list.append(scored["crps_qm"])
            n_eval = len(raw_list)
            insufficient = n_eval < MIN_SAMPLE
            raw = np.asarray(raw_list, dtype=float)
            emos_s = np.asarray(emos_list, dtype=float)
            qm_s = np.asarray(qm_list, dtype=float)
            records.append(
                {
                    "label": HINDCAST_LABEL,
                    "station_id": sid,
                    "variable": variable,
                    "lead_day": lead,
                    "n_train": len(train_pairs),
                    "n_eval": n_eval,
                    "insufficient": insufficient,
                    "crps_raw": float(raw.mean()) if n_eval else np.nan,
                    "crps_emos": float(emos_s.mean()) if n_eval else np.nan,
                    "crps_qm": float(qm_s.mean()) if n_eval else np.nan,
                    "crpss_emos_vs_raw": (
                        np.nan if insufficient else aggregate_crpss(raw, emos_s)
                    ),
                    "crpss_qm_vs_raw": (
                        np.nan if insufficient else aggregate_crpss(raw, qm_s)
                    ),
                }
            )
    return pd.DataFrame.from_records(records)


def evaluate_from_cache(
    cache: pd.DataFrame,
    obs: pd.DataFrame,
    stations: Sequence[StationPoint],
    *,
    n_train: int,
    leads: Sequence[int],
) -> pd.DataFrame:
    """Chronological-split scores for every cached variable (t2m_max primary).

    Rows come from the CACHE_RULE forecast values only; t2m_min is scored
    only when the cache carries actual ``tmin_c`` values (a present but
    all-NaN column — the Run B TMAX-only fetch — is skipped).
    """
    value_columns = {"t2m_max": "value_c"}
    if "tmin_c" in cache.columns and cache["tmin_c"].notna().any():
        value_columns["t2m_min"] = "tmin_c"
    frames = [
        _evaluate_variable(
            cache,
            obs,
            stations,
            n_train=n_train,
            leads=leads,
            variable=variable,
            value_column=value_columns[variable],
        )
        for variable in value_columns
    ]
    return pd.concat(frames, ignore_index=True)


def rolling_train_dates(
    all_dates: Sequence[date],
    lead: int,
    issue: date,
    *,
    window: int = ROLLING_WINDOW,
    tz_name: str | None = None,
) -> list[date]:
    """Issue dates usable to fit the model issued at ``issue``.

    When ``tz_name`` is None, uses the Argentina UTC-3 rule (``t + L + 2 <= D``).
    When ``tz_name`` is set, requires the verifying local day ``t + L`` in that
    IANA timezone to end at or before ``00Z`` of ``issue``.
    """
    if tz_name is None:
        eligible = sorted(d for d in all_dates if d + timedelta(days=lead + 2) <= issue)
    else:
        issue_utc = datetime(issue.year, issue.month, issue.day, 0, 0, tzinfo=UTC)
        eligible = sorted(
            d
            for d in all_dates
            if local_day_utc_bounds(d + timedelta(days=lead), tz_name)[1] <= issue_utc
        )
    return eligible[-window:]


def _evaluate_rolling_variable(
    cache: pd.DataFrame,
    obs: pd.DataFrame,
    stations: Sequence[StationPoint],
    *,
    leads: Sequence[int],
    window: int = ROLLING_WINDOW,
    variable: str = "t2m_max",
    value_column: str = "value_c",
    return_cases: bool = False,
    cache_rule: str = CACHE_RULE,
    station_locations: Mapping[str, str] | None = None,
) -> Any:
    """Per-issue-date rolling fit (Run B / global); same cell schema as chronological."""
    if cache.empty:
        raise ValueError("empty hindcast cache — nothing to score")
    cache = _rule_filter(cache, cache_rule)
    id_to_loc = (
        dict(station_locations)
        if station_locations is not None
        else {v: k for k, v in location_to_station_id(find_repo_root()).items()}
    )
    obs_idx = obs_lookup(obs)
    dates = sorted({pd.Timestamp(d).date() for d in cache["issue_date"].unique()})
    station_by_id = {st.station_id: st for st in stations}
    station_ids = [st.station_id for st in stations]
    min_members = int(np.ceil(len(MEMBERS) * 4 / 5))

    def stack(by: dict[str, float]) -> np.ndarray | None:
        if len(by) < min_members:
            return None
        return np.asarray([by[m] for m in MEMBERS if m in by], dtype=float)

    records: list[dict[str, Any]] = []
    case_records: list[dict[str, Any]] = []

    for lead in leads:
        for sid in station_ids:
            st_obj = station_by_id[sid]
            tz_arg = st_obj.timezone if cache_rule != CACHE_RULE else None
            sub = cache[(cache["lead_day"] == lead) & (cache["station_id"] == sid)]
            members_by_date: dict[date, dict[str, float]] = {}
            for r in sub.itertuples(index=False):
                day = pd.Timestamp(r.issue_date).date()
                members_by_date.setdefault(day, {})[str(r.member)] = float(
                    getattr(r, value_column)
                )
            loc = id_to_loc.get(sid)

            def obs_at(
                day: date, _lead: int = lead, _loc: str | None = loc
            ) -> float | None:
                if _loc is None:
                    return None
                return obs_idx.get((_loc, variable, day + timedelta(days=_lead)))

            raw_list: list[float] = []
            emos_list: list[float] = []
            qm_list: list[float] = []
            scored_sizes: list[int] = []
            attempted_sizes: list[int] = []
            for issue in dates:
                eval_members = stack(members_by_date.get(issue, {}))
                eval_obs = obs_at(issue)
                if (
                    eval_members is None
                    or eval_obs is None
                    or not np.isfinite(eval_obs)
                ):
                    continue
                candidates = rolling_train_dates(
                    dates, lead, issue, window=window, tz_name=tz_arg
                )
                train_pairs: list[tuple[np.ndarray, float]] = []
                for day in candidates:
                    m = stack(members_by_date.get(day, {}))
                    o = obs_at(day)
                    if m is None or o is None or not np.isfinite(o):
                        continue
                    train_pairs.append((m, float(o)))
                attempted_sizes.append(len(train_pairs))
                if len(train_pairs) < MIN_SAMPLE:
                    continue
                lengths = {m.shape[0] for m, _ in train_pairs}
                if len(lengths) != 1:
                    modal = max(
                        lengths,
                        key=lambda L: sum(1 for m, _ in train_pairs if m.shape[0] == L),
                    )
                    train_pairs = [
                        (m, o) for m, o in train_pairs if m.shape[0] == modal
                    ]
                if len(train_pairs) < MIN_SAMPLE:
                    continue
                train_members = np.stack([m for m, _ in train_pairs], axis=0)
                train_obs_arr = np.asarray([o for _, o in train_pairs], dtype=float)
                if eval_members.shape[0] != train_members.shape[1]:
                    continue
                try:
                    emos, qm = fit_calibrators(train_members, train_obs_arr)
                except ValueError:
                    continue
                scored = score_case(
                    eval_members, float(eval_obs), emos_params=emos, qm=qm
                )
                raw_list.append(scored["crps_raw"])
                emos_list.append(scored["crps_emos"])
                qm_list.append(scored["crps_qm"])
                scored_sizes.append(len(train_pairs))
                if return_cases:
                    case_records.append(
                        {
                            "region": st_obj.region,
                            "station_id": sid,
                            "variable": variable,
                            "lead_day": lead,
                            "issue_date": issue.isoformat(),
                            "valid_date": (issue + timedelta(days=lead)).isoformat(),
                            "crps_raw": float(scored["crps_raw"]),
                            "crps_emos": float(scored["crps_emos"]),
                            "crps_qm": float(scored["crps_qm"]),
                        }
                    )

            n_eval = len(raw_list)
            if scored_sizes:
                n_train: float | int = float(np.mean(scored_sizes))
            elif attempted_sizes:
                n_train = float(np.mean(attempted_sizes))
            else:
                n_train = 0
            insufficient = n_eval < MIN_SAMPLE
            raw = np.asarray(raw_list, dtype=float)
            emos_s = np.asarray(emos_list, dtype=float)
            qm_s = np.asarray(qm_list, dtype=float)
            rec: dict[str, Any] = {
                "label": HINDCAST_LABEL,
                "station_id": sid,
                "variable": variable,
                "lead_day": lead,
                "n_train": n_train,
                "n_eval": n_eval,
                "insufficient": insufficient,
                "crps_raw": float(raw.mean()) if n_eval else np.nan,
                "crps_emos": float(emos_s.mean()) if n_eval else np.nan,
                "crps_qm": float(qm_s.mean()) if n_eval else np.nan,
                "crpss_emos_vs_raw": (
                    np.nan if insufficient else aggregate_crpss(raw, emos_s)
                ),
                "crpss_qm_vs_raw": (
                    np.nan if insufficient else aggregate_crpss(raw, qm_s)
                ),
            }
            if cache_rule != CACHE_RULE:
                rec["region"] = st_obj.region
            records.append(rec)
    cells_df = pd.DataFrame.from_records(records)
    if return_cases:
        return cells_df, pd.DataFrame.from_records(case_records)
    return cells_df


def evaluate_rolling(
    cache: pd.DataFrame,
    obs: pd.DataFrame,
    stations: Sequence[StationPoint],
    *,
    leads: Sequence[int],
    window: int = ROLLING_WINDOW,
    return_cases: bool = False,
    cache_rule: str = CACHE_RULE,
    station_locations: Mapping[str, str] | None = None,
) -> Any:
    """Rolling-45 scores for every cached variable (t2m_max primary)."""
    value_columns = {"t2m_max": "value_c"}
    if "tmin_c" in cache.columns and cache["tmin_c"].notna().any():
        value_columns["t2m_min"] = "tmin_c"
    if return_cases:
        cell_frames: list[pd.DataFrame] = []
        case_frames: list[pd.DataFrame] = []
        for variable in value_columns:
            cells_v, cases_v = _evaluate_rolling_variable(
                cache,
                obs,
                stations,
                leads=leads,
                window=window,
                variable=variable,
                value_column=value_columns[variable],
                return_cases=True,
                cache_rule=cache_rule,
                station_locations=station_locations,
            )
            cell_frames.append(cells_v)
            case_frames.append(cases_v)
        return (
            pd.concat(cell_frames, ignore_index=True),
            pd.concat(case_frames, ignore_index=True),
        )
    frames = [
        _evaluate_rolling_variable(
            cache,
            obs,
            stations,
            leads=leads,
            window=window,
            variable=variable,
            value_column=value_columns[variable],
            return_cases=False,
            cache_rule=cache_rule,
            station_locations=station_locations,
        )
        for variable in value_columns
    ]
    return pd.concat(frames, ignore_index=True)


def write_outputs(
    root: Path,
    cells: pd.DataFrame,
    meta: dict[str, Any],
    *,
    mode: str,
    cases: pd.DataFrame | None = None,
    out_dir_rel: Path = OUT_DIR_REL,
) -> list[Path]:
    out_dir = root / out_dir_rel
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    csv_path = out_dir / f"crpss_{mode}_{stamp}.csv"
    md_path = out_dir / f"crpss_{mode}_{stamp}.md"
    json_path = out_dir / f"crpss_{mode}_{stamp}.meta.json"
    cells.to_csv(csv_path, index=False)
    json_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    paths = [csv_path, md_path, json_path]
    if cases is not None and not cases.empty:
        cases_path = out_dir / f"crpss_{mode}_{stamp}.cases.parquet"
        cases.to_parquet(cases_path, index=False)
        paths.append(cases_path)

    n_cells = len(cells)
    n_ok = (
        int((~cells.get("insufficient", pd.Series([False] * n_cells))).sum())
        if n_cells
        else 0
    )

    def _mean(col: str) -> float:
        if n_cells and col in cells.columns:
            return float(cells[col].mean(skipna=True))
        return float("nan")

    mean_emos = _mean("crpss_emos_vs_raw")
    mean_qm = _mean("crpss_qm_vs_raw")
    lines = [
        "# Phase 2 hindcast CRPSS — calibrated vs raw ensemble",
        "",
        f"**Label:** `{HINDCAST_LABEL}` — provider: {PROVIDER}; "
        f"retrieved_at: {meta.get('retrieved_at')}; mode: `{mode}`.",
        "",
        "Protocol: `docs/EVALUATION_PROTOCOL.md` as amended; source design "
        "`docs/design/HINDCAST.md`. These numbers are **not** operational-archive "
        "scores and must never be mixed with the Phase 1 leaderboard series.",
        "",
        f"- Cells: {n_cells} (sufficient: {n_ok})",
        f"- Mean CRPSS EMOS vs raw: **{mean_emos:.4f}**",
        f"- Mean CRPSS QM vs raw: **{mean_qm:.4f}**",
        "",
    ]
    if "region" in cells.columns and n_cells:
        lines.extend(
            [
                "| Region | Stations | Sufficient cells | Mean EMOS CRPSS | Mean QM CRPSS |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for reg, grp in cells.groupby("region", sort=True):
            suff = grp[~grp["insufficient"]] if "insufficient" in grp.columns else grp
            n_stns = int(grp["station_id"].nunique())
            e_m = float(suff["crpss_emos_vs_raw"].mean()) if not suff.empty else float("nan")
            q_m = float(suff["crpss_qm_vs_raw"].mean()) if not suff.empty else float("nan")
            lines.append(
                f"| `{reg}` | {n_stns} | {len(suff)}/{len(grp)} | {e_m:.4f} | {q_m:.4f} |"
            )
        lines.append("")

    lines.extend(
        [
            "A positive mean CRPSS is the Phase 2 exit-gate direction "
            "(`docs/ROADMAP.md`: CRPSS > 0 of calibrated vs raw ensemble) **on this "
            "hindcast sample only**. Cell-level `n_eval` and `insufficient` flags "
            "follow MIN_SAMPLE = 10 (2026-11-14 rules 4–5).",
            "",
        ]
    )
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return [csv_path, md_path, json_path]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", action="store_true", help="offline synthetic path")
    parser.add_argument("--smoke", action="store_true", help="tiny real GEFS window")
    parser.add_argument("--refresh", action="store_true", help="ignore hindcast cache")
    parser.add_argument(
        "--scope",
        choices=("argentina", "global"),
        default="argentina",
        help="argentina (Run B SMN) or global (132 stations, IEM + SMN)",
    )
    parser.add_argument("--iem-obs", type=Path, default=None, help="path to IEM global parquet")
    parser.add_argument("--out-dir", type=Path, default=None, help="relative output directory")
    parser.add_argument("--n-train", type=int, default=DEFAULT_N_TRAIN)
    parser.add_argument(
        "--n-eval",
        type=int,
        default=DEFAULT_N_EVAL,
        help="informational; eval uses remaining dates",
    )
    parser.add_argument(
        "--leads",
        type=int,
        nargs="+",
        default=None,
        help="lead days to score",
    )
    parser.add_argument(
        "--start",
        type=date.fromisoformat,
        default=None,
        help="optional inclusive start issue date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--end",
        type=date.fromisoformat,
        default=None,
        help="optional inclusive end issue date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="parallel S3 fetch workers (default: 8)",
    )
    parser.add_argument(
        "--rolling",
        action="store_true",
        help=f"per-issue-date fit on the {ROLLING_WINDOW} most recent "
        "issue dates with observations published before the issue date "
        "(Run B); default is one chronological split",
    )
    parser.add_argument(
        "--fetch-only",
        action="store_true",
        help="download/reuse the corrected-rule cache and exit without "
        "scoring (Run B download step; resume-safe via the cache)",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.synthetic:
        result = run_synthetic()
        cells = pd.DataFrame(result["cells"])
        root = find_repo_root()
        paths = write_outputs(root, cells, result["metadata"], mode="synthetic")
        print(f"synthetic CRPSS written: {paths[0]}")
        print(cells[["station_index", "crpss_emos_vs_raw", "crpss_qm_vs_raw"]])
        # Phase 2 gate direction check on synthetic
        mean_e = float(cells["crpss_emos_vs_raw"].mean())
        print(f"mean crpss_emos_vs_raw={mean_e:.4f} (synthetic only)")
        return 0 if mean_e > 0 else 1

    root = find_repo_root()
    is_global = args.scope == "global"
    if is_global:
        stations = load_global_stations(root, include_argentina=True)
        station_locs = global_station_locations(root, include_argentina=True)
        obs = load_global_observations(root, iem_parquet=args.iem_obs, include_argentina=True)
        cache_filename = "gefs_tmax_global.parquet"
        cache_rule = GLOBAL_CACHE_RULE
        fetch_fn = fetch_member_local_day_global
        default_leads = list(GLOBAL_LEADS_DEFAULT)
        out_dir_rel = args.out_dir or GLOBAL_OUT_DIR_REL
    else:
        stations = load_stations(root)
        station_locs = None
        obs = load_observations(root)
        cache_filename = "gefs_tmax_station.parquet"
        cache_rule = CACHE_RULE
        fetch_fn = fetch_member_local_day
        default_leads = list(LEAD_DAYS_DEFAULT)
        out_dir_rel = args.out_dir or OUT_DIR_REL

    times = pd.to_datetime(obs["time"])
    obs_start, obs_end = times.min().date(), times.max().date()
    all_dates = issue_dates_between(obs_start, obs_end)
    if args.smoke:
        mid = len(all_dates) // 2
        window = all_dates[mid : mid + 20]
        n_train = 10
        leads = [1]
        print(f"SMOKE ({args.scope}) window {window[0]} → {window[-1]} leads={leads}")
    else:
        window = (
            filter_window_dates(all_dates, start=args.start, end=args.end)
            if (args.start is not None or args.end is not None)
            else all_dates
        )
        n_train = min(args.n_train, max(1, len(window) - 20))
        leads = list(args.leads) if args.leads is not None else default_leads
        print(
            f"window ({args.scope}) {window[0]} → {window[-1]} ({len(window)} days) "
            f"n_train={n_train} leads={leads}"
        )

    print(f"stations={len(stations)} members={len(MEMBERS)} provider={PROVIDER}")
    cache = fetch_window(
        root,
        window,
        leads,
        stations,
        refresh=args.refresh,
        max_workers=args.workers,
        cache_filename=cache_filename,
        cache_rule=cache_rule,
        fetch_fn=fetch_fn,
    )
    print(f"cache rows={len(cache)}")
    if args.fetch_only:
        n_rule = (
            int((cache["rule"] == cache_rule).sum())
            if "rule" in cache.columns
            else 0
        )
        print(
            f"fetch-only: {n_rule} rows for rule {cache_rule} "
            "(no scoring performed)"
        )
        return 0
    cases = None
    if args.rolling or is_global:
        print(f"training=rolling-{ROLLING_WINDOW} (per issue date)")
        cells, cases = evaluate_rolling(
            cache,
            obs,
            stations,
            leads=leads,
            return_cases=True,
            cache_rule=cache_rule,
            station_locations=station_locs,
        )
    else:
        cells = evaluate_from_cache(
            cache, obs, stations, n_train=n_train, leads=leads
        )
    meta = hindcast_metadata()
    mode_prefix = "global_" if is_global else ""
    meta["scope"] = args.scope
    meta["mode"] = f"{mode_prefix}{'smoke' if args.smoke else 'full'}"
    meta["n_train_dates"] = n_train
    meta["training"] = (
        f"rolling-{ROLLING_WINDOW}" if (args.rolling or is_global) else f"chronological-{n_train}"
    )
    meta["cache_rule"] = cache_rule
    meta["forecast_mapping"] = (
        "per-station IANA local day V=t+L: max over all complete 6h TMAX periods inside local day "
        "(amendment 2026-12-09)"
        if is_global
        else (
            "local day V=t+L (America/Argentina/Buenos_Aires, UTC-3): "
            "t2m_max=max(TMAX 06-12,12-18,18-24 UTC of V); "
            "every message selected by its exact idx label (amendment §2b); "
            "Run B fetches/scores t2m_max only — no TMIN (amendment §5)"
        )
    )
    meta["leads"] = list(leads)
    meta["window_start"] = window[0].isoformat()
    meta["window_end"] = window[-1].isoformat()
    meta["obs_source"] = (
        "iem-asos (global METAR, ok only) + smn-regtemp (AR)"
        if is_global
        else "smn-regtemp capture (local_calendar)"
    )
    meta["n_cells"] = int(len(cells))
    import hashlib
    inputs = [REGTEMP_REL, CATALOGUE_REL, REGION_REL]
    if is_global:
        inputs.append(args.iem_obs or IEM_CACHE_REL)
    meta["input_sha256"] = {
        str(p).replace("\\", "/"): hashlib.sha256((root / p).read_bytes()).hexdigest()
        for p in inputs
        if (root / p).is_file()
    }
    paths = write_outputs(
        root, cells, meta, mode=meta["mode"], cases=cases, out_dir_rel=out_dir_rel
    )
    print(f"wrote {paths[0]}")
    if not cells.empty and "crpss_emos_vs_raw" in cells:
        sufficient = cells.loc[~cells["insufficient"]]
        if not sufficient.empty:
            print(
                "sufficient cells:",
                len(sufficient),
                "mean crpss_emos",
                float(sufficient["crpss_emos_vs_raw"].mean()),
                "mean crpss_qm",
                float(sufficient["crpss_qm_vs_raw"].mean()),
            )
        else:
            print("all cells insufficient (MIN_SAMPLE)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
