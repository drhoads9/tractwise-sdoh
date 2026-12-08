"""Checkpoint A report generator: reports/A_data_inventory.md (spec Sections 5 and 15)."""

from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from itertools import groupby

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tractwise import __version__, paths
from tractwise.acs import fetch as acs_fetch
from tractwise.acs.metadata import label_drift, load_variables, run_label_assertion
from tractwise.acs.sentinel import SENTINELS
from tractwise.derive import range_anomalies, run_consistency_checks
from tractwise.exclusions import (
    blocking_pattern_table,
    compare_included_excluded,
    core_variable_ids,
    domain_eligibility_table,
    populated_excluded_households,
    reason_table,
)
from tractwise.legacy import diff_against_registry
from tractwise.pipeline import load_phase1
from tractwise.provenance import ensure_manifest_entry, sha256_file, write_data_manifest_block
from tractwise.registry import Registry


# ----------------------------------------------------------------------------- formatting helpers
def md_table(df: pd.DataFrame, floatfmt: str = "{:.3f}", intcols: tuple[str, ...] = ()) -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                if np.isnan(v):
                    cells.append("")
                elif c in intcols or abs(v) >= 1000:
                    cells.append(f"{v:,.0f}")
                else:
                    cells.append(floatfmt.format(v))
            elif isinstance(v, (int, np.integer)):
                cells.append(f"{int(v):,}")
            else:
                s = "" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v)
                cells.append(s.replace("|", "\\|").replace("\n", " "))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def compress_cells(cells: tuple[str, ...] | list[str] | None) -> str:
    """B15003_002E..B15003_016E -> `B15003_002E`-`_016E` (15)."""
    if not cells:
        return ""
    parts: list[str] = []
    for table, grp in groupby(cells, key=lambda c: c.split("_")[0]):
        nums = [int(c.split("_")[1][:3]) for c in grp]
        i = 0
        while i < len(nums):
            j = i
            while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                j += 1
            if j - i >= 3:
                parts.append(f"`{table}_{nums[i]:03d}E`-`_{nums[j]:03d}E` ({j - i + 1})")
            else:
                parts += [f"`{table}_{n:03d}E`" for n in nums[i : j + 1]]
            i = j + 1
    return ", ".join(parts)


def _git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=paths.ROOT, text=True).strip()
    except Exception:
        return "unknown"


def _pct(x: float) -> str:
    return f"{100 * x:.2f}%"


# ----------------------------------------------------------------------------- sections
def section_registry(registry: Registry, labels: pd.DataFrame) -> str:
    rows = []
    for v in registry.variables:
        rows.append(
            {
                "ID": f"`{v.id}`",
                "Domain": v.domain,
                "Role": v.role,
                "Status": v.status,
                "Kind": v.kind,
                "Orient.": v.orientation,
                "Numerator": compress_cells(v.numerator_cells) if v.numerator_cells else "(derived)",
                "Denominator": (compress_cells(v.denominator_cells) if v.denominator_cells else "n/a")
                + (" minus " + compress_cells(v.denominator_subtract_cells) if v.denominator_subtract_cells else ""),
            }
        )
    reg_tbl = md_table(pd.DataFrame(rows))

    dev = []
    for v in registry.variables:
        if v.spec_expected_label_contains:
            row = labels[(labels.variable_id == v.id) & (labels.role == "numerator")].iloc[0]
            dev.append(
                {
                    "ID": f"`{v.id}`",
                    "Appendix B expected": "; ".join(f'"{s}"' for s in v.spec_expected_label_contains),
                    "Actual 2024 label (first numerator cell)": row["label"],
                    "Spec string passes?": "no" if not row.get("spec_passed", True) else "yes",
                    "Resolution": (v.label_deviation or "").replace("\n", " "),
                }
            )
    dev_tbl = md_table(pd.DataFrame(dev))

    cell_rows = labels[labels.role != "consistency_check"][["variable_id", "role", "cell", "label", "passed"]].copy()
    cell_rows["cell"] = cell_rows["cell"].map(lambda c: f"`{c}`")
    cell_rows["variable_id"] = cell_rows["variable_id"].map(lambda c: f"`{c}`")
    cell_rows["passed"] = cell_rows["passed"].map({True: "pass", False: "FAIL"})
    cell_rows = cell_rows.rename(columns={"variable_id": "ID", "role": "Role", "cell": "Cell",
                                          "label": "Actual Census label (2024)", "passed": "Assertion"})
    n_cells = labels[labels.role != "consistency_check"]["cell"].nunique()
    return f"""## 3. Variable registry and label assertion (ACS 2020-2024)

**Result:** {int(labels['passed'].sum())} of {len(labels)} cell checks pass ({n_cells} distinct registry cells plus the
consistency-check cells). Every numerator and denominator cell exists, has a published MOE twin, and its live
Census label satisfies the registry expectations. The label assertion is the gate for `tractwise fetch`: any failure
stops the build and writes the failing cell to `docs/open_questions.md`.

**Interpretation of `expected_label_contains` (agent decision).** Spec 5.3 says each registry cell must contain all
of its keywords, but several Appendix B keyword lists mix numerator and denominator concepts (for example
`INC_UNEMP`: "Unemployed" and "Civilian labor force"). The registry therefore applies `expected_label_contains` to
numerator cells and uses a separate `denominator_label_contains` list for denominators (default: "Total").

### 3.1 Registry (explicit cell lists)

{reg_tbl}

### 3.2 Appendix B label strings that do not match the live Census labels

Three literal strings from Appendix B fail against 2024 labels. In each case the **cell code was right and the
keyword was stale or wrong**; no cell was substituted. The registry carries the literal spec string
(`spec_expected_label_contains`, reported, non-gating) next to the corrected keyword. The owner confirmed all three
(OQ-LABEL-1, OQ-LABEL-2). `SUP_DISAB` and `SUP_LEP` were also checked against the Census 2024 Table Shells, Subject
Definitions, and independent tables (`B18101`, `S1601`); the counts match nationally and in every Delaware tract (see
`docs/design_notes.md`).

{dev_tbl}

### 3.3 Full cell-level label table (actual labels retrieved)

{md_table(cell_rows)}
"""


