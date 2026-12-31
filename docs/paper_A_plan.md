# Paper A analysis plan (v1, frozen by tag `paper-a-plan-v1`)

Status: written after the A1 checkpoint and **before any real-data Monte Carlo**. Anything changed after the tag must be recorded as a dated deviation at the bottom of this file and in `docs/open_questions.md`. Source briefs: `docs/paper_dev_instructions/Doc1`, `Doc2` (revision 2.1). Evidence behind the choices: `reports/A0_feasibility.md`, `reports/A1_reconstruction.md`.

## 1. Question, estimand and framing

**Question.** How reliably do ACS-based deprivation indices classify block groups at the cutoffs used in Medicare payment models, once ACS sampling error is propagated? Indices: the Neighborhood Atlas ADI v4.0.1 (reconstructed) and the CMS Community Deprivation Index (CDI, computed with the CMS-published code).

**Estimand: classification ambiguity / stability** (owner decision), not "misclassification relative to a truth". For block group *i* and cutoff *c*, `p_above_i(c)` = probability, over ACS sampling-error draws, that the block group's national percentile is at or above *c*. Everything below is a function of `p_above`. Outcome-free; no beneficiary data; consequences use ACS population (total and 65+) as a stand-in and are described that way.

**Not claimed:** that programs should or should not use either index; that any result is CMS's production value or beneficiary flag; that the reconstructed ADI is the Atlas's score (see 2.1).

## 2. Objects of study

### 2.1 ADI
* **Primary object: the reconstructed ADI, Atlas v4.0.1 2024 vintage, ACS 2020-2024, 242,297 block groups including Puerto Rico.** Documented-structure specification chosen by the pre-registered holdout rule in A1: median household income (B19013), CDI-program-style per-tract shrinkage of the four medians, Singh coefficients unscaled, internet access for the phone variable, group-quarters flag from (B01003 - B25008)/B01003, imputation block group then tract then county for medians.
* **Fidelity disclosure (owner decision 2026-12-28, option "accept"):** the fidelity bar was missed on the primary vintage by 0.0003 in Spearman (0.9897 national, 0.9894 held-out states; agreement 97.4% at >=85, 97.8% at >=90; Jaccard 0.85 / 0.82; median |rank difference| 2; state-decile exact 74%). Every ADI result in the paper carries this statement, and the Jaccard values (the top sets differ by roughly 15%) are reported next to the headline. The unexplained gap behaves like a lower effective income weight in the 2024 official ranks (A1 section 5).
* **Replication vintages where the bar is met without tuning:** Atlas 2020 (ACS 2016-2020; Spearman 0.9936, agreement 98.9% / 99.0%) is analysed with the same pipeline as a **secondary replication**; Atlas 2015 (ACS 2011-2015; 0.9956) is analysed reconstruction-only descriptively if replicate files exist (A2 to verify availability for ACS 2015 and 2020 block-group replicates).
* Never aggregate the ADI to tracts. Nothing in Paper A code imports from the legacy `construct/`.

### 2.2 CDI
* CMS SAS-code specification (primary; TEAM-PDF differences are sensitivities). Vintages: ACS 2015-2019 (validated against the CMS file: exact rank agreement), ACS 2019-2023 (TEAM PY1) and ACS 2020-2024 (TEAM PY2, production vintage). Label for 2019-2023 and 2020-2024: "computed with the CMS-published code" (no official file). The group-quarters flag uses B09019 where it exists (through ACS 2022) and (B01003 - B25008)/B01003 otherwise (disclosed substitution, OQ-A-CDI-GQ).
* Cutoffs: **80 primary**, 70 and 90 secondary, 85 only for the ADI comparison.

## 3. Cutoffs and metrics

