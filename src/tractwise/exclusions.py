"""Tract exclusions (spec Section 5.5): complete-case on the core variables, with reasons."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from tractwise.derive import DerivedResult
from tractwise.geo.regions import region_of
from tractwise.registry import Registry

FIXED_DOMAINS = ["income_employment", "housing", "transportation"]
REASON_PRIORITY = ["zero_population", "zero_denominator", "missing_numerator", "missing_denominator"]


def core_variable_ids(registry: Registry) -> list[str]:
    return [v.id for v in registry.variables if v.role == "core" and v.domain in FIXED_DOMAINS]


def build_exclusion_table(
    tracts: pd.DataFrame, derived: DerivedResult, registry: Registry
) -> pd.DataFrame:
    """One row per tract: excluded flag, primary reason, detail. `tracts` must align with derived.values."""
    core = core_variable_ids(registry)
    reasons = derived.reasons[core].astype(str)
    pop = derived.values["AUX_POP"]

    out = pd.DataFrame(index=derived.values.index)
    out["GEOID"] = tracts["GEOID"].to_numpy()
    out["population"] = pop.to_numpy()
    out["zero_population"] = (pop == 0) | pop.isna()

    not_ok = reasons.ne("ok")
    out["n_core_unavailable"] = not_ok.sum(axis=1).to_numpy()
    out["excluded"] = out["zero_population"] | (out["n_core_unavailable"] > 0)

    primary = pd.Series("included", index=out.index, dtype="object")
    for r in reversed(REASON_PRIORITY[1:]):  # lowest priority first so higher priority overwrites
        primary[reasons.eq(r).any(axis=1)] = r
    primary[out["zero_population"]] = "zero_population"
    out["primary_reason"] = primary

    detail = pd.Series("", index=out.index, dtype="object")
    sub = reasons[not_ok.any(axis=1)]
    detail.loc[sub.index] = sub.apply(
        lambda r: ";".join(f"{c}:{x}" for c, x in r.items() if x != "ok"), axis=1
    )
    out["detail"] = detail
    for dom in FIXED_DOMAINS:
        ids = [v.id for v in registry.variables if v.role == "core" and v.domain == dom]
        out[f"complete_{dom}"] = reasons[ids].eq("ok").all(axis=1).to_numpy()
    return out


def reason_table(excl: pd.DataFrame, derived: DerivedResult, registry: Registry) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(primary-reason counts, per-core-variable reason counts)."""
    n = len(excl)
    primary = (
        excl["primary_reason"].value_counts().rename_axis("primary_reason").reset_index(name="n_tracts")
    )
    primary["share"] = primary["n_tracts"] / n
    core = core_variable_ids(registry)
    per_var = (
        derived.reasons[core]
        .astype(str)
        .apply(lambda s: s.value_counts())
        .fillna(0)
        .astype(int)
        .T.rename_axis("variable_id")
        .reset_index()
    )
    return primary, per_var


def compare_included_excluded(
    tracts: pd.DataFrame, derived: DerivedResult, excl: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Included vs excluded (and excluded-but-populated) on population, rurality, poverty, region."""
    d = pd.DataFrame(
        {
            "excluded": excl["excluded"].to_numpy(),
            "zero_pop": excl["zero_population"].to_numpy(),
            "pop": excl["population"].to_numpy(),
            "rural": (1 - tracts["ruca_urban"]).to_numpy(),
            "ruca_known": tracts["ruca_primary"].notna().to_numpy(),
            "poverty": derived.values["INC_POV"].to_numpy(),
            "region": tracts["state"].map(region_of).to_numpy(),
        }
    )
    groups = {
        "included": d[~d["excluded"]],
        "excluded (all)": d[d["excluded"]],
        "excluded, population > 0": d[d["excluded"] & ~d["zero_pop"]],
    }
    rows = []
    for name, g in groups.items():
        row = {
            "group": name,
            "n_tracts": len(g),
            "share_of_all": len(g) / len(d),
            "pop_mean": g["pop"].mean(),
            "pop_median": g["pop"].median(),
            "pop_missing": int(g["pop"].isna().sum()),
            "share_rural_ruca4plus": g["rural"].mean(),
            "ruca_unmatched": int((~g["ruca_known"]).sum()),
            "poverty_mean_where_defined": g["poverty"].mean(),
            "poverty_defined_share": g["poverty"].notna().mean(),
        }
        for reg in ["Northeast", "Midwest", "South", "West"]:
            row[f"share_{reg}"] = (g["region"] == reg).mean()
        rows.append(row)
    comp = pd.DataFrame(rows)

    tests = []
    pop_ex = d[d["excluded"] & ~d["zero_pop"]]
    inc = d[~d["excluded"]]
    if len(pop_ex) > 1 and len(inc) > 1:
        # Mann-Whitney on population and poverty (defined only); chi-square on region and rurality.
        for col, label in (("pop", "population"), ("poverty", "poverty rate")):
            a, b = inc[col].dropna(), pop_ex[col].dropna()
            if len(a) and len(b):
                u = stats.mannwhitneyu(a, b, alternative="two-sided")
                tests.append({"comparison": f"included vs excluded(pop>0): {label}", "test": "Mann-Whitney U",
                              "statistic": float(u.statistic), "p_value": float(u.pvalue)})
        for col, label in (("rural", "rurality"), ("region", "region")):
            sub = pd.concat([inc.assign(g="inc"), pop_ex.assign(g="exc")])
            sub = sub.dropna(subset=[col])
            ct = pd.crosstab(sub["g"], sub[col])
            if ct.shape[0] == 2 and ct.shape[1] >= 2:
                chi2, p, *_ = stats.chi2_contingency(ct)
                tests.append({"comparison": f"included vs excluded(pop>0): {label}", "test": "chi-square",
                              "statistic": float(chi2), "p_value": float(p)})
    return comp, pd.DataFrame(tests)


def exclusion_nonrandomness_note(comp: pd.DataFrame) -> str:
    """Plain-language one-liner built from the comparison table (no spin)."""
    try:
        inc = comp.set_index("group").loc["included"]
        exc = comp.set_index("group").loc["excluded, population > 0"]
    except KeyError:
        return "Comparison unavailable."
    if exc["n_tracts"] == 0 or np.isnan(exc["pop_median"]):
        return "No populated tracts were excluded beyond zero-population tracts."
    return (
        f"Excluded populated tracts (n={int(exc['n_tracts'])}) have median population "
        f"{exc['pop_median']:.0f} versus {inc['pop_median']:.0f} for included tracts, "
        f"rural share {exc['share_rural_ruca4plus']:.1%} versus {inc['share_rural_ruca4plus']:.1%}."
    )
