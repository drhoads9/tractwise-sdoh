"""Generate reports/B_construction.md (Checkpoint B) from the Phase 3 tables.

Hand edits to the report are lost on regeneration: edit this generator instead (lesson from Report A).
"""

from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd

from tractwise.construct.run_domains import OUT_DIR, TABLES_DIR
from tractwise.paths import ROOT

REPORT = ROOT / "reports" / "B_construction.md"
INT_COLS = {"parallel factors", "parallel_factors", "k", "n", "n_2019", "n_2024", "n_complete", "k_domains"}


def T(name: str, **kw) -> pd.DataFrame:
    return pd.read_csv(TABLES_DIR / f"{name}.csv", **kw)


def md(df: pd.DataFrame, digits: int = 2, index: bool = False) -> str:
    d = df.copy()
    if index:
        d = d.reset_index()
    cols = list(d.columns)
    out = ["| " + " | ".join(str(c).replace("|", "/") for c in cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in d.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if v is pd.NA:
                cells.append("")
            elif isinstance(v, (float, np.floating)):
                cells.append("" if np.isnan(v) else (f"{int(v)}" if c in INT_COLS else f"{v:.{digits}f}"))
            elif isinstance(v, (bool, np.bool_)):
                cells.append("yes" if v else "no")
            else:
                cells.append(str(v).replace("|", "/"))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def _cell(dom: str, cell: str, table: str) -> pd.DataFrame:
    return pd.read_csv(OUT_DIR / "cells" / f"{dom}__{cell.replace('+', '_plus_').replace('|', '_')}" / f"{table}.csv", index_col=0)


def _fmt_load(dom: str, cell: str, col: str) -> str:
    t = _cell(dom, cell, "loadings")
    return "; ".join(f"{i.split('_', 1)[1]} {v:.2f}" for i, v in t[col].items())


def build() -> str:
    s = T("domain_cells_summary")
    s = s[~s["rank_transformed"]].copy()
    core = s[s["cell"] == "core"].set_index("domain")
    gate = T("gate_decisions")
    comp = T("composite_diagnostics")
    cross = T("composite_base_method_cross")
    cfgv = T("composite_config_vs_base")
    tvs = T("transport_vs_unstratified")
    agree = T("transport_strata_agreement", index_col=0)
    scount = T("transport_strata_counts")
    coh = T("transport_stratum_coherence")
    stab = T("stability_subgroups")
    v19 = T("stability_vintage_structural_replication_2019_vs_2024")
    v22 = T("stability_vintage_refresh_overlapping_2022_vs_2024")
    conv22, conv24 = T("convergent_2022"), T("convergent_2024")
    bcorr = T("benchmark_corr_2022", index_col=0)
    ch = T("method_changers")
    mc = json.loads((TABLES_DIR / "mc_summary.json").read_text())
    mc_ew = next(x for x in mc if x["spec"] == "equal_weight")
    mc_pca = next(x for x in mc if x["spec"] == "pca")
    mcrel = T("mc_reliability_equal_weight")

    L: list[str] = []
    a = L.append
    a("# Checkpoint B: construction experiments (Phase 3)\n")
    a(f"*Generated {date.today().isoformat()} by `tractwise construct-*` stages and `src/tractwise/construct/report_b.py`. "
      "No outcome data were downloaded, opened or used. Tables are in `reports/B_tables/`, figures in `reports/B_figures/`; "
      "per-cell detail (loadings, matrices, scores) is under `data/processed/phase3/` (local, gitignored). ACS 5-year 2020-2024, "
      "84,401 tracts; composite-eligible tracts 82,911.*\n")

    # ---------------------------------------------------------------- 0
    a("## 0. Summary and what the owner needs to decide\n")
    inc, hou, trn, sup, food = (core.loc[d] for d in ("income_employment", "housing", "transportation", "social_support", "food_access"))
    a("**Headline.** Only the Income/Employment domain behaves like a reflective (factor-analytic) construct. "
      f"Its three core variables form one factor (PC1 {inc.pc1_share:.0%}, parallel analysis retains {int(inc.parallel_factors)}, KMO {inc.kmo:.2f}, loadings stable across "
      "regions, urban/rural and vintages). Equal-weight and PCA give nearly the same ranking; one-factor EFA differs because it "
      "puts almost all weight on poverty (a boundary solution). The Housing and Transportation core sets do **not** form single "
      "factors, and the three-domain composite is only weakly coherent. Under the pre-stated criteria (spec 7.5) this points to "
      "**equal-weight formative indices** as the primary construction, with the factor-based versions as pre-registered secondary "
      "specifications. That is a more modest outcome than the project's framing of PCA/EFA-based domains, and the report says so plainly.\n")
    a("**Recommended primary specification** (not adopted until you approve it):\n")
    a("- Domains: Income/Employment (`INC_UNEMP`, `INC_MEDHHI_INV`, `INC_POV`), Housing (`HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_CROWD`; formative), "
      "Transportation (`TRN_LONG45`, `TRN_LONG60`, `TRN_NOVEH`; formative, unstratified).")
    a("- Each domain score = mean of national z-scores of the oriented variables (complete-case within domain), then re-standardized; "
      "composite = mean of the three domain z-scores. All weights and standardization constants are fixed after estimation.")
    a(f"- Monte Carlo (500 draws): composite reliability {mc_ew['reliability_composite']:.2f}; but only {mc_ew['composite_quintile_stable_share']:.0%} of tracts keep the same quintile in >= 80% of draws "
      f"(same share for the PCA variant: {mc_pca['composite_quintile_stable_share']:.0%}).\n")
    a("**Decisions needed (all recorded in `docs/open_questions.md`, \"Phase 3 construction decisions\"):**\n")
    a("1. `OQ-HOUSING-STRUCTURE`: formative housing domain (recommended) vs split vs plumbing/kitchen only.")
    a("2. `OQ-TRANSPORT-STRUCTURE`: unstratified formative transportation (recommended) vs S2 stratification vs split; the primary "
      "stratification definition must be chosen before Checkpoint C (it also resolves `OQ-RUCA-INTENT`, `OQ-TRANSIT-THRESHOLD`).")
    a("3. `OQ-STANDARDIZATION`: national z-scores (recommended) vs percentile ranks as the primary standardization.")
    a("4. `OQ-OPTIONAL-DOMAINS`: keep social support and food access out of the primary specification (recommended); candidate variables `INC_LTHS`/`INC_UNINS` pass the gate and enter as secondary specs.")
    a("5. `OQ-ADI-FILE` (done, file received) and `OQ-ADI-STD`: do you want a replicated *standardized* ADI as an additional benchmark, or only the published rank (Section 9)?\n")

    # ---------------------------------------------------------------- 1
    a("## 1. What was run\n")
    a("| Stage (CLI) | Content |\n|---|---|")
    a(f"| `construct-domains` | {len(s)} variable sets over five domains, each run on raw values and on national percentile ranks (OQ-ZEROINFLATE); PCA, one-factor ML EFA, principal-axis and Bartlett sensitivities, equal-weight z and rank; KMO, parallel analysis, loadings/communalities, VIF, two-factor oblimin/Schmid-Leiman (when identified), noise-disattenuated structure |")
    a("| `construct-transport` | Stratification options S1 (RUCA cutoffs 1-2, 1-3, 1-4, 1-6, 3-way), S2 (3/5/10%), S3 (descriptive), S4 (continuous, caps 5/10/20%), stratum handling (a)(b)(c), two variable sets |")
    a("| `construct-composite` | 10 composite configurations x 4 domain methods x 4 composite methods |")
    a("| `construct-stability` | Tucker congruence across regions and urban/rural (against the complement), structural replication vs ACS 2015-2019, refresh stability vs ACS 2018-2022 (overlapping) |")
    a("| `construct-gate` | Justification gate for optional domains and candidates |")
    a("| `construct-convergent` | Spearman correlations with SVI 2022 (overall, themes, ex-minority), SDI 2022, poverty alone; vintage-matched ACS 2018-2022 run and the 2020-2024 run |")
    a("| `construct-mc` | Monte Carlo reliability and classification stability for equal-weight and PCA specifications |")
    a("\nImplementation notes. EFA is implemented directly (`factor_analyzer` does not work with the pinned scikit-learn): maximum likelihood "
      "via Joreskog's concentrated likelihood (checked against scikit-learn `FactorAnalysis` on simulated data), uniqueness bounded below at 0.005; "
      "a variable at the bound is reported as a Heywood (boundary) case. **EFA extraction used: maximum likelihood; scores: regression (Thomson); "
      "no rotation.** Principal-axis extraction and Bartlett scores are reported as sensitivities. Fit sample = tracts complete on the variable set; "
      "standardization is national over that sample. With three indicators a one-factor model is exactly identified, so the "
      "loadings are functions of the three correlations alone and the fit cannot be tested. Exploratory two-factor fits need >= 5 indicators to be identified.\n")

    # ---------------------------------------------------------------- 2
    a("## 2. Domain coherence diagnostics (core variable sets)\n")
    t = core.reset_index()[["domain", "p", "n_fit", "pc1_share", "kmo", "parallel_factors", "efa_min_loading", "efa_heywood",
                            "efa_negative_loading", "noise_share_mean", "pc1_share_disattenuated"]]
    t.columns = ["domain", "k", "n", "PC1 share", "KMO", "parallel factors", "min EFA loading", "boundary (Heywood)", "negative loading",
                 "mean error share", "PC1 share after removing error"]
    a(md(t, 2) + "\n")
    a("(\"negative loading\" for housing is `HOU_CROWD` at -0.001, i.e. zero; the flag is mechanical.)\n")
    a("![core correlations](B_figures/fig1_core_correlations.png)\n\n![core loadings](B_figures/fig2_core_loadings.png)\n")
    for dom in ("income_employment", "housing", "transportation", "social_support", "food_access"):
        ld = _cell(dom, "core", "loadings")
        a(f"- **{dom}**: PCA loadings {_fmt_load(dom, 'core', 'pca_loading')}" +
          (f"; ML-EFA loadings {_fmt_load(dom, 'core', 'efa_ml_loading')}." if "efa_ml_loading" in ld else "; EFA skipped (k = 2 < 3, logged)."))
    a("\n**Reading.**\n")
    a("- *Income/Employment* is coherent. EFA gives `INC_POV` a loading of ~1.0 (uniqueness at the bound), so the EFA score is close to poverty "
      "plus a little of the other two; PCA is balanced and nearly identical to equal weights (Spearman 0.998). `INC_UNEMP` has the largest "
      "sampling-error share (43% of its between-tract variance).")
    a("- *Housing* fails coherence: `HOU_CROWD` is uncorrelated with the other three (Pearson |r| <= 0.05) and the factor reduces to plumbing and kitchen "
      "facilities (r = 0.77 between them); `HOU_MOBILE` loads 0.24; parallel analysis retains 2 factors; PC1 explains 46%. The 2015-2019 and 2018-2022 vintages "
      "show the same structure (Section 8), so this is not noise: it is a property of the variables. The earlier finding that vacancy conflicts with "
      "overcrowding is confirmed (r = -0.07).")
    a("- *Transportation* fails coherence: loadings 0.40/0.85/0.21 and `TRN_NOVEH` is nearly independent of the commute variables (r 0.09-0.18). "
      "The set decomposes into vehicle access (`TRN_NOVEH`, `TRN_VEH_PER_WORKER`; r = 0.85, PC1 93%) and commute burden (`TRN_LONG45/60`, `TRN_MEANTT`).")
    a("- *Social support* (exploratory): `SUP_LEP` loads negatively (-0.15), `SUP_LIVALONE` and `SUP_ELDALONE` are close to one variable (r = 0.71); the domain "
      "is essentially an older-adults-living-alone factor. *Food access* has two indicators (r = 0.72), so no factor model applies.")
    a("- Pearson and Spearman agree on the structure; Spearman is markedly higher for poverty/income (0.77 vs 0.63) and lower for plumbing/kitchen (0.65 vs 0.77) "
      "(`OQ-ZEROINFLATE`). On percentile ranks (`|rank` rows in `domain_cells_summary.csv`) parallel analysis retains one housing factor, but `HOU_CROWD` still loads ~0.03, so the housing core remains incoherent; the transportation core on ranks has a negative `TRN_NOVEH` loading (-0.06).\n")

    # ---------------------------------------------------------------- 3
    a("## 3. Candidates, optional domains and the justification gate (spec 2.3)\n")
    g = gate[["item", "type", "efa_loading", "max_abs_r_with_core", "vif", "min_tucker", "gate"]].copy()
    g.columns = ["item", "type", "EFA loading", "max abs r with core/other domains", "VIF", "min Tucker (regions, urban/rural)", "gate"]
    a(md(g, 2) + "\n")
    a("Criteria: rationale (registry description) + loading >= 0.4 and positive + no boundary solution or extra parallel factor + core domain itself coherent + "
      "|r| < 0.85 and VIF < 5 + Tucker >= 0.95 across regions and urban/rural. Only `INC_LTHS` and `INC_UNINS` pass. Adding either changes "
      "the income-domain quintile for ~25-28% of tracts relative to the core score (equal-weight), so they are not interchangeable with the core; they are "
      "pre-registered as secondary specifications, not folded into the primary one (spec 7.5 criterion 2: simpler construction wins ties).\n")
    a("**Income variants (`OQ-TOPCODE`).** Replacing `INC_MEDHHI_INV` by log income or income rank changes the income-domain score very little: Spearman with the core score 0.998 (log) "
      "and 0.994 (rank); 5% and 10% of tracts change quintile. Log income raises PC1 from 64% to 69%. The top-coding issue therefore does not drive the construction; "
      "the raw variable can stay primary with log/rank as sensitivities.\n")
    a("**Vehicles per worker (`OQ-VEHWORKER`).** Lower-bound and upper-bound versions agree closely (Spearman 0.89 at tract level; 14% of tracts change quintile in the transport "
      "score if one replaces the other). `TRN_VEH_PER_WORKER` is nearly redundant with `TRN_NOVEH` (r = 0.85) and fails the redundancy gate; recommend dropping it from the primary set.\n")
    a("**Zero-inflation (`OQ-ZEROINFLATE`).** Rank-based construction changes housing most: equal-weight rank vs equal-weight z Spearman 0.92 (housing), 0.94 (transport), 0.985 (income).\n")

    # ---------------------------------------------------------------- 4
    a("## 4. Housing split and transportation stratification\n")
    a("**Housing quality/cost split.** `quality_structure` (`HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_PRE1980`): loadings "
      f"{_fmt_load('housing', 'quality_structure', 'efa_ml_loading')} (plumbing at the boundary; PRE1980 is negatively correlated with `HOU_MOBILE`); parallel analysis retains 2 factors. "
      f"`cost_crowding` (`HOU_CROWD`, `HOU_RENT50`, `HOU_OWN50`): loadings {_fmt_load('housing', 'cost_crowding', 'efa_ml_loading')}, PC1 43%. "
      "Neither subdomain is a convincing factor; the split helps only in the sense of separating plumbing/kitchen from the rest. The cost/crowding EFA loadings are not stable "
      "across urban/rural (Tucker 0.79).\n")
    a("**Transportation strata.** Counts and agreement between definitions (share classified identically):\n")
    a(md(scount.fillna(0), 0) + "\n")
    a("![transit threshold and strata agreement](B_figures/fig4_transit_threshold_and_strata_agreement.png)\n")
    a("- `TRN_TRANSIT` has no natural break: median 0.1%, 75th percentile 2.4%, 90th 8.8%, 99th 49.8%. Thresholds of 3%, 5% and 10% classify 22%, 15% and 9% of tracts as transit-viable. "
      "A mixture model was not fitted because the distribution is a spike near zero with a long continuous tail, so any mixture split would be an artifact of the component family; the threshold is therefore a judgment, not an estimate.")
    a("- RUCA urban (S1) and transit-viable (S2) disagree strongly: they classify the same stratum for only 28-41% of tracts. RUCA 1-3 is therefore a poor proxy for transit adequacy (`OQ-RUCA-INTENT`).")
    a("- S3 (`TRN_ZV_ALT`) is not classifiable for 19,536 tracts; run descriptively only (owner decision `OQ-S3`).\n")
    a("**Effect of stratification on the transportation score** (versus the unstratified score with the same method on `TRN_LONG45`, `TRN_LONG60`, `TRN_NOVEH`); "
      "equal-weight, variable set `core+candidates`, handling (b):\n")
    _p = tvs.pivot_table(index=["definition", "varset", "method"], columns="handling", values="spearman").dropna(subset=["a", "b", "c"])
    hd = pd.concat([(_p.a - _p.b).abs(), (_p.a - _p.c).abs(), (_p.b - _p.c).abs()])
    sub = tvs[(tvs.method == "equal_weight_z") & (tvs.varset.isin(["core+candidates", "continuous"])) & (tvs.handling.isin(["b", "-"]))]
    sub = sub[["definition", "n", "spearman", "weighted_kappa", "share_changed_quintile", "share_changed_by_2plus"]]
    a(md(sub, 3) + "\n")
    a("Full grid (all cutoffs, handlings (a)(b)(c), variable sets, methods): `transport_vs_unstratified.csv`. Across the grid, stratification changes the transportation quintile of "
      f"{tvs.share_changed_quintile.min():.0%}-{tvs.share_changed_quintile.max():.0%} of tracts; the three handlings differ from one another by a median of {hd.median():.3f} Spearman points "
      f"(up to {hd.max():.2f}, mostly where weights are estimated, i.e. PCA/EFA), so the handling choice matters less than whether to stratify and how. Handling (a) keeps between-stratum level differences; (b) and (c) remove them by construction, "
      "and scores from separate stratum solutions are not on a guaranteed common metric.\n")
    a("**Does the data support stratifying?** The stated reason is that `TRN_NOVEH` may mean different things where transit is adequate. Tested without outcomes: "
      "(i) within each stratum, `TRN_NOVEH` is associated with poverty to a similar degree (Spearman 0.41-0.52 in every stratum of S1 and S2), i.e. it behaves as a deprivation marker "
      "in both; (ii) the car-dependent stratum's own variable set is incoherent (`TRN_LONG60` loads -0.07 to -0.12 with `TRN_NOVEH`/`TRN_VEH_PER_WORKER`); (iii) in the transit-viable "
      "stratum `TRN_MEANTT` is a boundary case (redundant with the long-commute variables). This is evidence against, not proof against: only outcome data could show whether the *effects* differ.\n")
    cs = coh[coh.definition.isin(["S1_ruca_1-3", "S2_transit_5pct", "S2_transit_10pct"])][
        ["definition", "stratum", "n_complete", "pc1_share", "efa_loadings", "spearman_TRN_NOVEH_vs_INC_POV", "spearman_TRN_LONG45_vs_INC_POV"]]
    a(md(cs, 2) + "\n")

    # ---------------------------------------------------------------- 5
    a("## 5. Composite grid\n")
    cd = comp[comp.domain_method == "equal_weight_z"][["composite", "n", "k_domains", "kmo", "parallel_factors", "pc1_share", "vif_max", "efa_loadings"]]
    a("Domain-score coherence by configuration (equal-weight domain scores):\n")
    a(md(cd, 2) + "\n")
    a("- The base composite (`C1_base`) is weakly coherent: income-housing r = 0.43, income-transport 0.16, housing-transport 0.14; KMO 0.54. Transportation loads only 0.03-0.22 on the "
      "single factor (equal-weight, PCA and EFA domain scores). With three domains the EFA is exactly identified and unstable (boundary solutions in several configurations), so **composite-level EFA is not recommended** "
      "even though the spec lists it.")
    a("- Social support correlates 0.67 and food access 0.50 with income; they raise convergent validity with SVI/SDI (Section 9) mostly because they are poverty-related.\n")
    a("Method crossing within the base composite (reference: equal-weight domains, equal-weight composite):\n")
    a(md(cross[["domain_method", "composite_method", "spearman", "weighted_kappa", "share_changed_quintile", "top_decile_overlap"]], 3) + "\n")
    a("![method agreement](B_figures/fig3_method_agreement.png)\n")
    a("Alternative composite configurations against the base, same method for domains and composite:\n")
    a(md(cfgv[cfgv.method == "equal_weight_z"][["composite", "n", "spearman", "weighted_kappa", "share_changed_quintile", "top_decile_overlap"]], 3) + "\n")

    # ---------------------------------------------------------------- 6
    a("## 6. Method comparison\n")
    rows = []
    for dom in ("income_employment", "housing", "transportation", "social_support", "food_access"):
        sp = _cell(dom, "core", "method_spearman")
        kp = _cell(dom, "core", "method_weighted_kappa")
        ch_ = _cell(dom, "core", "method_share_changed_quintile")
        for m in sp.columns:
            if m == "equal_weight_z":
                continue
            rows.append({"domain": dom, "method vs equal_weight_z": m, "Spearman": sp.loc["equal_weight_z", m],
                         "weighted kappa": kp.loc["equal_weight_z", m], "share changing quintile": ch_.loc["equal_weight_z", m]})
    a(md(pd.DataFrame(rows), 3) + "\n")
    a("- **Practical conclusion.** Income: PCA and equal weights are interchangeable (kappa 0.96); EFA differs (kappa 0.72) because it is close to poverty alone. For housing and support, "
      "methods disagree materially (weighted kappa 0.54-0.69 for PCA and EFA vs equal weight); in transportation PCA is close (0.92) but EFA is not (0.63). Where the factor model fits poorly the disagreement is the evidence of misfit, not a reason to prefer one method. "
      "At the composite level, PCA and equal weights agree (Spearman 0.98; 18% of tracts change quintile, 0.1% by two or more), rank-based and EFA composites diverge more.")
    a("- **Bartlett vs regression scores:** identical quintile classification in the income, housing and transportation EFA cells (0% change). Extraction method matters more: "
      "principal-axis vs ML changes the housing-domain quintile for 44% of tracts (the ML solution sits on a boundary).")
    a("- **Who changes quintile** (base composite, PCA vs equal weights; full table `method_changers.csv`): changers are concentrated in the middle quintiles (44-48% in Q2-Q4 vs 20% in Q1/Q5) "
      "and are similar across urban/rural (35% vs 34%), population terciles (34-36%), with some regional spread (Northeast 39%, South 32%).\n")

    # ---------------------------------------------------------------- 7
    a("## 7. Noise effect (point estimates vs error-corrected structure)\n")
    a("Mean sampling-error variance (Phase 2 SEs, truncated to each variable's valid range, because approximation SEs of rare proportions can exceed the possible range) as a share of between-tract variance is "
      f"0.1-0.45 for the core variables (exceptions: `TRN_MEANTT` 0.81 and `SUP_ELDALONE` 1.8, a ratio with unbounded range; domain means {inc.noise_share_mean:.2f} income, {hou.noise_share_mean:.2f} housing, {trn.noise_share_mean:.2f} transportation). "
      f"Removing it raises PC1 shares (income {inc.pc1_share:.2f} to {inc.pc1_share_disattenuated:.2f}, housing {hou.pc1_share:.2f} to {hou.pc1_share_disattenuated:.2f}, "
      f"transportation {trn.pc1_share:.2f} to {trn.pc1_share_disattenuated:.2f}) but **does not change the conclusions**: after correction, income still has 1 factor, "
      "in housing the corrected correlation of `HOU_PLUMB` with `HOU_KITCH` is ~1.00 (the two are one variable once noise is removed) while `HOU_CROWD` stays uncorrelated with everything (|r| <= 0.07), and the transportation split persists (`TRN_NOVEH` corrected r 0.11-0.22 with the commute variables). Weak first factors in housing and transportation are therefore not explained by measurement noise. "
      "Caveat: the correction assumes independent errors and uses the approximation SEs (`OQ-VRE`); it is a diagnostic, not an estimate.\n")

    # ---------------------------------------------------------------- 8
    a("## 8. Stability\n")
    a("**Across regions and urban/rural** (Tucker congruence of subgroup loadings against all other tracts; minimum over the groups). Only cells with k >= 3:\n")
    st = stab.groupby(["domain", "cell"])[["tucker_pca", "tucker_efa_ml"]].min().reset_index()
    a(md(st[st.cell.isin(["core", "core+all_candidates", "quality_structure", "cost_crowding", "vehicle_access", "commute_burden", "variants"])], 3) + "\n")
    tc = stab[(stab.domain == "transportation") & (stab.cell == "core")]
    cb = stab[(stab.domain == "transportation") & (stab.cell == "commute_burden")]
    a("Income and social support are stable (>= 0.96). Housing core is stable (>= 0.97), the candidate-extended and quality/structure sets less so (PCA 0.91-0.94), and the cost/crowding EFA is not (0.77). **Transportation core is not stable** "
      f"(Tucker {min(tc.tucker_pca.min(), tc.tucker_efa_ml.min()):.2f}-{max(tc.tucker_pca[tc.tucker_pca < 0.9].max(), tc.tucker_efa_ml[tc.tucker_efa_ml < 0.9].max()):.2f} in the Northeast, South, West and across urban/rural); "
      f"commute burden alone is (>= {min(cb.tucker_pca.min(), cb.tucker_efa_ml.min()):.3f}).\n")
    a("**Structural replication, non-overlapping windows (ACS 2015-2019 vs 2020-2024; loadings compared across the 2010/2020 boundary without crosswalk, as the spec allows):**\n")
    a(md(v19[["domain", "cell", "n_2019", "n_2024", "max_abs_corr_diff", "tucker_pca", "tucker_efa_ml"]], 3) + "\n")
    a(f"Minimum Tucker {min(v19.tucker_pca.min(), v19.tucker_efa_ml.min()):.3f}: the loading structure replicates in every cell (including the incoherent ones: the weak housing and transportation structures are reproduced, so weakness is structural). "
      "Tucker congruence is insensitive to uniform loading changes and is dominated by the largest loadings; the correlation matrices differ by up to "
      f"{v19.max_abs_corr_diff.max():.2f} in one entry (income domain), so structure is similar but not identical. `TRN_ZV_ALT_POOLED` was dropped from the 2019/2022 runs (its labels differ; it is a context variant only).\n")
    a("**Refresh stability (overlapping windows 2018-2022 vs 2020-2024, descriptive only; not evidence of replication):** Tucker >= "
      f"{min(v22.tucker_pca.min(), v22.tucker_efa_ml.min()):.3f} in all cells and maximum correlation-matrix difference {v22.max_abs_corr_diff.max():.3f}; shared survey years make this mechanical.\n")

    # ---------------------------------------------------------------- 9
    a("## 9. Convergent validity (benchmarks only; no outcomes)\n")
    a("SVI 2022 and SDI 2022 are ACS 2018-2022 products on 2020 tracts. The like-for-like comparison is therefore the ACS 2018-2022 run of our pipeline (3 of 5 survey years overlap with 2020-2024; "
      "the 2020-2024 numbers are in `convergent_2024.csv` and are 0.02-0.04 lower). SVI without the minority theme is rebuilt as the percentile rank of `SPL_THEME1 + 2 + 4` (approximation of the published method, to be checked). "
      "Spearman correlations, equal-weight construction:\n")
    cp = conv22[(conv22.kind == "composite") & (conv22.method == "equal_weight_z")].pivot(index="score", columns="benchmark", values="spearman")
    cp = cp[["SVI_overall", "SVI_ex_minority", "SDI", "Poverty_only", "SVI_theme1_socioeconomic", "SVI_theme2_household", "SVI_theme3_minority", "SVI_theme4_housing_transport"]]
    a(md(cp, 2, index=True) + "\n")
    dp = conv22[(conv22.kind == "domain") & (conv22.method == "equal_weight_z")].pivot(index="score", columns="benchmark", values="spearman")
    a("Domain scores (equal weight):\n")
    a(md(dp[["SVI_overall", "SDI", "Poverty_only", "SVI_theme4_housing_transport"]], 2, index=True) + "\n")
    bc = bcorr.loc[["SVI_overall", "SDI", "Poverty_only"], ["SVI_overall", "SDI", "Poverty_only"]]
    a("Benchmark-benchmark reference: " + "; ".join(f"{i} vs {j} {bc.loc[i, j]:.2f}" for i, j in (("SVI_overall", "SDI"), ("SVI_overall", "Poverty_only"), ("SDI", "Poverty_only"))) + ".\n")
    a("![convergent validity](B_figures/fig5_convergent_validity.png)\n")
    c1 = cp.loc["C1_base"]
    c9 = cp.loc["C9_plus_both"]
    a(f"**Reading.** The base composite correlates {c1['SVI_overall']:.2f} with SVI and {c1['SDI']:.2f} with SDI, which is about the same as poverty alone with SVI ({bcorr.loc['Poverty_only', 'SVI_overall']:.2f}) and clearly *less* "
      f"than poverty alone with SDI ({bcorr.loc['Poverty_only', 'SDI']:.2f}): the housing and transportation "
      f"cores add content that SVI/SDI do not contain, and dilute the shared socioeconomic signal. Adding support and food raises the correlations to {c9['SVI_overall']:.2f} (SVI) and {c9['SDI']:.2f} (SDI), because those domains are largely poverty-related. "
      "Convergence with SVI/SDI is not a target by itself (non-inferiority is judged on outcomes in Phase 6), but a composite that is farther from established indices than poverty alone should be explained, not ignored. "
      "`commute_burden` correlates ~0 with every benchmark (these indices do not measure it) and `vehicle_access` correlates 0.58-0.66.\n")
    a("**ADI (2024 v4.0.1, ACS 2020-2024; owner-downloaded, never committed).** The file matches the ACS 2020-2024 run, so the comparison uses the 2020-2024 results. "
      "The Atlas publishes block-group national percentile ranks only and states that linking ADI to tracts is not a validated approach; "
      "the tract value here is the population-weighted mean of scored block-group ranks (ACS 2020-2024 B01003 populations), requiring scored block groups to cover >= 50% of the tract population; an unweighted mean is shown as a sensitivity. "
      "Suppressed block groups (GQ, PH, GQ-PH, QDI) are dropped, not imputed. "
      "**Only the published, non-standardized rank is available**: the \"standardized ADI\" of the Medical Care comparison needs the 17 block-group inputs and a replication that the paper itself calls approximate (`OQ-ADI-STD`).\n")
    c24 = T("convergent_2024")
    adi_cols = ["ADI_natrank_popw", "ADI_natrank_mean"]
    cc = c24[(c24.kind == "composite") & (c24.method == "equal_weight_z") & c24.benchmark.isin(adi_cols)].pivot(index="score", columns="benchmark", values="spearman")
    dd = c24[(c24.kind == "domain") & (c24.method == "equal_weight_z") & c24.benchmark.isin(adi_cols)].pivot(index="score", columns="benchmark", values="spearman")
    a("Spearman correlation with ADI (2020-2024 run, equal weight). Composites:\n")
    a(md(cc[adi_cols], 2, index=True) + "\n")
    a("Domain scores:\n")
    a(md(dd[adi_cols], 2, index=True) + "\n")
    bc24 = pd.read_csv(TABLES_DIR / "benchmark_corr_2024.csv", index_col=0)
    a("ADI against the other benchmarks (2020-2024 run; tracts with an ADI value): " + "; ".join(f"{b} {bc24.loc['ADI_natrank_popw', b]:.2f}" for b in ("SVI_overall", "SDI", "Poverty_only")) + ". "
      "The weak link to poverty and SVI is expected for the unstandardized ADI, which the literature shows is driven mainly by income and home value; consistent with that, ADI correlates 0.74 with median household income and 0.50 with poverty here. "
      "It should be read as one benchmark among four, not as a gold standard, and the housing-cost and transportation domains are not expected to track it.\n")

    # ---------------------------------------------------------------- 10
    a("## 10. ADI download instructions (completed 2026-12-11; kept for reproducibility)\n")
    a("1. Go to https://www.neighborhoodatlas.medicine.wisc.edu/ and register or log in (free; accept the terms of use; ADI is not to be redistributed).")
    a("2. Open \"Download Data\"; choose the most recent ADI release available, **all US block groups**, as CSV (if only fixed-width/text is offered, that is fine). It should include the national and state rankings (`ADI_NATRANK`, `ADI_STATERNK`) and the block group FIPS.")
    a("3. Save the file in the folder `data/raw/benchmarks/adi/` (any file name; `data/` is gitignored) and tell me the file name and the release year shown on the download page.")
    a("4. I will then aggregate to tracts with population weights (block group populations from ACS), produce national-rank and standardized variants (looking up the definition of the \"standardized ADI\" first; VERIFY), and add ADI to Section 9. The ADI file will not be committed.\n")

    # ---------------------------------------------------------------- 11
    a("## 11. Uncertainty propagation for the candidate specifications (Monte Carlo, 500 draws, seed 20261208)\n")
    mt = pd.DataFrame([mc_ew, mc_pca]).drop(columns=["n_draws", "seed"]).set_index("spec").T
    mt = mt.apply(lambda c: [f"{int(v):,}" if k in ("n_composite", "top_decile_n") else f"{v:.3f}" for k, v in c.items()])
    a(md(mt.reset_index().rename(columns={"index": "metric"}), 3) + "\n")
    cr = mcrel[(mcrel.score == "composite")][["group", "level", "n", "reliability", "median_se"]]
    a("Composite reliability by group (equal weight):\n")
    a(md(cr, 3) + "\n")
    a("Reliability = 1 - mean(SE^2)/var(score). Classification: a tract is 'stable' if one quintile has >= 80% of the draws. Among tracts in the point-estimate top decile "
      f"({mc_ew['top_decile_n']:,} tracts), {mc_ew['top_decile_stable_ge80']:.0%} are in the top decile in >= 80% of draws and the rest in 20-80% (none below 20%). "
      "Both specifications are linear with fixed weights, so propagation is straightforward; the equal-weight composite has the smaller median SE only because its scale differs, not because it is more reliable "
      "(reliability 0.91 vs 0.92). **Imputed-SE tracts (`OQ-NULLSE`):** "
      f"{mc_ew['n_imputed_income_in_composite']} coded-income tracts are in the composite; composite reliability is {mc_ew['reliability_composite']:.3f} with and "
      f"{mc_ew['reliability_composite_without_imputed']:.3f} without them, and the share of tracts with a stable quintile is {mc_ew['quintile_stable_share_imputed']:.2f} for the imputed-SE tracts vs "
      f"{mc_ew['quintile_stable_share_other']:.2f} for the others (equal-weight specification). The higher stability is expected because top-coded income tracts sit at the low-vulnerability extreme, far from quintile boundaries; "
      "it should not be read as evidence that their uncertainty is small, since their income SE is imputed.\n")

    # ---------------------------------------------------------------- 12
    a("## 12. Primary specification: recommendation by the spec 7.5 criteria\n")
    a("| Criterion | Evidence | Result |\n|---|---|---|")
    a("| 1. Coherence passes, or domain is split/handled as formative | Income passes. Housing and transportation fail (Sections 2, 4); composite-level factor model is unstable (Section 5). | Housing and transportation handled as **formative**; no factor model for them; no composite EFA |")
    a("| 2. Transparency, simplicity | Equal-weight z-scores are the simplest; PCA gives 0.998 agreement in income and 0.98 at the composite level, so nothing is lost | Equal-weight z |")
    a("| 3. Stability across strata, regions, vintages | Equal weights have no estimated structure to destabilize; where loadings are estimated, income is stable and transportation is not | Favors unstratified, equal-weight transportation |")
    a("| 4. Uncertainty propagation and versioning | All candidates are fixed-weight linear scores (Section 11) | No discrimination; equal-weight has fewer parameters to version |")
    a("| 5. Agreement with alternatives | PCA 0.98, rank 0.98 (Spearman) with the equal-weight composite; EFA 0.92 | Equal-weight is central |\n")
    a("**Pre-registered secondary specifications** (to be evaluated and labelled secondary in validation): PCA domains + PCA composite; equal-weight percentile ranks; one-factor EFA for the income domain; "
      "income domain with `INC_LTHS` and/or `INC_UNINS`; log-income variant; housing split (quality, cost/crowding); transportation split (vehicle access, commute burden) and stratified S1 (RUCA 1-3, handling b) / S2 (5%) / S4 (cap 10%); "
      "composites adding support and food (`C7`-`C9`). All are in `config/experiments.yaml`.\n")
    a("**What the recommendation does not claim.** Nothing here shows the primary specification predicts health outcomes better than the alternatives; that is Phase 6 and cannot be judged now. "
      "The recommendation also gives up the idea that housing and transportation are latent factors, which affects how the index is described (an index of listed conditions, not a latent-variable measure).\n")

    # ---------------------------------------------------------------- 13
    a("## 13. Optional-domain decisions and names\n")
    a("- **Social support** fails the gate and is retained as exploratory only. Neutral names (`OQ-SOCSUP-NAME`): \"Household composition and communication vulnerability\" (spec suggestion); "
      "\"Household structure, disability and language\"; \"Living arrangements and functional vulnerability\". The variable that carries the factor is older adults living alone, so \"Living arrangements\" "
      "is the most accurate of the three. Disability and limited English proficiency are not social support under any of them, and `SUP_LEP` does not co-vary positively with the rest.")
    a("- **Food access** has only SNAP-based measures (`OQ-FOOD` option A). Neutral name: \"Food assistance receipt\". Overlaps with poverty (r with the income domain 0.50 at the domain level); `FOOD_SNAP_NET_POV` correlates 0.72 with `FOOD_SNAP`. "
      "It is not testable as a factor (k = 2) and fails the gate; if kept, it should be labelled a program-participation measure, not food access. Use `FOOD_SNAP_POVSHARE` or `FOOD_SNAP_GAP`, not both, if either is ever added.\n")

    # ---------------------------------------------------------------- 14
    a("## 14. Limitations and items not done\n")
    a("- **ADI** is the published non-standardized rank, aggregated from block groups to tracts (not a validated linkage); the standardized ADI is not built (`OQ-ADI-STD`). The `OQ-2015-LABELS` pairing with ACS 2011-2015 (Phase 5) is not done.")
    a("- The structural-replication vintage is ACS 2015-2019 (2010 tracts). Tract-level score comparisons across the boundary break were not made (they need a crosswalk).")
    a("- SVI/SDI comparisons use their 2022 editions; both predate the 2020-2024 window, so the like-for-like run is ACS 2018-2022. SVI-ex-minority is approximated from theme sums.")
    a("- Disattenuation assumes independent errors and uses approximation SEs (`OQ-VRE`, option A). It was applied only as a diagnostic.")
    a("- The EFA is a one-factor ML model with uniqueness bounded at 0.005. In the income domain the EFA loading for `INC_POV` is at that bound (~0.98-1.0): the EFA is poverty-weighted by the data's own correlations, not by a defect, but it means EFA is not a distinct alternative there.")
    a("- Monte Carlo uses 500 draws; classification-stability shares have a Monte Carlo error of roughly +/- 0.02.")
    a("- ACS 2021-2025 is not yet released (`tractwise check-release` exit 10); Phase 3 results should be re-run on it if the owner re-sources the vintage (`OQ-2020-SENS`).")
    a("- Outcome data have not been touched. The analysis-plan freeze (Phase 4) and tag `analysis-plan-v1` have **not** been done and wait for Checkpoint C.\n")

    a("## 15. Reproduce\n")
    a("```\ntractwise construct-domains        # ~8 min\ntractwise construct-transport\ntractwise fetch-replication --acs-year 2019\ntractwise fetch-replication --acs-year 2022\n"
      "tractwise construct-composite\ntractwise construct-stability\ntractwise construct-gate\ntractwise construct-convergent --acs-year 2022   # and 2024\n"
      "tractwise construct-mc\ntractwise construct-report-tables\ntractwise construct-report\n```\n")
    return "\n".join(L)


def write() -> str:
    text = build()
    REPORT.write_text(text, encoding="utf-8")
    return str(REPORT)
