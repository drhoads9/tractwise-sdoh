"""Assemble the analysis matrix for a set of variables (oriented, with SEs and tract metadata)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from tractwise.registry import Registry
from tractwise.uncertainty.outputs import region_of

# Variants of registry variables used in sensitivity checks (OQ-TOPCODE). `base:variant` is resolved here.
INCOME = "INC_MEDHHI_INV"


@dataclass
class Dataset:
    geoid: pd.Series
    values: pd.DataFrame  # raw (unoriented) values, columns = variable ids (including `base:variant` ids)
    se: pd.DataFrame
    sign: dict[str, float]  # +1, or -1 for inverted variables
    meta: pd.DataFrame  # urban (bool), region, population, state, ruca_primary

    def oriented(self, cols: list[str]) -> pd.DataFrame:
        return self.values[cols] * pd.Series({c: self.sign[c] for c in cols})


def load_dataset(registry: Registry, year: int, *, with_se: bool = True) -> Dataset:
    from tractwise.pipeline import load_phase1
    from tractwise.uncertainty.stage import se_paths

    out = load_phase1(registry, year)
    values = out.derived.values.copy()
    values.index = out.clean.index
    if with_se:
        se = pd.read_parquet(se_paths(year)["se"]).drop(columns=["GEOID"])
        se.index = values.index
    else:
        se = pd.DataFrame(np.nan, index=values.index, columns=values.columns)
    sign = {v.id: (-1.0 if v.orientation == "inv" else 1.0) for v in registry.variables}

    inc, inc_se = values[INCOME], se[INCOME]
    values[f"{INCOME}:log"] = np.log(inc.where(inc > 0))
    se[f"{INCOME}:log"] = inc_se / inc.where(inc > 0)  # delta method
    values[f"{INCOME}:rank"] = inc.rank(pct=True)  # percentile rank among tracts with an income
    se[f"{INCOME}:rank"] = np.nan  # no analytic SE; excluded from disattenuation
    for k in ("log", "rank"):
        sign[f"{INCOME}:{k}"] = -1.0

    t = out.tracts.copy()
    t.index = values.index
    urban = t["ruca_urban"].map({1: True, 0: False, True: True, False: False})
    meta = pd.DataFrame(
        {
            "urban": urban,
            "ruca_primary": t["ruca_primary"],
            "region": region_of(out.clean["GEOID"]).to_numpy(),
            "state": out.clean["GEOID"].str[:2].to_numpy(),
            "population": out.derived.values["AUX_POP"].to_numpy(),
        },
        index=values.index,
    )
    return Dataset(out.clean["GEOID"], values, se, sign, meta)
