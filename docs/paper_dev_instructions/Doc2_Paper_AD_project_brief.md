# Doc 2 — Paper A/D project brief: ACS sampling error and the cutoffs that existing deprivation indices are used with

Audience: the coding agent in `tractwise-sdoh`. Written 2026-12-16. Read `Doc1_project_pivot_and_repo_plan.md` first (context, repo triage, owner decisions).

**Scope.** Paper **A** is the committed paper and is outcome-free. Paper **D** is an optional follow-up described in section 9; do not start it. B/C is a separate project; do not start it.

**Verification status of this brief.** Facts about policy, literature and Census/Neighborhood Atlas products come from web searches on 2026-12-16 (search snippets and page summaries, not full reads of the primary documents). Everything marked **[VERIFY]** must be confirmed by the agent against the primary source before it goes in a paper or drives a design decision. Bibliographic details of papers were not checked against publisher records.

---

## 1. Framing

**Working title.** "How reliably do ACS-based deprivation indices classify neighborhoods at policy cutoffs? Replicate-based uncertainty for the Area Deprivation Index."

**One-sentence result to aim for** (a hypothesis, not a finding): *A substantial share of block groups, concentrated in places with low homeownership and sparse samples, has a non-trivial probability of falling on the other side of the 85th/90th-percentile ADI cutoffs once ACS sampling error is accounted for, and the version of the ADI used in payment (unshrunk) is less stable than the shrunk v4.*

**Why it matters (motivation, hybrid methods-forward).** The ADI's national percentile rank has been used as a hard cutoff in Medicare payment programs (section 5). Block-group ACS estimates are noisy. The paper quantifies how much of the classification at those cutoffs is sampling noise. Policy is the motivating application, **not** the claim: do not argue that programs should or should not use the ADI.

**Contribution relative to the literature (section 6).** (i) block-group ADI (not SVI/SoVI at tract), (ii) exact replicate-based variance where Census provides replicates, with an explicit treatment where it does not, (iii) cutoff-specific misclassification metrics, (iv) comparison of the unshrunk ADI used by CMS with shrunk v4, (v) transparent, reproducible code (kept in the repo; a public software release is not a goal). Novelty is "moderate-high" per the owner's table and rests on a limited scan; the agent should extend the literature check (section 6.3).

## 2. Research questions and hypotheses

- **RQ1 (reconstruction).** Can the official Neighborhood Atlas ADI v4.0.1 national percentile ranks be reproduced from public ACS inputs to within the fidelity bar (section 4)? This is a gate, not a result.
- **RQ2 (misclassification).** For cutoffs c ∈ {85, 90} (primary) and {80, 95, decile boundaries} (secondary): what is, for each block group, P(rank ≥ c | ACS sampling error), and how many block groups (count, and population-weighted) are ambiguous (P between 0.2 and 0.8)? What is the expected number of block groups on the wrong side of c?
- **RQ3 (where).** How does instability vary by state, urban/rural (RUCA of the parent tract), homeownership, and block-group population size?
- **RQ4 (which inputs).** Which of the 17 inputs contribute most to rank variance in draws (variance decomposition), and does this align with the inputs that have no replicate-based variance?
- **RQ5 (shrinkage and vintage).** How much does v4 shrinkage reduce instability compared with the unshrunk 2015–2019 construction CMS used? (Comparison across vintages is descriptive: different data and geography.)
- **RQ6 (aggregate consequence).** For areas defined by ACS (e.g., counties, states), what is the interval around "share of population (and of population 65+) living in block groups with ADI ≥ 85", the quantity that mirrors the MSSP criterion?

Hypotheses (pre-specify; report whichever way they come out): H1: instability is concentrated where the heavily weighted, high-MOE inputs (median home value, rent, mortgage; see Petterson in section 6) are noisy, i.e., low-homeownership block groups. H2: the 85th and 90th percentiles are not more unstable than other percentiles in rank-width terms but matter more because they are cutoffs. H3: v4 shrinkage reduces but does not remove ambiguity.

## 3. Data

