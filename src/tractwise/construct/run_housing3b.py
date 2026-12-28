"""Phase 3b runners: Part B point-estimate analysis, Monte Carlo, convergent validity (addendum B.1-B.5)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise import benchmarks
from tractwise.construct.convergent import benchmark_frame
from tractwise.construct.data import Dataset
from tractwise.construct.housing3b import OUT_DIR, TABLES_DIR, load_cfg
from tractwise.construct.housing3b_composite import (
    build_composites, comparison_tables, indicator_weight_tables, importance_tables, load_decisions,
)
from tractwise.registry import Registry
from tractwise.uncertainty import montecarlo as mc
from tractwise.uncertainty.outputs import per_tract_outputs, reliability, reliability_table


def candidate_names(dec: dict) -> list[str]:
    return ["C1_base", *dec["candidates"]]


def run_part_b(registry: Registry, year: int, ds: Dataset, log=print) -> dict:
    cfg, dec = load_cfg(), load_decisions()
    built = build_composites(ds, cfg, dec, candidate_names(dec), log=log)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tabs = importance_tables(built)
    tabs["indicator_weights"] = indicator_weight_tables(built, ds)
    cmp_ = comparison_tables(built, ds)
    tabs.update({f"comparison_{k}": v for k, v in cmp_.items()})
    # domain correlation matrices (composite sample)
    rows = []
    for name, b in built.items():
        D = b["domains"].where(b["sample"])
        c = D.corr()
        for a in c.columns:
            for bcol in c.columns:
                rows.append({"candidate": name, "a": a, "b": bcol, "pearson": c.loc[a, bcol], "spearman": D[a].corr(D[bcol], method="spearman")})
    tabs["domain_corr"] = pd.DataFrame(rows)
    for k, v in tabs.items():
        v.to_csv(TABLES_DIR / f"partB_{k}.csv", index=False)
    scores = pd.concat({n: pd.concat([b["domains"].add_prefix("dom_"), b["schemes"]], axis=1) for n, b in built.items()}, axis=1)
    scores.columns = ["|".join(c) for c in scores.columns]
    scores.insert(0, "GEOID", ds.geoid.to_numpy())
    scores.to_parquet(OUT_DIR / f"partB_scores_{year}.parquet")
    return {"built": built, "tables": tabs}


def run_mc_3b(registry: Registry, ds: Dataset, scorer, label: str, year: int, *, n_draws: int = 500, seed: int | None = None, log=print) -> dict:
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
    rel = reliability_table(pt, sd, groups).assign(spec=label)
    comp = per["composite"]
    top = comp["pct_rank"] > 0.9
    p_top = comp["p_top_decile"]
    summ = {"spec": label, "n_draws": info.n_draws, "seed": info.seed, "n_composite": int(comp["score"].notna().sum()),
            "composite_quintile_stable_share": float(np.nanmean(comp["quintile_stable"].astype(float))),
            "composite_median_se": float(np.nanmedian(comp["se"])), "top_decile_n": int(top.sum()),
            "top_decile_stable_ge80": float((p_top[top] >= 0.8).mean()),
            "top_decile_borderline_20_80": float(((p_top[top] >= 0.2) & (p_top[top] < 0.8)).mean()),
            "top_decile_unlikely_lt20": float((p_top[top] < 0.2).mean())}
    for s_name in scorer.score_names:
        summ[f"reliability_{s_name}"] = float(rel[(rel.score == s_name) & (rel.group == "all")].reliability.iloc[0])
        d = per[s_name]
        summ[f"quintile_stable_share_{s_name}"] = float(np.nanmean(d["quintile_stable"].astype(float)))
    from tractwise.uncertainty.stage import se_paths

    imputed = pd.read_parquet(se_paths(year)["imputed"])
    cols_imp = [c for c in imputed.columns if c != "GEOID" and c in scorer.names]
    any_imp = imputed[cols_imp].any(axis=1).to_numpy()
    ci = comp["score"].notna().to_numpy()
    summ["n_any_imputed_se_in_composite"] = int((any_imp & ci).sum())
    summ["reliability_composite_without_imputed"] = float(reliability(point[~any_imp, -1], moments.sd[~any_imp, -1]))
    stab = comp["quintile_stable"].astype(float)
    summ["quintile_stable_share_imputed_tracts"] = float(np.nanmean(stab[any_imp])) if (any_imp & ci).any() else float("nan")
    summ["quintile_stable_share_other_tracts"] = float(np.nanmean(stab[~any_imp]))
    return {"summary": summ, "reliability": rel}


def run_mc_all(registry: Registry, year: int, ds: Dataset, built: dict, n_draws: int = 500, log=print) -> dict[str, pd.DataFrame]:
    summaries, rels = [], []
    for name, b in built.items():
        for scheme, sc in (("W_nominal", b["scorer_nominal"]), ("W_importance", b["scorer_importance"])):
            label = f"{name}|{scheme}"
            r = run_mc_3b(registry, ds, sc, label, year, n_draws=n_draws, log=log)
            summaries.append({"candidate": name, "scheme": scheme, **r["summary"]})
            rels.append(r["reliability"].assign(candidate=name, scheme=scheme))
            log(f"MC {label}: composite reliability {r['summary']['reliability_composite']:.3f}, "
                f"quintile-stable {r['summary']['composite_quintile_stable_share']:.3f}")
    out = {"mc_summary": pd.DataFrame(summaries), "mc_reliability": pd.concat(rels, ignore_index=True)}
    for k, v in out.items():
        v.to_csv(TABLES_DIR / f"partB_{k}.csv", index=False)
    return out


def run_convergent_3b(ds: Dataset, built: dict, year: int, adi: pd.DataFrame | None = None) -> pd.DataFrame:
    """B.5: Spearman correlation of housing candidate domain scores and composites with SVI (overall, themes, ex-minority),
    SVI housing items, SDI, poverty alone and (2024 run) ADI. Benchmarks only; no outcomes."""
    bm = benchmark_frame(ds, adi)
    items = benchmarks.load_svi_housing_items()
    for col in ("EP_HBURD", "EP_MUNIT", "EP_MOBILE", "EP_CROWD"):
        bm[f"SVI_item_{col}"] = ds.geoid.map(items[col]).to_numpy()
    rows = []
    for name, b in built.items():
        series = {f"housing_domain": b["domains"]["housing"], "income_domain": b["domains"]["income"],
                  "transportation_domain": b["domains"]["transportation"]}
        series.update({f"composite_{k}": b["schemes"][k] for k in b["schemes"]})
        for sname, sc in series.items():
            for bcol in bm.columns:
                ok = sc.notna() & bm[bcol].notna()
                rows.append({"vintage_run": year, "candidate": name, "score": sname, "benchmark": bcol, "n": int(ok.sum()),
                             "spearman": float(sc[ok].corr(bm[bcol][ok], method="spearman")) if ok.sum() > 10 else np.nan})
    out = pd.DataFrame(rows)
    out.to_csv(TABLES_DIR / f"partB_convergent_{year}.csv", index=False)
    return out


def direction_diagnostics(ds: Dataset, built: dict) -> dict[str, pd.DataFrame]:
    """Descriptive: does each housing-cost indicator point the same way as the other domains? Spearman of each indicator with
    income-domain deprivation (and its pieces), with the transportation domain and with the Phase 3 four-core housing score;
    plus the indicator means by income-domain quintile. No outcome data."""
    cfg = load_cfg()
    dec = load_decisions()
    names = {v: None for cand in dec["candidates"].values() for p in cand["pillars"] for v in p["vars"]}
    names.update({v: None for v in cfg["reference_housing"]["vars"]})
    base = built["C1_base"]
    inc, trn, ref_h = base["domains"]["income"], base["domains"]["transportation"], base["domains"]["housing"]
    rows = []
    for v in names:
        x = ds.values[v]
        rec = {"indicator": v}
        for lab, other in (("income_domain", inc), ("INC_POV", ds.values["INC_POV"]), ("INC_UNEMP", ds.values["INC_UNEMP"]),
                           ("INC_MEDHHI_INV (higher = lower income)", -ds.values["INC_MEDHHI_INV"]),
                           ("transportation_domain", trn), ("C1_base_housing_domain", ref_h)):
            ok = x.notna() & other.notna()
            rec[f"spearman_{lab}"] = float(x[ok].corr(other[ok], method="spearman"))
        rows.append(rec)
    corr = pd.DataFrame(rows)
    q = pd.qcut(inc, 5, labels=["Q1 (least deprived income)", "Q2", "Q3", "Q4", "Q5 (most deprived income)"])
    by = ds.values[list(names)].groupby(q, observed=True).mean().reset_index().rename(columns={"index": "income_domain_quintile"})
    by.columns = ["income_domain_quintile", *list(names)]
    corr.to_csv(TABLES_DIR / "partB_direction_spearman.csv", index=False)
    by.to_csv(TABLES_DIR / "partB_direction_by_income_quintile.csv", index=False)
    return {"direction_spearman": corr, "direction_by_income_quintile": by}
