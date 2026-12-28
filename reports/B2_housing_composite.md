# Checkpoint B2: Housing component variants and composite weighting (Phase 3b)

Generated 2026-12-11 by `construct/report_b2.py` from ACS 5-year 2020-2024 (2020 tracts). Governing document: `docs/addenda/sdoh_phase3b_addendum.md`. No outcome data was downloaded, opened or used. Everything below is a recommendation; nothing has been adopted, and nothing has been pushed.

## 0. Summary

1. **Part A.** 28 set-by-run tests (14 sets: 8 parent sets and 6 sensitivity sets, each on the raw and rank runs). Only **`C3_lowincome` (rank run)** passes all six criteria under the owner's rule (pass on the raw run or the rank run). No conditions-pillar set (Test B) and no SVI-style set (Test C) passes. By the fixed decision logic (A.6) the outcome is therefore one pillar only: a `housing_cost` domain from `C3_lowincome`, and **no `H_GROUPED` or `H_SVI` candidate exists**. The A.7 fallback (formative four-variable domain) is **not triggered**, because a set passed.
2. **The pass is fragile and, in my reading, not a clean win.** It passes on the rank run only (the raw run fails the loading criterion: smallest loading 0.31); the smallest loading on the passing run is **0.4008** against the 0.40 threshold; 14.4% of tracts are lost to the small-denominator exclusions (flag: threshold 10%); and, most importantly, the `housing_cost` score is **negatively** correlated with the income-domain score (Spearman -0.37) and with the Phase 3 four-core housing score (about -0.36 to -0.38), although every variable is oriented "higher = worse". Section 5.1 shows the pattern: in each of the four income groups the cost-burden share is highest in the tracts that are least deprived on income (for renters under $35,000: 0.94 in the least-deprived income quintile versus 0.87 in the most deprived). The data do not say why; a plausible reading, not tested here, is that income-limited households in higher-income tracts face higher local housing prices relative to their incomes. Against external benchmarks the `housing_cost` score also points the wrong way: Spearman -0.71 with ADI (published national rank, higher = more deprived), -0.20 with SVI overall, -0.21 with the SVI socioeconomic theme and -0.34 with tract poverty (2020-2024 run). I recommend treating this as evidence that the set measures **where income-limited households are squeezed by local housing prices**, which is a legitimate construct but not the same thing as tract-level housing deprivation, and not something that should be summed with income deprivation without the owner choosing that on purpose.
3. **8 parent sets, 14 sets and 28 tests were examined.** One pass among that many tests, at a loading 0.0008 above the threshold, is a looser standard than a single pre-specified set passing. The report counts the tests so this can be weighed.
4. **Part B.** Importance-equalized weights were fitted for the Phase 3 reference (`C1_base`) and for `H_COST` (Section 6). For `C1_base` the nominal importance shares are already close to equal (0.38 / 0.37 / 0.25) and the fitted weights move modestly. For `H_COST` the nominal shares are very unequal (income 0.21, housing 0.21, transportation 0.58) because the income and housing domains are negatively correlated and partly cancel in the sum, so equalizing gives transportation a small weight (0.17). That is the weighting rule doing what it is specified to do, but the cancellation is a symptom of the alignment problem in item 2, not a feature of the weights. The PCA composite for `H_COST` is a contrast between income and housing cost and is not a deprivation index. Monte Carlo (Section 7): the `H_COST` domain on its own has reliability 0.83 but only 8% of tracts keep their quintile in all 500 draws (24% for the four-core score); the `H_COST` composite has reliability 0.84 (nominal) and 0.80 (importance weights), versus 0.91 for `C1_base`.
5. **Decisions needed** are listed in Section 10.

## 1. What was done and owner decisions applied

- Addendum saved at `docs/addenda/sdoh_phase3b_addendum.md`. Transportation is unchanged (held at the Phase 3 recommended formative unstratified score); Income is scored by equal-weight z (Phase 3: interchangeable with PCA).
- Owner answers (2026-12-11): a set passes if it passes all criteria on the **raw run or the national-rank run** (both reported); each candidate's weights are fitted on its own complete-case sample while **all cross-candidate comparisons use the common intersection**; ADI is the published (non-standardized) rank only, labelled as such; `OQ-OPTIONAL-DOMAINS` is treated as decided (social support and food access stay out of the primary spec) and `OQ-HOUSING-STRUCTURE` is superseded by the addendum.
- Registry: 20 new variables (role `phase3b`) in `config/variables.yaml`, all passing the label assertion for ACS 2024; all prior values and SEs were re-derived and verified identical. Coded medians in the new median variables get imputed SEs under the OQ-NULLSE rule, flagged.
- Weighting and Monte Carlo use fixed weights; no weight perturbation, no outcome-based weighting, no four-component variant, no composite-level EFA.

## 2. Variable definitions, actual Census labels, and the SVI documentation findings

### 2.1 SVI documentation findings (`OQ-SVI-DEFS`)

- The addendum's SVI-style housing-cost burden uses owner/renter households with cost burden at or above 30% of income **and household income below $75,000** (SVI 2022 documentation: S2503). The tract counts are reproduced exactly from ACS `B25106` cells (owner 006, 010, 014, 018; renter 028, 032, 036, 040; denominator 001) instead of the subject table, which keeps the pipeline on detailed-table cells with labels asserted. **This deviates from the addendum's wording and is a decision to confirm.**
- Reproduction check on ACS 2018-2022 against the SVI 2022 file (`reports/B2_tables/svi_reproduction_2022.csv`): national counts are identical for `HOU_SVI_HBURD` (32,965,757), `HOU_MUNIT10` (20,079,637), `HOU_MOBILE` (8,130,605) and `HOU_CROWD` (4,225,487); every tract count is equal; tract percentages differ by at most 0.1 percentage point (rounding in the SVI file).
- `B25074` (rent) and `B25095` (owner) use identical percent breakpoints, so no cell straddles 30%; `HOU_HBURD75_DETAIL` (both tables) reproduces the same numerator.
- SVI's 10+ unit structure item counts structures with 10 or more units (`B25024_007` to `_009`); its mobile home item is `HOU_MOBILE`. 'No telephone service' and 'no heating fuel' are not SVI 2022 housing items; they are the addendum's additions.

### 2.2 New variables

| id | definition | numerator cells | denominator |
|---|---|---|---|
| HOU_RENT30P | Renter households paying 30% or more of income on rent | B25070_007E, B25070_008E, B25070_009E, B25070_010E | B25070_001E minus B25070_011E |
| HOU_OWN50_MORT | Owner households with a mortgage paying 50% or more of income on owner costs | B25091_011E | B25091_002E minus B25091_012E |
| HOU_OWN30P_MORT | Owner households with a mortgage paying 30% or more of income on owner costs | B25091_008E, B25091_009E, B25091_010E, B25091_011E | B25091_002E minus B25091_012E |
| HOU_OWN50_NOMORT | Owner households without a mortgage paying 50% or more of income on owner costs | B25091_022E | B25091_013E minus B25091_023E |
| HOU_OWN30P_NOMORT | Owner households without a mortgage paying 30% or more of income on owner costs | B25091_019E, B25091_020E, B25091_021E, B25091_022E | B25091_013E minus B25091_023E |
| HOU_RENT_MEDBURDEN | Median gross rent as a percentage of household income (Phase 3b; published MOE) | B25071_001E |  |
| HOU_OWN_MEDBURDEN_MORT | Median selected monthly owner costs as a percentage of household income, with a mortgage (Phase 3b; published MOE) | B25092_002E |  |
| HOU_OWN_MEDBURDEN_NOMORT | Median selected monthly owner costs as a percentage of household income, without a mortgage (Phase 3b; published MOE) | B25092_003E |  |
| HOU_RENT30P_INC_LT35 | Renter households with income under $35,000 paying 30% or more of income on housing costs (Phase 3b; disjoint group) | B25074_006E, B25074_007E, B25074_008E, B25074_009E, B25074_015E, B25074_016E, B25074_017E, B25074_018E, B25074_024E, B25074_025E, B25074_026E, B25074_027E | B25074_002E + B25074_011E + B25074_020E minus B25074_010E + B25074_019E + B25074_028E |
| HOU_RENT30P_INC_35_74 | Renter households with income $35,000 to $74,999 paying 30% or more of income on housing costs (Phase 3b; disjoint group) | B25074_033E, B25074_034E, B25074_035E, B25074_036E, B25074_042E, B25074_043E, B25074_044E, B25074_045E | B25074_029E + B25074_038E minus B25074_037E + B25074_046E |
| HOU_OWN30P_INC_LT35 | Owner households with income under $35,000 paying 30% or more of income on housing costs (Phase 3b; disjoint group) | B25095_006E, B25095_007E, B25095_008E, B25095_009E, B25095_015E, B25095_016E, B25095_017E, B25095_018E, B25095_024E, B25095_025E, B25095_026E, B25095_027E | B25095_002E + B25095_011E + B25095_020E minus B25095_010E + B25095_019E + B25095_028E |
| HOU_OWN30P_INC_35_74 | Owner households with income $35,000 to $74,999 paying 30% or more of income on housing costs (Phase 3b; disjoint group) | B25095_033E, B25095_034E, B25095_035E, B25095_036E, B25095_042E, B25095_043E, B25095_044E, B25095_045E | B25095_029E + B25095_038E minus B25095_037E + B25095_046E |
| HOU_SVI_HBURD | SVI 2022 housing cost burden: occupied units with income under $75,000 and housing costs 30%+ of income, owner plus renter, over all occupied units (Phase 3b; SVI E_HBURD/S2503_C01_001E, built from the equivalent B25106 detail cells) | B25106_006E, B25106_010E, B25106_014E, B25106_018E, B25106_028E, B25106_032E, B25106_036E, B25106_040E | B25106_001E |
| HOU_HBURD75_DETAIL | Detail-table replicate of HOU_SVI_HBURD: sum of the four income-limited group numerators (B25074 renters + B25095 owners, income under $75,000, 30%+) over all occupied units | B25074_006E, B25074_007E, B25074_008E, B25074_009E, B25074_015E, B25074_016E, B25074_017E, B25074_018E, B25074_024E, B25074_025E, B25074_026E, B25074_027E, B25074_033E, B25074_034E, B25074_035E, B25074_036E, B25074_042E, B25074_043E, B25074_044E, B25074_045E, B25095_006E, B25095_007E, B25095_008E, B25095_009E, B25095_015E, B25095_016E, B25095_017E, B25095_018E, B25095_024E, B25095_025E, B25095_026E, B25095_027E, B25095_033E, B25095_034E, B25095_035E, B25095_036E, B25095_042E, B25095_043E, B25095_044E, B25095_045E | B25003_001E |
| HOU_SVI_HBURD_COND | Burden prevalence among households with income under $75,000 (conditional version of HOU_SVI_HBURD; excludes Not computed) | B25074_006E, B25074_007E, B25074_008E, B25074_009E, B25074_015E, B25074_016E, B25074_017E, B25074_018E, B25074_024E, B25074_025E, B25074_026E, B25074_027E, B25074_033E, B25074_034E, B25074_035E, B25074_036E, B25074_042E, B25074_043E, B25074_044E, B25074_045E, B25095_006E, B25095_007E, B25095_008E, B25095_009E, B25095_015E, B25095_016E, B25095_017E, B25095_018E, B25095_024E, B25095_025E, B25095_026E, B25095_027E, B25095_033E, B25095_034E, B25095_035E, B25095_036E, B25095_042E, B25095_043E, B25095_044E, B25095_045E | B25074_002E + B25074_011E + B25074_020E + B25074_029E + B25074_038E + B25095_002E + B25095_011E + B25095_020E + B25095_029E + B25095_038E minus B25074_010E + B25074_019E + B25074_028E + B25074_037E + B25074_046E + B25095_010E + B25095_019E + B25095_028E + B25095_037E + B25095_046E |
| HOU_MUNIT10 | Housing units in structures with 10 or more units (SVI E_MUNIT = DP04_0012E+DP04_0013E) | B25024_007E, B25024_008E, B25024_009E | B25024_001E |
| HOU_NOPHONE | Occupied units with no telephone service available (leaf cells, all tenure and age of householder) | B25043_008E, B25043_009E, B25043_010E, B25043_017E, B25043_018E, B25043_019E | B25043_001E |
| HOU_NOHEAT | Occupied units using no heating fuel | B25040_010E | B25040_001E |
| HOU_FACIL_SUM | Share of units lacking complete plumbing or kitchen facilities, upper bound = min(1, HOU_PLUMB + HOU_KITCH) (double-counts units lacking both) | derived: sum_cap1 of HOU_PLUMB, HOU_KITCH |  |
| HOU_FACIL_MAX | Same concept, lower bound = max(HOU_PLUMB, HOU_KITCH); sensitivity only | derived: max of HOU_PLUMB, HOU_KITCH |  |