* ADI: c in {85, 90} primary; {80, 95} and decile boundaries secondary. CDI: c in {80} primary; {70, 90} secondary (85 for the ADI comparison table).
* Rank rule inside every draw: national percentile over all scored block groups, same formula as the point estimate (ADI: ceiling of mid-rank share; CDI: SAS `floor(rank*100/(n+1)) + 1` groups); classification at or above c (ADI) / above c (CDI, as in the CMS flag).
* Per block group: `p_above(c)`; ambiguity indicator 0.2 <= p <= 0.8 (and 0.1-0.9); 95% percentile-rank interval (width, noting compression in the tails); modal class vs point-estimate class (the **point-estimate class** is the reference for misclassification).
* Aggregates: ambiguous count; expected misclassification count = sum of min(p, 1-p) (point-estimate class reference: sum of p over below-cutoff plus 1-p over above-cutoff); population-weighted versions with ACS total population and population 65+.
* Breakdowns: state, RUCA class of the parent tract, homeownership decile, block-group population decile, and "top contributor input has no replicates".
* RQ6 aggregates: for counties and states, point estimate and 95% interval of the share of population (and 65+) in block groups with ADI >= 85; threshold illustration only.
* Variance decomposition: share of rank variance by input by leave-one-input-noise-out, and the covariance-based variance share of the unstandardized score (A0).
* RQ8: one table of ADI vs CDI overlap of flagged and ambiguous sets, including the standardized-input ADI variant (A1 shows Spearman 0.97 with the CDI vs 0.74 for the official ADI).

## 4. Uncertainty design (A2)

**Mixed design (owner-accepted):**
* Inputs with block-group variance replicates (12 of 17 ADI inputs, 11 of 18 CDI inputs): exact replicate SE, `sqrt(4/80 * sum_r (x_r - x)^2)`, computed on the **derived** input per replicate for multi-cell statistics (proportions, income-disparity ratio), so within-input covariance is preserved.
* Inputs without replicates (the four medians, plumbing for ADI; the same plus the two B15003 education inputs for CDI): **M1 (headline)** published MOE / 1.645. Where the MOE is null or coded, the CV imputation policy of OQ-NULLSE re-estimated at block-group level (no tract constants).
* **M2 (sensitivity):** bin-interpolated replicate medians from B19101 / B25075 / B25063 / B25087 (A0 tested the agreement of interpolated and published medians; the report states it).
* **M3 (sensitivity):** median SEs scaled x0.5, x1.5, x2.
* If M1 and M2 disagree materially on cutoff-crossing probabilities, claims are stated as conditional on the assumed median SEs and the M1-M2 range is reported.
* **Draws:** truncated normal around each input estimate (bounds: proportions in [0, 100], medians > 0), independent across inputs and block groups (the replicate-direct cross-check quantifies the cost of independence). **N = 2,500 draws for reported results** (minimum 500 for exploration); Monte Carlo standard error of `p_above` is reported and N is increased if the maximum MC SE of the ambiguity-band classification exceeds 0.01. Seeds: `SeedSequence(20261228).spawn`; draw *d* depends only on (seed, *d*). Draw-organized, chunked, float32 where safe, memory-mapped per-draw ranks (uint16). Benchmark on the development machine before the full run and give the owner a time estimate.
* **Suppression flags** (PH, GQ, QDI) are held at their point-estimate values; the scored set is fixed across draws. (Sensitivity: in-draw PH/GQ flags are not attempted; documented limitation.)
* **Shrinkage (RQ5, owner decision: within ACS 2020-2024):** headline **(a)**: the pipeline's tract shrinkage is re-applied inside each draw to the drawn block-group values, with the published block-group SEs and the tract/county/state reference values held fixed (CDI: the same treatment of its tract/county/state values; sensitivity draws of the reference values at A2). **(b)** shrinkage applied as published (to the point estimates, then noise added to the shrunk values) is run alongside. **Shrinkage off** versions of both indices answer RQ5/RQ7. The 2015-2019 unshrunk CMS construction is compared descriptively across vintages only.
* **CDI:** PCA weights fixed at the point-estimate values (headline); sensitivities: PCA refit per draw, shrinkage off, education derived from B15002, median-SE scalar, TEAM-PDF cell differences (plumbing B25047, internet B28002_003 + _013, 16+ years of schooling, min/max replacement for zero income-disparity cells).
* **Validity checks:** (i) synthetic coverage: simulate a known truth and known SEs, verify 90% / 95% interval coverage and calibration of `p_above`; (ii) replicate-direct cross-check for the covered inputs (all 80 replicates, uncovered inputs held fixed) against the Monte Carlo variance; (iii) draw-count convergence.
* **Engine gate (A2 checkpoint):** the engine must pass the synthetic coverage check and a Delaware dry run against the replicate-direct cross-check before any national run.

## 5. Hypotheses (report whichever way they come out)

