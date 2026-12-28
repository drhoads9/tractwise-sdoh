# Literature scan for Paper A (Doc 2 section 6.3)

Run 2026-12-28 by the agent with a web-search tool (search snippets and page summaries, partly the full page text saved by the tool; no paper was read end to end unless noted). **Absence of a hit is not proof of novelty.** Bibliographic details are unchecked against publisher records.

## Queries (all 2026-12-28)

| # | Query | Purpose |
|---|---|---|
| 1 | Area Deprivation Index block group margin of error ACS sampling uncertainty percentile classification misclassification replicate weights | (i) prior work applying replicates to block-group ADI / threshold classification |
| 2 | Community Deprivation Index CDI Medicare ACO REACH sampling error ambiguity cutoff 80th percentile classification stability 2026 | same, CDI |
| 3 | Neighborhood Atlas ADI version 4 shrinkage validity evaluation block group reliability 2025 2026 | (iv) ADI v4 shrinkage |
| 4 | probability of exceedance classification uncertainty percentile threshold small area estimates ranking uncertainty misclassification area-level index | (ii) methods for percentile-cutoff classification |
| 5 | Boscoe Yost index ACS variance replicate tables uncertainty percentile rank census tract | (iii) template |
| 6 | ADI 85th percentile cutoff MSSP ACO high deprivation block groups reliability uncertainty ACS Medicare payment adjustment study 2025 2026 | policy use and any cutoff-reliability study |

## Findings

**No paper found that applies ACS replicate-based (or MOE-based) uncertainty to block-group ADI or CDI percentile cutoffs.** Closest items:

| Item | What it does | Relation to Paper A |
|---|---|---|
| Petterson, Health Affairs Scholar 2023 (qxad063; full page text read via tool) | Reverse-engineers the unstandardized NA-ADI (r > 0.9999 with v3.2); shows it reduces to income + home value; notes huge MOE of median home value in low-ownership block groups; uses median **household** income and tract/county imputation; quantifies MSSP-eligibility mismatch standardized vs not; shows v3.2 to v4.0 changed 89.4% of percentiles | Template for the unshrunk reconstruction; supports household income. Does not propagate sampling error to cutoffs. |
| Gladish et al., JAMA Netw Open 2026 (ReADI; abstract/snippets) | Claims NA-ADI calculation errors; ReADI as corrected index; uses ACS 2011-2015 and 2018-2022 | Comparator only (Doc 2). Not a classification-uncertainty study. |
| Robst et al., Health Affairs Scholar 2024 (CDI development; page text read via tool) | Defines the CDI; **states the ADI used in the REACH HEBA was the 2019 ADI without shrinkage**; describes EB shrinkage toward the tract | Source for the CDI and for the unshrunk 2019 ADI. Does not quantify ambiguity at cutoffs. |
| Boscoe et al., SSM Pop Health 2022 (Yost Index; page text read) | VRE-based 90% intervals for a tract index; mean +/- 8 percentiles, largest in the middle of the distribution | Template for replicate use. Tract Yost, not ADI/CDI; no cutoff-crossing probabilities. |
| "SVI-MC", PLOS ONE 2026 (journal.pone.0354333; abstract and methods read via tool) | Monte Carlo of the CDC SVI in eight southeastern states, 10,000 draws, tract level, entropy of quintile and 90th-percentile-flag classification; normal draws from MOEs | **Same logic, different index and unit.** Must be cited and differentiated (block group, ADI/CDI, payment cutoffs, replicate SEs where available, population-weighted counts, shrinkage on/off). |
| Feldmeyer et al. 2026 (cited inside SVI-MC; not retrieved) | VRE plus Monte Carlo for vulnerability index choices | Retrieve and read before submission. |
| Census SEHSD working paper 2014-18, "Accounting for Group Classification Error in Variance Estimates" | Variance due to classifying areas above/below a threshold using ACS replicates; SEs 10-50x larger once classification error is included | Methodological precedent for cutoff-classification error with replicates. |
| Lin et al., Bayesian Analysis 2006 (doi 10.1214/06-ba130); Lin et al. 2009 (USRDS ranking, PMC2664159) | Loss-function-optimal percentile classification; exceedance-probability ranking | Basis for p_above(c) and expected-misclassification metrics; Paper A uses sampling-distribution draws, not a posterior. |
| Comparing predictive power of area-level SES indices, PMC 2025 | Non-standardized ADI performs poorly (missingness at block group), standardized ADI comparable to SVI/SDI | Context for the standardized-ADI sensitivity. |
| CMS MSSP methodology specs v13/v14, ACO REACH PY2026 guide, TEAM CDI spec | Policy facts: MSSP ADI >= 85 criterion; REACH population score bands; TEAM > 80 | Motivation (all [VERIFY] before citing). |

Also noted: Atlas changelog (neighborhoodatlas.medicine.wisc.edu/changelog): 2020 ADI = ACS 2016-2020; 2021 = 2017-2021; 2022 = 2018-2022 (CT block-group codes updated); 2024 v4.0.1 = geography updates; v4/v4.0.1 shrinkage described only as "minor standard shrinkage" (v4.0.1: "minor refined shrinkage ... to improve precision").

## Gaps still open

- No second pass for working papers/preprints (medRxiv, SSRN, arXiv) or conference abstracts; a search of Google Scholar by the owner may find more.
- Competing groups (Doc 2 section 7): none found by this scan; consider early preprint after A3.
- Retrieve: Feldmeyer et al. 2026; the NHGIS/Atlas documentation for the ADI crosswalks.
