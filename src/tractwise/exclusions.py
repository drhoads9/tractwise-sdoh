"""Tract eligibility (spec Section 5.5): complete-case on core variables within each domain, composite needs all."""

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


def _primary_reason(reasons: pd.DataFrame) -> pd.Series:
    """Highest-priority non-ok reason across the columns of `reasons` per row ('ok' if none)."""
    primary = pd.Series("ok", index=reasons.index, dtype="object")
    for r in reversed(REASON_PRIORITY[1:]):  # lowest priority first so higher priority overwrites
        primary[reasons.eq(r).any(axis=1)] = r
    return primary


def build_exclusion_table(
    tracts: pd.DataFrame, derived: DerivedResult, registry: Registry
) -> pd.DataFrame:
    """Eligibility per tract, decided within each domain and then for the composite.

    Owner decision (OQ-EXCL-1): complete-case is applied to the core variables of each domain separately. A tract
    gets a domain score if it has population and every core variable of that domain is available, regardless of
    the other domains. A tract is eligible for the composite only if all three domains are eligible.
    `tracts` must align with `derived.values`.
    """
    core = core_variable_ids(registry)
    reasons = derived.reasons[core].astype(str)
    pop = derived.values["AUX_POP"]

    out = pd.DataFrame(index=derived.values.index)
    out["GEOID"] = tracts["GEOID"].to_numpy()
    out["population"] = pop.to_numpy()
    out["zero_population"] = ((pop == 0) | pop.isna()).to_numpy()

    not_ok = reasons.ne("ok")
    out["n_core_unavailable"] = not_ok.sum(axis=1).to_numpy()

    for dom in FIXED_DOMAINS:
        ids = [v.id for v in registry.variables if v.role == "core" and v.domain == dom]
        dom_reason = _primary_reason(reasons[ids])
        dom_reason[out["zero_population"].to_numpy()] = "zero_population"
        out[f"domain_reason_{dom}"] = dom_reason.to_numpy()
        out[f"domain_eligible_{dom}"] = (dom_reason == "ok").to_numpy()

    elig = out[[f"domain_eligible_{d}" for d in FIXED_DOMAINS]]
    out["composite_eligible"] = elig.all(axis=1)
    out["composite_excluded"] = ~out["composite_eligible"]
    out["n_domains_eligible"] = elig.sum(axis=1)
    out["blocking_domains"] = elig.apply(
        lambda r: ";".join(d for d, ok in zip(FIXED_DOMAINS, r.to_numpy()) if not ok), axis=1
    )

    primary = _primary_reason(reasons).replace("ok", "included")
    primary[out["zero_population"].to_numpy()] = "zero_population"
    out["primary_reason"] = primary.to_numpy()

    detail = pd.Series("", index=out.index, dtype="object")
    sub = reasons[not_ok.any(axis=1)]
    detail.loc[sub.index] = sub.apply(
        lambda r: ";".join(f"{c}:{x}" for c, x in r.items() if x != "ok"), axis=1
    )
    out["detail"] = detail
    return out


def domain_eligibility_table(excl: pd.DataFrame) -> pd.DataFrame:
    """Tracts that receive a score per domain and for the composite."""
    n = len(excl)
    rows = [
        {"scope": dom, "n_scored": int(excl[f"domain_eligible_{dom}"].sum()),
         "share_scored": float(excl[f"domain_eligible_{dom}"].mean()),
         "n_not_scored": int((~excl[f"domain_eligible_{dom}"]).sum())}
        for dom in FIXED_DOMAINS
    ]
    rows.append({"scope": "composite (all three domains)", "n_scored": int(excl["composite_eligible"].sum()),
                 "share_scored": float(excl["composite_eligible"].mean()),
                 "n_not_scored": int(excl["composite_excluded"].sum())})
    assert sum(r["n_scored"] + r["n_not_scored"] for r in rows) == n * len(rows)
    return pd.DataFrame(rows)


def blocking_pattern_table(excl: pd.DataFrame) -> pd.DataFrame:
    """Composite-excluded tracts by which domains block them, split by zero population."""
    ex = excl[excl["composite_excluded"]]
    t = (
        ex.assign(populated=~ex["zero_population"])
        .groupby(["blocking_domains", "populated"]).size().rename("n_tracts").reset_index()
        .sort_values("n_tracts", ascending=False)
    )
    t["blocking_domains"] = t["blocking_domains"].str.replace(";", " + ")
    t["populated"] = t["populated"].map({True: "yes", False: "no"})
    return t


def populated_excluded_households(excl: pd.DataFrame, clean: pd.DataFrame) -> pd.DataFrame:
    """Populated composite-excluded tracts by household count (B08201_001E), to separate group-quarters tracts."""
    d = excl[excl["composite_excluded"] & ~excl["zero_population"]].copy()
    hh = clean.loc[d.index, "B08201_001E"]
    d["hh_bucket"] = pd.cut(hh, [-1, 0, 99, 499, np.inf], labels=["0", "1-99", "100-499", "500+"])
    return d.groupby("hh_bucket", observed=False).size().rename("n_tracts").reset_index().rename(
        columns={"hh_bucket": "households (B08201_001E)"}
    )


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
            "excluded": excl["composite_excluded"].to_numpy(),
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
