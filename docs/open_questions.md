# Open questions for the owner

Every unresolved decision, with the default the agent is using. **DECISION** marks items that need an answer
before Checkpoint B or C. Status: `open` unless noted. Last updated: Phase 1 (Checkpoint A).

## Resolved by the owner (for the record)

| ID | Decision | Date |
|---|---|---|
| OQ-NAME | Package and CLI are named `tractwise` | 2026-11-01 |
| OQ-OVARS | `O`-status variables: existing implementation's intent is authoritative, resolved by label to explicit cells | 2026-11-01 |
| OQ-ELDALONE | `SUP_ELDALONE` numerator = `B11010_005E` + `B11010_012E` (replacing the earlier `_003E` + `_008E`) | 2026-11-01 |
| OQ-LEGACY | Legacy-only variables dropped; the registry is the single source of truth | 2026-11-01 |
| OQ-ADI | Owner downloaded ADI (block group) into `data/raw/benchmarks/adi/` (done 2026-12-11; see OQ-ADI-FILE) | 2026-11-01 |
| OQ-EXCL-1 | Complete-case is applied within each domain on that domain's core variables. A domain is scored whenever its own core variables are complete (a missing median income does not block housing or transportation). A tract enters the composite dataset only if all three domains are scored. No imputation; no variable dropped. Provisional until the plan freeze (Checkpoint C) | 2026-11-01 |
| OQ-ZVALT-1 | **(figures corrected 2026-11-01; owner reconfirmed the exclusion)** `TRN_ZV_ALT` excludes the pooled taxi/ride-hailing/motorcycle/bicycle/other cell (`B08141_027E`); `TRN_ZV_ALT_POOLED` is registered as a sensitivity variant. Departs from the spec wording (bicycle is not counted). Reasons: the pooled category (all-worker B08301 mix, national; the zero-vehicle mix is not published) is about 58% "other means", 23% bicycle, 13% taxi/ride-hailing and 6% motorcycle; its share is higher in rural tracts and Alaska, and its MOE exceeds the estimate in 97% of tracts | 2026-11-01 |
| OQ-TOPCODE | Option B: median household income is left as published; the 553 top-coded (250,001) and 5 bottom-coded (2,499) tracts are flagged (`INC_MEDHHI_TOPCODED`, `INC_MEDHHI_BOTTOMCODED`, `INC_MEDHHI_CENSORED`). **Revisit in Phase 3** (see below) | 2026-11-01 **Phase 3:** log and rank income variants tested (B §2); awaiting owner decision. |
| OQ-LABEL-1 | `TRN_TRANSIT` keyword relaxed from "Public transportation (excluding taxicab)" to "Public transportation"; cell `B08301_010E` unchanged. Census Subject Definitions 2024: public transportation has excluded taxicab since 2004; in 2024 only the taxicab category was relabelled "Taxi or ride-hailing services" | 2026-11-01 |
| OQ-LABEL-2a | `SUP_DISAB` = six "With one type / two or more types of disability" cells of `C18108` over `C18108_001E`. Checked against the Census 2024 5-year Table Shells and against `B18101` ("With a disability"): same national count (43,869,797) and identical in all 262 Delaware tracts | 2026-11-01 |
| OQ-LABEL-2b | `SUP_LEP` = the 36 `B16004` "well / not well / not at all" cells over `B16004_001E`. Checked against the Census 2024 Subject Definitions, the Table Shells, and subject table `S1601_C05_001E`: same national count (27,139,643) and identical in all 262 Delaware tracts | 2026-11-01 |
| OQ-PR | Option A: Puerto Rico stays excluded (50 states + DC). Listed as a limitation and a possible later extension. Basis (verified 2026-11-01): 981 tracts, 3.23M people (0.97% of the 50-state + DC population); USALEEP and PLACES exclude Puerto Rico; SVI 2022 and ADI include it; coverage of CDC WONDER, COVID, overdose and Medicare GV not checked | 2026-11-01 |
| OQ-CT | Option A: the current Census GEOID is the canonical key. `GEOID_LEGACY` (pre-2022 county-based code) is stored for 879 of 884 Connecticut tracts (the 5 water-only 99xx tracts, population 0, have none); `tractwise.geo.ct` maps legacy codes at load time, returning NaN for unmatched ones. Crosswalk: USDA RUCA file, tract codes identical. County-level sources need a separate rule (see below) | 2026-11-01 |
| OQ-VRE | Option A: Phase 2 uses the Census approximation formulas for every variable (uniform treatment), validated against replicate-based SEs where tract-level replicates exist (6 of the 9 non-median core variables; not `HOU_PLUMB`, `HOU_KITCH`, `TRN_NOVEH`; median income uses its published MOE). Delaware pilot (`scripts/pilot_vre_delaware.py`): approximation matches replicate SEs closely (median ratio 0.98-1.0) for 5 of 6 variables but overstates SE for `HOU_CROWD` (median x1.33; x2.9 when the numerator is 1-10). Limitation to state: uncertainty is conservative for rare variables | 2026-11-01 |
| OQ-2020-SENS | Option A: pre-specified two-tier sensitivity check. First choice: ACS 2021-2025 against 2020-2024 (swaps 2020 for 2025). Fallback if 2021-2025 is not released before the validation run: 2015-2019 against 2020-2024 through a 2010-to-2020 tract crosswalk (about 72% of 2020 tracts have a near-identical 2010 counterpart by land area), with unmatched tracts flagged; the plan must state that the fallback measures stability, not the pandemic effect. **Owner intends to compare against, and likely re-source the production index from, ACS 2021-2025 when it is released** (see the revisit table) | 2026-11-01 |
| OQ-LICENSE | Option A: code under Apache-2.0 (`LICENSE`, `NOTICE`, `pyproject.toml`); published index data and reports intended for CC BY 4.0. ADI data is never committed or redistributed (UW terms). Owner to confirm institutional/employer ownership before the public release | 2026-11-01 |
| OQ-FOOD | Option A: Food Access stays ACS-only and exploratory; relabel as "food assistance reliance" or fold into Income/Employment in Phase 3 after the redundancy gate (2.3). Evidence at decision time: `FOOD_SNAP` Spearman 0.70 with `INC_POV`; `FOOD_SNAP_POVSHARE` and `FOOD_SNAP_GAP` are exact complements (r = -1), so at most one of the pair is used; no non-ACS food data is downloaded | 2026-11-01 **Phase 3:** exploratory gate decision in B §13. |
| OQ-S5 | Do not use non-ACS transit supply; transportation stratification uses ACS-only options S1-S4 | 2026-11-01 |
| OQ-VEHWORKER | Option B: `TRN_VEH_PER_WORKER` stays the lower bound (excludes B08203_029E, 3+ workers with exactly 3 vehicles); new sensitivity variant `TRN_VEH_PER_WORKER_UB` adds that cell. National rate 12.3% (lower) to 16.0% (upper); tract Spearman 0.89; 41% of tracts change quintile. The 3+ workers / 4+ vehicles cell (B08203_030E) is also indeterminate and is in neither version | 2026-11-01 **Phase 3:** evaluated in vehicle-access cells (B §3-4); awaiting owner decision. |
| OQ-S3 | **Not preferred:** do not use stratification option S3 (car-free viability from `TRN_ZV_ALT` threshold). Reason from Checkpoint A §7: `TRN_ZV_ALT` is undefined for ~19.5k tracts (no workers in zero-vehicle households) and is noisy in many remaining tracts (24% of valid tracts have denominator < 20 workers), so S3 would drop or special-case roughly a quarter of tracts | 2026-12-08 |
| OQ-RUCA-INTENT | Transportation stratification should target **transit adequacy** (adequate-enough public transit so travel is not necessarily car-focused) vs car-dependent areas—not urbanization per se. RUCA urban/rural (S1) remains available as a proxy/sensitivity factor, but the delineation may need re-specification in Phase 3 toward S2/S4-style definitions | 2026-12-08 **Phase 3:** S1/S2/S4 stratification results in B §4; awaiting owner decision. |
| OQ-NULLSE | Coded median-income tracts (553 top-coded at 250,001, 5 bottom-coded at 2,499; the only cell with an estimate but no MOE) keep their composite eligibility and get an **imputed SE**: SE = CV x code, where CV is the median coefficient of variation of the k = 200 uncoded tracts nearest in estimate (one rule for both ends, one parameter). Imputed tracts are flagged (`SE_IMPUTED`); k = 100/400 sensitivity and with/without comparisons are reported. Owner reasoning: dropping bottom-coded tracts would remove the most deprived areas from summaries; the top-coded (least-studied) end need not drive design provided the method is defensible. Values at decision time: top CV 0.095 (SE 23,720), bottom CV 0.253 (SE 631); k sensitivity 0.091-0.098 and 0.223-0.258 | 2026-12-08 **Phase 3:** with/without comparison in B §11. |
| OQ-VRE (national validation) | Option A reaffirmed 2026-12-10 after the national replicate validation: keep approximation formulas for all variables and state the limitation (see the revisit table) | 2026-12-10 |
| OQ-GIT | Local commits on a working branch, never push; tag `analysis-plan-v1` only after owner approval at Checkpoint C | 2026-11-01 |
| OQ-PASSBASIS | Phase 3b pass basis: a housing set passes if it passes every criterion on the **raw run or the national-rank run** (both reported) | 2026-12-11 |
| OQ-SAMPLES-3B | Phase 3b: each candidate's weights are fitted on its own complete-case sample; all cross-candidate comparisons (and against `C1_base`) use the common intersection | 2026-12-11 |
| OQ-ADI-STD (interim) | ADI = published, non-standardized national rank only, labelled as such; revisit before the Phase 4 freeze (open item below) | 2026-12-11 |
| OQ-OPTIONAL-DOMAINS (decided) | Social support and food access stay out of the primary specification; `INC_LTHS`/`INC_UNINS` stay secondary-specification candidates and are not in the Phase 3b composites | 2026-12-11 |
| OQ-STANDARDIZATION (locked) | National z-scores primary, ranks secondary, locked by the Phase 3b addendum | 2026-12-11 |
| OQ-HOUSING-STRUCTURE (superseded) | Superseded by `docs/addenda/sdoh_phase3b_addendum.md`; the housing component is re-tested there (see OQ-HOUSING-VARIANTS) | 2026-12-11 |

