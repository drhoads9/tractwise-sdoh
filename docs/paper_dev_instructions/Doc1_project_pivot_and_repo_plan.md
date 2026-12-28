# Doc 1 — Project pivot, paper avenues (A–G), and repo triage

Audience: the coding agent working in `tractwise-sdoh`. Written 2026-12-16 from the planning conversation with the owner (David) and a read-only look at the repo.
Companion document: `Doc2_Paper_AD_project_brief.md` (the only paper brief that exists so far; the B/C brief will follow).

**Read this first:** do not delete, move or rewrite anything in this document's "Repo triage" section until the owner has approved it in writing (section 5, step 0). Do not start any paper other than A (and only the A phases in Doc 2).

---

## 1. Where the project started and what changed

**Original goal.** Build a new, open, refreshable census-tract SDOH index (SVI-like; domains income/employment, housing, transportation, optional social-support and food-access) from ACS 5-year data, with ACS sampling uncertainty carried into scores, validated for non-inferiority against SVI / SDI / ADI (and later outcomes). Output: a methods paper plus an open toolkit.

**What the work found (Phases 1–3b, reports in `reports/`).**
- Only Income/Employment behaves as a coherent reflective single-factor domain (PCA ≈ equal-weight; Spearman 0.998).
- Housing and Transportation do not. Of 14 housing variants tested in Phase 3b, only `C3_lowincome` (rank run) passed, marginally (smallest loading 0.4008 against a 0.40 threshold, one pass among 28 tests), and it was negatively correlated with income deprivation (Spearman −0.37) and ADI (−0.71) and excluded 14.4% of tracts.
- A formative `housing_conditions` domain (Addendum 2) was drafted as the override. The composite correlates only ≈0.7 with SVI/SDI/poverty alone.

**The reframing (owner decision, 2026-12-16).** Quote: the paper(s) no longer need to be "based on a new resource index"; the owner is skeptical that asking researchers to move to yet another index helps, given what exists (ADI, SVI, SDI, ReADI, CDI, Yost, NDI, plus R packages `ndi`, `sociome`, `deprivateR`). The contributions should be **research on existing indices**, methods-forward, with policy use (e.g., ADI cutoffs in Medicare payment models) as the **motivating application**, not the claim.

**Consequences.**
1. Building a new index is **retired**. Do not continue Phase 3c–7 of the original spec (`sdoh_index_agent_spec.md`), the Phase 3b addendum, or Addendum 2's Paper 1/Paper 2 definitions. They are superseded.
2. The existing uncertainty layer (Phase 2) is now the **core asset**: it already propagates ACS error through scores, validates approximation SEs against replicate tables, and runs a Monte Carlo engine. Paper A reuses and extends it.
3. The construction/structure findings are not wasted: they feed papers B, C and E (section 3).

## 2. Paper avenues (designations are fixed; keep using these letters)

| # | Avenue | Novelty (owner's table, from my earlier read) | Publishable? | Impact | Main risk |
|---|---|---|---|---|---|
| A | Threshold misclassification: how often ACS sampling error pushes areas across the cutoffs that existing indices are used with | Moderate-high | Likely at soundness-reviewed venues; possible at health-policy journals | Moderate-high | Competing groups; data availability |
| B | Construction multiverse: how much defensible choices (variables, standardization, weighting, geography, vintage) change tract classifications and associations | Moderate | Likely | Moderate | "So what?" reviewers |
| C | Index anatomy: what each existing index effectively weights, and whether composites add anything beyond poverty | Moderate | Very likely | Low-moderate | Partly covered by the ADI debate |
| D | Measurement-error-aware analyses of index–outcome associations | Low-moderate | Moderate | Moderate | Prior ACS error-correction work |
| E | Structural invariance across urban and rural tracts, including the housing and transportation findings | Moderate | Moderate | Moderate | Needs outcomes to carry weight |
| F | Temporal stability across overlapping ACS releases | Unknown (not searched) | Moderate | Low-moderate | May be thin alone |
| G | Uncertainty tooling for existing indices (SVI, ADI, SDI outputs with intervals) | Low (as research) | Moderate (software venues) | Depends on adoption | R-dominated user base |

