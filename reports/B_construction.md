# Checkpoint B: construction experiments (Phase 3)

*Generated 2026-12-11 by `tractwise construct-*` stages and `src/tractwise/construct/report_b.py`. No outcome data were downloaded, opened or used. Tables are in `reports/B_tables/`, figures in `reports/B_figures/`; per-cell detail (loadings, matrices, scores) is under `data/processed/phase3/` (local, gitignored). ACS 5-year 2020-2024, 84,401 tracts; composite-eligible tracts 82,911.*

## 0. Summary and what the owner needs to decide

**Headline.** Only the Income/Employment domain behaves like a reflective (factor-analytic) construct. Its three core variables form one factor (PC1 64%, parallel analysis retains 1, KMO 0.59, loadings stable across regions, urban/rural and vintages). Equal-weight and PCA give nearly the same ranking; one-factor EFA differs because it puts almost all weight on poverty (a boundary solution). The Housing and Transportation core sets do **not** form single factors, and the three-domain composite is only weakly coherent. Under the pre-stated criteria (spec 7.5) this points to **equal-weight formative indices** as the primary construction, with the factor-based versions as pre-registered secondary specifications. That is a more modest outcome than the project's framing of PCA/EFA-based domains, and the report says so plainly.

**Recommended primary specification** (not adopted until you approve it):

- Domains: Income/Employment (`INC_UNEMP`, `INC_MEDHHI_INV`, `INC_POV`), Housing (`HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_CROWD`; formative), Transportation (`TRN_LONG45`, `TRN_LONG60`, `TRN_NOVEH`; formative, unstratified).
- Each domain score = mean of national z-scores of the oriented variables (complete-case within domain), then re-standardized; composite = mean of the three domain z-scores. All weights and standardization constants are fixed after estimation.
- Monte Carlo (500 draws): composite reliability 0.91; but only 30% of tracts keep the same quintile in >= 80% of draws (same share for the PCA variant: 32%).

**Decisions needed (all recorded in `docs/open_questions.md`, "Phase 3 construction decisions"):**

1. `OQ-HOUSING-STRUCTURE`: formative housing domain (recommended) vs split vs plumbing/kitchen only.
2. `OQ-TRANSPORT-STRUCTURE`: unstratified formative transportation (recommended) vs S2 stratification vs split; the primary stratification definition must be chosen before Checkpoint C (it also resolves `OQ-RUCA-INTENT`, `OQ-TRANSIT-THRESHOLD`).
3. `OQ-STANDARDIZATION`: national z-scores (recommended) vs percentile ranks as the primary standardization.
4. `OQ-OPTIONAL-DOMAINS`: keep social support and food access out of the primary specification (recommended); candidate variables `INC_LTHS`/`INC_UNINS` pass the gate and enter as secondary specs.
5. `OQ-ADI-FILE` (done, file received) and `OQ-ADI-STD`: do you want a replicated *standardized* ADI as an additional benchmark, or only the published rank (Section 9)?

## 1. What was run

| Stage (CLI) | Content |
|---|---|
| `construct-domains` | 28 variable sets over five domains, each run on raw values and on national percentile ranks (OQ-ZEROINFLATE); PCA, one-factor ML EFA, principal-axis and Bartlett sensitivities, equal-weight z and rank; KMO, parallel analysis, loadings/communalities, VIF, two-factor oblimin/Schmid-Leiman (when identified), noise-disattenuated structure |
| `construct-transport` | Stratification options S1 (RUCA cutoffs 1-2, 1-3, 1-4, 1-6, 3-way), S2 (3/5/10%), S3 (descriptive), S4 (continuous, caps 5/10/20%), stratum handling (a)(b)(c), two variable sets |
| `construct-composite` | 10 composite configurations x 4 domain methods x 4 composite methods |
| `construct-stability` | Tucker congruence across regions and urban/rural (against the complement), structural replication vs ACS 2015-2019, refresh stability vs ACS 2018-2022 (overlapping) |
| `construct-gate` | Justification gate for optional domains and candidates |
| `construct-convergent` | Spearman correlations with SVI 2022 (overall, themes, ex-minority), SDI 2022, poverty alone; vintage-matched ACS 2018-2022 run and the 2020-2024 run |
| `construct-mc` | Monte Carlo reliability and classification stability for equal-weight and PCA specifications |

Implementation notes. EFA is implemented directly (`factor_analyzer` does not work with the pinned scikit-learn): maximum likelihood via Joreskog's concentrated likelihood (checked against scikit-learn `FactorAnalysis` on simulated data), uniqueness bounded below at 0.005; a variable at the bound is reported as a Heywood (boundary) case. **EFA extraction used: maximum likelihood; scores: regression (Thomson); no rotation.** Principal-axis extraction and Bartlett scores are reported as sensitivities. Fit sample = tracts complete on the variable set; standardization is national over that sample. With three indicators a one-factor model is exactly identified, so the loadings are functions of the three correlations alone and the fit cannot be tested. Exploratory two-factor fits need >= 5 indicators to be identified.

## 2. Domain coherence diagnostics (core variable sets)

| domain | k | n | PC1 share | KMO | parallel factors | min EFA loading | boundary (Heywood) | negative loading | mean error share | PC1 share after removing error |
|---|---|---|---|---|---|---|---|---|---|---|
| income_employment | 3 | 82913 | 0.64 | 0.59 | 1 | 0.45 | no | no | 0.24 | 0.74 |
| housing | 4 | 83359 | 0.46 | 0.51 | 2 | -0.00 | yes | yes | 0.25 | 0.53 |
| transportation | 3 | 83334 | 0.48 | 0.53 | 1 | 0.21 | no | no | 0.22 | 0.52 |
| social_support | 5 | 83081 | 0.42 | 0.59 | 2 | -0.15 | no | yes | 0.53 | 0.67 |
| food_access | 2 | 83359 | 0.86 |  |  |  |  |  | 0.32 | 1.00 |

("negative loading" for housing is `HOU_CROWD` at -0.001, i.e. zero; the flag is mechanical.)

![core correlations](B_figures/fig1_core_correlations.png)

![core loadings](B_figures/fig2_core_loadings.png)

