"""National validation of the approximation-formula SEs against replicate-based SEs (OQ-VRE, option A).

Replicate (VRE) files: one zip per (table, state) with one row per (GEOID, ORDER) holding ESTIMATE, MOE
and Var_Rep1..80 (replicate estimates); ORDER equals the cell's line number. Exact SE for a statistic f
of cells (Census successive-difference replication): sqrt(4/80 * sum_r (f(rep_r) - f(estimate))^2).
Only single-table proportion variables without a subtracted denominator can be computed exactly here.

The approximation SE under test is read from the pipeline output (`acs{year}_derived_se.parquet`), so
the validation exercises exactly what Phase 2 produces rather than a re-implementation.
"""

from __future__ import annotations

import io
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from tractwise import paths
from tractwise.provenance import ensure_manifest_entry
from tractwise.registry import Registry

BASE = "https://www2.census.gov/programs-surveys/acs/replicate_estimates/{year}/data/5-year/140"
REPS = [f"Var_Rep{i}" for i in range(1, 81)]
STATES = [f"{i:02d}" for i in range(1, 57) if i not in (3, 7, 14, 43, 52)]  # 50 states + DC
BINS = [(0, 0), (1, 10), (11, 50), (51, 200), (201, float("inf"))]
BIN_LABELS = ["0", "1-10", "11-50", "51-200", ">200"]


def vre_dir(year: int) -> Path:
    return paths.RAW_DIR / "vre" / "national" / str(year)


def covered_tables() -> set[str]:
    """Tables with tract-level replicates (list derived from the Census VRE table list in Phase 1)."""
    f = paths.RAW_DIR / "vre" / "tract_tables.txt"
    return {ln.strip() for ln in f.read_text().splitlines() if ln.strip()}


def validation_variables(registry: Registry) -> list[tuple[str, str, list[int], list[int]]]:
    """(variable id, table, numerator line numbers, denominator line numbers) for exactly computable core variables."""
    out = []
    covered = covered_tables()
    for v in registry.variables:
        if v.role != "core" or v.kind != "proportion" or v.denominator_subtract_cells:
            continue
        cells = list(v.numerator_cells) + list(v.denominator_cells or ())
        tbls = {c.split("_")[0] for c in cells}
        if len(tbls) != 1 or not tbls <= covered:
            continue
        num = [int(c.split("_")[1][:3]) for c in v.numerator_cells]
        den = [int(c.split("_")[1][:3]) for c in v.denominator_cells]
        out.append((v.id, tbls.pop(), num, den))
    return out


def download(tables: list[str], year: int, *, states: list[str] = STATES, pause: float = 0.3, log=print) -> None:
    """Throttled, resumable download of tract replicate zips (the host returns 429 under bursts)."""
    d = vre_dir(year)
    d.mkdir(parents=True, exist_ok=True)
    sess = requests.Session()
    for t in tables:
        for s in states:
            f = d / f"{t}_{s}.csv.zip"
            url = f"{BASE.format(year=year)}/{t}_{s}.csv.zip"
            if f.is_file() and f.stat().st_size > 0:
                ensure_manifest_entry(f"census_acs5_{year}_vre_tract_{t}", url, f)  # heals an interrupted run
                continue
            for attempt in range(8):
                r = sess.get(url, timeout=120)
                if r.status_code == 429:
                    time.sleep(3 * (attempt + 1))
                    continue
                r.raise_for_status()
                break
            else:
                raise RuntimeError(f"gave up on {url} after repeated 429 responses")
            tmp = f.with_suffix(".part")
            tmp.write_bytes(r.content)
            tmp.rename(f)
            ensure_manifest_entry(f"census_acs5_{year}_vre_tract_{t}", url, f)
            time.sleep(pause)
        log(f"  {t}: done")