### 2.3 Census labels retrieved for every new cell (ACS 5-year 2024 `variables.json`)

Also in `reports/B2_tables/variable_cell_labels_2024.csv`. All of the label checks passed (any mismatch stops the pipeline).

**`HOU_RENT30P`**

| role | cell | Census label |
|---|---|---|
| numerator | B25070_007E | Total:!!30.0 to 34.9 percent |
| numerator | B25070_008E | Total:!!35.0 to 39.9 percent |
| numerator | B25070_009E | Total:!!40.0 to 49.9 percent |
| numerator | B25070_010E | Total:!!50.0 percent or more |
| denominator | B25070_001E | Total: |
| subtracted from denominator | B25070_011E | Total:!!Not computed |

**`HOU_OWN50_MORT`**

| role | cell | Census label |
|---|---|---|
| numerator | B25091_011E | Total:!!Housing units with a mortgage:!!50.0 percent or more |
| denominator | B25091_002E | Total:!!Housing units with a mortgage: |
| subtracted from denominator | B25091_012E | Total:!!Housing units with a mortgage:!!Not computed |

**`HOU_OWN30P_MORT`**

| role | cell | Census label |
|---|---|---|
| numerator | B25091_008E | Total:!!Housing units with a mortgage:!!30.0 to 34.9 percent |
| numerator | B25091_009E | Total:!!Housing units with a mortgage:!!35.0 to 39.9 percent |
| numerator | B25091_010E | Total:!!Housing units with a mortgage:!!40.0 to 49.9 percent |
| numerator | B25091_011E | Total:!!Housing units with a mortgage:!!50.0 percent or more |
| denominator | B25091_002E | Total:!!Housing units with a mortgage: |
| subtracted from denominator | B25091_012E | Total:!!Housing units with a mortgage:!!Not computed |

**`HOU_OWN50_NOMORT`**

| role | cell | Census label |
|---|---|---|
| numerator | B25091_022E | Total:!!Housing units without a mortgage:!!50.0 percent or more |
| denominator | B25091_013E | Total:!!Housing units without a mortgage: |
| subtracted from denominator | B25091_023E | Total:!!Housing units without a mortgage:!!Not computed |

**`HOU_OWN30P_NOMORT`**

| role | cell | Census label |
|---|---|---|
| numerator | B25091_019E | Total:!!Housing units without a mortgage:!!30.0 to 34.9 percent |
| numerator | B25091_020E | Total:!!Housing units without a mortgage:!!35.0 to 39.9 percent |
| numerator | B25091_021E | Total:!!Housing units without a mortgage:!!40.0 to 49.9 percent |
| numerator | B25091_022E | Total:!!Housing units without a mortgage:!!50.0 percent or more |
| denominator | B25091_013E | Total:!!Housing units without a mortgage: |
| subtracted from denominator | B25091_023E | Total:!!Housing units without a mortgage:!!Not computed |

**`HOU_RENT_MEDBURDEN`**

| role | cell | Census label |
|---|---|---|
| numerator | B25071_001E | Median gross rent as a percentage of household income |

**`HOU_OWN_MEDBURDEN_MORT`**

| role | cell | Census label |
|---|---|---|
| numerator | B25092_002E | Median selected monthly owner costs as a percentage of household income in the past 12 months --!!Housing units with a mortgage |

**`HOU_OWN_MEDBURDEN_NOMORT`**

| role | cell | Census label |
|---|---|---|
| numerator | B25092_003E | Median selected monthly owner costs as a percentage of household income in the past 12 months --!!Housing units without a mortgage |

**`HOU_RENT30P_INC_LT35`**

| role | cell | Census label |
|---|---|---|
| numerator | B25074_006E | Total:!!Less than $10,000:!!30.0 to 34.9 percent |
| numerator | B25074_007E | Total:!!Less than $10,000:!!35.0 to 39.9 percent |
| numerator | B25074_008E | Total:!!Less than $10,000:!!40.0 to 49.9 percent |
| numerator | B25074_009E | Total:!!Less than $10,000:!!50.0 percent or more |
| numerator | B25074_015E | Total:!!$10,000 to $19,999:!!30.0 to 34.9 percent |
| numerator | B25074_016E | Total:!!$10,000 to $19,999:!!35.0 to 39.9 percent |
| numerator | B25074_017E | Total:!!$10,000 to $19,999:!!40.0 to 49.9 percent |
| numerator | B25074_018E | Total:!!$10,000 to $19,999:!!50.0 percent or more |
| numerator | B25074_024E | Total:!!$20,000 to $34,999:!!30.0 to 34.9 percent |
| numerator | B25074_025E | Total:!!$20,000 to $34,999:!!35.0 to 39.9 percent |
| numerator | B25074_026E | Total:!!$20,000 to $34,999:!!40.0 to 49.9 percent |
| numerator | B25074_027E | Total:!!$20,000 to $34,999:!!50.0 percent or more |
| denominator | B25074_002E | Total:!!Less than $10,000: |
| denominator | B25074_011E | Total:!!$10,000 to $19,999: |
| denominator | B25074_020E | Total:!!$20,000 to $34,999: |
| subtracted from denominator | B25074_010E | Total:!!Less than $10,000:!!Not computed |
| subtracted from denominator | B25074_019E | Total:!!$10,000 to $19,999:!!Not computed |
| subtracted from denominator | B25074_028E | Total:!!$20,000 to $34,999:!!Not computed |

**`HOU_RENT30P_INC_35_74`**

| role | cell | Census label |
|---|---|---|
| numerator | B25074_033E | Total:!!$35,000 to $49,999:!!30.0 to 34.9 percent |
| numerator | B25074_034E | Total:!!$35,000 to $49,999:!!35.0 to 39.9 percent |
| numerator | B25074_035E | Total:!!$35,000 to $49,999:!!40.0 to 49.9 percent |
| numerator | B25074_036E | Total:!!$35,000 to $49,999:!!50.0 percent or more |
| numerator | B25074_042E | Total:!!$50,000 to $74,999:!!30.0 to 34.9 percent |
| numerator | B25074_043E | Total:!!$50,000 to $74,999:!!35.0 to 39.9 percent |
| numerator | B25074_044E | Total:!!$50,000 to $74,999:!!40.0 to 49.9 percent |
| numerator | B25074_045E | Total:!!$50,000 to $74,999:!!50.0 percent or more |
| denominator | B25074_029E | Total:!!$35,000 to $49,999: |
| denominator | B25074_038E | Total:!!$50,000 to $74,999: |
| subtracted from denominator | B25074_037E | Total:!!$35,000 to $49,999:!!Not computed |
| subtracted from denominator | B25074_046E | Total:!!$50,000 to $74,999:!!Not computed |

**`HOU_OWN30P_INC_LT35`**

| role | cell | Census label |
|---|---|---|
| numerator | B25095_006E | Total:!!Less than $10,000:!!30.0 to 34.9 percent |
| numerator | B25095_007E | Total:!!Less than $10,000:!!35.0 to 39.9 percent |
| numerator | B25095_008E | Total:!!Less than $10,000:!!40.0 to 49.9 percent |
| numerator | B25095_009E | Total:!!Less than $10,000:!!50.0 percent or more |
| numerator | B25095_015E | Total:!!$10,000 to $19,999:!!30.0 to 34.9 percent |
| numerator | B25095_016E | Total:!!$10,000 to $19,999:!!35.0 to 39.9 percent |
| numerator | B25095_017E | Total:!!$10,000 to $19,999:!!40.0 to 49.9 percent |
| numerator | B25095_018E | Total:!!$10,000 to $19,999:!!50.0 percent or more |
| numerator | B25095_024E | Total:!!$20,000 to $34,999:!!30.0 to 34.9 percent |
| numerator | B25095_025E | Total:!!$20,000 to $34,999:!!35.0 to 39.9 percent |
| numerator | B25095_026E | Total:!!$20,000 to $34,999:!!40.0 to 49.9 percent |
| numerator | B25095_027E | Total:!!$20,000 to $34,999:!!50.0 percent or more |
| denominator | B25095_002E | Total:!!Less than $10,000: |
| denominator | B25095_011E | Total:!!$10,000 to $19,999: |
| denominator | B25095_020E | Total:!!$20,000 to $34,999: |
| subtracted from denominator | B25095_010E | Total:!!Less than $10,000:!!Not computed |
| subtracted from denominator | B25095_019E | Total:!!$10,000 to $19,999:!!Not computed |
| subtracted from denominator | B25095_028E | Total:!!$20,000 to $34,999:!!Not computed |

**`HOU_OWN30P_INC_35_74`**

| role | cell | Census label |
|---|---|---|
| numerator | B25095_033E | Total:!!$35,000 to $49,999:!!30.0 to 34.9 percent |
| numerator | B25095_034E | Total:!!$35,000 to $49,999:!!35.0 to 39.9 percent |
| numerator | B25095_035E | Total:!!$35,000 to $49,999:!!40.0 to 49.9 percent |
| numerator | B25095_036E | Total:!!$35,000 to $49,999:!!50.0 percent or more |
| numerator | B25095_042E | Total:!!$50,000 to $74,999:!!30.0 to 34.9 percent |
| numerator | B25095_043E | Total:!!$50,000 to $74,999:!!35.0 to 39.9 percent |
| numerator | B25095_044E | Total:!!$50,000 to $74,999:!!40.0 to 49.9 percent |
| numerator | B25095_045E | Total:!!$50,000 to $74,999:!!50.0 percent or more |
| denominator | B25095_029E | Total:!!$35,000 to $49,999: |
| denominator | B25095_038E | Total:!!$50,000 to $74,999: |
| subtracted from denominator | B25095_037E | Total:!!$35,000 to $49,999:!!Not computed |
| subtracted from denominator | B25095_046E | Total:!!$50,000 to $74,999:!!Not computed |

**`HOU_SVI_HBURD`**