- **income_employment**: PCA loadings UNEMP 0.68; MEDHHI_INV 0.82; POV 0.89; ML-EFA loadings UNEMP 0.45; MEDHHI_INV 0.64; POV 0.98.
- **housing**: PCA loadings PLUMB 0.93; KITCH 0.90; MOBILE 0.42; CROWD 0.04; ML-EFA loadings PLUMB 1.00; KITCH 0.77; MOBILE 0.24; CROWD -0.00.
- **transportation**: PCA loadings LONG45 0.74; LONG60 0.80; NOVEH 0.49; ML-EFA loadings LONG45 0.40; LONG60 0.85; NOVEH 0.21.
- **social_support**: PCA loadings LIVALONE 0.86; SINGLEPAR 0.50; DISAB 0.57; LEP -0.20; ELDALONE 0.85; ML-EFA loadings LIVALONE 0.87; SINGLEPAR 0.30; DISAB 0.36; LEP -0.15; ELDALONE 0.81.
- **food_access**: PCA loadings SNAP 0.93; SNAP_NET_POV 0.93; EFA skipped (k = 2 < 3, logged).

**Reading.**

- *Income/Employment* is coherent. EFA gives `INC_POV` a loading of ~1.0 (uniqueness at the bound), so the EFA score is close to poverty plus a little of the other two; PCA is balanced and nearly identical to equal weights (Spearman 0.998). `INC_UNEMP` has the largest sampling-error share (43% of its between-tract variance).
- *Housing* fails coherence: `HOU_CROWD` is uncorrelated with the other three (Pearson |r| <= 0.05) and the factor reduces to plumbing and kitchen facilities (r = 0.77 between them); `HOU_MOBILE` loads 0.24; parallel analysis retains 2 factors; PC1 explains 46%. The 2015-2019 and 2018-2022 vintages show the same structure (Section 8), so this is not noise: it is a property of the variables. The earlier finding that vacancy conflicts with overcrowding is confirmed (r = -0.07).
- *Transportation* fails coherence: loadings 0.40/0.85/0.21 and `TRN_NOVEH` is nearly independent of the commute variables (r 0.09-0.18). The set decomposes into vehicle access (`TRN_NOVEH`, `TRN_VEH_PER_WORKER`; r = 0.85, PC1 93%) and commute burden (`TRN_LONG45/60`, `TRN_MEANTT`).
- *Social support* (exploratory): `SUP_LEP` loads negatively (-0.15), `SUP_LIVALONE` and `SUP_ELDALONE` are close to one variable (r = 0.71); the domain is essentially an older-adults-living-alone factor. *Food access* has two indicators (r = 0.72), so no factor model applies.
- Pearson and Spearman agree on the structure; Spearman is markedly higher for poverty/income (0.77 vs 0.63) and lower for plumbing/kitchen (0.65 vs 0.77) (`OQ-ZEROINFLATE`). On percentile ranks (`|rank` rows in `domain_cells_summary.csv`) parallel analysis retains one housing factor, but `HOU_CROWD` still loads ~0.03, so the housing core remains incoherent; the transportation core on ranks has a negative `TRN_NOVEH` loading (-0.06).

## 3. Candidates, optional domains and the justification gate (spec 2.3)

| item | type | EFA loading | max abs r with core/other domains | VIF | min Tucker (regions, urban/rural) | gate |
|---|---|---|---|---|---|---|
| INC_LTHS | candidate | 0.58 | 0.49 | 1.39 | 1.00 | PASS |
| INC_UNINS | candidate | 0.44 | 0.40 | 1.22 | 0.99 | PASS |
| INC_PUBASST | candidate | 0.36 | 0.32 | 1.15 | 0.98 | FAIL: loading 0.36 < 0.4 |
| INC_GINI | candidate | 0.39 | 0.39 | 1.18 | 1.00 | FAIL: loading 0.39 < 0.4; cell has Heywood case or >1 parallel factor |
| HOU_RENT50 | candidate | 0.01 | 0.11 | 1.02 | 0.95 | FAIL: core domain not coherent; loading 0.01 < 0.4; cell has Heywood case or >1 parallel factor; Tucker 0.945 < 0.95 |
| HOU_OWN50 | candidate | -0.01 | 0.21 | 1.05 | 0.93 | FAIL: core domain not coherent; loading -0.01 < 0.4; cell has Heywood case or >1 parallel factor; Tucker 0.925 < 0.95 |
| HOU_PRE1980 | candidate | 0.12 | 0.22 | 1.11 | 0.93 | FAIL: core domain not coherent; loading 0.12 < 0.4; cell has Heywood case or >1 parallel factor; Tucker 0.930 < 0.95 |
| HOU_VACANT | candidate | 0.47 | 0.44 | 1.29 | 0.98 | FAIL: core domain not coherent; cell has Heywood case or >1 parallel factor |
| TRN_MEANTT | candidate | 1.00 | 0.82 | 4.94 | 0.91 | FAIL: core domain not coherent; cell has Heywood case or >1 parallel factor; Tucker 0.910 < 0.95 |
| TRN_VEH_PER_WORKER | candidate | 1.00 | 0.85 | 3.70 | 0.65 | FAIL: core domain not coherent; cell has Heywood case or >1 parallel factor; max abs r 0.850 >= 0.85; Tucker 0.654 < 0.95 |
| social_support | optional_domain | -0.15 | 0.67 | 2.21 | 0.97 | FAIL: core domain not coherent; loading -0.15 < 0.4 |
| food_access | optional_domain |  | 0.50 | 2.21 |  | FAIL: core domain not coherent; coherence not testable (fewer than 3 indicators, no factor model); stability not testable (fewer than 3 indicators) |

Criteria: rationale (registry description) + loading >= 0.4 and positive + no boundary solution or extra parallel factor + core domain itself coherent + |r| < 0.85 and VIF < 5 + Tucker >= 0.95 across regions and urban/rural. Only `INC_LTHS` and `INC_UNINS` pass. Adding either changes the income-domain quintile for ~25-28% of tracts relative to the core score (equal-weight), so they are not interchangeable with the core; they are pre-registered as secondary specifications, not folded into the primary one (spec 7.5 criterion 2: simpler construction wins ties).

