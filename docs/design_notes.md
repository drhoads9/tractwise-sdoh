# Design notes

Running record of design choices and what was kept from the pre-rewrite code (spec rule 5). Updated per phase.

## What was kept, discarded, and why (Phase 1)

The pre-rewrite package `sdoh_tract` (git `e8ad968`) was removed from the working tree (history keeps it).

| Old item | Decision | Reason |
|---|---|---|
| `sentinel.py` | Rewritten | Old code nulled every negative value and had no MOE handling; new code follows Census annotation semantics (controlled MOE = 0) and counts every code |
| `census.py` fetch loop | Rewritten, idea kept (state-wise tract pulls, 45-50 variable batches) | New version adds MOEs, hashed response cache, provenance manifest, failure on any state error, parallelism |
| `variables.py` label-regex selection | Discarded; logic transcribed to `config/legacy_definitions.yaml` and diffed against the registry | Audit showed it silently selected no cells, the wrong cells, or extra cells for 9 of 19 mapped variables (Report A section 4) |
| `support/2024/*.json` group layouts | Discarded | Replaced by the full `variables.json` per vintage, cached under `data/raw/meta/` |
| Notebooks (`01_redundancy_screening`, `02_efa_pipeline`) | Discarded | They implemented the retired multi-factor/rotation approach (spec 7.2); redundancy and EFA diagnostics will be re-implemented in `tractwise.diagnostics` in Phase 3 |
| `recreate_venv_brew.sh`, `setup.py` | Discarded | No Homebrew Python available; `pyproject.toml` with a pinned `requirements.txt` replaces them |
| `factor_analyzer` dependency | Dropped | Version 0.5.1 (last release 2024-02-08) raises `TypeError` with scikit-learn 1.9.1; EFA will be implemented directly |

## Conventions

- **Registry is the source of truth** (`config/variables.yaml`). Variables are referenced only by registry ID in code and
  reports. Cell lists are explicit; the label assertion re-verifies them on every build.