| role | cell | Census label |
|---|---|---|
| numerator | B25106_006E | Total:!!Owner-occupied housing units:!!Less than $20,000:!!30 percent or more |
| numerator | B25106_010E | Total:!!Owner-occupied housing units:!!$20,000 to $34,999:!!30 percent or more |
| numerator | B25106_014E | Total:!!Owner-occupied housing units:!!$35,000 to $49,999:!!30 percent or more |
| numerator | B25106_018E | Total:!!Owner-occupied housing units:!!$50,000 to $74,999:!!30 percent or more |
| numerator | B25106_028E | Total:!!Renter-occupied housing units:!!Less than $20,000:!!30 percent or more |
| numerator | B25106_032E | Total:!!Renter-occupied housing units:!!$20,000 to $34,999:!!30 percent or more |
| numerator | B25106_036E | Total:!!Renter-occupied housing units:!!$35,000 to $49,999:!!30 percent or more |
| numerator | B25106_040E | Total:!!Renter-occupied housing units:!!$50,000 to $74,999:!!30 percent or more |
| denominator | B25106_001E | Total: |

**`HOU_HBURD75_DETAIL`**

| role | cell | Census label |
|---|---|---|
| numerator | B25074_006E | Total:!!Less than $10,000:!!30.0 to 34.9 percent |
| numerator | B25074_007E | Total:!!Less than $10,000:!!35.0 to 39.9 percent |
| numerator | B25074_008E | Total:!!Less than $10,000:!!40.0 to 49.9 percent |
| numerator | B25074_009E | Total:!!Less than $10,000:!!50.0 percent or more |
| numerator | B25074_015E | Total:!!$10,000 to $19,999:!!30.0 to 34.9 percent |
| numerator | B25074_016E | Total:!!$10,000 to $19,999:!!35.0 to 39.9 percent |
| numerator | B25074_017E | Total:!!$10,000 to $19,999:!!40.0 to 49.9 percent |
| numerator | B25074_018E | Total:!!$10,000 to $19,999:!!50.0 percent or more |
| numerator | B25074_024E | Total:!!$20,000 to $34,999:!!30.0 to 34.9 percent |
| numerator | B25074_025E | Total:!!$20,000 to $34,999:!!35.0 to 39.9 percent |
| numerator | B25074_026E | Total:!!$20,000 to $34,999:!!40.0 to 49.9 percent |
| numerator | B25074_027E | Total:!!$20,000 to $34,999:!!50.0 percent or more |
| numerator | B25074_033E | Total:!!$35,000 to $49,999:!!30.0 to 34.9 percent |
| numerator | B25074_034E | Total:!!$35,000 to $49,999:!!35.0 to 39.9 percent |
| numerator | B25074_035E | Total:!!$35,000 to $49,999:!!40.0 to 49.9 percent |
| numerator | B25074_036E | Total:!!$35,000 to $49,999:!!50.0 percent or more |
| numerator | B25074_042E | Total:!!$50,000 to $74,999:!!30.0 to 34.9 percent |
| numerator | B25074_043E | Total:!!$50,000 to $74,999:!!35.0 to 39.9 percent |
| numerator | B25074_044E | Total:!!$50,000 to $74,999:!!40.0 to 49.9 percent |
| numerator | B25074_045E | Total:!!$50,000 to $74,999:!!50.0 percent or more |
| numerator | B25095_006E | Total:!!Less than $10,000:!!30.0 to 34.9 percent |
| numerator | B25095_007E | Total:!!Less than $10,000:!!35.0 to 39.9 percent |
| numerator | B25095_008E | Total:!!Less than $10,000:!!40.0 to 49.9 percent |
| numerator | B25095_009E | Total:!!Less than $10,000:!!50.0 percent or more |
| numerator | B25095_015E | Total:!!$10,000 to $19,999:!!30.0 to 34.9 percent |
| numerator | B25095_016E | Total:!!$10,000 to $19,999:!!35.0 to 39.9 percent |
| numerator | B25095_017E | Total:!!$10,000 to $19,999:!!40.0 to 49.9 percent |
| numerator | B25095_018E | Total:!!$10,000 to $19,999:!!50.0 percent or more |
| numerator | B25095_024E | Total:!!$20,000 to $34,999:!!30.0 to 34.9 percent |
| numerator | B25095_025E | Total:!!$20,000 to $34,999:!!35.0 to 39.9 percent |
| numerator | B25095_026E | Total:!!$20,000 to $34,999:!!40.0 to 49.9 percent |
| numerator | B25095_027E | Total:!!$20,000 to $34,999:!!50.0 percent or more |
| numerator | B25095_033E | Total:!!$35,000 to $49,999:!!30.0 to 34.9 percent |
| numerator | B25095_034E | Total:!!$35,000 to $49,999:!!35.0 to 39.9 percent |
| numerator | B25095_035E | Total:!!$35,000 to $49,999:!!40.0 to 49.9 percent |
| numerator | B25095_036E | Total:!!$35,000 to $49,999:!!50.0 percent or more |
| numerator | B25095_042E | Total:!!$50,000 to $74,999:!!30.0 to 34.9 percent |
| numerator | B25095_043E | Total:!!$50,000 to $74,999:!!35.0 to 39.9 percent |
| numerator | B25095_044E | Total:!!$50,000 to $74,999:!!40.0 to 49.9 percent |
| numerator | B25095_045E | Total:!!$50,000 to $74,999:!!50.0 percent or more |
| denominator | B25003_001E | Total: |

**`HOU_SVI_HBURD_COND`**

| role | cell | Census label |
|---|---|---|
| numerator | B25074_006E | Total:!!Less than $10,000:!!30.0 to 34.9 percent |
| numerator | B25074_007E | Total:!!Less than $10,000:!!35.0 to 39.9 percent |
| numerator | B25074_008E | Total:!!Less than $10,000:!!40.0 to 49.9 percent |
| numerator | B25074_009E | Total:!!Less than $10,000:!!50.0 percent or more |
| numerator | B25074_015E | Total:!!$10,000 to $19,999:!!30.0 to 34.9 percent |
| numerator | B25074_016E | Total:!!$10,000 to $19,999:!!35.0 to 39.9 percent |
| numerator | B25074_017E | Total:!!$10,000 to $19,999:!!40.0 to 49.9 percent |
| numerator | B25074_018E | Total:!!$10,000 to $19,999:!!50.0 percent or more |
| numerator | B25074_024E | Total:!!$20,000 to $34,999:!!30.0 to 34.9 percent |
| numerator | B25074_025E | Total:!!$20,000 to $34,999:!!35.0 to 39.9 percent |
| numerator | B25074_026E | Total:!!$20,000 to $34,999:!!40.0 to 49.9 percent |
| numerator | B25074_027E | Total:!!$20,000 to $34,999:!!50.0 percent or more |
| numerator | B25074_033E | Total:!!$35,000 to $49,999:!!30.0 to 34.9 percent |
| numerator | B25074_034E | Total:!!$35,000 to $49,999:!!35.0 to 39.9 percent |
| numerator | B25074_035E | Total:!!$35,000 to $49,999:!!40.0 to 49.9 percent |
| numerator | B25074_036E | Total:!!$35,000 to $49,999:!!50.0 percent or more |
| numerator | B25074_042E | Total:!!$50,000 to $74,999:!!30.0 to 34.9 percent |
| numerator | B25074_043E | Total:!!$50,000 to $74,999:!!35.0 to 39.9 percent |
| numerator | B25074_044E | Total:!!$50,000 to $74,999:!!40.0 to 49.9 percent |
| numerator | B25074_045E | Total:!!$50,000 to $74,999:!!50.0 percent or more |
| numerator | B25095_006E | Total:!!Less than $10,000:!!30.0 to 34.9 percent |
| numerator | B25095_007E | Total:!!Less than $10,000:!!35.0 to 39.9 percent |
| numerator | B25095_008E | Total:!!Less than $10,000:!!40.0 to 49.9 percent |
| numerator | B25095_009E | Total:!!Less than $10,000:!!50.0 percent or more |
| numerator | B25095_015E | Total:!!$10,000 to $19,999:!!30.0 to 34.9 percent |
| numerator | B25095_016E | Total:!!$10,000 to $19,999:!!35.0 to 39.9 percent |
| numerator | B25095_017E | Total:!!$10,000 to $19,999:!!40.0 to 49.9 percent |
| numerator | B25095_018E | Total:!!$10,000 to $19,999:!!50.0 percent or more |
| numerator | B25095_024E | Total:!!$20,000 to $34,999:!!30.0 to 34.9 percent |
| numerator | B25095_025E | Total:!!$20,000 to $34,999:!!35.0 to 39.9 percent |
| numerator | B25095_026E | Total:!!$20,000 to $34,999:!!40.0 to 49.9 percent |
| numerator | B25095_027E | Total:!!$20,000 to $34,999:!!50.0 percent or more |
| numerator | B25095_033E | Total:!!$35,000 to $49,999:!!30.0 to 34.9 percent |
| numerator | B25095_034E | Total:!!$35,000 to $49,999:!!35.0 to 39.9 percent |
| numerator | B25095_035E | Total:!!$35,000 to $49,999:!!40.0 to 49.9 percent |
| numerator | B25095_036E | Total:!!$35,000 to $49,999:!!50.0 percent or more |
| numerator | B25095_042E | Total:!!$50,000 to $74,999:!!30.0 to 34.9 percent |
| numerator | B25095_043E | Total:!!$50,000 to $74,999:!!35.0 to 39.9 percent |
| numerator | B25095_044E | Total:!!$50,000 to $74,999:!!40.0 to 49.9 percent |
| numerator | B25095_045E | Total:!!$50,000 to $74,999:!!50.0 percent or more |
| denominator | B25074_002E | Total:!!Less than $10,000: |
| denominator | B25074_011E | Total:!!$10,000 to $19,999: |
| denominator | B25074_020E | Total:!!$20,000 to $34,999: |
| denominator | B25074_029E | Total:!!$35,000 to $49,999: |
| denominator | B25074_038E | Total:!!$50,000 to $74,999: |
| denominator | B25095_002E | Total:!!Less than $10,000: |
| denominator | B25095_011E | Total:!!$10,000 to $19,999: |
| denominator | B25095_020E | Total:!!$20,000 to $34,999: |
| denominator | B25095_029E | Total:!!$35,000 to $49,999: |
| denominator | B25095_038E | Total:!!$50,000 to $74,999: |
| subtracted from denominator | B25074_010E | Total:!!Less than $10,000:!!Not computed |
| subtracted from denominator | B25074_019E | Total:!!$10,000 to $19,999:!!Not computed |
| subtracted from denominator | B25074_028E | Total:!!$20,000 to $34,999:!!Not computed |
| subtracted from denominator | B25074_037E | Total:!!$35,000 to $49,999:!!Not computed |
| subtracted from denominator | B25074_046E | Total:!!$50,000 to $74,999:!!Not computed |
| subtracted from denominator | B25095_010E | Total:!!Less than $10,000:!!Not computed |
| subtracted from denominator | B25095_019E | Total:!!$10,000 to $19,999:!!Not computed |
| subtracted from denominator | B25095_028E | Total:!!$20,000 to $34,999:!!Not computed |
| subtracted from denominator | B25095_037E | Total:!!$35,000 to $49,999:!!Not computed |
| subtracted from denominator | B25095_046E | Total:!!$50,000 to $74,999:!!Not computed |

**`HOU_MUNIT10`**