def read_zip(path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        # Only numeric columns are needed; the name columns contain non-UTF-8 characters (for example "Doña Ana").
        d = pd.read_csv(io.BytesIO(z.read(name)), dtype={"GEOID": str, "ORDER": str},
                        usecols=["GEOID", "ORDER", "ESTIMATE", "MOE", *REPS], encoding="latin-1")
    d = d.dropna(subset=["GEOID"])
    d["GEOID"] = d["GEOID"].str[-11:]  # "1400000US10001040100" -> 11-digit tract GEOID
    d["ORDER"] = d["ORDER"].astype(float).astype(int)
    return d


def _stack(tbl_df: pd.DataFrame, orders: list[int], geoids: pd.Index):
    est, rep = [], []
    for o in orders:
        s = tbl_df[tbl_df["ORDER"] == o].set_index("GEOID").reindex(geoids)
        est.append(s["ESTIMATE"].to_numpy(float))
        rep.append(s[REPS].to_numpy(float))
    return np.stack(est, 1), np.stack(rep, 1)


def exact_se(f_est: np.ndarray, f_rep: np.ndarray) -> np.ndarray:
    return np.sqrt(4.0 / 80.0 * ((f_rep - f_est[:, None]) ** 2).sum(axis=1))


def exact_proportion_se(tbl_df: pd.DataFrame, num: list[int], den: list[int]) -> pd.DataFrame:
    geoids = pd.Index(sorted(tbl_df["GEOID"].unique()))
    n_est, n_rep = _stack(tbl_df, num, geoids)
    d_est, d_rep = _stack(tbl_df, den, geoids)
    n_e, d_e = n_est.sum(1), d_est.sum(1)
    n_r, d_r = n_rep.sum(1), d_rep.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = np.where(d_e > 0, n_e / d_e, np.nan)
        p_rep = n_r / d_r
    return pd.DataFrame({"GEOID": geoids, "vre_estimate": p, "vre_numerator": n_e, "se_exact": exact_se(p, p_rep)})


def validate(registry: Registry, year: int, se: pd.DataFrame, values: pd.DataFrame, *, log=print) -> pd.DataFrame:
    """Tract-level comparison rows: variable, GEOID, numerator estimate, exact SE, approximation SE, ratio."""
    rows = []
    se = se.set_index("GEOID")
    values = values.set_index("GEOID") if "GEOID" in values.columns else values
    for var, tbl, num, den in validation_variables(registry):
        parts = []
        for s in STATES:
            f = vre_dir(year) / f"{tbl}_{s}.csv.zip"
            if not f.is_file():
                continue
            parts.append(exact_proportion_se(read_zip(f), num, den))
        if not parts:
            continue
        ex = pd.concat(parts, ignore_index=True)
        ex["variable"] = var
        ex["se_approx"] = ex["GEOID"].map(se[var])
        ex["pipeline_estimate"] = ex["GEOID"].map(values[var])
        rows.append(ex)
        log(f"  {var}: {len(ex):,} tracts")
    return pd.concat(rows, ignore_index=True)


def summarize(cmp: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Ratio approx/exact SE by variable and by numerator size. Tracts whose exact SE is 0 (all replicates
    equal the estimate; the approximation is positive there) are counted but excluded from ratios."""
    c = cmp.copy()
    counts = c.groupby("variable").agg(
        n_total=("GEOID", "size"),
        n_exact_zero=("se_exact", lambda s: int((s == 0).sum())),
        n_exact_missing=("se_exact", lambda s: int(s.isna().sum())),
    )
    ok = c["se_exact"].notna() & (c["se_exact"] > 0) & c["se_approx"].notna()
    c = c[ok].copy()
    c["ratio"] = c["se_approx"] / c["se_exact"]

    def agg(g: pd.DataFrame) -> pd.Series:
        r = g["ratio"]
        pos = r[r > 0]
        return pd.Series({
            "n_tracts": len(g),
            "median_ratio": r.median(),
            "p10": r.quantile(0.1),
            "p90": r.quantile(0.9),
            "share_approx_larger": (r > 1).mean(),
            "share_within_20pct": ((r > 0.8) & (r < 1.25)).mean(),
            "mean_log_ratio": np.log(pos).mean(),  # tracts with approximation SE 0 (one tract) are skipped
            "n_approx_zero": int((r == 0).sum()),
        })

    by_var = counts.join(c.groupby("variable").apply(agg, include_groups=False))
    c["numerator_bin"] = pd.cut(
        c["vre_numerator"], [-0.5, 0.5, 10.5, 50.5, 200.5, np.inf], labels=BIN_LABELS
    )
    by_bin = c.groupby(["variable", "numerator_bin"], observed=True).apply(agg, include_groups=False)
    check = {
        "n_compared": int(len(c)),
        "max_abs_estimate_diff": float(np.nanmax(np.abs(c["vre_estimate"] - c["pipeline_estimate"]))),
    }
    return by_var, by_bin, check
