"""Tests for CRPSS scoring helpers — synthetic only, no network."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from prisma.calibrate.run_crpss import (
    CACHE_RULE,
    MIN_SAMPLE,
    ROLLING_WINDOW,
    aggregate_crpss,
    evaluate_rolling,
    fit_calibrators,
    load_stations,
    location_to_station_id,
    rolling_train_dates,
    run_synthetic,
    score_case,
    synthetic_dataset,
)
from prisma.hindcast.gefs import MEMBERS
from prisma.ingest.base import find_repo_root


def test_synthetic_dataset_shapes() -> None:
    tr_m, tr_o, ev_m, ev_o = synthetic_dataset(n_train=30, n_eval=20, n_stations=2)
    assert tr_m.shape[0] == 2
    assert tr_m.shape[1] == 30
    assert tr_m.shape[2] == 31
    assert ev_m.shape == (2, 20, 31)
    assert tr_o.shape == (2, 30)
    assert ev_o.shape == (2, 20)


def test_score_case_keys() -> None:
    rng = np.random.default_rng(0)
    # 12 training cases so EMOS clears MIN_TRAINING
    members = rng.normal(20, 2, size=(12, 31))
    obs = rng.normal(21, 1, size=12)
    emos, qm = fit_calibrators(members, obs)
    case = members[0]
    scored = score_case(case, float(obs[0]), emos_params=emos, qm=qm)
    assert set(scored) == {"crps_raw", "crps_emos", "crps_qm"}
    assert scored["crps_raw"] > 0
    assert np.isfinite(scored["crps_emos"])
    assert np.isfinite(scored["crps_qm"])


def test_aggregate_crpss_nan_safe() -> None:
    raw = np.array([2.0, 2.0, 2.0])
    cal = np.array([1.0, 1.0, 1.0])
    assert aggregate_crpss(raw, cal) == pytest.approx(0.5)
    assert np.isnan(aggregate_crpss(raw, np.array([np.nan, np.nan, np.nan])))


def test_run_synthetic_beats_raw() -> None:
    """Biased under-dispersed ensemble: EMOS should beat raw (CRPSS > 0)."""
    result = run_synthetic()
    cells = result["cells"]
    assert result["metadata"]["label"] == "hindcast"
    mean_emos = float(np.mean([c["crpss_emos_vs_raw"] for c in cells]))
    mean_qm = float(np.mean([c["crpss_qm_vs_raw"] for c in cells]))
    assert mean_emos > 0.0, mean_emos
    assert mean_qm > 0.0, mean_qm


def _rolling_fixture(
    n_dates: int, *, pivot_index: int | None = None
) -> tuple[object, list[date], pd.DataFrame, pd.DataFrame]:
    """One station, consecutive daily issue dates, lead 1, full 31-member cache."""
    root = find_repo_root()
    st = load_stations(root)[0]
    loc = {v: k for k, v in location_to_station_id(root).items()}[st.station_id]
    start = date(2026, 1, 1)
    dates = [start + timedelta(days=i) for i in range(n_dates)]
    rng = np.random.default_rng(3)
    means = rng.normal(10.0, 2.0, size=n_dates)
    rows = []
    for i, d in enumerate(dates):
        vals = means[i] + rng.normal(0.0, 0.5, size=len(MEMBERS))
        for m, v in zip(MEMBERS, vals, strict=True):
            rows.append(
                {
                    "issue_date": d.isoformat(),
                    "lead_day": 1,
                    "member": m,
                    "station_id": st.station_id,
                    "value_c": float(v),
                }
            )
    cache = pd.DataFrame(rows)
    # obs before the pivot look like the forecast; from the pivot on they jump
    pivot = dates[pivot_index if pivot_index is not None else n_dates - 1]
    orng = np.random.default_rng(4)
    obs_days = [start + timedelta(days=i) for i in range(n_dates + 4)]
    obs = pd.DataFrame(
        {
            "location": loc,
            "variable": "t2m_max",
            "time": [pd.Timestamp(d) for d in obs_days],
            "value": [
                (10.0 if d < pivot else 50.0) + float(orng.normal(0.0, 0.3))
                for d in obs_days
            ],
        }
    )
    return st, dates, cache, obs


def test_rolling_no_leakage_from_future_or_same_day() -> None:
    """Fit for issue D must ignore local day D-1 and later: the cycle is 00Z
    on D = 21:00 local on D-1, so D-1 has not ended at issue time. Results
    match an independent re-derivation and diverge if that info leaks in."""
    st, dates, cache, obs = _rolling_fixture(13, pivot_index=11)
    issue = dates[12]
    cells = evaluate_rolling(cache, obs, [st], leads=[1])
    assert len(cells) == 1
    row = cells.iloc[0]

    # eligibility written independently of rolling_train_dates: t + L + 2 <= D
    lead = 1
    eligible = [d for d in dates if d + timedelta(days=lead + 2) <= issue]
    assert len(eligible) == MIN_SAMPLE

    # local day D-1 as a verifying day is excluded (its day has not ended)
    d_minus_1 = issue - timedelta(days=1 + lead)  # verifying local day = D-1
    assert d_minus_1 in dates
    assert d_minus_1 + timedelta(days=lead + 1) <= issue  # old naive rule kept it
    assert d_minus_1 not in eligible
    # last eligible date verifies on D-2, the last day ended before issue time
    assert eligible[-1] + timedelta(days=lead) == issue - timedelta(days=2)

    obs_map = {
        (str(r.location), str(r.variable), pd.Timestamp(r.time).date()): float(r.value)
        for r in obs.itertuples(index=False)
    }
    sid = st.station_id

    def members_of(day: date) -> np.ndarray:
        sub = cache[
            (cache["lead_day"] == 1)
            & (cache["station_id"] == sid)
            & (cache["issue_date"] == day.isoformat())
        ]
        by = {str(r.member): float(r.value_c) for r in sub.itertuples(index=False)}
        return np.asarray([by[m] for m in MEMBERS if m in by], dtype=float)

    sid_to_loc = {v: k for k, v in location_to_station_id(find_repo_root()).items()}[sid]

    def obs_on(day: date) -> float:
        return obs_map[(sid_to_loc, "t2m_max", day + timedelta(days=lead))]

    pairs = [(members_of(d), obs_on(d)) for d in eligible]
    train_m = np.stack([m for m, _ in pairs], axis=0)
    train_o = np.asarray([o for _, o in pairs], dtype=float)
    emos, qm = fit_calibrators(train_m, train_o)
    eval_m = members_of(issue)
    eval_o = obs_on(issue)
    expected = score_case(eval_m, eval_o, emos_params=emos, qm=qm)

    assert row["crps_raw"] == pytest.approx(expected["crps_raw"], abs=1e-12)
    assert row["crps_emos"] == pytest.approx(expected["crps_emos"], abs=1e-12)
    assert row["crps_qm"] == pytest.approx(expected["crps_qm"], abs=1e-12)
    assert row["n_train"] == pytest.approx(MIN_SAMPLE)
    assert row["n_eval"] == 1
    assert bool(row["insufficient"]) is True
    assert np.isnan(row["crpss_emos_vs_raw"])

    # Leaky contrast: adding the D-1-verifying training date (pivot jumps to
    # 50 K on D-1, so its observation only exists after issue time anyway)
    # changes the fit — future information would alter the result.
    assert d_minus_1 in dates
    leak_pairs = pairs + [(members_of(d_minus_1), obs_on(d_minus_1))]
    lm = np.stack([m for m, _ in leak_pairs], axis=0)
    lo = np.asarray([o for _, o in leak_pairs], dtype=float)
    lemos, lqm = fit_calibrators(lm, lo)
    leaky = score_case(eval_m, eval_o, emos_params=lemos, qm=lqm)
    assert abs(leaky["crps_emos"] - expected["crps_emos"]) > 1.0
    assert abs(row["crps_emos"] - leaky["crps_emos"]) > 1.0


def test_rolling_train_dates_caps_and_boundaries() -> None:
    start = date(2026, 1, 1)
    dates = [start + timedelta(days=i) for i in range(120)]
    lead = 3
    issue = dates[100]
    got = rolling_train_dates(dates, lead, issue)
    assert len(got) == ROLLING_WINDOW
    # independent expectation: last eligible = issue - lead - 2 (t + L + 2 <= D)
    last_ok = (issue - timedelta(days=lead + 2) - start).days
    expected = dates[last_ok - ROLLING_WINDOW + 1 : last_ok + 1]
    assert got == expected
    assert got[-1] == issue - timedelta(days=lead + 2)
    # the date whose verifying day is D-1 is excluded
    assert issue - timedelta(days=lead + 1) not in got
    # nothing eligible before the first issue date
    assert rolling_train_dates(dates, lead, dates[0]) == []


def test_rolling_cell_below_min_sample_never_raw() -> None:
    """Fewer than MIN_SAMPLE usable dates ⇒ insufficient, all scores NaN."""
    st, _dates, cache, obs = _rolling_fixture(8)
    cells = evaluate_rolling(cache, obs, [st], leads=[1])
    row = cells.iloc[0]
    assert row["label"] == "hindcast"
    assert row["n_eval"] == 0
    assert bool(row["insufficient"]) is True
    assert np.isnan(row["crps_raw"])
    assert np.isnan(row["crps_emos"])
    assert np.isnan(row["crpss_emos_vs_raw"])
    assert np.isnan(row["crpss_qm_vs_raw"])


def test_evaluate_rolling_rule_filter_and_t2m_min() -> None:
    """Only CACHE_RULE rows are scored; t2m_min comes from tmin_c.

    Corrected rows are placed first and legacy rows last: without the rule
    filter the legacy values would win by overwrite order and the scores
    would match the legacy-only run.
    """
    st, _dates, cache, obs = _rolling_fixture(13, pivot_index=11)
    corrected = cache.copy()
    corrected["rule"] = CACHE_RULE
    corrected["value_c"] = corrected["value_c"] + 1.5
    corrected["tmin_c"] = corrected["value_c"] - 12.0
    legacy = cache.copy()
    legacy["rule"] = np.nan
    mixed = pd.concat([corrected, legacy], ignore_index=True)

    obs2 = pd.concat(
        [obs, obs.assign(variable="t2m_min", value=obs["value"] - 12.0)],
        ignore_index=True,
    )

    cells = evaluate_rolling(mixed, obs2, [st], leads=[1])
    assert set(cells["variable"]) == {"t2m_max", "t2m_min"}

    only = evaluate_rolling(corrected, obs2, [st], leads=[1])
    merged = cells.merge(
        only, on=["variable", "lead_day", "station_id"], suffixes=("_mixed", "_only")
    )
    assert len(merged) == 2
    assert list(merged["crps_raw_mixed"]) == pytest.approx(
        list(merged["crps_raw_only"])
    )

    # t2m_min was read from tmin_c (= value_c − 12) and scored against the
    # −12 obs: CRPS is translation-invariant, so it equals the t2m_max CRPS.
    by_var = cells.set_index("variable")
    assert by_var.loc["t2m_max", "crps_raw"] == pytest.approx(
        by_var.loc["t2m_min", "crps_raw"]
    )
    assert by_var.loc["t2m_max", "n_eval"] == by_var.loc["t2m_min", "n_eval"]

    # legacy-only cache (no rule column) scores different numbers → the
    # mixed run above really did select the corrected rows.
    legacy_norule = cache.copy()
    cells_legacy = evaluate_rolling(legacy_norule, obs2, [st], leads=[1])
    cmp = cells.merge(
        cells_legacy,
        on=["variable", "lead_day", "station_id"],
        suffixes=("_mixed", "_legacy"),
    )
    assert len(cmp) == 1  # legacy cache has no tmin_c → t2m_max only
    assert not np.allclose(cmp["crps_raw_mixed"], cmp["crps_raw_legacy"])


def test_evaluate_rolling_skips_all_nan_tmin_column() -> None:
    """Run B fetch keeps tmin_c as an all-NaN column → t2m_max only.

    The TMAX-only download (amendment §5) still writes a ``tmin_c`` column;
    a present-but-empty column must not produce t2m_min rows.
    """
    st, _dates, cache, obs = _rolling_fixture(13, pivot_index=11)
    corrected = cache.copy()
    corrected["rule"] = CACHE_RULE
    corrected["tmin_c"] = np.nan
    cells = evaluate_rolling(corrected, obs, [st], leads=[1])
    assert set(cells["variable"]) == {"t2m_max"}


def test_rolling_train_dates_respects_eastern_and_western_timezones() -> None:
    all_dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(10)]
    issue = date(2026, 1, 5)
    # lead=1:
    # - Pacific/Auckland (UTC+13): V = t + 1 ends at 11:00Z on V.
    #   For t = Jan 3 -> V = Jan 4 ends at Jan 4 11:00Z <= Jan 5 00:00Z (eligible!)
    auck = rolling_train_dates(all_dates, 1, issue, tz_name="Pacific/Auckland")
    assert date(2026, 1, 3) in auck
    assert date(2026, 1, 4) not in auck  # V = Jan 5 ends Jan 5 11Z > Jan 5 00Z

    # - America/Argentina/Buenos_Aires (UTC-3): V = t + 1 ends at 03:00Z on V + 1.
    #   For t = Jan 3 -> V = Jan 4 ends at Jan 5 03:00Z > Jan 5 00:00Z (NOT eligible!)
    ar = rolling_train_dates(all_dates, 1, issue, tz_name="America/Argentina/Buenos_Aires")
    assert date(2026, 1, 2) in ar
    assert date(2026, 1, 3) not in ar

    # - Pacific/Honolulu (UTC-10): V = t + 1 ends at 10:00Z on V + 1.
    hnl = rolling_train_dates(all_dates, 1, issue, tz_name="Pacific/Honolulu")
    assert date(2026, 1, 2) in hnl
    assert date(2026, 1, 3) not in hnl


def test_evaluate_rolling_global_multi_region_with_sparse_station() -> None:
    from prisma.hindcast.gefs import GLOBAL_CACHE_RULE, StationPoint

    stations = [
        StationPoint(
            "auckland_intl", -37.0, 174.8, timezone="Pacific/Auckland", region="oceania"
        ),
        StationPoint(
            "london_heathrow", 51.5, -0.5, timezone="Europe/London", region="europe"
        ),
        StationPoint(
            "port_moresby", -9.4, 147.2, timezone="Pacific/Port_Moresby", region="oceania"
        ),
    ]
    loc_map = {
        "auckland_intl": "Auckland International",
        "london_heathrow": "London Heathrow",
        "port_moresby": "Port Moresby Jacksons International",
    }
    start = date(2026, 1, 1)
    dates = [start + timedelta(days=i) for i in range(25)]
    rng = np.random.default_rng(11)
    cache_rows = []
    obs_rows = []
    for i, d in enumerate(dates):
        truth = 20.0 + 3.0 * np.sin(i / 5.0)
        for st in stations:
            vals = truth + 2.0 + rng.normal(0.0, 0.8, size=len(MEMBERS))
            for m, v in zip(MEMBERS, vals, strict=True):
                cache_rows.append(
                    {
                        "issue_date": d.isoformat(),
                        "lead_day": 1,
                        "member": m,
                        "station_id": st.station_id,
                        "value_c": float(v),
                        "layout": "modern_ap5",
                        "key": f"k_{d.isoformat()}",
                        "rule": GLOBAL_CACHE_RULE,
                        "tmin_c": np.nan,
                    }
                )
            if st.station_id != "port_moresby":
                obs_rows.append(
                    {
                        "location": loc_map[st.station_id],
                        "variable": "t2m_max",
                        "time": (d + timedelta(days=1)).isoformat(),
                        "value": float(truth + rng.normal(0.0, 0.3)),
                    }
                )

    cells = evaluate_rolling(
        pd.DataFrame(cache_rows),
        pd.DataFrame(obs_rows),
        stations,
        leads=[1],
        cache_rule=GLOBAL_CACHE_RULE,
        station_locations=loc_map,
    )
    assert set(cells["region"]) == {"oceania", "europe"}
    by_sid = cells.set_index("station_id")
    assert bool(by_sid.loc["port_moresby", "insufficient"]) is True
    assert np.isnan(by_sid.loc["port_moresby", "crpss_emos_vs_raw"])
    assert bool(by_sid.loc["auckland_intl", "insufficient"]) is False
    assert bool(by_sid.loc["london_heathrow", "insufficient"]) is False
    assert by_sid.loc["auckland_intl", "crpss_emos_vs_raw"] > 0.0
    assert by_sid.loc["london_heathrow", "crpss_emos_vs_raw"] > 0.0


def test_global_outputs_land_in_isolated_hindcast_global_dir(tmp_path: Path) -> None:
    from prisma.calibrate.run_crpss import GLOBAL_OUT_DIR_REL, write_outputs

    cells = pd.DataFrame(
        [
            {
                "label": "hindcast",
                "region": "europe",
                "station_id": "london_heathrow",
                "variable": "t2m_max",
                "lead_day": 1,
                "n_train": 15.0,
                "n_eval": 12,
                "insufficient": False,
                "crps_raw": 1.8,
                "crps_emos": 1.2,
                "crps_qm": 1.4,
                "crpss_emos_vs_raw": 0.3333,
                "crpss_qm_vs_raw": 0.2222,
            }
        ]
    )
    meta = {"label": "hindcast", "retrieved_at": "2026-12-09T00:00:00Z", "scope": "global"}
    paths = write_outputs(
        tmp_path, cells, meta, mode="global_smoke", out_dir_rel=GLOBAL_OUT_DIR_REL
    )
    assert all(p.parent == tmp_path / "results" / "hindcast_global" for p in paths)
    assert not (tmp_path / "results" / "hindcast").exists()


def test_save_cache_is_atomic_and_leaves_no_tmp(tmp_path: Path) -> None:
    from prisma.calibrate.run_crpss import CACHE_REL, save_cache

    df = pd.DataFrame(
        [
            {
                "issue_date": "2026-05-12",
                "lead_day": 1,
                "member": "gec00",
                "station_id": "buenos_aires",
                "value_c": 20.0,
            }
        ]
    )
    save_cache(tmp_path, df, "gefs_tmax_global.parquet")
    out = tmp_path / CACHE_REL / "gefs_tmax_global.parquet"
    assert out.is_file()
    assert not out.with_suffix(out.suffix + ".tmp").exists()
    assert len(pd.read_parquet(out)) == 1


def test_filter_window_dates_validates_bounds() -> None:
    from prisma.calibrate.run_crpss import filter_window_dates

    dates = [date(2026, 5, 1), date(2026, 5, 2), date(2026, 5, 3)]
    assert filter_window_dates(dates, start=date(2026, 5, 2), end=date(2026, 5, 3)) == [
        date(2026, 5, 2),
        date(2026, 5, 3),
    ]
    with pytest.raises(ValueError, match="start after end"):
        filter_window_dates(dates, start=date(2026, 5, 4), end=date(2026, 5, 2))
    with pytest.raises(ValueError, match="empty"):
        filter_window_dates(dates, start=date(2026, 6, 1), end=date(2026, 6, 5))