| role | cell | Census label |
|---|---|---|
| numerator | B25024_007E | Total:!!10 to 19 |
| numerator | B25024_008E | Total:!!20 to 49 |
| numerator | B25024_009E | Total:!!50 or more |
| denominator | B25024_001E | Total: |

**`HOU_NOPHONE`**

| role | cell | Census label |
|---|---|---|
| numerator | B25043_008E | Total:!!Owner occupied:!!No telephone service available:!!Householder 15 to 34 years |
| numerator | B25043_009E | Total:!!Owner occupied:!!No telephone service available:!!Householder 35 to 64 years |
| numerator | B25043_010E | Total:!!Owner occupied:!!No telephone service available:!!Householder 65 years and over |
| numerator | B25043_017E | Total:!!Renter occupied:!!No telephone service available:!!Householder 15 to 34 years |
| numerator | B25043_018E | Total:!!Renter occupied:!!No telephone service available:!!Householder 35 to 64 years |
| numerator | B25043_019E | Total:!!Renter occupied:!!No telephone service available:!!Householder 65 years and over |
| denominator | B25043_001E | Total: |

**`HOU_NOHEAT`**

| role | cell | Census label |
|---|---|---|
| numerator | B25040_010E | Total:!!No fuel used |
| denominator | B25040_001E | Total: |

## 3. Part A: results for every set

Criteria (addendum A.5, applied to each set as the whole component): (1) k >= 3; (2) parallel analysis retains exactly one factor; (3) every one-factor ML loading positive and >= 0.40; (4) no boundary (Heywood) solution; (5) Tucker congruence >= 0.95 across the four census regions and urban/rural; (6) |r| < 0.85 with the Income and Transportation domain scores and VIF < 5. 'raw' uses the indicators as measured (z-scored); 'rank' uses national percentile ranks. A set passes if it passes every criterion on either run.

### 3.1 Decision table (pass on raw or rank)

| test | set | sensitivity_of | raw | rank | decision | basis |
|---|---|---|---|---|---|---|
| A_cost | C1_severe |  | FAIL | FAIL | FAIL |  |
| A_cost | C1x_severe_crowd | C1_severe | FAIL | FAIL | FAIL |  |
| A_cost | C2_burdened30 |  | FAIL | FAIL | FAIL |  |
| A_cost | C2x_burdened30_crowd | C2_burdened30 | FAIL | FAIL | FAIL |  |
| A_cost | C3_lowincome |  | FAIL | PASS | PASS | rank only |
| A_cost | C4_median |  | FAIL | FAIL | FAIL |  |
| B_conditions | D1_conditions_core |  | FAIL | FAIL | FAIL |  |
| B_conditions | D2_conditions_facil |  | FAIL | FAIL | FAIL |  |
| B_conditions | D2m_facil_max | D2_conditions_facil | FAIL | FAIL | FAIL |  |
| B_conditions | D3_conditions_extended |  | FAIL | FAIL | FAIL |  |
| B_conditions | D4_conditions_nocrowd | D2_conditions_facil | FAIL | FAIL | FAIL |  |
| C_svi | S1_svi |  | FAIL | FAIL | FAIL |  |
| C_svi | S2_svi_cond | S1_svi | FAIL | FAIL | FAIL |  |
| C_svi | S3_svi_detail | S1_svi | FAIL | FAIL | FAIL |  |

### 3.2 Per-criterion lines

#### Test A (cost pillar)

Sets: `C1_severe` = HOU_RENT50, HOU_OWN50_MORT, HOU_OWN50_NOMORT; `C2_burdened30` = HOU_RENT30P, HOU_OWN30P_MORT, HOU_OWN30P_NOMORT; `C3_lowincome` = HOU_RENT30P_INC_LT35, HOU_RENT30P_INC_35_74, HOU_OWN30P_INC_LT35, HOU_OWN30P_INC_35_74; `C4_median` = HOU_RENT_MEDBURDEN, HOU_OWN_MEDBURDEN_MORT, HOU_OWN_MEDBURDEN_NOMORT; `C1x_severe_crowd` = HOU_RENT50, HOU_OWN50_MORT, HOU_OWN50_NOMORT, HOU_CROWD; `C2x_burdened30_crowd` = HOU_RENT30P, HOU_OWN30P_MORT, HOU_OWN30P_NOMORT, HOU_CROWD

| set | run | k | n_fit | parallel factors | min ML loading | min Tucker | max /r/ income/transport | VIF | c1 k | c2 one factor | c3 loadings >= .40 | c4 no boundary | c5 Tucker | c6 redundancy | result |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1_severe | raw | 3 | 81625 | 1 | 0.253 | 0.972 | 0.320 | 1.165 | pass | pass | **fail** | pass | pass | pass | FAIL |
| C1_severe | rank | 3 | 81625 | 1 | 0.183 | 0.956 | 0.264 | 1.099 | pass | pass | **fail** | pass | pass | pass | FAIL |
| C2_burdened30 | raw | 3 | 81625 | 1 | 0.286 | 0.984 | 0.329 | 1.178 | pass | pass | **fail** | pass | pass | pass | FAIL |
| C2_burdened30 | rank | 3 | 81625 | 1 | 0.238 | 0.983 | 0.298 | 1.133 | pass | pass | **fail** | pass | pass | pass | FAIL |
| C3_lowincome | raw | 4 | 71116 | 1 | 0.313 | 0.987 | 0.329 | 1.160 | pass | pass | **fail** | pass | pass | pass | FAIL |
| C3_lowincome | rank | 4 | 71116 | 1 | 0.401 | 0.985 | 0.366 | 1.207 | pass | pass | pass | pass | pass | pass | PASS |
| C4_median | raw | 3 | 77731 | 1 | 0.298 | 0.979 | 0.333 | 1.193 | pass | pass | **fail** | pass | pass | pass | FAIL |
| C4_median | rank | 3 | 77731 | 1 | 0.321 | 0.976 | 0.304 | 1.149 | pass | pass | **fail** | pass | pass | pass | FAIL |
| C1x_severe_crowd | raw | 4 | 81625 | 1 | 0.209 | 0.943 | 0.378 | 1.247 | pass | pass | **fail** | pass | **fail** | pass | FAIL |
| C1x_severe_crowd | rank | 4 | 81625 | 2 | 0.142 | 0.867 | 0.355 | 1.180 | pass | **fail** | **fail** | pass | **fail** | pass | FAIL |
| C2x_burdened30_crowd | raw | 4 | 81625 | 1 | 0.255 | 0.942 | 0.378 | 1.253 | pass | pass | **fail** | pass | **fail** | pass | FAIL |
| C2x_burdened30_crowd | rank | 4 | 81625 | 1 | 0.207 | 0.922 | 0.364 | 1.212 | pass | pass | **fail** | pass | **fail** | pass | FAIL |

Where criteria 3 to 5 fail, the specific variables or groups are:

- `C1_severe` (raw): c3_loadings: FAIL (min 0.25: HOU_RENT50, HOU_OWN50_NOMORT)
- `C1_severe` (rank): c3_loadings: FAIL (min 0.18: HOU_RENT50, HOU_OWN50_NOMORT)
- `C2_burdened30` (raw): c3_loadings: FAIL (min 0.29: HOU_RENT30P, HOU_OWN30P_NOMORT)
- `C2_burdened30` (rank): c3_loadings: FAIL (min 0.24: HOU_RENT30P, HOU_OWN30P_NOMORT)
- `C3_lowincome` (raw): c3_loadings: FAIL (min 0.31: HOU_RENT30P_INC_LT35)
- `C4_median` (raw): c3_loadings: FAIL (min 0.30: HOU_RENT_MEDBURDEN, HOU_OWN_MEDBURDEN_NOMORT)
- `C4_median` (rank): c3_loadings: FAIL (min 0.32: HOU_RENT_MEDBURDEN, HOU_OWN_MEDBURDEN_NOMORT)
- `C1x_severe_crowd` (raw): c3_loadings: FAIL (min 0.21: HOU_RENT50, HOU_OWN50_NOMORT, HOU_CROWD); c5_tucker: FAIL (min 0.943)
- `C1x_severe_crowd` (rank): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min 0.14: HOU_RENT50, HOU_OWN50_NOMORT, HOU_CROWD); c5_tucker: FAIL (min 0.867)
- `C2x_burdened30_crowd` (raw): c3_loadings: FAIL (min 0.26: HOU_RENT30P, HOU_OWN30P_NOMORT); c5_tucker: FAIL (min 0.942)
- `C2x_burdened30_crowd` (rank): c3_loadings: FAIL (min 0.21: HOU_RENT30P, HOU_OWN30P_NOMORT, HOU_CROWD); c5_tucker: FAIL (min 0.922)

Exclusions (tracts with any missing indicator, among the 82,911 composite-eligible tracts):

| set | n_complete | n_lost | share_lost | pop_share_lost | urban_share_lost | urban_share_base | flag |
|---|---|---|---|---|---|---|---|
| C1_severe | 81390 | 1521 | 0.018 | 0.015 | 0.926 | 0.805 |  |
| C2_burdened30 | 81390 | 1521 | 0.018 | 0.015 | 0.926 | 0.805 |  |
| C3_lowincome | 70938 | 11973 | 0.144 | 0.138 | 0.903 | 0.805 | **> 10%** |
| C4_median | 77566 | 5345 | 0.064 | 0.053 | 0.903 | 0.805 |  |
| C1x_severe_crowd | 81390 | 1521 | 0.018 | 0.015 | 0.926 | 0.805 |  |
| C2x_burdened30_crowd | 81390 | 1521 | 0.018 | 0.015 | 0.926 | 0.805 |  |

Missing-indicator counts by variable (where the loss comes from): `reports/B2_tables/partA_exclusions.csv`.

#### Test B (conditions pillar)

Sets: `D1_conditions_core` = HOU_PLUMB, HOU_KITCH, HOU_MOBILE, HOU_PRE1980, HOU_CROWD; `D2_conditions_facil` = HOU_FACIL_SUM, HOU_MOBILE, HOU_PRE1980, HOU_CROWD; `D3_conditions_extended` = HOU_FACIL_SUM, HOU_MOBILE, HOU_PRE1980, HOU_CROWD, HOU_NOPHONE, HOU_NOHEAT; `D4_conditions_nocrowd` = HOU_FACIL_SUM, HOU_MOBILE, HOU_PRE1980; `D2m_facil_max` = HOU_FACIL_MAX, HOU_MOBILE, HOU_PRE1980, HOU_CROWD