**G is not a goal** (owner, 2026-12-16): no public software release is wanted; focus is the research.

The novelty column is a judgement from a limited, non-systematic literature scan; it is not a finding.

**Agreed grouping and framing.**
- **A+D → one project, "A/D" (Doc 2).** A (outcome-free, ADI-centered) is the committed paper. D (attenuation / measurement-error effects in downstream analyses) is an optional follow-up that needs outcome data the owner does not currently plan to use.
- **B+C → one project, "B/C" (brief to follow).** "What is inside the indices": effective weights, construction multiverse, structural findings. Viable, not started. Do not begin it; wait for its brief.
- **E, F** are satellites that can become sections of B/C or stand-alone later. **G** is not pursued.
- **Framing:** hybrid, methods-forward, policy-motivated. A paper should have a result statable in one sentence.

## 3. Owner decisions on record (all binding unless the owner changes them)

- Public data only; synthetic validation acceptable; ACS 2020–2024 is the production vintage (tracts on 2020 boundaries for tract work; 2020 block groups for ADI); every stage keeps `--acs-year` (no hard-coded 2024; the owner expects to refresh with ACS 2021–2025).
- No outcome-fitted index construction. Analysis-plan freeze (git tag with plan hash) before any outcome data are touched.
- Non-inferiority, not superiority, was the old validation framing (retired with the index, but keep the margin-as-a-rule idea if D is ever done).
- For Paper A (answered 2026-12-16): (1) reconstruction of the ADI is accepted as the object of study, gated on agreement with Neighborhood Atlas v4.0.1 ranks at the cutoffs; (2) analyze two vintages (2015–2019, the one CMS used, unshrunk; and 2020–2024, v4); (3) ADI primary, tract-level SVI/SDI as secondary comparators; (4) ACS population 65+ is the stand-in for Medicare beneficiaries, stated as a limitation; (5) employer/conflict review is a non-issue (the owner is not doing this as an employee of a health insurer); (6) reconstruction-fidelity bar is the default in Doc 2 section 4.
- Answers of 2026-12-16: mixed uncertainty design (replicate-based for inputs with replicates, published-MOE-based for medians) is acceptable; a reconstruction-only analysis of the 2015–2019 vintage is acceptable if no official file exists; no software release (G not a goal); the package keeps the name `tractwise`.
- We reconstruct the Atlas ADI ourselves. ReADI is a different index (own factor model, no v4 shrinkage, no open license) and is not the method.
- ADI data from the Neighborhood Atlas must never be committed or redistributed (`data/` is gitignored; keep it so).

## 4. What exists in the repo and what to do with it

Classification is from file names, sizes, `README.md`, `docs/design_notes.md` and `docs/data_manifest.md`, plus reading `construct/adi.py`, `uncertainty/vre.py` and `scripts/pilot_vre_delaware.py`. **I did not read most modules.** Before touching a file, the agent must grep its imports/usages and run `pytest`. Where I say "remove", the final call is the owner's.

