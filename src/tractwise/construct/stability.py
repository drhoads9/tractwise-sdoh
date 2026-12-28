"""Stability of factor structure (spec 7.3): Tucker congruence of loadings against the national fit across Census
regions, urban/rural, and ACS vintages (refresh vs structural replication)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise.construct import factor as fa
from tractwise.construct.data import Dataset
from tractwise.construct.domain import cells_for_domain, load_experiments


def _loadings(x: pd.DataFrame) -> dict[str, np.ndarray]:
    z = ((x - x.mean()) / x.std(ddof=1)).to_numpy()
    r = fa.corr(z)
    out = {"pca": fa.pca_first(r).loadings}
    if x.shape[1] >= 3:
        out["efa_ml"] = fa.efa_ml(r, 1).loadings[:, 0]
    return out


def subgroup_stability(ds: Dataset, cols: list[str], groups: dict[str, pd.Series], min_n: int = 500) -> pd.DataFrame:
    """Tucker congruence of each subgroup's loadings against the loadings of all *other* tracts (the complement), so
    a large subgroup does not trivially match the national fit it dominates."""
    x = ds.oriented(cols).dropna()
    rows = []
    for gtype, g in groups.items():
        gi = g.reindex(x.index)
        for lab in sorted(g.dropna().unique()):
            xi = x[gi == lab]
            rest = x[gi.notna() & (gi != lab)]
            if len(xi) < min_n or len(rest) < min_n:
                continue
            nat = _loadings(rest)
            li = _loadings(xi)
            row = {"group_type": gtype, "group": lab, "n": len(xi)}
            for m in nat:
                row[f"tucker_{m}"] = fa.tucker_congruence(nat[m], li[m])
            if "efa_ml" in li:
                row["efa_min_loading"] = float(li["efa_ml"].min())
            rows.append(row)
    return pd.DataFrame(rows)


def run_subgroup_stability(ds: Dataset, cell_filter=None) -> pd.DataFrame:
    cfg = load_experiments()
    groups = {"region": ds.meta["region"],
              "urban_rural": ds.meta["urban"].map({True: "urban", False: "rural"})}
    out = []
    for dom, dcfg in cfg["domains"].items():
        for cell, cols in cells_for_domain(dcfg).items():
            if len(cols) < 3 or any(":" in c for c in cols) or (cell_filter and not cell_filter(dom, cell)):
                continue
            t = subgroup_stability(ds, cols, groups)
            out.append(t.assign(domain=dom, cell=cell))
    return pd.concat(out, ignore_index=True)


def vintage_stability(ds_a: Dataset, ds_b: Dataset, label_a: str, label_b: str) -> pd.DataFrame:
    """National loadings in two vintages for every domain cell whose variables exist in both."""
    cfg = load_experiments()
    rows = []
    for dom, dcfg in cfg["domains"].items():
        for cell, cols in cells_for_domain(dcfg).items():
            if len(cols) < 3 or any(":" in c for c in cols):
                continue
            if any(c not in ds_a.values or c not in ds_b.values for c in cols):
                rows.append({"domain": dom, "cell": cell, "note": "variable missing in one vintage"})
                continue
            xa, xb = ds_a.oriented(cols).dropna(), ds_b.oriented(cols).dropna()
            la, lb = _loadings(xa), _loadings(xb)
            ra = fa.corr(((xa - xa.mean()) / xa.std(ddof=1)).to_numpy())
            rb = fa.corr(((xb - xb.mean()) / xb.std(ddof=1)).to_numpy())
            row = {"domain": dom, "cell": cell, f"n_{label_a}": len(xa), f"n_{label_b}": len(xb),
                   "max_abs_corr_diff": float(np.abs(ra - rb).max())}
            for m in la:
                row[f"tucker_{m}"] = fa.tucker_congruence(la[m], lb[m])
                row[f"loadings_{label_a}_{m}"] = ";".join(f"{v}={l:.2f}" for v, l in zip(cols, la[m]))
                row[f"loadings_{label_b}_{m}"] = ";".join(f"{v}={l:.2f}" for v, l in zip(cols, lb[m]))
            rows.append(row)
    return pd.DataFrame(rows)