| set | run | k | n_fit | parallel factors | min ML loading | min Tucker | max /r/ income/transport | VIF | c1 k | c2 one factor | c3 loadings >= .40 | c4 no boundary | c5 Tucker | c6 redundancy | result |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D1_conditions_core | raw | 5 | 83359 | 2 | -0.001 | 0.930 | 0.484 | 1.321 | pass | **fail** | **fail** | **fail** | **fail** | pass | FAIL |
| D1_conditions_core | rank | 5 | 83359 | 2 | 0.026 | 0.951 | 0.454 | 1.264 | pass | **fail** | **fail** | pass | pass | pass | FAIL |
| D2_conditions_facil | raw | 4 | 83359 | 2 | -0.219 | -0.492 | 0.485 | 1.332 | pass | **fail** | **fail** | **fail** | **fail** | pass | FAIL |
| D2_conditions_facil | rank | 4 | 83359 | 2 | -0.238 | -0.613 | 0.460 | 1.276 | pass | **fail** | **fail** | **fail** | **fail** | pass | FAIL |
| D3_conditions_extended | raw | 6 | 83359 | 3 | -0.066 | -0.083 | 0.448 | 1.283 | pass | **fail** | **fail** | pass | **fail** | pass | FAIL |
| D3_conditions_extended | rank | 6 | 83359 | 3 | 0.047 | -0.046 | 0.434 | 1.252 | pass | **fail** | **fail** | **fail** | **fail** | pass | FAIL |
| D4_conditions_nocrowd | raw | 3 | 83383 | 2 | -0.218 | -0.838 | 0.421 | 1.217 | pass | **fail** | **fail** | **fail** | **fail** | pass | FAIL |
| D4_conditions_nocrowd | rank | 3 | 83383 | 2 | -0.237 | 0.415 | 0.388 | 1.178 | pass | **fail** | **fail** | **fail** | **fail** | pass | FAIL |
| D2m_facil_max | raw | 4 | 83359 | 2 | -0.219 | -0.545 | 0.486 | 1.332 | pass | **fail** | **fail** | **fail** | **fail** | pass | FAIL |
| D2m_facil_max | rank | 4 | 83359 | 2 | -0.238 | -0.516 | 0.461 | 1.278 | pass | **fail** | **fail** | **fail** | **fail** | pass | FAIL |

Where criteria 3 to 5 fail, the specific variables or groups are:

- `D1_conditions_core` (raw): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.00: HOU_MOBILE, HOU_PRE1980, HOU_CROWD); c4_no_boundary: FAIL (boundary solution); c5_tucker: FAIL (min 0.930)
- `D1_conditions_core` (rank): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min 0.03: HOU_MOBILE, HOU_PRE1980, HOU_CROWD)
- `D2_conditions_facil` (raw): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.22: HOU_FACIL_SUM, HOU_PRE1980, HOU_CROWD); c4_no_boundary: FAIL (boundary solution); c5_tucker: FAIL (min -0.492)
- `D2_conditions_facil` (rank): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.24: HOU_FACIL_SUM, HOU_PRE1980, HOU_CROWD); c4_no_boundary: FAIL (boundary solution); c5_tucker: FAIL (min -0.613)
- `D3_conditions_extended` (raw): c2_one_factor: FAIL (3 factors); c3_loadings: FAIL (min -0.07: HOU_FACIL_SUM, HOU_MOBILE, HOU_PRE1980, HOU_NOPHONE); c5_tucker: FAIL (min -0.083)
- `D3_conditions_extended` (rank): c2_one_factor: FAIL (3 factors); c3_loadings: FAIL (min 0.05: HOU_MOBILE, HOU_PRE1980, HOU_CROWD, HOU_NOPHONE, HOU_NOHEAT); c4_no_boundary: FAIL (boundary solution); c5_tucker: FAIL (min -0.046)
- `D4_conditions_nocrowd` (raw): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.22: HOU_FACIL_SUM, HOU_PRE1980); c4_no_boundary: FAIL (boundary solution); c5_tucker: FAIL (min -0.838)
- `D4_conditions_nocrowd` (rank): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.24: HOU_FACIL_SUM, HOU_PRE1980); c4_no_boundary: FAIL (boundary solution); c5_tucker: FAIL (min 0.415)
- `D2m_facil_max` (raw): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.22: HOU_FACIL_MAX, HOU_PRE1980, HOU_CROWD); c4_no_boundary: FAIL (boundary solution); c5_tucker: FAIL (min -0.545)
- `D2m_facil_max` (rank): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.24: HOU_FACIL_MAX, HOU_PRE1980, HOU_CROWD); c4_no_boundary: FAIL (boundary solution); c5_tucker: FAIL (min -0.516)

Exclusions (tracts with any missing indicator, among the 82,911 composite-eligible tracts):

| set | n_complete | n_lost | share_lost | pop_share_lost | urban_share_lost | urban_share_base | flag |
|---|---|---|---|---|---|---|---|
| D1_conditions_core | 82911 | 0 | 0.000 | 0.000 |  | 0.805 |  |
| D2_conditions_facil | 82911 | 0 | 0.000 | 0.000 |  | 0.805 |  |
| D3_conditions_extended | 82911 | 0 | 0.000 | 0.000 |  | 0.805 |  |
| D4_conditions_nocrowd | 82911 | 0 | 0.000 | 0.000 |  | 0.805 |  |
| D2m_facil_max | 82911 | 0 | 0.000 | 0.000 |  | 0.805 |  |

#### Test C (SVI-style)

Sets: `S1_svi` = HOU_SVI_HBURD, HOU_MUNIT10, HOU_MOBILE, HOU_CROWD; `S2_svi_cond` = HOU_SVI_HBURD_COND, HOU_MUNIT10, HOU_MOBILE, HOU_CROWD; `S3_svi_detail` = HOU_HBURD75_DETAIL, HOU_MUNIT10, HOU_MOBILE, HOU_CROWD

| set | run | k | n_fit | parallel factors | min ML loading | min Tucker | max /r/ income/transport | VIF | c1 k | c2 one factor | c3 loadings >= .40 | c4 no boundary | c5 Tucker | c6 redundancy | result |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1_svi | raw | 4 | 83359 | 2 | -0.236 | 0.802 | 0.548 | 1.513 | pass | **fail** | **fail** | pass | **fail** | pass | FAIL |
| S1_svi | rank | 4 | 83359 | 2 | -0.398 | 0.844 | 0.551 | 1.453 | pass | **fail** | **fail** | pass | **fail** | pass | FAIL |
| S2_svi_cond | raw | 4 | 83269 | 1 | -0.497 | 0.933 | 0.326 | 1.159 | pass | pass | **fail** | pass | **fail** | pass | FAIL |
| S2_svi_cond | rank | 4 | 83269 | 2 | -0.642 | 0.918 | 0.237 | 1.104 | pass | **fail** | **fail** | pass | **fail** | pass | FAIL |
| S3_svi_detail | raw | 4 | 83359 | 2 | -0.236 | 0.802 | 0.548 | 1.513 | pass | **fail** | **fail** | pass | **fail** | pass | FAIL |
| S3_svi_detail | rank | 4 | 83359 | 2 | -0.398 | 0.844 | 0.551 | 1.453 | pass | **fail** | **fail** | pass | **fail** | pass | FAIL |

Where criteria 3 to 5 fail, the specific variables or groups are:

- `S1_svi` (raw): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.24: HOU_MOBILE); c5_tucker: FAIL (min 0.802)
- `S1_svi` (rank): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.40: HOU_MOBILE, HOU_CROWD); c5_tucker: FAIL (min 0.844)
- `S2_svi_cond` (raw): c3_loadings: FAIL (min -0.50: HOU_MOBILE, HOU_CROWD); c5_tucker: FAIL (min 0.933)
- `S2_svi_cond` (rank): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.64: HOU_MOBILE, HOU_CROWD); c5_tucker: FAIL (min 0.918)
- `S3_svi_detail` (raw): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.24: HOU_MOBILE); c5_tucker: FAIL (min 0.802)
- `S3_svi_detail` (rank): c2_one_factor: FAIL (2 factors); c3_loadings: FAIL (min -0.40: HOU_MOBILE, HOU_CROWD); c5_tucker: FAIL (min 0.844)

Exclusions (tracts with any missing indicator, among the 82,911 composite-eligible tracts):

| set | n_complete | n_lost | share_lost | pop_share_lost | urban_share_lost | urban_share_base | flag |
|---|---|---|---|---|---|---|---|
| S1_svi | 82911 | 0 | 0.000 | 0.000 |  | 0.805 |  |
| S2_svi_cond | 82894 | 17 | 0.000 | 0.000 | 0.765 | 0.805 |  |
| S3_svi_detail | 82911 | 0 | 0.000 | 0.000 |  | 0.805 |  |

![Smallest loading per set](B2_figures/partA_min_loading.png)

### 3.3 Reading Part A

- **Cost sets on all households (C1, C2, C4)** are one-factor but weak: their smallest loadings are 0.18 to 0.32 (raw and rank), always for the renter and no-mortgage-owner variables. Renter, mortgaged-owner and no-mortgage-owner burden are only weakly related at the tract level, so there is no strong common cost factor across tenure.
- **C1x/C2x** (adding crowding) fail on Tucker congruence; crowding does not behave like a cost indicator.
- **Conditions sets (D1 to D4)** do not form one factor: two or three factors, boundary solutions in most, and negative loadings for `HOU_PRE1980` and `HOU_FACIL_SUM`/`HOU_FACIL_MAX` (consistent with older stock being common outside the most deprived tracts; not tested here). Tucker congruence is below 0.95, and even negative, for several of them.
- **SVI-style sets (S1 to S3)** have two factors and a negative `HOU_MOBILE` loading (mobile homes are concentrated in rural areas; not tested further); the SVI burden variable includes household income in its definition and is distinct from the conditions items.
- Sets with exactly three variables (C1, C2, C4, D4) are exactly identified for one factor, so the one-factor model is a rotation of the correlation matrix, not a test; `c2_one_factor` is then trivially passed. I report the loadings regardless; they are what criterion 3 checks.

## 4. The one passing set: `C3_lowincome` (rank run)

Variables: cost-burden (30% or more) shares within four disjoint groups: renters with household income under $35,000, renters $35,000 to $74,999, owners under $35,000, owners $35,000 to $74,999 (the SVI-style numerator split by tenure and income, from `B25074` and `B25095`; groups with no computed burden excluded from both numerator and denominator).

| run | variable | pca_loading | efa_ml_loading | communality | vif | kmo_var |
|---|---|---|---|---|---|---|
| raw | HOU_RENT30P_INC_LT35 | 0.481 | 0.313 | 0.098 | 1.077 | 0.752 |
| raw | HOU_RENT30P_INC_35_74 | 0.773 | 0.663 | 0.440 | 1.344 | 0.671 |
| raw | HOU_OWN30P_INC_LT35 | 0.707 | 0.555 | 0.308 | 1.241 | 0.712 |
| raw | HOU_OWN30P_INC_35_74 | 0.763 | 0.662 | 0.439 | 1.341 | 0.665 |
| rank | HOU_RENT30P_INC_LT35 | 0.566 | 0.401 | 0.161 | 1.135 | 0.762 |
| rank | HOU_RENT30P_INC_35_74 | 0.776 | 0.673 | 0.454 | 1.393 | 0.699 |
| rank | HOU_OWN30P_INC_LT35 | 0.718 | 0.589 | 0.347 | 1.298 | 0.722 |
| rank | HOU_OWN30P_INC_35_74 | 0.767 | 0.674 | 0.455 | 1.389 | 0.695 |

Correlation of the candidate score with the held-fixed domains and the Phase 3 housing core (`reference_housing`):

| run | method | domain | n | pearson | spearman |
|---|---|---|---|---|---|
| raw | equal_weight_z | income | 70938 | -0.316 | -0.337 |
| raw | equal_weight_z | transportation | 71116 | 0.149 | 0.127 |
| raw | equal_weight_z | reference_housing | 71116 | -0.358 | -0.362 |
| raw | pca | income | 70938 | -0.324 | -0.340 |
| raw | pca | transportation | 71116 | 0.163 | 0.136 |
| raw | pca | reference_housing | 71116 | -0.364 | -0.368 |
| raw | efa | income | 70938 | -0.329 | -0.342 |
| raw | efa | transportation | 71116 | 0.176 | 0.146 |
| raw | efa | reference_housing | 71116 | -0.362 | -0.368 |
| rank | equal_weight_z | income | 70938 | -0.366 | -0.382 |
| rank | equal_weight_z | transportation | 71116 | 0.140 | 0.116 |
| rank | equal_weight_z | reference_housing | 71116 | -0.370 | -0.380 |
| rank | pca | income | 70938 | -0.364 | -0.378 |
| rank | pca | transportation | 71116 | 0.150 | 0.125 |
| rank | pca | reference_housing | 71116 | -0.373 | -0.383 |
| rank | efa | income | 70938 | -0.358 | -0.371 |
| rank | efa | transportation | 71116 | 0.162 | 0.137 |
| rank | efa | reference_housing | 71116 | -0.374 | -0.381 |