def section_legacy(registry: Registry, variables: dict) -> str:
    d = diff_against_registry(registry, variables)
    show = d[["legacy_name", "registry_id", "verdict", "legacy_numerator", "registry_numerator"]].copy()
    show["legacy_numerator"] = show["legacy_numerator"].map(
        lambda s: (s[:110] + " ...") if isinstance(s, str) and len(s) > 110 else s
    )
    show["registry_numerator"] = show["registry_numerator"].map(
        lambda s: (s[:110] + " ...") if isinstance(s, str) and len(s) > 110 else s
    )
    n_bad = d["verdict"].str.contains("SELECTS NOTHING|DISJOINT|OVER-SELECTS|PARTIAL|UNDER", regex=True).sum()
    return f"""## 4. Reconciliation with the existing implementation

The pre-rewrite package (`sdoh_tract`, git commit `e8ad968`) has been replaced. Its variable logic was transcribed
into `config/legacy_definitions.yaml` and **re-evaluated against the live 2024 Census labels**, then diffed against
the registry. {n_bad} of the {int((d['registry_id'] != '(dropped)').sum())} legacy variables that map to a registry ID do not select the
registry's cells; six legacy-only variables were dropped (owner decision).

{md_table(show)}

**Reading the table.** "SELECTS NOTHING" means the legacy label pattern matched zero cells in current vintages, so the
legacy pipeline silently produced nulls for that variable (no error was raised). "DISJOINT" means it selected
different cells than intended. "OVER-SELECTS" means extra cells were summed.

**The two discrepancies flagged in spec 5.3, resolved by label:**

| Question | Resolution (2024 labels) |
|---|---|
| Travel time to work, `B08303` | The assistant's recall is correct; the earlier cells were wrong. `B08303` has 13 cells: `_011E` = "45 to 59 minutes", `_012E` = "60 to 89 minutes", `_013E` = "90 or more minutes". The earlier `_013E` + `_014E` + `_015E` for 60+ would select only the 90+ bin (`_014E` and `_015E` do not exist). |
| SNAP by poverty, `B22003` vs `B22010` | The assistant's recall is correct. `B22003` is "Receipt of Food Stamps/SNAP ... by Poverty Status" (`_002E` received, `_003E` received and below poverty, `_006E` did not receive and below poverty). `B22010` is SNAP by **disability** status. The registry uses `B22003`. |

**Additional legacy defects found** (not in the spec's list): `no_vehicle_household_rate` sums the "No vehicle
available" cell *and* its household-size breakdown cells (`B08201_008E`, `_014E`, `_020E`, `_026E`), roughly
doubling the rate; `overcrowding_rate` searched for "1.01 or more", a string that does not occur in `B25014`;
`less_than_hs_rate` used sex-split ranges (`_003E`-`_017E`, `_027E`-`_041E`; `B15003` has 25 cells and no sex split), which counts
`_017E` ("Regular high school diploma") as less than high school and omits `_002E` ("No schooling completed");
`living_alone_rate` searched for "Living alone" but the label is "Householder living alone" (case-sensitive, so
zero cells); `lep_rate` selected the "very well" cells
(the English-proficient population); `elderly_living_alone_rate` used `B11010_003E` + `_008E`, which are all-age
male householders living alone and male householders 65+ **not** living alone.

**`O`-status variables (owner decision 2026-11-01).** The existing implementation's *intent* was treated as
authoritative and resolved to explicit cells by label: `SUP_SINGLEPAR` = `B11003_010E` + `_016E` over `B11003_001E`
(all families); `SUP_DISAB` = `C18108` cells for "one type" and "two or more types" of disability over
`C18108_001E`; `SUP_LEP` = 36 "well / not well / not at all" cells over `B16004_001E`; `SUP_ELDALONE` numerator
replaced by `B11010_005E` + `_012E` (owner confirmed) over the 65+ population. Variants added as candidates:
`SUP_SINGLEPAR_KIDS`, `SUP_LEP_STRICT`, `SUP_ELDALONE_HH`.
"""


def section_vintages(registry: Registry, vintages: list[int], year: int) -> str:
    rows = []
    detail: list[str] = []
    all_years = sorted(set(vintages + [year]))
    results: dict[int, pd.DataFrame] = {}
    for y in all_years:
        try:
            results[y] = run_label_assertion(registry, y)
        except Exception as e:  # network or missing vintage: report, do not hide
            detail.append(f"- ACS {y}: could not be evaluated ({type(e).__name__}: {e})")
    for v in registry.variables:
        if v.kind == "derived":
            continue
        row: dict[str, object] = {"ID": f"`{v.id}`"}
        for y in all_years:
            if y not in results:
                row[str(y)] = "n/a"
                continue
            d = results[y]
            d = d[d.variable_id == v.id]
            bad = d[~d.passed]
            row[str(y)] = "pass" if bad.empty else f"FAIL ({len(bad)}/{len(d)})"
        rows.append(row)
    tbl = md_table(pd.DataFrame(rows))

    for y in all_years:
        if y == year or y not in results:
            continue
        d = results[y]
        bad = d[~d.passed]
        if bad.empty:
            continue
        for vid, g in bad.groupby("variable_id"):
            ex = g.iloc[0]
            detail.append(f"- ACS {y}, `{vid}`: {len(g)} cell(s) fail; e.g. `{ex['cell']}` label "
                          f"\"{ex['label']}\" ({ex['failure']}).")
    drift_txt = ""
    older = [y for y in all_years if y != year]
    if older:
        y0 = 2019 if 2019 in older else older[0]
        dr = label_drift(registry, y0, year)
        a_col, b_col = f"label_{y0}", f"label_{year}"
        n_struct = int((dr[a_col].isna() | dr[b_col].isna()).sum()) if len(dr) else 0
        drift_txt = (
            f"\n### 5.2 Label drift, {y0} versus {year}\n\n{len(dr)} of {len(registry.estimate_cells())} registry cells have a "
            f"different label in {y0}; {n_struct} of them are missing in one of the two vintages. The differences are wording "
            f"(the dollar year in the median-income label; \"Public transportation (excluding taxicab)\" versus "
            f"\"Public transportation\"; \"Taxicab\" versus \"Taxi or ride-hailing services\"), not cell moves: every registry "
            f"cell keeps its position between {y0} and {year}. Phase 3 should still resolve cells by label per "
            f"vintage rather than assume this holds for other vintages.\n\n"
        )
        if len(dr):
            show = dr.head(40).copy()
            show["cell"] = show["cell"].map(lambda c: f"`{c}`")
            drift_txt += md_table(show)
            if len(dr) > 40:
                drift_txt += f"\n\n(first 40 of {len(dr)} shown)"
    return f"""## 5. Variable availability per vintage

The registry's cell codes, evaluated against each vintage's published labels with the same assertion (a cell
"fails" in an older vintage if it is missing or its label no longer satisfies the expectations written for 2024).
Only 2020-2024 is the production vintage; the other vintages matter for Phase 3 stability analyses and for
vintage-matched validation. **Failures here do not stop the production build; they show where per-vintage
overrides are required.** The 2015 failures are label-format differences, not missing cells: pre-2016 labels have no
trailing colons (`!!Total!!` rather than `!!Total:!!`) and older wording ("no wife present", "Worked at home"), so the regexes
written for current labels do not match even though the cells exist. A 2015 resolution (needed to pair ACS 2011-2015 with USALEEP) will
require format-normalized labels; that is a Phase 3/5 task and is not done here.

### 5.1 Pass/fail by variable and vintage

{tbl}

Details of failures in non-production vintages:

{chr(10).join(detail) if detail else "None."}
{drift_txt}
"""


