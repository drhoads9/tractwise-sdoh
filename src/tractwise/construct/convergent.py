"""Convergent validity against benchmark indices (spec 7.4). No outcome data are used."""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise import benchmarks
from tractwise.construct.composite import METHODS, run_grid
from tractwise.construct.data import Dataset
from tractwise.construct.domain import load_experiments

BENCH_COLS = {
    "SVI_overall": ("svi", "RPL_THEMES"),
    "SVI_theme1_socioeconomic": ("svi", "RPL_THEME1"),
    "SVI_theme2_household": ("svi", "RPL_THEME2"),
    "SVI_theme3_minority": ("svi", "RPL_THEME3"),
    "SVI_theme4_housing_transport": ("svi", "RPL_THEME4"),
    "SVI_ex_minority": ("svi", "RPL_EX_MINORITY"),
    "SDI": ("sdi", "sdi"),
}


def benchmark_frame(ds: Dataset, adi: pd.DataFrame | None = None) -> pd.DataFrame:
    svi, sdi = benchmarks.load_svi_2022(), benchmarks.load_sdi_2022()
    out = pd.DataFrame(index=ds.values.index)
    g = ds.geoid
    for name, (src, col) in BENCH_COLS.items():
        t = svi if src == "svi" else sdi
        out[name] = g.map(t[col]).to_numpy()
    out["Poverty_only"] = ds.values["INC_POV"].to_numpy()
    if adi is not None:
        for c in adi.columns:
            out[c] = g.map(adi[c]).to_numpy()
    return out


def convergent(ds: Dataset, cfg: dict | None = None, adi: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    cfg = cfg or load_experiments()
    grid = run_grid(ds, cfg)
    bm = benchmark_frame(ds, adi)
    rows = []
    # domain scores (matched method) and composites (matched methods) from the grid
    for (dname, method), s in grid["domain_scores"].items():
        if s is None:
            continue
        for b in bm.columns:
            ok = s.notna() & bm[b].notna()
            rows.append({"kind": "domain", "score": dname, "method": method, "benchmark": b, "n": int(ok.sum()),
                         "spearman": float(s[ok].corr(bm[b][ok], method="spearman"))})
    for (c, dm, cm), s in grid["scores"].items():
        if dm != cm:
            continue
        for b in bm.columns:
            ok = s.notna() & bm[b].notna()
            rows.append({"kind": "composite", "score": c, "method": cm, "benchmark": b, "n": int(ok.sum()),
                         "spearman": float(s[ok].corr(bm[b][ok], method="spearman"))})
    # benchmark-benchmark reference correlations
    ref = bm.corr(method="spearman")
    return {"convergent": pd.DataFrame(rows), "benchmark_corr": ref}