**Income variants (`OQ-TOPCODE`).** Replacing `INC_MEDHHI_INV` by log income or income rank changes the income-domain score very little: Spearman with the core score 0.998 (log) and 0.994 (rank); 5% and 10% of tracts change quintile. Log income raises PC1 from 64% to 69%. The top-coding issue therefore does not drive the construction; the raw variable can stay primary with log/rank as sensitivities.

**Vehicles per worker (`OQ-VEHWORKER`).** Lower-bound and upper-bound versions agree closely (Spearman 0.89 at tract level; 14% of tracts change quintile in the transport score if one replaces the other). `TRN_VEH_PER_WORKER` is nearly redundant with `TRN_NOVEH` (r = 0.85) and fails the redundancy gate; recommend dropping it from the primary set.

**Zero-inflation (`OQ-ZEROINFLATE`).** Rank-based construction changes housing most: equal-weight rank vs equal-weight z Spearman 0.92 (housing), 0.94 (transport), 0.985 (income).

## 4. Housing split and transportation stratification

**Housing quality/cost split.** `quality_structure` (`HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_PRE1980`): loadings PLUMB 1.00; KITCH 0.78; MOBILE 0.24; PRE1980 0.12 (plumbing at the boundary; PRE1980 is negatively correlated with `HOU_MOBILE`); parallel analysis retains 2 factors. `cost_crowding` (`HOU_CROWD`, `HOU_RENT50`, `HOU_OWN50`): loadings CROWD 0.40; RENT50 0.27; OWN50 0.52, PC1 43%. Neither subdomain is a convincing factor; the split helps only in the sense of separating plumbing/kitchen from the rest. The cost/crowding EFA loadings are not stable across urban/rural (Tucker 0.79).

**Transportation strata.** Counts and agreement between definitions (share classified identically):

| definition | n_viable | n_dependent | n_nan | n_small_town |
|---|---|---|---|---|
| S1_ruca_1-3 | 67602 | 16479 | 320 | 0 |
| S1_ruca_1-2 | 66451 | 17630 | 320 | 0 |
| S1_ruca_1-4 | 72287 | 11794 | 320 | 0 |
| S1_ruca_1-6 | 75224 | 8857 | 320 | 0 |
| S1_ruca_3way_3_6 | 67602 | 8857 | 320 | 7622 |
| S2_transit_3pct | 18416 | 65043 | 942 | 0 |
| S2_transit_5pct | 13068 | 70391 | 942 | 0 |
| S2_transit_10pct | 7422 | 76037 | 942 | 0 |
| S3_zvalt_median | 32447 | 32418 | 19536 | 0 |

![transit threshold and strata agreement](B_figures/fig4_transit_threshold_and_strata_agreement.png)

- `TRN_TRANSIT` has no natural break: median 0.1%, 75th percentile 2.4%, 90th 8.8%, 99th 49.8%. Thresholds of 3%, 5% and 10% classify 22%, 15% and 9% of tracts as transit-viable. A mixture model was not fitted because the distribution is a spike near zero with a long continuous tail, so any mixture split would be an artifact of the component family; the threshold is therefore a judgment, not an estimate.
- RUCA urban (S1) and transit-viable (S2) disagree strongly: they classify the same stratum for only 28-41% of tracts. RUCA 1-3 is therefore a poor proxy for transit adequacy (`OQ-RUCA-INTENT`).
- S3 (`TRN_ZV_ALT`) is not classifiable for 19,536 tracts; run descriptively only (owner decision `OQ-S3`).

**Effect of stratification on the transportation score** (versus the unstratified score with the same method on `TRN_LONG45`, `TRN_LONG60`, `TRN_NOVEH`); equal-weight, variable set `core+candidates`, handling (b):

| definition | n | spearman | weighted_kappa | share_changed_quintile | share_changed_by_2plus |
|---|---|---|---|---|---|
| S1_ruca_1-3 | 83206 | 0.899 | 0.762 | 0.319 | 0.050 |
| S1_ruca_1-2 | 83207 | 0.892 | 0.752 | 0.328 | 0.054 |
| S1_ruca_1-4 | 83200 | 0.922 | 0.786 | 0.302 | 0.034 |
| S1_ruca_1-6 | 83199 | 0.933 | 0.800 | 0.288 | 0.026 |
| S1_ruca_3way_3_6 | 83206 | 0.899 | 0.762 | 0.319 | 0.049 |
| S2_transit_3pct | 83287 | 0.580 | 0.377 | 0.666 | 0.257 |
| S2_transit_5pct | 83291 | 0.554 | 0.357 | 0.668 | 0.282 |
| S2_transit_10pct | 83294 | 0.555 | 0.372 | 0.649 | 0.268 |
| S3_zvalt_median | 64836 | 0.761 | 0.591 | 0.477 | 0.140 |
| S4_cap_5pct | 83334 | 0.850 | 0.719 | 0.351 | 0.072 |
| S4_cap_10pct | 83334 | 0.888 | 0.770 | 0.300 | 0.048 |
| S4_cap_20pct | 83334 | 0.934 | 0.823 | 0.250 | 0.023 |

Full grid (all cutoffs, handlings (a)(b)(c), variable sets, methods): `transport_vs_unstratified.csv`. Across the grid, stratification changes the transportation quintile of 25%-82% of tracts; the three handlings differ from one another by a median of 0.021 Spearman points (up to 0.20, mostly where weights are estimated, i.e. PCA/EFA), so the handling choice matters less than whether to stratify and how. Handling (a) keeps between-stratum level differences; (b) and (c) remove them by construction, and scores from separate stratum solutions are not on a guaranteed common metric.

**Does the data support stratifying?** The stated reason is that `TRN_NOVEH` may mean different things where transit is adequate. Tested without outcomes: (i) within each stratum, `TRN_NOVEH` is associated with poverty to a similar degree (Spearman 0.41-0.52 in every stratum of S1 and S2), i.e. it behaves as a deprivation marker in both; (ii) the car-dependent stratum's own variable set is incoherent (`TRN_LONG60` loads -0.07 to -0.12 with `TRN_NOVEH`/`TRN_VEH_PER_WORKER`); (iii) in the transit-viable stratum `TRN_MEANTT` is a boundary case (redundant with the long-commute variables). This is evidence against, not proof against: only outcome data could show whether the *effects* differ.

