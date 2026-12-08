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