Tucker congruence by group:

| run | group_type | group | n | tucker_pca | tucker_efa_ml |
|---|---|---|---|---|---|
| raw | region | Midwest | 16443 | 0.997 | 0.994 |
| raw | region | Northeast | 11994 | 0.994 | 0.992 |
| raw | region | South | 27135 | 1.000 | 0.998 |
| raw | region | West | 15544 | 0.998 | 0.987 |
| raw | urban_rural | rural | 15037 | 0.998 | 0.994 |
| raw | urban_rural | urban | 56079 | 0.998 | 0.994 |
| rank | region | Midwest | 16443 | 0.997 | 0.993 |
| rank | region | Northeast | 11994 | 0.996 | 0.991 |
| rank | region | South | 27135 | 1.000 | 0.999 |
| rank | region | West | 15544 | 0.998 | 0.985 |
| rank | urban_rural | rural | 15037 | 0.999 | 0.995 |
| rank | urban_rural | urban | 56079 | 0.999 | 0.995 |

Method agreement (Spearman between scores from each construction method, rank run):

| a | efa | efa_bartlett | efa_pa | equal_weight_rank | equal_weight_z | pca |
|---|---|---|---|---|---|---|
| efa | 1.000 | 1.000 | 1.000 | 0.986 | 0.982 | 0.993 |
| efa_bartlett | 1.000 | 1.000 | 1.000 | 0.986 | 0.982 | 0.993 |
| efa_pa | 1.000 | 1.000 | 1.000 | 0.984 | 0.980 | 0.992 |
| equal_weight_rank | 0.986 | 0.986 | 0.984 | 1.000 | 1.000 | 0.999 |
| equal_weight_z | 0.982 | 0.982 | 0.980 | 1.000 | 1.000 | 0.997 |
| pca | 0.993 | 0.993 | 0.992 | 0.999 | 0.997 | 1.000 |

The full method-agreement tables (Spearman, weighted kappa, quintile change, top-decile overlap) for every set are in `reports/B2_tables/partA_method_agreement.csv`.

## 5. Decision logic (A.6) and concerns with `C3_lowincome`