### 4a. KEEP and EXTEND — core assets for Paper A
| Path | Why / extension needed |
|---|---|
| `src/tractwise/acs/` (`fetch.py`, `metadata.py`, `sentinel.py`) | Label-asserted ACS pulls, hashed cache, Census sentinel semantics. Extend `fetch` to block-group geography (state-wise `block group:*`; `adi.py` already does this for population). |
| `src/tractwise/registry.py`, `config/variables.yaml` | The registry-by-label approach is the right pattern. Add a **separate ADI registry** (the 17 ADI inputs, by cell and label). Keep the tract SDOH registry only if SVI/SDI comparators need it. |
| `src/tractwise/uncertainty/` (`formulas.py`, `vre.py`, `nullse.py`, `variables.py`, `stage.py`, `outputs.py`, `montecarlo.py`, `reference_scorer.py`) | Approximation SEs (reproduces Census worked examples), exact replicate SEs (successive-difference, 4/80 Σ), coded-median SE imputation, and a draw-organized, seeded, chunk-independent Monte Carlo engine with streaming quintile/top-decile reducers. Extend: block-group geography; multi-table statistics (VRE currently handles single-table proportions only); an ADI scorer in place of `reference_scorer`; cutoff-crossing reducers (section 6 of Doc 2). |
| `src/tractwise/construct/adi.py` | Loads the owner-downloaded ADI block-group file (keep `load_adi_blockgroups`, `fetch_bg_population`). The tract-aggregation function (`load_adi_tracts`) is for SVI/SDI convergent checks only; the Atlas says tract use is not valid, so never use it for Paper A. |
| `src/tractwise/benchmarks.py`, `data/raw/benchmarks/` (SVI 2022, SDI 2022, ADI v4.0.1 block group + ReadMe) | Comparators. **The official ADI v4.0.1 block-group file is already on disk** (`data/raw/benchmarks/adi/US_2024_block_group_adi_v_4_0_1.csv`, suppression codes GQ/PH/GQ-PH/QDI). |
| `provenance.py`, `paths.py`, `flags.py`, `geo/` (`ct.py`, `ruca.py`, `regions.py`) | Provenance manifest, paths, Connecticut key handling, RUCA/regions (needed for urban/rural stratification of misclassification). RUCA is tract-level; map block groups to their tracts. |
| `src/tractwise/cli.py`, `pyproject.toml`, `requirements.txt`, `LICENSE`, `NOTICE`, `.gitignore`, `.env.example` | Keep; prune CLI commands (4b/5). |
| `tests/` for the above: `test_uncertainty_formulas.py`, `test_uncertainty_variables.py`, `test_vre.py`, `test_montecarlo.py`, `test_registry.py`, `test_sentinel.py`, `test_ct.py` | Keep; extend for block groups. |
| `data/raw/acs/`, `data/raw/vre/national/` (tract replicate zips for 6 variables), `data/raw/docs/` (Census accuracy docs), `data/raw/ruca/`, `data/raw/meta/` | Keep (large; local only). Tract replicate zips remain useful for the tract-level validation already done. |
| `docs/data_manifest.md`, `docs/design_notes.md`, `docs/open_questions.md` | Keep and update; they are the decision log. |

### 4b. FREEZE — leave in place, do not maintain, needed for B/C/E later
| Path | Reason |
|---|---|
| `src/tractwise/construct/` except `adi.py`: `factor.py` (own ML EFA, Heywood flagging), `domain.py`, `composite.py`, `stability.py`, `replication.py`, `convergent.py`, `svi_check.py` (SVI reproduction), `scorer.py`, `methods.py`, `changers.py`, `transport.py`, `housing3b*.py`, `run_*.py`, `gate.py`, `figures.py`, `report_b.py`, `report_b2.py`, `data.py` | The methods (importance shares, PCA vs equal-weight, Tucker congruence, stratified structure, vintage stability) are reusable for B, C, E and F. The *index* they build is retired. Tag the repo (section 5) and leave these untouched until the B/C brief arrives. |
| `config/experiments.yaml`, `config/housing_3b.yaml`, `config/housing_3b_decisions.yaml` | Experiment definitions for the frozen code. |
| `tests/test_construct.py`, `test_factor.py`, `test_housing3b.py`, `test_derive.py` | Tests for frozen code; keep passing or mark with a clear skip reason. |
| `src/tractwise/derive.py`, `exclusions.py`, `inventory.py` | Tract SDOH variable derivation, eligibility rules, Report A generator. Needed if B/C re-runs on tract variables; not needed for A. |
| `reports/A_data_inventory.md`, `reports/B_construction.md`, `reports/B2_housing_composite.md` and their `*_figures/`, `*_tables/` | The evidence for B/C/E. Keep intact. |
| `data/interim/`, `data/processed/` | Derived products of the frozen pipeline; keep (regenerable but slow). |

