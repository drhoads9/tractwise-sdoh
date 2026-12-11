"""Generate reports/B2_housing_composite.md (Checkpoint B2) from the Phase 3b tables.

Hand edits to the report are lost on regeneration: edit this generator instead.
"""

from __future__ import annotations

from datetime import date

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from tractwise.acs.metadata import load_variables  # noqa: E402
from tractwise.construct.housing3b import OUT_DIR, TABLES_DIR, all_sets, decision_table, load_cfg  # noqa: E402
from tractwise.construct.report_b import md  # noqa: E402
from tractwise.paths import ROOT  # noqa: E402
from tractwise.registry import load_registry  # noqa: E402

REPORT = ROOT / "reports" / "B2_housing_composite.md"
FIG_DIR = ROOT / "reports" / "B2_figures"
CRIT = ["c1_k_ge_3", "c2_one_factor", "c3_loadings", "c4_no_boundary", "c5_tucker", "c6_redundancy"]


def T(name: str) -> pd.DataFrame:
    return pd.read_csv(TABLES_DIR / f"{name}.csv")


def have(name: str) -> bool:
    return (TABLES_DIR / f"{name}.csv").exists()


def _pf(x: str) -> str:
    return "pass" if str(x).startswith("PASS") else ("**fail**" if str(x).startswith("FAIL") else str(x))


