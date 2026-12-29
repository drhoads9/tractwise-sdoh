"""Block-group variance replicates (ACS 5-year, `.../replicate_estimates/{year}/data/5-year/150/{TABLE}_{SS}.csv.zip`) and replicate standard errors
of the *derived* ADI inputs and CDI components.

Exact SE of a statistic f of cells (Census successive-difference replication): sqrt(4/80 * sum_r (f(rep_r) - f(estimate))^2), computed on the derived
input per replicate, so multi-cell statistics (proportions, the income-disparity ratio, log inputs) keep their internal covariance.
Medians and the plumbing table (B25047) have no block-group replicates; they are handled in `se.py`.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from tractwise import paths
from tractwise.adi.medians import REPS, read_bg_zip
from tractwise.provenance import ensure_manifest_entry

BASE = "https://www2.census.gov/programs-surveys/acs/replicate_estimates/{year}/data/5-year/150"
STATES = [f"{i:02d}" for i in range(1, 57) if i not in (3, 7, 14, 43, 52)] + ["72"]  # 50 states, DC, PR


def bg_dir(year: int) -> Path:
    return paths.RAW_DIR / "vre" / "bg" / str(year)


def download(tables: list[str], year: int, states: list[str] = STATES, pause: float = 0.3, log=print) -> None:
    """Throttled, resumable download (the host returns 429 under bursts). Files land in data/raw/vre/bg/{year}/ (gitignored)."""
    d = bg_dir(year)
    d.mkdir(parents=True, exist_ok=True)
    sess = requests.Session()
    for t in tables:
        for s in states:
            f = d / f"{t}_{s}.csv.zip"
            url = f"{BASE.format(year=year)}/{t}_{s}.csv.zip"
            if f.is_file() and f.read_bytes()[:2] == b"PK":  # a WAF rejection page saved as .zip is not a valid file
                continue
            for attempt in range(10):
                r = sess.get(url, timeout=300)
                if r.status_code == 429:
                    time.sleep(3 * (attempt + 1))
                    continue
                r.raise_for_status()
                if r.content[:2] != b"PK":  # "Request Rejected" HTML page from the host's WAF
                    time.sleep(3 * (attempt + 1))
                    continue
                break
            else:
                log(f"  WARNING: {url} is not served (WAF 'Request Rejected' / 429); skipped")
                continue
            tmp = f.with_suffix(".part")
            tmp.write_bytes(r.content)
            tmp.rename(f)
            ensure_manifest_entry(f"census_acs5_{year}_vre_bg_{t}", url, f)
            time.sleep(pause)
        log(f"  {t}: done ({len(states)} states)")


def tables_for(kind: str, year: int = 2024) -> list[str]:
    """Tables whose block-group replicates carry at least one input/component (single-table derived statistics only)."""
    return sorted({t for t in _stat_tables(kind, year)})


def _stat_tables(kind: str, year: int) -> dict[str, list[str]]:
    """{table: [input or component ids whose cells all come from that table]} for ids that have block-group replicates."""
    out: dict[str, list[str]] = {}
    for sid, kind_, cells in _stats(kind, year):
        tabs = {c.split("_")[0] for c in cells}
        if kind_ == "median" or len(tabs) != 1:
            continue
        t = tabs.pop()
        if t in NO_BG_REPLICATES:
            continue
        out.setdefault(t, []).append(sid)
    return out


NO_BG_REPLICATES = {"B25047", "B15003", "B25016", "B19013", "B19113", "B25064", "B25077", "B25088", "B25032"}


def _stats(kind: str, year: int):
    if kind == "adi":
        from tractwise.adi.inputs import drop_for, load_inputs

        return [(i.id, i.kind, i.cells) for i in load_inputs() if i.id not in drop_for(year)]
    from tractwise.cdi import build as C

    return [(c.id, c.kind, [*c.num, *c.den]) for c in C.components()]


def _compute(kind: str, df: pd.DataFrame) -> pd.DataFrame:
    if kind == "adi":
        from tractwise.adi.inputs import compute_inputs

        return compute_inputs(df)
    from tractwise.cdi import build as C

    return C.component_values(df)


def available(table: str, state: str, year: int) -> bool:
    """True if a valid replicate zip is on disk (one Census file, ND B23025 for ACS 2024, is served as a 'Request Rejected' page)."""
    f = bg_dir(year) / f"{table}_{state}.csv.zip"
    return f.is_file() and f.read_bytes()[:2] == b"PK"


def _state_geoids(kind: str, year: int, state: str) -> pd.Index:
    for t in _stat_tables(kind, year):
        if available(t, state, year):
            return pd.Index(sorted(read_bg_zip(bg_dir(year) / f"{t}_{state}.csv.zip")["GEOID"].unique()))
    raise FileNotFoundError(state)


def replicate_se(kind: str, table: str, state: str, year: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(SE of the derived statistics from this table, derived point estimates recomputed from the replicate file's ESTIMATE) for one state."""
    ids = _stat_tables(kind, year)[table]
    if not available(table, state, year):  # missing file: no replicate SE (the engine falls back to the approximation for these block groups)
        g = _state_geoids(kind, year, state)
        return pd.DataFrame(np.nan, index=g, columns=ids), pd.DataFrame(np.nan, index=g, columns=ids)
    cells = sorted({c for sid, _, cs in _stats(kind, year) if sid in ids for c in cs})
    d = read_bg_zip(bg_dir(year) / f"{table}_{state}.csv.zip")
    geoids = pd.Index(sorted(d["GEOID"].unique()))
    est, rep = {}, {}
    sub = d[d["ORDER"].isin({int(c.split("_")[1]) for c in cells})]
    for c in cells:
        s = sub[sub["ORDER"] == int(c.split("_")[1])].set_index("GEOID").reindex(geoids)
        est[c], rep[c] = s["ESTIMATE"].to_numpy(float), s[REPS].to_numpy(float)
    f_est = _compute(kind, pd.DataFrame({c + "E": est[c] for c in cells}, index=geoids))[ids]
    acc, cnt = np.zeros(f_est.shape), np.zeros(f_est.shape)
    for r in range(80):
        with np.errstate(all="ignore"):
            f_r = _compute(kind, pd.DataFrame({c + "E": rep[c][:, r] for c in cells}, index=geoids))[ids]
        dv = f_r.to_numpy() - f_est.to_numpy()
        ok = np.isfinite(dv)
        acc += np.where(ok, dv, 0.0) ** 2
        cnt += ok
    # a replicate whose derived value is undefined (e.g. log of a zero ratio) is skipped and the sum rescaled; fewer than 40 usable replicates -> missing SE
    with np.errstate(all="ignore"):
        se = np.where(cnt >= 40, np.sqrt(4.0 / 80.0 * acc * 80.0 / np.maximum(cnt, 1)), np.nan)
    return pd.DataFrame(se, index=geoids, columns=ids), f_est


