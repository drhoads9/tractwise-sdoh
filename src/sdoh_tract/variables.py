"""
ACS 5-year variable construction for 25 SDOH candidates.

Validate line numbers for your vintage using:
https://api.census.gov/data/{year}/acs/acs5/groups/{table}.json

Where dynamic label matching is used, cached JSON under ``sdoh_tract/support/{year}/``
(from ``scripts/download_acs_group_metadata.py``) enables offline runs.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from sdoh_tract.acs_metadata import (
    columns_matching_labels,
    estimate_columns,
    load_group_layout_cached,
    total_estimate_column,
)

# ---------------------------------------------------------------------------
# Fixed shells (widely stable; still verify per release)
# ---------------------------------------------------------------------------

# Population 65+: male 020–025, female 044–049 (ACS 2010–2024 detail pattern)
B01001_POP_65_PLUS = (
    [f"B01001_{i:03d}E" for i in range(20, 26)]
    + [f"B01001_{i:03d}E" for i in range(44, 50)]
)

# Less than high school (25+): male 003–017, female 027–041
B15003_LT_HS = [f"B15003_{i:03d}E" for i in list(range(3, 18)) + list(range(27, 42))]

B23025_CIVILIAN_LF = "B23025_003E"
B23025_UNEMPLOYED = "B23025_005E"

B17001_TOTAL = "B17001_001E"
B17001_BELOW_POVERTY = "B17001_002E"

B05002_TOTAL = "B05002_001E"
B05002_FOREIGN_BORN = "B05002_013E"

B22003_TOTAL_HH = "B22003_001E"
B22003_WITH_SNAP = "B22003_002E"

B19013_MEDIAN_HH_INCOME = "B19013_001E"
B19083_GINI = "B19083_001E"

B11010_ELDER_ALONE = ("B11010_003E", "B11010_008E")

B08301_TOTAL_COMMUTERS = "B08301_001E"
B08301_WFH = "B08301_021E"
B08303_LONG_TRIP = ("B08303_013E", "B08303_014E", "B08303_015E")  # 60+ minutes


@dataclass(frozen=True)
class RateSpec:
    name: str
    description: str


def _sum_cols(df: pd.DataFrame, cols: list[str]) -> pd.Series:
    present = [c for c in cols if c in df.columns]
    if not present:
        return pd.Series(pd.NA, index=df.index)
    return df[present].sum(axis=1, min_count=1)


def _safe_ratio(num: pd.Series, denom: pd.Series) -> pd.Series:
    out = num.astype("float64") / denom.astype("float64")
    return out.where(denom > 0)


def _dynamic_columns(
    year: int,
    group_id: str,
    api_key: str | None,
    patterns: list[str],
    *,
    label_regex: str | None = None,
    exclude_regex: str | None = None,
) -> list[str]:
    layout = load_group_layout_cached(year, group_id, api_key=api_key)
    labels = estimate_columns(layout)
    return columns_matching_labels(
        labels,
        patterns,
        label_regex=label_regex,
        exclude_regex=exclude_regex,
    )


def raw_columns_to_fetch(
    year: int,
    api_key: str | None = None,
) -> list[str]:
    """All ACS estimate columns required before rate construction."""
    static = sorted(
        {
            B17001_TOTAL,
            B17001_BELOW_POVERTY,
            B23025_CIVILIAN_LF,
            B23025_UNEMPLOYED,
            B19013_MEDIAN_HH_INCOME,
            B19083_GINI,
            B05002_TOTAL,
            B05002_FOREIGN_BORN,
            B22003_TOTAL_HH,
            B22003_WITH_SNAP,
            B08301_TOTAL_COMMUTERS,
            B08301_WFH,
            *B08303_LONG_TRIP,
            *B11010_ELDER_ALONE,
            *B01001_POP_65_PLUS,
            "B01001_001E",
            *B15003_LT_HS,
            "B15003_001E",
            # Tables where we pull by label (need full group for robustness)
        }
    )

    full_groups = [
        "B27001",
        "B11001",
        "B11003",
        "B16004",
        "C18108",
        "B25047",
        "B25051",
        "B25014",
        "B25024",
        "B25003",
        "B08201",
        "B28002",
        "C24010",
        "B25070",
    ]
    dynamic: set[str] = set()
    for gid in full_groups:
        layout = load_group_layout_cached(year, gid, api_key=api_key)
        for v in estimate_columns(layout):
            dynamic.add(v)

    return sorted(set(static) | dynamic)


def _lep_columns(year: int, api_key: str | None) -> list[str]:
    return _dynamic_columns(
        year,
        "B16004",
        api_key,
        ["Speak English less than", "very well"],
        exclude_regex=r"Margin of Error",
    )


def _uninsured_columns(year: int, api_key: str | None) -> list[str]:
    return _dynamic_columns(
        year,
        "B27001",
        api_key,
        ["No health insurance coverage"],
        exclude_regex=r"Margin of Error",
    )


def _living_alone_columns(year: int, api_key: str | None) -> list[str]:
    return _dynamic_columns(
        year,
        "B11001",
        api_key,
        ["Living alone"],
        exclude_regex=r"Margin of Error",
    )


def _single_parent_columns(year: int, api_key: str | None) -> list[str]:
    """Householder no spouse present with own children (B11003 label heuristic)."""
    layout = load_group_layout_cached(year, "B11003", api_key=api_key)
    labels = estimate_columns(layout)
    return columns_matching_labels(
        labels,
        [],
        label_regex=r"(Male householder, no wife present|Female householder, no husband present).*(With related children|family)",
        exclude_regex=r"Margin of Error",
    )


def _disability_columns(year: int, api_key: str | None) -> list[str]:
    return _dynamic_columns(
        year,
        "C18108",
        api_key,
        ["With a disability"],
        exclude_regex=r"Margin of Error",
    )


def _plumbing_lack_columns(year: int, api_key: str | None) -> list[str]:
    return _dynamic_columns(
        year,
        "B25047",
        api_key,
        ["Lacking complete plumbing"],
        exclude_regex=r"Margin of Error",
    )


def _kitchen_lack_columns(year: int, api_key: str | None) -> list[str]:
    return _dynamic_columns(
        year,
        "B25051",
        api_key,
        ["Lacking complete kitchen"],
        exclude_regex=r"Margin of Error",
    )


def _overcrowd_columns(year: int, api_key: str | None) -> list[str]:
    return _dynamic_columns(
        year,
        "B25014",
        api_key,
        ["1.01 or more"],
        exclude_regex=r"Margin of Error",
    )


def _mobile_home_columns(year: int, api_key: str | None) -> list[str]:
    layout = load_group_layout_cached(year, "B25024", api_key=api_key)
    labels = estimate_columns(layout)
    return columns_matching_labels(
        labels,
        [],
        label_regex=r"Mobile home",
        exclude_regex=r"Margin of Error",
    )


def _no_vehicle_columns(year: int, api_key: str | None) -> list[str]:
    return _dynamic_columns(
        year,
        "B08201",
        api_key,
        ["No vehicle available"],
        exclude_regex=r"Margin of Error",
    )


def _no_broadband_columns(year: int, api_key: str | None) -> list[str]:
    """
    Households without broadband-style high-speed (deprivation proxy).

    Uses absence of 'Broadband such as cable, fiber optic, or DSL' and
    'Cellular data plan' where those labels exist; refine in methods paper.
    """
    layout = load_group_layout_cached(year, "B28002", api_key=api_key)
    labels = estimate_columns(layout)
    total = total_estimate_column(labels, "B28002")
    has_fast = columns_matching_labels(
        labels,
        ["Broadband such as cable, fiber optic, or DSL", "Cellular data plan"],
        exclude_regex=r"Margin of Error",
    )
    return [total] + has_fast


def _severe_rent_burden_columns(year: int, api_key: str | None) -> list[str]:
    layout = load_group_layout_cached(year, "B25070", api_key=api_key)
    labels = estimate_columns(layout)
    return columns_matching_labels(
        labels,
        [],
        label_regex=r"50\.0 percent or more",
        exclude_regex=r"Margin of Error",
    )


def _moderate_rent_burden_columns(year: int, api_key: str | None) -> list[str]:
    layout = load_group_layout_cached(year, "B25070", api_key=api_key)
    labels = estimate_columns(layout)
    return columns_matching_labels(
        labels,
        [],
        label_regex=r"(30\.0 to 34\.9 percent|35\.0 to 39\.9 percent|40\.0 to 49\.9 percent)",
        exclude_regex=r"Margin of Error",
    )


def _low_wage_occ_columns(year: int, api_key: str | None) -> list[str]:
    layout = load_group_layout_cached(year, "C24010", api_key=api_key)
    labels = estimate_columns(layout)
    return columns_matching_labels(
        labels,
        [],
        label_regex=r"(Service occupations|Sales and related occupations|Natural resources, construction, and maintenance occupations|Production, transportation, and material moving occupations)",
        exclude_regex=r"Margin of Error",
    )


def build_rate_columns(
    df: pd.DataFrame,
    year: int,
    api_key: str | None = None,
) -> pd.DataFrame:
    """
    Construct tract-level rates from cleaned ACS estimate columns.

    Expects ``df`` already passed through :func:`sdoh_tract.sentinel.clean_sentinel_dataframe`
    for all ``*E`` columns.
    """
    out = df.copy()
    geoid = (
        out["state"].astype(str).str.zfill(2)
        + out["county"].astype(str).str.zfill(3)
        + out["tract"].astype(str).str.zfill(6)
    )
    out.insert(0, "geoid", geoid)

    # Totals / universes from layouts
    b27001_labels = estimate_columns(load_group_layout_cached(year, "B27001", api_key=api_key))
    b27001_total = total_estimate_column(b27001_labels, "B27001")

    b11001_labels = estimate_columns(load_group_layout_cached(year, "B11001", api_key=api_key))
    b11001_total = total_estimate_column(b11001_labels, "B11001")

    b11003_labels = estimate_columns(load_group_layout_cached(year, "B11003", api_key=api_key))
    b11003_total = total_estimate_column(b11003_labels, "B11003")

    b16004_labels = estimate_columns(load_group_layout_cached(year, "B16004", api_key=api_key))
    b16004_total = total_estimate_column(b16004_labels, "B16004")

    c18108_labels = estimate_columns(load_group_layout_cached(year, "C18108", api_key=api_key))
    c18108_total = total_estimate_column(c18108_labels, "C18108")

    b25047_labels = estimate_columns(load_group_layout_cached(year, "B25047", api_key=api_key))
    b25047_total = total_estimate_column(b25047_labels, "B25047")

    b25051_labels = estimate_columns(load_group_layout_cached(year, "B25051", api_key=api_key))
    b25051_total = total_estimate_column(b25051_labels, "B25051")

    b25014_labels = estimate_columns(load_group_layout_cached(year, "B25014", api_key=api_key))
    b25014_total = total_estimate_column(b25014_labels, "B25014")

    b25024_labels = estimate_columns(load_group_layout_cached(year, "B25024", api_key=api_key))
    b25024_total = total_estimate_column(b25024_labels, "B25024")

    b25003_labels = estimate_columns(load_group_layout_cached(year, "B25003", api_key=api_key))
    b25003_total = total_estimate_column(b25003_labels, "B25003")

    b08201_labels = estimate_columns(load_group_layout_cached(year, "B08201", api_key=api_key))
    b08201_total = total_estimate_column(b08201_labels, "B08201")

    b25070_labels = estimate_columns(load_group_layout_cached(year, "B25070", api_key=api_key))
    b25070_total = total_estimate_column(b25070_labels, "B25070")

    c24010_labels = estimate_columns(load_group_layout_cached(year, "C24010", api_key=api_key))
    c24010_total = total_estimate_column(c24010_labels, "C24010")

    b28002_cols = _no_broadband_columns(year, api_key)
    b28002_total = b28002_cols[0]
    b28002_with_fast = b28002_cols[1:]

    out["poverty_rate"] = _safe_ratio(out[B17001_BELOW_POVERTY], out[B17001_TOTAL])
    out["unemployment_rate"] = _safe_ratio(out[B23025_UNEMPLOYED], out[B23025_CIVILIAN_LF])
    out["median_household_income"] = out[B19013_MEDIAN_HH_INCOME]
    out["less_than_hs_rate"] = _safe_ratio(_sum_cols(out, B15003_LT_HS), out["B15003_001E"])
    out["uninsured_rate"] = _safe_ratio(_sum_cols(out, _uninsured_columns(year, api_key)), out[b27001_total])
    out["living_alone_rate"] = _safe_ratio(_sum_cols(out, _living_alone_columns(year, api_key)), out[b11001_total])
    out["single_parent_rate"] = _safe_ratio(_sum_cols(out, _single_parent_columns(year, api_key)), out[b11003_total])
    pop65 = _sum_cols(out, list(B01001_POP_65_PLUS))
    elder_alone = _sum_cols(out, list(B11010_ELDER_ALONE))
    out["elderly_living_alone_rate"] = _safe_ratio(elder_alone, pop65)
    out["lep_rate"] = _safe_ratio(_sum_cols(out, _lep_columns(year, api_key)), out[b16004_total])
    out["foreign_born_rate"] = _safe_ratio(out[B05002_FOREIGN_BORN], out[B05002_TOTAL])
    out["disability_rate"] = _safe_ratio(_sum_cols(out, _disability_columns(year, api_key)), out[c18108_total])
    out["elderly_population_rate"] = _safe_ratio(pop65, out["B01001_001E"])
    out["lack_complete_plumbing_rate"] = _safe_ratio(
        _sum_cols(out, _plumbing_lack_columns(year, api_key)),
        out[b25047_total],
    )
    out["lack_complete_kitchen_rate"] = _safe_ratio(
        _sum_cols(out, _kitchen_lack_columns(year, api_key)),
        out[b25051_total],
    )
    out["overcrowding_rate"] = _safe_ratio(
        _sum_cols(out, _overcrowd_columns(year, api_key)),
        out[b25014_total],
    )
    out["mobile_home_rate"] = _safe_ratio(_sum_cols(out, _mobile_home_columns(year, api_key)), out[b25024_total])
    out["severe_rent_burden_rate"] = _safe_ratio(
        _sum_cols(out, _severe_rent_burden_columns(year, api_key)),
        out[b25070_total],
    )
    out["moderate_rent_burden_rate"] = _safe_ratio(
        _sum_cols(out, _moderate_rent_burden_columns(year, api_key)),
        out[b25070_total],
    )
    out["non_ownership_rate"] = _safe_ratio(
        out.get("B25003_003E", pd.Series(pd.NA, index=out.index)),
        out[b25003_total],
    )
    out["no_vehicle_household_rate"] = _safe_ratio(
        _sum_cols(out, _no_vehicle_columns(year, api_key)),
        out[b08201_total],
    )
    denom_comm = out[B08301_TOTAL_COMMUTERS] - out[B08301_WFH]
    out["long_commute_rate"] = _safe_ratio(_sum_cols(out, list(B08303_LONG_TRIP)), denom_comm)
    out["snap_participation_rate"] = _safe_ratio(out[B22003_WITH_SNAP], out[B22003_TOTAL_HH])
    num_fast = _sum_cols(out, b28002_with_fast)
    out["no_broadband_rate"] = _safe_ratio(out[b28002_total] - num_fast, out[b28002_total])
    out["low_wage_occupation_rate"] = _safe_ratio(
        _sum_cols(out, _low_wage_occ_columns(year, api_key)),
        out[c24010_total],
    )
    out["gini"] = out[B19083_GINI]

    rate_cols = [
        "poverty_rate",
        "unemployment_rate",
        "median_household_income",
        "less_than_hs_rate",
        "uninsured_rate",
        "living_alone_rate",
        "single_parent_rate",
        "elderly_living_alone_rate",
        "lep_rate",
        "foreign_born_rate",
        "disability_rate",
        "elderly_population_rate",
        "lack_complete_plumbing_rate",
        "lack_complete_kitchen_rate",
        "overcrowding_rate",
        "mobile_home_rate",
        "severe_rent_burden_rate",
        "moderate_rent_burden_rate",
        "non_ownership_rate",
        "no_vehicle_household_rate",
        "long_commute_rate",
        "snap_participation_rate",
        "no_broadband_rate",
        "low_wage_occupation_rate",
        "gini",
    ]
    meta = [c for c in out.columns if c in ("geoid", "NAME", "state", "county", "tract")]
    return out[meta + rate_cols]


RATE_SPECS: list[RateSpec] = [
    RateSpec("poverty_rate", "B17001 poverty / universe"),
    RateSpec("unemployment_rate", "B23025 unemployed / civilian labor force"),
    RateSpec("median_household_income", "B19013 (invert after z-score in modeling)"),
    RateSpec("less_than_hs_rate", "B15003 less than HS / 25+ total"),
    RateSpec("uninsured_rate", "B27001 uninsured detail sum / total"),
    RateSpec("living_alone_rate", "B11001 householder living alone / households"),
    RateSpec("single_parent_rate", "B11003 single-parent families with children / families"),
    RateSpec("elderly_living_alone_rate", "(B11010_003+008) / population 65+ (B01001)"),
    RateSpec("lep_rate", "B16004 speaks English less than very well / universe"),
    RateSpec("foreign_born_rate", "B05002 foreign-born / total"),
    RateSpec("disability_rate", "C18108 with a disability / total"),
    RateSpec("elderly_population_rate", "B01001 65+ / total population"),
    RateSpec("lack_complete_plumbing_rate", "B25047 lacking plumbing / total"),
    RateSpec("lack_complete_kitchen_rate", "B25051 lacking kitchen / total"),
    RateSpec("overcrowding_rate", "B25014 1.01+ occupants per room / total"),
    RateSpec("mobile_home_rate", "B25024 mobile home / total units"),
    RateSpec("severe_rent_burden_rate", "B25070 50%+ (label-matched detail lines)"),
    RateSpec("moderate_rent_burden_rate", "B25070 30–49.9% (label-matched detail lines)"),
    RateSpec("non_ownership_rate", "B25003 renter-occupied / occupied housing"),
    RateSpec("no_vehicle_household_rate", "B08201 no vehicle / households"),
    RateSpec("long_commute_rate", "(B08303 60+ min) / (B08301 commuters − WFH)"),
    RateSpec("snap_participation_rate", "B22003 SNAP / households"),
    RateSpec("no_broadband_rate", "1 − (broadband+cellular)/total households (B28002)"),
    RateSpec("low_wage_occupation_rate", "C24010 occupation groups heuristic / employed 16+"),
    RateSpec("gini", "B19083"),
]