H1: instability concentrates where the heavily weighted, high-MOE dollar medians are noisy (low-homeownership block groups). H2: the 85th/90th percentiles are not more unstable than other percentiles in rank-width terms but matter more as cutoffs. H3: shrinkage reduces but does not remove ambiguity (ADI v4-style and CDI). H4: because the CDI standardizes inputs, its ambiguity is spread across inputs rather than concentrated in the medians. Added after A1: H5: the ADI-CDI disagreement at their cutoffs is driven mostly by standardization, not by data (A1: Spearman 0.74 official ADI vs 0.97 for a z-scored ADI).

## 6. Sensitivities (A4) and secondary analyses

Median-SE scalar (M3), M2 bin-interpolated medians, shrinkage on/off and in-draw vs as-published, standardized vs unstandardized ADI inputs, N draws, coded-income imputation on/off, exclusion of low-population block groups, Puerto Rico in/out (report with and without), the 2020 Atlas vintage replication (2.1), tract-level SVI and SDI as one comparator table (no cutoff semantics claimed).

**Proposed, requires owner approval and is not part of v1:** an income-weight sensitivity of the 2024 reconstruction (a clearly labelled variant with the income coefficient reduced to the value at which the 2024 official ranks fit best) to check that the ambiguity findings are not an artefact of the 2024 reconstruction gap. The 2020-vintage replication is the substitute that does not need new permission.

## 7. Gates and stopping rules

* A2 checkpoint: engine validated and synthetic coverage done; then the owner reviews.
* A3 checkpoint: results; each checkpoint report ends with open questions and waits for the owner.
* Never continue past a failed gate. Do not contact CMS or the Atlas team without approval; `docs/atlas_query_draft.md` stays unsent.

## 8. Reproducibility and constraints

Registry-by-label with label assertion on every build; every stage takes `--acs-year`; raw data lossless, cleaning a pure function of raw; provenance manifest for every download; reports generated from code; the Atlas files are never committed or redistributed (`data/` gitignored); decisions live in `docs/open_questions.md` with `OQ-` IDs. Local commits only; the owner pushes and opens PRs.

## 9. Disclosed exposure before this plan was frozen

Before this plan: A0 (national fit of six ADI variants on 2024; CDI reproduction against the CMS file), A1 (the 12-candidate grid with a state holdout, the 2015 and 2020 evaluations, the diagnostics in A1 section 5, CDI 2023/2024 builds and the CDI-ADI comparison). No uncertainty draws and no cutoff-crossing probabilities have been computed on real data.

## 10. Deviations from this plan

(none yet)

## 11. Amendment 1 (2026-12-29, after the A2 checkpoint; owner-approved)

Sections 1-10 above are the plan as frozen at tag `paper-a-plan-v1` and are left unchanged; the tag stays on the original v1 commit. This amendment supersedes the named items in section 4 from the date above. Evidence: `reports/A2_uncertainty.md`; decisions: `docs/open_questions.md` (OQ-A-A2-*).

1. **Draw mode (replaces "independent across inputs" in section 4).** The headline draw mode for A3 is **covariance mode**: inputs with block-group replicates are drawn jointly through a Gaussian copula built from the block group's replicate covariance matrix (12 x 12 ADI, 11 x 11 CDI) with truncated-normal marginals (same bounds and marginal SEs as before); medians and inputs without a usable replicate SE are still drawn independently. **Independent draws (plan v1) are run as a labelled sensitivity.** Reason: in Delaware and Rhode Island independent draws gave about 0.7x the replicate-direct score SD and 25-45% fewer cutoff-ambiguous CDI block groups; covariance mode recovers most of the gap (SD ratio 0.90-0.93) and passes the synthetic coverage check (CDI 95% coverage 0.964; independent 0.951; ADI 0.965 both).
2. **Number of draws.** **N = 5,000** for reported results (was 2,500); worst-case Monte Carlo SE of `p_above` = sqrt(0.25/5000) = 0.0071. Minimum 500 for exploration is unchanged. Seed 20261228 (`SeedSequence(20261228).spawn`) is unchanged and still unused.
3. **Draw store.** `uint8` percentiles (1-100) instead of `uint16`: lossless, half the size. Block groups scored at the point estimate (ADI 235,989; CDI 236,199) are the columns; draws are the rows.
4. **Workers.** The engine uses a thread pool (a fork-based pool deadlocked on macOS); results are identical for any number of workers.
5. **A3 time and storage estimate (from the A2 benchmark, 6 threads, 8 cores, 8 GB RAM, 120-draw timing extrapolated):** covariance mode about **12-14 minutes per index per specification** at N = 5,000 (ADI 13.7 min, CDI 12.3 min) and about **1.18 GB** per index per specification; independent mode about 3-4 minutes and the same 1.18 GB. Each additional sensitivity run costs the same per index; plan on roughly 1.2 GB of disk per stored run.
6. **Known residual issues carried into A3 (not changed by this amendment):** medians have no replicates and are drawn independently (OQ-A-A2-MEDIANS; M2 is the planned sensitivity); imputed block-group medians carry the tract/county SE (OQ-A-A2-IMPUTEDSE); North Dakota B23025 block-group replicates are unavailable from the Census host, so ND unemployment SEs use the approximation (OQ-A-A2-ND).