- Test A has one passing set (`C3_lowincome`; rank run only). Test B has no passing set. Test C has no passing set.
- A.6.1 (both pillars pass: `H_GROUPED`): **no**. A.6.2 (one pillar: that pillar, renamed): **yes**, `H_COST` = `housing_cost` from `C3_lowincome`. A.6.3 (Test C pass): **no**.
- The A.7 fallback applies only if no set passes; **not triggered**. (C.1's formative criteria were therefore not applied.)
- Candidate `H_COST` is built on national percentile ranks of the four indicators with equal weights on their z-scores (EFA/PCA/equal-weight rank agree at Spearman 0.98 to 1.00 on this set). Recorded in `config/housing_3b_decisions.yaml`.

**Concerns to weigh before adopting `H_COST`:**

1. Marginal: weakest ML loading is 0.4008 against 0.40 (`HOU_RENT30P_INC_LT35`); one extra decimal of rounding flips the verdict. The raw run fails (0.31).
2. Measurement noise: mean noise share 0.71 of observed variance (disattenuation is unreliable when the ratio exceeds 1; for the renter low-income group it is 1.42). These ratios come from the ACS margins of error and the sample sizes of the income-limited groups.
3. Coverage: 14.4% of tracts (11,973) cannot be scored because at least one of the four income-limited groups has no computed burden; 13.8% of the population lives in them. This exceeds the 10% flag. The lost tracts are not a random subset: 90.3% of them are urban versus 80.5% of all composite-eligible tracts.
4. **Direction.** The score is negatively correlated with income-domain deprivation and with the four-core housing score. See Section 5.1.
5. **Multiplicity.** 28 tests on 14 sets, 8 parents; one passed on one run.

### 5.1 Direction diagnostics (descriptive, no outcomes)

Spearman correlation of each indicator with the deprivation variables of other domains (all oriented higher = more deprived):

| indicator | spearman_income_domain | spearman_INC_POV | spearman_INC_UNEMP | spearman_INC_MEDHHI_INV (higher = lower income) | spearman_transportation_domain | spearman_C1_base_housing_domain |
|---|---|---|---|---|---|---|
| HOU_RENT30P_INC_LT35 | -0.27 | -0.27 | -0.06 | -0.35 | -0.04 | -0.20 |
| HOU_RENT30P_INC_35_74 | -0.28 | -0.25 | 0.02 | -0.41 | 0.12 | -0.28 |
| HOU_OWN30P_INC_LT35 | -0.28 | -0.22 | -0.00 | -0.40 | 0.10 | -0.34 |
| HOU_OWN30P_INC_35_74 | -0.35 | -0.31 | -0.02 | -0.47 | 0.14 | -0.32 |
| HOU_PLUMB | 0.31 | 0.30 | 0.10 | 0.37 | 0.07 | 0.66 |
| HOU_KITCH | 0.32 | 0.30 | 0.12 | 0.36 | 0.09 | 0.70 |
| HOU_MOBILE | 0.19 | 0.16 | -0.04 | 0.28 | -0.02 | 0.53 |
| HOU_CROWD | 0.30 | 0.31 | 0.22 | 0.20 | 0.18 | 0.47 |

Mean of each indicator by income-domain quintile:

| income_domain_quintile | HOU_RENT30P_INC_LT35 | HOU_RENT30P_INC_35_74 | HOU_OWN30P_INC_LT35 | HOU_OWN30P_INC_35_74 |
|---|---|---|---|---|
| Q1 (least deprived income) | 0.937 | 0.714 | 0.842 | 0.524 |
| Q2 | 0.904 | 0.570 | 0.746 | 0.399 |
| Q3 | 0.891 | 0.502 | 0.702 | 0.348 |
| Q4 | 0.882 | 0.466 | 0.677 | 0.321 |
| Q5 (most deprived income) | 0.871 | 0.430 | 0.656 | 0.282 |

![Cost burden in income groups by income deprivation](B2_figures/partB_hcost_by_income_quintile.png)

![H_COST against income and four-core housing](B2_figures/partB_hcost_alignment.png)

## 6. Part B: composites and weighting

Composite = Income/Employment (equal-weight z) + Housing (candidate) + Transportation (formative, unstratified, equal-weight z). Each candidate's domains are standardized on its own complete-case sample (`C1_base`: 82,911 tracts; `H_COST`: 70,938). All comparison tables between candidates use the common intersection (70,938).

### 6.1 Importance before and after equalization

| candidate | stage | domain | importance_r2 | share | eta2_nonparametric | eta2_share |
|---|---|---|---|---|---|---|
| C1_base | nominal weights | income | 0.566 | 0.378 | 0.567 | 0.378 |
| C1_base | nominal weights | housing | 0.555 | 0.370 | 0.557 | 0.371 |
| C1_base | nominal weights | transportation | 0.377 | 0.252 | 0.378 | 0.252 |
| C1_base | importance-fitted (unrounded) | income | 0.489 | 0.333 | 0.491 | 0.334 |
| C1_base | importance-fitted (unrounded) | housing | 0.489 | 0.333 | 0.492 | 0.334 |
| C1_base | importance-fitted (unrounded) | transportation | 0.489 | 0.333 | 0.489 | 0.332 |
| C1_base | importance-fitted (rounded to 3 decimals) | income | 0.489 | 0.333 | 0.491 | 0.334 |
| C1_base | importance-fitted (rounded to 3 decimals) | housing | 0.489 | 0.334 | 0.492 | 0.335 |
| C1_base | importance-fitted (rounded to 3 decimals) | transportation | 0.489 | 0.333 | 0.488 | 0.332 |
| H_COST | nominal weights | income | 0.211 | 0.210 | 0.232 | 0.227 |
| H_COST | nominal weights | housing | 0.212 | 0.212 | 0.215 | 0.210 |
| H_COST | nominal weights | transportation | 0.579 | 0.578 | 0.577 | 0.563 |
| H_COST | importance-fitted (unrounded) | income | 0.286 | 0.333 | 0.311 | 0.351 |
| H_COST | importance-fitted (unrounded) | housing | 0.286 | 0.333 | 0.288 | 0.326 |
| H_COST | importance-fitted (unrounded) | transportation | 0.286 | 0.333 | 0.287 | 0.324 |
| H_COST | importance-fitted (rounded to 3 decimals) | income | 0.287 | 0.334 | 0.311 | 0.352 |
| H_COST | importance-fitted (rounded to 3 decimals) | housing | 0.286 | 0.332 | 0.287 | 0.325 |
| H_COST | importance-fitted (rounded to 3 decimals) | transportation | 0.286 | 0.333 | 0.287 | 0.324 |

`importance_r2` is the squared Pearson correlation of the domain with the composite; `share` is its fraction of the sum; `eta2_nonparametric` is the correlation ratio from 100 quantile bins. The two importance measures agree to within about 0.003 for `C1_base`; for `H_COST` they differ by up to about 0.025 (importance) and 0.02 (share), which suggests mild nonlinearity or heavy tails in the cost-burden indicators (not investigated further).

![Importance shares](B2_figures/partB_importance_shares.png)

### 6.2 Fitted weights (fixed at the 2020-2024 reference; three decimals)

| quantity | C1_base | H_COST |
|---|---|---|
| w_income | 0.2940 | 0.4150 |
| w_housing | 0.3060 | 0.4140 |
| w_transportation | 0.4000 | 0.1710 |
| w_unrounded_income | 0.2941 | 0.4147 |
| w_unrounded_housing | 0.3058 | 0.4143 |
| w_unrounded_transportation | 0.4002 | 0.1710 |
| max_deviation_from_equal_share_unrounded | 0.0000 | 0.0000 |
| max_deviation_rounded | 0.0002 | 0.0010 |
| within_0.01 | yes | yes |
| optimizer_objective | 0.0000 | 0.0000 |
| grid_best_objective | 0.0000 | 0.0000 |
| grid_best_weights | 0.295;0.305;0.400 | 0.415;0.415;0.170 |
| n | 82911 | 70938 |
| domain_corr_income_housing | 0.4325 | -0.3663 |
| domain_corr_income_transportation | 0.1564 | 0.1377 |
| domain_corr_housing_transportation | 0.1397 | 0.1409 |

The fitted weights come from SLSQP with several starting points and are checked against a grid search over the simplex (`optimizer_objective` and `grid_best_objective`). The effect of rounding on the shares is the difference between the 'unrounded' and 'rounded' rows above (largest deviation from 1/3 is shown as `max_deviation_rounded`).

### 6.3 Indicator-level weights

`implied_weight` = within-domain share x domain weight, for the composite as scored from the z-scored indicators; `indicator_importance_r2` is the squared correlation of the indicator with the composite.

| candidate | scheme | domain | indicator | within_domain_share | domain_weight | implied_weight | indicator_importance_r2 |
|---|---|---|---|---|---|---|---|
| C1_base | W_nominal | income | INC_UNEMP | 0.333 | 0.333 | 0.097 | 0.300 |
| C1_base | W_nominal | income | INC_MEDHHI_INV | 0.333 | 0.333 | 0.097 | 0.337 |
| C1_base | W_nominal | income | INC_POV | 0.333 | 0.333 | 0.097 | 0.452 |
| C1_base | W_nominal | housing | HOU_PLUMB | 0.250 | 0.333 | 0.093 | 0.312 |
| C1_base | W_nominal | housing | HOU_KITCH | 0.250 | 0.333 | 0.093 | 0.317 |
| C1_base | W_nominal | housing | HOU_MOBILE | 0.250 | 0.333 | 0.093 | 0.111 |
| C1_base | W_nominal | housing | HOU_CROWD | 0.250 | 0.333 | 0.093 | 0.184 |
| C1_base | W_nominal | transportation | TRN_LONG45 | 0.333 | 0.333 | 0.113 | 0.090 |
| C1_base | W_nominal | transportation | TRN_LONG60 | 0.333 | 0.333 | 0.113 | 0.159 |
| C1_base | W_nominal | transportation | TRN_NOVEH | 0.333 | 0.333 | 0.113 | 0.319 |
| C1_base | W_importance | income | INC_UNEMP | 0.333 | 0.294 | 0.085 | 0.272 |
| C1_base | W_importance | income | INC_MEDHHI_INV | 0.333 | 0.294 | 0.085 | 0.275 |
| C1_base | W_importance | income | INC_POV | 0.333 | 0.294 | 0.085 | 0.393 |
| C1_base | W_importance | housing | HOU_PLUMB | 0.250 | 0.306 | 0.085 | 0.269 |
| C1_base | W_importance | housing | HOU_KITCH | 0.250 | 0.306 | 0.085 | 0.275 |
| C1_base | W_importance | housing | HOU_MOBILE | 0.250 | 0.306 | 0.085 | 0.093 |
| C1_base | W_importance | housing | HOU_CROWD | 0.250 | 0.306 | 0.085 | 0.178 |
| C1_base | W_importance | transportation | TRN_LONG45 | 0.333 | 0.400 | 0.135 | 0.138 |
| C1_base | W_importance | transportation | TRN_LONG60 | 0.333 | 0.400 | 0.135 | 0.219 |
| C1_base | W_importance | transportation | TRN_NOVEH | 0.333 | 0.400 | 0.135 | 0.357 |
| H_COST | W_nominal | income | INC_UNEMP | 0.333 | 0.333 | 0.104 | 0.275 |
| H_COST | W_nominal | income | INC_MEDHHI_INV | 0.333 | 0.333 | 0.104 | 0.020 |
| H_COST | W_nominal | income | INC_POV | 0.333 | 0.333 | 0.104 | 0.162 |
| H_COST | W_nominal | housing | HOU_RENT30P_INC_LT35 | 0.250 | 0.333 | 0.082 | 0.054 |
| H_COST | W_nominal | housing | HOU_RENT30P_INC_35_74 | 0.250 | 0.333 | 0.082 | 0.149 |
| H_COST | W_nominal | housing | HOU_OWN30P_INC_LT35 | 0.250 | 0.333 | 0.082 | 0.109 |
| H_COST | W_nominal | housing | HOU_OWN30P_INC_35_74 | 0.250 | 0.333 | 0.082 | 0.139 |
| H_COST | W_nominal | transportation | TRN_LONG45 | 0.333 | 0.333 | 0.120 | 0.203 |
| H_COST | W_nominal | transportation | TRN_LONG60 | 0.333 | 0.333 | 0.120 | 0.296 |
| H_COST | W_nominal | transportation | TRN_NOVEH | 0.333 | 0.333 | 0.120 | 0.332 |
| H_COST | W_importance | income | INC_UNEMP | 0.333 | 0.415 | 0.132 | 0.356 |
| H_COST | W_importance | income | INC_MEDHHI_INV | 0.333 | 0.415 | 0.132 | 0.035 |
| H_COST | W_importance | income | INC_POV | 0.333 | 0.415 | 0.132 | 0.218 |
| H_COST | W_importance | housing | HOU_RENT30P_INC_LT35 | 0.250 | 0.414 | 0.104 | 0.093 |
| H_COST | W_importance | housing | HOU_RENT30P_INC_35_74 | 0.250 | 0.414 | 0.104 | 0.193 |
| H_COST | W_importance | housing | HOU_OWN30P_INC_LT35 | 0.250 | 0.414 | 0.104 | 0.147 |
| H_COST | W_importance | housing | HOU_OWN30P_INC_35_74 | 0.250 | 0.414 | 0.104 | 0.159 |
| H_COST | W_importance | transportation | TRN_LONG45 | 0.333 | 0.171 | 0.063 | 0.070 |
| H_COST | W_importance | transportation | TRN_LONG60 | 0.333 | 0.171 | 0.063 | 0.134 |
| H_COST | W_importance | transportation | TRN_NOVEH | 0.333 | 0.171 | 0.063 | 0.232 |

### 6.4 Comparisons

**Between weighting schemes, within each candidate** (own sample):

| candidate | a | b | n | pearson | spearman | weighted_kappa | share_changed_quintile | share_changed_2plus | top_decile_overlap |
|---|---|---|---|---|---|---|---|---|---|
| C1_base | W_nominal | W_importance | 82911 | 0.994 | 0.993 | 0.928 | 0.115 | 0.000 | 0.934 |
| C1_base | W_nominal | W_rank | 82911 | 0.920 | 0.976 | 0.878 | 0.189 | 0.005 | 0.747 |
| C1_base | W_nominal | W_pca | 82911 | 0.984 | 0.984 | 0.885 | 0.183 | 0.001 | 0.888 |
| C1_base | W_importance | W_rank | 82911 | 0.912 | 0.969 | 0.859 | 0.217 | 0.009 | 0.745 |
| C1_base | W_importance | W_pca | 82911 | 0.957 | 0.957 | 0.814 | 0.290 | 0.008 | 0.822 |
| H_COST | W_nominal | W_importance | 70938 | 0.955 | 0.958 | 0.815 | 0.288 | 0.007 | 0.804 |
| H_COST | W_nominal | W_rank | 70938 | 0.934 | 0.967 | 0.846 | 0.241 | 0.005 | 0.753 |
| H_COST | W_nominal | W_pca | 70938 | 0.007 | 0.102 | 0.072 | 0.789 | 0.433 | 0.076 |
| H_COST | W_importance | W_rank | 70938 | 0.896 | 0.897 | 0.704 | 0.434 | 0.039 | 0.740 |
| H_COST | W_importance | W_pca | 70938 | 0.004 | 0.120 | 0.085 | 0.788 | 0.422 | 0.040 |

Who changes quintile between schemes (share of group, by rurality, region and population tercile):

| candidate | a | b | changed_urban | changed_rural | changed_pop_small | changed_pop_medium | changed_pop_large | changed_region_Midwest | changed_region_Northeast | changed_region_South | changed_region_West |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C1_base | W_nominal | W_importance | 0.118 | 0.104 | 0.107 | 0.116 | 0.123 | 0.105 | 0.131 | 0.115 | 0.115 |
| C1_base | W_nominal | W_rank | 0.186 | 0.204 | 0.197 | 0.187 | 0.184 | 0.171 | 0.222 | 0.188 | 0.184 |
| C1_base | W_nominal | W_pca | 0.187 | 0.164 | 0.170 | 0.183 | 0.195 | 0.170 | 0.221 | 0.173 | 0.182 |
| C1_base | W_importance | W_rank | 0.216 | 0.221 | 0.215 | 0.217 | 0.218 | 0.196 | 0.265 | 0.214 | 0.205 |
| C1_base | W_importance | W_pca | 0.296 | 0.266 | 0.271 | 0.293 | 0.307 | 0.273 | 0.330 | 0.283 | 0.290 |
| H_COST | W_nominal | W_importance | 0.290 | 0.283 | 0.286 | 0.287 | 0.292 | 0.256 | 0.256 | 0.318 | 0.296 |
| H_COST | W_nominal | W_rank | 0.226 | 0.295 | 0.258 | 0.242 | 0.223 | 0.221 | 0.204 | 0.272 | 0.236 |
| H_COST | W_nominal | W_pca | 0.800 | 0.747 | 0.789 | 0.789 | 0.787 | 0.808 | 0.762 | 0.791 | 0.785 |
| H_COST | W_importance | W_rank | 0.420 | 0.485 | 0.448 | 0.434 | 0.420 | 0.408 | 0.356 | 0.486 | 0.431 |
| H_COST | W_importance | W_pca | 0.803 | 0.730 | 0.783 | 0.785 | 0.795 | 0.809 | 0.782 | 0.779 | 0.785 |

**`H_COST` against `C1_base`** (common sample, same metrics):

| scheme | a | b | common_n | n | pearson | spearman | weighted_kappa | share_changed_quintile | share_changed_2plus | top_decile_overlap | changed_urban | changed_rural | changed_pop_small | changed_pop_medium | changed_pop_large | changed_region_Midwest | changed_region_Northeast | changed_region_South | changed_region_West |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| W_nominal | C1_base | H_COST | 70938 | 70938 | 0.628 | 0.558 | 0.357 | 0.669 | 0.281 | 0.494 | 0.640 | 0.776 | 0.660 | 0.675 | 0.672 | 0.619 | 0.618 | 0.716 | 0.678 |
| W_importance | C1_base | H_COST | 70938 | 70938 | 0.565 | 0.483 | 0.305 | 0.687 | 0.314 | 0.497 | 0.659 | 0.793 | 0.685 | 0.697 | 0.679 | 0.652 | 0.604 | 0.739 | 0.699 |

**Housing domain alone, `C1_base` vs `H_COST`:**

| a | b | common_n | n | pearson | spearman | weighted_kappa | share_changed_quintile | share_changed_2plus | top_decile_overlap | changed_urban | changed_rural | changed_pop_small | changed_pop_medium | changed_pop_large | changed_region_Midwest | changed_region_Northeast | changed_region_South | changed_region_West |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1_base | H_COST | 70938 | 70938 | -0.371 | -0.380 | -0.223 | 0.861 | 0.595 | 0.026 | 0.849 | 0.902 | 0.882 | 0.853 | 0.847 | 0.846 | 0.858 | 0.886 | 0.833 |

The two housing domains are anti-correlated (Spearman about -0.38) and the top-decile overlap is about 0.03 (chance would be 0.10). Replacing the four-core housing score by `housing_cost` therefore reshuffles the composite substantially (about two thirds of common tracts change quintile under W_nominal).

Domain-score correlations on the composite sample:

| candidate | a | b | pearson | spearman |
|---|---|---|---|---|
| C1_base | income | income | 1.000 | 1.000 |
| C1_base | income | housing | 0.432 | 0.488 |
| C1_base | income | transportation | 0.156 | 0.113 |
| C1_base | housing | income | 0.432 | 0.488 |
| C1_base | housing | housing | 1.000 | 1.000 |
| C1_base | housing | transportation | 0.140 | 0.171 |
| C1_base | transportation | income | 0.156 | 0.113 |
| C1_base | transportation | housing | 0.140 | 0.171 |
| C1_base | transportation | transportation | 1.000 | 1.000 |
| H_COST | income | income | 1.000 | 1.000 |
| H_COST | income | housing | -0.366 | -0.382 |
| H_COST | income | transportation | 0.138 | 0.122 |
| H_COST | housing | income | -0.366 | -0.382 |
| H_COST | housing | housing | 1.000 | 1.000 |
| H_COST | housing | transportation | 0.141 | 0.116 |
| H_COST | transportation | income | 0.138 | 0.122 |
| H_COST | transportation | housing | 0.141 | 0.116 |
| H_COST | transportation | transportation | 1.000 | 1.000 |

**W_pca.** For `H_COST` the first principal component of the three domain scores is a contrast between income and housing cost with transportation near zero (loadings about +0.71, -0.71, -0.01), so `W_pca` is not a deprivation composite there (Pearson 0.01 with `W_nominal`). For `C1_base` PC1 loads on all three in the same direction (0.66, 0.65, 0.38).

## 7. Monte Carlo (500 draws, seed 20261208, fixed weights)

| candidate | scheme | n_composite | reliability_composite | composite_quintile_stable_share | composite_median_se | top_decile_stable_ge80 | top_decile_borderline_20_80 | top_decile_unlikely_lt20 | reliability_income | reliability_housing | reliability_transportation |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C1_base | W_nominal | 82911 | 0.912 | 0.297 | 0.251 | 0.604 | 0.396 | 0.000 | 0.872 | 0.846 | 0.847 |
| C1_base | W_importance | 82911 | 0.907 | 0.285 | 0.259 | 0.599 | 0.400 | 0.000 | 0.872 | 0.846 | 0.847 |
| H_COST | W_nominal | 70938 | 0.835 | 0.192 | 0.372 | 0.481 | 0.446 | 0.073 | 0.872 | 0.832 | 0.847 |
| H_COST | W_importance | 70938 | 0.797 | 0.170 | 0.417 | 0.412 | 0.476 | 0.112 | 0.872 | 0.832 | 0.847 |

Quintile-classification stability and imputed-SE tracts:

| candidate | scheme | n_any_imputed_se_in_composite | reliability_composite | reliability_composite_without_imputed | quintile_stable_share_imputed_tracts | quintile_stable_share_other_tracts | quintile_stable_share_income | quintile_stable_share_housing | quintile_stable_share_transportation | quintile_stable_share_composite |
|---|---|---|---|---|---|---|---|---|---|---|
| C1_base | W_nominal | 558 | 0.912 | 0.911 | 0.692 | 0.294 | 0.295 | 0.243 | 0.218 | 0.297 |
| C1_base | W_importance | 558 | 0.907 | 0.906 | 0.579 | 0.283 | 0.295 | 0.243 | 0.218 | 0.285 |
| H_COST | W_nominal | 166 | 0.835 | 0.835 | 0.470 | 0.191 | 0.295 | 0.077 | 0.218 | 0.192 |
| H_COST | W_importance | 166 | 0.797 | 0.797 | 0.705 | 0.168 | 0.295 | 0.077 | 0.218 | 0.170 |

Each candidate's housing domain on its own appears as `reliability_housing` and `quintile_stable_share_housing` above; the per-group reliability (rural/urban, region, population tercile) is in `reports/B2_tables/partB_mc_reliability.csv`.

## 8. Convergent validity (benchmarks only)

### 2022: ACS 2018-2022 vintage-matched run (SVI 2022 and SDI 2022); weights are refitted on the 2022 sample for this comparison, the owner-specified fixed-weight rule applies to the 2020-2024 reference

| candidate | score | Poverty_only | SDI | SVI_ex_minority | SVI_item_EP_CROWD | SVI_item_EP_HBURD | SVI_item_EP_MOBILE | SVI_item_EP_MUNIT | SVI_overall | SVI_theme1_socioeconomic | SVI_theme2_household | SVI_theme3_minority | SVI_theme4_housing_transport |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1_base | composite_W_importance | 0.64 | 0.69 | 0.68 | 0.41 | 0.43 | 0.27 | 0.05 | 0.67 | 0.69 | 0.39 | 0.36 | 0.47 |
| C1_base | composite_W_nominal | 0.69 | 0.73 | 0.72 | 0.42 | 0.46 | 0.31 | 0.05 | 0.72 | 0.74 | 0.42 | 0.36 | 0.50 |
| C1_base | housing_domain | 0.48 | 0.52 | 0.57 | 0.47 | 0.20 | 0.54 | -0.11 | 0.55 | 0.52 | 0.35 | 0.18 | 0.45 |
| H_COST | composite_W_importance | 0.38 | 0.47 | 0.43 | 0.33 | 0.67 | -0.29 | 0.29 | 0.47 | 0.54 | 0.20 | 0.58 | 0.21 |
| H_COST | composite_W_nominal | 0.33 | 0.43 | 0.39 | 0.32 | 0.57 | -0.25 | 0.24 | 0.44 | 0.48 | 0.18 | 0.53 | 0.22 |
| H_COST | housing_domain | -0.35 | -0.25 | -0.25 | 0.10 | 0.19 | -0.46 | 0.26 | -0.19 | -0.20 | -0.21 | 0.26 | -0.16 |

Full table (all scores, all benchmarks): `reports/B2_tables/partB_convergent_2022.csv`. `SVI_item_EP_*` columns are the SVI housing items the candidates reproduce or relate to.

### 2024: ACS 2020-2024 run (with ADI: the published national rank, population-weighted to tracts, not standardized)

| candidate | score | ADI_natrank_mean | ADI_natrank_popw | Poverty_only | SDI | SVI_ex_minority | SVI_item_EP_CROWD | SVI_item_EP_HBURD | SVI_item_EP_MOBILE | SVI_item_EP_MUNIT | SVI_overall | SVI_theme1_socioeconomic | SVI_theme2_household | SVI_theme3_minority | SVI_theme4_housing_transport |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1_base | composite_W_importance | 0.35 | 0.35 | 0.64 | 0.67 | 0.65 | 0.38 | 0.42 | 0.27 | 0.05 | 0.65 | 0.67 | 0.38 | 0.36 | 0.45 |
| C1_base | composite_W_nominal | 0.40 | 0.40 | 0.69 | 0.71 | 0.69 | 0.40 | 0.45 | 0.30 | 0.05 | 0.69 | 0.71 | 0.41 | 0.36 | 0.48 |
| C1_base | housing_domain | 0.40 | 0.40 | 0.47 | 0.50 | 0.55 | 0.40 | 0.21 | 0.51 | -0.10 | 0.53 | 0.51 | 0.34 | 0.18 | 0.42 |
| H_COST | composite_W_importance | -0.20 | -0.20 | 0.38 | 0.43 | 0.38 | 0.32 | 0.59 | -0.29 | 0.29 | 0.43 | 0.47 | 0.18 | 0.57 | 0.20 |
| H_COST | composite_W_nominal | -0.20 | -0.20 | 0.34 | 0.40 | 0.36 | 0.31 | 0.51 | -0.23 | 0.24 | 0.41 | 0.44 | 0.17 | 0.52 | 0.20 |
| H_COST | housing_domain | -0.71 | -0.71 | -0.34 | -0.26 | -0.25 | 0.10 | 0.14 | -0.45 | 0.26 | -0.20 | -0.21 | -0.21 | 0.26 | -0.16 |

Note: per the ADI documentation, ADI includes median home value, median rent and median mortgage payment (lower = more deprived), so a negative correlation between a housing-cost indicator and ADI is partly built into ADI. It supports the local-price-level reading above; it is not independent evidence about deprivation.

Full table (all scores, all benchmarks): `reports/B2_tables/partB_convergent_2024.csv`. `SVI_item_EP_*` columns are the SVI housing items the candidates reproduce or relate to.

## 9. Limitations

- **The SVI form of cost burden mixes household income into the measure** (burdened and income under $75,000). A score built from it partly encodes income and is not a pure housing measure; `C3_lowincome` makes that explicit by splitting by income group, and its sign pattern against the income domain (Section 5.1) is the consequence.
- **10+ unit structures are an ambiguous deprivation marker:** they indicate density and rental stock, which are not deprivation by themselves (and are common in affluent urban cores). Only the SVI-style Test C uses `HOU_MUNIT10`.
- **`HOU_FACIL_SUM` is an upper bound** (min(1, plumbing + kitchen) double-counts units lacking both; the lower bound `HOU_FACIL_MAX` is the sensitivity). Neither enters a passing set.
- **Exclusions in the income-limited groups:** 14.4% of tracts (13.8% of the population) have an income group with no computed burden; those tracts are not scored by `H_COST`. Alternatively they could be handled by shrinkage or by a different construct; none was applied.
- **Fixed fitted weights depend on the reference-year sample** (2020-2024, own complete-case sample, rounded to three decimals). Refits for later vintages are a refresh-policy question (spec Section 11). The 2022-vintage convergent run uses refitted weights, so its composites are not the 2020-2024 fixed-weight composites.
- **The reason for the negative alignment of `H_COST` with income deprivation** (Section 5.1) was not investigated beyond the descriptive pattern by income quintile; no explanation is tested.
- **Censored medians:** `C4_median` uses `B25071`/`B25092` medians that are coded at 9.0 (bottom) and 51.0 (top); 30,525 no-mortgage tracts sit at the bottom code. Imputed SEs follow the OQ-NULLSE rule.
- **Importance is a correlational measure.** The squared Pearson correlation (with the nonparametric check) equals the first-order correlation ratio only for roughly linear composites; shares of domains that are correlated with each other do not sum meaningfully to variance explained.
- **Approximation SEs** (Census formulas, OQ-VRE) are conservative for rare numerators; the cost-burden groups are small, so Monte Carlo noise may be somewhat overstated for them.
- Multiplicity: the pass is one of 28 tests (Section 5).

## 10. Decisions needed from the owner

1. **Adopt, hold, or reject `H_COST`** as the Housing candidate. Options: (A) adopt `housing_cost` as the Housing domain, renaming accordingly (it is a different construct from the original Housing domain; its score runs against income deprivation); (B) keep the Phase 3 four-core formative housing (`C1_base`) as the primary and treat `H_COST` as a secondary specification; (C) invoke the A.7 fallback despite a nominal pass, on the grounds that the pass is marginal and the alignment is wrong; (D) iterate on further definitions. My recommendation is B or C: the addendum's decision logic mechanically selects `H_COST`, but I do not think the construct supports it as the primary housing-deprivation component.
2. If `H_COST` continues: confirm the `B25106` route for the SVI burden cells (deviation from the addendum's S2503 wording).
3. Importance-equalized weights: confirm whether `W_importance` is wanted for the production composite or only as a diagnostic, given that for `H_COST` equalization is driven by the income/housing cancellation.
4. Pass-basis rule: record that the 'either raw or rank' rule produced a pass with a margin of 0.0008 and a failing raw run; confirm whether a minimum margin or a rule that both runs must pass should apply to the final decision.
5. Transportation remains as-is and is the next component to revisit.

## 11. Reproduce

```
tractwise verify-labels --acs-year 2024
tractwise fetch --acs-year 2024 && tractwise derive --acs-year 2024 && tractwise uncertainty --acs-year 2024
tractwise housing3b-a --acs-year 2024            # Part A
tractwise housing3b-svi                         # SVI reproduction (ACS 2022)
tractwise housing3b-b --acs-year 2024 --mc --convergent   # Part B, Monte Carlo, convergent validity
tractwise housing3b-report
```