| definition | stratum | n_complete | pc1_share | efa_loadings | spearman_TRN_NOVEH_vs_INC_POV | spearman_TRN_LONG45_vs_INC_POV |
|---|---|---|---|---|---|---|
| S1_ruca_1-3 | dependent | 16260 | 0.56 | TRN_NOVEH=0.71;TRN_VEH_PER_WORKER=0.92;TRN_LONG60=-0.09 | 0.42 | -0.03 |
| S1_ruca_1-3 | viable | 66946 | 0.58 | TRN_LONG45=0.62;TRN_LONG60=0.84;TRN_MEANTT=1.00;TRN_NOVEH=0.16 | 0.52 | -0.14 |
| S2_transit_5pct | dependent | 70285 | 0.54 | TRN_NOVEH=0.86;TRN_VEH_PER_WORKER=0.70;TRN_LONG60=-0.12 | 0.48 | -0.13 |
| S2_transit_5pct | viable | 13006 | 0.57 | TRN_LONG45=0.55;TRN_LONG60=0.88;TRN_MEANTT=1.00;TRN_NOVEH=0.20 | 0.50 | -0.20 |
| S2_transit_10pct | dependent | 75917 | 0.56 | TRN_NOVEH=0.95;TRN_VEH_PER_WORKER=0.68;TRN_LONG60=-0.10 | 0.49 | -0.15 |
| S2_transit_10pct | viable | 7377 | 0.54 | TRN_LONG45=0.49;TRN_LONG60=0.88;TRN_MEANTT=1.00;TRN_NOVEH=0.13 | 0.44 | -0.15 |

## 5. Composite grid

Domain-score coherence by configuration (equal-weight domain scores):

| composite | n | k_domains | kmo | parallel_factors | pc1_share | vif_max | efa_loadings |
|---|---|---|---|---|---|---|---|
| C1_base | 82911 | 3 | 0.54 | 1 | 0.51 | 1.24 | income=0.70;housing=0.62;transport=0.22 |
| C2_housing_split | 82072 | 4 | 0.51 | 2 | 0.43 | 1.44 | income=1.00;housing_quality=0.43;housing_cost=0.37;transport=0.15 |
| C3_transport_S1 | 82855 | 3 | 0.54 | 1 | 0.50 | 1.25 | income=0.58;housing=0.74;transport_S1=0.21 |
| C4_transport_S2 | 82891 | 3 | 0.59 | 1 | 0.55 | 1.32 | income=0.83;housing=0.52;transport_S2_5=0.39 |
| C5_transport_S4 | 82911 | 3 | 0.56 | 1 | 0.51 | 1.25 | income=0.61;housing=0.70;transport_S4_10=0.26 |
| C6_transport_split | 82841 | 4 | 0.46 | 2 | 0.41 | 1.46 | income=1.00;housing=0.43;vehicle_access=0.37;commute_burden=-0.08 |
| C7_plus_support | 82739 | 4 | 0.58 | 1 | 0.50 | 2.10 | income=1.00;housing=0.44;transport=0.16;support=0.67 |
| C8_plus_food | 82911 | 4 | 0.66 | 1 | 0.49 | 1.51 | income=0.77;housing=0.54;transport=0.27;food=0.66 |
| C9_plus_both | 82739 | 5 | 0.72 | 1 | 0.49 | 2.21 | income=0.88;housing=0.46;transport=0.22;support=0.75;food=0.61 |
| C10_split_all | 82029 | 5 | 0.55 | 2 | 0.38 | 1.59 | income=1.00;housing_quality=0.43;housing_cost=0.37;vehicle_access=0.36;commute_burden=-0.08 |

- The base composite (`C1_base`) is weakly coherent: income-housing r = 0.43, income-transport 0.16, housing-transport 0.14; KMO 0.54. Transportation loads only 0.03-0.22 on the single factor (equal-weight, PCA and EFA domain scores). With three domains the EFA is exactly identified and unstable (boundary solutions in several configurations), so **composite-level EFA is not recommended** even though the spec lists it.
- Social support correlates 0.67 and food access 0.50 with income; they raise convergent validity with SVI/SDI (Section 9) mostly because they are poverty-related.

Method crossing within the base composite (reference: equal-weight domains, equal-weight composite):

| domain_method | composite_method | spearman | weighted_kappa | share_changed_quintile | top_decile_overlap |
|---|---|---|---|---|---|
| equal_weight_z | equal_weight_z | 1.000 | 1.000 | 0.000 | 1.000 |
| equal_weight_z | equal_weight_rank | 0.976 | 0.878 | 0.189 | 0.747 |
| equal_weight_z | pca | 0.984 | 0.885 | 0.183 | 0.888 |
| equal_weight_z | efa | 0.923 | 0.757 | 0.363 | 0.767 |
| equal_weight_rank | equal_weight_z | 0.945 | 0.799 | 0.306 | 0.682 |
| equal_weight_rank | equal_weight_rank | 0.936 | 0.782 | 0.330 | 0.614 |
| equal_weight_rank | pca | 0.935 | 0.779 | 0.334 | 0.668 |
| equal_weight_rank | efa | 0.887 | 0.698 | 0.432 | 0.627 |
| pca | equal_weight_z | 0.979 | 0.879 | 0.191 | 0.851 |
| pca | equal_weight_rank | 0.946 | 0.796 | 0.312 | 0.668 |
| pca | pca | 0.934 | 0.769 | 0.352 | 0.720 |
| pca | efa | 0.845 | 0.643 | 0.483 | 0.640 |
| efa | equal_weight_z | 0.869 | 0.681 | 0.438 | 0.707 |
| efa | equal_weight_rank | 0.845 | 0.644 | 0.480 | 0.564 |
| efa | pca | 0.794 | 0.582 | 0.531 | 0.578 |
| efa | efa | 0.574 | 0.387 | 0.638 | 0.439 |

![method agreement](B_figures/fig3_method_agreement.png)

Alternative composite configurations against the base, same method for domains and composite:

