"""CLI stage: standard errors for every registry variable, written next to the Phase 1 outputs."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from tractwise import paths
from tractwise.pipeline import load_phase1
from tractwise.provenance import ensure_manifest_entry, write_data_manifest_block
from tractwise.registry import Registry
from tractwise.uncertainty.nullse import DEFAULT_K, sensitivity_to_k
from tractwise.uncertainty.variables import SEResult, derive_se

CENSUS_DOCS = {
    "census_acs_2024_accuracy_of_data_1yr": (
        "ACS_Accuracy_of_Data_2024.pdf",
        "https://www2.census.gov/programs-surveys/acs/tech_docs/accuracy/ACS_Accuracy_of_Data_2024.pdf",
    ),
    "census_acs_2024_worked_examples_moe": (
        "2024_ACS_Accuracy_Document_Worked_Examples.pdf",
        "https://www2.census.gov/programs-surveys/acs/tech_docs/accuracy/2024_ACS_Accuracy_Document_Worked_Examples.pdf",
    ),
    "census_acs_2024_instructions_statistical_testing": (
        "2024_Instructions_for_Stat_Testing_ACS.pdf",
        "https://www2.census.gov/programs-surveys/acs/tech_docs/statistical_testing/2024_Instructions_for_Stat_Testing_ACS.pdf",
    ),
}


def se_paths(year: int) -> dict[str, Path]:
    d = paths.PROCESSED_DIR
    return {
        "se": d / f"acs{year}_derived_se.parquet",
        "method": d / f"acs{year}_derived_se_method.parquet",
        "imputed": d / f"acs{year}_derived_se_imputed.parquet",
        "nullse": d / f"acs{year}_nullse_imputation.json",
    }


def register_census_docs() -> None:
    for dataset, (name, url) in CENSUS_DOCS.items():
        f = paths.RAW_DIR / "docs" / name
        if f.is_file():
            ensure_manifest_entry(dataset, url, f)
    write_data_manifest_block()


def uncertainty_stage(registry: Registry, year: int, *, k: int = DEFAULT_K) -> tuple[SEResult, pd.DataFrame]:
    out = load_phase1(registry, year)
    coded = out.flags["INC_MEDHHI_CENSORED"].astype(bool)
    coded.index = out.clean.index
    res = derive_se(out.clean, out.derived.values, registry, coded, net_pov_fit=out.derived.net_pov_fit, k=k)
    sens = sensitivity_to_k(out.clean, coded, ks=(100, 200, 400))

    p = se_paths(year)
    geoid = out.clean["GEOID"].to_numpy()
    for key, frame in (("se", res.se), ("method", res.method), ("imputed", res.se_imputed)):
        f = frame.copy()
        f.insert(0, "GEOID", geoid)
        f.to_parquet(p[key], index=False)
    p["nullse"].write_text(
        json.dumps({"policy": "OQ-NULLSE: impute CV x code from k nearest uncoded tracts; flagged",
                    "k": k, "imputation": [asdict(i) for i in res.imputation],
                    "sensitivity_to_k": sens.to_dict(orient="records")}, indent=2)
    )
    register_census_docs()
    return res, sens


def trial_run(registry: Registry, year: int, *, n_draws: int = 500, seed: int | None = None,
              keep_draws: bool = False, log=print) -> dict:
    """Run the Monte Carlo engine end to end with the REFERENCE scorer (not the index; Phase 3 defines that).

    Purpose: exercise the engine at production scale (runtime, memory), and produce the reliability and
    classification-stability tables the Phase 3 index will need, as a template. Outputs go to
    data/processed/acs{year}_mc_trial_*; results must not be read as properties of the final index.
    """
    import resource
    import shutil
    import time

    import numpy as np

    from tractwise.uncertainty import montecarlo as mc
    from tractwise.uncertainty.outputs import per_tract_outputs, region_of, reliability, reliability_table
    from tractwise.uncertainty.reference_scorer import ReferenceScorer

    seed = mc.DEFAULT_SEED if seed is None else seed
    out = load_phase1(registry, year)
    p = se_paths(year)
    se_df = pd.read_parquet(p["se"]).drop(columns=["GEOID"])
    se_df.index = out.clean.index
    names = [v.id for v in registry.variables if v.role == "core" and v.domain in ("income_employment", "housing", "transportation")]
    vals = out.derived.values[names].to_numpy(float)
    se = se_df[names].to_numpy(float)
    scorer = ReferenceScorer(registry, names, vals)
    n, m = len(vals), len(scorer.score_names)

    moments, classes = mc.MomentReducer(n, m), mc.ClassReducer(n, m)
    store_dir = paths.INTERIM_DIR / f"mc_trial_{year}"
    store = mc.DrawStore(n, m, n_draws, path=store_dir)
    t0 = time.perf_counter()
    info = mc.run(vals, se, names, registry, scorer, [moments, classes, store], n_draws=n_draws, seed=seed, log=log)
    elapsed = time.perf_counter() - t0
    import sys as _sys

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_gb = rss / 1e9 if _sys.platform == "darwin" else rss / 1e6  # bytes on macOS, kilobytes on Linux

    point = scorer(vals)
    geoid = out.clean["GEOID"]
    per = per_tract_outputs(geoid, scorer.score_names, point, moments, classes, store)
    pt = pd.DataFrame(point, columns=scorer.score_names)
    sd = pd.DataFrame(moments.sd, columns=scorer.score_names)
    pop = out.derived.values["AUX_POP"].reset_index(drop=True)
    groups = {
        "urban_rural": out.tracts["ruca_urban"].map({1: "urban", 0: "rural", True: "urban", False: "rural"}).reset_index(drop=True),
        "population_tercile": pd.qcut(pop, 3, labels=["small", "medium", "large"]).astype(object),
        "region": region_of(geoid).reset_index(drop=True),
    }
    rel = reliability_table(pt, sd, groups)
    imputed = pd.read_parquet(p["imputed"])["INC_MEDHHI_INV"].to_numpy()
    comp = per["composite"]
    summary = {
        "note": "REFERENCE scorer, engine trial only; not the Tractwise index",
        "seed": info.seed, "n_draws": info.n_draws, "n_tracts": n, "variables": names,
        "elapsed_seconds": round(elapsed, 1), "peak_rss_gb": round(peak_gb, 2),
        "composite_defined": int(comp["score"].notna().sum()),
        "composite_quintile_stable_share": float(np.nanmean(comp["quintile_stable"].astype(float))),
        "composite_stable_share_imputed_income": float(np.nanmean(comp.loc[imputed, "quintile_stable"].astype(float))),
        "composite_stable_share_other": float(np.nanmean(comp.loc[~imputed, "quintile_stable"].astype(float))),
        "composite_median_se": float(np.nanmedian(comp["se"])),
        # OQ-NULLSE: reliability with and without the 558 imputed-SE tracts (owner-requested comparison)
        "composite_reliability_all": float(rel[(rel.score == "composite") & (rel.group == "all")].reliability.iloc[0]),
        "composite_reliability_without_imputed": reliability(point[~imputed, 3], moments.sd[~imputed, 3]),
        "n_imputed_income_tracts_in_composite": int((imputed & comp["score"].notna().to_numpy()).sum()),
    }
    rel.to_csv(paths.PROCESSED_DIR / f"acs{year}_mc_trial_reliability.csv", index=False)
    comp.to_parquet(paths.PROCESSED_DIR / f"acs{year}_mc_trial_composite.parquet", index=False)
    (paths.PROCESSED_DIR / f"acs{year}_mc_trial_summary.json").write_text(json.dumps(summary, indent=2))
    if not keep_draws:
        del store
        shutil.rmtree(store_dir, ignore_errors=True)
    return {"summary": summary, "reliability": rel}


def vre_validate_stage(registry: Registry, year: int, *, log=print) -> dict:
    """National replicate validation (OQ-VRE option A): approximation SE vs replicate-based SE."""
    from tractwise.uncertainty import vre

    out = load_phase1(registry, year)
    se_df = pd.read_parquet(se_paths(year)["se"])
    values = out.derived.values.copy()
    values.insert(0, "GEOID", out.clean["GEOID"].to_numpy())
    cmp = vre.validate(registry, year, se_df, values, log=log)
    by_var, by_bin, check = vre.summarize(cmp)
    d = paths.PROCESSED_DIR
    by_var.to_csv(d / f"acs{year}_vre_validation_by_variable.csv")
    by_bin.to_csv(d / f"acs{year}_vre_validation_by_numerator_bin.csv")
    cmp.to_parquet(d / f"acs{year}_vre_validation_tracts.parquet", index=False)
    return {"by_variable": by_var, "by_numerator_bin": by_bin, "check": check, "n_rows": len(cmp)}
