# Paper B/C project brief: what is inside the existing deprivation indices

Version: DRAFT 2 (2026-12-28, after the owner's decisions of the same day; DRAFT 1 was sent earlier that day). Companion to Doc 1 (pivot and repo plan) and Doc 2 (Paper A/D brief, revision 2, which now covers both the ADI and the CDI). Do not start implementation from this document until the owner approves it and Paper A has cleared its reconstruction gate (section 7, G0).

How references are marked. Every citation links to a DOI that was resolved against Crossref. A paper marked "(not read in full)" was seen only as an abstract, a search snippet or a tool's summary, so any claim attributed to it must be re-checked in the paper before the agent builds on it. Papers with no mark were read in full text or through a tool account of the full text; the exceptions are listed in section 9.

---

## 1. Purpose and one-sentence claim

B/C is an outcome-free methods paper on the existing area-level indices the policy and research community already uses. The agreed one-sentence claim is:

> The effective weights of existing deprivation indices differ from their nominal weights, and a poverty-only measure reproduces most of their classifications at the cutoffs they are used with; construction choices that are individually defensible change who is classified as deprived.

Fallback if sections 2 and 6 show the first half is already established: the paper becomes the multiverse analysis (section 6.3) plus a short structural-diagnostics section (6.4). The agent must report which version of the claim the evidence supports at gate G2; it must not choose the framing itself.

The paper does not propose a new index, and nothing in it is released as software (owner decision, Doc 1).

## 2. Where this paper sits after the literature scan (read this first)

The scan changed the novelty picture. Stating it plainly:

1. **The ADI's anatomy is already well covered.** One analyst reproduced the Neighborhood Atlas ADI almost exactly (r above 0.9999) and showed that a standardized version correlates only 0.7245 with it ([Petterson 2023](https://doi.org/10.1093/haschl/qxad063), abstract only; not read in full). An earlier paper documented the overweighting of home value ([Hannan 2023](https://doi.org/10.1377/hlthaff.2022.01406), not read in full). A 2026 Health Affairs Scholar paper then compared five tract-level indices, found the unstandardized NA-ADI disagrees most with the SVI (poor agreement in 13.1% of tracts versus 3.0% for a standardized ADI), and used ridge regression with dominance analysis to show that housing-cost and income items drive the disagreement ([Lang 2026](https://doi.org/10.1093/haschl/qxag173)). A reproducible, standardized ADI was published as well ([Gladish 2026](https://doi.org/10.1001/jamanetworkopen.2025.46800), not read in full). So "the ADI is dominated by dollar-valued items" is established. For the ADI, B/C can confirm it with a different metric but cannot claim it.
2. **The closest competitor on method is Lang 2026.** It already reports classification agreement between indices at decile cutoffs (Spearman, weighted kappa, "poor agreement" defined as top 2 deciles on one index and bottom 6 on the other) and a rural-urban split. B/C must not be a re-run of that. What it does not do, and B/C can: use one importance metric for every index (not just the ADI), compare against a poverty-only baseline, vary construction choices systematically (multiverse), work at block group for the ADI family, and report results at the specific cutoffs used in policy.
3. **SVI and SoVI anatomy is partly covered.** A factor analysis of the 2020 SVI found that four variables carry most of the weight nationally and that state-level weights differ ([Jurecka 2025](https://doi.org/10.1177/00333549251313986), abstract only; not read in full). Critiques of SoVI's internal consistency exist ([Spielman 2020](https://doi.org/10.1007/s11069-019-03820-z), not read in full), and an older sensitivity and uncertainty analysis of social vulnerability indices ([Tate 2012](https://doi.org/10.1007/s11069-012-0152-2), not read in full) is the nearest prior multiverse-style work I found. A recent paper argues the SVI's four domains have weak internal consistency ([Vogel 2026](https://doi.org/10.1371/journal.pone.0355673), not read in full); its claim that the structure is unstable across space and time rests on references I did not check.
4. **The poverty-only comparison exists, but with outcomes.** A comparison of the SDI, ADI, SVI, a Townsend index and percent in poverty found predictive power comparable across the three composites and above poverty alone, with poverty carrying little extra power once a composite was controlled for ([Rossi 2025](https://doi.org/10.1097/mlr.0000000000002272), published version not read in full; the numbers I saw came from the working-paper draft). An older single-city study found median income reproduced the composite continuum ([Mode 2016](https://doi.org/10.1371/journal.pone.0154535), not read in full). Nobody I found has done the outcome-free version: how often does poverty alone put the same areas above the same cutoffs.
5. **I found no prior multiverse or specification-curve analysis of deprivation index construction in the health literature.** That is a result of a handful of searches, not a systematic review. The agent must repeat the search (section 8, step L1) before the paper claims novelty.

Net assessment (honest): the multiverse across ADI, SVI and SDI and the poverty-only redundancy check look open. The effective-weights part is novel for the SVI and SDI and a confirmation for the ADI. The structural-diagnostics part is the least novel and should be short.

## 3. Policy context that affects both A and B/C

This finding changed the ADI-centered framing. Doc 2 revision 2 (2026-12-28) has absorbed it; the owner approved the reframe:

- CMS stopped using the Neighborhood Atlas ADI in ACO REACH from performance year 2025 and moved to the Community Deprivation Index (CDI), a standardized block-group index with 18 variables ([Lang 2026](https://doi.org/10.1093/haschl/qxag173); [Robst 2024](https://doi.org/10.1093/haschl/qxae161), not read in full).
- The CMS TEAM model publishes its CDI calculation specification (September 2025): block group, 18 ACS variables, national z-scores, PCA-derived weights, rescaled to mean 100 and SD 20, percentile 1-100, and a beneficiary is flagged above the 80th percentile ([CMS TEAM CDI specification](https://www.cms.gov/files/document/team-cdi-calc-specs.pdf)). That was read through a tool's account of the page; the weight formulas were in images the tool could not read. ACS vintages roll forward by performance year (PY1 uses 2019-2023).
- Consequence (decided): the ADI was the payment-model index through performance year 2024 and remains the most-used research index; the CDI is the payment-model index since 2025. The policy motivation for both papers is worded "in the payment models I could confirm" (MSSP, Medicare Advantage, Medicaid and state uses were not re-checked).
- Decided: the CDI is a primary index in B/C, because it has a live 80th-percentile cutoff, a public spec, and is the ADI's standardized successor. Papers A and B/C now share the same two block-group indices (ADI and CDI), so the reconstructions are built once in A and reused here. The question split is: A asks how reliable the classifications are under ACS sampling error; B/C asks what is inside the indices.

## 4. Decisions on record (owner answers, 2026-12-28)

| # | Decision |
|---|---|
| 1 | ADI, SVI and SDI are primary, and (decision of the second round) the CDI is added as a primary index. NDI (Messer) and Yost are included only if they are as widely used as the others and only if including them does not limit the analysis. Evidence of use must be gathered (step L3). |
| 2 | **Option E (section 5.3), decided:** two families with no cross-family claims. Block-group family: ADI (Paper A's reconstruction), a standardized-ADI variant and the CDI. Tract family: SVI, SDI and optionally NDI and Yost. The poverty-only baseline is common to both. The ADI-to-tract population-weighted aggregate appears only as a labeled sensitivity; a block-group rebuild of SVI and SDI (option B) only as a sensitivity if G0 shows good reproduction. |
| 3 | Outcome-free. Predictive comparison is an optional later follow-up (paper D), not part of B/C. |
| 4 | Keep the paper focused on existing indices; no new constructions. Our own housing and transportation findings stay out (they belong to paper E). Only factor-structure and internal-consistency diagnostics of the existing indices are included, as a short section, moved to the supplement if it changes no interpretation. **Confirmed by the owner (second round).** See section 6.4 for the reasoning. |
| 5 | Vintages: latest release of each index plus one earlier (about 2015-2019). Vintage is one dimension of the multiverse. Temporal stability as its own question (paper F) stays separate. |
| 6 | Sequencing: research now; implementation after Paper A clears its reconstruction gate. Repo read access for the R7 audit was approved on 2026-12-28; it is requested only after the owner has saved Docs 2 and 3. |
| 7 | Multiverse: a fixed, pre-specified grid of a few hundred specifications. |
| 8 | Claim as in section 1. |

Also decided on 2026-12-28: Doc 2 (Paper A/D) is amended to include the CDI as a second index, with the ADI as the validated anchor and the CDI labelled "specification-faithful, unvalidated" behind a feasibility gate (Doc 2, A0.4 and A1b). If that gate fails, the CDI work moves to this paper in whatever form is possible.

Carried over from Doc 1/Doc 2 and still binding: public data only; no outcome-fitted construction; analysis plan frozen (git tag plus plan hash) before any outcome data (none planned here); `--acs-year` kept on every stage; no public software release; package name stays `tractwise`; employer-conflict review is not an issue.

## 5. Indices, data and geography

### 5.1 Indices in scope

| Index | Geography it is published at | Construction in one line | Status to confirm | Role |
|---|---|---|---|---|
| ADI (Neighborhood Atlas) | Block group | 17 ACS variables, 1990-derived factor weights, unstandardized dollar variables, national percentile 1-100 ([Singh 2003](https://doi.org/10.2105/AJPH.93.7.1137); [Kind 2018](https://doi.org/10.1056/NEJMp1802313)) | v4.0.1 file already on the owner's disk; reconstruction from Paper A | Primary (validated anchor) |
| SVI (CDC/ATSDR) | Tract and county | 16 ACS variables, 4 themes, percentile ranks summed, then ranked again; equal weights ([CDC/ATSDR SVI 2022 documentation](https://www.atsdr.cdc.gov/place-health/media/pdfs/2025/01/SVI2022Documentation.pdf)) | 2022 release (ACS 2018-2022) documented; whether a 2024 release exists is unconfirmed [VERIFY] | Primary |
| SDI (Robert Graham Center) | Tract, ZCTA, PCSA | 7 ACS variables, factor-analysis weights, centile scores ([Butler 2012](https://doi.org/10.1111/j.1475-6773.2012.01449.x), not read in full; [Graham Center SDI page](https://www.graham-center.org/maps-data-tools/social-deprivation-index)) | Most recent download is 2022 (ACS 2018-2022) per the Graham Center page | Primary |
| CDI (CMS) | Block group | 18 variables, PCA weights, 80th percentile flag in TEAM (section 3; input table in Doc 2 section 3.4) | Public spec; no official file obtained; built from the spec and labelled "specification-faithful, unvalidated" | Primary (decided 2026-12-28) |
| NDI (Messer) | Tract | PCA of census variables ([Messer 2006](https://doi.org/10.1007/s11524-006-9094-x), not read in full); an R package computes it | Usage prevalence not checked | Optional (decision 1) |
| Yost | Tract | Census-based SES quintiles used in cancer registries ([Yost 2001](https://doi.org/10.1023/A:1011240019516), not read in full) | Usage prevalence and current data source not checked | Optional (decision 1) |
| NaNDA "ND" (3 income items) and sADI and ReADI | Tract / block group | Alternative standardized versions used in Lang 2026 | Not the same as Messer's NDI; ReADI has no open license (Doc 2) | Do not use ND by that abbreviation for Messer's NDI. ReADI only with the author's permission. |

Requirement for every index: reproduce it from ACS tables with our own code and compare to the official file (gate G0). The agent must not treat a third-party reconstruction as the official index.

### 5.2 Data

ACS 5-year tables per the existing repo conventions (`acs/`, `registry.py`, `config/variables.yaml`), keyed by `--acs-year`. Production vintage 2020-2024; earlier vintage 2015-2019. Population denominators needed for weighting. A poverty-only baseline needs the ACS poverty rate (B17001 or the C17002 ratio table at tract; check block-group availability, since B17001 was absent from the block-group replicate list). Uncertainty propagation is out of scope here and belongs to Paper A; B/C reports whether conclusions change on tracts or block groups with large margins of error only as a flag, not as a full analysis.

### 5.3 The ADI cross-index problem: alternatives (decision 2)

Default (A) is accepted. For completeness, the options:

- **A. Default.** ADI within block group; cross-index at tract with no ADI; ADI-to-tract population-weighted aggregate as a labeled sensitivity. Cheapest and cleanest. Cost: the headline cross-index comparison omits the most-used research index.
- **B. Block-group family.** Rebuild the SVI and SDI formulas at block group from ACS tables and compare all indices there. Gains a like-for-like comparison. Costs: the block-group SVI and SDI are our reconstructions, not official products; block-group ACS noise is larger; some inputs may lack block-group tables. Only the CDI and ADI families are native at block group.
- **C. Aggregate the ADI to tract as the main analysis.** What Lang 2026 did (population-weighted means). Simple and comparable with the literature, but it averages away exactly the block-group structure the ADI was built for, and it makes B/C look like a re-run of Lang.
- **D. Apply the ADI formula to tract-level ACS inputs.** Gives a tract ADI, but it is a new construction, which decision 4 excludes.
- **E. Two separate families, no cross-family claims.** Block-group family: ADI, standardized-ADI variant, CDI. Tract family: SVI, SDI, optionally NDI and Yost. Each family gets its own effective-weights and multiverse analysis; only the poverty-only baseline is common to both. Cleanest of all, with no forced comparison, but the paper then says less about "which index to choose".

My recommendation: A as the headline with E as its structure (two families), and B as a sensitivity only if G0 shows the SVI and SDI formulas reproduce well at block group. Reject D; use C only as the labeled sensitivity.

## 6. Methods

### 6.1 Effective weights (RQ1)

Nominal weight is what an index states (equal weights, factor loadings). Effective weight is how much each input actually moves the composite across areas. Use the correlation ratio (first-order sensitivity) of the composite on each input as the importance measure, because it handles linear and nonlinear aggregation and is the standard in the composite-indicator literature ([Paruolo 2013](https://doi.org/10.1111/j.1467-985X.2012.01059.x), not read in full; [Becker 2017](https://doi.org/10.1016/j.ecolind.2017.03.056), not read in full). For rank-based indices (SVI percentiles of summed percentiles, SDI centiles), compute importance on the inputs as the index transforms them, and report importance both before and after the final ranking step. Report importance shares next to nominal shares per index and per theme or domain. The repo's earlier importance-share code (the 0.378/0.370/0.252 versus 0.294/0.306/0.400 result in Doc 1) is the template; the agent must audit it before reuse (step R7).

Hypothesis H1: for the ADI, dollar-valued inputs carry importance far above their nominal share (replicating Petterson and Hannan); for the SVI, importance differs from equal weights because inputs are correlated and the poverty-related inputs share variance; for the SDI, importance differs from the factor-analysis weights. H1 is stated qualitatively because I have no prior numbers for SVI and SDI; the agent reports what it finds.

### 6.2 Redundancy against poverty (RQ2)

Baseline: the area poverty rate alone, and as a second baseline median household income (a dollar-valued baseline that mirrors the Mode 2016 finding). For each index and cutoff used in practice (SVI top decile flag at the 90th percentile per its documentation, ADI 85th and 90th percentiles per Paper A, CDI 80th percentile per TEAM, deciles and quintiles for research use), compute: Spearman agreement; share of the index's flagged set also flagged by the baseline (and the reverse); population-weighted version; variance of the index explained by the baseline (R-squared, rank-based); partial association of each theme with the index net of poverty. Report in a way that separates "poverty reproduces the index" from "poverty and the index are both noisy versions of the same thing", which an outcome-free analysis cannot tell apart; state that limitation explicitly. This is the outcome-free counterpart of the outcome comparisons in [Rossi 2025](https://doi.org/10.1097/mlr.0000000000002272) and [Lou 2023](https://doi.org/10.1016/j.healthplace.2023.102997) (not read in full).

### 6.3 Construction multiverse (RQ3)

A pre-specified grid, a few hundred specifications (decision 7), frozen before any run (plan hash). The method follows [Steegen 2016](https://doi.org/10.1177/1745691616658637) and [Simonsohn 2020](https://doi.org/10.1038/s41562-020-0912-z) (both not read in full); [Young 2016](https://doi.org/10.1177/0049124115610347) (not read in full) is the multimodel-robustness reference. The nearest index-specific precedent is the uncertainty-and-sensitivity framework of [Saisana 2005](https://doi.org/10.1111/j.1467-985X.2005.00350.x) (not read in full) and [Tate 2012](https://doi.org/10.1007/s11069-012-0152-2) (not read in full).

Candidate dimensions (the agent proposes the final grid for owner approval at G1; keep each choice defensible, since the multiverse logic fails if indefensible options are included):

| Dimension | Levels |
|---|---|
| Input standardization | none (as published), z-score, percentile rank |
| Weighting | as published, equal, PCA first component, importance-equalized |
| Reference population | national, state |
| Geography | as published; block group versus tract where both exist |
| Vintage | 2020-2024 and 2015-2019 |
| Variable set | as published; drop-one for each input; swap in the substitutes other indices use |
| Small-population and missing-data handling | published rule; exclude; impute from the parent geography (the CDI and ADI differ here; [Lang 2026](https://doi.org/10.1093/haschl/qxag173) notes 56% of block groups are missing at least one 2022 NA-ADI item) |
| Cutoff | 80th, 85th, 90th percentile; deciles; quintiles |

Outputs: for each specification, the flagged set and its overlap with the as-published flagged set; the share of area-population that changes status in at least one specification; a variance decomposition of discordance across dimensions (which choices matter); a specification-curve figure. A caution to carry into the writing: a multiverse can be criticized as "so what" and as treating all paths as equally plausible (a point I have not traced to a specific paper; the agent should find the methodological critiques in step L1). The paper must state why each level is defensible.

### 6.4 Structural diagnostics (RQ4), kept short

This answers owner question 4. Your instinct is largely right. Applying a factor-structure check to the existing indices (does the SVI's four-theme structure hold, do ADI and SDI inputs load on one factor, is each index's internal consistency adequate) is analysis of the existing indices, not a new construction, so it does not violate the "no other constructions" rule. It would also not muddy the paper if it stays a single short section. But it earns little: SVI and SoVI internal consistency have been criticized already ([Spielman 2020](https://doi.org/10.1007/s11069-019-03820-z); [Jurecka 2025](https://doi.org/10.1177/00333549251313986); [Vogel 2026](https://doi.org/10.1371/journal.pone.0355673), all not read in full), so it is low novelty. What would muddy the paper is the other half of our structural work, the 14 housing variants, the C3 pillar result and the urban/rural invariance tests. Those stay out and belong to paper E. Recommended scope: one table of factor diagnostics per index (KMO, first-factor variance, loadings, alpha, with the single-factor caveat that rotation is irrelevant), used only to interpret the effective-weights results (for example, "the index's nominal themes are not distinguishable, so theme-level importance is not meaningful"). If that table does not change any interpretation, move it to the supplement.

### 6.5 Metrics and conventions

Repo conventions apply: label-asserting registry, `--acs-year` on every stage, raw data lossless, provenance manifest, reports generated from code, `OQ-` open-question IDs in `docs/open_questions.md`, `data/` gitignored, Puerto Rico excluded unless explicitly handled (note the SVI has no Puerto Rico tracts per [Lang 2026](https://doi.org/10.1093/haschl/qxag173)). The ADI file is never committed.

## 7. Phases and stop-and-report gates

| Phase | Work | Gate (agent stops and reports; the owner decides) |
|---|---|---|
| G0 | Reproduce SVI 2022 and SDI 2022 from ACS tables and compare to the official files. Reuse Paper A's ADI reconstruction only after A's fidelity gate (Spearman at least 0.99 and at least 95% agreement on the 85th and 90th percentile sets). Apply the same bar to the SVI and SDI as a proposed default. Reconstruct the CDI from the TEAM specification and report how well it can be checked (there is no official file to compare to; report this). | If the bar is missed for any index, stop; the agent does not choose a fallback. |
| G1 | Propose the final multiverse grid, the baselines and the importance method on the real data's marginal distributions (no flagged-set results yet). | Owner approves grid, then plan hash and git tag. |
| G2 | Run effective weights and redundancy (6.1, 6.2) and report which version of the claim (section 1) the evidence supports. | Owner decides framing. |
| G3 | Run the multiverse (6.3). | Owner reviews before any writing. |
| G4 | Structural diagnostics (6.4), figures and tables, manuscript skeleton. | Owner review. |

Dependency: G0 for the SVI and SDI does not depend on Paper A and can start when the owner approves this brief. Everything involving the ADI waits for Paper A's A1 gate.

## 8. Remaining research the agent must do before claiming novelty

| Step | Task | What would change the plan |
|---|---|---|
| L1 | Systematic search for multiverse, specification-curve, uncertainty-and-sensitivity or "researcher degrees of freedom" analyses of deprivation, vulnerability or SES indices (health, geography, hazards, economics). Include PubMed, OpenAlex, Google Scholar and preprints. | A prior multiverse paper turns B into an extension. |
| L2 | Search for prior effective-weights or importance analyses (correlation ratio, Sobol, dominance analysis) applied to SVI, SDI, NDI, Yost or CDI. | If SVI and SDI are already done, RQ1 shrinks to the CDI and the cross-index comparison. |
| L3 | Evidence on use: citation counts, federal and health-system uses, packages and downloads for each of SVI, SDI, ADI, CDI, NDI, Yost, for decision 1. | Sets whether NDI and Yost are in. |
| L4 | Read in full the papers marked "not read in full" that the final claims depend on, starting with [Petterson 2023](https://doi.org/10.1093/haschl/qxad063), [Hannan 2023](https://doi.org/10.1377/hlthaff.2022.01406), [Gladish 2026](https://doi.org/10.1001/jamanetworkopen.2025.46800), [Jurecka 2025](https://doi.org/10.1177/00333549251313986), [Rossi 2025](https://doi.org/10.1097/mlr.0000000000002272), [Paruolo 2013](https://doi.org/10.1111/j.1467-985X.2012.01059.x), [Becker 2017](https://doi.org/10.1016/j.ecolind.2017.03.056). | Any claim that differs from section 2 here is replaced by what the paper says. |
| L5 | Current status of each index's latest release (SVI 2024? SDI after 2022? ADI v4 vintage, CDI final specification). Also whether federal tools such as CEJST and EJScreen still exist; they are out of scope but relevant context. | Sets the "latest vintage" level of the grid. |
| L6 | Policy check: which federal and state programs currently use which index and cutoff, for the paper's motivation and for Paper A's reframe. | Section 3. |
| R7 | Audit of the repo's frozen `construct/` modules and reports (importance shares, stability, factor diagnostics) for reuse. Needs read access to the repo again. | Determines what is reused in G2 and G4. |

## 9. Verified reference table

All DOIs resolved against Crossref on 2026-12-28; none flagged as retracted. The "read" column says how I saw the paper.

| Citation | DOI | How read |
|---|---|---|
| Lang 2026, rural-urban comparison of five indices (Health Affairs Scholar) | 10.1093/haschl/qxag173 | Full text (PubMed Central) |
| Petterson 2023, deciphering the NA-ADI | 10.1093/haschl/qxad063 | Abstract only |
| Hannan 2023, ADI overemphasis on home value | 10.1377/hlthaff.2022.01406 | Search snippet and abstract |
| Gladish 2026, ReADI and mortality | 10.1001/jamanetworkopen.2025.46800 | Abstract and snippets |
| Rossi 2025, comparing predictive power of SDI, ADI, SVI (Medical Care) | 10.1097/mlr.0000000000002272 | Working-paper draft via tool summary; published version not read |
| Lou 2023, comparing disadvantage indices at county level (Health & Place) | 10.1016/j.healthplace.2023.102997 | Abstract only |
| Rollings 2023, ADI versus SVI (PLOS ONE) | 10.1371/journal.pone.0292281 | Abstract and snippets |
| Limburg 2025, validating eight area-based measures (JAMA Health Forum) | 10.1001/jamahealthforum.2025.2669 | Abstract only |
| Kaalund 2022, population-level disadvantage indices (Milbank Q) | 10.1111/1468-0009.12588 | Abstract only |
| Robst 2024, Community Deprivation Index (Health Affairs Scholar) | 10.1093/haschl/qxae161 | Abstract only |
| Saba 2026, SVI Monte Carlo uncertainty | 10.1371/journal.pone.0354333 | Abstract only |
| Jurecka 2025, factor analysis of the SVI | 10.1177/00333549251313986 | Abstract only (PMC returned no full text) |
| Vogel 2026, SVI and firearm violence | 10.1371/journal.pone.0355673 | Search snippets |
| Spielman 2020, evaluating social vulnerability indicators | 10.1007/s11069-019-03820-z | Abstract only |
| Tate 2012, sensitivity analysis of social vulnerability indices | 10.1007/s11069-012-0152-2 | Snippet only |
| Mode 2016, neighborhood economic status and mortality | 10.1371/journal.pone.0154535 | Snippet only |
| Paruolo 2013, ratings and rankings | 10.1111/j.1467-985X.2012.01059.x | Abstract and arXiv snippets |
| Becker 2017, weights and importance, closing the gap | 10.1016/j.ecolind.2017.03.056 | Abstract only |
| Saisana 2005, uncertainty and sensitivity analysis for composite indicators | 10.1111/j.1467-985X.2005.00350.x | Abstract only |
| Steegen 2016, multiverse analysis | 10.1177/1745691616658637 | Abstract only |
| Simonsohn 2020, specification curve analysis (a publisher correction exists, DOI 10.1038/s41562-020-00974-w; not opened) | 10.1038/s41562-020-0912-z | Abstract only |
| Young 2016, model uncertainty and robustness | 10.1177/0049124115610347 | Not read |
| Singh 2003, ADI | 10.2105/AJPH.93.7.1137 | Not read |
| Kind 2018, Neighborhood Atlas | 10.1056/NEJMp1802313 | Not read |
| Butler 2012, SDI | 10.1111/j.1475-6773.2012.01449.x | Not read |
| Messer 2006, NDI | 10.1007/s11524-006-9094-x | Not read |
| Yost 2001 | 10.1023/A:1011240019516 | Not read |

Non-DOI sources: CMS TEAM CDI calculation specification (read through a tool's account, formulas not captured); CDC/ATSDR SVI 2022 documentation (search snippets); Graham Center SDI page (search snippet).

A DOI that failed verification and was dropped: the Schmidtlein 2008 SoVI paper (the DOI I recalled was not found). Do not cite it until its DOI is found.

## 10. Open items for the owner

Resolved on 2026-12-28:
1. CDI added as a primary index (and to Paper A). Resolved.
2. Paper A's policy framing reframed; Doc 2 revision 2 carries it. Resolved.
3. ADI handling: option E. Resolved.
4. Scope of the structural-diagnostics section: confirmed. Resolved.
5. Repo read access for the R7 audit: approved, requested after the owner confirms the documents are saved. Resolved, with the timing noted.

Still open:
6. NDI and Yost: decide after step L3 reports usage.
7. Whether to contact CMS (CMMI) for CDI reference values or code if Doc 2's gate A0.4 finds none (also listed in Doc 2 section 11). The agent must not contact CMS without approval.
8. Venue tier, which affects how much policy framing to include (also in Doc 2).

## 11. Risks

- Novelty on RQ1 for the ADI is nil and for the SVI/SDI uncertain until L2 reports. Mitigation: the section 1 fallback.
- Lang 2026 overlaps on classification agreement. Mitigation: different questions (choices, baseline, cutoffs, block group), explicit citation and differentiation in the introduction.
- The multiverse can be dismissed as arbitrary. Mitigation: pre-specified grid, defensibility argument per level, plan freeze.
- A poverty-only baseline cannot distinguish redundancy from shared measurement error without outcomes. Mitigation: state it; link to the optional outcome follow-up.
- The CDI reconstruction cannot be validated against an official file, and its specification was read only as text with the formula images missing. Mitigation: Doc 2's gate A0.4, the "specification-faithful, unvalidated" label, no claims about the CMS-run values. B/C reuses Paper A's CDI build and so inherits the outcome of that gate.
- Shared infrastructure: B/C depends on Paper A for both block-group reconstructions. A delay or failure of A's gates delays B/C; the section 7 gates already say so.
- Block-group data suppression and missing items (56% of block groups lack at least one 2022 ADI item per Lang 2026) affect the ADI family. Mitigation: the missing-data dimension of the grid.