| composite | n | spearman | weighted_kappa | share_changed_quintile | top_decile_overlap |
|---|---|---|---|---|---|
| C1_base | 82911 | 1.000 | 1.000 | 0.000 | 1.000 |
| C2_housing_split | 82072 | 0.932 | 0.766 | 0.354 | 0.800 |
| C3_transport_S1 | 82855 | 0.982 | 0.902 | 0.153 | 0.893 |
| C4_transport_S2 | 82891 | 0.911 | 0.729 | 0.401 | 0.680 |
| C5_transport_S4 | 82911 | 0.973 | 0.891 | 0.163 | 0.815 |
| C6_transport_split | 82841 | 0.980 | 0.882 | 0.185 | 0.851 |
| C7_plus_support | 82739 | 0.941 | 0.779 | 0.339 | 0.806 |
| C8_plus_food | 82911 | 0.950 | 0.805 | 0.297 | 0.780 |
| C9_plus_both | 82739 | 0.910 | 0.728 | 0.400 | 0.714 |
| C10_split_all | 82029 | 0.921 | 0.746 | 0.381 | 0.747 |

## 6. Method comparison

| domain | method vs equal_weight_z | Spearman | weighted kappa | share changing quintile |
|---|---|---|---|---|
| income_employment | equal_weight_rank | 0.985 | 0.909 | 0.145 |
| income_employment | pca | 0.998 | 0.963 | 0.060 |
| income_employment | efa | 0.894 | 0.716 | 0.405 |
| income_employment | efa_pa | 0.894 | 0.716 | 0.405 |
| income_employment | efa_bartlett | 0.894 | 0.716 | 0.405 |
| housing | equal_weight_rank | 0.917 | 0.752 | 0.365 |
| housing | pca | 0.886 | 0.692 | 0.439 |
| housing | efa | 0.717 | 0.541 | 0.551 |
| housing | efa_pa | 0.620 | 0.442 | 0.644 |
| housing | efa_bartlett | 0.717 | 0.541 | 0.551 |
| transportation | equal_weight_rank | 0.941 | 0.787 | 0.322 |
| transportation | pca | 0.991 | 0.918 | 0.131 |
| transportation | efa | 0.832 | 0.631 | 0.490 |
| transportation | efa_pa | 0.832 | 0.631 | 0.490 |
| transportation | efa_bartlett | 0.832 | 0.631 | 0.490 |
| social_support | equal_weight_rank | 0.959 | 0.831 | 0.257 |
| social_support | pca | 0.864 | 0.693 | 0.411 |
| social_support | efa | 0.804 | 0.610 | 0.497 |
| social_support | efa_pa | 0.821 | 0.629 | 0.480 |
| social_support | efa_bartlett | 0.804 | 0.610 | 0.497 |
| food_access | equal_weight_rank | 0.991 | 0.948 | 0.081 |
| food_access | pca | 1.000 | 1.000 | 0.000 |

- **Practical conclusion.** Income: PCA and equal weights are interchangeable (kappa 0.96); EFA differs (kappa 0.72) because it is close to poverty alone. For housing and support, methods disagree materially (weighted kappa 0.54-0.69 for PCA and EFA vs equal weight); in transportation PCA is close (0.92) but EFA is not (0.63). Where the factor model fits poorly the disagreement is the evidence of misfit, not a reason to prefer one method. At the composite level, PCA and equal weights agree (Spearman 0.98; 18% of tracts change quintile, 0.1% by two or more), rank-based and EFA composites diverge more.
- **Bartlett vs regression scores:** identical quintile classification in the income, housing and transportation EFA cells (0% change). Extraction method matters more: principal-axis vs ML changes the housing-domain quintile for 44% of tracts (the ML solution sits on a boundary).
- **Who changes quintile** (base composite, PCA vs equal weights; full table `method_changers.csv`): changers are concentrated in the middle quintiles (44-48% in Q2-Q4 vs 20% in Q1/Q5) and are similar across urban/rural (35% vs 34%), population terciles (34-36%), with some regional spread (Northeast 39%, South 32%).

## 7. Noise effect (point estimates vs error-corrected structure)