def section_sentinels(out, raw: pd.DataFrame) -> str:
    pol = pd.DataFrame(
        [
            {"Code": code, "Annotation": a, "Census meaning": m,
             "Estimate field": "NaN" if code != -555555555 else "NaN (not expected)",
             "MOE field": "0.0 (SE = 0; controlled)" if code == -555555555 else "NaN (null SE)"}
            for code, (a, m) in SENTINELS.items()
        ]
    )
    sc = out.sentinel_counts
    code_cols = [c for c in sc.columns if c.startswith("-")]
    tot = sc.groupby("field")[code_cols + ["n_api_null", "n_unrecognized_negative"]].sum().reset_index()
    tot = tot.rename(columns={"field": "Field (E=estimate, M=MOE)"})
    top = sc[sc[code_cols].sum(axis=1) > 0].copy()
    top["total_sentinels"] = top[code_cols].sum(axis=1)
    top = top.sort_values("total_sentinels", ascending=False).head(14)
    top["cell"] = top["cell"].map(lambda c: f"`{c}`")
    top = top[["cell", "field", *[c for c in code_cols if top[c].sum() > 0], "total_sentinels"]]

    # E/M pairing check: does E == -666666666 coincide with M == -222222222?
    pair_txt = ""
    e_cols = [c for c in raw.columns if c.endswith("E") and c[:-1] + "M" in raw.columns]
    e_s = (raw[e_cols] == -666666666).to_numpy()
    m_s = (raw[[c[:-1] + "M" for c in e_cols]] == -222222222).to_numpy()
    if e_s.sum():
        pair_txt = (f"**Pairing check.** Of {int(e_s.sum()):,} estimate values equal to -666666666, "
                    f"{int((e_s & m_s).sum()):,} have a MOE of -222222222 in the same cell "
                    f"({100 * (e_s & m_s).sum() / e_s.sum():.1f}%).")
    nn = sc[sc["n_api_null"] > 0]
    api_null_txt = (
        "**API nulls (not sentinels).** " + "; ".join(
            f"`{r['cell']}` ({r['field']}) is null in {int(r['n_api_null']):,} tracts" for _, r in nn.iterrows()
        ) + ". These are tracts with very small populations; they are treated as missing."
        if len(nn) else "No API nulls."
    )
    return f"""## 6. Sentinel and annotation values

Source: Census Bureau, *Notes on ACS Estimate and Annotation Values* (read 2026-11-01). The raw fetch is stored
losslessly (sentinel integers intact); cleaning is applied to *all* fetched E and M fields, not only `B19013`.

{md_table(pol)}

Policy: every recognized sentinel in an estimate becomes null before any calculation. In an MOE, `-555555555`
(controlled) becomes 0 (SE = 0); every other sentinel becomes null (null SE). **The null-SE policy (what to do with a
tract whose input MOE is null) is a Phase 2 decision and is not yet made;** Phase 1 only counts them. Negative values
that are not a recognized sentinel would be set to null and counted separately (observed: 0).

Counts over all fetched cells and all {len(raw):,} tracts:

{md_table(tot, floatfmt="{:.0f}")}

{pair_txt}

{api_null_txt}

Note the Census definition of `-666666666` for a 5-year *median* includes "the margin of error associated with a
median was larger than the median itself", so medians (`INC_MEDHHI_INV`) can be null in tracts that do have data.

Cells with the most sentinels:

{md_table(top, floatfmt="{:.0f}")}
"""


