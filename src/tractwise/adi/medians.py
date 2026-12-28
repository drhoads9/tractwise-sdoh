"""Bin-interpolated medians from ACS income/value/rent/cost distributions (variant M2) and their replicate-based standard errors.

The published ACS median is computed from the underlying microdata (with Pareto interpolation in some bins); here a median is interpolated
linearly from the published bin counts. M2 asks whether that approximation is close enough to the published median to serve as a replicate-based
SE for medians that have no block-group replicate table of their own.
"""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

REPS = [f"Var_Rep{i}" for i in range(1, 81)]
_MONEY = re.compile(r"\$([\d,]+)")


def parse_bin(label: str) -> tuple[float, float]:
    """(lower, upper) bounds of a bin label such as 'Less than $10,000', '$10,000 to $14,999', '$200,000 or more' (upper = next lower bound)."""
    nums = [float(m.replace(",", "")) for m in _MONEY.findall(label)]
    if label.split("!!")[-1].startswith("Less than"):
        return 0.0, nums[0]
    if "or more" in label:
        return nums[0], np.inf
    if len(nums) == 2:
        return nums[0], nums[1] + 1.0
    raise ValueError(f"cannot parse bin label: {label!r}")


def bin_table(variables: dict, table: str, first: int, last: int) -> pd.DataFrame:
    rows = []
    for i in range(first, last + 1):
        cell = f"{table}_{i:03d}"
        lo, hi = parse_bin(variables[cell + "E"]["label"])
        rows.append({"cell": cell, "order": i, "lo": lo, "hi": hi})
    return pd.DataFrame(rows)


def interp_median(counts: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Linear-interpolated median per row of `counts` (n x k). Returns (median, in_open_top_bin). Rows with no counts give NaN."""
    counts = np.asarray(counts, float)
    total = counts.sum(axis=1)
    half = total / 2.0
    cum = counts.cumsum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        idx = (cum >= half[:, None]).argmax(axis=1)
        r = np.arange(len(counts))
        c_i = counts[r, idx]
        below = cum[r, idx] - c_i
        width = hi[idx] - lo[idx]
        med = lo[idx] + (half - below) / c_i * width
    top = ~np.isfinite(hi[idx])
    med = np.where(top, np.nan, med)
    med[(total <= 0) | ~np.isfinite(total)] = np.nan
    return med, top & (total > 0)


def read_bg_zip(path: Path) -> pd.DataFrame:
    """Block-group replicate file -> columns GEOID (12-digit), ORDER, ESTIMATE, MOE, Var_Rep1..80."""
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        d = pd.read_csv(io.BytesIO(z.read(name)), dtype={"GEOID": str, "ORDER": str}, usecols=["GEOID", "ORDER", "ESTIMATE", "MOE", *REPS], encoding="latin-1")
    d = d.dropna(subset=["GEOID"])
    d["GEOID"] = d["GEOID"].str[-12:]
    d["ORDER"] = d["ORDER"].astype(float).astype(int)
    return d


def replicate_median(rep_df: pd.DataFrame, bins: pd.DataFrame) -> pd.DataFrame:
    """Interpolated point median and successive-difference replicate SE per block group from one table's replicate file."""
    geoids = pd.Index(sorted(rep_df["GEOID"].unique()))
    sub = rep_df[rep_df["ORDER"].isin(bins["order"])]
    est = sub.pivot(index="GEOID", columns="ORDER", values="ESTIMATE").reindex(index=geoids, columns=bins["order"])
    lo, hi = bins["lo"].to_numpy(), bins["hi"].to_numpy()
    m0, top = interp_median(est.to_numpy(float), lo, hi)
    reps = np.full((len(geoids), 80), np.nan)
    for j, col in enumerate(REPS):
        c = sub.pivot(index="GEOID", columns="ORDER", values=col).reindex(index=geoids, columns=bins["order"]).to_numpy(float)
        reps[:, j] = interp_median(c, lo, hi)[0]
    with np.errstate(invalid="ignore"):
        se = np.sqrt(4.0 / 80.0 * np.nansum((reps - m0[:, None]) ** 2, axis=1))
    n_ok = np.isfinite(reps).sum(axis=1)
    se = np.where((n_ok == 80) & np.isfinite(m0), se, np.nan)
    return pd.DataFrame({"median_interp": m0, "se_rep": se, "n_total": est.sum(axis=1).to_numpy(), "in_top_bin": top}, index=geoids)
