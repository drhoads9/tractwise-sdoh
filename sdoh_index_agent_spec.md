# Agent Specification: Tract-Level SDOH Index — Construction Experiments, ACS Uncertainty, and Non-Inferiority Validation

## 0. How to use this document

You are a coding agent working locally in Python. Read this whole document before writing code. It defines the work, the order of work, and the points where you must stop and wait for the human (the "owner") to review.

Rules that apply throughout:

1. **Follow the phase order and the gates in Section 3.** Outcome data must not be downloaded, opened, or used until the analysis-plan freeze (Phase 4) is complete. This is enforced in code (Section 8).
2. **Do not guess at facts marked "VERIFY" (Section 14).** Check them against primary sources and record what you found.
3. **Surface decisions instead of silently making them.** If something in this document is ambiguous or conflicts with what you find in the data, write it to `docs/open_questions.md` and continue with the most conservative option, clearly labeled.
4. **Public data only.** You will never have access to PHI, member claims, or EHR data. Individual-level validation code is built and tested on synthetic data only (Section 12); the owner will run it on real data later in their own environment.
5. **Existing code is optional.** An existing package may be present as a starting point. You may reuse, refactor, or discard any of it. Do not preserve structure for its own sake. Document what you kept and why in `docs/design_notes.md`.
6. **Honesty over polish.** Reports must state negative and mixed results plainly. Do not tune choices to make the new index look better than the benchmarks.

---

## 1. Project context and framing

The owner is a data scientist who designed a census tract-level Social Determinants of Health (SDOH) scoring system using American Community Survey (ACS) 5-year estimates. The goal of the current work is to turn that design into a rigorously evaluated, open, refreshable resource, and to support one or more academic papers.

### 1.1 What is being claimed (and what is not)

**The claim is non-inferiority, not superiority.** The target statement is: *the new index predicts health outcomes at least as well as established indices (within a pre-specified margin), while offering other advantages.*

The advantages being argued are:

- **Transparent, documented mathematical construction** with every choice reproducible from code.
- **User-refreshability:** a single data source (ACS) and a one-command refresh when a new ACS 5-year release appears.
- **Explicit propagation of ACS sampling uncertainty** into index scores (published indices such as SVI are deterministic).
- **Multiple interpretable domains** plus a composite, so domain-level hypotheses can be tested.
- **Open-source release** as a research resource.

Do not write any text, docstring, report, or README that claims predictive superiority unless a pre-specified superiority test (not part of this plan) supports it.

### 1.2 Why this framing (literature context you should carry into reports)

- A comparison of the Social Deprivation Index (SDI), Area Deprivation Index (ADI), and CDC Social Vulnerability Index (SVI): *"Comparing Predictive Power of Area-Level Socioeconomic Status Indices Across Health Outcomes and Geographic Levels,"* Medical Care, 2025, PMID 41433210 (the owner refers to it as the "Rossi" paper; confirm authorship on the PubMed record) found comparable predictive power for SDI, SVI, and a *standardized* ADI, generally better than the Townsend index and poverty alone, strongest at tract level, controlling for age, gender, race/ethnicity, and comorbidities. The full text was not accessible when this plan was written, so effect sizes are unknown to the owner. Try to obtain them (see Section 14).
- A Census Bureau–linked study of 2.8 million primary care patients ("Validating 8 Area-Based Measures of Social Risk for Predicting Health and Mortality") reported ADI-GS as the most consistent predictor across subpopulations, with weaker prediction in small towns, rural, and micropolitan areas. Treat rural performance as a first-class subgroup in validation.
- SVI scores are deterministic and do not carry ACS sampling uncertainty (a Monte Carlo study of SVI exists; the gap this project targets is factor-based/composite indices across all tracts).
- Reviewers will challenge the latent-variable (reflective) rationale for factor analysis. Construction experiments therefore compare reflective (EFA), component-based (PCA), and formative/equal-weight constructions (Section 7).
- SVI includes a minority-status theme; the new index excludes race/ethnicity by design. Validation must account for this (Section 10.6).

### 1.3 Intended papers (context only; do not write them)

Resource/toolkit paper; validation (non-inferiority) paper; possibly a methods paper on uncertainty propagation and the reflective-vs-formative comparison. Your outputs should make each of these easy to write.

---

## 2. Locked design decisions

| Item | Decision |
|---|---|
| Production vintage | **ACS 2020–2024 5-year estimates** (Census API dataset `acs/acs5`, year `2024`). No other vintage may be substituted for the production index (see 2.2). |
| Geography | U.S. census tracts, **2020 boundaries** for the production/refresh product. Validation runs use the boundary vintage native to each outcome dataset (see 2.2). |
| Data source | ACS 5-year estimates via the Census Bureau API (primary). RUCA codes from USDA ERS tract crosswalk. |
| Fixed domains | **Income/Employment, Housing, Transportation.** |
| Optional domains | Social Support (name is provisional and likely a misnomer; do not defend it, propose better names in the report) and Food Access. Included in the final index only if they pass the justification gate (2.3). |
| Composite | A composite score is a core deliverable, built from the fixed domains (and optional domains that pass the gate). |
| Construction methods | **PCA, EFA (one-factor per domain unless diagnostics say otherwise), and equal-weight** composites, run across experiments. Optional variant: equal-weight on percentile ranks (SVI-style). |
| Orientation | All variables oriented so higher = greater deprivation before any scoring. |
| Validation framing | Non-inferiority to SVI (primary comparator) and other benchmark indices. |
| Environment | Local Python. |
| Missing data | Primary analysis is complete-case on the variables of the specification; excluded tracts are documented (Section 5.5). |

### 2.1 Domain definitions (starting candidates; the experiment grid varies these)

All variables are referenced by **registry ID** (Appendix B). The registry is the single source of truth for table IDs, cell codes, expected labels, numerators, denominators, and orientation. Do not define or describe a variable anywhere in code or reports except by its registry ID. Cell codes in Appendix B were drafted from recall of Census table layouts and from the owner's earlier design; they are **not authoritative**. The label assertion in Section 5.3 is authoritative, and any mismatch must stop the pipeline.

**Income/Employment**
- Core: `INC_UNEMP`, `INC_MEDHHI_INV`, `INC_POV`
- Candidates (tested, not assumed): `INC_LTHS`, `INC_UNINS`, `INC_PUBASST`, `INC_GINI`
- Excluded by design: severe poverty (nested with poverty; redundant).

**Housing**
- Core (structural): `HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_CROWD`
- Candidates: `HOU_RENT50`, `HOU_OWN50`, `HOU_PRE1980`, `HOU_VACANT`
- History: an earlier cost-burden-heavy set explained under 25% of first-factor variance, and vacancy was negatively correlated with overcrowding. Retest, do not assume. Test explicitly whether the domain splits naturally into **housing quality/structure** (`HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_PRE1980`) and **housing cost/crowding** (`HOU_CROWD`, `HOU_RENT50`, `HOU_OWN50`) subdomains (Section 7.1, factor 4).

**Transportation** — see 2.1.1.

**Social Support (exploratory; provisional name)** — `SUP_LIVALONE`, `SUP_SINGLEPAR`, `SUP_DISAB`, `SUP_LEP`, `SUP_ELDALONE`. The label does not match the content (disability and limited English proficiency are not social support). Treat as exploratory and propose neutral alternative names in the report (for example, "Household composition and communication vulnerability"). Several of these variables have incomplete definitions in the owner's earlier notes (status `O` in Appendix B); do not proceed with them until the definitions are resolved.

**Food Access (exploratory)** — see 2.1.2.

#### 2.1.1 Transportation: purpose, stratification options, and variables

