"""Monte Carlo reliability and classification stability for a Phase 3 specification (spec 6, Phase 2 engine)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise.construct.data import Dataset
from tractwise.construct.run_domains import TABLES_DIR
from tractwise.construct.scorer import FixedSpecScorer
from tractwise.registry import Registry
from tractwise.uncertainty import montecarlo as mc
from tractwise.uncertainty.outputs import per_tract_outputs, reliability_table

SPECS = {
    "equal_weight": ("equal_weight_z", "equal_weight_z"),
    "pca": ("pca", "pca"),
}
DOMAINS = {
    "income": ["INC_UNEMP", "INC_MEDHHI_INV", "INC_POV"],
    "housing": ["HOU_PLUMB", "HOU_KITCH", "HOU_MOBILE", "HOU_CROWD"],
    "transportation": ["TRN_LONG45", "TRN_LONG60", "TRN_NOVEH"],
}


def run_mc_spec(registry: Registry, ds: Dataset, spec: str, year: int, *, n_draws: int = 500, seed: int | None = None, log=print) -> dict:
    dm, cm = SPECS[spec]
    scorer = FixedSpecScorer(ds, DOMAINS, dm, cm)
    vals = scorer.point_matrix(ds)
    se = ds.se[scorer.names].to_numpy(float)
    n, m = len(vals), len(scorer.score_names)
    moments, classes = mc.MomentReducer(n, m), mc.ClassReducer(n, m)
    info = mc.run(vals, se, scorer.names, registry, scorer, [moments, classes], n_draws=n_draws,
                  seed=mc.DEFAULT_SEED if seed is None else seed, log=log)
    point = scorer(vals)
    per = per_tract_outputs(ds.geoid, scorer.score_names, point, moments, classes, None)
    pt = pd.DataFrame(point, columns=scorer.score_names)
    sd = pd.DataFrame(moments.sd, columns=scorer.score_names)
    groups = {
        "urban_rural": ds.meta["urban"].map({True: "urban", False: "rural"}).reset_index(drop=True),
        "population_tercile": pd.qcut(ds.meta["population"].reset_index(drop=True), 3, labels=["small", "medium", "large"]).astype(object),
        "region": ds.meta["region"].reset_index(drop=True),
    }
    rel = reliability_table(pt, sd, groups).assign(spec=spec)
    comp = per["composite"]
    top_point = comp["pct_rank"] > 0.9
    p_top = comp["p_top_decile"]
    summ = {
        "spec": spec, "n_draws": info.n_draws, "seed": info.seed, "n_composite": int(comp["score"].notna().sum()),
        "composite_quintile_stable_share": float(np.nanmean(comp["quintile_stable"].astype(float))),
        "composite_median_se": float(np.nanmedian(comp["se"])),
        "top_decile_n": int(top_point.sum()),
        "top_decile_stable_ge80": float((p_top[top_point] >= 0.8).mean()),
        "top_decile_borderline_20_80": float(((p_top[top_point] >= 0.2) & (p_top[top_point] < 0.8)).mean()),
        "top_decile_unlikely_lt20": float((p_top[top_point] < 0.2).mean()),
    }
    for s_name in scorer.score_names:
        summ[f"reliability_{s_name}"] = float(rel[(rel.score == s_name) & (rel.group == "all")].reliability.iloc[0])
    # OQ-NULLSE: with/without the tracts whose income SE was imputed (coded median income)
    from tractwise.uncertainty.stage import se_paths

    imputed = pd.read_parquet(se_paths(year)["imputed"])["INC_MEDHHI_INV"].to_numpy()
    from tractwise.uncertainty.outputs import reliability

    ci = comp["score"].notna().to_numpy()
    summ["n_imputed_income_in_composite"] = int((imputed & ci).sum())
    summ["reliability_composite_without_imputed"] = float(reliability(point[~imputed, -1], moments.sd[~imputed, -1]))
    stab = comp["quintile_stable"].astype(float)
    summ["quintile_stable_share_imputed"] = float(np.nanmean(stab[imputed]))
    summ["quintile_stable_share_other"] = float(np.nanmean(stab[~imputed]))
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    rel.to_csv(TABLES_DIR / f"mc_reliability_{spec}.csv", index=False)
    return summ
