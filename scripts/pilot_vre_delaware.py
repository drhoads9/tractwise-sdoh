"""Pilot (OQ-VRE): compare approximation-formula SEs with replicate-based SEs for covered core variables, Delaware tracts.

Exploratory evidence for the owner decision only; the production comparison is a Phase 2 task. Replicate file layout:
one row per (GEOID, ORDER) with ESTIMATE, MOE, SE and Var_Rep1..80 (replicate estimates). ORDER equals the cell's line number.
Exact SE for a statistic f of cells: sqrt(4/80 * sum_r (f(rep_r) - f(estimate))^2) (Census replicate formula).
Approximation (Census handbook): sum -> sqrt(sum SE^2); proportion -> sqrt(SE_n^2 - p^2 SE_d^2)/d, falling back to the ratio
formula sqrt(SE_n^2 + p^2 SE_d^2)/d when the radicand is negative; SE = published MOE / 1.645.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise import paths
from tractwise.provenance import ensure_manifest_entry
from tractwise.registry import load_registry

VRE_DIR = paths.RAW_DIR / "vre" / "csv" / "140"
REPS = [f"Var_Rep{i}" for i in range(1, 81)]


def load_table(tbl: str) -> pd.DataFrame:
    d = pd.read_csv(VRE_DIR / f"{tbl}_10.csv", dtype={"GEOID": str, "ORDER": str})
    d = d.dropna(subset=["GEOID"])
    d["ORDER"] = d["ORDER"].astype(float).astype(int)
    return d


def cell_arrays(tbl_df: pd.DataFrame, orders: list[int]) -> tuple[pd.Index, np.ndarray, np.ndarray, np.ndarray]:
    """GEOIDs, estimate (n x k), SE (n x k), replicates (n x k x 80) for the given line numbers."""
    geoids = None
    est, se, rep = [], [], []
    for o in orders:
        s = tbl_df[tbl_df["ORDER"] == o].set_index("GEOID").sort_index()
        geoids = s.index if geoids is None else geoids
        assert s.index.equals(geoids)
        est.append(s["ESTIMATE"].to_numpy(float))
        se.append((s["MOE"].to_numpy(float) / 1.645))
        rep.append(s[REPS].to_numpy(float))
    return geoids, np.stack(est, 1), np.stack(se, 1), np.stack(rep, 1)


def exact_se(f_est: np.ndarray, f_rep: np.ndarray) -> np.ndarray:
    return np.sqrt(4.0 / 80.0 * ((f_rep - f_est[:, None]) ** 2).sum(axis=1))


def register_downloads() -> None:
    base = "https://www2.census.gov/programs-surveys/acs/replicate_estimates/2024/data/5-year/140"
    for z in sorted((paths.RAW_DIR / "vre").glob("*_10.csv.zip")):
        ensure_manifest_entry("census_acs5_2024_variance_replicates_tract_de", f"{base}/{z.name}", z)


def main() -> None:
    register_downloads()
    reg = load_registry()
    rows = []
    for v in reg.variables:
        if v.role != "core" or v.kind != "proportion":
            continue
        cells = list(v.numerator_cells) + list(v.denominator_cells)
        tbls = {c.split("_")[0] for c in cells}
        if len(tbls) != 1 or v.denominator_subtract_cells:
            continue
        tbl = tbls.pop()
        if not (VRE_DIR / f"{tbl}_10.csv").is_file():
            continue
        t = load_table(tbl)
        num_o = [int(c.split("_")[1][:3]) for c in v.numerator_cells]
        den_o = [int(c.split("_")[1][:3]) for c in v.denominator_cells]
        g, e_n, s_n, r_n = cell_arrays(t, num_o)
        _, e_d, s_d, r_d = cell_arrays(t, den_o)
        n_est, d_est = e_n.sum(1), e_d.sum(1)
        n_rep, d_rep = r_n.sum(1), r_d.sum(1)
        s_num, s_den = np.sqrt((s_n**2).sum(1)), np.sqrt((s_d**2).sum(1))
        ok = d_est > 0
        p = np.where(ok, n_est / np.where(ok, d_est, 1), np.nan)
        with np.errstate(invalid="ignore", divide="ignore"):
            p_rep = n_rep / d_rep
            rad = s_num**2 - p**2 * s_den**2
            approx = np.where(rad >= 0, np.sqrt(np.abs(rad)), np.sqrt(s_num**2 + p**2 * s_den**2)) / d_est
        exact = exact_se(p, p_rep)
        m = ok & np.isfinite(exact) & np.isfinite(approx) & (exact > 0)
        ratio = approx[m] / exact[m]
        rows.append({
            "variable": v.id, "n_tracts": int(m.sum()),
            "median_approx_over_exact": float(np.median(ratio)),
            "p10": float(np.quantile(ratio, 0.1)), "p90": float(np.quantile(ratio, 0.9)),
            "share_approx_larger": float((ratio > 1).mean()),
            "share_within_20pct": float(((ratio > 0.8) & (ratio < 1.25)).mean()),
        })
    out = pd.DataFrame(rows)
    print(out.round(3).to_string(index=False))
    out.to_csv(paths.INTERIM_DIR / "pilot_vre_delaware.csv", index=False)


if __name__ == "__main__":
    main()