Section 10 ("Deviations from this plan"): items 1-3 above are the deviations from the v1 text of section 4 (draw mode, N, store dtype).

## 12. Amendment 2 (2026-12-29, A3 execution notes; no change to the estimand or cutoffs)

Executed per sections 3, 5, 7 and Amendment 1. Items beyond or different from the v1 text, all recorded in `reports/A3_results.md` and `docs/open_questions.md` (OQ-A-A3-*):

1. **Runs.** Headline: covariance mode, N = 5,000, seed 20261228, ADI and CDI. Labelled sensitivity: independent draws (plan v1), N = 5,000 (same seed). **Beyond the original A3 list, as aids for H3 and H5 (both are named in section 5):** shrinkage-off covariance runs for both indices (H3; section 4 already called for shrinkage-off versions) and a covariance-mode run of the ADI with standardized (z-scored) inputs (RQ8/H5). No other A4 sensitivity (M2, M3, reference noise, PR in/out, 2020 vintage) was run.
2. **Variance decomposition** uses the first 300 draws of the headline seed (common random numbers), not 5,000, for the leave-one-input-noise-out runs.
3. **Population 65+** is built from B01001 block-group estimates (cells 020-025, 044-049, label-asserted via `config/adi_inputs.yaml: pop65`), read from the Census block-group variance-replicate files (same ACS 2020-2024 release) rather than the API.
4. **Hypothesis verdict rules** (H1 ratio of ambiguity in the 3 lowest vs 3 highest ownership deciles; H2 width within +-5 points of the cutoff vs percentiles 30-70; H3 on vs off; H4 medians' normalized share and a 0.40 single-input threshold; H5 Spearman and Jaccard rises of 0.10) were fixed in code before the results were read; they are operational definitions and open to owner revision (OQ-A-A3-RULES).
5. **Operational:** long runs use a detached process under `caffeinate -i` (a first no-shrink attempt on 2026-12-29 was about 20x slower while the machine was busy or asleep and was killed; the code path is not slower: 0.36 s per single-thread draw for both specifications).

Section 10 ("Deviations from this plan") lists nothing further: items 1-3 are scope/implementation notes, not changes to the question or the primary analyses.

## 13. Amendment 3 (2026-12-29, M2 sensitivity executed after the A3 checkpoint; owner-approved; no change to the estimand or cutoffs)

M2 (section 4: bin-interpolated replicate medians) was built and run as a labelled sensitivity against the A3 headline (M1). Evidence: `reports/A4_M2.md`; decisions: `docs/open_questions.md` (OQ-A-M2-*). Items that differ from the v1 text of sections 4 and 6:

1. **Income table.** M2 for household income uses **B19001** (household income bins), not B19101 (family income bins). The ADI reconstruction and the CDI both use household income (B19013; A0 selected it), so B19101 would have been the wrong distribution; the A0 Delaware test of B19101 (family income vs B19113) is superseded.
2. **Tables used:** B19001 (cells 002-017), B25075 (002-027), B25063 (003-026, cash-rent units), B25087 (003-019, units with a mortgage), against the published B19013_001, B25077_001, B25064_001, B25088_002. All 52 states-and-territories files per table were fetched throttled with zip-magic-byte validation; no file was missing. Linear interpolation within the median bin was chosen over Pareto on agreement with the published medians (national, linear: median |relative error| 0.01-0.02% for the three housing medians, 2.8% for household income).
3. **Reliability rule (fallback to M1, labelled in the SE-source field).** M2 replaces the M1 SE of a block group's median only if the block group has a published median, the interpolated point median and all 80 replicate medians exist (none in the open top bin), the table has at least 30 units, the interpolated point median is within 10% of the published one, and the replicate SE is positive. Otherwise the block group keeps its M1 SE. The rule was fixed from the interpolation-agreement diagnostics before any M2 ambiguity result was computed.
4. **Two M2 variants** (both covariance mode, N = 5,000, seed 20261228, same scored sets): **M2-independent** (median SEs replaced; medians still drawn independently, as in M1) and **M2-joint** (the interpolated median replicates enter the copula block with the other replicate inputs). Point estimates, shrinkage weights, tract references and score weights are bit-identical to M1; only the noise differs. M2 was run in covariance mode (the Amendment 1 headline mode), not in the independent mode of the v1 text.
5. **Materiality rule** (fixed in code before the M2 results were read): material if the ambiguous count at a primary cutoff changes by more than 10% or more than 1% of scored block groups have |change in p_above| >= 0.2.
6. No other A4 sensitivity (M3 scalar, shrinkage variants, reference-value noise, Puerto Rico in/out, 2020 vintage) was run.

Section 10 ("Deviations from this plan"): items 1 and 4 above (income table; covariance-mode M2 and the added M2-joint variant) are the deviations from section 4 as written.

## 14. Amendment 4 (2026-12-30, post hoc revision of H1 and H2 after owner review of the A3 results)

These changes were made **after** the A3 results were seen and are labelled post hoc in `reports/A3_results.md` (section 8). The outcomes under the original rules (H1 supported, H2 supported) stay in the report. No new draws were run. Decisions: OQ-A-A3-H1REV, OQ-A-A3-H2REV.

1. **H1:** the CDI (> 80) is the headline and the ADI (>= 85) is the comparison. The result is descriptive, with no new verdict rule. Alongside the original 3-lowest vs 3-highest homeownership decile comparison, the report gives the share of block groups within 5 points of the cutoff and the ambiguity rate among them.
2. **H2:** reworded as "classification ambiguity is present at every cutoff examined and is not confined to one particular percentile" and reported descriptively through a cutoff-sensitivity table and figure (cutoffs 10-95, from the stored draws). The original rank-width rule is retired because rank width also reflects the spacing of scores. Added measures: share of flagged block groups with p_above <= 0.8, and the expected share of the flagged set below the cutoff (mean of 1 - p_above).
3. H3-H5 are unchanged pending owner review.

## 15. Amendment 5 (2026-12-30, post hoc exploratory score-noise analysis for H2; owner-approved)

Added after the A3 results and an informal 60-draw check were seen. The per-block-group SD of the score before ranking is computed from the first 500 draws of the headline runs (covariance mode, seed 20261228; the plan minimum for exploration) and reported in units of the between-block-group SD of the point score, together with the score spacing per percentile point. Ratios use the original H2 windows. The analysis is descriptive and has no verdict (`reports/A3_results.md` section 8.4; OQ-A-A3-SCORENOISE).

## 16. Amendment 6 (2026-12-30, post hoc revision of H4 and H5 after owner review of the A3 results; owner-approved)

These changes were made **after** the A3 results and informal checks (150-draw simulations for H4; point estimates and stored draws for H5) were seen. They are labelled post hoc in `reports/A3_results.md` (sections 6-8). The outcomes under the original rules (H4 supported, H5 supported) stay in the report. Decisions: OQ-A-A3-H4REV, OQ-A-A3-H5REV, OQ-A-A3-Z, OQ-A-CDI-ADI-DIVERGENCE.

1. **H4** is reworded and reported descriptively, with no pass/fail rule: "Standardizing inputs shifts sampling variability away from median home value and income and across many inputs, with poverty and income-disparity measures contributing the largest share. It does not reduce the overall amount of classification ambiguity."
2. **H4 method.** The CDI leads. Each input's share of sampling variability is cov(c_j x_j, score) / var(score) across draws, summed over block groups within 5 points of the cutoff. This replaces the leave-one-input-noise-out shares of section 3, which double count correlated noise (kept in the report for the record). Shares are reported by input group beside each group's share of score variation. A controlled comparison scores the same CDI inputs and draws with and without standardization, at a common cutoff (> 80), with shrinkage applied equally to all inputs. Draws: the first 500 of the headline seed (the plan minimum for exploration).
3. **The stored noise run of the z-scored ADI** (`adiz_cov`) is dropped from all instability claims, because it shrinks only the four medians. Only the point estimates of the standardized ADI are used. The income-weight sensitivity proposed in section 6 remains unapproved and was not run.
4. **H5** is reworded and reported descriptively as context that replicates prior work (Robst et al. 2024; Petterson 2023), with no pass/fail rule: "The ADI and CDI disagree on about 15% of block groups at a common cutoff, several times the number affected by sampling error. Standardizing the ADI's inputs removes about 70% of that disagreement. The rest reflects differences in input definitions, weights and the scope of shrinkage."
5. **H5 method.** One common cutoff rule for both indices (> c, at 80, 85 and 90). Reported: the share of disagreements removed by standardizing the ADI, the reverse direction (removing standardization from the CDI), the number of classifications changed by one noisy draw, and the share of disagreements in which both indices are confident (p_above > 0.8 and < 0.2). A fuller breakdown of construction differences and the rural-urban shift in flagged areas are left to the B/C paper.
6. H3 keeps its original rule pending an owner decision.

## 17. Amendment 7 (2026-12-30, reference-noise run; owner-approved to run, headline decision deferred)

Plan section 4 called for a sensitivity that draws the tract values used by shrinkage. The A3 headline holds those values fixed. This run was approved after the A3 results and an informal 300-draw check were seen, and is labelled post hoc in `reports/A3_results.md` section 8.5. The existing headline is unchanged. Whether a reference-noise run replaces it, stays a sensitivity, or is reported as a range is an owner decision (OQ-A-REFNOISE). H3 keeps its original rule, which refers to fixed tract values.

1. **Variants.** All reuse the block-group draws of the headline run (covariance mode, N = 5,000, seed 20261228). Point estimates and scored sets are identical. `shared` (primary): the tract value moves by the sum of its block groups' deviations, each weighted by that block group's share of the tract denominator, plus independent noise for any uncovered share. `rescaled`: the same, scaled in each tract and input to the published tract standard error. `calibrated`: shared noise, with the shrinkage weight recomputed in every draw; the within-tract variance is scaled by one factor per input so that the mean weight over draws equals the mean weight at the point estimate. `independent`: independent normal noise with SD equal to the published tract standard error, shown for comparison. The uncalibrated recomputed-weight version appears only in the validation.
2. **Validation.** In seven states (DE, IA, KY, MS, NV, OR, UT), tract values are rebuilt from the 80 replicates and compared with the engine. Medians use the M2 interpolation on summed bins, restricted to tracts that pass the M2 reliability rule. A stylized simulation with a known truth checks the recomputed-weight variant.
3. **What is updated.** The noise-dependent figures and tables in the A3 report are shown again under shared tract noise: H1, the H2 cutoff curve and figure, H4 shares, the H5 comparison with sampling noise, score noise, RUCA and population-quintile breakdowns. Sections 0-8.4 keep the fixed-tract headline.
4. **Limitations carried with the result.** Block groups in a tract are still drawn independently of one another. Medians and income disparity are treated as weighted averages. The three CDI inputs without replicates could not be validated. CDI PCA weights stay fixed. The result describes stability, not accuracy.

## 18. Amendment 8 (2026-12-31, owner decisions after the A3 review)

1. **H3 is descriptive.** The original pass/fail rule, which used the fixed-tract counts, is kept for the record. H3 reports the shrinkage on/off comparison and the shared-tract-noise sensitivity.
2. **Shared tract noise stays a sensitivity.** The headline remains the fixed-tract counts. The sensitivity is reported with H3 because it is material: at CDI > 80, ambiguous block groups rise from 16,696 to 21,610, and the reduction attributed to shrinkage falls from 39% to 21%. Recomputed weights remain a further sensitivity (24,804 ambiguous; reduction 9%). The paper states this in a methods sentence and in the H3 result; the full tables and figure stay in the supplement.
3. **Other reporting decisions.** Headline ambiguity band 0.2-0.8. Score noise and M2 go in the supplement. The SAS CDI remains the paper CDI; the September 2026 TEAM specification is a point-estimate sensitivity (`reports/A4_TEAM_spec.md`). A 2019-2023 CDI uncertainty run is optional and is not required for this paper.
