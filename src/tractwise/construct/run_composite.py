"""Run the composite grid and write tables (spec 7.1 factor 5, 7.4)."""

from __future__ import annotations

import pandas as pd

from tractwise.construct.composite import METHODS, agreement, run_grid
from tractwise.construct.data import Dataset, load_dataset
from tractwise.construct.domain import load_experiments
from tractwise.construct.run_domains import OUT_DIR, TABLES_DIR
from tractwise.registry import Registry

BASE = "C1_base"


def run_composite(registry: Registry, year: int, ds: Dataset | None = None) -> dict[str, pd.DataFrame]:
    cfg = load_experiments()
    ds = ds or load_dataset(registry, year)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    g = run_grid(ds, cfg)
    scores = g.pop("scores")
    g.pop("domain_scores")
    # (1) method crossing within the base composite
    ref_key = (BASE, "equal_weight_z", "equal_weight_z")
    rows = []
    for (c, dm, cm), s in scores.items():
        if c == BASE:
            rows.append({"domain_method": dm, "composite_method": cm, **agreement(scores[ref_key], s, ds.meta)})
    g["base_method_cross"] = pd.DataFrame(rows)
    # (2) across composite configurations, same methods (equal-weight everything and PCA/PCA, EFA/EFA)
    rows = []
    for m in ("equal_weight_z", "pca", "efa"):
        base = scores.get((BASE, m, m))
        for (c, dm, cm), s in scores.items():
            if dm == m and cm == m and base is not None:
                rows.append({"composite": c, "method": m, **agreement(base, s, ds.meta)})
    g["config_vs_base"] = pd.DataFrame(rows)
    # persist the matched-method scores for later stages
    keep = pd.DataFrame({f"{c}|{dm}|{cm}": s for (c, dm, cm), s in scores.items() if dm == cm})
    keep.insert(0, "GEOID", ds.geoid.to_numpy())
    (OUT_DIR).mkdir(parents=True, exist_ok=True)
    keep.to_parquet(OUT_DIR / "composite_scores_matched.parquet")
    for k, v in g.items():
        v.to_csv(TABLES_DIR / f"composite_{k}.csv", index=k == "domain_corr")
    return g