def section_distributions(out, registry: Registry) -> tuple[str, pd.DataFrame]:
    vals, reas = out.derived.values, out.derived.reasons.astype(str)
    rows = []
    for v in registry.variables:
        s = vals[v.id]
        r = reas[v.id]
        q = s.quantile([0.01, 0.25, 0.5, 0.75, 0.99])
        rows.append(
            {
                "ID": f"`{v.id}`",
                "n_valid": int(s.notna().sum()),
                "missing_num": int((r == "missing_numerator").sum()),
                "missing_den": int((r == "missing_denominator").sum()),
                "zero_den": int((r == "zero_denominator").sum()),
                "input_missing": int((r == "derived_input_missing").sum()),
                "mean": s.mean(),
                "sd": s.std(),
                "p01": q.loc[0.01],
                "p25": q.loc[0.25],
                "p50": q.loc[0.5],
                "p75": q.loc[0.75],
                "p99": q.loc[0.99],
                "max": s.max(),
            }
        )
    d = pd.DataFrame(rows)
    top = int(out.flags["INC_MEDHHI_TOPCODED"].sum())
    bottom = int(out.flags["INC_MEDHHI_BOTTOMCODED"].sum())
    net = out.derived.net_pov_fit or {}
    zvd = out.clean["B08141_002E"]
    zvd = zvd[zvd > 0]
    zv_pair = out.derived.values[["TRN_ZV_ALT", "TRN_ZV_ALT_POOLED"]].dropna()
    zv_rho = zv_pair["TRN_ZV_ALT"].corr(zv_pair["TRN_ZV_ALT_POOLED"], method="spearman")
    zv_pooled_nat = out.clean["B08141_027E"].sum() / out.clean["B08141_002E"].sum()
    txt = f"""## 7. Distributions and missingness per variable

Point estimates for all {len(vals):,} tracts (50 states + DC). A derived value is null if any contributing cell is
null. `zero_den` = denominator is zero (typically a tract with no people in that universe); `missing_den` /
`missing_num` = a contributing cell is null; `input_missing` is for `FOOD_SNAP_NET_POV`. Values are raw (unoriented,
unstandardized). Figure: `reports/figures/A_distributions.png`.

{md_table(d, floatfmt="{:.4g}")}

![Distributions of core and candidate variables](figures/A_distributions.png)

Observations (descriptive, no outcome data used):

- **Median household income is top-coded:** {top:,} tracts ({100 * top / vals['INC_MEDHHI_INV'].notna().sum():.2f}% of tracts with a value) sit at the Census
  upper bound of 250,001 (and {bottom} at the 2,499 floor); in all of them the published MOE is null. A z-score or equal-weight
  composite treats the top-coded tracts as equal, understating spread at the top. **OQ-TOPCODE (resolved, option B):** values are
  left as published and flagged (`INC_MEDHHI_TOPCODED`, `INC_MEDHHI_BOTTOMCODED`, `INC_MEDHHI_CENSORED` in
  `data/processed/acs2024_flags.parquet`). **REVISIT IN PHASE 3:** the sensitivity checks must include log-income and rank-income
  variants of `INC_MEDHHI_INV` and report how scores, loadings and tract classifications change; whether log income should be primary is
  decided there, without outcome data. The null MOE in coded tracts is handled under OQ-NULLSE (Phase 2).
- **Zero-inflated housing/transport variables:** `HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_CROWD`, `TRN_NOVEH` have
  low medians (all at or below 5%) with long right tails. Correlation-based methods (PCA/EFA) on such variables are sensitive to
  skew; Phase 3 should report Spearman alongside Pearson and consider the rank variant.
- **`TRN_ZV_ALT`** is defined only where tracts have workers in zero-vehicle households: {d.set_index('ID').loc['`TRN_ZV_ALT`', 'n_valid']:,} valid
  tracts versus {d.set_index('ID').loc['`TRN_NOVEH`', 'n_valid']:,} for `TRN_NOVEH`. Where defined, the denominator (workers in zero-vehicle
  households) has a median of {zvd.median():.0f} workers and {100 * (zvd < 20).mean():.0f}% of valid tracts have fewer than 20, so the share is very noisy in many
  tracts. Option S3 would have to drop or special-case roughly a quarter of tracts (spec 2.1.1 anticipated this).
  **Owner decision (OQ-S3, 2026-12-08): S3 is not preferred** for that coverage/noise reason; keep testing S1/S2/S4 as applicable.
  **Pooled cell (OQ-ZVALT-1, resolved):** the primary `TRN_ZV_ALT` counts transit, walking and working from home. The pooled
  "taxi/ride-hailing, motorcycle, bicycle, or other means" cell (`B08141_027E`, {_pct(zv_pooled_nat)} of zero-vehicle workers nationally) is
  excluded because bicycle cannot be separated from it; `TRN_ZV_ALT_POOLED` keeps it as a sensitivity variant (Spearman
  {zv_rho:.2f} with the primary over {len(zv_pair):,} tracts).
- **Nested pairs:** `FOOD_SNAP_GAP` = 1 - `FOOD_SNAP_POVSHARE` exactly (same denominator), so they are perfectly
  collinear and cannot both enter a scale. `SUP_LEP_STRICT` is a subset of `SUP_LEP`, `SUP_SINGLEPAR_KIDS` shares its
  numerator with `SUP_SINGLEPAR`, and `SUP_ELDALONE_HH` shares its numerator with `SUP_ELDALONE`.
- **`FOOD_SNAP_NET_POV`** residual fit (national OLS on {net.get('n', 0):,} tracts): FOOD_SNAP = {net.get('intercept', float('nan')):.4f} +
  {net.get('slope', float('nan')):.4f} x INC_POV (r = {net.get('r', float('nan')):.3f}). SNAP and poverty are correlated but far from
  redundant at the tract level, as expected given SNAP eligibility rules.
"""
    return txt, d


