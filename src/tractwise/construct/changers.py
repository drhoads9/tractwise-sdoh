"""Who changes quintile when the construction method changes (spec 7.4): rurality, region, population, level."""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise.construct.data import Dataset
from tractwise.construct.domain import quintile
from tractwise.construct.run_domains import OUT_DIR, TABLES_DIR

BASE = "C1_base"


def run_changers(ds: Dataset) -> pd.DataFrame:
    sc = pd.read_parquet(OUT_DIR / "composite_scores_matched.parquet").drop(columns=["GEOID"])
    sc.index = ds.values.index
    ref = sc[f"{BASE}|equal_weight_z|equal_weight_z"]
    pop_t = pd.qcut(ds.meta["population"], 3, labels=["small", "medium", "large"])
    rows = []
    for m in ("equal_weight_rank", "pca", "efa"):
        alt = sc[f"{BASE}|{m}|{m}"]
        ok = ref.notna() & alt.notna()
        qa, qb = quintile(ref[ok]), quintile(alt[ok])
        chg = (qa != qb).to_numpy()
        meta = ds.meta.loc[ok]
        groups = {
            "all": pd.Series("all", index=meta.index),
            "urban_rural": meta["urban"].map({True: "urban", False: "rural"}),
            "region": meta["region"],
            "population_tercile": pop_t[ok],
            "reference_quintile": (qa.astype(int) + 1).astype(str),
        }
        for gname, g in groups.items():
            for lab, idx in g.groupby(g).groups.items():
                pos = meta.index.get_indexer(idx)
                rows.append({"alternative": m, "group_type": gname, "group": lab, "n": len(idx),
                             "share_changed_quintile": float(chg[pos].mean()),
                             "share_changed_2plus": float((np.abs(qa.to_numpy()[pos] - qb.to_numpy()[pos]) >= 2).mean())})
    out = pd.DataFrame(rows)
    out.to_csv(TABLES_DIR / "method_changers.csv", index=False)
    return out