# ----------------------------------------------------------------------------------------------- figures
def figures() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    s = T("partA_summary")
    sets = list(dict.fromkeys(s["set"]))
    fig, ax = plt.subplots(figsize=(9, 4.5))
    x = np.arange(len(sets))
    for off, run, col in ((-0.2, "raw", "#4c78a8"), (0.2, "rank", "#f58518")):
        v = s[s.run == run].set_index("set").reindex(sets)["efa_min_loading"]
        ax.bar(x + off, v, 0.4, label=run, color=col)
    ax.axhline(0.40, color="k", ls="--", lw=1)
    ax.axhline(0, color="grey", lw=0.5)
    ax.set_xticks(x, sets, rotation=60, ha="right")
    ax.set_ylabel("smallest one-factor ML loading")
    ax.set_title("Part A: smallest loading per set (criterion 3 needs >= 0.40, dashed)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "partA_min_loading.png", dpi=130)
    plt.close(fig)

    if have("partB_importance"):
        imp = T("partB_importance")
        cands = list(dict.fromkeys(imp["candidate"]))
        fig, axes = plt.subplots(1, len(cands), figsize=(5.2 * len(cands), 4), sharey=True, squeeze=False)
        for ax, c in zip(axes[0], cands):
            d = imp[imp.candidate == c]
            stages = list(dict.fromkeys(d["stage"]))
            doms = list(dict.fromkeys(d["domain"]))
            for j, dm in enumerate(doms):
                ax.bar(np.arange(len(stages)) + (j - 1) * 0.27, [d[(d.stage == st) & (d.domain == dm)]["share"].iloc[0] for st in stages], 0.27, label=dm)
            ax.axhline(1 / 3, color="k", ls="--", lw=1)
            ax.set_xticks(range(len(stages)), [st.replace("importance-fitted", "fitted").replace(" weights", "") for st in stages], rotation=30, ha="right", fontsize=8)
            ax.set_title(c)
        axes[0][0].set_ylabel("importance share")
        axes[0][0].legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(FIG_DIR / "partB_importance_shares.png", dpi=130)
        plt.close(fig)

    sc_path = OUT_DIR / "partB_scores_2024.parquet"
    if sc_path.exists():
        sc = pd.read_parquet(sc_path)
        if "H_COST|dom_housing" in sc:
            fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
            for ax, (xc, lab) in zip(axes, (("C1_base|dom_income", "income domain score (higher = more deprived)"),
                                            ("C1_base|dom_housing", "Phase 3 four-core housing score"))):
                d = sc[[xc, "H_COST|dom_housing"]].dropna()
                ax.hexbin(d[xc].clip(-4, 6), d["H_COST|dom_housing"].clip(-4, 6), gridsize=60, bins="log", cmap="viridis")
                ax.set_xlabel(lab)
                ax.set_ylabel("H_COST housing_cost score")
                ax.set_title(f"Spearman {d.corr(method='spearman').iloc[0, 1]:.2f}")
            fig.tight_layout()
            fig.savefig(FIG_DIR / "partB_hcost_alignment.png", dpi=130)
            plt.close(fig)
    if have("partB_direction_by_income_quintile"):
        by = T("partB_direction_by_income_quintile").set_index("income_domain_quintile")
        fig, ax = plt.subplots(figsize=(8, 4.5))
        for c in by.columns:
            if c.startswith("HOU_") and "30P_INC" in c:
                ax.plot(range(len(by)), by[c], marker="o", label=c)
        ax.set_xticks(range(len(by)), [i.split(" ")[0] for i in by.index])
        ax.set_xlabel("income-domain quintile (Q5 = most deprived)")
        ax.set_ylabel("mean share cost-burdened (30%+) in the income group")
        ax.legend(fontsize=8)
        ax.set_title("Cost burden among income-limited groups by tract income deprivation")
        fig.tight_layout()
        fig.savefig(FIG_DIR / "partB_hcost_by_income_quintile.png", dpi=130)
        plt.close(fig)


# ----------------------------------------------------------------------------------------------- label table
def label_table() -> pd.DataFrame:
    reg = load_registry()
    labels = load_variables(2024)
    rows = []
    for v in reg.variables:
        if v.role != "phase3b" or v.derived_op:
            continue
        for kind, cells in (("numerator", v.numerator_cells), ("denominator", v.denominator_cells or ()),
                            ("subtracted from denominator", v.denominator_subtract_cells)):
            for c in cells:
                lab = labels.get(c, {}).get("label", "?")
                rows.append({"variable": v.id, "role": kind, "cell": c, "Census label": lab.replace("Estimate!!", "")})
    out = pd.DataFrame(rows)
    out.to_csv(TABLES_DIR / "variable_cell_labels_2024.csv", index=False)
    return out


# ----------------------------------------------------------------------------------------------- report
def build() -> str:
    L: list[str] = []
    a = L.append
    cfg = load_cfg()
    summary = T("partA_summary")
    excl = T("partA_exclusions")
    dec = decision_table(summary)
    parents = dec[dec["sensitivity_of"] == ""]
    n_sets = summary["set"].nunique()
    n_parents = len(parents)
    n_tests = len(summary)
    passed_rows = summary[summary["passed"] == "PASS"]
    has_b = have("partB_importance")
    impw = T("partB_importance_weights") if has_b else pd.DataFrame()
    mcs = T("partB_mc_summary") if have("partB_mc_summary") else pd.DataFrame()

    bm_sentence = ""
    if have("partB_convergent_2024"):
        cv = T("partB_convergent_2024")
        g = cv[(cv.candidate == "H_COST") & (cv.score == "housing_domain")].set_index("benchmark")["spearman"]
        bm_sentence = (f"Against external benchmarks the `housing_cost` score also points the wrong way: Spearman {g['ADI_natrank_popw']:.2f} with ADI "
                       f"(published national rank, higher = more deprived), {g['SVI_overall']:.2f} with SVI overall, {g['SVI_theme1_socioeconomic']:.2f} with the SVI socioeconomic theme and "
                       f"{g['Poverty_only']:.2f} with tract poverty (2020-2024 run). ")
    a("# Checkpoint B2: Housing component variants and composite weighting (Phase 3b)\n")
    a(f"Generated {date.today().isoformat()} by `construct/report_b2.py` from ACS 5-year 2020-2024 (2020 tracts). Governing document: "
      "`docs/addenda/sdoh_phase3b_addendum.md`. No outcome data was downloaded, opened or used. Everything below is a recommendation; "
      "nothing has been adopted, and nothing has been pushed.\n")

    # ---------------- summary
    a("## 0. Summary\n")
    pr = ", ".join(f"`{r.set}` ({r.run} run)" for r in passed_rows.itertuples())
    a(f"1. **Part A.** {n_tests} set-by-run tests ({n_sets} sets: {n_parents} parent sets and {n_sets - n_parents} sensitivity sets, each on the raw and rank runs). "
      f"Only **{pr or 'none'}** passes all six criteria under the owner's rule (pass on the raw run or the rank run). "
      "No conditions-pillar set (Test B) and no SVI-style set (Test C) passes. By the fixed decision logic (A.6) the outcome is therefore "
      "one pillar only: a `housing_cost` domain from `C3_lowincome`, and **no `H_GROUPED` or `H_SVI` candidate exists**. "
      "The A.7 fallback (formative four-variable domain) is **not triggered**, because a set passed.")
    if not passed_rows.empty:
        r = passed_rows.iloc[0]
        a(f"2. **The pass is fragile and, in my reading, not a clean win.** It passes on the rank run only (the raw run fails the loading criterion: "
          f"smallest loading 0.31); the smallest loading on the passing run is **{r.efa_min_loading:.4f}** against the 0.40 threshold; "
          f"{excl[excl['set'] == r['set']].share_lost.iloc[0]:.1%} of tracts are lost to the small-denominator exclusions (flag: threshold 10%); and, most importantly, "
          f"the `housing_cost` score is **negatively** correlated with the income-domain score (Spearman {r.r_equal_weight_z_income:.2f}) and with the Phase 3 four-core "
          "housing score (about -0.36 to -0.38), although every variable is oriented \"higher = worse\". Section 5.1 shows the pattern: in each of the four income groups the cost-burden share is highest in the tracts that are least deprived on income (for renters under $35,000: 0.94 in the least-deprived income quintile versus 0.87 in the most deprived). The data do not say why; a plausible reading, not tested here, is that income-limited households in higher-income tracts face higher local housing prices relative to their incomes. "
          f"{bm_sentence}I recommend treating this as evidence that the set measures **where income-limited households are squeezed by local housing "
          "prices**, which is a legitimate construct but not the same thing as tract-level housing deprivation, and not something that should be summed with "
          "income deprivation without the owner choosing that on purpose.")
    a(f"3. **{n_parents} parent sets, {n_sets} sets and {n_tests} tests were examined.** One pass among that many tests, at a loading 0.0008 above the threshold, is a looser standard "
      "than a single pre-specified set passing. The report counts the tests so this can be weighed.")
    if has_b:
        a("4. **Part B.** Importance-equalized weights were fitted for the Phase 3 reference (`C1_base`) and for `H_COST` (Section 6). For `C1_base` the nominal importance "
          "shares are already close to equal (0.38 / 0.37 / 0.25) and the fitted weights move modestly. For `H_COST` the nominal shares are very unequal "
          "(income 0.21, housing 0.21, transportation 0.58) because the income and housing domains are negatively correlated and partly cancel in the sum, so equalizing "
          "gives transportation a small weight (0.17). That is the weighting rule doing what it is specified to do, but the cancellation is a symptom of the "
          "alignment problem in item 2, not a feature of the weights. The PCA composite for `H_COST` is a contrast between income and housing cost and is not a deprivation index. Monte Carlo (Section 7): the `H_COST` domain on its own has reliability 0.83 but only 8% of tracts keep their quintile in all 500 draws (24% for the four-core score); the `H_COST` composite has reliability 0.84 (nominal) and 0.80 (importance weights), versus 0.91 for `C1_base`.")
    a("5. **Decisions needed** are listed in Section 10.\n")

    # ---------------- scope
    a("## 1. What was done and owner decisions applied\n")
    a("- Addendum saved at `docs/addenda/sdoh_phase3b_addendum.md`. Transportation is unchanged (held at the Phase 3 recommended formative unstratified score); Income is "
      "scored by equal-weight z (Phase 3: interchangeable with PCA).")
    a("- Owner answers (2026-12-11): a set passes if it passes all criteria on the **raw run or the national-rank run** (both reported); each candidate's weights are fitted on its own "
      "complete-case sample while **all cross-candidate comparisons use the common intersection**; ADI is the published (non-standardized) rank only, labelled as such; "
      "`OQ-OPTIONAL-DOMAINS` is treated as decided (social support and food access stay out of the primary spec) and `OQ-HOUSING-STRUCTURE` is superseded by the addendum.")
    a("- Registry: 20 new variables (role `phase3b`) in `config/variables.yaml`, all passing the label assertion for ACS 2024; all prior values and SEs were re-derived and verified identical. "
      "Coded medians in the new median variables get imputed SEs under the OQ-NULLSE rule, flagged.")
    a("- Weighting and Monte Carlo use fixed weights; no weight perturbation, no outcome-based weighting, no four-component variant, no composite-level EFA.\n")

    # ---------------- definitions
    a("## 2. Variable definitions, actual Census labels, and the SVI documentation findings\n")
    a("### 2.1 SVI documentation findings (`OQ-SVI-DEFS`)\n")
    a("- The addendum's SVI-style housing-cost burden uses owner/renter households with cost burden at or above 30% of income **and household income below $75,000** "
      "(SVI 2022 documentation: S2503). The tract counts are reproduced exactly from ACS `B25106` cells (owner 006, 010, 014, 018; renter 028, 032, 036, 040; denominator 001) instead "
      "of the subject table, which keeps the pipeline on detailed-table cells with labels asserted. **This deviates from the addendum's wording and is a decision to confirm.**")
    a("- Reproduction check on ACS 2018-2022 against the SVI 2022 file (`reports/B2_tables/svi_reproduction_2022.csv`): national counts are identical for `HOU_SVI_HBURD` "
      "(32,965,757), `HOU_MUNIT10` (20,079,637), `HOU_MOBILE` (8,130,605) and `HOU_CROWD` (4,225,487); every tract count is equal; tract percentages differ by at most 0.1 percentage point (rounding in the SVI file).")
    a("- `B25074` (rent) and `B25095` (owner) use identical percent breakpoints, so no cell straddles 30%; `HOU_HBURD75_DETAIL` (both tables) reproduces the same numerator.")
    a("- SVI's 10+ unit structure item counts structures with 10 or more units (`B25024_007` to `_009`); its mobile home item is `HOU_MOBILE`. 'No telephone service' and 'no heating fuel' are not SVI 2022 housing items; they are the addendum's additions.\n")
    a("### 2.2 New variables\n")
    reg = load_registry()
    vt = pd.DataFrame([{"id": v.id, "definition": v.description.replace("(Phase 3b)", "").strip(),
                        "numerator cells": ", ".join(v.numerator_cells) if v.numerator_cells else (f"derived: {v.derived_op} of {', '.join(v.derived_from)}" if v.derived_op else ""),
                        "denominator": " + ".join(v.denominator_cells or ()) + (f" minus {' + '.join(v.denominator_subtract_cells)}" if v.denominator_subtract_cells else "")}
                       for v in reg.variables if v.role == "phase3b"])
    a(md(vt))
    a("")
    labs = label_table()
    a("### 2.3 Census labels retrieved for every new cell (ACS 5-year 2024 `variables.json`)\n")
    a("Also in `reports/B2_tables/variable_cell_labels_2024.csv`. All of the label checks passed (any mismatch stops the pipeline).\n")
    for vid, g in labs.groupby("variable", sort=False):
        a(f"**`{vid}`**\n")
        a(md(g[["role", "cell", "Census label"]]))
        a("")

    # ---------------- Part A
    a("## 3. Part A: results for every set\n")
    a("Criteria (addendum A.5, applied to each set as the whole component): (1) k >= 3; (2) parallel analysis retains exactly one factor; (3) every one-factor ML loading positive and >= 0.40; "
      "(4) no boundary (Heywood) solution; (5) Tucker congruence >= 0.95 across the four census regions and urban/rural; (6) |r| < 0.85 with the Income and Transportation domain scores and VIF < 5. "
      "'raw' uses the indicators as measured (z-scored); 'rank' uses national percentile ranks. A set passes if it passes every criterion on either run.\n")
    sets = all_sets(cfg)
    a("### 3.1 Decision table (pass on raw or rank)\n")
    d = dec.copy()
    d["set"] = d["set"].astype(str)
    a(md(d[["test", "set", "sensitivity_of", "raw", "rank", "decision", "basis"]].fillna("")))
    a("")
    a("### 3.2 Per-criterion lines\n")
    for test, label in (("A_cost", "Test A (cost pillar)"), ("B_conditions", "Test B (conditions pillar)"), ("C_svi", "Test C (SVI-style)")):
        a(f"#### {label}\n")
        ss = summary[summary["test"] == test]
        a("Sets: " + "; ".join(f"`{n}` = {', '.join(sets[n]['vars'])}" for n in dict.fromkeys(ss["set"])) + "\n")
        tab = pd.DataFrame({"set": ss["set"], "run": ss["run"], "k": ss["k"], "n_fit": ss["n_fit"], "parallel factors": ss["parallel_factors"],
                            "min ML loading": ss["efa_min_loading"], "min Tucker": ss["min_tucker"], "max |r| income/transport": ss["max_abs_r_income_transport"],
                            "VIF": ss["vif_with_income_transport"], "c1 k": ss["c1_k_ge_3"].map(_pf), "c2 one factor": ss["c2_one_factor"].map(_pf),
                            "c3 loadings >= .40": ss["c3_loadings"].map(_pf), "c4 no boundary": ss["c4_no_boundary"].map(_pf), "c5 Tucker": ss["c5_tucker"].map(_pf),
                            "c6 redundancy": ss["c6_redundancy"].map(_pf), "result": ss["passed"]})
        a(md(tab, 3))
        a("")
        a("Where criteria 3 to 5 fail, the specific variables or groups are:\n")
        for r in ss.itertuples():
            fails = [f"{c}: {getattr(r, c)}" for c in ("c2_one_factor", "c3_loadings", "c4_no_boundary", "c5_tucker") if str(getattr(r, c)).startswith("FAIL")]
            if fails:
                a(f"- `{r.set}` ({r.run}): " + "; ".join(fails))
        a("")
        a(f"Exclusions (tracts with any missing indicator, among the 82,911 composite-eligible tracts):\n")
        ee = excl[excl["test"] == test][["set", "n_complete", "n_lost", "share_lost", "pop_share_lost", "urban_share_lost", "urban_share_base"]].copy()
        ee["flag"] = np.where(ee["share_lost"] > cfg["criteria"]["lost_tracts_flag"], "**> 10%**", "")
        a(md(ee, 3))
        a("")
        if test == "A_cost":
            a("Missing-indicator counts by variable (where the loss comes from): `reports/B2_tables/partA_exclusions.csv`.\n")
    a("![Smallest loading per set](B2_figures/partA_min_loading.png)\n")
    a("### 3.3 Reading Part A\n")
    a("- **Cost sets on all households (C1, C2, C4)** are one-factor but weak: their smallest loadings are 0.18 to 0.32 (raw and rank), always for the renter and no-mortgage-owner variables. "
      "Renter, mortgaged-owner and no-mortgage-owner burden are only weakly related at the tract level, so there is no strong common cost factor across tenure.")
    a("- **C1x/C2x** (adding crowding) fail on Tucker congruence; crowding does not behave like a cost indicator.")
    a("- **Conditions sets (D1 to D4)** do not form one factor: two or three factors, boundary solutions in most, and negative loadings for `HOU_PRE1980` and `HOU_FACIL_SUM`/`HOU_FACIL_MAX` "
      "(consistent with older stock being common outside the most deprived tracts; not tested here). Tucker congruence is below 0.95, and even negative, for several of them.")
    a("- **SVI-style sets (S1 to S3)** have two factors and a negative `HOU_MOBILE` loading (mobile homes are concentrated in rural areas; not tested further); the SVI burden variable includes household income in its definition and is distinct from the conditions items.")
    a("- Sets with exactly three variables (C1, C2, C4, D4) are exactly identified for one factor, so the one-factor model is a rotation of the correlation matrix, not a test; `c2_one_factor` is then trivially passed. "
      "I report the loadings regardless; they are what criterion 3 checks.\n")

    # ---------------- C3 detail
    a("## 4. The one passing set: `C3_lowincome` (rank run)\n")
    a("Variables: cost-burden (30% or more) shares within four disjoint groups: renters with household income under $35,000, renters $35,000 to $74,999, owners under $35,000, "
      "owners $35,000 to $74,999 (the SVI-style numerator split by tenure and income, from `B25074` and `B25095`; groups with no computed burden excluded from both numerator and denominator).\n")
    ld = T("partA_loadings")
    ld = ld[ld["set"] == "C3_lowincome"][["run", "variable", "pca_loading", "efa_ml_loading", "communality", "vif", "kmo_var"]]
    a(md(ld, 3))
    a("")
    cd = T("partA_domain_corr")
    cd = cd[(cd["set"] == "C3_lowincome") & (cd["method"].isin(["equal_weight_z", "pca", "efa"]))]
    a("Correlation of the candidate score with the held-fixed domains and the Phase 3 housing core (`reference_housing`):\n")
    a(md(cd[["run", "method", "domain", "n", "pearson", "spearman"]], 3))
    a("")
    tk = T("partA_tucker")
    tk = tk[tk["set"] == "C3_lowincome"]
    a("Tucker congruence by group:\n")
    a(md(tk[["run", "group_type", "group", "n", "tucker_pca", "tucker_efa_ml"]], 3))
    a("")
    ma = T("partA_method_agreement")
    ma = ma[(ma["set"] == "C3_lowincome") & (ma["metric"] == "method_spearman") & (ma["run"] == "rank")].pivot(index="a", columns="b", values="value")
    a("Method agreement (Spearman between scores from each construction method, rank run):\n")
    a(md(ma, 3, index=True))
    a("")
    a("The full method-agreement tables (Spearman, weighted kappa, quintile change, top-decile overlap) for every set are in `reports/B2_tables/partA_method_agreement.csv`.\n")

    # ---------------- decision logic
    a("## 5. Decision logic (A.6) and concerns with `C3_lowincome`\n")
    a("- Test A has one passing set (`C3_lowincome`; rank run only). Test B has no passing set. Test C has no passing set.")
    a("- A.6.1 (both pillars pass: `H_GROUPED`): **no**. A.6.2 (one pillar: that pillar, renamed): **yes**, `H_COST` = `housing_cost` from `C3_lowincome`. A.6.3 (Test C pass): **no**.")
    a("- The A.7 fallback applies only if no set passes; **not triggered**. (C.1's formative criteria were therefore not applied.)")
    a("- Candidate `H_COST` is built on national percentile ranks of the four indicators with equal weights on their z-scores (EFA/PCA/equal-weight rank agree at Spearman 0.98 to 1.00 on this set). "
      "Recorded in `config/housing_3b_decisions.yaml`.\n")
    a("**Concerns to weigh before adopting `H_COST`:**\n")
    r = passed_rows.iloc[0] if not passed_rows.empty else None
    if r is not None:
        a(f"1. Marginal: weakest ML loading is {r.efa_min_loading:.4f} against 0.40 (`HOU_RENT30P_INC_LT35`); one extra decimal of rounding flips the verdict. The raw run fails (0.31).")
        a(f"2. Measurement noise: mean noise share {summary[(summary['set'] == r['set']) & (summary['run'] == 'raw')].noise_share_mean.iloc[0]:.2f} of observed variance (disattenuation is "
          "unreliable when the ratio exceeds 1; for the renter low-income group it is 1.42). These ratios come from the ACS margins of error and the sample sizes of the income-limited groups.")
    a(f"3. Coverage: {excl[excl['set'] == 'C3_lowincome'].share_lost.iloc[0]:.1%} of tracts ({int(excl[excl['set'] == 'C3_lowincome'].n_lost.iloc[0]):,}) cannot be scored because at least one of the four income-limited groups has no computed burden; "
      f"{excl[excl['set'] == 'C3_lowincome'].pop_share_lost.iloc[0]:.1%} of the population lives in them. This exceeds the 10% flag. The lost tracts are not a random subset: "
      f"{excl[excl['set'] == 'C3_lowincome'].urban_share_lost.iloc[0]:.1%} of them are urban versus {excl[excl['set'] == 'C3_lowincome'].urban_share_base.iloc[0]:.1%} of all composite-eligible tracts.")
    a("4. **Direction.** The score is negatively correlated with income-domain deprivation and with the four-core housing score. See Section 5.1.")
    a(f"5. **Multiplicity.** {n_tests} tests on {n_sets} sets, {n_parents} parents; one passed on one run.\n")

    a("### 5.1 Direction diagnostics (descriptive, no outcomes)\n")
    if have("partB_direction_spearman"):
        ds_ = T("partB_direction_spearman")
        a("Spearman correlation of each indicator with the deprivation variables of other domains (all oriented higher = more deprived):\n")
        a(md(ds_, 2))
        a("")
        by = T("partB_direction_by_income_quintile")
        keep = ["income_domain_quintile"] + [c for c in by.columns if "30P_INC" in c]
        a("Mean of each indicator by income-domain quintile:\n")
        a(md(by[keep], 3))
        a("")
        a("![Cost burden in income groups by income deprivation](B2_figures/partB_hcost_by_income_quintile.png)\n")
    a("![H_COST against income and four-core housing](B2_figures/partB_hcost_alignment.png)\n")

    # ---------------- Part B
    a("## 6. Part B: composites and weighting\n")
    if not has_b:
        a("_Part B tables not found; run `tractwise housing3b-b --acs-year 2024 --mc --convergent`._\n")
        return "\n".join(L)
    a("Composite = Income/Employment (equal-weight z) + Housing (candidate) + Transportation (formative, unstratified, equal-weight z). Each candidate's domains are standardized on its own "
      "complete-case sample (`C1_base`: 82,911 tracts; `H_COST`: 70,938). All comparison tables between candidates use the common intersection (70,938).\n")
    a("### 6.1 Importance before and after equalization\n")
    imp = T("partB_importance")
    a(md(imp, 3))
    a("")
    a("`importance_r2` is the squared Pearson correlation of the domain with the composite; `share` is its fraction of the sum; `eta2_nonparametric` is the correlation ratio from 100 quantile bins. "
      "The two importance measures agree to within about 0.003 for `C1_base`; for `H_COST` they differ by up to about 0.025 (importance) and 0.02 (share), which suggests mild nonlinearity or heavy tails in the cost-burden indicators (not investigated further).\n")
    a("![Importance shares](B2_figures/partB_importance_shares.png)\n")
    a("### 6.2 Fitted weights (fixed at the 2020-2024 reference; three decimals)\n")
    a(md(impw.set_index("candidate").T.reset_index().rename(columns={"index": "quantity"}) if "candidate" in impw else impw, 4))
    a("")
    a("The fitted weights come from SLSQP with several starting points and are checked against a grid search over the simplex (`optimizer_objective` and `grid_best_objective`). "
      "The effect of rounding on the shares is the difference between the 'unrounded' and 'rounded' rows above (largest deviation from 1/3 is shown as `max_deviation_rounded`).\n")
    a("### 6.3 Indicator-level weights\n")
    a("`implied_weight` = within-domain share x domain weight, for the composite as scored from the z-scored indicators; `indicator_importance_r2` is the squared correlation of the indicator with the composite.\n")
    iw = T("partB_indicator_weights")
    a(md(iw, 3))
    a("")
    a("### 6.4 Comparisons\n")
    a("**Between weighting schemes, within each candidate** (own sample):\n")
    cs = T("partB_comparison_schemes")
    a(md(cs[["candidate", "a", "b", "n", "pearson", "spearman", "weighted_kappa", "share_changed_quintile", "share_changed_2plus", "top_decile_overlap"]], 3))
    a("")
    a("Who changes quintile between schemes (share of group, by rurality, region and population tercile):\n")
    a(md(cs[["candidate", "a", "b", "changed_urban", "changed_rural", "changed_pop_small", "changed_pop_medium", "changed_pop_large", "changed_region_Midwest",
             "changed_region_Northeast", "changed_region_South", "changed_region_West"]], 3))
    a("")
    a("**`H_COST` against `C1_base`** (common sample, same metrics):\n")
    cc = T("partB_comparison_candidates")
    a(md(cc, 3))
    a("")
    hd = T("partB_comparison_housing_domain")
    a("**Housing domain alone, `C1_base` vs `H_COST`:**\n")
    a(md(hd, 3))
    a("")
    a("The two housing domains are anti-correlated (Spearman about -0.38) and the top-decile overlap is about 0.03 (chance would be 0.10). Replacing the four-core housing score by "
      "`housing_cost` therefore reshuffles the composite substantially (about two thirds of common tracts change quintile under W_nominal).\n")
    dc = T("partB_domain_corr")
    a("Domain-score correlations on the composite sample:\n")
    a(md(dc, 3))
    a("")
    a("**W_pca.** For `H_COST` the first principal component of the three domain scores is a contrast between income and housing cost with transportation near zero (loadings about +0.71, -0.71, -0.01), "
      "so `W_pca` is not a deprivation composite there (Pearson 0.01 with `W_nominal`). For `C1_base` PC1 loads on all three in the same direction (0.66, 0.65, 0.38).\n")

    # ---------------- MC
    a("## 7. Monte Carlo (500 draws, seed 20261208, fixed weights)\n")
    if mcs.empty:
        a("_Monte Carlo tables not found._\n")
    else:
        keep = ["candidate", "scheme", "n_composite", "reliability_composite", "composite_quintile_stable_share", "composite_median_se", "top_decile_stable_ge80",
                "top_decile_borderline_20_80", "top_decile_unlikely_lt20"]
        keep += [c for c in mcs.columns if c.startswith("reliability_") and c not in ("reliability_composite", "reliability_composite_without_imputed")]
        a(md(mcs[[c for c in keep if c in mcs.columns]], 3))
        a("")
        a("Quintile-classification stability and imputed-SE tracts:\n")
        keep2 = ["candidate", "scheme", "n_any_imputed_se_in_composite", "reliability_composite", "reliability_composite_without_imputed",
                 "quintile_stable_share_imputed_tracts", "quintile_stable_share_other_tracts"]
        keep2 += [c for c in mcs.columns if c.startswith("quintile_stable_share_") and c not in keep2 and "imputed" not in c and "other" not in c]
        a(md(mcs[[c for c in keep2 if c in mcs.columns]], 3))
        a("")
        a("Each candidate's housing domain on its own appears as `reliability_housing` and `quintile_stable_share_housing` above; the per-group reliability (rural/urban, region, population tercile) is in `reports/B2_tables/partB_mc_reliability.csv`.\n")

    # ---------------- convergent
    a("## 8. Convergent validity (benchmarks only)\n")
    for yr, lab in ((2022, "ACS 2018-2022 vintage-matched run (SVI 2022 and SDI 2022); weights are refitted on the 2022 sample for this comparison, "
                           "the owner-specified fixed-weight rule applies to the 2020-2024 reference"),
                    (2024, "ACS 2020-2024 run (with ADI: the published national rank, population-weighted to tracts, not standardized)")):
        if not have(f"partB_convergent_{yr}"):
            a(f"_{yr} convergent tables not found._\n")
            continue
        cv = T(f"partB_convergent_{yr}")
        a(f"### {yr}: {lab}\n")
        pv = cv[cv["score"].isin(["housing_domain", "composite_W_nominal", "composite_W_importance"])].pivot_table(index=["candidate", "score"], columns="benchmark", values="spearman")
        a(md(pv.reset_index(), 2))
        a("")
        if yr == 2024:
            a("Note: per the ADI documentation, ADI includes median home value, median rent and median mortgage payment (lower = more deprived), so a negative correlation between a "
              "housing-cost indicator and ADI is partly built into ADI. It supports the local-price-level reading above; it is not independent evidence about deprivation.\n")
        a(f"Full table (all scores, all benchmarks): `reports/B2_tables/partB_convergent_{yr}.csv`. `SVI_item_EP_*` columns are the SVI housing items the candidates reproduce or relate to.\n")

    # ---------------- limitations
    a("## 9. Limitations\n")
    a("- **The SVI form of cost burden mixes household income into the measure** (burdened and income under $75,000). A score built from it partly encodes income and is not a pure housing measure; "
      "`C3_lowincome` makes that explicit by splitting by income group, and its sign pattern against the income domain (Section 5.1) is the consequence.")
    a("- **10+ unit structures are an ambiguous deprivation marker:** they indicate density and rental stock, which are not deprivation by themselves (and are common in affluent urban cores). Only the SVI-style Test C uses `HOU_MUNIT10`.")
    a("- **`HOU_FACIL_SUM` is an upper bound** (min(1, plumbing + kitchen) double-counts units lacking both; the lower bound `HOU_FACIL_MAX` is the sensitivity). Neither enters a passing set.")
    a("- **Exclusions in the income-limited groups:** 14.4% of tracts (13.8% of the population) have an income group with no computed burden; those tracts are not scored by `H_COST`. "
      "Alternatively they could be handled by shrinkage or by a different construct; none was applied.")
    a("- **Fixed fitted weights depend on the reference-year sample** (2020-2024, own complete-case sample, rounded to three decimals). Refits for later vintages are a refresh-policy question (spec Section 11). "
      "The 2022-vintage convergent run uses refitted weights, so its composites are not the 2020-2024 fixed-weight composites.")
    a("- **The reason for the negative alignment of `H_COST` with income deprivation** (Section 5.1) was not investigated beyond the descriptive pattern by income quintile; no explanation is tested.")
    a("- **Censored medians:** `C4_median` uses `B25071`/`B25092` medians that are coded at 9.0 (bottom) and 51.0 (top); 30,525 no-mortgage tracts sit at the bottom code. Imputed SEs follow the OQ-NULLSE rule.")
    a("- **Importance is a correlational measure.** The squared Pearson correlation (with the nonparametric check) equals the first-order correlation ratio only for roughly linear composites; shares of domains that are correlated with each other do not sum meaningfully to variance explained.")
    a("- **Approximation SEs** (Census formulas, OQ-VRE) are conservative for rare numerators; the cost-burden groups are small, so Monte Carlo noise may be somewhat overstated for them.")
    a("- Multiplicity: the pass is one of 28 tests (Section 5).\n")

    # ---------------- decisions
    a("## 10. Decisions needed from the owner\n")
    a("1. **Adopt, hold, or reject `H_COST`** as the Housing candidate. Options: (A) adopt `housing_cost` as the Housing domain, renaming accordingly (it is a different construct from the original Housing domain; "
      "its score runs against income deprivation); (B) keep the Phase 3 four-core formative housing (`C1_base`) as the primary and treat `H_COST` as a secondary specification; "
      "(C) invoke the A.7 fallback despite a nominal pass, on the grounds that the pass is marginal and the alignment is wrong; (D) iterate on further definitions. "
      "My recommendation is B or C: the addendum's decision logic mechanically selects `H_COST`, but I do not think the construct supports it as the primary housing-deprivation component.")
    a("2. If `H_COST` continues: confirm the `B25106` route for the SVI burden cells (deviation from the addendum's S2503 wording).")
    a("3. Importance-equalized weights: confirm whether `W_importance` is wanted for the production composite or only as a diagnostic, given that for `H_COST` equalization is driven by the income/housing cancellation.")
    a("4. Pass-basis rule: record that the 'either raw or rank' rule produced a pass with a margin of 0.0008 and a failing raw run; confirm whether a minimum margin or a rule that both runs must pass should apply to the final decision.")
    a("5. Transportation remains as-is and is the next component to revisit.\n")
    a("## 11. Reproduce\n")
    a("```\ntractwise verify-labels --acs-year 2024\ntractwise fetch --acs-year 2024 && tractwise derive --acs-year 2024 && tractwise uncertainty --acs-year 2024\n"
      "tractwise housing3b-a --acs-year 2024            # Part A\ntractwise housing3b-svi                         # SVI reproduction (ACS 2022)\n"
      "tractwise housing3b-b --acs-year 2024 --mc --convergent   # Part B, Monte Carlo, convergent validity\ntractwise housing3b-report\n```\n")
    return "\n".join(L)


def write() -> str:
    figures()
    text = build()
    REPORT.write_text(text, encoding="utf-8")
    return str(REPORT)
