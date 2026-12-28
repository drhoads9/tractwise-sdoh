# Addendum to the Agent Specification: Phase 3b — Housing Component Variants and Composite Weighting

## 0. Purpose, scope, and rules

This addendum extends `sdoh_index_agent_spec.md` (the "spec") and the Checkpoint B report (`reports/B_construction.md`) after Phases 1–3 of the `tractwise` package. Phase 3 found that only the Income/Employment domain behaves like a reflective (single-factor) construct. Housing split into incoherent parts. This addendum has three jobs:

- **Part A:** test three new definitions of the Housing component, each in isolation, through the same coherence machinery used in Phase 3.
- **Part B:** extend the composite construction with an explicit weighting diagnostic (domain importance) and an importance-equalized weighting variant.
- **Part C:** amendments, guardrails, deliverables, and the checkpoint.

**Rules (all inherited from spec Section 0, restated where they matter):**

1. **No outcome data.** Do not download, open, or use any outcome data. Nothing here involves outcomes. The Phase 4 freeze has not happened; do not create the `analysis-plan-v1` tag.
2. **Reuse, do not rebuild.** Use the existing `tractwise` code paths: registry and label assertion, Phase 2 SE derivation and truncation, `construct-domains` diagnostics, the Phase 3 gate logic, `construct-composite`, and `construct-mc`. Add new variable sets through configuration where possible. Do not reimplement diagnostics that already exist.
3. **Label assertion applies to every new cell** (spec Section 5.3). On any mismatch, stop that variable, record the code, the expected strings, and the actual Census label in `docs/open_questions.md`, and do not substitute a different cell. Cell codes below were drafted from recall and are **not authoritative**; labels are.
4. **Do not tune to a result.** Every definition, set, and decision rule in this addendum is fixed before any tests are run. Do not add, drop, or redefine variables after seeing results. If you believe a definition is wrong, stop and write it to `docs/open_questions.md`.
5. **Vintage and geography:** ACS 2020–2024 5-year, 2020 tracts, 50 states + DC, as in Phase 3. Keep `acs_year` a parameter.
6. **Surface decisions to the owner; do not adopt them.** Recommend, report, and stop at Checkpoint B2.

---

## 1. Decisions already made by the owner (locked for this addendum)

| Item | Decision |
|---|---|
| Option 4 (single-pillar tests) | Test the **cost** pillar as the sole Housing component in isolation (Test A). Then, separately and sequentially, test the **conditions** pillar the same way (Test B). The tests are not combined or pooled. |
| Option 3 (SVI-style items) | Test a Housing component built from SVI-style items, with the income-limited cost burden definition (Test C). |
| Pass rule | One pillar (or the SVI-style set) passing the **existing** Phase 3 coherence tests is sufficient. |
| Fallback | A formative (non-factor-analytic) pillar-grouped housing domain is built **only if no set passes** (Section A.7). If something passes, do not implement or report the fallback. |
| Both pillars pass | Group them into one Housing domain (Section A.6). |
| Held fixed | Income/Employment core (`INC_UNEMP`, `INC_MEDHHI_INV`, `INC_POV`) and Transportation as recommended in Phase 3 (`TRN_LONG45`, `TRN_LONG60`, `TRN_NOVEH`; formative, unstratified, equal-weight). The owner may revise Transportation later; keep the transportation definition a configuration parameter. |
| Standardization | National z-scores primary; percentile-rank variants as secondary, as in Phase 3 (`OQ-STANDARDIZATION`, `OQ-ZEROINFLATE`). |
| Outcome-fitted weights | **Not part of this work.** Construction remains independent of outcomes; validation against outcomes happens later. |
| Additional robustness analysis | None beyond what is already specified (the Phase 3 method-comparison metrics and the Phase 2 Monte Carlo engine). Do not build any weight-perturbation, Dirichlet, or simplex-sampling analysis. |

---

## Part A — Housing component variants

### A.1 Order of work

