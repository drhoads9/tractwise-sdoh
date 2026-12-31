"""Block-group-to-tract shrinkage as in the CMS CDI SAS program (cdi_construction_s1.sas, %shrink).

w = (1/S^2) / (1/S^2 + 1/t^2) with S = MOE/1.645 and t^2 the within-tract mean squared deviation of block-group values from the tract value (divisor b-1).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def tract_shrink(vals: pd.DataFrame, moe: pd.DataFrame, tract_vals: pd.DataFrame, tract_of: pd.Series, apply: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    """SAS %shrink. Returns (shrunk values, weights; NaN where not shrunk). Not shrunk if MOE missing, one BG in tract, or s2/t2 not > 0."""
    z = tract_vals.reindex(tract_of.to_numpy())
    z.index = vals.index
    bg_count = tract_of.map(tract_of.value_counts())
    out, wts = vals.copy(), pd.DataFrame(np.nan, index=vals.index, columns=vals.columns)
    if not apply:
        return out, wts
    for c in vals.columns:
        v, zt = vals[c], z[c]
        both = v.notna() & zt.notna()
        sq = ((v - zt) ** 2).where(both)
        sqdiff = sq.groupby(tract_of).transform("sum", min_count=1)  # SAS sum() of nulls is null only if all null
        t2 = sqdiff / (bg_count - 1)
        s2 = (moe[c] / 1.645) ** 2
        ok = both & moe[c].notna() & (bg_count > 1) & (s2 > 0) & (t2 > 0)
        w = (1 / s2) / ((1 / s2) + (1 / t2))
        out.loc[ok, c] = (w * v + (1 - w) * zt)[ok]
        wts.loc[ok, c] = w[ok]
    return out, wts