**Purpose.** The reason for stratifying is to determine whether public transportation is adequate to replace car ownership as a primary means of getting around. A tract with many no-vehicle households is not necessarily deprived if transit makes car-free living viable; the same rate in a car-dependent tract signals real access deprivation. In other words, `TRN_NOVEH` plausibly means different things in different places (this is the assistant's reasoning, not an established finding; the experiments test it). RUCA codes measure commuting-flow-based urbanization, not transit adequacy, so the RUCA split is only a proxy. Test these alternatives as the experimental factor "transportation stratification definition":

| Option | Definition | Data | Notes |
|---|---|---|---|
| S1 | RUCA binary: urban = 1–3, rural = 4–10 (prior design) | USDA ERS RUCA crosswalk | Proxy only; also test alternative cutoffs (for example, treating RUCA 4–6 as urban or as a third "small town" stratum) |
| S2 | **Transit-viability binary** from ACS: tract is "transit-viable" if `TRN_TRANSIT` (share of workers commuting by public transit) is at or above a threshold t | ACS only | No standard definition of "robust transit" exists. Choose t from the national distribution or a mixture model **without outcome data** (candidates to compare: 3%, 5%, 10%) and report sensitivity of the strata and downstream scores to t |
| S3 | **Zero-vehicle alternative-means share**: among workers in zero-vehicle households, share commuting by transit, walking, bicycle, or working from home (`TRN_ZV_ALT`); tract is "car-free viable" above a threshold | ACS only (table B08141 or equivalent; VERIFY) | Revealed-behavior measure of whether people without cars manage without driving; small-count and MOE problems likely in low-population tracts |
| S4 | **Continuous, no hard split:** car-free burden = `TRN_NOVEH` weighted by (1 − viability), where viability is a continuous 0–1 transform of `TRN_TRANSIT` and/or `TRN_ZV_ALT`, combined with the long-commute variables | ACS only | Formative composite; avoids a binary cut; weights set in the analysis plan |
| S5 | **Non-ACS transit supply (optional, owner approval required):** EPA Smart Location Database transit proximity/frequency (block-group level, aggregate to tract) or stop density computed from GTFS feeds via the BTS National Transit Map | Non-ACS | Breaks the single-source claim and has its own refresh schedule; run only if the owner approves in `docs/open_questions.md`, and label all results "outside the ACS-only claim." VERIFY currency and vintage of each source |

**Variables by stratum (options S1–S3).**
- *Transit-viable / urban stratum:* core `TRN_LONG45`, `TRN_LONG60`; candidates `TRN_TRANSIT`, `TRN_MEANTT`, `TRN_NOVEH`.
- *Car-dependent / rural stratum:* core `TRN_NOVEH`; candidates `TRN_VEH_PER_WORKER`, `TRN_LONG60`.
- With one to three variables per stratum, EFA is not identified or is unstable (a one-factor model needs at least three indicators). Skip EFA when k < 3 and log it; PCA and equal-weight proceed.
- Note that `TRN_LONG45` and `TRN_LONG60` are nested in the same distribution (adjacent categories), so check their redundancy.

**Stratum handling is also an experimental factor.** Compare: (a) standardize each variable nationally and apply stratum-specific variable sets and weights; (b) standardize within stratum, then combine; (c) percentile within stratum. Report how much tract rank order and quintile classification change, and flag that scores from separate stratum solutions are not guaranteed to be on a common metric.

#### 2.1.2 Food Access: candidates and open decision

No ACS table measures physical food access (distance to or density of grocery stores). Within the ACS, the realistic candidates are all measures of food-assistance receipt:
- `FOOD_SNAP`: share of households receiving SNAP.
- `FOOD_SNAP_POVSHARE`: share of households in poverty receiving SNAP (the earlier design called this "SNAP among the poor").
- `FOOD_SNAP_GAP`: share of households in poverty **not** receiving SNAP (unmet need or take-up gap). Direction of deprivation is arguable, and it is affected by state eligibility rules and by citizenship composition, so treat as exploratory.
- `FOOD_SNAP_NET_POV`: SNAP receipt after partialling out poverty (the residual from regressing `FOOD_SNAP` on `INC_POV`). Interpretable as reliance beyond what poverty predicts; scoring a residual has its own interpretation problems, so test and report.
- `TRN_NOVEH` as a food-access variable: allowed only in labeled "with reused variable" variants, never as the sole substantive indicator.

SNAP is income-tested, so its correlation with income is partly structural, not merely an artifact. Report correlations with `INC_POV` and flag redundancy via the justification gate (2.3).

**Options for non-ACS food access (owner decision required; see 2.4):**
- (A) Keep Food Access ACS-only, relabel it "food assistance reliance" or fold it into Income/Employment, and keep it exploratory. *Default for the agent.*
- (B) Add an optional non-ACS module: USDA Food Access Research Atlas (tract-level low-income/low-access flags and distance measures; VERIFY the latest release, its data year, and refresh schedule, since the owner's earlier index had maintenance problems with such sources) or store-location distances derived from the USDA SNAP Retailer Locator (VERIFY). Labeled outside the ACS-only claim.
- (C) Drop the domain.
The agent must not download non-ACS food data unless the owner approves option B.

### 2.2 Vintage and boundary alignment

- **Production index vintage (explicit): ACS 2020–2024 5-year estimates** (Census API dataset `acs/acs5`, year `2024`), on **2020 census tract boundaries.** This vintage is the target for the production outputs, the construction experiments (Phase 3), and the frozen primary specification. Do not substitute 2019–2023 or any other vintage. If any required table or cell is unavailable for 2020–2024, stop and report it to the owner instead of falling back.
- **Validation runs.** Each run uses a single ACS vintage for the new index and all benchmark indices, and the tract (or county) boundaries native to the outcome dataset. Do not crosswalk outcomes between 2010 and 2020 tracts when you can instead build the index on the matching vintage.
  - **Primary validation run:** the 2020–2024 production vintage, for every outcome and comparator edition that overlaps it (VERIFY: whether an SVI edition built on ACS 2020–2024 exists; whether county mortality for 2020–2024 is final or provisional; whether SDI/ADI exist for that period).
  - **Secondary vintage-matched runs:** where no comparator edition aligns with 2020–2024 (for example SVI 2022 on ACS 2018–2022), or where the outcome data are older (USALEEP: 2010–2015 deaths on 2010 tracts, paired with ACS 2011–2015 and the closest-period SVI edition). These runs are for validation only and do not change the production vintage.
- Benchmark indices must use the same ACS vintage as the index being compared with them in that run.
- The 2020–2024 window includes ACS data collected in 2020, when collection was disrupted by the pandemic (VERIFY details and Census guidance). State this in the limitations and, where feasible, report a sensitivity check using a window that excludes 2020.

### 2.3 Justification gate for optional domains and candidate variables

A candidate domain or variable is added to the final specification only if **all** of the following are documented, in the analysis plan, before outcome data are accessed:

1. A written theoretical rationale (one paragraph, citing a mechanism).
2. Coherence diagnostics pass (Section 7.3 criteria): parallel analysis supports the structure, loadings adequate.
3. Not redundant: correlation with existing domain scores and variance inflation below pre-set limits (defaults: |r| < 0.85 with any other domain score; VIF < 5).
4. Stable across urban/rural strata and regions (Tucker congruence reported).

Outcome performance is **not** a criterion for inclusion (Section 8).

---

### 2.4 Open owner decisions (agent: record these in `docs/open_questions.md`, proceed on the stated default, and do not guess)

1. **Non-ACS food access data** (Section 2.1.2 options A/B/C). Default: A.
2. **Non-ACS transit supply data** (option S5, Section 2.1.1). Default: do not use.
3. **Cell-level definitions in Appendix B marked `O`:** `SUP_SINGLEPAR` (cells and denominator: all families versus families with own children under 18), `SUP_DISAB` (cells from table C18108), `SUP_LEP` (cells from B16004), `SUP_ELDALONE` (confirm the B11010 cells). The owner has an existing implementation. Locate its variable definitions in the existing package or configuration, load them into the registry, and show any differences from Appendix B in `reports/A_data_inventory.md`.
4. **Transit-viability threshold** for option S2 (selected without outcome data and documented in the analysis plan).
5. **Baseline model B1** (race/ethnicity composition as a control) and its interpretation (Section 10.2).

---

## 3. Phases and gates

| Phase | Work | Needs outcome data? | Gate at end |
|---|---|---|---|
| 1 | Data layer (ACS fetch, derived variables, cleaning) | No | **Checkpoint A:** data inventory + variable QA report to owner |
| 2 | Uncertainty layer (SEs, Monte Carlo) | No | Unit tests pass against Census worked examples |
| 3 | Construction experiments (PCA/EFA/equal-weight grid) | No | **Checkpoint B:** construction report to owner |
| 4 | Analysis-plan freeze | No | **Checkpoint C:** owner approves frozen plan; git tag created |
| 5 | Benchmarks and outcome data acquisition | Yes (only after tag) | Data manifest; list of anything that could not be fetched |
| 6 | Validation (non-inferiority, subgroups, uncertainty effects) | Yes | **Checkpoint D:** validation report to owner |
| 7 | Release-ready package, docs, refresh command | No | Final deliverables checklist (Section 15) |

At every checkpoint, stop and produce the named report. Do not proceed until the owner replies.

---

## 4. Suggested package layout

You may change this. Use `src/` layout, `pyproject.toml`, pinned dependencies, `pytest`, and a single CLI entry point.

```
sdoh_index/
  pyproject.toml
  README.md
  config/
    variables.yaml          # every ACS variable: table, cells, numerator/denominator, orientation, domain, candidate/core status
    domains.yaml            # domain membership by experiment
    experiments.yaml        # the experiment grid (Section 7)
    analysis_plan.yaml      # written at freeze (Phase 4)
  src/sdoh_index/
    acs/                    # API fetch, caching, sentinel handling, vintage handling
    geo/                    # RUCA, boundaries, crosswalks, county aggregation
    derive/                 # rates and their standard errors
    uncertainty/            # Monte Carlo engine, reliability metrics
    construct/              # pca.py, efa.py, equal_weight.py, composite.py, orientation.py
    diagnostics/            # parallel analysis, loadings, ECV/omega, Tucker congruence, redundancy
    benchmarks/             # SVI, SDI, ADI, poverty-only fetch and harmonization
    outcomes/               # loaders (guarded by freeze check), schemas
    validation/             # models, metrics, non-inferiority tests, cluster bootstrap
    synthetic/              # generators for ACS-like and outcome-like data
    cli.py
  tests/
  docs/
    design_notes.md
    open_questions.md
    data_manifest.md
  reports/
  data/
    raw/ interim/ processed/
    outcomes/               # empty until the freeze tag exists
```

Dependency guidance: numpy, pandas (or polars), scipy, statsmodels, scikit-learn, pyyaml, requests, geopandas only if needed. For EFA, check the maintenance status of `factor_analyzer` before relying on it; if it is stale or buggy, implement EFA (principal axis or ML extraction) directly or use `statsmodels`, and validate against known solutions on synthetic data. Record the choice in `docs/design_notes.md`.

---

## 5. Phase 1 — Data layer

### 5.1 ACS fetch
- Fetch by variable list from `config/variables.yaml` for all tracts in the 50 states + DC (decide on Puerto Rico and document). Fetch **estimates and margins of error (MOEs)** for every input cell.
- A Census API key is required for volume. If absent from the environment, stop and ask the owner to supply `CENSUS_API_KEY`. Cache raw responses with timestamp, URL, and content hash.
- Parameterize vintage (`--acs-year`, `--period 5`), and detect table-structure changes between vintages (for example, a table or cell no longer published). Fail loudly and log, do not silently drop variables.

### 5.2 Sentinel and annotation values
- Convert Census sentinel estimate values (for example −666666666, −999999999, −888888888, −222222222) to null before any calculation, in all fields, not only B19013.
- MOE sentinels carry different meanings (VERIFY against Census annotation documentation; commonly cited: −555555555 estimate controlled/no sampling error, −333333333 median falls in an open-ended interval, −222222222 too few sample observations). Handle each deliberately: "controlled" implies SE = 0; open-ended or insufficient-sample cases imply null SE and need an explicit policy (documented, with counts).

### 5.3 Derived variables and the variable registry

- Implement the registry in `config/variables.yaml` from Appendix B. Each entry has: `id`, `domain`, `status` (`C`, `V`, or `O`; see Appendix B), `numerator_cells`, `denominator_cells`, `orientation`, `expected_label_contains` (a list of strings that must appear in the Census variable label), and `notes`.
- **Label assertion (required, authoritative).** For each vintage, fetch the Census variable metadata (`.../acs/acs5/variables.json`). For every registry cell, assert the code exists and that its label contains all of its `expected_label_contains` strings (case-insensitive). On any failure, stop the build, write the code, the expected strings, and the actual label to `docs/open_questions.md`, and do not substitute a different cell. Reports must include the full registry with the actual labels retrieved.
- **Reconcile with existing code.** If an existing package contains variable definitions, parse them, diff against the registry, and report every difference in `reports/A_data_inventory.md`. Known discrepancies to check first (the assistant's recall conflicts with the owner's earlier notes; one of them is wrong):
  - Travel time to work: the earlier design used `B08303_013E` for 45–59 minutes and `B08303_014E` + `B08303_015E` for 60+. The assistant recalls table B08303 as having 13 cells (total plus 12 time bins), with 45–59 at `_011`, 60–89 at `_012`, and 90+ at `_013`. If the recall is right, the earlier cells would select the wrong bins. Resolve by label.
  - SNAP tables: the earlier design attributes "SNAP among households in poverty" to `B22010`; the assistant recalls `B22003` as the receipt-by-poverty-status table and `B22010` as receipt by disability status. Resolve by label.
- Specific notes:
  - Uninsured rate: sum all "no coverage" cells in B27001 across the age/sex groups over the table total; document the cell list actually used.
  - Elderly living alone: the earlier design divides by the 65+ population (from B01001) instead of households; this is a known inconsistency with the other rates. Provide a household-denominator variant as a candidate.
  - Median household income: invert after standardization (record the convention).
  - Commuter denominator: the earlier design defined commuters as `B08301_001E − B08301_021E`. Table B08303 totals workers who did not work from home; assert that the two agree (within published rounding/controls) and document any difference.
- Every derived variable carries an SE (Phase 2).

### 5.4 RUCA and geography
- Fetch USDA ERS tract-level RUCA crosswalk for the relevant census vintage (RUCA is defined on specific tract vintages; VERIFY and handle the 2010→2020 mapping for the production index).
- Urban = RUCA 1–3, rural = 4–10 (as previously specified). Make the cutoff configurable and report sensitivity to alternatives (for example, treating RUCA 4–6 as urban or "small town").

### 5.5 Exclusions
- Record every excluded tract and the reason (missing input, zero population, zero denominators, null SE policy).
- Produce a table comparing excluded versus included tracts on population size, rurality, poverty rate, and region. Previously about 2.5% of tracts were excluded; confirm and describe whether exclusion is plausibly non-random.

**Checkpoint A deliverable:** `reports/A_data_inventory.md` with the full variable registry and the actual Census labels retrieved for every cell (label-assertion results), the diff against any existing implementation, variable availability per vintage, distributions and missingness per variable, sentinel counts, exclusion analysis, and open questions.

---

## 6. Phase 2 — Uncertainty layer

### 6.1 Standard errors for derived variables
- ACS MOEs are published at the 90% level: SE = MOE / 1.645.
- Sum of estimates: SE = sqrt(Σ SE_i²).
- Proportion p = X / Y where X is a subset of Y: SE = (1/Y) · sqrt(SE_X² − p² · SE_Y²). If the radicand is negative, use the ratio formula SE = (1/Y) · sqrt(SE_X² + p² · SE_Y²).
- Ratio of non-nested quantities: use the ratio formula.
- Medians (B19013): use the published MOE; no derivation. Handle inversion by transforming the SE appropriately.
- Where available and practical, prefer the ACS **variance replicate tables** (VERIFY availability at tract level for 5-year data) which give exact variances for derived estimates and handle covariance. If used, document the fetch and processing. If not, state clearly that approximation formulas ignore covariance between cells.
- Unit-test every formula against the Census Bureau's published worked examples (ACS Accuracy of the Data, worked examples). Tests must reproduce the published numbers.

### 6.2 Monte Carlo engine
- For each draw, sample every input variable from a distribution centered on its estimate with its SE (normal, truncated to the valid range, e.g., rates in [0, 1]), run the full scoring pipeline, and store results.
- Default draws: 500 (configurable; set a seed; log it). Memory: process in tract chunks; do not hold all draws for all tracts and variables in memory (about 85k tracts × ~30 variables × 500 draws is several GB).
- **Fixed-weight design (default):** estimate loadings or component weights once from point estimates, hold them fixed across draws, and propagate input noise to scores. Rationale: with ~70–85k tracts, sampling variance in loadings is small relative to tract-level input noise, and fixed weights match the versioning approach. As a sensitivity check on a subsample or fewer draws, also refit per draw and compare score SDs; report whether the fixed-weight shortcut understates uncertainty.
- Independence across tracts is assumed; state this. Independence across variables within a tract is the default unless replicate tables are used; state this.

### 6.3 Outputs per tract, per index (domain and composite)
- Point score, SE, 95% interval, percentile rank and its 95% interval, probability of falling in each quintile (and top decile).
- **Reliability** at the aggregate level: 1 − mean(SE²) / var(score), reported overall and stratified by urban/rural, tract population size, and region. Maps or tables of where uncertainty is high.
- Classification stability: share of tracts whose quintile assignment is stable in ≥ 80% of draws (threshold configurable).

### 6.4 Downstream measurement-error handling (used in Phase 6)
Provide implementations for at least: (a) restricting to high-reliability tracts, (b) regression calibration (replace score with its expected true score given observed score and error variance), and (c) an optional SIMEX analysis. These test whether noise attenuates predictive performance and whether the new index's uncertainty output is useful.

---

## 7. Phase 3 — Construction experiments

No outcome data are used here. The aim is to understand how much the construction choice matters and to select a primary specification by pre-stated criteria.

### 7.1 The experiment grid (`config/experiments.yaml`)

Factors (cross them; skip invalid cells and log why):

1. **Method:** `pca`, `efa`, `equal_weight_z`, optional `equal_weight_rank` (SVI-style percentile ranks).
2. **Domain definition:** `core` (Section 2.1 core variables only) versus `core_plus_candidates` (each candidate tested individually and in the combined set), plus the optional-domain variants.
3. **Transportation stratum handling:** (a), (b), (c) from Section 2.1.1.
4. **Housing split:** single housing domain versus quality/cost subdomains.
5. **Composite method:** the same four methods applied to domain scores (with PCA/EFA on the domain-score matrix).
6. **Transportation stratification definition:** options S1–S4 from Section 2.1.1 (S5 only if the owner approves), including the RUCA-cutoff and transit-threshold sensitivity analyses.

### 7.2 Method specifications

- **Equal-weight:** mean of oriented z-scores (national standardization unless the experiment says otherwise); the rank variant uses national percentile ranks.
- **PCA:** on the correlation matrix of oriented standardized variables; score = PC1; sign set so higher = more deprived (use correlation with the equal-weight score to fix the sign). Report variance explained by PC1 and eigenvalues.
- **EFA:** the final construction is a **common factor model with one factor per domain, and one factor for the composite.** The domain score (or composite score) is that single factor's score. Extraction by principal axis or maximum likelihood (state which). **Rotation does not apply to a one-factor model, so no rotation is used in the final construction.** The earlier practice (extract several factors, test rotations, keep the rotation that maximizes the first factor's loadings, take the first factor) is retired.
  - Multi-factor fits appear **only as diagnostics:** parallel analysis, and an exploratory two-factor fit (oblique rotation such as oblimin or promax, used only to interpret how a domain would split). If diagnostics show that a domain is multidimensional, the single-factor score is a poor summary of it. Record that finding, flag the domain for splitting (for example Housing into quality and cost/crowding) or for formative treatment, and report it. Do not replace the single factor with the first factor of a rotated multi-factor solution.
- **Factor scores:** use regression (Thomson) scores by default; report whether Bartlett scores change classifications.
- **Orientation check:** assert that loadings/weights are positive for all oriented variables; flag any negative loading (it signals a concept problem such as the earlier vacancy/overcrowding conflict).
- EFA with k < 3 indicators: skip and log. Do not fall back silently.

### 7.3 Diagnostics (per domain, per experiment cell)

- Correlation matrix, KMO (interpret cautiously with very large N; Bartlett's test is uninformative at this sample size, so report but do not rely on it).
- Parallel analysis (with the number of retained factors).
- Loadings and communalities. Rule of thumb for adequacy: loadings ≳ 0.4, flagged below; this is a convention, not a threshold with strong authority.
- **No fixed variance-explained cutoff.** Report PC1 variance and factor-based variance explained descriptively. The previous 30% (revised from 50%) threshold has no established authority and variance explained depends mechanically on the number of variables.
- For domains with ≥ 4 indicators: explained common variance (ECV) and omega hierarchical from a bifactor or hierarchical solution where identified. Guideline values from psychometric literature (ECV and PUC above about 0.70 suggest essentially unidimensional common variance; stricter values such as ECV > 0.80 and omega-hierarchical > 0.85 when method effects are unbalanced) were developed for item-level scales. Report them as supplementary, by analogy only. Do not apply to domains with 3 or fewer indicators.
- **Stability:** Tucker's congruence coefficient of loadings across (i) the strata defined in Section 2.1.1, (ii) the four Census regions (and optionally states with enough tracts), and (iii) ACS vintages. Values around 0.95 or higher are conventionally read as "the same factor"; report the raw values.
  - **Overlap between vintages (required handling).** ACS 5-year releases share survey years: consecutive releases share four of five years (for example 2019–2023 and 2020–2024 share 2020–2023), releases two years apart share three (2018–2022 and 2020–2024 share 2020–2022), and so on. Fully independent windows must be at least five years apart (for example 2015–2019 and 2020–2024). Overlapping windows reuse the same sampled households, so their sampling errors are positively correlated and similarity between adjacent vintages is partly mechanical. Therefore run and label two separate analyses:
    1. **Refresh stability (overlapping vintages, descriptive).** How much do loadings, domain scores, and quintile assignments move on a routine annual refresh? This is a useful property of the resource, but it must **not** be presented as evidence that the factor structure replicates, and observed changes must not be read as independent noise or as real change without accounting for the shared data.
    2. **Structural replication (non-overlapping windows).** Use these for any claim that the loading structure is stable. Preferred pair: 2015–2019 and 2020–2024. Loadings are national parameters, so comparing them across the 2010/2020 tract-boundary break needs no crosswalk; comparing tract-level scores across the break does.
- **Redundancy:** VIF and pairwise correlations among variables within and across domains (explicitly flag nested numerator/denominator pairs such as poverty/severe poverty and SNAP/SNAP-among-poor, and reused variables).
- Noise effect: compute the correlation matrix and parallel-analysis results from (a) point estimates and (b) a disattenuated version using Phase 2 error variances; report whether measurement noise explains weak first factors.

### 7.4 Comparison across methods
- Pairwise Pearson and Spearman correlations of tract scores across methods, per domain and for the composite.
- Quintile agreement (weighted kappa) and the share of tracts changing quintile; list the characteristics of tracts that change most (rurality, population, region).
- Convergent validity: correlations of each domain and composite with SVI themes and overall SVI, SDI, ADI (benchmark fetch is needed here, which is allowed since benchmarks are not outcome data), and poverty alone.
- State the practical conclusion directly: if methods correlate above about 0.95 and classify nearly identically, the choice is mainly about justification; if not, say where and why they diverge.

### 7.5 Primary specification selection (pre-stated criteria, no outcome data)

Select one primary specification for the composite and domains using only these criteria, in this priority order, documented in the analysis plan with the evidence:
1. Domain coherence diagnostics (Section 7.3) pass or domain is split/handled as formative.
2. Transparency and ease of explanation (the project's stated advantage); ties go to the simpler construction.
3. Cross-stratum, cross-region, and structural (non-overlapping-vintage) stability.
4. Tractability of uncertainty propagation and versioning (fixed weights).
5. Degree of agreement with alternatives (if all agree, prefer the simplest).

Retain all other constructions as pre-registered **secondary** specifications that will be evaluated and reported in validation, labeled as such.

**Checkpoint B deliverable:** `reports/B_construction.md` with the grid results, diagnostics tables and figures, method comparison, the recommended primary specification with justification, optional-domain gate decisions, and open questions.

---

## 8. Phase 4 — Analysis-plan freeze

### 8.1 What to write
`config/analysis_plan.yaml` and `docs/analysis_plan.md` containing: primary and secondary specifications; final variable lists per domain; stratum handling; Monte Carlo settings; the list of comparator indices and their exact versions; outcomes (primary and secondary); baseline model(s); metrics; non-inferiority margin rule (Section 10.4); inference procedure (Section 10.5); subgroup analyses; handling of unavailable outcome datasets; and the release-ready bar (Section 10.8).

### 8.2 Technical enforcement
- On owner approval at Checkpoint C, create an annotated git tag `analysis-plan-v1` and record the SHA-256 of `analysis_plan.yaml` in `docs/data_manifest.md`.
- Outcome loaders in `outcomes/` and the `validate` CLI command must refuse to run unless (a) the tag exists, and (b) the plan hash matches. Any later change to the plan requires a new tag (`analysis-plan-v2`), and the final report must list every deviation from v1 and why.
- Exploratory analyses after the freeze are allowed but must be labeled exploratory in the report.

---

## 9. Phase 5 — Benchmarks and outcome data

### 9.1 Benchmark indices (fetch and harmonize to the tract level)
- **CDC/ATSDR SVI:** editions as needed for the vintage-matched runs (2014, 2016, 2018, 2020, 2022 tract files; VERIFY which are still obtainable; the owner noted possible availability disruptions in 2025). Retain overall and theme-level percentile rankings.
- **SVI excluding the minority-status theme:** construct from the theme-level fields (the exact fields depend on the edition; VERIFY) as a like-for-like comparator because the new index excludes race/ethnicity.
- **SDI (Robert Graham Center):** tract-level scores for the relevant ACS period (VERIFY availability per vintage).
- **ADI (Neighborhood Atlas):** published at the block-group level and may require registration. If a login is required, stop and ask the owner. Aggregate to tracts with population weights, document the method, and produce both a national-rank and a standardized version. The Medical Care comparison noted a "standardized ADI" outperformed the non-standardized one; look up its exact definition (VERIFY) and implement accordingly, documenting any uncertainty about the definition.
- **Poverty-only baseline:** tract poverty rate from the same ACS vintage.
- **Townsend index (optional):** include if simple to reproduce from the same ACS vintage.

### 9.2 Outcome data (public only)
Attempt programmatic acquisition; for anything that needs a manual step (terms of use, web-form export, registration), write exact instructions to `docs/data_manifest.md` and ask the owner. Record provenance (URL, date, hash) for everything. Anything unobtainable is omitted from validation and listed as such. VERIFY each source's geography, years, suppression rules, and API limits before relying on it.

Candidate outcomes, with intended role (set final roles in the analysis plan):

| Outcome | Geography | Role | Notes |
|---|---|---|---|
| Life expectancy at birth (USALEEP) | 2010 tracts, 2010–2015 | **Primary** | Only tract-level measured outcome expected to be public. Old vintage; must be paired with ACS 2011–2015 and 2010 boundaries. |
| All-cause age-adjusted mortality (CDC WONDER or equivalent) | County | **Primary** | Index aggregated from tract scores by population-weighted mean. CDC WONDER API may be limited to national queries (VERIFY); web export may be manual. |
| COVID-19 mortality | County | **Primary** | Period to be fixed in plan (for example 2020–2022); match to ACS 2018–2022 and SVI 2022. |
| Drug overdose mortality | County | **Primary** | Small-count suppression is substantial in rural counties; model counts (Poisson/negative binomial with population offset) and analyze the selection effect of suppression. |
| CDC PLACES tract estimates | Tract | **Secondary only** | Model-based using ACS covariates (age, race/ethnicity, sex, education, poverty). CDC itself warns of collinearity when PLACES is used in other models, so correlations are inflated and cannot discriminate between indices. Report with this warning in every table. |
| CMS Medicare Geographic Variation PUF | County (VERIFY) | Secondary | Medicare fee-for-service utilization/cost; age-65+ skew. |

Aggregation rule for county outcomes: all indices (new and benchmarks) are aggregated identically (population-weighted mean of tract scores as primary; population share in the most deprived quintile as secondary). Do not use any benchmark's own county-level release.

---

## 10. Phase 6 — Validation

### 10.1 Design principle
The Rossi-style individual-level design (individual outcomes; area index as a predictor; controls for age, sex, race/ethnicity, comorbidity; incremental predictive value across geographic levels) cannot be executed on public data because individual-level records with tract identifiers are not public. Therefore:

- **Executed now (public data):** the ecological analogue at tract level (USALEEP, PLACES secondary) and county level (mortality, COVID, overdose, Medicare GV).
- **Built and tested now on synthetic data, executed later by the owner:** the full individual-level module (Section 10.7). Make it dataset-agnostic and driven by a config/schema file.

State this limitation prominently in the validation report. The ecological results are weaker evidence than the individual-level design, and the report must not overstate them.

### 10.2 Models and metrics
- **Baseline model B0:** outcome ~ urbanicity (RUCC or RUCA-based) + state fixed effects (+ log population density). Age-adjusted outcomes are used where available.
- **Sensitivity baseline B1:** B0 + ecological race/ethnicity composition. Report both; note that SVI contains a minority-status component and the new index does not, so B1 changes the comparison.
- **Index models:** B0 + index (each comparator and each specification separately; also B0 + two indices where useful for incremental value).
- **Metrics (continuous outcomes, e.g., life expectancy, log rates):** out-of-sample R² and RMSE under **spatial cross-validation** (hold out whole counties/states or spatial blocks, not random tracts), and incremental R² over B0.
- **Metrics (counts/rates, e.g., overdose, COVID):** Poisson or negative binomial deviance and pseudo-R² with population offset, again under spatial CV.
- **Metrics (binary, individual-level module):** incremental AUC over base covariates, Brier score, calibration slope/intercept.
- Check residual spatial autocorrelation (Moran's I) for each model; if present, report and include a spatial-error or spatial-lag sensitivity analysis.

### 10.3 Comparators
Primary: SVI overall. Secondary: SVI without the minority-status theme, SDI, standardized ADI, non-standardized ADI, poverty-only (and Townsend if built). New-index variants: primary specification (composite and each domain) and all secondary specifications from the freeze.

### 10.4 Non-inferiority margin (rule-based; read carefully)

**Honest status:** the literature gives a qualitative anchor but no published, standard non-inferiority margin for comparing area-level indices, and the effect sizes from the closest study were not available when this plan was written. The margin below is therefore a **stated, defensible rule**, not a literature-derived number. Say exactly this in the paper-facing report.

Definitions per outcome and metric: let Δ = metric(new index model) − metric(SVI model), where larger is better (for error metrics, flip the sign).

**Margin δ per outcome = max(reference spread, floor)**, where:
- **Reference spread:** the observed range, within the same outcome and vintage-matched run, of the metric across the three established indices SVI, SDI, and standardized ADI. Rationale: the closest published comparison treats these three as comparably predictive, so differences within their own spread are by construction tolerated by the literature's own standard; and, in the same study, they generally outperformed Townsend and poverty alone, so δ must also remain **smaller than the gap between the established indices and the poverty-only baseline** in the same run. If that condition fails (the established indices barely beat poverty alone for an outcome), report non-inferiority for that outcome as **not interpretable**.
- **Floor:** a minimum margin to avoid vanishing tolerance when the three indices happen to be nearly identical: default 0.01 in R² (or 0.005 in AUC for the individual-level module), configurable in the plan.

Also report the alternative **relative margin** form: the new index retains at least 90% of SVI's incremental gain over B0 (retention ratio with CI). Present both; the primary claim uses δ as defined above.

If the owner later obtains effect sizes from the closest published comparison, revise δ in a new plan version and report the change.

### 10.5 Inference
- Non-inferiority claim for an outcome holds if the lower bound of the one-sided 97.5% confidence interval of Δ exceeds −δ.
- Confidence intervals from a **paired cluster bootstrap** (resample counties or states as clusters, recompute both models on each resample; 1,000+ resamples; seeded). Justify the cluster level in the report.
- **Multiplicity:** non-inferiority must hold on **all primary outcomes** (intersection-union logic; no alpha adjustment is applied, which is conservative in the sense that failing any primary outcome means the overall claim fails). Secondary outcomes are descriptive.
- Also run a one-sided superiority test descriptively, clearly labeled exploratory, so results are not selectively reported.
- Validate this procedure by simulation before using it (Section 12.3): empirical type I error and power under known truths.

### 10.6 Subgroup and robustness analyses (pre-specified)
- Urban vs rural; the four Census regions; tracts/counties by population size and by ACS reliability quintile; by ecological racial/ethnic composition quintiles; by poverty level.
- Report performance gaps by subgroup, motivated by the finding that area-based measures predicted less accurately in small towns and rural areas.
- Comparator "SVI without the minority-status theme" is needed to interpret any difference attributable to the race/ethnicity exclusion.
- Geographic-scale sensitivity: tract versus county aggregation, noting the modifiable areal unit problem; discuss but do not over-interpret.
- Uncertainty effects (Phase 2 outputs): compare predictive performance using (a) point scores, (b) regression-calibrated scores, (c) restriction to high-reliability tracts. Report whether the new index's uncertainty information improves anything, or whether it is simply additional output.

### 10.7 Individual-level module (synthetic-tested; owner runs later)
- Input schema (configurable): `person_id`, `tract_geoid` (and optionally county/ZIP/block group), `age`, `sex`, `race_ethnicity`, comorbidity score, outcome flags (binary), follow-up time (optional), and a table of area indices joined by tract.
- Models: logistic regression (and Cox/Poisson if follow-up time is provided) of outcome on base covariates ± index; metrics are incremental AUC, Brier, calibration; paired cluster bootstrap by tract or county; non-inferiority test as in 10.5.
- Support multiple geographic levels (tract, block group if provided, ZIP, county) for scale comparison.
- Safety: never log row-level data; no data leaves the process; write only aggregate outputs; include a `--dry-run` that validates schema without fitting.
- Test with synthetic individuals generated from known truths (Section 12).

### 10.8 Release-ready bar (pre-specified)
The toolkit is "release-ready" for a research-resource release when:
1. Pipeline verification passes (tests, refresh reproducibility, Census worked-example SE tests).
2. Non-inferiority to SVI is established, per 10.4–10.5, on all **primary** outcomes that were obtainable, or the shortfalls are documented plainly and the owner decides whether to release with caveats.
3. Documented limitations are written (Section 15).
Beyond this bar, additional outcomes, geographies, and subpopulations are reserved for later papers.

**Checkpoint D deliverable:** `reports/D_validation.md` with all primary results, subgroup results, robustness checks, a table of deviations from the frozen plan, limitations, and what could not be fetched.

---

## 11. Phase 7 — Release-ready package

- **Refresh command:** `sdoh-index refresh --acs-year YYYY` runs fetch → derive → uncertainty → construct → export, using the frozen primary specification and *fixed weights from the reference year* by default (flag to refit; if refit, log loading drift against the reference year and warn). Document how weight anchoring affects comparability across vintages.
- **Exports:** tract-level CSV/Parquet with GEOID, vintage, domain scores, composite, SEs, intervals, percentile ranks and intervals, reliability flags, urban/rural flag, and exclusion flags with reasons. Data dictionary included.
- **Documentation:** README, methods document (every formula and choice), versioning policy, limitations, how to cite, and how to add or remove variables via YAML.
- **Tests:** unit tests for every formula, synthetic recovery tests for PCA/EFA/equal-weight, end-to-end test on a small fixture state, and CI configuration.
- **Reproducibility:** pinned environment file, seeds, data provenance manifest.

---

## 12. Synthetic data and testing

### 12.1 ACS-like synthetic tracts
Generate tracts with: known latent domain structure (including one domain that is truly reflective, one that is formative with orthogonal indicators like the real transportation case), realistic rate distributions, nested denominators, urban/rural strata, sample-size-dependent MOEs, and sentinel values. Used to verify that EFA/PCA recover known loadings, that diagnostics behave correctly (for example, parallel analysis detects two factors when two exist), and that SE formulas and Monte Carlo reproduce known sampling variability.

### 12.2 Outcome-like synthetic data
Generate county- and tract-level outcomes from the latent deprivation with spatial autocorrelation and configurable noise, with different true weighting of domains across scenarios, including scenarios where SVI-like equal weighting is correct and ones where it is not. Match the schema of the public datasets in Section 9.2 (columns, suppression behavior such as small-count masking) so the same loaders can be exercised. Do not include real data in the repository.

### 12.3 Simulation study of the non-inferiority procedure
Using 12.1 and 12.2: estimate type I error (true Δ equal to −δ) and power (true Δ = 0) for the cluster-bootstrap non-inferiority test under several spatial correlation levels and cluster sizes. Report in `reports/` and fix the procedure if it is miscalibrated.

### 12.4 Individual-level synthetic data
Generate individuals nested in tracts with known covariate effects and known area-effect, for the module in 10.7.

---

## 13. Reproducibility, provenance, and safety

- Every external dataset: URL, retrieval date, hash, license/terms, vintage, geography, and transformation steps in `docs/data_manifest.md`.
- Fixed seeds everywhere randomness is used; log them in reports.
- No secrets in the repository (API keys via environment variables).
- No PHI, ever. If any dataset you retrieve appears to contain individual-level records, stop and tell the owner.
- Large raw downloads go in `data/raw/` (gitignored); small config and results are committed.

---

## 14. Items to VERIFY (do not assume)

1. ACS table structures per vintage; the B27001 uninsured construction; availability of each candidate table/cell; geography vintage of each ACS 5-year release (which release is the first on 2020 tract boundaries).
2. Census annotation codes for estimates and MOEs and the correct treatment of each.
3. Availability of ACS variance replicate tables at tract level for 5-year data and how to use them.
4. RUCA vintages and their mapping to the tract vintages used.
5. Availability of each SVI edition, SDI vintages, ADI access method, and the definition of "standardized ADI."
6. Fields in SVI files that allow reconstruction of an SVI without the minority-status theme.
7. CDC WONDER programmatic access limits (API may support national queries only) and county-level data suppression rules; CMS Geographic Variation PUF contents and geography.
8. USALEEP geography, years, and any access changes.
9. Whether the full text and effect sizes of the Medical Care comparison (PMID 41433210) are obtainable through open channels; if yes, extract the reported differences between indices and report whether the margin in 10.4 is consistent with them.
10. Package maintenance status for EFA implementations.
11. Every cell code in Appendix B, by label (Section 5.3), especially the B08303 travel-time bins and the SNAP table assignments.
12. Whether an SVI edition (or SDI/ADI) built on ACS 2020–2024 exists, and whether 2020–2024 outcome data are final or provisional.
13. Census guidance on the effect of 2020 data-collection disruption on the 2020–2024 5-year estimates.
14. Currency, vintage, and access for any optional non-ACS source (EPA Smart Location Database, BTS National Transit Map/GTFS, USDA Food Access Research Atlas, SNAP Retailer Locator).

---

## 15. Deliverables checklist

- [ ] Package with CLI, tests, pinned environment
- [ ] `reports/A_data_inventory.md` (Checkpoint A)
- [ ] `reports/B_construction.md` (Checkpoint B)
- [ ] `config/analysis_plan.yaml`, `docs/analysis_plan.md`, git tag `analysis-plan-v1` (Checkpoint C)
- [ ] `docs/data_manifest.md` with provenance and unfetchable items
- [ ] Simulation study report for the non-inferiority procedure
- [ ] `reports/D_validation.md` (Checkpoint D) including deviations from the frozen plan
- [ ] Individual-level validation module with synthetic tests and a README for the owner
- [ ] Release package: refresh command, tract-level exports with uncertainty, data dictionary, methods document
- [ ] Limitations section covering at least: reflective-vs-formative uncertainty about the construct; exclusion of race/ethnicity; food-access and nested-variable weaknesses; the provisional "Social Support" label; urban/rural scores not guaranteed to share a common metric; ecological (not individual-level) public validation; unknown effect sizes behind the margin; ACS sampling error and non-random tract exclusions; ACS overlapping 5-year windows (consecutive releases share four of five years, so adjacent-vintage stability is not independent replication); inclusion of 2020 pandemic-affected data in the 2020–2024 window; the lack of a standard definition of "robust public transit" and the sensitivity of strata to the chosen threshold; potential non-comparability across vintages when weights are refit; PLACES circularity.
- [ ] `docs/open_questions.md` listing every unresolved decision for the owner

---

## Appendix A: Quick reference formulas

- SE = MOE / 1.645 (90% MOE to standard error).
- Sum: SE_sum = sqrt(Σ SE_i²).
- Proportion (numerator subset of denominator): SE_p = (1/Y) · sqrt(SE_X² − p² SE_Y²); if radicand < 0 use SE_p = (1/Y) · sqrt(SE_X² + p² SE_Y²).
- Reliability = 1 − mean(SE²) / var(score).
- Tucker congruence between loading vectors a and b: φ = Σ(a_i b_i) / sqrt(Σ a_i² · Σ b_i²).
- Non-inferiority: claim if LB(one-sided 97.5% CI of Δ) > −δ.


---

## Appendix B: Variable registry (draft; load into `config/variables.yaml`)

**Status codes:** `C` = reasonably confident of the cell codes (still subject to label assertion); `V` = drafted from recall, verify by label before use; `O` = owner must supply or confirm the definition (the earlier notes did not specify cells or a denominator). **These codes are not authoritative; Section 5.3's label assertion is.** Orientation `+` means higher raw value = more deprived; `inv` means invert after standardization. "Cells" refer to the `E` (estimate) variable; the matching `M` (margin of error) variable is fetched for every cell.

### Income/Employment

| ID | Description | Numerator | Denominator | Orient. | Expected label keywords | Status |
|---|---|---|---|---|---|---|
| `INC_UNEMP` | Unemployment rate | `B23025_005E` | `B23025_003E` | + | "Unemployed"; "Civilian labor force" | C |
| `INC_MEDHHI_INV` | Median household income | `B19013_001E` | n/a (median) | inv | "Median household income" | C |
| `INC_POV` | Poverty rate | `B17001_002E` | `B17001_001E` | + | "Income in the past 12 months below poverty level" | C |
| `INC_LTHS` | Adults 25+ with less than a high school diploma | sum `B15003_002E` through `B15003_016E` | `B15003_001E` | + | "No schooling completed" (first cell); "12th grade, no diploma" (last cell) | V |
| `INC_UNINS` | Uninsured rate | B27001 "no health insurance coverage" cells: male `_005, _008, _011, _014, _017, _020, _023, _026, _029`; female `_033, _036, _039, _042, _045, _048, _051, _054, _057` | `B27001_001E` | + | each numerator label contains "No health insurance coverage" | V |
| `INC_PUBASST` | Households with public assistance income | `B19057_002E` | `B19057_001E` | + | "With public assistance income" | V |
| `INC_GINI` | Gini index of income inequality | `B19083_001E` | n/a | + | "Gini Index" | C |

### Housing

| ID | Description | Numerator | Denominator | Orient. | Expected label keywords | Status |
|---|---|---|---|---|---|---|
| `HOU_PLUMB` | Lacking complete plumbing facilities | `B25047_003E` | `B25047_001E` | + | "Lacking complete plumbing facilities" | V |
| `HOU_KITCH` | Lacking complete kitchen facilities | `B25051_003E` | `B25051_001E` | + | "Lacking complete kitchen facilities" | V |
| `HOU_MOBILE` | Mobile homes | `B25024_010E` | `B25024_001E` | + | "Mobile home" | C |
| `HOU_CROWD` | Overcrowding (more than 1.00 occupants per room), owner + renter | owner `B25014_005E` + `_006E` + `_007E`; renter `B25014_011E` + `_012E` + `_013E` | `B25014_001E` | + | "1.01 to 1.50"; "1.51 to 2.00"; "2.01 or more" under each tenure | V |
| `HOU_RENT50` | Severe rent burden (50% or more of income) | `B25070_010E` | `B25070_001E` − `B25070_011E` | + | "50.0 percent or more"; "Not computed" | V |
| `HOU_OWN50` | Severe owner cost burden (50% or more), with and without mortgage | B25091 cells labeled "50.0 percent or more" (with mortgage and without mortgage) | B25091 total minus the "Not computed" cells | + | "50.0 percent or more"; "Not computed" | V (resolve all cells by label) |
| `HOU_PRE1980` | Housing units built 1979 or earlier | B25034 cells labeled "Built 1970 to 1979" and all earlier bins | `B25034_001E` | + | "Built 1970 to 1979"; "Built 1939 or earlier" | V (cell positions differ across vintages; resolve by label) |
| `HOU_VACANT` | Vacant housing units | `B25002_003E` | `B25002_001E` | + | "Vacant" | C |

### Transportation

| ID | Description | Numerator | Denominator | Orient. | Expected label keywords | Status |
|---|---|---|---|---|---|---|
| `TRN_LONG45` | Commute 45–59 minutes | `B08303_011E` (earlier design: `_013E`; CONFLICT, see 5.3) | `B08303_001E` (assert equals `B08301_001E` − `B08301_021E` within tolerance) | + | "45 to 59 minutes" | V |
| `TRN_LONG60` | Commute 60 or more minutes | `B08303_012E` + `B08303_013E` (earlier design: `_014E` + `_015E`; CONFLICT) | `B08303_001E` | + | "60 to 89 minutes"; "90 or more minutes" | V |
| `TRN_NOVEH` | Households with no vehicle available | `B08201_002E` | `B08201_001E` | + (meaning differs by stratum; see 2.1.1) | "No vehicle available" | C |
| `TRN_TRANSIT` | Workers commuting by public transit | `B08301_010E` | `B08301_001E` | context | "Public transportation (excluding taxicab)" | C |
| `TRN_MEANTT` | Mean travel time to work (minutes) | `B08013_001E` (aggregate minutes) | `B08301_001E` − `B08301_021E` | + | "Aggregate travel time to work" | V |
| `TRN_ZV_ALT` | Share of workers in zero-vehicle households commuting by transit, walking, bicycle, or working from home | table B08141 cells for zero-vehicle households by means of transportation | all workers in zero-vehicle households | context | "No vehicle available" with means labels | V (verify the table layout) |
| `TRN_VEH_PER_WORKER` | Households with fewer vehicles than workers | table B08203 cells (define by label) | total households with workers | + | label-based definition | V |

### Social Support (exploratory)

| ID | Description | Numerator | Denominator | Orient. | Expected label keywords | Status |
|---|---|---|---|---|---|---|
| `SUP_LIVALONE` | Householders living alone | `B11001_008E` | `B11001_001E` | + | "Householder living alone" | C |
| `SUP_SINGLEPAR` | Single-parent families | table B11003: cells for male and female householder, no spouse present, with own children under 18 | **OWNER TO SPECIFY:** all families, or families with own children under 18 | + | "no spouse present"; "own children" | O |
| `SUP_DISAB` | Persons with a disability | table C18108: **owner to supply the cell list** | civilian noninstitutionalized population (confirm) | + | "With a disability" or equivalent | O |
| `SUP_LEP` | Limited English proficiency | table B16004: **owner to supply**; persons 5+ who speak English less than "very well", across age and language groups | persons 5+ (`B16004_001E`) | + | "Speak English less than" | O |
| `SUP_ELDALONE` | Elderly living alone | per the earlier design `B11010_003E` + `B11010_008E` (confirm by label that these are 65+ householders living alone, male and female) | population 65+ from B01001: male `_020E`–`_025E`, female `_044E`–`_049E` | + | "Living alone"; "65 years and over" | O (numerator), V (denominator) |

### Food Access (exploratory)

| ID | Description | Numerator | Denominator | Orient. | Expected label keywords | Status |
|---|---|---|---|---|---|---|
| `FOOD_SNAP` | Households receiving SNAP | `B22003_002E` | `B22003_001E` | + | "received Food Stamps/SNAP" | V |
| `FOOD_SNAP_POVSHARE` | Households in poverty that receive SNAP | `B22003_003E` | `B22003_003E` + `B22003_006E` | context | "received"; "below poverty level" | V |
| `FOOD_SNAP_GAP` | Households in poverty not receiving SNAP | `B22003_006E` | `B22003_003E` + `B22003_006E` | context | "did not receive"; "below poverty level" | V |
| `FOOD_SNAP_NET_POV` | SNAP receipt net of poverty | residual of `FOOD_SNAP` regressed on `INC_POV` | n/a | + | derived | V |


## Appendix B addendum (Phase 3b): housing cost and condition variables

Added 2026-12-11 under `docs/addenda/sdoh_phase3b_addendum.md`. Cell sets are resolved by label and checked by the label
assertion (Section 5.3) for ACS 5-year 2024; all of them passed. Cell lists and label strings are in `config/variables.yaml`
(role `phase3b`, domain `housing`); this table is a summary. None of these variables enters the primary specification until the
owner decides at Checkpoint B2 (see `reports/B2_housing_composite.md`). Notes: `HOU_SVI_HBURD` uses the `B25106` cells that
build the CDC SVI 2022 housing-cost-burden measure (the SVI documents the subject table S2503; the same cells, reproduced to
the person in ACS 2022; see `reports/B2_tables/svi_reproduction_2022.csv`). The `B25074` and `B25095` percent breakpoints are
identical, so no cell straddles 30 percent. Coded median cells (`B25071`, `B25092`) get imputed SEs under the OQ-NULLSE rule.

| ID | Description | Numerator | Denominator | Orient. | Expected label keywords | Status |
|---|---|---|---|---|---|---|
| `HOU_RENT30P` | Renter households paying 30% or more of income on rent | `B25070_007E` + `B25070_008E` + `B25070_009E` + `B25070_010E` | `B25070_001E` minus (`B25070_011E`) | + | by cell | V |
| `HOU_OWN50_MORT` | Owner households with a mortgage paying 50% or more of income on owner costs | `B25091_011E` | `B25091_002E` minus (`B25091_012E`) | + | Housing units with a mortgage; 50.0 percent or more | V |
| `HOU_OWN30P_MORT` | Owner households with a mortgage paying 30% or more of income on owner costs | `B25091_008E` + `B25091_009E` + `B25091_010E` + `B25091_011E` | `B25091_002E` minus (`B25091_012E`) | + | Housing units with a mortgage | V |
| `HOU_OWN50_NOMORT` | Owner households without a mortgage paying 50% or more of income on owner costs | `B25091_022E` | `B25091_013E` minus (`B25091_023E`) | + | Housing units without a mortgage; 50.0 percent or more | V |
| `HOU_OWN30P_NOMORT` | Owner households without a mortgage paying 30% or more of income on owner costs | `B25091_019E` + `B25091_020E` + `B25091_021E` + `B25091_022E` | `B25091_013E` minus (`B25091_023E`) | + | Housing units without a mortgage | V |
| `HOU_RENT_MEDBURDEN` | Median gross rent as a percentage of household income (Phase 3b; published MOE) | `B25071_001E` | n/a | + | Median gross rent as a percentage of household income | V |
| `HOU_OWN_MEDBURDEN_MORT` | Median selected monthly owner costs as a percentage of household income, with a mortgage (Phase 3b; published MOE) | `B25092_002E` | n/a | + | Median selected monthly owner costs as a percentage of household income; with a mortgage | V |
| `HOU_OWN_MEDBURDEN_NOMORT` | Median selected monthly owner costs as a percentage of household income, without a mortgage (Phase 3b; published MOE) | `B25092_003E` | n/a | + | Median selected monthly owner costs as a percentage of household income; without a mortgage | V |
| `HOU_RENT30P_INC_LT35` | Renter households with income under $35,000 paying 30% or more of income on housing costs (Phase 3b; disjoint group) | `B25074_006E` + `B25074_007E` + `B25074_008E` + `B25074_009E` + `B25074_015E` + `B25074_016E` + `B25074_017E` + `B25074_018E` + `B25074_024E` + `B25074_025E` + `B25074_026E` + `B25074_027E` | `B25074_002E` + `B25074_011E` + `B25074_020E` minus (`B25074_010E` + `B25074_019E` + `B25074_028E`) | + | by cell | V |
| `HOU_RENT30P_INC_35_74` | Renter households with income $35,000 to $74,999 paying 30% or more of income on housing costs (Phase 3b; disjoint group) | `B25074_033E` + `B25074_034E` + `B25074_035E` + `B25074_036E` + `B25074_042E` + `B25074_043E` + `B25074_044E` + `B25074_045E` | `B25074_029E` + `B25074_038E` minus (`B25074_037E` + `B25074_046E`) | + | by cell | V |
| `HOU_OWN30P_INC_LT35` | Owner households with income under $35,000 paying 30% or more of income on housing costs (Phase 3b; disjoint group) | `B25095_006E` + `B25095_007E` + `B25095_008E` + `B25095_009E` + `B25095_015E` + `B25095_016E` + `B25095_017E` + `B25095_018E` + `B25095_024E` + `B25095_025E` + `B25095_026E` + `B25095_027E` | `B25095_002E` + `B25095_011E` + `B25095_020E` minus (`B25095_010E` + `B25095_019E` + `B25095_028E`) | + | by cell | V |
| `HOU_OWN30P_INC_35_74` | Owner households with income $35,000 to $74,999 paying 30% or more of income on housing costs (Phase 3b; disjoint group) | `B25095_033E` + `B25095_034E` + `B25095_035E` + `B25095_036E` + `B25095_042E` + `B25095_043E` + `B25095_044E` + `B25095_045E` | `B25095_029E` + `B25095_038E` minus (`B25095_037E` + `B25095_046E`) | + | by cell | V |
| `HOU_SVI_HBURD` | SVI 2022 housing cost burden: occupied units with income under $75,000 and housing costs 30%+ of income, owner plus renter, over all occupied units (Phase 3b; SVI E_HBURD/S2503_C01_001E, built from the equivalent B25106 detail cells) | `B25106_006E` + `B25106_010E` + `B25106_014E` + `B25106_018E` + `B25106_028E` + `B25106_032E` + `B25106_036E` + `B25106_040E` | `B25106_001E` | + | 30 percent or more | V |
| `HOU_HBURD75_DETAIL` | Detail-table replicate of HOU_SVI_HBURD: sum of the four income-limited group numerators (B25074 renters + B25095 owners, income under $75,000, 30%+) over all occupied units | `B25074_006E` + `B25074_007E` + `B25074_008E` + `B25074_009E` + `B25074_015E` + `B25074_016E` + `B25074_017E` + `B25074_018E` + `B25074_024E` + `B25074_025E` + `B25074_026E` + `B25074_027E` + `B25074_033E` + `B25074_034E` + `B25074_035E` + `B25074_036E` + `B25074_042E` + `B25074_043E` + `B25074_044E` + `B25074_045E` + `B25095_006E` + `B25095_007E` + `B25095_008E` + `B25095_009E` + `B25095_015E` + `B25095_016E` + `B25095_017E` + `B25095_018E` + `B25095_024E` + `B25095_025E` + `B25095_026E` + `B25095_027E` + `B25095_033E` + `B25095_034E` + `B25095_035E` + `B25095_036E` + `B25095_042E` + `B25095_043E` + `B25095_044E` + `B25095_045E` | `B25003_001E` | + | by cell | V |
| `HOU_SVI_HBURD_COND` | Burden prevalence among households with income under $75,000 (conditional version of HOU_SVI_HBURD; excludes Not computed) | `B25074_006E` + `B25074_007E` + `B25074_008E` + `B25074_009E` + `B25074_015E` + `B25074_016E` + `B25074_017E` + `B25074_018E` + `B25074_024E` + `B25074_025E` + `B25074_026E` + `B25074_027E` + `B25074_033E` + `B25074_034E` + `B25074_035E` + `B25074_036E` + `B25074_042E` + `B25074_043E` + `B25074_044E` + `B25074_045E` + `B25095_006E` + `B25095_007E` + `B25095_008E` + `B25095_009E` + `B25095_015E` + `B25095_016E` + `B25095_017E` + `B25095_018E` + `B25095_024E` + `B25095_025E` + `B25095_026E` + `B25095_027E` + `B25095_033E` + `B25095_034E` + `B25095_035E` + `B25095_036E` + `B25095_042E` + `B25095_043E` + `B25095_044E` + `B25095_045E` | `B25074_002E` + `B25074_011E` + `B25074_020E` + `B25074_029E` + `B25074_038E` + `B25095_002E` + `B25095_011E` + `B25095_020E` + `B25095_029E` + `B25095_038E` minus (`B25074_010E` + `B25074_019E` + `B25074_028E` + `B25074_037E` + `B25074_046E` + `B25095_010E` + `B25095_019E` + `B25095_028E` + `B25095_037E` + `B25095_046E`) | + | by cell | V |
| `HOU_MUNIT10` | Housing units in structures with 10 or more units (SVI E_MUNIT = DP04_0012E+DP04_0013E) | `B25024_007E` + `B25024_008E` + `B25024_009E` | `B25024_001E` | + | by cell | V |
| `HOU_NOPHONE` | Occupied units with no telephone service available (leaf cells, all tenure and age of householder) | `B25043_008E` + `B25043_009E` + `B25043_010E` + `B25043_017E` + `B25043_018E` + `B25043_019E` | `B25043_001E` | + | No telephone service available; Householder | V |
| `HOU_NOHEAT` | Occupied units using no heating fuel | `B25040_010E` | `B25040_001E` | + | No fuel used | V |
| `HOU_FACIL_SUM` | Share of units lacking complete plumbing or kitchen facilities, upper bound = min(1, HOU_PLUMB + HOU_KITCH) (double-counts units lacking both) | `HOU_PLUMB` + `HOU_KITCH` (capped at 1) | n/a (derived) | + | derived | V |
| `HOU_FACIL_MAX` | Same concept, lower bound = max(HOU_PLUMB, HOU_KITCH); sensitivity only | `HOU_PLUMB` max with `HOU_KITCH` | n/a (derived) | + | derived | V |