1. Add the new variables (A.2) to the registry (`config/variables.yaml`), run the label assertion, and fetch/derive them with Phase 2 SEs.
2. **Test A (cost pillar)**, then **Test B (conditions pillar)**, then **Test C (SVI-style)**, strictly in that order and as separate runs, each reported in its own section. Do not use results from one test to alter the definitions of another.
3. Apply the decision logic in A.6, and only if triggered the fallback in A.7.
4. Run Part B on whatever housing definitions result.
5. Write the report and stop (Section C.3).

### A.2 New registry entries

All entries are status `V` (verify by label before use). "Leaf cell" means a cell with no child cells in the Census label hierarchy (labels use `!!` as a separator). Orientation `+` means a higher value is more deprived. SEs follow Phase 2 (approximation formulas, truncated to each variable's valid range, as in Phase 3 Section 7). Existing registry variables (`HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_CROWD`, `HOU_RENT50`, `HOU_OWN50`, `HOU_PRE1980`) are reused unchanged.

**Cost pillar (renter and owner burden)**

| ID | Definition | Numerator | Denominator | Expected label strings |
|---|---|---|---|---|
| `HOU_RENT30P` | Renter households paying 30% or more of income on rent | B25070 leaf cells "30.0 to 34.9 percent", "35.0 to 39.9 percent", "40.0 to 49.9 percent", "50.0 percent or more" (expected `_007E`–`_010E`) | `B25070_001E` − `B25070_011E` ("Not computed") | those four labels; "Not computed" |
| `HOU_OWN50_MORT` | Owner households **with a mortgage** paying 50% or more of income on owner costs | B25091 under "With a mortgage": "50.0 percent or more" (expected `_011E`) | "With a mortgage" total minus its "Not computed" (expected `_002E` − `_012E`) | "With a mortgage"; "50.0 percent or more"; "Not computed" |
| `HOU_OWN50_NOMORT` | Owner households **without a mortgage** paying 50% or more | B25091 under "Housing units without a mortgage": "50.0 percent or more" (expected `_022E`) | that group's total minus its "Not computed" (expected `_013E` − `_023E`) | "without a mortgage"; "50.0 percent or more"; "Not computed" |
| `HOU_OWN30P_MORT` | With a mortgage, 30% or more | B25091 under "With a mortgage": leaf cells "30.0 to 34.9", "35.0 to 39.9", "40.0 to 49.9", "50.0 percent or more" (expected `_008E`–`_011E`) | as for `HOU_OWN50_MORT` | as above |
| `HOU_OWN30P_NOMORT` | Without a mortgage, 30% or more | B25091 under "without a mortgage": same four leaf cells (expected `_019E`–`_022E`) | as for `HOU_OWN50_NOMORT` | as above |
| `HOU_RENT_MEDBURDEN` | Median gross rent as a percentage of household income | `B25071_001E` | n/a (median; published MOE) | "Median gross rent as a percentage of household income" |
| `HOU_OWN_MEDBURDEN_MORT` | Median selected monthly owner costs as a percentage of household income, with a mortgage | `B25092_002E` | n/a (median) | "Median selected monthly owner costs as a percentage of household income"; "With a mortgage" |
| `HOU_OWN_MEDBURDEN_NOMORT` | Same, without a mortgage | `B25092_003E` | n/a (median) | same; "without a mortgage" |

For the median variables, check for coded or top-coded values (for example, a published value standing for "50 percent or more") and for null MOEs, and flag them as in the Phase 1 median-income handling (`OQ-TOPCODE`, `OQ-NULLSE`). Do not invent a new policy; report counts and apply the existing one.

**Cost pillar, income-limited groups.** These are four **disjoint** household groups (renters or owners within an income band), so there is no nested-denominator problem. Each variable is the share of households **in that group** whose housing cost is 30% or more of income.

| ID | Group | Numerator | Denominator |
|---|---|---|---|
| `HOU_RENT30P_INC_LT35` | Renter households with household income under $35,000 | B25074 leaf cells whose label has a percent-of-income **lower bound of 30.0 or more**, within the income brackets "Less than $10,000", "$10,000 to $19,999", "$20,000 to $34,999" | all leaf cells in those three brackets **except** "Not computed" |
| `HOU_RENT30P_INC_35_74` | Renter households with income $35,000 to $74,999 | same rule, brackets "$35,000 to $49,999", "$50,000 to $74,999" | all leaf cells in those brackets except "Not computed" |
| `HOU_OWN30P_INC_LT35` | Owner households with income under $35,000 | B25095, same rule and brackets as the first row | all leaf cells in those brackets except "Not computed" |
| `HOU_OWN30P_INC_35_74` | Owner households with income $35,000 to $74,999 | B25095, same rule and brackets as the second row | same |

Rules: B25074 and B25095 may use different percent-of-income category breakpoints (B25095 may collapse the top categories). Take every leaf cell whose lower bound is 30.0 or above, and no cell whose range straddles 30.0; if a straddling cell exists, stop and record it. Record in the report which cells were used. Tracts where a group has no households or a zero denominator are missing for that variable (no imputation; Section A.4 requires reporting the resulting exclusions).

**SVI-style items (Test C)**

| ID | Definition | Numerator | Denominator | Notes |
|---|---|---|---|---|
| `HOU_SVI_HBURD` | SVI "housing cost-burdened occupied housing units with annual income less than $75,000 (30%+ of income spent on housing costs)" — owner and renter combined | Reproduce **exactly** the numerator defined in the CDC/ATSDR SVI 2022 documentation (ACS subject table S2503) | As defined in the SVI 2022 documentation (expected: total occupied housing units) | See the SVI-documentation task below |
| `HOU_HBURD75_DETAIL` | Detail-table replicate of the above | Sum of the numerators of the four income-limited group variables above (all burdened households under $75,000) | `B25003_001E` (total occupied housing units) | A cross-check; compare to `HOU_SVI_HBURD` |
| `HOU_SVI_HBURD_COND` | Conditional version: burden prevalence **among households with income under $75,000** | numerator as for `HOU_HBURD75_DETAIL` | the sum of the four groups' denominators (households under $75,000, excluding "Not computed") | A purer deprivation signal than the SVI form, whose denominator is all occupied units and therefore mixes in the share of households under $75,000 |
| `HOU_MUNIT10` | Housing units in structures with 10 or more units | B25024 leaf cells "10 to 19", "20 to 49", "50 or more" (expected `_007E`+`_008E`+`_009E`) | `B25024_001E` | Orientation is `+` as in SVI, but the meaning is ambiguous: it reflects urban form more than hardship. Report this caveat. Verify the formula against the SVI 2022 documentation |

**SVI documentation task (required before Test C).** Obtain the CDC/ATSDR SVI 2022 documentation (for example `https://www.atsdr.cdc.gov/place-health/media/pdfs/2024/10/SVI2022Documentation.pdf`; if it cannot be fetched, ask the owner to download it). From it, record, for each of the housing-related SVI variables (housing cost burden under $75,000, structures with 10 or more units, mobile homes, crowding): the ACS table and cells, numerator, and denominator, and which SVI theme each belongs to. `HOU_SVI_HBURD` and `HOU_MUNIT10` must match those definitions; where the SVI documentation and this addendum differ, **follow the SVI documentation** and log the difference. Also verify that the existing `HOU_CROWD` (more than 1.00 occupants per room, owners plus renters, over occupied units) and `HOU_MOBILE` reproduce SVI's crowding and mobile-home definitions; compare national counts and report the result. SVI's no-vehicle and group-quarters items are **not** housing items here and are excluded (no-vehicle belongs to Transportation).

**Conditions pillar**

| ID | Definition | Construction |
|---|---|---|
| `HOU_FACIL_SUM` | Share of units lacking complete plumbing or complete kitchen facilities (upper bound) | `min(1, HOU_PLUMB + HOU_KITCH)`. The ACS has no table giving the union; the sum double-counts units lacking both. SE by the sum formula, truncated |
| `HOU_FACIL_MAX` | Same concept, lower bound | `max(HOU_PLUMB, HOU_KITCH)`; sensitivity only. Use the SE of the larger of the two |
| `HOU_NOPHONE` | Occupied units with no telephone service available | B25043: sum of **leaf** cells labeled "No telephone service available" (all tenure and age-of-householder cells), over `B25043_001E`. Avoid double-counting parent cells |
| `HOU_NOHEAT` | Occupied units using no heating fuel | `B25040_010E` ("No fuel used") over `B25040_001E` |

### A.3 The variable sets

Never place two variables in the same set when one is a numerator-subset of the other (for example `HOU_RENT30P` with `HOU_RENT50`; owner "all owners" with owner "with mortgage"). This is a design rule, not a pass criterion: it prevents mechanically inflated correlation, like the poverty/severe-poverty and SNAP pair problems found earlier.

**Test A — Cost pillar as the sole Housing component** (run each set separately):

| Set | Variables | k |
|---|---|---|
| `C1_severe` | `HOU_RENT50`, `HOU_OWN50_MORT`, `HOU_OWN50_NOMORT` | 3 |
| `C2_burdened30` | `HOU_RENT30P`, `HOU_OWN30P_MORT`, `HOU_OWN30P_NOMORT` | 3 |
| `C3_lowincome` | `HOU_RENT30P_INC_LT35`, `HOU_RENT30P_INC_35_74`, `HOU_OWN30P_INC_LT35`, `HOU_OWN30P_INC_35_74` | 4 |
| `C4_median` | `HOU_RENT_MEDBURDEN`, `HOU_OWN_MEDBURDEN_MORT`, `HOU_OWN_MEDBURDEN_NOMORT` | 3 |
| `C1x_severe_crowd` (sensitivity) | `C1_severe` + `HOU_CROWD` | 4 |
| `C2x_burdened30_crowd` (sensitivity) | `C2_burdened30` + `HOU_CROWD` | 4 |

**Test B — Conditions pillar as the sole Housing component** (run each set separately, after Test A is complete):

| Set | Variables | k |
|---|---|---|
| `D1_conditions_core` | `HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_PRE1980`, `HOU_CROWD` | 5 |
| `D2_conditions_facil` | `HOU_FACIL_SUM`, `HOU_MOBILE`, `HOU_PRE1980`, `HOU_CROWD` | 4 |
| `D3_conditions_extended` | `D2_conditions_facil` + `HOU_NOPHONE`, `HOU_NOHEAT` | 6 |
| `D4_conditions_nocrowd` (sensitivity) | `HOU_FACIL_SUM`, `HOU_MOBILE`, `HOU_PRE1980` | 3 |
| `D2m_facil_max` (sensitivity) | `D2_conditions_facil` with `HOU_FACIL_MAX` in place of `HOU_FACIL_SUM` | 4 |

Crowding is placed in the conditions pillar (the housing-and-health literature treats it as an in-home condition); the `x` cost-pillar sets above and `D4` are the sensitivity runs for the alternative placement. If a set is identical to a set already run in Phase 3 (for example, the earlier `quality_structure` set), reuse and cite the Phase 3 result instead of rerunning it, and say so.

**Test C — SVI-style Housing component:**

| Set | Variables | k |
|---|---|---|
| `S1_svi` | `HOU_SVI_HBURD`, `HOU_MUNIT10`, `HOU_MOBILE`, `HOU_CROWD` | 4 |
| `S2_svi_cond` (sensitivity) | `HOU_SVI_HBURD_COND` in place of `HOU_SVI_HBURD` | 4 |
| `S3_svi_detail` (sensitivity) | `HOU_HBURD75_DETAIL` in place of `HOU_SVI_HBURD` | 4 |

Also report, for convergent validity only, the SVI 2022 values for the corresponding SVI housing items or theme, if they can be reconstructed from the SVI file already in `data/raw` (no outcome data involved).

### A.4 What to run for every set

Use the existing Phase 3 diagnostics and configuration style. For each set, on raw values and on national percentile ranks (as in Phase 3):

- Methods: PCA, one-factor ML EFA (regression scores, no rotation; principal-axis and Bartlett as sensitivities), equal-weight z, equal-weight rank.
- KMO, parallel analysis, loadings and communalities, VIF, correlation matrices (Pearson and Spearman), the noise-disattenuated structure using the Phase 2 SEs, Tucker's congruence across the four Census regions and across urban/rural, and, when k ≥ 5, the exploratory two-factor fit.
- Complete-case within the set (`OQ-EXCL-1`). **Report the number and characteristics of excluded tracts** per set (population, rurality, region). The income-limited group variables (`C3_lowincome`) will be missing for tracts with no households in a group; if a set loses more than 10% of the tracts of the base composite, flag this prominently as a practical problem for the owner. Do not impute.
- Method-agreement metrics between constructions of the same set (Spearman, weighted kappa, share changing quintile, as in Phase 3 Section 6).
- Correlation of each set's score with the Income and Transportation domain scores, and with the Phase 3 housing core (four-variable formative) for reference.

### A.5 Pass criteria (the existing Phase 3 criteria, applied to each set as the whole component)

A set **passes** only if all of the following hold; report each criterion as its own pass/fail line so the owner can see how a set fails:

1. k ≥ 3 (EFA identified). A set with k < 3 is reported as **not testable**, not as a failure.
2. Parallel analysis retains exactly one factor on the point-estimate correlation matrix.
3. All one-factor ML-EFA loadings are positive and ≥ 0.40.
4. No boundary (Heywood) solution.
5. Tucker's congruence ≥ 0.95 across the four Census regions and across urban/rural, as in Phase 3.
6. Redundancy with other domains: |r| < 0.85 between the set's score and each of the Income and Transportation domain scores, and VIF < 5 when the sets are entered with those domains.

Also report, without using them as pass/fail: the PC1 share, the noise-disattenuated PC1 share and parallel-analysis result, and the loadings on rank variants. The old fixed variance-explained threshold is not used.

### A.6 Decision logic (fixed in advance)

1. For each test, list the sets that pass. Sets in the sensitivity rows count as passing evidence only for their own definition; a pass in a sensitivity row does not replace a failure of its parent set, but report it.
2. Within a test, if more than one set passes, recommend one using the spec 7.5 criteria in the revised priority order (coherence, then transparency and ease of explanation, then stability, then tractability of uncertainty propagation, then agreement among alternatives). Ties go to the simpler construction. Recommend only; do not adopt.
3. **Housing domain candidates**, assembled from whatever passes:
   - **Both Test A and Test B have a passing set:** `H_GROUPED` = one Housing domain. Compute each pillar score with its recommended method, standardize each pillar score nationally over the common complete-case sample, average the two with equal weights, and re-standardize (the same convention used for Phase 3 composites).
   - **Only one pillar passes:** the Housing domain is that pillar's score. Rename it for its content (`housing_cost` or `housing_conditions`) in all outputs, and state the scope limitation in the report.
   - **Test C has a passing set:** carry it forward as a separate candidate (`H_SVI`). Do not merge it with the pillar candidates.
4. If several candidates exist, carry **all** into Part B and present them side by side. Do not choose among candidates; the owner decides at Checkpoint B2.
5. If **no** set in Tests A–C passes, go to A.7.

### A.7 Fallback (implement only if no set passes)

Build `H_FORMATIVE_PILLARS`: a formative Housing domain with indicators grouped by pillar before averaging, so correlated indicators do not double-weight a concept.

- Conditions group: `HOU_FACIL_SUM`, `HOU_MOBILE`, `HOU_PRE1980`, `HOU_CROWD` (each national z, equal weights within the group).
- Cost group: `HOU_RENT50`, `HOU_OWN50` (each national z, equal weights within the group).
- Housing = equal-weight mean of the two group scores, re-standardized.

This domain is judged by the formative criteria in Section C.1, not by the reflective gate. Compare it with the Phase 3 four-core formative housing score (Spearman, weighted kappa, quintile change). If a set passed, do **not** implement this fallback and do not mention it other than to note that it was not triggered.

---

## Part B — Composite construction and weighting diagnostics

### B.1 Composites to build

For each Housing candidate from A.6 (and the Phase 3 reference `C1_base`, whose Housing domain is the four-core formative score, as a comparator), build the composite from three top-level domains:

- Income/Employment: Phase 3 core, scored with the method recommended in Phase 3 (PCA or equal-weight; they are interchangeable there).
- Housing: the candidate (`H_GROUPED`, a single pillar, `H_SVI`, or the fallback).
- Transportation: Phase 3 recommended formative unstratified (held fixed).

Composite weighting schemes to compute for each:

| Scheme | Definition |
|---|---|
| `W_nominal` | Equal nominal weights across the three domains (z-scores, then re-standardized composite). This is the existing `equal_weight_z` composite |
| `W_importance` | **New.** Domain weights fitted so each domain's importance share is equal (B.2) |
| `W_rank` | Existing `equal_weight_rank` composite (national percentile ranks; secondary) |
| `W_pca` | Existing PCA composite (PC1 of the domain scores; secondary) |

Composite-level EFA is **not** run: with three domains it is exactly identified and unstable (Phase 3 finding). If the owner later wants it, it is a one-line configuration change.

A four-component variant (cost and conditions as separate top-level components) is **not** built; the owner chose to group them into one Housing domain.

### B.2 Importance diagnostics and importance-equalized weights

Nominal equal weights do not produce equal influence when domains have different variances and correlations. This section measures the influence and, for `W_importance`, equalizes it.

Define, over the composite-eligible tracts of the 2020–2024 run, unweighted (each tract counts once), with domain scores D_i standardized and the composite Y = Σ w_i D_i:

- **Importance** of domain i = the squared Pearson correlation between D_i and Y. For a linear composite whose conditional expectations are close to linear, this equals the correlation ratio (the "first-order" importance measure used in the composite-indicator literature). **As a check, also compute a nonparametric correlation ratio**: split D_i into 100 quantile bins and compute the variance of the bin means of Y divided by the variance of Y. Report both; if they differ materially for any domain, say so and explain (nonlinearity or heavy tails, likely in the zero-inflated housing and transportation variables).
- **Importance share** of domain i = importance_i / Σ_j importance_j.

**Fitting `W_importance`.** Find weights w with w_i ≥ 0 and Σ w_i = 1 that minimize Σ_i (share_i(w) − 1/k)², where k is the number of top-level domains. Use a constrained optimizer (for example SLSQP) with several starting points, verify the solution against a coarse grid search over the simplex, and report: the fitted weights, the achieved shares, and the maximum deviation from 1/k. If the optimizer cannot get every share within 0.01 of 1/k, report that plainly and report the closest feasible solution (with correlated domains and non-negative weights the target is not always reachable). The weights are **fixed** at the 2020–2024 reference year, reported to three decimals, and the report must show the effect of the rounding. Refits for later vintages are a refresh-policy question (spec Section 11) and are not part of this work.

### B.3 Indicator-level view

Because domain-level equal weights imply different indicator-level weights when domains contain different numbers of indicators, produce a table for every composite variant listing, for every indicator: its within-domain weight (equal weight 1/k within the domain, or the PCA/EFA score coefficient where the domain is scored by those), its domain weight under `W_nominal` and under `W_importance`, and the resulting implied indicator weight. Also report each indicator's importance (squared correlation with the composite). This table is the transparency deliverable: it shows what the composite actually weights.

### B.4 Comparisons and uncertainty (use existing tools only)

- Compare `W_nominal`, `W_importance`, `W_rank`, and `W_pca` for each Housing candidate using the **existing Phase 3 metrics**: Spearman, weighted kappa, share changing quintile, share changing by two or more quintiles, top-decile overlap, and who changes quintile (rurality, region, population tercile).
- Compare Housing candidates against each other and against `C1_base` using the same metrics.
- Run the existing Monte Carlo engine (`construct-mc`, 500 draws, fixed seed as in Phase 3) with **fixed weights** for the `W_nominal` and `W_importance` composites of each candidate and for each candidate Housing domain on its own. Report reliability and quintile-classification stability as in Phase 3 Section 11. Treat the fitted importance weights as constants.
- Do not build any weight-perturbation or random-weights analysis, any outcome-based weighting, or any other robustness analysis not already specified.

### B.5 Convergent validity (benchmarks only, no outcomes)

Rerun the existing convergent-validity comparison (SVI 2022 overall and themes, SVI excluding the minority-status theme, SDI 2022, poverty alone; ADI if the owner has supplied the file) for the new Housing candidates and composites in both the ACS 2018–2022 vintage-matched run and the 2020–2024 run, as in Phase 3 Section 9. Housing candidates should also be compared against the SVI items they reproduce.

---

## Part C — Amendments, deliverables, and checkpoint

### C.1 Criteria for a formative Housing domain (applies only if the fallback in A.7 is triggered)

The reflective gate criterion "core domain itself coherent" must not be applied to candidate variables of a formative domain; it is a reflective-model criterion and was misapplied to the Phase 3 housing candidates. For a formative domain, evaluate and report:

1. **Content coverage:** the pillars (cost, conditions) are both represented, with each indicator's rationale.
2. **No unintended double-weighting:** correlated indicators are grouped before averaging (|r| < 0.85 within groups after grouping).
3. **Reliability after sampling error:** the Phase 2 Monte Carlo reliability and quintile stability.
4. **Distinctness:** |r| < 0.85 with the Income and Transportation domain scores.
5. **Classification stability:** agreement across construction variants (equal-weight z versus rank versus PCA).

### C.2 Documentation updates

- Add all new variables to `config/variables.yaml` and to the spec's Appendix B registry (as an addendum table), with their label-assertion results.
- Record every new decision or discrepancy in `docs/open_questions.md`. Suggested IDs: `OQ-HOUSING-VARIANTS` (results and recommendation from A.6), `OQ-IMPORTANCE` (the importance-equalized weighting method and its fitted weights), `OQ-SVI-DEFS` (differences between the SVI documentation and this addendum).
- Note in the methods documentation that the importance share uses the squared Pearson correlation with a nonparametric check.

### C.3 Deliverables and checkpoint

Write `reports/B2_housing_composite.md` (with tables in `reports/B2_tables/` and figures in `reports/B2_figures/`, following the Phase 3 conventions) containing:

1. The final variable definitions with the actual Census labels retrieved for every new cell, and the SVI-documentation findings.
2. Test A, Test B, and Test C results, each in its own section, with the per-criterion pass/fail lines for every set, exclusion counts, and the method-agreement tables.
3. The decision-logic outcome (A.6): which candidates exist, and the recommended set within each test.
4. Part B results: importance before and after equalization, fitted weights and achieved shares, the indicator-level weight table, the comparison tables, and the Monte Carlo results.
5. Convergent-validity updates.
6. Limitations: the SVI form of cost burden mixes household income into the measure; the ambiguity of 10+ unit structures as a deprivation marker; the upper-bound nature of `HOU_FACIL_SUM`; exclusions in the income-limited groups; the fact that fixed fitted weights depend on the reference-year sample.
7. The decisions needed from the owner.

**Stop at Checkpoint B2.** Do not proceed to Phase 4, do not create the analysis-plan tag, and do not download any outcome data. Wait for the owner's reply.