def replicate_pseudo_draws(kind: str, table: str, state: str, year: int) -> tuple[pd.DataFrame, np.ndarray]:
    """Derived statistics per replicate (n x ids x 80), for the replicate-direct cross-check."""
    ids = _stat_tables(kind, year)[table]
    if not available(table, state, year):
        g = _state_geoids(kind, year, state)
        return pd.DataFrame(np.nan, index=g, columns=ids), np.zeros((len(g), len(ids), 80))
    cells = sorted({c for sid, _, cs in _stats(kind, year) if sid in ids for c in cs})
    d = read_bg_zip(bg_dir(year) / f"{table}_{state}.csv.zip")
    geoids = pd.Index(sorted(d["GEOID"].unique()))
    sub = d[d["ORDER"].isin({int(c.split("_")[1]) for c in cells})]
    est, rep = {}, {}
    for c in cells:
        s = sub[sub["ORDER"] == int(c.split("_")[1])].set_index("GEOID").reindex(geoids)
        est[c], rep[c] = s["ESTIMATE"].to_numpy(float), s[REPS].to_numpy(float)
    f_est = _compute(kind, pd.DataFrame({c + "E": est[c] for c in cells}, index=geoids))[ids]
    out = np.empty((len(geoids), len(ids), 80))
    for r in range(80):
        with np.errstate(all="ignore"):
            out[:, :, r] = _compute(kind, pd.DataFrame({c + "E": rep[c][:, r] for c in cells}, index=geoids))[ids].to_numpy()
    out = np.where(np.isfinite(out), out, f_est.to_numpy()[:, :, None])  # undefined replicate value -> no deviation
    return f_est, out


def all_replicate_se(kind: str, year: int, states: list[str] | None = None, log=print) -> pd.DataFrame:
    """Replicate SE of every derived statistic that has block-group replicates, all states (cached to data/interim/adi/)."""
    f = paths.INTERIM_DIR / "adi" / f"rep_se_{kind}_acs{year}.parquet"
    if f.is_file() and states is None:
        return pd.read_parquet(f)
    parts = []
    for s in states or STATES:
        cols = []
        for t in _stat_tables(kind, year):
            se, _ = replicate_se(kind, t, s, year)
            cols.append(se)
        parts.append(pd.concat(cols, axis=1))
        log(f"  state {s}: {len(parts[-1]):,} block groups")
    out = pd.concat(parts)
    if states is None:
        out.to_parquet(f)
    return out


def covered_ids(kind: str, year: int) -> list[str]:
    return [i for ids in _stat_tables(kind, year).values() for i in ids]


def _state_cov(kind: str, year: int, state: str) -> tuple[np.ndarray, np.ndarray]:
    """(GEOIDs, covariance matrices n x pc x pc) of the derived statistics that have replicates, jointly over tables: 4/80 * sum_r d_r d_r'."""
    tabs = _stat_tables(kind, year)
    ids = covered_ids(kind, year)
    est_parts, rep_parts, idx = [], [], None
    for t in tabs:
        f_est, f_all = replicate_pseudo_draws(kind, t, state, year)
        if idx is None:
            idx = f_est.index
        sel = pd.Index(f_est.index).get_indexer(idx)
        d = f_all - f_est.to_numpy()[:, :, None]
        d = np.where(sel[:, None, None] >= 0, d[np.clip(sel, 0, None)], np.nan)
        rep_parts.append(np.nan_to_num(d))
    d = np.concatenate(rep_parts, axis=1)  # n x pc x 80
    cov = 4.0 / 80.0 * np.einsum("ikr,ilr->ikl", d, d)
    return idx.to_numpy().astype("U12"), cov.astype(np.float32)


def joint_cov(kind: str, year: int, log=print) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """National (GEOIDs, covariances, ids), cached to data/interim/adi/rep_cov_{kind}_acs{year}.npz."""
    f = paths.INTERIM_DIR / "adi" / f"rep_cov_{kind}_acs{year}.npz"
    ids = covered_ids(kind, year)
    if f.is_file():
        z = np.load(f, allow_pickle=False)
        return z["geoid"], z["cov"], list(z["ids"])
    g, c = [], []
    for s in STATES:
        gg, cc = _state_cov(kind, year, s)
        g.append(gg), c.append(cc)
        log(f"  state {s}: {len(gg):,} block groups")
    geoid, cov = np.concatenate(g), np.concatenate(c)
    np.savez(f, geoid=geoid, cov=cov, ids=np.array(ids))
    return geoid, cov, ids