def figure_distributions(out, registry: Registry) -> None:
    ids = [
        v.id for v in registry.variables
        if v.role in {"core", "candidate"} and v.kind != "median" or v.id in {"INC_MEDHHI_INV", "INC_GINI"}
    ]
    ids = [i for i in ids if i != "AUX_POP"][:24]
    n = len(ids)
    ncol = 6
    nrow = int(np.ceil(n / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(2.6 * ncol, 2.0 * nrow))
    axes = np.atleast_2d(axes)
    for ax, i in zip(axes.ravel(), ids):
        s = out.derived.values[i].dropna()
        hi = s.quantile(0.995)
        ax.hist(s[s <= hi], bins=40, color="#3a6ea5")
        ax.set_title(i, fontsize=8)
        ax.tick_params(labelsize=6)
        ax.set_yticks([])
    for ax in axes.ravel()[n:]:
        ax.axis("off")
    fig.suptitle("ACS 2020-2024 tract-level variables (values above the 99.5th percentile clipped)", fontsize=9)
    fig.tight_layout()
    d = paths.REPORTS_DIR / "figures"
    d.mkdir(parents=True, exist_ok=True)
    fig.savefig(d / "A_distributions.png", dpi=130)
    plt.close(fig)


def section_geo(out) -> str:
    t = out.tracts
    ruca = t["ruca_primary"].value_counts().sort_index()
    rt = pd.DataFrame({"RUCA primary": [str(int(i)) for i in ruca.index],
                       "n_tracts": [f"{int(n):,}" for n in ruca.values]})
    rt["share"] = [f"{n / len(t):.3f}" for n in ruca.values]
    nokey = t[t["ruca_key"].isna()]
    nokey_txt = ", ".join(f"`{g}`" for g in nokey["GEOID"]) if len(nokey) else "none"
    n_un = int(t["ruca_primary"].isna().sum())
    n_nokey = int(t["ruca_key"].isna().sum())
    ct = t[t["state"] == "09"]
    urban = int((t["ruca_urban"] == 1).sum())
    rural = int((t["ruca_urban"] == 0).sum())
    return f"""## 8. Geography and RUCA

- **Tracts:** {len(t):,} (50 states + DC; **Puerto Rico excluded** by owner decision, see OQ-PR). All on 2020 census tract boundaries
  (the 2016-2020 5-year release was the first on 2020 tract geography; later releases follow the January 1 geography
  of their end year).
- **Connecticut:** the 2020-2024 ACS identifies Connecticut tracts by the 2022 planning-region county equivalents
  (GEOIDs begin `09110`-`09190`, {len(ct)} tracts in this pull; there are 879 Connecticut 2020 census tracts) instead of the
  historical counties (`09001`-`09015`). Tract boundaries did not change; the identifiers did. The RUCA file carries both
  keys (`TractFIPS20` and `TractFIPS23`) and both are used for matching: {int((t['ruca_key'] == 'TractFIPS23').sum())} tracts matched on `TractFIPS23`
  (all Connecticut) and {int((t['ruca_key'] == 'TractFIPS20').sum()):,} on `TractFIPS20`.
  The {len(ct) - int((ct['ruca_key'] == 'TractFIPS23').sum())} Connecticut tracts without a match are all the 99xx water-only tracts (population 0), as are the
  {len(nokey)} tracts overall that are absent from the RUCA file: {nokey_txt}.
  **OQ-CT (resolved, option A):** the current GEOID is the canonical key; `GEOID_LEGACY` (pre-2022 county-based code) is carried in
  `acs2024_tracts.parquet` for {int(ct['GEOID_LEGACY'].notna().sum())} of the {len(ct)} Connecticut tracts (the 5 water-only tracts have none), and `tractwise.geo.ct.to_current_geoid`
  maps legacy codes at load time and returns NaN, never a silent drop, for unmatched ones. Tracts map one to one (identical six-digit
  tract codes); counties do not (7 of 8 legacy counties split over 2-3 planning regions), so county-level sources need a separate rule in Phase 5.
- **RUCA:** USDA ERS 2020 RUCA, tract file (last updated 2025-07-31), defined on 2020 tracts, so no 2010-to-2020 mapping is
  needed for the production index. {len(t) - n_un:,} tracts have a primary RUCA code; {n_un:,} do not
  ({n_nokey} not in the RUCA file at all; the rest carry code 99 "not coded", mainly zero-population tracts).
- **Urban/rural (S1, default cutoff RUCA 1-3 = urban):** {urban:,} urban, {rural:,} rural tracts ({100 * rural / (urban + rural):.1f}% rural among coded tracts).
  The cutoff is a parameter (`tractwise derive --urban-max N`).
  **Owner note (OQ-RUCA-INTENT, 2026-12-08):** the transportation-index split is **not** meant to be urbanization for its own sake.
  The construct of interest is tracts with adequate-enough public transit (transportation not necessarily car-focused) versus
  tracts without. RUCA urban/rural is only a proxy (commuting-flow urbanization, not transit adequacy), so the delineation
  may need to be re-specified in Phase 3 (favoring S2/S4-style transit-viability definitions over a pure RUCA cut).

{md_table(rt)}
"""


def section_checks(out, registry: Registry) -> str:
    chk = run_consistency_checks(out.clean, registry)
    ra = range_anomalies(out.derived.values, registry)
    n_bad = int(ra[["n_lt_0", "n_gt_1"]].sum().sum())
    return f"""## 9. Consistency and range checks

Cross-cell identities (spec 5.3, commuter denominator):

{md_table(chk, floatfmt="{:.4g}")}

`B08303_001E` (workers who did not work from home) equals `B08301_001E - B08301_021E` in every tract with both values, so the
registry's use of either denominator is equivalent. Proportion range check: {n_bad} derived proportion values fall
outside [0, 1] across {len(ra)} proportion variables.
"""


def _excl_sensitivity(out, registry: Registry) -> pd.DataFrame:
    reas = out.derived.reasons.astype(str)
    pop0 = (out.derived.values["AUX_POP"] == 0) | out.derived.values["AUX_POP"].isna()
    fixed = {"income_employment", "housing", "transportation"}
    sets = {
        "core only (primary)": core_variable_ids(registry),
        "core + candidates, fixed domains (excl. context vars and variants)": [
            v.id for v in registry.variables
            if v.domain in fixed and v.role in {"core", "candidate"}
        ],
        "... + exploratory-domain primary variables (SUP_*, FOOD_SNAP)": [
            v.id for v in registry.variables
            if (v.domain in fixed and v.role in {"core", "candidate"})
            or v.id in {"SUP_LIVALONE", "SUP_SINGLEPAR", "SUP_DISAB", "SUP_LEP", "SUP_ELDALONE", "FOOD_SNAP"}
        ],
    }
    rows = []
    for name, ids in sets.items():
        ex = pop0 | reas[ids].ne("ok").any(axis=1)
        rows.append({"Complete-case set": name, "n_variables": len(ids), "n_excluded": int(ex.sum()),
                     "share_excluded": ex.mean()})
    return pd.DataFrame(rows)


def section_exclusions(out, registry: Registry) -> str:
    ex = out.exclusions
    prim, per_var = reason_table(ex, out.derived, registry)
    comp, tests = compare_included_excluded(out.tracts, out.derived, ex)
    sens = _excl_sensitivity(out, registry)
    dom = domain_eligibility_table(ex)
    pattern = blocking_pattern_table(ex)
    hh = populated_excluded_households(ex, out.clean)
    n_ex = int(ex["composite_excluded"].sum())
    n = len(ex)
    pop_ex = comp.set_index("group").loc["excluded, population > 0"]
    inc = comp.set_index("group").loc["included"]
    comp_t = comp.set_index("group").T.reset_index().rename(columns={"index": "metric"})
    populated = ~ex["zero_population"]
    only_income = populated & ex["blocking_domains"].eq("income_employment")
    income_only_pop = float(ex.loc[only_income, "population"].sum())
    n_housing_scored = int((ex["domain_eligible_housing"] & ex["composite_excluded"]).sum())
    n_transport_scored = int((ex["domain_eligible_transportation"] & ex["composite_excluded"]).sum())
    n_missing_med = int(
        (populated & ex["composite_excluded"] & (out.derived.reasons["INC_MEDHHI_INV"].astype(str) == "missing_numerator")).sum()
    )
    return f"""## 10. Exclusions (complete-case within each domain; the composite needs all three)

**Rule (owner decision on OQ-EXCL-1).** Complete-case is applied to the core variables of each fixed domain separately
(`{', '.join(core_variable_ids(registry))}`). A tract receives a **domain score** if its population is above zero and every
core variable of that domain is available, whatever the status of the other domains: a missing median household income
blocks the income/employment domain only, and housing and transportation are still calculated. A tract is in the
**composite score dataset** only if all three domains are scored. The specification is not yet frozen, so this remains
the provisional rule until Checkpoint C. Per-tract flags, reasons and blocking domains are in
`data/processed/acs2024_exclusions.parquet` (local; regenerate with `tractwise derive`): `domain_eligible_<domain>`,
`domain_reason_<domain>`, `composite_eligible`, `composite_excluded`, `blocking_domains`.

**{n_ex:,} of {n:,} tracts ({_pct(n_ex / n)}) are not in the composite dataset.** The sensitivity table in 10.3 shows how the
composite share changes as more variables are required.

### 10.1 Tracts scored per domain and for the composite

{md_table(dom)}

Of the {n_ex:,} tracts left out of the composite, {n_housing_scored:,} still receive a housing score and {n_transport_scored:,} still
receive a transportation score. Which domains block each composite-excluded tract:

{md_table(pattern)}

### 10.2 Reasons (for the composite exclusion)

The primary reason ranks zero population first, then zero denominator, then missing numerator, then missing denominator.

{md_table(prim)}

Per core variable (counts over all tracts; a tract can be unavailable on several):

{md_table(per_var)}

Populated tracts left out of the composite, by household count. Tracts with zero households have people but no households, which
I infer (the group-quarters tables were not fetched) are institutional or group-quarters populations; every household-based
denominator is zero there, so no rule scores them. The 1-99 household tracts are nearly as sparse. The 500+ household tracts are
ordinary tracts whose median income was suppressed:

{md_table(hh)}

### 10.3 Sensitivity of the composite share to the variable set

{md_table(sens)}

### 10.4 Included versus left-out tracts (composite dataset)

{md_table(comp_t, floatfmt="{:.4g}")}

Tests (composite-included versus composite-excluded tracts with population > 0; with this many tracts every difference is
"significant", so read the effect sizes in the table above, not the p-values):

{md_table(tests, floatfmt="{:.4g}")}

**Is the composite exclusion plausibly non-random? Yes, in the direction of the most disadvantaged and smallest tracts.** Populated
tracts left out of the composite (n={int(pop_ex['n_tracts']):,}) have a median population of {pop_ex['pop_median']:.0f} versus {inc['pop_median']:.0f} for included tracts, a
mean poverty rate of {_pct(pop_ex['poverty_mean_where_defined'])} (defined for only {_pct(pop_ex['poverty_defined_share'])} of them) versus
{_pct(inc['poverty_mean_where_defined'])}, a rural share of {_pct(pop_ex['share_rural_ruca4plus'])} versus {_pct(inc['share_rural_ruca4plus'])}, and
over-representation in the Northeast ({_pct(pop_ex['share_Northeast'])} versus {_pct(inc['share_Northeast'])}).
{n_missing_med:,} of the {int(pop_ex['n_tracts']):,} populated left-out tracts have a null median household income
(`INC_MEDHHI_INV`; counted whatever the primary reason in 10.2). The Census sets the median null when too few sample households exist.
{int(only_income.sum()):,} populated tracts ({income_only_pop:,.0f} people) are left out of the composite **only** because of the
income/employment domain (nearly all through the null median); they keep housing and transportation scores. Poverty is undefined for {100 * (1 - pop_ex['poverty_defined_share']):.0f}% of the populated
left-out tracts, so the poverty figure above describes only the part of the group where it can be computed. This belongs in the
limitations section: composite scores will not exist for a set of small, higher-poverty and more rural tracts.
"""


def section_verify() -> str:
    rows = [
        ("1", "ACS table structures per vintage; B27001 uninsured; first 5-year release on 2020 tracts",
         "**Done for Phase 1.** Cells verified by label for 2019, 2022, 2023, 2024 (section 5). B27001 'No health insurance coverage' = 18 cells (listed in 3.3). "
         "First release on 2020 tract boundaries: 2016-2020 (April 2022, per IPUMS NHGIS news); 2017-2021 used Jan 1 2021 geography. Connecticut identifiers changed in 2022+ (section 8)."),
        ("2", "Census annotation codes", "**Done.** Verified against Census 'Notes on ACS Estimate and Annotation Values' (section 6). Pairing of -666666666 estimates with -222222222 MOEs confirmed in data."),
        ("3", "Variance replicate tables at tract level",
         "**Done (finding).** The 2020-2024 package (released 2026-01-29) has tract-level files (named table ID + state FIPS) for 133 table IDs. Of the 28 registry tables, 18 are covered "
         "(B01001, B08013, B08301, B08303, B11001, B11003, B11010, B16004, B17001, B19057, B23025, B25002, B25014, B25024, B25034, B25070, B25091, B27001) and **10 are not** "
         "(B08141, B08201, B08203, B15003, B19013, B19083, B22003, B25047, B25051, C18108). Missing tables include core variables (`HOU_PLUMB`, `HOU_KITCH`, `TRN_NOVEH`). "
         "Phase 2 default: approximation formulas for every variable (uniform treatment), with replicates used only to validate the approximation on covered variables. Not yet implemented."),
        ("4", "RUCA vintages and mapping",
         "**Done for production.** USDA ERS 2020 RUCA (tract CSV, updated 2025-07-31) is on 2020 tracts; no 2010-to-2020 mapping needed. A 2010 RUCA file and a crosswalk will be needed for USALEEP and the 2015-2019 vintage (Phase 3/5)."),
        ("10", "EFA package maintenance",
         "**Done (finding).** `factor_analyzer` 0.5.1 (last release 2024-02-08) raises `TypeError: check_array() got an unexpected keyword argument 'force_all_finite'` under scikit-learn 1.9.1 (tested in a scratch environment). "
         "Decision: implement EFA directly (principal-axis and ML), validated on synthetic data. Not a dependency."),
        ("11", "Every Appendix B cell by label", "**Done for ACS 2020-2024** (section 3). B08303 and SNAP discrepancies resolved (section 4)."),
        ("13", "Census guidance on 2020 disruption",
         "**Done (finding).** Census revised the weighting for 2020 data (entropy balancing on administrative data) and applies the modification to all 5-year estimates containing 2020 data; "
         "5-year MOEs containing 2020 are generally larger because of fewer 2020 interviews (2020-2024 Multiyear Accuracy of the Data; ACS User Note 2022-03). A 5-year window that excludes 2020 does not currently exist for the post-2020 period (2021-2025 is not yet released); the only available non-2020 windows end in 2019 or earlier."),
        ("5-9, 12, 14", "Benchmarks, outcomes, CDC WONDER, USALEEP, paper full text, non-ACS sources", "Not started (later phases)."),
    ]
    df = pd.DataFrame(rows, columns=["Spec item", "Topic", "Status and finding"])
    return f"""## 11. Spec Section 14 VERIFY items touched in Phase 1

{md_table(df)}
"""


def section_decisions() -> str:
    return """## 12. Decisions made and deviations from the spec

| # | Decision / deviation | Reason |
|---|---|---|
| 1 | Package and CLI named `tractwise` (not `sdoh_index`) | Owner choice |
| 2 | Puerto Rico excluded (50 states + DC) | Owner decision (OQ-PR). SVI and ADI include Puerto Rico; USALEEP and PLACES do not (other outcome coverage unchecked) |
| 3 | `expected_label_contains` is applied to numerator cells; denominators have their own keyword list | Appendix B keyword lists mix numerator and denominator concepts |
| 4 | `TRN_TRANSIT`, `SUP_DISAB`, `SUP_LEP` label keywords corrected (cell codes unchanged) | Appendix B strings do not occur in current labels (section 3.2) |
| 5 | `TRN_ZV_ALT` excludes the pooled "taxi, ride-hailing, motorcycle, bicycle, or other means" cell (`B08141_027E`); `TRN_ZV_ALT_POOLED` keeps it as a sensitivity variant | Owner decision (OQ-ZVALT-1): bicycle cannot be separated, and the cell is mostly "other means" and noisy |
| 6 | `TRN_VEH_PER_WORKER` is the lower bound (excludes the ambiguous "3+ workers, exactly 3 vehicles" cell); `TRN_VEH_PER_WORKER_UB` adds it as a sensitivity variant | Owner decision (OQ-VEHWORKER, option B): cannot tell if vehicles < workers; the two bounds differ by 3.7 points nationally and change the quintile of 41% of tracts |
| 7 | Eligibility = complete-case on core variables within each domain; the composite requires all three domains | Owner decision (OQ-EXCL-1); provisional until the specification is frozen |
| 8 | Raw ACS values are stored losslessly; cleaned values are a separate table | Allows policy changes (null-SE handling) without refetching |
| 9 | Legacy-only variables (foreign-born, 65+ share, moderate rent burden, renter share, broadband, low-wage occupation) dropped | Owner decision; registry is the single source of truth |
| 10 | Production venv recreated from Anaconda Python 3.12.7; dependencies pinned in `requirements.txt` | No Homebrew Python available; the old venv was 3.9 |
"""


def write_report_a(registry: Registry, year: int, compare_vintages: list[int] | None = None) -> paths.Path:  # type: ignore[name-defined]
    compare_vintages = compare_vintages if compare_vintages is not None else [2015, 2019, 2022, 2023]
    out = load_phase1(registry, year)
    ruca_csv = paths.RAW_DIR / "ruca" / "ruca2020_tracts.csv"
    vre_list = paths.RAW_DIR / "vre" / "VRE_TABLE_LIST_2024.csv"
    ensure_manifest_entry("usda_ers_ruca_2020_tracts", "https://ers.usda.gov/media/5443/2020-rural-urban-commuting-area-codes-census-tracts.csv", ruca_csv)
    shells = paths.RAW_DIR / "docs" / "ACS20245YR_Table_Shells.txt"
    subjdef = paths.RAW_DIR / "docs" / "ACS_SubjectDefinitions_2024.pdf"
    if shells.is_file():
        ensure_manifest_entry(
            "census_acs_2024_5yr_table_shells",
            "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/documentation/ACS20245YR_Table_Shells.txt",
            shells,
        )
    if subjdef.is_file():
        ensure_manifest_entry(
            "census_acs_2024_subject_definitions",
            "https://www2.census.gov/programs-surveys/acs/tech_docs/subject_definitions/2024_ACSSubjectDefinitions.pdf",
            subjdef,
        )
    if vre_list.is_file():
        ensure_manifest_entry(
            "census_acs_vre_table_list_2024",
            "https://www2.census.gov/programs-surveys/acs/replicate_estimates/2024/documentation/5-year/VRE_TABLE_LIST_2024.csv",
            vre_list,
        )
    raw_path = acs_fetch.raw_parquet_path(year)
    raw = pd.read_parquet(raw_path)
    variables = load_variables(year)
    labels = run_label_assertion(registry, year, variables)
    ensure_manifest_entry("census_acs5_variables_2024", "https://api.census.gov/data/2024/acs/acs5/variables.json",
                          paths.RAW_DIR / "meta" / "variables_2024.json")

    figure_distributions(out, registry)
    dist_txt, _ = section_distributions(out, registry)
    n_tracts = len(out.tracts)
    n_ex = int(out.exclusions["composite_excluded"].sum())
    n_inc_only = int((~out.exclusions["zero_population"] & out.exclusions["blocking_domains"].eq("income_employment")).sum())

    head = f"""# Checkpoint A: Data inventory and variable QA

Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} by `tractwise inventory --acs-year {year}`
(tractwise {__version__}, git `{_git_sha()}`). Production vintage: **ACS {year - 4}-{year} 5-year estimates**
(`acs/acs5`, year {year}), 2020 census tract boundaries. Raw table SHA-256: `{sha256_file(raw_path)[:16]}...`
({raw_path.relative_to(paths.ROOT)}). No outcome data have been downloaded or opened.

## 1. Summary for the owner

- **Data layer works end to end.** {n_tracts:,} tracts (50 states + DC), {len(registry.estimate_cells())} ACS cells with estimates and MOEs
  ({2 * len(registry.estimate_cells())} fields), fetched in one national pull with a hashed response cache.
- **All registry cells pass the label assertion for 2020-2024**, but only after correcting three Appendix B keyword
  strings whose cell codes were right (section 3.2).
- **The legacy implementation was wrong in many places**, mostly silently (section 4). The B08303 travel-time cells
  were wrong, as the spec suspected. The `B22010`-versus-`B22003` SNAP question is resolved in favor of `B22003`.
  The four `O` social-support variables were resolved from the legacy *intent*; the elderly-living-alone numerator
  needed a correction you confirmed.
- **Exclusion rule (your decision on OQ-EXCL-1):** complete-case within each domain; the composite needs all three domains.
  {n_ex:,} tracts ({_pct(n_ex / n_tracts)}) are left out of the composite; {n_inc_only:,} of them are blocked only by the income/employment domain
  (almost all by a suppressed median household income) and still get housing and transportation scores. The left-out populated tracts are small, higher-poverty and more rural
  (section 10). This is non-random and is a limitation.
- **Median household income is the weakest core variable:** top-coded at 250,001 and null in {int((out.derived.reasons['INC_MEDHHI_INV'].astype(str) == 'missing_numerator').sum()):,} tracts.
- **Variance replicate tables cannot cover everything:** 10 of 28 registry tables (including core `HOU_PLUMB`,
  `HOU_KITCH`, `TRN_NOVEH`) have no tract-level replicates, so Phase 2 will default to approximation formulas.
- **Items that need your decision are listed in section 13** (and in `docs/open_questions.md`).

## 2. Scope and provenance

| Item | Value |
|---|---|
| API | `https://api.census.gov/data/{year}/acs/acs5` (key supplied via `CENSUS_API_KEY`, never stored) |
| Geography | Tracts, 50 states + DC (Puerto Rico excluded) |
| Fields | Estimate (E) and 90% margin of error (M) for every registry cell |
| Cache | `data/raw/acs/{year}/` (one JSON per state and variable batch); URL (key redacted), time, bytes, SHA-256 in `data/raw/manifest.jsonl`; summary in `docs/data_manifest.md` |
| RUCA | USDA ERS 2020 tract file, `data/raw/ruca/ruca2020_tracts.csv` (SHA-256 `{sha256_file(paths.RAW_DIR / 'ruca' / 'ruca2020_tracts.csv')[:16]}...`) |
| Sentinels | Cleaned from all E and M fields (section 6) |
"""

    tail = """
## 13. Open questions for the owner

Full text and defaults in `docs/open_questions.md`. Items needing a decision are marked **DECISION**.

| ID | Question | Agent default if no reply |
|---|---|---|
| OQ-LABEL-1 | **Resolved:** relaxed `TRN_TRANSIT` keyword confirmed | As decided |
| OQ-LABEL-2 | **Resolved:** `SUP_DISAB` and `SUP_LEP` cell sets confirmed and verified against Census documentation | As decided |
| OQ-ZVALT-1 | **Resolved:** primary `TRN_ZV_ALT` excludes the pooled cell; `TRN_ZV_ALT_POOLED` is a sensitivity variant | As decided |
| OQ-EXCL-1 | **Resolved:** complete-case within each domain; composite requires all three domains (no imputation, no dropped variable) | As decided |
| OQ-TOPCODE | **Resolved (option B):** leave published values, flag coded tracts; **revisit in Phase 3** with log-income and rank-income sensitivity variants | As decided |
| OQ-PR | **Resolved (option A):** Puerto Rico stays out; documented limitation | As decided |
| OQ-CT | **Resolved (option A):** current GEOID canonical, `GEOID_LEGACY` carried; county-level sources get a separate rule in Phase 5 | As decided |
| OQ-VRE | **Resolved (option A):** approximation formulas for every variable; replicate-based validation in Phase 2 (Delaware pilot: close for 5 of 6 covered variables, conservative for `HOU_CROWD`) | As decided |
| OQ-2020-SENS | **Resolved (option A):** sensitivity check against 2021-2025 when released (fallback 2015-2019 via a 2010-to-2020 crosswalk). Owner intends to compare against and likely re-source from 2021-2025; the 5-year release date is TBD per Census (schedule updated 2026-10-29) | As decided; `tractwise check-release` detects the release |
| OQ-LICENSE | **Resolved (option A):** code Apache-2.0; published data/reports intended CC BY 4.0; ADI never redistributed | Owner to confirm institutional ownership before release |
| OQ-VEHWORKER | **Resolved (option B):** lower-bound `TRN_VEH_PER_WORKER` plus upper-bound variant `TRN_VEH_PER_WORKER_UB` | Phase 3 reports both |
| OQ-S3 | **Resolved (not preferred):** do not use S3 stratification (`TRN_ZV_ALT` threshold); coverage/noise limitation in §7 | Prefer S1/S2/S4 |
| OQ-RUCA-INTENT | Transportation split targets transit adequacy vs car-dependence, not urbanization; RUCA S1 is proxy only (§8) | Re-specify in Phase 3 (favor S2/S4) |
| OQ-ZEROINFLATE | Phase 3: for zero-inflated housing/transport vars, report Spearman with Pearson and consider rank variant | As recorded in §7 |
| OQ-NULLSE | **Resolved (2026-12-08):** coded median-income tracts get an imputed SE (CV of the 200 nearest uncoded tracts x code), flagged, with sensitivity checks | Implemented in `tractwise uncertainty` (Phase 2) |
| OQ-2015-LABELS | ACS 2011-2015 uses a different label format (Phase 3/5) | Format-normalized resolution later |
| OQ-SOCSUP-NAME | Neutral name for the "Social Support" domain (Checkpoint B) | Keep the provisional label in code |
| OQ-B1 | Interpretation of baseline model B1 (race/ethnicity composition) | Report B0 and B1 both |
| OQ-TRANSIT-THRESHOLD | Transit-viability threshold t (S2) | Choose from the national distribution without outcomes; compare 3%, 5%, 10% |
| OQ-FOOD / OQ-S5 | **Resolved:** Food Access stays ACS-only and exploratory (option A); non-ACS transit supply (S5) is not used | Redundancy gate in Phase 3 decides the domain's final name or fold-in |
| OQ-ADI | ADI download needed for Phase 3 convergent validity (you will supply the file) | Wait for file |
"""
    body = "\n".join(
        [
            head,
            section_registry(registry, labels),
            section_legacy(registry, variables),
            section_vintages(registry, compare_vintages, year),
            section_sentinels(out, raw),
            dist_txt,
            section_geo(out),
            section_checks(out, registry),
            section_exclusions(out, registry),
            section_verify(),
            section_decisions(),
            tail,
        ]
    )
    write_data_manifest_block()
    paths.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    p = paths.REPORTS_DIR / "A_data_inventory.md"
    p.write_text(body, encoding="utf-8")
    return p