- **Label assertion semantics.** `expected_label_contains` is applied to numerator cells (every cell must contain every
  keyword, case-insensitive); denominators use `denominator_label_contains` (default "Total"); a regex and per-cell strings
  are available. Literal Appendix B strings that fail are carried as non-gating `spec_expected_label_contains`.
  A MOE twin must exist (the Census lists it in the E variable's `attributes` field; `variables.json` has no M rows).
- **Raw versus clean.** The raw fetch is stored losslessly (sentinel integers intact). Cleaning is a pure function of raw
  data, so policy changes need no refetch.
- **Median income orientation.** `INC_MEDHHI_INV` holds the raw median; inversion happens after standardization in the
  construction step (recorded here per spec 5.3).
- **Eligibility (OQ-EXCL-1).** Complete-case is decided per domain: a tract gets a domain score if population > 0 and all
  core variables of that domain are available; the composite requires all three domains. Median income is a core variable of
  the income/employment domain only, so its absence never blocks housing or transportation. Group-quarters-like tracts
  (population > 0, zero households) are not scoreable by any rule. Recorded per tract in `acs{year}_exclusions.parquet`.
- **Missing data.** A derived value is null if any contributing cell is null; zero or negative denominators are null with
  reason `zero_denominator`.
- **Tract identity.** GEOID = state + county + tract, as published for the vintage. RUCA matching uses both
  `TractFIPS20` and `TractFIPS23` because Connecticut identifiers changed in 2022.
- **Puerto Rico** is excluded (owner decision OQ-PR).
- **Connecticut keys (OQ-CT).** Canonical key = current GEOID; `GEOID_LEGACY` carried; loaders normalize through `tractwise.geo.ct`.
- **Seeds.** No randomness in Phase 1. Monte Carlo (Phase 2) will log seeds in reports.

## Environment

Python 3.12.7 (Anaconda) in `.venv`; direct dependencies pinned in `requirements.txt`. Run tests with
`.venv/bin/pytest`. CLI: `tractwise verify-labels | fetch | derive | inventory` (`--acs-year`, default 2024).

## Checkpoint A review notes (2026-12-08)

- **Zero-inflated housing/transport variables** (`HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_CROWD`, `TRN_NOVEH`): Phase 3
  redundancy/structure work should report Spearman alongside Pearson and consider a rank (percentile) construction
  variant (`OQ-ZEROINFLATE`).
- **Stratification option S3** (car-free viability from a `TRN_ZV_ALT` threshold) is **not preferred** (`OQ-S3`): the
  measure is undefined for tracts with no workers in zero-vehicle households (~19.5k) and noisy where that denominator
  is small. Prefer S1/S2/S4 over S3.
- **RUCA urban/rural is only a proxy** (`OQ-RUCA-INTENT`): the transportation-index split should distinguish tracts with
  adequate-enough public transit (not necessarily car-focused) from car-dependent tracts. Phase 3 may re-specify away
  from a pure RUCA cut toward S2/S4.

## Phase 2: uncertainty layer

**Standard errors (`tractwise uncertainty`, `src/tractwise/uncertainty/`).** One SE per tract and registry variable,
written to `data/processed/acs{year}_derived_se.parquet` with a method column (`sum`, `proportion`,
`proportion_ratio_fallback`, `ratio`, `published_moe`, `imputed_cv`, `derived_independent`) and an imputation flag.
- Cell SE = MOE / 1.645; controlled estimates (MOE sentinel `-555555555`, total population only) have SE 0, as the Census
  Accuracy of the Data document prescribes.
- Sums and differences: sqrt(sum SE^2). Proportions (numerator a subset of the denominator): (1/Y) sqrt(SE_X^2 - p^2
  SE_Y^2), with the ratio formula when the radicand is negative. Ratios (numerator not a subset): (1/Y) sqrt(SE_X^2 + R^2
  SE_Y^2). Medians and the Gini index use the published MOE. `FOOD_SNAP_NET_POV` combines the SNAP and poverty SEs through
  the fixed national slope, assuming independence.
- All formulas ignore covariance between cells (stated by the Census document). The Delaware pilot (OQ-VRE) found the
  approximation close to replicate-based SEs for 5 of 6 covered variables and conservative for `HOU_CROWD`; the national
  replicate validation is still to do.
- Tests reproduce the published numbers in the Census 2024 "Worked Examples for Approximating Standard Errors" (Examples
  1-5, the statistical-test example, and the approximation-error ratios 1.24, 4.07 and 3.6 in Examples B and C).
  Documents are stored in `data/raw/docs/` and listed in the data manifest. The Census 2024 Accuracy of the Data document
  available now is the 1-year version; its text says the 2020-2024 5-year version follows the Dec 2025 release.
- The Census documents place the approximation formulas and worked examples outside the Accuracy document ("Instructions for
  Applying Statistical Testing" and "Worked Examples"); both were used.

**Null-MOE policy (OQ-NULLSE, owner decision 2026-12-08).** Coded median-income tracts get SE = CV x code, with CV the median
CV of the k = 200 uncoded tracts nearest in estimate. Values: top-coded 0.095 (SE 23,720; k sensitivity 0.091-0.098),
bottom-coded 0.253 (SE 631; 0.223-0.258). Imputed tracts are flagged and reported with and without. Caveats: top-coded
true values are at least the code, so a symmetric draw is a convention; the bottom-coded case extrapolates; the effect on the
log-income variant (OQ-TOPCODE) needs checking in Phase 3.

**Monte Carlo engine (`tractwise.uncertainty.montecarlo`, spec 6.2).** Truncated-normal draws (inverse CDF) per
variable around its estimate with its SE, bounds by kind (proportions and Gini [0, 1], SNAP-net-of-poverty [-1, 1], medians
and ratios [0, inf)); NaN stays NaN, SE 0 returns the estimate. Seeded (`SeedSequence(seed).spawn`, default seed
20261208, logged in the run summary); draw d depends only on (seed, d), so results do not depend on the number of draws
requested or on chunking. Independence across tracts and across variables within a tract is assumed. The scorer is a
closure with fixed weights (the spec default); a refit-per-draw comparison belongs with the Phase 3 scorer.
Deviation from the spec text: the engine is organized by draw, not by tract chunk, because percentile ranks and quintiles are
defined across all tracts within a draw. Memory is one n x p draw plus compact reducers (streaming mean/SD, quintile and
top-decile counts) and an optional memory-mapped store of per-draw scores (float32) and percentile ranks (uint16).
Trial at production scale (84,401 tracts, 10 core variables, 500 draws): about 70 s and 1.9 GB peak memory.

`tractwise mc-trial` runs the engine with a **reference scorer** (fixed national z-scores, equal weights within domains,
composite = mean of three domains). It exists to test the engine and to template the reliability and stability tables; it is
**not the Tractwise index** and its numbers must not be quoted as properties of the index. Phase 3 replaces it.
Reference-scorer observations, for orientation only: composite reliability 0.912 (0.911 without the 558 imputed-SE
tracts, so the OQ-NULLSE imputation does not drive it); only 30% of tracts keep their quintile in at least 80% of draws
(77% for the imputed-income tracts, which sit at the affluent extreme); median composite SE 0.12 z-units.

**Classification mobility under the reference scorer (2026-12-10; orientation only, not the index).** Composite-eligible
tracts (82,911), 500 draws. 30.1% keep one quintile in at least 80% of draws; a further 66.9% stay within an adjacent pair of
quintiles in at least 80% of draws; 3.0% need three consecutive quintiles; none are wider. Only 0.2% of tracts have more than a
20% chance of moving two or more quintiles, and drift is symmetric (49% lean up, 51% down among the unstable). The extreme
quintiles are the most stable (64% and 68% single-quintile; the middle three 3-10%). Top decile (most deprived 10%, 8,292
tracts): 60% have P(top decile) >= 0.8, 32% between 0.5 and 0.8, 8% below 0.5; mean retention 0.815; 2,918 tracts outside the
point top decile have P >= 0.2. Percentile-rank 95% intervals are narrower in the tail (median width 15.8 points at the 90th-95th
percentile, 8.4 at 95th-99th, against 35-40 in the middle), partly because ranks are bounded; top-decile tracts have a
median composite SE 1.8 times that of other tracts (0.212 vs 0.117 z-units). Recompute with the Phase 3 scorer.

**National replicate validation (`tractwise validate-vre`, OQ-VRE).** Approximation SEs from the pipeline against exact
replicate SEs for the six core variables with tract-level replicates (`INC_UNEMP`, `INC_POV`, `HOU_MOBILE`, `HOU_CROWD`,
`TRN_LONG45`, `TRN_LONG60`), 50 states + DC, 84,401 tracts each. Downloads: 255 state-table zips (about 0.85 GB) in
`data/raw/vre/national/2024/`, listed in the data manifest. The replicate estimates equal our estimates in all 432,082
tract-variable comparisons (max difference 0.0), which independently confirms the registry cell sets and sentinel cleaning.
Median ratio approximation/exact SE: `INC_POV` 0.99, `INC_UNEMP` 1.00, `HOU_MOBILE` 1.00, `TRN_LONG45` 0.98, `TRN_LONG60`
1.00 (within +-20% for 90-98% of tracts); `HOU_CROWD` 1.23 (within 20% for only 52%). The approximation overstates SE for
small numerators: `HOU_CROWD` x2.85 when the numerator is 1-10, x1.39 for 11-50; `TRN_LONG60` x1.45 for 1-10. Tracts with
an exact SE of 0 (all replicates equal the estimate, mostly zero numerators; for example 38,803 tracts for `HOU_MOBILE`) are
counted but not in the ratios. One tract (`TRN_LONG45`, 36081042600) has an approximation SE of exactly 0 because the
proportion formula's radicand is 0. Conclusion for the owner: the approximation is accurate for common outcomes and
conservative for rare ones, so uncertainty in housing (`HOU_CROWD`) is somewhat overstated. Covariance across cells is
still ignored. The B08141, B08201, B08203, B15003, B19013, B19083, B22003, B25047, B25051 and C18108 tables have no tract-level
replicates, so those variables cannot be validated this way.

## Phase 3: construction experiments

- **Experiments are configuration.** `config/experiments.yaml` defines domain cells, methods and composites; the `construct/` package runs them. Every cell is run on the raw variables and on a rank variant (`|rank`) so the income top-code issue (OQ-TOPCODE) and skew are visible.
- **EFA is our own ML implementation** (Joreskog concentrated likelihood, L-BFGS-B, uniqueness bounded below at 0.005; hitting the bound is flagged as a boundary/Heywood case). One factor, regression scores (Thomson) primary, Bartlett as sensitivity, no rotation. Two-factor oblimin plus Schmid-Leiman is only fitted when p >= 5 (otherwise unidentified). Varimax/promax were tried for Schmid-Leiman and did not recover a simulated bifactor structure; oblimin does (tested).
- **Complete-case fit sample per variable set**, then weights and standardization are frozen (`FixedSpecScorer`) so Monte Carlo draws change only the data, not the specification.
- **Noise shares use truncated-normal variance**: approximation SEs of rare proportions can exceed the valid range, and untruncated variance gave shares above 1. Rank variants have no SE and report no noise.
- **Transportation stratification** follows spec 7.3 (S1/S2/S4; S3 descriptive only). A cell is skipped as a whole if any stratum cannot be fitted, because partial comparisons are misleading.
- **Stability**: subgroup loadings are compared with the complement of the subgroup, not with the national fit (large groups are trivially congruent with the national fit). Vintage comparisons use loadings only; no tract crosswalk was built, and 2018-2022 vs 2020-2024 overlap and are descriptive.
- **Benchmarks** are SVI 2022 and SDI 2022 (ACS 2018-2022), so the like-for-like comparison reruns our pipeline on ACS 2022. Our ex-minority SVI is a percentile-rank approximation of SPL_THEME1+2+4. ADI is pending a manual download and must never be committed.
- **Gate** (7.4 / 7.5): loading >= 0.4 and positive, no boundary or extra parallel factor, core coherent, max abs r < 0.85, VIF < 5, Tucker >= 0.95. The report is generated by `construct/report_b.py`; edit the generator, not the report.

## Vintage portability (OQ-2020-SENS)

The owner expects to re-source the production index from ACS 2021-2025 when it is released. Every pipeline stage takes
`--acs-year`; new code in Phases 2-7 must do the same and must not hard-code 2024 in logic, file names, or labels. The
Phase 1 report templates still contain some 2024 literals in prose; regenerate and review them when the vintage changes.
`tractwise check-release` reports whether the 5-year dataset for a year is on the Census API (exit 10 if not).

## External verification of cell sets (label deviations, 2026-11-01)

The three Appendix B label strings that fail against 2024 labels were checked against Census documentation saved
under `data/raw/docs/` (ACS 2024 5-year Table Shells, text file; 2024 ACS Subject Definitions PDF; both in
`data/raw/manifest.jsonl`):

- The table shells list the same lines, indentation, labels and universes as the API `variables.json` for every registry cell
  of `C18108`, `B16004` and `B08301_010`. The `SUP_DISAB` and `SUP_LEP` cell sets are exactly the lines carrying the
  relevant labels.
- Independent counts reproduce the numerators: `B18101` "With a disability" for `SUP_DISAB`; `S1601_C05_001E` for `SUP_LEP`.
  Both match nationally and in every Delaware tract. Delaware was the only tract-level test; other states were not checked.
- Universe notes from the Census: disability tabulations use the civilian noninstitutionalized population; both
  disability and language data include noninstitutionalized group quarters, which can distort tracts with large group-quarters
  populations.
- Comparability: in 2024 the taxicab category became "Taxi or ride-hailing services", which may move some ride-hailing
  respondents out of other categories; relevant to `TRN_ZV_ALT_POOLED` across vintages, not to `TRN_TRANSIT`.

## Phase 3b: housing variants, importance weights (addendum `docs/addenda/sdoh_phase3b_addendum.md`)

- **Pass rule.** A housing set is the whole component and must pass all six criteria (one factor, loadings >= 0.40 and positive, no boundary, Tucker >= 0.95, no
  redundancy) on the raw or the rank run (owner decision). Sets and criteria were fixed before testing in `config/housing_3b.yaml`; the decision logic
  outcome is recorded afterwards in `config/housing_3b_decisions.yaml`.
- **Importance share.** Importance of a domain = squared Pearson correlation of the standardized domain score with the composite; the share is its fraction of
  the sum over domains. For a linear composite this equals the first-order correlation ratio when conditional expectations are near linear. A nonparametric
  check (variance of 100 quantile-bin means of the composite over its variance) is reported next to it; material differences flag nonlinearity or heavy tails.
  `W_importance` weights minimize the squared distance of the shares from 1/k over the simplex (SLSQP, several starts, grid check), are rounded to three
  decimals and then fixed. Importance is a correlational measure, not variance explained, when domains are correlated.
- **Rank-based candidates.** A candidate that passes on the rank run enters the composite as national percentile ranks of its indicators. For Monte Carlo the
  draws are mapped through the fixed empirical distribution of the point estimates (average-rank ties), so the transform is a constant of the specification.
- **Medians in the new variables** (`B25071`, `B25092`) follow the OQ-NULLSE rule for coded values (CV x code, k = 200 nearest uncoded tracts).
- **ADI** enters only the 2020-2024 convergent run (published rank, population-weighted to tracts).

## Pivot 2026-12-16 (applied 2026-12-28)

- **Retired:** building a new SDOH index (original spec Phases 3c-7, the Phase 3b addendum, Addendum 2). The spec and the Phase 3b addendum are in `docs/archive/`.
  Reason: Phases 1-3b found a coherent single-factor structure only for Income/Employment; the housing candidates failed or passed marginally with the wrong
  alignment (`reports/B2_housing_composite.md`); and the owner no longer wants to add another index to ADI, SVI, SDI, ReADI, CDI, Yost and NDI.
- **Kept:** ACS fetch and label assertion, the uncertainty layer (Phase 2: SEs, replicate validation, coded-median imputation, Monte Carlo engine), the ADI
  loaders (now `tractwise/adi/`), benchmarks, geography, provenance. The Phase 2 layer is the core asset for Paper A (ADI classification ambiguity).
- **Frozen:** `construct/` (index construction), `derive.py`, `exclusions.py`, `pipeline.py` (still imported by `uncertainty/stage.py`), their configs, tests
  and reports, for papers B/C/E. Reachable through `tractwise legacy ...`. Nothing in Paper A code imports from `construct/`.
- **Removed:** `legacy.py`, `legacy_definitions.yaml`, the Report A generator (`inventory.py`, `tractwise inventory`), `scripts/pilot_vre_delaware.py`,
  `data/interim/backup_pre3b/`. The Report A generator and the legacy diff are recoverable from tag `pre-pivot-index-construction`;
  `reports/A_data_inventory.md` is kept as evidence. `test_legacy_fetch.py` became `test_fetch_provenance.py` (its legacy-selector test was dropped).