Mean sampling-error variance (Phase 2 SEs, truncated to each variable's valid range, because approximation SEs of rare proportions can exceed the possible range) as a share of between-tract variance is 0.1-0.45 for the core variables (exceptions: `TRN_MEANTT` 0.81 and `SUP_ELDALONE` 1.8, a ratio with unbounded range; domain means 0.24 income, 0.25 housing, 0.22 transportation). Removing it raises PC1 shares (income 0.64 to 0.74, housing 0.46 to 0.53, transportation 0.48 to 0.52) but **does not change the conclusions**: after correction, income still has 1 factor, in housing the corrected correlation of `HOU_PLUMB` with `HOU_KITCH` is ~1.00 (the two are one variable once noise is removed) while `HOU_CROWD` stays uncorrelated with everything (|r| <= 0.07), and the transportation split persists (`TRN_NOVEH` corrected r 0.11-0.22 with the commute variables). Weak first factors in housing and transportation are therefore not explained by measurement noise. Caveat: the correction assumes independent errors and uses the approximation SEs (`OQ-VRE`); it is a diagnostic, not an estimate.

## 8. Stability

**Across regions and urban/rural** (Tucker congruence of subgroup loadings against all other tracts; minimum over the groups). Only cells with k >= 3:

| domain | cell | tucker_pca | tucker_efa_ml |
|---|---|---|---|
| housing | core | 0.972 | 0.989 |
| housing | core+all_candidates | 0.912 | 0.965 |
| housing | cost_crowding | 0.982 | 0.773 |
| housing | quality_structure | 0.941 | 0.973 |
| income_employment | core | 0.999 | 0.997 |
| income_employment | core+all_candidates | 0.988 | 0.984 |
| social_support | core | 0.968 | 0.971 |
| social_support | variants | 0.981 | 0.975 |
| transportation | commute_burden | 0.999 | 0.998 |
| transportation | core | 0.653 | 0.629 |
| transportation | core+all_candidates | 0.485 | 0.925 |

Income and social support are stable (>= 0.96). Housing core is stable (>= 0.97), the candidate-extended and quality/structure sets less so (PCA 0.91-0.94), and the cost/crowding EFA is not (0.77). **Transportation core is not stable** (Tucker 0.63-0.82 in the Northeast, South, West and across urban/rural); commute burden alone is (>= 0.998).

**Structural replication, non-overlapping windows (ACS 2015-2019 vs 2020-2024; loadings compared across the 2010/2020 boundary without crosswalk, as the spec allows):**

| domain | cell | n_2019 | n_2024 | max_abs_corr_diff | tucker_pca | tucker_efa_ml |
|---|---|---|---|---|---|---|
| income_employment | core | 72032 | 82913 | 0.133 | 0.999 | 0.995 |
| income_employment | core+INC_LTHS | 72031 | 82912 | 0.133 | 0.999 | 0.997 |
| income_employment | core+INC_UNINS | 72032 | 82913 | 0.133 | 0.999 | 0.997 |
| income_employment | core+INC_PUBASST | 72032 | 82913 | 0.136 | 0.998 | 0.992 |
| income_employment | core+INC_GINI | 72032 | 82913 | 0.133 | 0.999 | 0.996 |
| income_employment | core+all_candidates | 72031 | 82912 | 0.136 | 0.998 | 0.997 |
| housing | core | 72227 | 83359 | 0.060 | 1.000 | 0.999 |
| housing | core+HOU_RENT50 | 72079 | 82984 | 0.064 | 0.995 | 0.998 |
| housing | core+HOU_OWN50 | 71819 | 82726 | 0.069 | 0.999 | 0.999 |
| housing | core+HOU_PRE1980 | 72227 | 83359 | 0.060 | 0.999 | 0.999 |
| housing | core+HOU_VACANT | 72227 | 83359 | 0.060 | 1.000 | 1.000 |
| housing | core+all_candidates | 71677 | 82355 | 0.077 | 0.996 | 0.998 |
| housing | quality_structure | 72248 | 83383 | 0.051 | 1.000 | 0.999 |
| housing | cost_crowding | 71677 | 82355 | 0.072 | 0.999 | 0.998 |
| transportation | core | 72211 | 83334 | 0.121 | 1.000 | 0.999 |
| transportation | core+TRN_MEANTT | 72102 | 83159 | 0.123 | 0.999 | 0.999 |
| transportation | core+TRN_VEH_PER_WORKER | 72202 | 83321 | 0.121 | 0.996 | 0.999 |
| transportation | core+all_candidates | 72096 | 83152 | 0.123 | 0.999 | 0.999 |
| transportation | core_vehub | 72202 | 83321 | 0.121 | 0.996 | 0.999 |
| transportation | commute_burden | 72169 | 83245 | 0.123 | 0.999 | 0.999 |
| social_support | core | 72005 | 83081 | 0.056 | 1.000 | 1.000 |
| social_support | variants | 71934 | 82831 | 0.064 | 0.999 | 0.999 |
| social_support | no_disability | 72005 | 83081 | 0.046 | 1.000 | 0.998 |
| social_support | no_lep | 72005 | 83081 | 0.046 | 1.000 | 1.000 |

Minimum Tucker 0.992: the loading structure replicates in every cell (including the incoherent ones: the weak housing and transportation structures are reproduced, so weakness is structural). Tucker congruence is insensitive to uniform loading changes and is dominated by the largest loadings; the correlation matrices differ by up to 0.14 in one entry (income domain), so structure is similar but not identical. `TRN_ZV_ALT_POOLED` was dropped from the 2019/2022 runs (its labels differ; it is a context variant only).

**Refresh stability (overlapping windows 2018-2022 vs 2020-2024, descriptive only; not evidence of replication):** Tucker >= 0.999 in all cells and maximum correlation-matrix difference 0.022; shared survey years make this mechanical.

## 9. Convergent validity (benchmarks only; no outcomes)

SVI 2022 and SDI 2022 are ACS 2018-2022 products on 2020 tracts. The like-for-like comparison is therefore the ACS 2018-2022 run of our pipeline (3 of 5 survey years overlap with 2020-2024; the 2020-2024 numbers are in `convergent_2024.csv` and are 0.02-0.04 lower). SVI without the minority theme is rebuilt as the percentile rank of `SPL_THEME1 + 2 + 4` (approximation of the published method, to be checked). Spearman correlations, equal-weight construction:

| score | SVI_overall | SVI_ex_minority | SDI | Poverty_only | SVI_theme1_socioeconomic | SVI_theme2_household | SVI_theme3_minority | SVI_theme4_housing_transport |
|---|---|---|---|---|---|---|---|---|
| C10_split_all | 0.71 | 0.71 | 0.74 | 0.67 | 0.73 | 0.40 | 0.43 | 0.50 |
| C1_base | 0.72 | 0.72 | 0.73 | 0.69 | 0.74 | 0.42 | 0.36 | 0.50 |
| C2_housing_split | 0.73 | 0.73 | 0.75 | 0.70 | 0.75 | 0.43 | 0.40 | 0.50 |
| C3_transport_S1 | 0.71 | 0.72 | 0.72 | 0.68 | 0.74 | 0.42 | 0.36 | 0.49 |
| C4_transport_S2 | 0.77 | 0.78 | 0.80 | 0.74 | 0.79 | 0.46 | 0.35 | 0.56 |
| C5_transport_S4 | 0.71 | 0.72 | 0.71 | 0.68 | 0.73 | 0.44 | 0.32 | 0.49 |
| C6_transport_split | 0.69 | 0.69 | 0.72 | 0.65 | 0.71 | 0.38 | 0.40 | 0.49 |
| C7_plus_support | 0.80 | 0.80 | 0.83 | 0.76 | 0.80 | 0.49 | 0.39 | 0.57 |
| C8_plus_food | 0.76 | 0.77 | 0.76 | 0.68 | 0.77 | 0.50 | 0.40 | 0.50 |
| C9_plus_both | 0.82 | 0.82 | 0.84 | 0.74 | 0.81 | 0.54 | 0.42 | 0.56 |

Domain scores (equal weight):

| score | SVI_overall | SDI | Poverty_only | SVI_theme4_housing_transport |
|---|---|---|---|---|
| commute_burden | -0.03 | -0.08 | -0.13 | -0.09 |
| food | 0.58 | 0.55 | 0.40 | 0.33 |
| housing | 0.55 | 0.52 | 0.48 | 0.45 |
| housing_cost | 0.52 | 0.49 | 0.41 | 0.37 |
| housing_quality | 0.39 | 0.41 | 0.43 | 0.31 |
| income | 0.79 | 0.85 | 0.87 | 0.48 |
| support | 0.69 | 0.74 | 0.64 | 0.53 |
| transport | 0.19 | 0.18 | 0.10 | 0.16 |
| transport_S1 | 0.18 | 0.15 | 0.07 | 0.14 |
| transport_S2_5 | 0.40 | 0.41 | 0.29 | 0.36 |
| transport_S4_10 | 0.22 | 0.20 | 0.12 | 0.18 |
| vehicle_access | 0.58 | 0.66 | 0.48 | 0.59 |

Benchmark-benchmark reference: SVI_overall vs SDI 0.90; SVI_overall vs Poverty_only 0.74; SDI vs Poverty_only 0.89.

![convergent validity](B_figures/fig5_convergent_validity.png)

**Reading.** The base composite correlates 0.72 with SVI and 0.73 with SDI, which is about the same as poverty alone with SVI (0.74) and clearly *less* than poverty alone with SDI (0.89): the housing and transportation cores add content that SVI/SDI do not contain, and dilute the shared socioeconomic signal. Adding support and food raises the correlations to 0.82 (SVI) and 0.84 (SDI), because those domains are largely poverty-related. Convergence with SVI/SDI is not a target by itself (non-inferiority is judged on outcomes in Phase 6), but a composite that is farther from established indices than poverty alone should be explained, not ignored. `commute_burden` correlates ~0 with every benchmark (these indices do not measure it) and `vehicle_access` correlates 0.58-0.66.

**ADI (2024 v4.0.1, ACS 2020-2024; owner-downloaded, never committed).** The file matches the ACS 2020-2024 run, so the comparison uses the 2020-2024 results. The Atlas publishes block-group national percentile ranks only and states that linking ADI to tracts is not a validated approach; the tract value here is the population-weighted mean of scored block-group ranks (ACS 2020-2024 B01003 populations), requiring scored block groups to cover >= 50% of the tract population; an unweighted mean is shown as a sensitivity. Suppressed block groups (GQ, PH, GQ-PH, QDI) are dropped, not imputed. **Only the published, non-standardized rank is available**: the "standardized ADI" of the Medical Care comparison needs the 17 block-group inputs and a replication that the paper itself calls approximate (`OQ-ADI-STD`).

Spearman correlation with ADI (2020-2024 run, equal weight). Composites:

| score | ADI_natrank_popw | ADI_natrank_mean |
|---|---|---|
| C10_split_all | 0.27 | 0.27 |
| C1_base | 0.40 | 0.40 |
| C2_housing_split | 0.33 | 0.32 |
| C3_transport_S1 | 0.40 | 0.40 |
| C4_transport_S2 | 0.48 | 0.47 |
| C5_transport_S4 | 0.44 | 0.43 |
| C6_transport_split | 0.32 | 0.32 |
| C7_plus_support | 0.47 | 0.47 |
| C8_plus_food | 0.44 | 0.44 |
| C9_plus_both | 0.49 | 0.48 |

Domain scores:

| score | ADI_natrank_popw | ADI_natrank_mean |
|---|---|---|
| commute_burden | -0.25 | -0.25 |
| food | 0.36 | 0.36 |
| housing | 0.40 | 0.40 |
| housing_cost | -0.12 | -0.12 |
| housing_quality | 0.51 | 0.51 |
| income | 0.58 | 0.58 |
| support | 0.44 | 0.44 |
| transport | -0.14 | -0.14 |
| transport_S1 | -0.15 | -0.15 |
| transport_S2_5 | 0.06 | 0.06 |
| transport_S4_10 | -0.02 | -0.02 |
| vehicle_access | 0.09 | 0.09 |

ADI against the other benchmarks (2020-2024 run; tracts with an ADI value): SVI_overall 0.38; SDI 0.42; Poverty_only 0.50. The weak link to poverty and SVI is expected for the unstandardized ADI, which the literature shows is driven mainly by income and home value; consistent with that, ADI correlates 0.74 with median household income and 0.50 with poverty here. It should be read as one benchmark among four, not as a gold standard, and the housing-cost and transportation domains are not expected to track it.

## 10. ADI download instructions (completed 2026-12-11; kept for reproducibility)

1. Go to https://www.neighborhoodatlas.medicine.wisc.edu/ and register or log in (free; accept the terms of use; ADI is not to be redistributed).
2. Open "Download Data"; choose the most recent ADI release available, **all US block groups**, as CSV (if only fixed-width/text is offered, that is fine). It should include the national and state rankings (`ADI_NATRANK`, `ADI_STATERNK`) and the block group FIPS.
3. Save the file in the folder `data/raw/benchmarks/adi/` (any file name; `data/` is gitignored) and tell me the file name and the release year shown on the download page.
4. I will then aggregate to tracts with population weights (block group populations from ACS), produce national-rank and standardized variants (looking up the definition of the "standardized ADI" first; VERIFY), and add ADI to Section 9. The ADI file will not be committed.

## 11. Uncertainty propagation for the candidate specifications (Monte Carlo, 500 draws, seed 20261208)

| metric | equal_weight | pca |
|---|---|---|
| n_composite | 82,911 | 82,911 |
| composite_quintile_stable_share | 0.297 | 0.324 |
| composite_median_se | 0.176 | 0.267 |
| top_decile_n | 8,292 | 8,292 |
| top_decile_stable_ge80 | 0.604 | 0.607 |
| top_decile_borderline_20_80 | 0.396 | 0.393 |
| top_decile_unlikely_lt20 | 0.000 | 0.000 |
| reliability_income | 0.872 | 0.885 |
| reliability_housing | 0.846 | 0.853 |
| reliability_transportation | 0.847 | 0.831 |
| reliability_composite | 0.912 | 0.918 |
| n_imputed_income_in_composite | 558.000 | 558.000 |
| reliability_composite_without_imputed | 0.911 | 0.917 |
| quintile_stable_share_imputed | 0.692 | 0.952 |
| quintile_stable_share_other | 0.294 | 0.320 |

Composite reliability by group (equal weight):

| group | level | n | reliability | median_se |
|---|---|---|---|---|
| all | all | 82911 | 0.912 | 0.176 |
| urban_rural | urban | 66730 | 0.913 | 0.176 |
| urban_rural | rural | 16181 | 0.893 | 0.179 |
| population_tercile | small | 26808 | 0.906 | 0.202 |
| population_tercile | medium | 28031 | 0.910 | 0.173 |
| population_tercile | large | 28072 | 0.910 | 0.162 |
| region | South | 31756 | 0.893 | 0.190 |
| region | West | 18505 | 0.907 | 0.179 |
| region | Northeast | 14357 | 0.928 | 0.178 |
| region | Midwest | 18293 | 0.924 | 0.148 |

Reliability = 1 - mean(SE^2)/var(score). Classification: a tract is 'stable' if one quintile has >= 80% of the draws. Among tracts in the point-estimate top decile (8,292 tracts), 60% are in the top decile in >= 80% of draws and the rest in 20-80% (none below 20%). Both specifications are linear with fixed weights, so propagation is straightforward; the equal-weight composite has the smaller median SE only because its scale differs, not because it is more reliable (reliability 0.91 vs 0.92). **Imputed-SE tracts (`OQ-NULLSE`):** 558 coded-income tracts are in the composite; composite reliability is 0.912 with and 0.911 without them, and the share of tracts with a stable quintile is 0.69 for the imputed-SE tracts vs 0.29 for the others (equal-weight specification). The higher stability is expected because top-coded income tracts sit at the low-vulnerability extreme, far from quintile boundaries; it should not be read as evidence that their uncertainty is small, since their income SE is imputed.

## 12. Primary specification: recommendation by the spec 7.5 criteria

| Criterion | Evidence | Result |
|---|---|---|
| 1. Coherence passes, or domain is split/handled as formative | Income passes. Housing and transportation fail (Sections 2, 4); composite-level factor model is unstable (Section 5). | Housing and transportation handled as **formative**; no factor model for them; no composite EFA |
| 2. Transparency, simplicity | Equal-weight z-scores are the simplest; PCA gives 0.998 agreement in income and 0.98 at the composite level, so nothing is lost | Equal-weight z |
| 3. Stability across strata, regions, vintages | Equal weights have no estimated structure to destabilize; where loadings are estimated, income is stable and transportation is not | Favors unstratified, equal-weight transportation |
| 4. Uncertainty propagation and versioning | All candidates are fixed-weight linear scores (Section 11) | No discrimination; equal-weight has fewer parameters to version |
| 5. Agreement with alternatives | PCA 0.98, rank 0.98 (Spearman) with the equal-weight composite; EFA 0.92 | Equal-weight is central |

**Pre-registered secondary specifications** (to be evaluated and labelled secondary in validation): PCA domains + PCA composite; equal-weight percentile ranks; one-factor EFA for the income domain; income domain with `INC_LTHS` and/or `INC_UNINS`; log-income variant; housing split (quality, cost/crowding); transportation split (vehicle access, commute burden) and stratified S1 (RUCA 1-3, handling b) / S2 (5%) / S4 (cap 10%); composites adding support and food (`C7`-`C9`). All are in `config/experiments.yaml`.

**What the recommendation does not claim.** Nothing here shows the primary specification predicts health outcomes better than the alternatives; that is Phase 6 and cannot be judged now. The recommendation also gives up the idea that housing and transportation are latent factors, which affects how the index is described (an index of listed conditions, not a latent-variable measure).

## 13. Optional-domain decisions and names

- **Social support** fails the gate and is retained as exploratory only. Neutral names (`OQ-SOCSUP-NAME`): "Household composition and communication vulnerability" (spec suggestion); "Household structure, disability and language"; "Living arrangements and functional vulnerability". The variable that carries the factor is older adults living alone, so "Living arrangements" is the most accurate of the three. Disability and limited English proficiency are not social support under any of them, and `SUP_LEP` does not co-vary positively with the rest.
- **Food access** has only SNAP-based measures (`OQ-FOOD` option A). Neutral name: "Food assistance receipt". Overlaps with poverty (r with the income domain 0.50 at the domain level); `FOOD_SNAP_NET_POV` correlates 0.72 with `FOOD_SNAP`. It is not testable as a factor (k = 2) and fails the gate; if kept, it should be labelled a program-participation measure, not food access. Use `FOOD_SNAP_POVSHARE` or `FOOD_SNAP_GAP`, not both, if either is ever added.

## 14. Limitations and items not done

- **ADI** is the published non-standardized rank, aggregated from block groups to tracts (not a validated linkage); the standardized ADI is not built (`OQ-ADI-STD`). The `OQ-2015-LABELS` pairing with ACS 2011-2015 (Phase 5) is not done.
- The structural-replication vintage is ACS 2015-2019 (2010 tracts). Tract-level score comparisons across the boundary break were not made (they need a crosswalk).
- SVI/SDI comparisons use their 2022 editions; both predate the 2020-2024 window, so the like-for-like run is ACS 2018-2022. SVI-ex-minority is approximated from theme sums.
- Disattenuation assumes independent errors and uses approximation SEs (`OQ-VRE`, option A). It was applied only as a diagnostic.
- The EFA is a one-factor ML model with uniqueness bounded at 0.005. In the income domain the EFA loading for `INC_POV` is at that bound (~0.98-1.0): the EFA is poverty-weighted by the data's own correlations, not by a defect, but it means EFA is not a distinct alternative there.
- Monte Carlo uses 500 draws; classification-stability shares have a Monte Carlo error of roughly +/- 0.02.
- ACS 2021-2025 is not yet released (`tractwise check-release` exit 10); Phase 3 results should be re-run on it if the owner re-sources the vintage (`OQ-2020-SENS`).
- Outcome data have not been touched. The analysis-plan freeze (Phase 4) and tag `analysis-plan-v1` have **not** been done and wait for Checkpoint C.

## 15. Reproduce

```
tractwise construct-domains        # ~8 min
tractwise construct-transport
tractwise fetch-replication --acs-year 2019
tractwise fetch-replication --acs-year 2022
tractwise construct-composite
tractwise construct-stability
tractwise construct-gate
tractwise construct-convergent --acs-year 2022   # and 2024
tractwise construct-mc
tractwise construct-report-tables
tractwise construct-report
```