### 4c. REMOVE or ARCHIVE — superseded, once the owner approves
| Path | Action | Why |
|---|---|---|
| `sdoh_index_agent_spec.md`, `docs/addenda/sdoh_phase3b_addendum.md` | Move to `docs/archive/` | Superseded by Docs 1 and 2; keep for history. |
| `src/tractwise/legacy.py`, `config/legacy_definitions.yaml`, `tests/test_legacy_fetch.py` | Remove | Existed only for the Report A diff against the pre-rewrite package. |
| `scripts/pilot_vre_delaware.py` | Remove | Superseded by `uncertainty/vre.py` and `tractwise validate-vre`. |
| `src/sdoh_tract.egg-info/` (stale name), `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.DS_Store` | Remove; add to `.gitignore` if they are not already | Build/cache debris. `tractwise.egg-info` is the live one. |
| `README.md` lines 58–61 | Fix | Duplicate `housing3b-*` command lines. Rewrite the status paragraph and layout table for the new scope. |
| `data/interim/backup_pre3b/` (≈50 MB) | Ask the owner | Pre-Phase-3b backup; likely deletable. |
| CLI commands `construct-*`, `housing3b-*`, `fetch-replication` | Hide behind a `legacy`/`index-construction` subcommand group rather than deleting | Frozen code stays reachable. |
| The name `tractwise` | Keep | Owner decision 2026-12-16: no rename. |

## 5. Order of operations for the agent

0. **Stop for approval.** Send the owner this triage (a table of keep/freeze/archive/remove with the grep evidence) and wait.
1. `git tag pre-pivot-index-construction` on the current commit (also record `git status`; the working tree has uncommitted-looking recent files, so commit or stash intentionally and tell the owner).
2. Archive/remove only the items in 4c that the owner approved. Run `pytest`; fix imports.
3. Update `README.md` (status, scope, commands) and `docs/design_notes.md` (add a "Pivot 2026-12-16" section: what was retired, what was kept, why).
4. Begin Doc 2 phase A0. Nothing in `construct/` should be imported by new Paper A code.

## 6. Findings worth preserving for B/C/E (copy numbers from the reports, not from here)

From `reports/B_construction.md` and `B2_housing_composite.md`: income domain coherence; housing and transportation incoherence; the housing-variant gate results; importance shares for the three-domain composite (nominal ≈ 0.378/0.370/0.252; importance-fitted weights 0.294/0.306/0.400 changed 11.5% of tract quintiles, weighted kappa 0.928); Monte Carlo composite reliability 0.912 (nominal) vs 0.907 (importance-fitted); "quintile stable in all 500 draws" only 29.7% (this metric is too strict; see Doc 2 for better ones); composite correlates ≈0.7 with SVI/SDI/poverty alone; approximation-vs-replicate SE ratios (`HOU_CROWD` overstated ×1.23 median, ×2.85 for numerators of 1–10). Open items carried forward: the Transportation redefinition (owner to specify), gate rule for future domains, ReADI as optional comparator.

## 7. Open items for the owner (none block Doc 2 phase A0)

1. Deletion of `data/interim/backup_pre3b/` (≈50 MB).
2. Approval of the triage in section 4 before any file is moved or removed.

---

## Addendum (2026-12-28): changes since this document was written

- **CDI added.** The CMS Community Deprivation Index is now a second primary index in Paper A (Doc 2, revision 2) and a primary index in Paper B/C (Doc 3). Anywhere this document describes Paper A as ADI-only, read "ADI and CDI". The CDI sits behind a feasibility gate (Doc 2, A0.4) and is labelled "specification-faithful, unvalidated".
- **Policy framing reframed.** The ADI was the Medicare payment-model index through performance year 2024; the CDI is the payment-model index from 2025. Wording: "in the payment models I could confirm".
- **Paper B/C brief exists** (Doc 3). Scope: outcome-free; two index families (block-group: ADI, standardized ADI, CDI; tract: SVI, SDI, optionally NDI and Yost).
- Nothing in the repo triage or order of operations above changed. Repo read access for the audit is requested only after the owner confirms the documents are saved.