## Paper A (pivot 2026-12-16; owner decisions 2026-12-28; briefs in `docs/paper_dev_instructions/`)

The index-construction line (Phases 3c-7, Phase 3b addendum, Addendum 2) is retired. OQ-HOUSING-VARIANTS, OQ-IMPORTANCE and OQ-SVI-DEFS below stay as
findings for B/C/E, not as pending decisions. Triage of the repo: `docs/pivot_triage.md` (awaiting approval).

| ID | Decision | Date |
|---|---|---|
| OQ-A-FIDELITY | Fidelity bar kept as written (national Spearman >= 0.99 and >= 95% agreement on membership of the >=85 and >=90 sets). A1 also **reports** the Jaccard of each set, raw agreement and the median absolute rank difference; these are not gates. Integer-rank/tie handling to be specified in A0 | 2026-12-28 |
| OQ-A-ESTIMAND | Name the quantity "classification ambiguity / stability" (perturbation around observed estimates), not "probability of misclassification"; the synthetic-truth study relates it to true misclassification. Title and hypothesis wording to be changed | 2026-12-28 |
| OQ-A-SHRINK (RQ5) | Primary comparison = shrinkage on vs off within ACS 2020-2024; 2015-2019 (unshrunk, CMS vintage) stays descriptive. Which shrinkage option, (a) re-applied in the draw or (b) as published, is the headline: to be recommended by A2 | 2026-12-28 |
| OQ-A-PR | Puerto Rico is **included** in the Paper A ranking universe (overrides OQ-PR for Paper A only); report with and without PR. 2,469 of 2,555 PR block groups are scored in the official file | 2026-12-28 |
| OQ-A-A4 | SVI/SDI comparison is included in the first pass as one table (needs new SVI/SDI input registries and uncertainty code; the existing registry holds the retired SDOH variables) | 2026-12-28 |
| OQ-A-PRESPEC | Commit `docs/paper_A_plan.md` and tag `paper-a-plan-v1` after A1 passes and before any real-data Monte Carlo | 2026-12-28 |
| OQ-GIT (update) | `phase3-construction` merged to `main` by the owner (PR #3). Paper A work is on `paper-a-adi`. Pivot tag `pre-pivot-index-construction` after the triage is approved. Push only when asked | 2026-12-28 |
| Open | ADI input list and table mapping (phone `B25043` vs internet `B28002` in v4.0.1), Singh coefficients (public? re-estimated in v4?), which program used which ADI version (REACH health equity benchmark adjustment vs MSSP 425.512), 2015-2019 block-group replicates and which Atlas vintage corresponds to ACS 2015-2019, sharing of reconstructed ranks (Atlas terms of use): all to be resolved in A0 | |

## To revisit in a later phase (owner-directed)

| ID | Revisit in | What |
|---|---|---|
| OQ-TOPCODE | **Phase 3 sensitivity checks** | Add log-income and rank-income variants of `INC_MEDHHI_INV` (and, if informative, capped income) to the sensitivity set. Report effects on scores, PCA/EFA loadings, domain structure and tract classification, using no outcome data. Decide there whether a transform should become primary. Reference numbers from Phase 1: skewness 1.32 raw vs -0.17 log; Pearson r with poverty -0.63 raw, -0.76 log, -0.72 rank; the 553 top-coded tracts contribute 10.5% of the variance of the raw variable; log income has a heavy low tail (40 tracts below z = -4). **Phase 3:** log and rank income variants tested (B §2); awaiting owner decision. |
| OQ-NULLSE | Phase 2 (Monte Carlo) and Phase 3 | Sample coded-income tracts with the imputed SE and report with/without comparisons in reliability and classification-stability summaries. Caveats to state: top-coded true values are >= the code (symmetric normal draw is a convention); the 5 bottom-coded tracts are an extrapolation (nearest uncoded tracts are 2-7x above the code) and their poverty pattern (68-88% with low unemployment) suggests student-heavy tracts (unverified); relevant to the log-income variant under OQ-TOPCODE. Report the 1,488 null-income tracts excluded from the composite as a separately labelled group. **Phase 3:** with/without comparison in B §11. |
| OQ-CT (county-level sources) | Phase 5 | 7 of 8 legacy Connecticut counties split across 2-3 planning regions, so county-level outcome or benchmark data cannot be mapped exactly by county. Decide per source: leave Connecticut out of that analysis, or use the Census 2022 county-subdivision relationship file with town-based weights. Also confirm which identifier each Phase 3/5 source uses for Connecticut (not yet checked for SVI and ADI). |
| OQ-2020-SENS | **When ACS 2021-2025 is released** (release date TBD per Census, schedule updated 2026-10-29; the 5-year API returned 404 on 2026-11-01 and again on 2026-12-08; the Census 2025 release schedule, updated 2026-10-29, still lists the 5-year release as TBD while the 2025 1-year estimates came out 2026-10-29) | Run `tractwise check-release` (exit 0 when the API serves it). Then, in order: (1) `tractwise verify-labels --acs-year 2025`; a label failure stops the build and is recorded, with no substituted cells; (2) `tractwise fetch`, `derive`, `inventory` for 2025 and rerun the Phase 1 checks (exclusions, sentinels, top-code flags, Connecticut and RUCA joins, variance-replicate coverage list for the new release); (3) compare 2020-2024 with 2021-2025 on variables, domain scores and tract classification; (4) owner decision: re-source the production vintage to 2021-2025 (then 2020-2024 becomes the 2020-containing sensitivity comparator). Make the decision before Checkpoint C if possible; a switch after the `analysis-plan-v1` tag would be an amendment to the frozen plan. Phases 2-3 must keep `acs_year` a parameter and not hard-code 2024. |
| OQ-LICENSE | Before Phase 7 release | Attach CC BY 4.0 to the published data/reports; confirm the copyright holder named in `NOTICE` (currently "Tractwise contributors") and any employer/university IP clearance. |
| OQ-FOOD | Phase 3 | Decide the domain's final name or fold-in after the redundancy gate; test `FOOD_SNAP_NET_POV` vs the SNAP pair; use only one of POVSHARE/GAP. Later non-ACS extension (USDA Food Access Research Atlas, VERIFY release and refresh) remains possible only as a labelled add-on. **Phase 3:** exploratory gate decision in B §13. |
| OQ-VEHWORKER | Phase 3 | Report `TRN_VEH_PER_WORKER` and `TRN_VEH_PER_WORKER_UB` side by side in the car-dependent stratum; drop the variable if the two disagree materially or it fails the redundancy gate (Spearman 0.63 with `TRN_NOVEH`). **Phase 3:** evaluated in vehicle-access cells (B §3-4); awaiting owner decision. |
| OQ-VRE | Phase 7 / Phase 3 | State the limitation in the methods and limitations text: approximation SEs ignore covariance and are conservative for rare numerators (`HOU_CROWD` median x1.23, x2.85 when the numerator is 1-10; `TRN_LONG60` x1.45 when 1-10); accurate (median 0.98-1.00) for the other four validated core variables; `HOU_PLUMB`, `HOU_KITCH`, `TRN_NOVEH` and other tables without tract-level replicates cannot be validated. Revisit option B only if the cross-variable covariance is needed. |
| OQ-ZVALT-1 | Phase 3 | Report `TRN_ZV_ALT_POOLED` beside `TRN_ZV_ALT` only if S4 (or another retained use of `TRN_ZV_ALT`) remains in the specification. **S3 is not preferred** (owner, Checkpoint A review): undefined for ~19.5k tracts with no zero-vehicle workers, and noisy where the denominator is small. |
| OQ-ZEROINFLATE | Phase 3 | For zero-inflated housing/transport variables (`HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_CROWD`, `TRN_NOVEH`): report Spearman correlations alongside Pearson in redundancy/structure checks, and consider a rank (percentile) construction variant because Pearson/PCA/EFA are sensitive to the skew. **Phase 3:** zero-inflated variables handled via rank variants (B §2, §6); awaiting owner decision. |
| OQ-RUCA-INTENT | Phase 3 | Re-specify the transportation split around transit adequacy (vs car-focused), not RUCA urbanization alone. Keep S1 as a proxy/sensitivity option; prioritize testing S2 (transit-share threshold) and S4 (continuous viability weighting). Decide the primary stratification definition before plan freeze (Checkpoint C). **Phase 3:** S1/S2/S4 stratification results in B §4; awaiting owner decision. |

## Open

### Phase 3 construction decisions (Checkpoint B; evidence in `reports/B_construction.md`)

Recommendations are the assistant's, based on the spec 7.5 criteria in priority order; none has been adopted.

- **OQ-HOUSING-STRUCTURE:** the housing core fails the coherence gate. `HOU_CROWD` is uncorrelated with the other three
  variables (|r| <= 0.05), `HOU_MOBILE` is weak (r 0.14-0.24), and the one-factor model reduces to plumbing/kitchen
  facilities (loadings 1.00, 0.77, 0.25, 0.00; PC1 46%, parallel analysis retains 2 factors). Neither proposed split fixes
  it (quality/structure: weak; cost/crowding: loadings 0.27-0.52). *Options:* (A) keep the four core variables as a
  **formative** domain (equal-weight index of listed conditions; no factor model); (B) split into two domains in the
  composite; (C) reduce housing to plumbing/kitchen only. *Recommendation:* A for the primary specification (spec 7.5
  criterion 1 allows "handled as formative"), B and the factor-score variants retained as pre-registered secondary specs.
- **OQ-TRANSPORT-STRUCTURE:** same finding for transportation, plus the stratification question
  (supersedes the defaults under `OQ-RUCA-INTENT` and `OQ-TRANSIT-THRESHOLD`). Core variables split into *vehicle access*
  (`TRN_NOVEH`, `TRN_VEH_PER_WORKER`, r = 0.85) and *commute burden* (`TRN_LONG45/60`, `TRN_MEANTT`); the two are nearly
  uncorrelated, and loadings are not stable across regions and urban/rural (Tucker 0.63-0.69). `TRN_NOVEH` is associated
  with poverty in both strata (Spearman 0.41-0.52 within S1 and S2 strata), so the data do not show that it "means
  something different" in car-dependent areas; long commutes are weakly *negatively* associated with poverty.
  RUCA urban (S1) and transit-viable (S2) agree on only 28-41% of tracts, so S1 is a poor proxy for transit adequacy.
  Against the unstratified score (equal weights, handling (b)), stratification changes the transportation quintile of 29-33% of tracts for S1, about 65% for S2 (small transit-viable stratum, within-stratum standardization), 25-35% for S4. *Options:* (A) formative, unstratified core
  (equal weights) in the primary specification, stratified S1/S2/S4 variants as secondary specs; (B) adopt S2 (t = 5%) as
  primary stratification; (C) split transportation into the two subdomains. *Recommendation:* A. Please say which
  stratification definition, if any, should be primary (spec requires this before Checkpoint C). `TRN_TRANSIT` is not
  scored (orientation is conceptually ambiguous); it only defines strata.
- **OQ-STANDARDIZATION:** equal-weight national z-scores are dominated by a few extreme tracts in zero-inflated variables
  (kurtosis up to 36; in the housing core, 17% of top-decile tracts get >= 80% of their positive z from one variable).
  The rank (percentile) variant is robust but discards magnitude. *Options:* (A) z-scores primary, ranks secondary;
  (B) percentile ranks primary (SVI-style); (C) z-scores with an a priori cap (adds an assumption, not recommended).
  *Recommendation:* A, because it is simpler to explain and keeps magnitudes, with B pre-registered as a secondary spec
  (domain-level Spearman between the two: 0.92-0.99).
- **OQ-OPTIONAL-DOMAINS:** justification gate (`reports/B_tables/gate_decisions.csv`): `INC_LTHS` and `INC_UNINS` pass;
  `INC_PUBASST` and `INC_GINI` fail (loading < 0.4); all housing and transportation candidates fail (core domain not
  coherent); social support fails (negative `SUP_LEP` loading; r = 0.67 with the income domain); food access cannot be
  assessed with 2 indicators (r = 0.50 with income). *Recommendation:* primary = the three core domains; `INC_LTHS`,
  `INC_UNINS` (and the optional domains) enter only as pre-registered secondary specifications. Convergent validity with
  SVI/SDI rises when support/food are added (0.84 vs 0.73 with SDI in the ACS 2018-2022 run), which is a reason to keep them as secondary specs,
  not a reason to adopt them.
- **OQ-ADI-FILE (resolved 2026-12-11):** owner supplied `US_2024_block_group_adi_v_4_0_1.csv` (ADI 2024 v4.0.1, built on ACS 2020-2024; 242,297
  block groups, matching the file's checksum). Aggregated to tracts by `construct/adi.py` (population-weighted mean of scored block-group national
  ranks, ACS 2020-2024 B01003 populations, scored population share >= 50%; unweighted mean as sensitivity) and added to the 2020-2024 convergent
  analysis. The Atlas says tract linkage is not a validated approach; this is stated in the report. The file stays out of the repository.
- **OQ-ADI-STD (owner decision):** the "standardized ADI" of the Medical Care 2025 comparison (standardized input elements, equal weights, per the
  paper) cannot be rebuilt from the published file; it needs the 17 block-group inputs plus the Singh loadings, and the authors describe their own
  replication as approximate. Options: (A) published rank only (current); (B) build a documented replication labelled "ADI-std replicate".
  Needed before the Phase 4 freeze if the standardized ADI is to be a comparator (spec 9.x).

### Phase 3b housing variants and composite weighting (Checkpoint B2; evidence in `reports/B2_housing_composite.md`)

Recommendations are the assistant's; none has been adopted.

- **OQ-HOUSING-VARIANTS (owner decision):** Part A tested 14 sets (8 parents, 6 sensitivity sets) on raw and rank runs (28 tests). Only `C3_lowincome`
  (cost burden within four disjoint tenure-by-income groups) passes all six criteria, on the rank run only, with a smallest ML loading of 0.4008. No
  conditions set (Test B) and no SVI-style set (Test C) passes. By the fixed decision logic the candidate is `H_COST` (`housing_cost`, one pillar); the A.7
  fallback is not triggered. Concerns: marginal loading; raw run fails (0.31); 14.4% of tracts (13.8% of population) unscored; the score is **negatively**
  correlated with income-domain deprivation (Spearman -0.37), with the four-core housing score (-0.38), with ADI (-0.71) and with SVI overall (-0.20), i.e.
  it measures where income-limited households are squeezed by local prices rather than tract deprivation; Monte Carlo reliability 0.83 for the domain,
  8% of tracts keep their quintile in all draws. *Options:* (A) adopt `H_COST` as the Housing domain; (B) keep the Phase 3 four-core formative housing as
  primary and `H_COST` as a secondary spec; (C) invoke the A.7 fallback; (D) iterate on further definitions. *Recommendation:* B or C.
- **OQ-IMPORTANCE (owner decision):** importance-equalized domain weights (importance = squared Pearson correlation of domain and composite, nonparametric
  100-bin check; SLSQP with multistart and simplex grid check; fixed at 3 decimals on the 2020-2024 reference). `C1_base`: nominal shares 0.38/0.37/0.25,
  weights 0.294/0.306/0.400. `H_COST`: nominal shares 0.21/0.21/0.58, weights 0.415/0.414/0.171 (driven by the negative income-housing correlation). Decide
  whether `W_importance` is a production option or only a diagnostic, and the refit policy across vintages (spec Section 11).
- **OQ-SVI-DEFS (owner confirmation):** (1) The SVI 2022 housing-cost burden (S2503; owner/renter cost burden >= 30% and household income < $75,000) is
  built here from `B25106` cells, not the subject table; reproduced exactly on ACS 2018-2022 (national counts and every tract identical for burden, 10+
  units, mobile homes, crowding). (2) `B25074` and `B25095` share percent breakpoints, so no cell straddles 30%. (3) `HOU_SVI_HBURD` mixes household
  income into the measure; `C3_lowincome` makes the income split explicit. (4) 'No telephone service' and 'no heating fuel' are not SVI 2022 items.

### Vintages

- **OQ-2015-LABELS:** ACS 2011-2015 (needed to pair with USALEEP) uses a different label format (no trailing colons;
  "no wife present"; "Worked at home"). The registry's regexes do not match; a format-normalized resolution is required
  in Phase 3/5. *Default: do later.*

### Project / process

- **OQ-B1:** interpretation of baseline model B1 (race/ethnicity composition as a control). *Default: report B0 and B1
  side by side, as in spec 10.2.*
- **OQ-TRANSIT-THRESHOLD (see OQ-TRANSPORT-STRUCTURE):** transit-viability threshold t for option S2. *Default: choose from the national
  distribution (and a mixture model) without outcome data in Phase 3; compare 3%, 5%, 10%.* More important after
  `OQ-RUCA-INTENT`: if S2 is primary (or co-primary) instead of RUCA S1, this threshold choice is part of the
  transportation-index definition, not a secondary sensitivity only.
- **OQ-SOCSUP-NAME:** the "Social Support" label does not match its content. Neutral name proposals will be in the
  Checkpoint B report. *Default: keep the provisional label in code (`social_support`), do not defend it.*

## Auto-recorded label-assertion results

The block below is rewritten by every `tractwise verify-labels` / `tractwise fetch` run. "None." means every registry
cell passed.

<!-- BEGIN AUTO: label-assertion-2024 -->
### Label-assertion failures, ACS 5-year 2024

None.
<!-- END AUTO: label-assertion-2024 -->

## Paper A phase A0 findings (2026-12-28; see `reports/A0_feasibility.md`)

| ID | Question | Status / proposed default |
|---|---|---|
| OQ-A-FIDELITY-PATH | Naive reconstruction gives national Spearman 0.9775; household income + EB shrinkage gives 0.9890; bar is 0.99 | Open. Proposed: A1 as a pre-registered, state-holdout calibration over documented-structure options (no free coefficient scaling); in parallel ask the Atlas team for v4.0.1 notes. Stop and report if missed. |
| OQ-A-INCOME | Family (B19113, Singh) vs household (B19013) median income | Open; household fits better (V1 vs V0). |
| OQ-A-GQ | Atlas GQ flag source: B01003 - B25008 / pop recovers most but not all official GQ flags (B26001 absent at BG level) | Open; possibly 2020 decennial counts. |
| OQ-A-IMPUTE | Imputation of missing BG medians (tract, then county, assumed) | Open; 10-30% of BGs per median. |
| OQ-A-WEIGHT | Headline for replicate coverage: variance share of the unstandardized score (replicate-covered inputs ~0.01%) | Proposed default: use variance share. |
| OQ-A-OFFICIAL-OLD | 2015 / 2020 official ADI files | Owner to download from the Atlas (registration). |
| OQ-A-READI-PERM | ReADI author permission | Proposed: not needed if only cited as comparator. |
| OQ-A-LIT | LLM-agent literature scan (`docs/lit_scan_A.md`) | Deferred to start of A1. |
| OQ-A-CDI-SPEC | TEAM PDF (Sept 2026) and the CMS SAS code differ (plumbing table, internet cells, education, GQ source, income-disparity handling) | The 2026-12-30 check found further differences and found the education cells identical. See OQ-A-TEAM. |
| OQ-A-CDI-CUTOFFS | CDI cutoffs | Proposed: 80 primary (TEAM), 70/90 secondary (REACH bands, VERIFY), 85 for ADI comparison. |
| OQ-A-CDI-LABEL | CDI label | Proposed: "computed with the CMS-published code" (validated for ACS 2015-2019); TEAM vintages unvalidated. No CMS contact needed. |

### Owner answers after A0 (2026-12-28)

| ID | Decision |
|---|---|
| OQ-A-FIDELITY-PATH | Resolved: A1 may calibrate documented-structure choices with a pre-registered state-holdout design; no coefficient scaling; stop and report if the bar is still missed. |
| OQ-A-ATLAS-CONTACT | Agent may draft (not send) a query to the Atlas team; see `docs/atlas_query_draft.md` (3-question version). **Status 2026-12-29: the owner sent a first message through the contact form on the UW Madison ADI website** (the character limit excluded the questions; it asks to be connected with someone to send them to). Awaiting a reply; the three questions are unsent. No result from the Atlas team is assumed anywhere in Paper A; the reconstruction fidelity stays as measured (OQ-A-A1-*). |
| OQ-A-CDI-SPEC | Resolved: CMS SAS code primary; PDF differences as sensitivities. The September 2026 TEAM specification adds differences beyond those recorded then, and the education cells match. See OQ-A-TEAM. |
| OQ-A-CDI-VINTAGES | Resolved: 2015-2019 (validated), 2019-2023, 2020-2024. |
| OQ-A-CDI-CUTOFFS | Resolved: 80 primary; 70 and 90 secondary; 85 for ADI comparison only. The 2026-12-30 TEAM check found that 70 and 90 no longer have a current policy anchor (REACH ends with 2026). They remain secondary cutoffs for the sensitivity tables. |
| OQ-A-OFFICIAL-OLD | Owner will download the 2015 and 2020 Atlas ADI files. |
| New (A2 design) | Tract/county/state reference values in CDI shrinkage are ACS estimates and BG counts sum to tracts: proposed headline holds them fixed, sensitivity draws them; decide at A2. |
| New (A1 candidate) | Test the CDI code's B09019 group-quarters rule on the ADI suppression flag (BG GQ population / population). |

### A1 findings (2026-12-28) - see `reports/A1_reconstruction.md`

| ID | Finding / question | Status |
|---|---|---|
| OQ-A-A1-GATE | ADI reconstruction with documented-structure choices only (household income B19013, CDI-style per-tract shrinkage of the 4 medians, unscaled Singh coefficients): Atlas 2015 Spearman 0.9956, Atlas 2020 0.9936 (both PASS, held-out states pass too), **Atlas 2024 0.9897 (FAIL by 0.0003)**, with 97.4%/97.8% agreement at the 85th/90th cutoffs but Jaccard 0.85/0.82. | **Stopped per standing rule.** Owner to choose: (1) use the 2020 vintage as the primary ADI vintage, 2024 secondary; (2) send the drafted Atlas query; (3) accept the 2024 shortfall as measured; (4) allow a separately labelled income-rescaling candidate. No plan freeze, no `paper-a-plan-v1` tag, no Monte Carlo. |
| OQ-A-A1-2024-INCOME | Only in the 2024 file do the official ranks behave as if the income coefficient were ~1/3 of its published size relative to home value (2015, 2020: ratio 1.0); the ACS vintage is ACS 2020-2024 (earlier years fit worse). Hypotheses (not testable publicly): changed income input/shrinkage in the 2024 build; different treatment of the income table; undocumented standardization. | Open; Atlas query draft still unsent. |
| OQ-A-A1-VINTAGE-MAP | Atlas 2015 = ACS 2011-2015 (220,333 BGs, phone variable), Atlas 2020 = ACS 2016-2020 (242,335 BGs on 2020 geography, internet), Atlas 2024 = ACS 2020-2024 (242,297 BGs). Identified from BG-set equality and fit across ACS years. | Resolved. |
| OQ-A-A1-PROTOCOL | Tune/test split (state FIPS <= 29 / >= 30), 12 nominal candidates, selection by tune Spearman with tie-breaks; simplicity tie-break added after seeing top candidates tie. Exposure: A0 had shown V0-V5 nationally and 2015/2020 were viewed before the protocol text was finalized. | Disclosed in report section 1. |
| OQ-A-A1-FIPS2015 | The 2015 Atlas file's FIPS column is corrupted (scientific notation); GEOIDs rebuilt from GISJOIN (intact in all files). | Resolved; could be mentioned to the Atlas team. |
| OQ-A-A1-SNGPNT | Single-parent input uses B11003 (families) in all vintages (B11012 does not exist before ACS 2015's tables as used); variance share ~0. | Resolved. |
| OQ-A-CDI-GQ | B09019 (CMS's GQ source) has no block-group data from ACS 2023; for CDI 2019-2023 and 2020-2024 the 1/3 rule uses (B01003 - B25008)/B01003. How does TEAM production handle it? | Open; my substitution is labelled; no CMS contact without approval. |
| OQ-A-CDI-ADI-DIVERGENCE | CDI vs ADI disagreement. At a common cutoff (> 80, CDI rank rule, 235,981 block groups scored by both) the reconstruction and the CDI disagree on 35,699 block groups (15.1%). Standardizing the ADI's inputs removes 69% (Jaccard 0.45 to 0.79; Spearman 0.780 to 0.974). Removing standardization from the CDI recreates the disagreement. One noisy draw changes 6,979 (ADI) to 8,059 (CDI) classifications with tract values fixed, and 9,291 to 10,359 with shared tract noise. The earlier "0.74 to 0.97" compared the published ADI with a standardized reconstruction. | Downgraded from a candidate headline. Reported as context that replicates Robst et al. 2024 and Petterson 2023 (Amendment 6; `reports/A3_results.md` section 7). The fuller construction breakdown and the rural shift go to the B/C paper. |
| OQ-A-LIT | Literature scan done: `docs/lit_scan_A.md`, refreshed 2026-12-30. | Refreshed. No study found that propagates ACS sampling error through the CDI or a block-group ADI at a Medicare cutoff. The rural shift from standardizing the ADI is already published (Gladish et al. 2026; Lang and Rollings 2026). Robst et al. show no rural analysis. Refresh again before submission. |

### Owner answers after A1 (2026-12-28)

| ID | Decision |
|---|---|
| OQ-A-A1-GATE | **Resolved: accept the 2024 shortfall as measured.** Atlas 2024 (ACS 2020-2024) stays the primary ADI vintage; the paper states Spearman 0.9897 (0.9894 held-out) and Jaccard 0.85 / 0.82 with every ADI result. The 2020 vintage (passes the bar) is analysed as a secondary replication. Plan frozen as `docs/paper_A_plan.md`, tag `paper-a-plan-v1`. The income-rescaling sensitivity stays a proposal needing separate approval. |

### A2 findings (2026-12-29) - see `reports/A2_uncertainty.md`

| ID | Finding / question | Status |
|---|---|---|
| OQ-A-A2-INDEP | **Independence across inputs understates uncertainty.** In Delaware and Rhode Island, independent draws with replicate SEs give ~0.7x the score SD of the 80-replicate direct calculation; for the CDI this means 25-45% fewer cutoff-ambiguous block groups (e.g. 27 vs 15 at 85 in Delaware). Cause: positive within-block-group covariance of the replicate-covered inputs. For the ADI the covered inputs barely move percentiles (the four medians dominate), so it is invisible there. | **Owner decision needed.** Engine now has a covariance (Gaussian-copula) mode that uses the block group's 12x12 (ADI) / 11x11 (CDI) replicate covariance with truncated-normal marginals; passes synthetic coverage (CDI 0.964) and recovers most of the gap (SD ratio 0.9-0.93, ambiguous counts within a few BGs). Proposal: make covariance mode the headline and the independent mode the plan-v1 sensitivity (a deviation from plan v1 section 4, which named independence). Costs ~6-7 min per 2,500-draw run instead of ~2. |
| OQ-A-A2-COPULA | A first covariance mode that clipped correlated normals at the bounds failed synthetic coverage for the CDI (0.875) because mass piles on 0/100 for the many near-zero proportions. Replaced by a Gaussian copula over truncated-normal marginals. | Resolved; noted for the methods section. |
| OQ-A-A2-MEDIANS | Medians (no block-group replicates) use published MOE/1.645 independently of each other and of the other inputs. Their errors are probably also correlated with the other inputs (and with each other); M2 (bin-interpolated replicate medians) would address it. Medians dominate ADI uncertainty. | Open; M2 not yet built (plan: sensitivity). |
| OQ-A-A2-CVIMPUTE | Estimate present but MOE missing (e.g. 12,027 top-coded home-value BGs): CV borrowed from the 200 block groups with the nearest estimate (rolling median CV). | Implemented; documented in report section 2. |
| OQ-A-A2-IMPUTEDSE | Block-group medians imputed from tract/county carry that geography's SE (a lower bound for the BG's own uncertainty): 6-25% of BGs per median (rent 25% from tract). | Open; sensitivity via the M3 median-SE scalar. |
| OQ-A-A2-FIXED | Shrinkage weights, tract/county reference values, suppression flags, the scored set, CDI PCA weights and standardization are fixed across draws (plan). The old `ref_noise` hook did not run: CDI `zse` was missing, and ADI `zse` was NaN for unshrunk inputs. The hook now raises an error if `zse` is missing or nonfinite for a shrunk input, sets `zse` to 0 for unshrunk inputs, and keeps Z inside the input bounds. The national reference-noise run is in `refnoise.py` (Amendment 7). | Hook fixed. National run done; see OQ-A-REFNOISE. |
| OQ-A-A2-STORE | Draw store is `uint8` (1-100), not `uint16` as in the plan: lossless, half the size (590 MB per 2,500 draws per index). | Resolved. |
| OQ-A-A2-THREADS | Fork-based worker pools deadlocked on macOS after the parent used the system BLAS/LAPACK; the engine now uses threads (results identical for any number of workers, tested). | Resolved. |
| OQ-A-A2-ND | The Census host returns a "Request Rejected" page for one file (ACS 2024 block-group replicates, B23025, North Dakota; retried several times, other states fine). Unemployment SEs for North Dakota block groups (~0.3% of BGs) use the Census approximation instead of replicates. The download code validates zip files and skips with a warning. | Open (no contact with Census made); could retry later. |
| OQ-A-A2-SEED | Seed 20261228 is reserved for A3 headline runs; all A2 checks use other seeds (7, 11, 99, 101, 202, 303). | Recorded. |
| OQ-A-A2-CONV | MC SE of p_above at N = 2,500 is at most 0.0100 (p = 0.5): exactly the plan's threshold; the plan would then require more draws if the max is exceeded. Split-half check at 500 draws: mean |diff| 0.004. | Owner to confirm N = 2,500 is enough or choose N = 3,000-4,000 (cost scales linearly). |

### Owner answers after A2 (2026-12-29)

| ID | Decision |
|---|---|
| OQ-A-A2-INDEP | **Resolved: covariance mode is the headline draw mode for A3; independent draws (plan v1) are a labelled sensitivity.** Recorded as Amendment 1 in `docs/paper_A_plan.md` (section 11); the v1 plan text and tag `paper-a-plan-v1` are unchanged. |
| OQ-A-A2-CONV | **Resolved: N = 5,000 draws for reported results** (worst-case MC SE of `p_above` about 0.007; minimum 500 for exploration). Estimated A3 cost in covariance mode: about 12-14 minutes and about 1.2 GB per index per specification (from the A2 benchmark). |
| OQ-A-A2-STORE | Confirmed: `uint8` store (1-100) instead of `uint16`; recorded in Amendment 1. |
| OQ-A-A2-COPULA, -THREADS, -SEED, -CVIMPUTE, -FIXED | No owner action; recorded as stated in the A2 findings table (seed 20261228 still reserved for A3). |
| OQ-A-A2-MEDIANS, -IMPUTEDSE, -ND | Remain open; carried into A3 as documented limitations (M2 and the median-SE scalar are the planned sensitivities; no Census contact for the ND file without approval). |

### A3 findings (2026-12-29) - see `reports/A3_results.md`

| ID | Finding / question | Status |
|---|---|---|
| OQ-A-A3-HEADLINE | Covariance mode, N = 5,000, seed 20261228 (ACS 2020-2024): ADI (reconstruction; fidelity Spearman 0.9897) >= 85: 12,926 of 235,989 block groups ambiguous (0.2-0.8), 6,142 expected misclassifications; >= 90: 10,616 / 5,014. CDI > 80: 16,696 of 236,199 ambiguous, 7,805 expected. Independent draws: ADI 12,923 / 10,611 (no difference), CDI 13,282 (20% fewer ambiguous, 20% fewer expected misclassifications). | For owner review. |
| OQ-A-A3-GATES | Zero-noise equality (all 7 runs), A2 consistency (ambiguous counts within 0.6% of the development-seed runs) and MC SE (max 0.0071 <= 0.01) all passed; no gate failed. | Resolved. |
| OQ-A-A3-EXTRA-RUNS | Besides the four requested runs, shrinkage-off runs (ADI, CDI) and a z-scored-input ADI run were made in covariance mode at N = 5,000: the minimum needed for H3 (shrinkage on/off) and RQ8/H5 (standardized-input ADI). Leave-one-input-noise-out used the first 300 draws of the headline seed (common random numbers). No other A4 sensitivity and no M2 were run. | Disclosed; not a plan deviation. |
| OQ-A-A3-HYPOTHESES | Verdicts (numeric rules written in code before the results were read): H1 supported (ambiguity 6.5% in the lowest three ownership deciles vs 3.3% in the highest three, but not monotone: peaks in D3); H2 supported (width ratio 0.70-0.91 near the cutoffs); H3 supported (shrinkage on 12,926 vs off 22,798 ADI >= 85; CDI 16,696 vs 27,378); H4 supported (medians' share of ambiguity: ADI 1.00 vs CDI 0.04); H5 supported (Spearman 0.780 -> 0.974, Jaccard 0.40 -> 0.77). All five coming out "supported" is partly a function of rules I set; owner may want stricter rules. | Open (owner to confirm the rules). |
| OQ-A-A3-ADI-MEDIANS | ADI ambiguity is almost entirely median home value (84% of the ambiguous block groups' variance) and median household income (16%); the 15 other inputs contribute ~0 (A0/A1 variance-share finding, now seen in the uncertainty). The ADI ambiguity is therefore conditional on the median SEs (see A2 for how the median SEs are built). The independent vs covariance gap is nil for the ADI for the same reason. M2 is the lever. | Owner: "revisit M2 after preliminary results". |
| OQ-A-A3-RURAL | Ambiguity is concentrated in small-town, rural and micropolitan block groups (ADI >= 85: 11-14% ambiguous vs 4% in metropolitan), in small block groups (D1 population decile 8.9% vs D10 1.9%) and low-ownership/high-poverty places. | Reported as breakdowns. |
| OQ-A-A3-RQ6 | National share of population in ADI >= 85 block groups 11.77% (draws: 11.83%, 11.80-11.85%); county-level 95% intervals are wide (median width 10 points, 90th percentile 31 points; counties with a single block group flip 0/100%), state-level narrow (median 0.7 points). The point estimate can lie just outside the national draw interval because each draw flags the same number of block groups. | Threshold illustration only. |
| OQ-A-A3-PROCESS | Long runs were interrupted twice by tool shell restarts (a duplicated process briefly competed for the same store); the job was relaunched as a single process with BLAS threads limited to 1; every store is complete and fingerprinted. Runs are idempotent (skipped when the fingerprint, N and seed match). | Resolved. |

### A3 findings (2026-12-29) - see `reports/A3_results.md`

| ID | Finding / question | Status |
|---|---|---|
| OQ-A-A3-HEADLINE | Covariance mode, N = 5,000, seed 20261228. ADI (reconstruction; Spearman 0.9897 with the published ranks): >= 85: 12,926 of 235,989 block groups ambiguous (0.2-0.8), expected misclassifications 6,142 (6,188 vs point class); >= 90: 10,616 / 5,014. CDI > 80: 16,696 of 236,199 ambiguous, 7,805 expected (8,074 vs point class). Independent draws: ADI 12,923 / 10,611 (essentially identical), CDI 13,282 ambiguous, 6,272 expected (80% of covariance mode). Population-weighted (ACS total): ADI >= 85 14.6 M people in ambiguous block groups (4.4%), CDI > 80 20.7 M (6.2%). | For owner review. |
| OQ-A-A3-GATES | Zero-noise equality passed for all seven runs; headline ambiguous counts agree with A2 development-seed runs within 0.4%; maximum MC SE of p_above 0.0071 (< 0.01). | Passed. |
| OQ-A-A3-H | Verdicts under the pre-set rules: H1 supported (ratio 1.93; ambiguity is non-monotone in ownership, peaking in D3 at 6.8%), H2 supported (width ratios 0.7-0.9 near the cutoffs), H3 supported (shrinkage off roughly 1.6-1.8x more ambiguous), H4 supported (medians carry 4% of CDI ambiguity vs ~100% for the ADI), H5 supported (Spearman 0.780 -> 0.974, Jaccard 0.40 -> 0.77). | For owner review; rules in OQ-A-A3-RULES. |
| OQ-A-A3-RULES | The numeric verdict rules (H1 1.5 / 1.1, H2 1.1 / 1.3, H4 0.40, H5 0.10 / 0.03) were set in code before reading results; every hypothesis came out "supported". | Owner to confirm or reword. |
| OQ-A-A3-Z | The stored noise run of the z-scored ADI (`adiz_cov`) shrinks only the four medians and leaves the other 13 inputs unshrunk, so its ambiguous count is not comparable with the CDI or the headline ADI. Applying that uneven treatment to the CDI inputs with Singh coefficients gives 28,613 ambiguous block groups at > 80, against 18,285 when every input is shrunk. On identical CDI inputs, draws and shrinkage, standardizing raises the ambiguous count from 14,786 to 16,716 under the headline settings, and the difference reverses under some sensitivities (section 6.3). | Rewritten. `adiz_cov` is not used for any instability claim. Only the point estimates of the standardized ADI are used (Amendment 6). |
| OQ-A-A3-RUCA | Ambiguity rates are 2.5-3.5x higher in micropolitan/small-town/rural tracts than metropolitan ones (ADI >= 85: 4.0% vs 10.7-13.9%). | Reported. |
| OQ-A-A3-RQ6 | National point share of population in ADI >= 85 block groups 11.77% vs draw mean 11.83% (interval 11.80-11.85%): the point estimate sits just outside the draw interval because every draw flags a fixed block-group count but noise shifts which; county 95% intervals have median width 10 points (90th percentile 31). | Reported as a threshold illustration only. |
| OQ-A-A3-NOSHRINK | Shrinkage-off runs and the z-scored ADI run go beyond the original A3 list as H3/H5 aids; logged in plan Amendment 2. | Disclosed. |
| OQ-A-A3-OPS | A first no-shrink run was ~20x slower (machine busy/asleep), killed, rerun detached under `caffeinate -i` (11-12 min per run). Stage-1 wall-clock 62 min for the last pass (earlier runs: ADI cov 12.4, CDI cov 11.4, independent 3.5-4.0 min). | Resolved. |
| OQ-A-A3-M2 | M2 (bin-interpolated replicate medians) not built; ADI ambiguity is ~100% attributable to MEDHV and MEDFI and conditional on their MOE-based SEs. | Owner to approve M2 / A4 list. |

### M2 findings (2026-12-29) - see `reports/A4_M2.md`

| ID | Finding / question | Status |
|---|---|---|
| OQ-A-M2-HEADLINE | M1 (A3 headline) vs M2-independent vs M2-joint, covariance mode, N = 5,000, seed 20261228, ambiguous 0.2-0.8 / expected misclassifications: ADI (reconstruction; Spearman 0.9897 with the published ranks) >= 85: 12,926 / 6,142 vs 12,769 / 6,068 vs 12,458 / 5,927; ADI >= 90: 10,616 / 5,014 vs 10,488 / 4,961 vs 10,181 / 4,813; CDI > 80: 16,696 / 7,805 vs 16,671 / 7,798 vs 17,387 / 8,143. Population-weighted ambiguous (total pop, M): ADI >= 85 14.64 vs 14.47 vs 14.07; CDI > 80 20.67 vs 20.63 vs 21.61. | For owner review. |
| OQ-A-M2-MATERIAL | Not material by the pre-set rule (ambiguous counts move at most 4.1%; at most 482 of 235,989 block groups, 0.2%, have |dp| >= 0.2; correlation of p_above with M1 >= 0.998 at the primary cutoffs). Reading: (i) for the three housing medians M2 reproduces M1 by construction (median SE ratio 1.000), because the ACS computes median MOEs from the same variance replicates, so agreement checks the M1 SEs but is not independent evidence; (ii) only household income differs (median ratio 0.93, interpolation error ~3%); (iii) the new information is the dependence between medians and other inputs (M2-joint), worth -4% (ADI) / +4% (CDI) in ambiguous counts; (iv) M2 cannot speak for block groups with imputed, top-coded or small-table medians (it is used for 66-90% of scored block groups by median; 46% / 25% for home value / mortgage cost in the lowest-homeownership decile), so the claims remain conditional on the median SEs there. Paper wording: report the M1-M2 range as a robustness band and state the claim as conditional on the median SEs. | For owner review. |
| OQ-A-M2-INCOME | The plan named B19101 (family income bins); the ADI reconstruction and the CDI use household income (B19013), so M2 uses B19001. The A0 Delaware M2 test of B19101 vs B19113 is superseded. Plan Amendment 3. | Decided (deviation recorded). |
| OQ-A-M2-JOINT | M2-joint was feasible and is run and labelled separately from M2-independent. The block of original ids in the joint covariance reproduces the A2 replicate covariance exactly (max |difference| 0). The effect is small and not the same sign for the two indices; the delta-method score SD and the Monte Carlo SD disagree in the tails of the joint/independent ratio (truncation), so the Monte Carlo is the reference. | Disclosed. |
| OQ-A-M2-FALLBACK | Reliability rule and counts are in the report (section 3). Largest fallback groups: block groups with a missing published median (income 14.8k, value 19.8k, rent 67.9k, mortgage 29.1k of 235,989 ADI-scored) and replicate-in-open-top-bin (income 18.5k, mortgage 21.6k), mostly high-value places that are far from the ADI cutoffs. | Disclosed. |
| OQ-A-M2-CVIMPUTED | Where the published estimate has no usable MOE and M1 borrowed a CV (66 home-value and 6 rent block groups among the usable ones), the M2 SE is much larger than the borrowed one (median ratio 33 and 11), which creates the largest single-block-group p_above differences (up to 0.97). The count is tiny; no change recommended. | Disclosed. |
| OQ-A-M2-IMPUTEDSE | M2 does not address block groups whose median is imputed from the tract or county (they keep the tract/county SE in both M1 and M2). A tract-level replicate source does not exist for these medians; the M3 scalar is the remaining sensitivity for that assumption. | Open (planned A4: M3). |
| OQ-A-M2-DISK | Four M2 stores (~1.2 GB each) are under data/interim/adi/mc (gitignored); A2 check stores under data/interim/adi/mc/_checks are deletable. | No action. |

### Owner review of the A3 hypotheses (2026-12-30)

| ID | Finding / question | Status |
|---|---|---|
| OQ-A-A3-H1REV | H1 leads with the CDI (> 80), ADI (>= 85) as comparison (owner decision). D1-D3 vs D8-D10 ambiguity: CDI 10.4% vs 2.7% (3.87x), ADI 6.5% vs 3.3% (1.93x). Among block groups within 5 points of the cutoff the ratios fall to 1.13 (CDI) and 1.06 (ADI), so most of the gradient reflects how many block groups sit near the cutoff. | Decided; post hoc, descriptive (Amendment 4). |
| OQ-A-A3-H2REV | H2 is descriptive, shown by a cutoff-sensitivity table and figure. Flagged block groups with p_above <= 0.8: CDI 13.8% (> 70), 18.0% (> 80), 23.6% (> 90); ADI 15.5% (>= 80), 17.6% (>= 85), 28.6% (>= 95). The rise is largely arithmetic. | Decided; post hoc (Amendment 4). |
| OQ-A-A3-SCORENOISE | Exploratory score-scale noise for H2 (first 500 headline draws; `reports/A3_results.md` section 8.4). Ratios within 5 points of the cutoff vs percentiles 30-70, median score noise / spacing / noise divided by spacing / original rank width: CDI 80: 1.30 / 1.42 / 0.92 / 0.91; ADI 85: 0.72 / 0.80 / 0.90 / 0.86; ADI 90: 0.67 / 0.92 / 0.72 / 0.70 (ADI = reconstruction, Spearman 0.9897). CDI scores are noisier near the cutoff, and wider spacing hides this in rank terms. ADI score noise falls with dollar levels while the relative error of home value rises. Matches the informal 60-draw check. | Decided 2026-12-31: supplement. |
| OQ-A-A3-NEXT | The 2019-2023 CDI vintage is to be run after the owner has reviewed H3-H5. | Pending owner go-ahead. The H5 point comparison on ACS 2019-2023 is already cached: standardizing removes 68-69% of the disagreement, as on 2020-2024. |

### Follow-up after the H4/H5 review (2026-12-30)

| ID | Finding / question | Status |
|---|---|---|
| OQ-A-A3-H4REV | H4 is descriptive (Amendment 6). First 500 headline draws. CDI > 80: poverty and income disparity carry 47% of sampling variability near the cutoff and 27% of score variation; the four medians carry 5% of the variability and 29% of score variation. Same CDI inputs, unstandardized to standardized: medians' share 100% to 5%, effective number of inputs 1.5 to 9.7, ambiguous 14,786 to 16,716 (+13%). The +13% is +1% when errors of imputed medians are doubled, -10% with independent draws and -38% when median errors are doubled. With shared tract noise the shares barely move (poverty 47%, medians 5%). | Decided; post hoc, descriptive. Income-weight check not approved and not run. |
| OQ-A-A3-H5REV | H5 is descriptive context (Amendment 6). Common cutoff > 80: 35,699 disagreements (15.1%); standardizing the ADI removes 69%; the reverse recreates 100%. Switching index changes 4.4 times as many classifications as one noisy CDI draw with tract values fixed, 3.4 times with shared tract noise, and 3.0 times with weights recomputed. Confident disagreements: 62%, 52% and 48%. | Decided; post hoc, descriptive. |
| OQ-A-TEAM | TEAM still uses the CDI. A national CDI rank above 80 is one of three OR criteria for the beneficiary economic risk adjustment factor. TEAM is mandatory through 2030. CJR-X adopts the same cutoff nationwide from 2028. PY2 uses ACS 2020-2024. The payment effect is unpublished; secondary sources put it at about 2-5% of the target price. The September 2026 specification differs from the public SAS code in more ways than A0 recorded (no suppression, zero-denominator handling, unemployment margin of error, income-disparity log unmentioned). Education cells are identical. REACH ends with 2026. The 70 and 90 cutoffs have lost their policy anchor. Details: `docs/team_cdi_check.md`. Point-estimate comparison: `reports/A4_TEAM_spec.md`. Unlogged TEAM vs SAS on ACS 2020-2024: Spearman 0.996; 5,016 of 236,199 block groups disagree on CDI > 80; Jaccard 0.899; 6,098 newly scored, of which 1,625 are above 80. | Decided 2026-12-31: SAS remains the paper CDI; TEAM is a specification sensitivity. No Monte Carlo rerun. No CMS contact. |
| OQ-A-REFNOISE | Reference-noise run (Amendment 7; `reports/A3_results.md` section 8.5). CDI > 80 ambiguous: 16,696 with tract values fixed, 21,610 with shared tract noise (reduction against no shrinkage 39% to 21%), 24,804 if weights are also recomputed (reduction 9%). Flagged with p_above <= 0.8: 18.0%, 23.3%, 27.0%. Population 65+ in ambiguous block groups: 3.3 M, 4.3 M, 4.9 M. ADI >= 85: 12,926, 17,162 shared, 16,471 rescaled, 18,819 recomputed. Validation: for CDI count inputs the engine's score-SD ratio matches the replicates (1.31 vs 1.31). For medians the shared formula overstates the effect (1.40 vs 1.29); rescaling brings it to 1.34. Income-disparity tract noise is the weak input (correlation 0.73). | Decided 2026-12-31: sensitivity, reported with H3. Headline stays fixed-tract. H3 is descriptive. Weights recomputed stay a further sensitivity. The result is material and is stated with H3, not left only in the supplement tables. |
| OQ-A-A3-H3REV | H3 is descriptive (Amendment 8). Fixed-tract comparison: CDI > 80 shrinkage on 16,696 vs off 27,378; ADI >= 85 12,926 vs 22,798; ADI >= 90 10,616 vs 18,233. With shared tract noise the CDI reduction against no shrinkage falls from 39% to 21% (21,610 ambiguous). Original pass/fail outcome, for the record: supported on the fixed-tract counts. | Decided 2026-12-31; post hoc, descriptive. |
| OQ-A-A3-BAND | Headline ambiguity band. | Decided 2026-12-31: 0.2-0.8. |
