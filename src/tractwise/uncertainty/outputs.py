"""Per-tract uncertainty outputs and reliability (spec 6.3)."""

from __future__ import annotations

import warnings
from collections.abc import Sequence

import numpy as np
import pandas as pd

from tractwise.uncertainty.montecarlo import ClassReducer, DrawStore, MomentReducer, percentile_rank

REGIONS = {
    "Northeast": ["09", "23", "25", "33", "44", "50", "34", "36", "42"],
    "Midwest": ["17", "18", "26", "39", "55", "19", "20", "27", "29", "31", "38", "46"],
    "South": ["10", "11", "12", "13", "24", "37", "45", "51", "54", "01", "21", "28", "47", "05", "22", "40", "48"],
    "West": ["04", "08", "16", "30", "32", "35", "49", "56", "02", "06", "15", "41", "53"],
}
STATE_TO_REGION = {s: r for r, ss in REGIONS.items() for s in ss}
STABILITY_THRESHOLD = 0.8  # share of draws a tract must keep its quintile (configurable)


def region_of(geoid: pd.Series) -> pd.Series:
    return geoid.str[:2].map(STATE_TO_REGION)


def reliability(point: np.ndarray, sd: np.ndarray) -> float:
    """1 - mean(SE^2) / var(score) over tracts with both defined (spec 6.3)."""
    ok = np.isfinite(point) & np.isfinite(sd)
    if ok.sum() < 3:
        return float("nan")
    return float(1.0 - np.mean(sd[ok] ** 2) / np.var(point[ok], ddof=1))


def reliability_table(
    point: pd.DataFrame, sd: pd.DataFrame, groups: dict[str, pd.Series]
) -> pd.DataFrame:
    """Reliability overall and within each level of each grouping, per score."""
    rows = []
    for col in point.columns:
        rows.append({"score": col, "group": "all", "level": "all", "n": int(point[col].notna().sum()),
                     "reliability": reliability(point[col].to_numpy(), sd[col].to_numpy()),
                     "median_se": float(np.nanmedian(sd[col]))})
        for gname, g in groups.items():
            for level in g.dropna().unique():
                m = (g == level).to_numpy()
                rows.append({"score": col, "group": gname, "level": str(level), "n": int(point[col][m].notna().sum()),
                             "reliability": reliability(point[col].to_numpy()[m], sd[col].to_numpy()[m]),
                             "median_se": float(np.nanmedian(sd[col].to_numpy()[m]))})
    return pd.DataFrame(rows)


def _quantiles(arr: np.ndarray, j: int, qs: Sequence[float], invalid=None, chunk: int = 5000) -> np.ndarray:
    """Quantiles across draws of arr[:, j, :], in tract chunks (arr may be memory-mapped)."""
    n = arr.shape[0]
    out = np.full((n, len(qs)), np.nan)
    for i in range(0, n, chunk):
        block = arr[i:i + chunk, j, :].astype(float)
        if invalid is not None:
            block[block == invalid] = np.nan
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN rows (undefined scores)
            out[i:i + chunk] = np.nanquantile(block, qs, axis=1).T
    return out


def per_tract_outputs(
    geoid: pd.Series,
    score_names: Sequence[str],
    point: np.ndarray,
    moments: MomentReducer,
    classes: ClassReducer,
    store: DrawStore | None,
    *,
    stability_threshold: float = STABILITY_THRESHOLD,
) -> dict[str, pd.DataFrame]:
    """One frame per score: point score, SE, 95% interval, percentile rank and its 95% interval,
    P(each quintile), P(top decile), and whether the quintile is stable in >= threshold of draws."""
    sd = moments.sd
    pr_point = percentile_rank(point)
    qp = classes.quintile_probabilities()
    top = classes.top_decile_probability()
    out = {}
    for j, name in enumerate(score_names):
        df = pd.DataFrame({"GEOID": geoid.to_numpy(), "score": point[:, j], "se": sd[:, j],
                           "pct_rank": pr_point[:, j]})
        if store is not None:
            lo, hi = _quantiles(store.scores, j, [0.025, 0.975]).T
            df["lo95"], df["hi95"] = lo, hi
            if store.ranks is not None:
                plo, phi = _quantiles(store.ranks, j, [0.025, 0.975], invalid=0).T / 10000.0
                df["pct_lo95"], df["pct_hi95"] = plo, phi
        for k in range(5):
            df[f"p_quintile{k + 1}"] = qp[:, j, k]
        df["p_top_decile"] = top[:, j]
        defined = np.isfinite(qp[:, j, 0])
        best = np.full(len(df), np.nan)
        best[defined] = qp[defined, j, :].max(axis=1)
        df["quintile_stable"] = np.where(defined, best >= stability_threshold, np.nan)
        out[name] = df
    return out