### 3.1 What already exists on disk
- Official ADI v4.0.1 block-group file: `data/raw/benchmarks/adi/US_2024_block_group_adi_v_4_0_1.csv` (+ ReadMe). Fields: `FIPS`, `ADI_NATRANK` (1–100 or suppression code GQ/PH/GQ-PH/QDI), `ADI_STATERNK` (state decile). **Ranks only; no raw scores.** Suppression: GQ >33.3% group-quarters housing units; PH population <100 and/or <30 housing units; QDI = missing a key factor in the ACS. National record count 242,297 including PR.
- Block-group population cache `bg_population_acs2024.parquet`.
- ACS tract pulls for 2019, 2022, 2024 (tract only; block-group pulls are new work).
- Tract replicate zips for six variables (50 states + DC) and the validation results in `docs/design_notes.md` (approximation vs exact SE ratios).
- SVI 2022 and SDI 2022 tract files for comparators.

### 3.2 What must be obtained
1. **ACS 2020–2024 block-group estimates and MOEs for every ADI input table** (Census Data API, `for=block group:*`). Tract and block group are available for the "select Detailed Tables"; **confirm the ADI tables are among them** [VERIFY].
2. **Block-group variance replicate files** (verified to exist, section 3.3): `www2.census.gov/programs-surveys/acs/replicate_estimates/2024/data/5-year/150/`, one zip per table and state (`TABLE_SS.csv.zip`; SS appears to be the state FIPS code, 01–72 [VERIFY]). Block-group layout is presumably the same as the tract files the repo already reads (`GEOID`, `ORDER`, `ESTIMATE`, `MOE`, `Var_Rep1..80`) [VERIFY by opening one file]. The host returns 429 under bursts (see `uncertainty/vre.py`'s throttled download). Also download the Census "Table and Geography List" (XLSX) and the average-weights documentation.
3. **For the 2015–2019 vintage:** ACS 2015–2019 block-group estimates (2010 block-group geography) and its replicate files, if released [VERIFY availability]. The official ADI for that vintage may not be downloadable: the Atlas FAQ summary lists only 2015, 2020 and 2024 vintages, all "updated to v4" [VERIFY]. The unshrunk "2019 ADI" CMS used (ACS 2015–2019) may therefore be unobtainable as an official file, so fidelity for that vintage can only be checked against ReADI/NaNDA or against any official file found. Report what is available before designing around it.
4. ADI construction documentation: Atlas methods/changelog, the Kind & Buckingham papers, the Singh coefficients, the v3.2 → v4.0 → v4.0.1 notes, and the shrinkage description in Robst et al. 2024 (empirical-Bayes shrinkage of block-group values toward the tract, based on block-group SE and between-block-group variance; applied before standardization). **Petterson (2023) reverse-engineered the NA-ADI with R² ≥ 0.999** (as reported on the ReADI page) [VERIFY in the paper]; use it as the template for the unshrunk reconstruction, and treat the v4 shrinkage as the hard part.
5. **Reference implementation: ReADI is NOT used as the method** (owner question, answered 2026-12-16). ReADI (Gladish, "corrected and updated implementation of the ADI") is R code on ACS 2018–2022 that fits its own one-factor, population-weighted factor model; its page gives no agreement figures with the Atlas ADI, does not implement v4 shrinkage, replaces the phone variable with internet access, is internally inconsistent about its population weight (√pop+1 in the text, log(pop) in the code), and carries "© All rights reserved" with no open license. It is a *different* index, not a replica. **We reconstruct the Atlas ADI ourselves** (section 4, A1) and validate against the official v4.0.1 file. ReADI may be run as an optional comparator if its code can be used with permission (the author is reachable at the address on its page), and its component-variable and imputation choices may inform ours as documented methods, but do not copy its code.

### 3.3 Block-group replicate coverage (checked 2026-12-16; confirm in A0)
**Answer to the feasibility question: missing replicates are not a blocker.** Evidence: the block-group (`150/`) replicate folder exists and lists about 73 tables; the Census release schedule also lists "5-Year Variance Replicate Estimates — Block Group". The listing was read through a page-summarizing tool, so no file was opened and the table list could contain summarizer errors.

Mapping of the ADI's 17 inputs (list from my recollection of the Atlas documentation **[VERIFY]**; table assignments are my best guess) to block-group replicate availability:

| ADI input | Likely source table | BG replicates? |
|---|---|---|
| Median family income | B19113 | **No** (no median tables at all) |
| Income disparity (log ratio, households <$10k to ≥$50k) | B19001 | Yes |
| % families below poverty | B17010 | Yes |
| % population below 150% poverty | C17002 | Yes |
| % single-parent households with children <18 | B11003/B11005 | Yes |
| % age 25+ with <9 years education | B15002 | Yes |
| % age 25+ without high-school diploma | B15002 | Yes |
| % employed 16+ in white-collar occupations | C24010 | Yes |
| % civilian labor force unemployed | B23025 | Yes |
| % owner-occupied housing units | B25003 | Yes |
| Median home value | B25077 | **No** (bins in B25075 do have replicates) |
| Median gross rent | B25064 | **No** (bins in B25063 do) |
| Median monthly mortgage | B25088 | **No** (bins in B25087 do) |
| % housing units without complete plumbing | B25047 | **No** |
| % without telephone (v3.2: internet access, B28002) | B25043 / B28002 | Yes |
| % households without a vehicle | B25044 | Yes |
| % households with >1 person per room | B25014 | Yes |

So **12 of 17 inputs have block-group replicates; 5 do not** (four medians and plumbing). Also absent at block group, though they exist at tract: B17001, B06009, B15003. The four median inputs are exactly those Petterson found dominate the unstandardized NA-ADI, so the *share of rank variance from inputs without replicate variance* is a headline diagnostic (RQ4), not a footnote.

Design consequences (decide in A0 with data; do not pre-commit):
- **M1 (default, owner-accepted):** medians use the published MOE (SE = MOE/1.645). Proportion inputs use exact replicate SEs where the variable comes from one table, replicate-propagated SEs for multi-cell statistics such as the income-disparity log ratio, and the Census approximation otherwise. Report which inputs got which method.
- **M2 (sensitivity, test in A0):** a bin-based replicate median: interpolate the median from each replicate's bin counts (B19101 for family income, B25075 for home value, B25063 for rent, B25087 for mortgage) and take the successive-difference variance. Check in A0 how closely the interpolated point median matches the published median; if close, M2 gives a replicate-based SE for the medians and a direct check on M1. If not close, use M2 only to calibrate a ratio of replicate-based to MOE-based SE.
- **M3 (sensitivity):** scale median SEs ×0.5, ×1, ×1.5, ×2.
- Plumbing (B25047) has no replicates; its SE uses the approximation, and its effect on ranks should be tiny (nearly universal); verify this.
- A covariance-preserving "recompute the ADI per replicate" cross-check is possible only for the 12 inputs with replicates (holding the 5 others fixed); it is a diagnostic of the independence assumption, not the headline.
- **What would make coverage a problem:** if M1 and M2 disagree materially on cutoff-crossing probabilities, claims must be stated as conditional on the assumed median SEs, and the paper should present the M1–M2 range. That limits the strength of the claim, not the feasibility of the paper.

## 4. Methods and phases

**Conventions to keep (from the repo):** registry-by-label with label assertion on every build; every stage takes `--acs-year`; seeds logged (`SeedSequence(seed).spawn`; draw d depends only on (seed, d)); raw data stored losslessly, cleaning a pure function of raw; provenance manifest entries for every download; reports generated from code (edit the generator, not the report); ADI file never committed; Puerto Rico excluded (owner decision OQ-PR), so national percentiles for reconstruction must be computed on the same universe as the Atlas does; **check whether the Atlas ranks include PR** (the ReadMe's 242,297 includes PR 2,555) and handle it explicitly.

### Phase A0 — Feasibility gates (stop and report at the end; no Monte Carlo before this)
- A0.1 **Coverage confirmation** (preliminary coverage is in section 3.3): download one state's block-group files for the 12 covered inputs' tables; confirm file layout and that estimates equal the API block-group estimates (as `validate-vre` did for tracts); confirm the ADI input list and table mapping against the Atlas documentation; open the Census Table and Geography List; test M2 (bin-interpolated medians vs published medians). Report the share of ADI weight on inputs without replicates. Same for 2015–2019 if feasible.
- A0.2 **Which official ADI files are obtainable** (2024 v4.0.1 on disk; others?). State what fidelity can be checked for each vintage.
- A0.3 **Pilot on one state (Delaware, 706 block groups, matches the ReadMe's state checksum):** reconstruct ADI and compare with the official ranks. Extending the existing Delaware pilot approach is natural.
- A0.4 Deliverable: `reports/A0_feasibility.md` + owner checkpoint.

### Phase A1 — Reconstruction (fidelity gate)
- Implement the ADI from ACS inputs per the Atlas methodology: Singh-style coefficients on the 17 variables, **nonstandardized** inputs in the NA-ADI, v4 shrinkage, ranks computed nationally and by state decile, suppression rules (population <100 or <30 housing units, >33% group quarters, missing key factor → QDI). Reproduce exactly how missing values and top-coded medians are handled; if undocumented, say so and test alternatives.
- **Fidelity bar (owner-approved default):** national Spearman ≥ 0.99 between reconstructed and official ADI_NATRANK, **and** ≥ 95% agreement on membership of the ≥85th and ≥90th percentile sets (report agreement separately for each cutoff, as Cohen's kappa and as raw proportion; also report agreement on state deciles and on suppression codes). Compute on the block groups scored by both.
- **If the bar is missed: stop and report.** Do not proceed to Monte Carlo. The report lists diagnostics and the owner's options (e.g., re-specify a documented "reconstructed ADI" as the object of study with transparent agreement statistics, or add NaNDA/ReADI as a comparator); the agent does not choose among them.
- Also run the same reconstruction as a "standardized ADI" variant (the 2025 Medical Care comparison and NaNDA use standardized elements) as a documented alternative construction, to be used only for sensitivity.

### Phase A2 — Uncertainty propagation
Primary design (fixed-specification, like the repo's current engine):
- Per block group and per input, SE from the best available source: exact replicate SE for inputs with block-group replicates (successive-difference formula, `exact_se` in `uncertainty/vre.py`); Census approximation (sum/proportion/ratio, ignoring covariance) for derived proportions without replicates; published MOE for medians; imputed CV for coded/null-MOE medians (existing OQ-NULLSE policy, re-estimated at block-group level; do not reuse the tract constants).
- Draws: truncated-normal around each estimate (existing engine), independent across variables and block groups, N = 500 minimum for exploration, **at least 2,000 for reported results** (the SVI-MC paper used 10,000; check Monte Carlo error on the cutoff probabilities and increase until it is negligible). 242k block groups × 17 inputs per draw: keep the engine's draw-organized design, chunk, float32 where safe, memory-mapped stores for per-draw ranks (uint16) as the repo does. The development machine is a MacBook Air (arm64), so benchmark before committing to N.
- Each draw: apply the **fixed** ADI specification (coefficients, and either (a) shrinkage re-applied within the draw using fixed SEs, or (b) shrinkage as in the published pipeline). **Implement both (a) and (b) if feasible and say which the headline uses.** Then compute national percentile rank (and state deciles) within the draw across all scored block groups.
- **Replicate-direct cross-check:** for inputs that have replicates, recompute the ADI with only those inputs varying across the 80 replicates, giving a covariance-preserving variance of the rank. Compare with the Monte Carlo variance as a validity check of the independence assumption.
- **Synthetic coverage check:** simulate a known truth, sample with known SEs, verify that nominal 90%/95% intervals cover and that cutoff-crossing probabilities are calibrated.

### Phase A3 — Cutoff-crossing and aggregate metrics (replace the quintile-stability metric)
The repo's "quintile unchanged in all draws" metric was too strict (29.7%); do not use it as the headline. For each block group and cutoff c:
- `p_above(c)` = share of draws with rank ≥ c; ambiguity band indicator 0.2 ≤ p ≤ 0.8 (also report 0.1–0.9);
- 95% percentile-rank interval (and its width, noting bounded-rank compression in the tails);
- expected misclassification count at c: Σ over block groups of min(p, 1−p) (relative to either the point-estimate class or the modal class; define one and state it);
- population-weighted versions (ACS total population; also ACS 65+ population as the Medicare stand-in, with the limitation stated);
- by state, RUCA class, homeownership decile, block-group population decile, and by "top contributor input missing replicates";
- RQ6 aggregates: for counties and states, the point estimate and 95% interval of the share of population (and 65+) in ADI ≥ 85 block groups; and the share that would change a hypothetical threshold (e.g., "≥ 20% of area in ≥85 block groups") — present as an illustration only.
- Variance decomposition of rank variance by input (leave-one-input-noise-out: add noise to one input at a time).

### Phase A4 — Comparators and secondary analyses
- Tract-level SVI and SDI (2022 files are on disk; the like-for-like run on ACS 2022 is already in the repo's convergent code): same Monte Carlo logic where replicate/approximation SEs exist, **no official cutoff semantics** claimed for them. Keep this to one table or supplement unless the owner wants more.
- Two vintages (RQ5), with block-group geography differences handled by analyzing each vintage separately.
- Sensitivity: median-SE scalar (×0.5…×2), shrinkage on/off, standardized vs non-standardized inputs, N draws, coded-income imputation on/off (as flagged in the repo), exclusion of low-population block groups.

### Phase A5 — Outputs
- Reports in `reports/`, generated from code: `A0_feasibility.md`, `A1_reconstruction.md`, `A2_uncertainty.md`, `A3_results.md` (checkpoint reports; each ends with open questions and a stop for owner review).
- Figures/tables for the paper: (1) coverage of replicate variance by input and share of ADI weight; (2) reconstruction fidelity; (3) distribution of `p_above(85)` and `p_above(90)`; (4) ambiguity share by state / urbanicity / homeownership; (5) variance decomposition by input; (6) county/state aggregate intervals; (7) unshrunk vs v4.
- No public release is planned (owner decision 2026-12-16). Keep code and reports reproducible for the paper's supplement; if outputs are shared later, never publish the Atlas's ADI values or ranks (section 7).

## 5. Policy context (motivation only; status as of 2026-12-16; all [VERIFY] before citing)

- **ACO REACH** (CMS Innovation Center): equity adjustment used a composite combining the ADI and dual-eligibility; PY2025 materials describe a "Population Score" ranging 1–150, with an upward adjustment for beneficiaries at or above the 90th percentile of Population Scores among the aligned population. The cutoff is on the composite, not on the ADI alone. ACO REACH **ends 2026-12-31**. Source: CMS ACO REACH PY2025 Financial Operating Guide (cms.gov/files/document/aco-reach-py25-fin-op-ovw.pdf).
- **LEAD Model** (successor, 2027–2036): CMS Request for Applications (cms.gov/priorities/innovation/files/lead-rfa.pdf). A full pass over the RFA text by an LLM page-reader found **no mention of the ADI**; not confirmed by a text search. The agent should download the RFA and grep for "Area Deprivation", "ADI", "deprivation", "underserved" if network access allows [VERIFY].
- **MSSP:** the CY2026 PFS final rule removes the health equity adjustment applied to ACO quality scores beginning in performance year 2026, and renames the "health equity benchmark adjustment" the "population adjustment" (based on dual/LIS proportions). 42 CFR 425.512 text (eCFR snapshot) still contains a criterion on the proportion of an ACO's assigned beneficiaries in block groups with ADI national percentile ≥ 85 for the quality-performance standard; the snapshot may predate the removal. The **CY2027 PFS** proposed rule (and any final rule issued in late 2026) was not checked [VERIFY].
- **ADI version CMS used:** the Health Affairs Scholar CDI paper (Robst et al. 2024) states that the ADI used in the HEBA was based on the 2019 ADI without shrinkage because of difficulty assigning 2020 block groups in Medicare enrollment data [VERIFY whether still true].
- **Medicare Advantage VBID** added ADI-targeted non-uniform supplemental benefits for CY2025 (Milliman, 2024); program status after 2025 not checked [VERIFY].
- **States/other:** Milbank Memorial Fund (2025) catalogs state use of area-level indices; ASPE/RAND (2022) landscape report.
- **Implication for framing:** federal ADI cutoffs have shrunk. Present the motivation as "ADI percentile cutoffs governed payment in 2023–2026 and are used elsewhere; how reliable were those classifications?". Do not claim a live LEAD or MSSP decision point without verification.

## 6. Literature (positioning; details unverified)

### 6.1 Directly relevant (found by search; bibliographic data to verify)
| Reference | Relevance |
|---|---|
| Kind AJH, Buckingham WR. Making neighborhood-disadvantage metrics accessible — the Neighborhood Atlas. N Engl J Med 2018;378(26):2456. | The ADI as distributed. |
| Neighborhood Atlas FAQ/ReadMe (neighborhoodatlas.medicine.wisc.edu) | Ranks only; suppression codes; "not valid" at other geographies. |
| Petterson S. Deciphering the Neighborhood Atlas ADI: the consequences of not standardizing. Health Aff Scholar 2023;1(5):qxad063 (author per earlier notes) | NA-ADI is dominated by home value, rent, mortgage and income because inputs are unstandardized; v3.2 vs v4 correlation 0.9452; eligibility mismatch at the 85th percentile across constructions; block-group MOEs for median home value are huge in low-homeownership groups (mean MOE $105,418 in the lowest decile). **Different problem** (construction), same cutoff. |
| Robst J, et al. The development of the Community Deprivation Index and its application to accountable care organizations. Health Aff Scholar 2024;2(12):qxae161. | Shrinkage adjuster; states ADI v4 includes shrinkage and HEBA used 2019 ADI without it; notes >72% of tracts have MOE > estimate for children under 5 in poverty. |
| Saba JA, Ash KD. Quantifying uncertainty due to sampling error in a social vulnerability index: a Monte Carlo approach. PLOS ONE 2026;21(8) (SVI-MC). | Closest competitor in method: 10,000 draws, CDC SVI, tract, eight southeastern states. Not block-group ADI, not cutoffs per se (check). |
| Tate E. Uncertainty analysis for a social vulnerability index. Ann Assoc Am Geogr 2013;103(3):526–543; and Tate E. Social vulnerability indices: a comparative assessment using uncertainty and sensitivity analysis (Natural Hazards, ~2012) | Monte Carlo on SoVI-type indices; rank confidence limits; construction-choice uncertainty. |
| Spielman SE, Folch D, Nagle N. Patterns and causes of uncertainty in the American Community Survey (Applied Geography ~2014; PMC4232960) | ACS tract MOEs on average 75% larger than 2000 long form; why. |
| Folch DC, Arribas-Bel D, Koschinsky J, Spielman SE. Spatial variation in the quality of American Community Survey estimates. Demography 2016;53(5):1535–1554. | Quality varies by place. |
| Spielman SE, Singleton A. Studying neighborhoods using uncertain data from the ACS: a contextual approach. Ann Assoc Am Geogr 2015;105(5):1003–1025. | Multivariate composites as a response to MOE. |
| Gladish N. Reproducible/"corrected and updated" ADI (ReADI), ACS 2018–2022; ngladish.github.io/ReADI. (A JAMA Netw Open 2026 paper on ReADI was noted in earlier work; not re-found [VERIFY].) | A separate index (one-factor, population-weighted), R code, no v4 shrinkage, no stated agreement with the Atlas ADI, no open license. Comparator at most; not our method. |
| NaNDA: Standardized ADI by block group, 2015/2020/2022 (openICPSR project 210581) | Public standardized recreation (not the official index). |
| Balanced Area Deprivation Index (bADI), arXiv:2506.08131 (authors not checked) | Alternative ADI weighting; describes ACO REACH use of ADI deciles. |
| Opinion/commentary on ADI in payment: Health Affairs Forefront ("ACO benchmarks based on ADI mask inequities"; a July 2023 Forefront piece defending the ADI as "the most scientifically validated social exposome tool"; authors not checked); AJMC contributor piece on thresholds; ATS 2025 abstract on ADI misclassifying a high-cost-of-living neighborhood | Context for reviewer questions about thresholds and validity. |

### 6.2 From earlier notes, not re-found this session [VERIFY all]
Boscoe et al., SSM Population Health 2022 (Yost index with replicate tables, ±8-percentile ranges); Hannan et al. 2023; Rollings et al., PLOS ONE 2023 (ADI vs SVI, R = 0.51); Limburg et al., JAMA Health Forum 2025; Schederecker et al., BMJ Open 2019 (weighting sensitivity); Sparks & Potter (bias from ignoring ACS MOE in Texas tract mortality models); Mooney et al. (non-differential error bias; bias persists with externally thresholded categories); Reardon et al. (segregation sampling bias); a JAMA Health Forum study reporting that the ADI explained ~0.02% of spending variation in value-based payment models.

### 6.3 What the agent should add
A structured search for: (i) any prior paper applying ACS replicate tables to the **block-group ADI** or to **threshold-based** deprivation classification; (ii) misclassification/ambiguity-band methods for percentile cutoffs in small-area data (small-area estimation literature, "classification uncertainty", "probability of exceedance"); (iii) the Boscoe et al. design as a template for replicate-table use; (iv) any 2025–2026 work on ADI v4 shrinkage validity. Record queries and dates in `docs/lit_scan_A.md`. **Absence is not proof of novelty**; the owner treats the novelty claim as provisional.

## 7. Constraints and risks

- **Data licensing.** The Atlas file may not be redistributed or committed. No public release is planned; if that changes, check the Atlas Terms of Use first [VERIFY].
- **The tract is not the ADI's unit.** Never aggregate ADI to tracts for Paper A analyses (the Atlas says other geographies are not valid). `load_adi_tracts` is for SVI/SDI convergence only.
- **Reconstruction fidelity may fail** (undocumented shrinkage details). The stop rule in A1 applies.
- **Median inputs without replicates** (four medians plus plumbing; section 3.3) weaken any blanket "replicate-based" claim; phrase claims precisely and report the M1–M2 range.
- **ACS 2020 inflation** of MOEs affects 2020–2024; state it; compare with 2015–2019 qualitatively only.
- **No beneficiary data**: consequences use ACS population; do not describe results as Medicare-beneficiary results.
- **Independence assumption** across inputs and block groups; the replicate-direct cross-check quantifies its effect where possible.
- **Competing groups** (Saba & Ash and others). Keep a dated log of searches; consider posting a preprint early once A3 is done.
- **Compute/memory.** Benchmark on the development machine; chunk; do not run all-states × large-N jobs without a time estimate and owner awareness.

## 8. Checkpoints and what to report

Stop after each of A0, A1, A2 (engine validated, synthetic coverage done), A3 (results). Each report must include: what was done, numbers, deviations from this brief and why, unresolved [VERIFY] items, open questions with proposed defaults. Never continue past a failed gate. Keep decisions in `docs/open_questions.md` using the repo's `OQ-` convention (suggested IDs: `OQ-A-VRE-BG` coverage, `OQ-A-FIDELITY`, `OQ-A-SHRINK`, `OQ-A-2019ADI`, `OQ-A-PR`).

## 9. Paper D (optional follow-up; do not start)

Scope: measurement-error-aware analysis of index–outcome associations (attenuation, regression calibration/SIMEX with heteroskedastic known error variance supplied by A2), showing how much conclusions about the ADI/SVI–outcome associations change. Blockers: it needs outcome data at a suitable geography (block-group outcomes are rare; tract outcomes are USALEEP 2010–2015 life expectancy, CDC PLACES [model-based, so circular with ACS], individual-level claims [not planned]). The owner has said individual-level outcome data are not currently planned. If pursued: freeze an analysis plan before touching outcomes (git tag + plan hash), no outcome-fitted construction, and treat prior ACS-error-correction literature (Sparks & Potter; Mooney et al.) as the baseline to beat. For now, design A2 outputs (per-block-group SEs and cutoff-crossing probabilities) so D can reuse them.

## 10. Owner decisions already made (do not re-ask)

Reconstruction accepted as the object of study, gated on agreement with NA v4.0.1 ranks; vintages 2015–2019 and 2020–2024; ADI primary with tract SVI/SDI secondary; ACS 65+ population as the beneficiary proxy; employer/conflict review not an issue; fidelity bar = Spearman ≥ 0.99 and ≥ 95% cutoff agreement (stop and report if missed). Answers of 2026-12-16: (1) a mixed design (replicate-based for inputs that have replicates, published-MOE-based for medians) is acceptable, as it was in the original repo; (2) a reconstruction-only analysis of the 2015–2019 vintage is acceptable if no official file can be obtained, labelled as such; (3) no software release is wanted (paper G is not a goal; focus on the research); (4) the package name `tractwise` stays. We reconstruct the ADI ourselves; ReADI is not the method (section 3.2, item 5).

## 11. Open questions for the owner (put in `reports/A0_feasibility.md`; none block A0)

1. Whether to approach the ReADI author for permission to run her code as an optional comparator.
2. Venue tier (soundness-reviewed vs health-policy journals), since it affects how much policy framing to include.
