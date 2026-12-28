"""Check that registry housing variables reproduce the SVI 2022 housing items (addendum A.2, SVI documentation task).

SVI 2022 is built on ACS 2018-2022, so the check runs on our ACS 2022 vintage. SVI percentages are published to one decimal.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise import benchmarks
from tractwise.acs import fetch as acs_fetch
from tractwise.construct.housing3b import TABLES_DIR
from tractwise.pipeline import load_phase1
from tractwise.registry import Registry


def svi_reproduction(registry: Registry, year: int = 2022) -> pd.DataFrame:
    out = load_phase1(registry, year)
    vals = out.derived.values.copy()
    vals.index = pd.Index(out.clean["GEOID"].to_numpy())
    clean = out.clean.set_index(pd.Index(out.clean["GEOID"].to_numpy()))
    svi = benchmarks.load_svi_housing_items()
    rows = []
    for vid, (ecol, epcol) in benchmarks.SVI_HOUSING_ITEMS.items():
        if vid not in registry.by_id or ecol not in svi:
            continue
        v = registry.by_id[vid]
        ours_num = clean[list(v.numerator_cells)].sum(axis=1, skipna=False)
        ours_pct = vals[vid] * 100
        j = pd.concat([ours_num.rename("ours_n"), ours_pct.rename("ours_pct"), svi[[ecol, epcol]]], axis=1, join="inner")
        ok = j.notna().all(axis=1)
        jj = j[ok]
        d_n = (jj["ours_n"] - jj[ecol]).abs()
        d_p = (jj["ours_pct"] - jj[epcol]).abs()
        rows.append({
            "variable": vid, "svi_estimate": ecol, "svi_percent": epcol, "n_tracts_compared": int(ok.sum()),
            "national_count_ours": float(jj["ours_n"].sum()), "national_count_svi": float(jj[ecol].sum()),
            "share_count_equal": float((d_n < 0.5).mean()), "max_abs_count_diff": float(d_n.max()),
            "share_percent_within_0.05pp": float((d_p <= 0.0501).mean()), "share_percent_within_0.5pp": float((d_p <= 0.5).mean()),
            "max_abs_percent_diff_pp": float(d_p.max()), "pearson_percent": float(jj["ours_pct"].corr(jj[epcol])),
        })
    t = pd.DataFrame(rows)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    t.to_csv(TABLES_DIR / "svi_reproduction_2022.csv", index=False)
    return t
