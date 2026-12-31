# TEAM and the Community Deprivation Index: policy fact check

## 1. Date and method

Checked on 2026-12-30.

I read the project brief (`docs/paper_dev_instructions/Doc2_Paper_AD_project_brief.md`, sections 3.4 and 5 plus related passages), section 7 of `reports/A0_feasibility.md`, `docs/paper_A_plan.md`, the OQ-A-CDI rows in `docs/open_questions.md`, and the README and two SAS programs in `data/raw/benchmarks/cdi/repo/`.

I then downloaded primary sources and searched their full text:

- The eCFR text of 42 CFR parts 512 and 425, current as of 2026-12-28, and an eCFR-wide search for "Community Deprivation Index" and "Area Deprivation Index".
- The FY2025, FY2026 and FY2027 IPPS final rules, the FY2025 and FY2026 IPPS proposed rules, and the CY2026 and CY2027 Physician Fee Schedule (PFS) final rules. I also ran Federal Register searches for "Community Deprivation Index", "Area Deprivation Index" (since 2025) and "Transforming Episode Accountability Model" (2026).
- CMS model pages and technical PDFs for TEAM, CJR-X, ACO REACH, LEAD, GUIDE, AHEAD, IBH, ASM, ACCESS, MAHA ELEVATE, EOM, TMaH, KCC and VBID.
- The CMS GitHub repository for the CDI, the data.cms.gov catalog, and Census API labels for the ACS cells discussed below.
- An archived copy of the September 2025 TEAM CDI specification from the Wayback Machine.

I rendered the formula pages of the CDI specification as images and read them. Web searches were used to find documents and to look for published estimates of payment effects. No one was contacted. Downloaded files and extracted text are in `data/interim/research/team/`.

Status labels: "verified from primary source" means I read the supporting text in a CMS document, the Federal Register or the eCFR. I also count the CDI developers' paper (Robst et al. 2024), which CMS distributes with its code, as primary for how the CDI was built and as secondary for which ADI version REACH used. "Secondary source only" means the support comes from a non-CMS author. "Not verified" means I found no adequate support. For claims that something is absent, "verified" covers only the documents named in that row.

## 2. Bottom-line summary

TEAM uses the CDI now. A beneficiary whose census block group has a national CDI rank strictly above 80 gets the beneficiary economic risk adjustment flag. The same binary flag is set by low-income subsidy (LIS) eligibility or by full Medicaid eligibility, so the three criteria are joined by OR. TEAM is mandatory and runs from January 1, 2026 through December 31, 2030. The FY2026 IPPS rule introduced the CDI and the current name of the factor. The FY2027 IPPS rule left the factor unchanged and adopted the same rule for CJR-X, a nationwide mandatory joint-replacement model that starts January 1, 2028 with no fixed end date.

The current specification is dated September 2026. It assigns ACS 2019-2023 to PY1 (2026) and ACS 2020-2024 to PY2 (2027), and rolls the vintage forward one year for each later performance year through PY5.

The payment effect is modest and its exact size is not public. CMS gives the regression coefficients to participants only. Two secondary sources put the adjustment at roughly 2% to 5% of an episode's target price. The CDI changes the flag only for beneficiaries who have neither LIS nor full Medicaid, and I found no published count of that group.

CMS publishes no TEAM CDI values or TEAM code. The only public code and ranks are the REACH-era release built on ACS 2015-2019. The TEAM specification differs from that code in the plumbing and internet inputs, in how zero income-disparity cells and zero denominators are handled, in the unemployment margin of error, and in scoring low-population and high group-quarters block groups. The education inputs are the same; only the label differs.

Outside TEAM and CJR-X, the CDI is used in GUIDE, AHEAD and IBH. ACO REACH, where the CDI started, ends with 2026. The public LEAD documents contain no area deprivation index. In the Medicare Shared Savings Program (MSSP), the ADI >= 85 quality-score criterion ended after PY2025, and an ADI band of 85-100 survives in advance investment payments through PY2027.

## 3. Claims table

Federal Register links use the short form `https://www.federalregister.gov/d/<document number>`. eCFR rows are dated by the currency of the text I read.

### 3.1 TEAM: role, cutoff and vintages

| # | Claim | Status | Quote | Source | Document date |
|---|---|---|---|---|---|
| 1 | TEAM is active, mandatory and scheduled through 2030. The page lists 721 participants. | verified from primary source | "TEAM is a mandatory model and will run for five performance years from January 1, 2026, to December 31, 2030" | https://www.cms.gov/priorities/innovation/innovation-models/team-model | Page modified 2026-12-22 |
| 2 | The regulation sets the same period and requires participation for all of it. | verified from primary source | "the 60-month period from January 1, 2026, to December 31, 2030"; "must participate in TEAM for the full duration of the model performance period" | https://www.ecfr.gov/current/title-42/section-512.505 and https://www.ecfr.gov/current/title-42/section-512.508 | eCFR as of 2026-12-28 |
| 3 | The CDI enters TEAM through the beneficiary economic risk adjustment factor, one of the factors that adjust episode target prices. The others are HCC count, age bracket, hospital bed size, safety-net status and episode-specific factors. | verified from primary source | "a TEAM Hierarchical Condition Category (HCC) count risk adjustment factor, an age bracket risk adjustment factor, a beneficiary economic risk adjustment factor" | https://www.ecfr.gov/current/title-42/section-512.545 (paragraph (a)) | eCFR as of 2026-12-28 |
| 4 | The factor has three criteria (national CDI, LIS, full Medicaid) joined by OR. | verified from primary source | "Meet one or more of the following economic measures: (A) [Reserved] (B) National CDI above the 80th percentile. (C) Eligibility for the low-income subsidy. (D) Eligibility for full Medicaid benefits." | https://www.ecfr.gov/current/title-42/section-512.545 (paragraph (a)(3)(i)) | eCFR as of 2026-12-28 |
| 5 | The factor is a single binary variable. | verified from primary source | "a single binary variable with a value of yes=1 if the TEAM beneficiary meets one or more of the following criteria" | https://www.cms.gov/priorities/innovation/files/team-technical-faqs.pdf (Q28) | Undated; PDF created 2026-10-26 |
| 6 | Operationally, LIS means deemed LIS status and dual means full dual status (codes 02, 04, 08), checked on the discharge date. The regulation says "as of the first day of the episode". | verified from primary source | "the CME database file that includes the deemed LIS status"; "identified by dual status codes 02, 04, and 08" | https://www.cms.gov/priorities/innovation/files/team-risk-adj-prelim-target-specs.pdf | September 2026 |
| 7 | The cutoff is strictly greater than 80. | verified from primary source | "National Community Deprivation Index (CDI) is > 80." | https://www.cms.gov/priorities/innovation/files/team-risk-adj-prelim-target-specs.pdf | September 2026 |
| 8 | The CDI is an integer rank from 1 to 100, so the flagged ranks are 81-100. | verified from primary source | "ranked on a percentile scale of 1-100" | https://www.cms.gov/priorities/innovation/files/team-cdi-calc-specs.pdf | September 2026 |
| 9 | The rank is national only. The state-level measure used in the original ADI design was dropped. | verified from primary source | "percentile ranked relative to the Nation"; "we proposed using only national-level CDI rankings" | https://www.federalregister.gov/d/2025-14681 (90 FR 37103) | 2025-08-04 |
| 10 | CMS chose 80 for the original ADI design without a consensus threshold and kept it for the CDI. | verified from primary source | "we did not find a consensus on a specific threshold that is universally used" | https://www.federalregister.gov/d/2024-17021 (89 FR 69764) | 2024-08-28 |
| 11 | ACS vintages: PY1 (2026) 2019-2023; PY2 (2027) 2020-2024; PY3 (2028) 2021-2025; PY4 (2029) 2022-2026; PY5 (2030) 2023-2027. | verified from primary source | "Performance Year 1 (i.e. CY2026) 2019 to 2023"; "Performance Year 2 (i.e. CY2027) 2020 to 2024" | https://www.cms.gov/priorities/innovation/files/team-cdi-calc-specs.pdf (Table 2) | September 2026 |
| 12 | The input data roll forward annually. | verified from primary source | "released by the Census Bureau annually and rolls forward one calendar year with each release" | https://www.cms.gov/priorities/innovation/files/team-cdi-calc-specs.pdf (footnote 2) | September 2026 |
| 13 | CMS re-estimates the PCA weights each year. The specification describes PCA as a step in the calculation but does not say this explicitly. | not verified | No explicit statement found | https://www.cms.gov/priorities/innovation/files/team-cdi-calc-specs.pdf | September 2026 |

### 3.2 TEAM: payment effect

| # | Claim | Status | Quote | Source | Document date |
|---|---|---|---|---|---|
| 14 | Coefficients are re-estimated each year from baseline episodes and applied as multipliers. | verified from primary source | "The annual linear regression analysis produces exponentiated coefficients to determine the anticipated marginal effect of each risk adjustment factor on episode costs." | https://www.ecfr.gov/current/title-42/section-512.545 (paragraph (c)) | eCFR as of 2026-12-28 |
| 15 | A separate regression is fit for each MS-DRG/HCPCS episode type, so the effect varies by type. | verified from primary source | "For each MS-DRG/HCPCS episode type, fit a linear, weighted Ordinary Least Squares (OLS) regression" | https://www.cms.gov/priorities/innovation/files/team-risk-adj-prelim-target-specs.pdf | September 2026 |
| 16 | The economic coefficient is applied only when positive. | verified from primary source | "The coefficient for the beneficiary economic risk adjuster will only be used in the risk adjustment multiplier if its sign is positive." | https://www.cms.gov/priorities/innovation/files/team-risk-adj-prelim-target-specs.pdf | September 2026 |
| 17 | Increases from risk adjustment are offset through normalization. | verified from primary source | "target price increases through risk adjustment must be offset by across-the-board target price reduction with the application of the normalization factor" | https://www.federalregister.gov/d/2025-14681 (90 FR 37103) | 2025-08-04 |
| 18 | CMS gives the coefficients to participants. The public PY1 and PY2 target price workbooks contain no coefficients. | verified from primary source | "Risk adjustment coefficients will be calculated and made available to TEAM participants" | https://www.cms.gov/priorities/innovation/files/team-technical-faqs.pdf; https://www.cms.gov/priorities/innovation/files/team-py2-prlim-target-prices.xlsx | FAQ PDF 2026-10-26 |
| 19 | The only value in CMS's specification, 0.0310 (about 3.1%), sits in a worked example for an unnamed episode type. | verified from primary source | "Table 10: Episode-Level Risk Adjustment Multiplier Example"; "RA Coefficient 0.0608 0.0161 0.0149 0.0310 0.0385" | https://www.cms.gov/priorities/innovation/files/team-risk-adj-prelim-target-specs.pdf | September 2026 |
| 20 | The actual CMS coefficients for any episode type. | not verified | Not published | None | n/a |
| 21 | A consultancy reports average adjustments of 3.0% (CABG), 2.5% (joint replacement), 4.1% (major bowel), 2.2% (spinal fusion) and 2.1% (hip/femur fracture), and 3% for MS-DRG 470 ($16,381 to $16,880). The source of these coefficients is not stated. | secondary source only | "Bene is flagged for Dual, LIS, or CDI"; "displayed for illustrative purposes only" | https://library.vbcexhibithall.com/wp-content/uploads/2026/03/DataGen-TEAM-Webinar-VBCEH-2026-03-31-send.pdf | 2026-03-30 |
| 22 | An independent re-estimation for major bowel surgery gives multipliers of 1.051, 1.053 and 1.028 for DRGs 329, 330 and 331 ($2,118, $1,199, $436). | secondary source only | "Beneficiary Economic Risk 1.051 $2,118" | https://pmc.ncbi.nlm.nih.gov/articles/PMC13899008/ (Hobika et al., Ann Surg Open 2026;7(4):e723); supplement https://cdn-links.lww.com/permalink/aoso/a/AOSO_1_1_2026_10_15_McCauley_AOSO-D-26-00208_SDC1.pdf | 2026-11-04 |
| 23 | For scale, the CMS discount on target prices is 1.5% or 2%. | verified from primary source | "Table 12: CMS Discount Factor by Episode Category" (1.5% and 2.0%) | https://www.cms.gov/priorities/innovation/files/team-risk-adj-prelim-target-specs.pdf | September 2026 |
| 24 | CDI alone is enough to set the flag for a beneficiary without LIS or full Medicaid. It follows from the OR rule that CDI does not change the flag for anyone else. | verified from primary source | "If a TEAM beneficiary's CDI is above the 80th percentile, the TEAM beneficiary is assigned a value of BENE_ECON_FLAG= 1" | https://www.cms.gov/priorities/innovation/files/team-cdi-calc-specs.pdf | September 2026 |
| 25 | CMS intended the area index to reach beneficiaries the other criteria miss (stated for the ADI). | verified from primary source | "If dual-eligibility status has not been identified prior to the episode occurring, the ADI marker may still be able to identify the beneficiary at a higher social risk." | https://www.federalregister.gov/d/2024-17021 (89 FR 69772) | 2024-08-28 |
| 26 | CMS cross-tabulated dual, LIS and ADI status but published only the dual-LIS overlap. | verified from primary source | "99.9 percent of dual eligible beneficiaries who triggered an episode in TEAM ... were also qualified for LIS" | https://www.federalregister.gov/d/2025-14681 (90 FR 37103) | 2025-08-04 |
| 27 | Number or share of TEAM beneficiaries or episodes flagged through the CDI alone. | not verified | No estimate found | None | n/a |

### 3.3 Rulemaking history

| # | Claim | Status | Quote | Source | Document date |
|---|---|---|---|---|---|
| 28 | FY2025: TEAM was created with a "social need" factor using national and state ADI. This version was replaced before TEAM began. | verified from primary source | "The social need risk adjustment factor"; "(A) State ADI above the 8th decile. (B) National ADI above the 80th percentile." | https://www.federalregister.gov/d/2024-17021 (89 FR 69923) | 2024-08-28 |
| 29 | FY2026: the factor was renamed and the CDI replaced the ADI. | verified from primary source | "we proposed renaming the social needs risk adjustment factor to be the beneficiary economic risk adjustment factor" | https://www.federalregister.gov/d/2025-14681 (90 FR 37103) | 2025-08-04 |
| 30 | FY2026: finalized as proposed, and dual eligibility was kept. | verified from primary source | "we are finalizing without modification our proposal at Sec. 512.545(a)(3)(i) to use the CDI and remove a measurement of deprivation at the state level" | https://www.federalregister.gov/d/2025-14681 (90 FR 37105) | 2025-08-04 |
| 31 | FY2026: CMS said it would use the ACO REACH construction method and later issue TEAM guidance. | verified from primary source | "We proposed using the same construction methodology as the ACO REACH model."; "We also plan to release TEAM-specific technical guidance" | https://www.federalregister.gov/d/2025-14681 (90 FR 37103, 37105) | 2025-08-04 |
| 32 | FY2026: CMS committed to monitoring the CDI. | verified from primary source | "We will continue to monitor the impact that this index has on risk adjustment in TEAM" | https://www.federalregister.gov/d/2025-14681 (90 FR 37104-37105) | 2025-08-04 |
| 33 | FY2026: health equity plans and voluntary social-needs screening reporting were removed. | verified from primary source | "we are finalizing our proposal to remove Health Equity Plans from TEAM" | https://www.federalregister.gov/d/2025-14681 (90 FR 37123) | 2025-08-04 |
| 34 | FY2027: the end date and mandatory status stand. | verified from primary source | "TEAM is a 5-year mandatory model tested under the authority of section 1115A of the Act, that started on January 1, 2026, and will end on December 31, 2030." | https://www.federalregister.gov/d/2026-15833 (91 FR 49574) | 2026-08-04 |
| 35 | FY2027: changes concern spinal fusion triggers, quality measure periods and baselines, APC and MS-DRG update factors, and use of the full baseline for normalization. Paragraph 512.545(a) was not amended. | verified from primary source | "Section 512.545 is amended by-- ... a. Revising paragraphs (d)(1) and(e)(1)(ii)" | https://www.federalregister.gov/d/2026-15833 (91 FR 49574, 50348) | 2026-08-04 |

### 3.4 Specification and availability

| # | Claim | Status | Quote | Source | Document date |
|---|---|---|---|---|---|
| 36 | The current specification is dated September 2026. The old URL redirects to the new one. | verified from primary source | "September 2026" | https://www.cms.gov/priorities/innovation/files/team-cdi-calc-specs.pdf | September 2026 (PDF created 2026-09-22) |
| 37 | An earlier version dated September 2025 existed and described a separate internal codebase. That sentence is absent from the 2026 version. | verified from primary source | "modified slightly to accommodate TEAM's operational needs, such as using an internally-constructed CDI codebase" | https://web.archive.org/web/20251106114101/https://www.cms.gov/files/document/team-cdi-calc-specs.pdf | September 2025 |
| 38 | Public CDI code and ranks are the REACH-era release. The repository has one commit and is marked unmaintained. | verified from primary source | "This data provides the Community Deprivation Index (CDI) Scores for all block groups in the nation."; maintenance "none" | https://github.com/CMSgov/community-deprivation-index | 2025-07-30 |
| 39 | No TEAM CDI values are posted on the TEAM page or in the data.cms.gov catalog. | verified from primary source | No such file or dataset listed | https://www.cms.gov/priorities/innovation/innovation-models/team-model; https://data.cms.gov/data.json | Checked 2026-12-30 |
| 40 | Participants receive risk adjuster flags for their own episodes. | verified from primary source | "risk adjuster flags applicable to the episodes initiated at a participant's hospital during baseline period" | https://www.cms.gov/priorities/innovation/files/team-cet-portal-user-guide.pdf | 2026-11-05 |
| 41 | The CDI revised several ADI variables, added uninsurance, re-estimated weights and added shrinkage. | verified from primary source | "we added percentage uninsured in the block group to the index"; "We also updated the education, income, and phone variables" | https://doi.org/10.1093/haschl/qxae161 | 2024-11-27 |

### 3.5 Other programs

| # | Claim | Status | Quote | Source | Document date |
|---|---|---|---|---|---|
| 42 | ACO REACH replaced the ADI with the CDI in PY2025 and kept it in PY2026. | verified from primary source | "in place of the Area Deprivation Index used in PY2023 and PY2024" | https://www.cms.gov/priorities/innovation/files/aco-reach-py26-financial-ops-guide-ovw.pdf; PY2025: https://www.cms.gov/files/document/aco-reach-py25-fin-op-ovw.pdf | Rev. 1.1, PDF 2025-12-01; Rev. 1.2, PDF 2025-05-01 |
| 43 | The REACH Population Score is national CDI plus 50 for full or partial dual eligibility or deemed LIS. | verified from primary source | "If a beneficiary has been fully or partially Dual Eligible or deemed eligible for the LIS"; "the Population Score can range from 1 to 150" | https://www.cms.gov/priorities/innovation/files/aco-reach-py26-financial-ops-guide-ovw.pdf | Rev. 1.1, PDF 2025-12-01 |
| 44 | REACH bands are percentiles of that score among aligned beneficiaries: >=90 +$30, 80-90 +$20, 70-80 +$10, 30-70 $0, <30 -$10 per beneficiary per month. | verified from primary source | "For each aligned month for each beneficiary with a score at or above the 90th percentile of Population Scores among the aligned population, CMS will add $30 to the ACO benchmark." | https://www.cms.gov/priorities/innovation/files/aco-reach-py26-financial-ops-guide-ovw.pdf | Rev. 1.1, PDF 2025-12-01 |
| 45 | The REACH CDI used 2019 5-year data, one PCA factor, and suppression of high group-quarters and low-population block groups. | verified from primary source | "collected from 2019 5-year panel data"; "requiring only one factor as explanatory"; "CDI scores are suppressed for two categories of block groups" | https://www.cms.gov/priorities/innovation/files/aco-reach-py26-financial-ops-guide-ovw.pdf (Appendix C) | Rev. 1.1, PDF 2025-12-01 |
| 46 | ACO REACH ends with 2026. | verified from primary source | "following the conclusion of ACO REACH at the end of 2026" | https://www.cms.gov/priorities/innovation/innovation-models/lead; https://www.cms.gov/priorities/innovation/innovation-models/aco-reach ("PY 2023 through PY 2026") | Pages modified 2026-12-22 and 2026-12-15 |
| 47 | LEAD is voluntary and runs 2027-2036. | verified from primary source | "LEAD is a 10-year voluntary model that runs from January 1, 2027, through December 31, 2036." | https://www.cms.gov/priorities/innovation/innovation-models/lead | Page modified 2026-12-22 |
| 48 | The LEAD RFA, the PY2027 financial methodology and the other public LEAD documents searched contain no ADI, CDI or other area deprivation index. | verified from primary source | "applying ACO-specific benchmark adjustments including the Regional Efficiency Adjustment and the Prior Savings Adjustment" | https://www.cms.gov/priorities/innovation/files/lead-rfa.pdf; https://www.cms.gov/priorities/innovation/files/lead-alignment-finance-paper.pdf | 2026-04-15; 2026-11-09 |
| 49 | MSSP: the ADI >= 85 quality-score criterion applied only to PY2023-PY2025. The text remains in the eCFR for those years. | verified from primary source | "Calculation of an adjustment to an ACO's quality score for performance years 2023 through 2025"; "an Area Deprivation Index (ADI) national percentile rank of at least 85" | https://www.ecfr.gov/current/title-42/section-425.512 | eCFR as of 2026-12-28 |
| 50 | MSSP: removal from PY2026 and renaming of the benchmark adjustment were finalized. The population adjustment uses LIS and dual status. | verified from primary source | "remove the health equity adjustment applied to an ACO's quality score beginning in performance year 2026" | https://www.federalregister.gov/d/2025-19787 (90 FR 49814; renaming at 49760); https://www.ecfr.gov/current/title-42/section-425.662 | 2025-11-05 |
| 51 | MSSP advance investment payments still use ADI bands for beneficiaries without LIS or dual eligibility. The top band is 85-100. | verified from primary source | "the maximum $45 for those with a risk factors-based score between 85 and 100" | https://www.federalregister.gov/d/2026-22743 (91 FR 71489); https://www.ecfr.gov/current/title-42/section-425.630 | 2026-11-09 |
| 52 | The CY2027 PFS final rule keeps that ADI scale through PY2027 and from PY2028 pays $45 for LIS, dual or rural-county beneficiaries and $25 for others. | verified from primary source | "For performance years 2023 through 2027"; "Is residing in a county with rural county status" | https://www.federalregister.gov/d/2026-22743 (91 FR 71492, 71702) | 2026-11-09 (effective 2027-01-01) |
| 53 | CMS's stated reason for dropping the ADI there was its lack of standardization. | verified from primary source | "We do not believe it is appropriate to continue using an indicator that is not meeting its stated goals of identifying area deprivation" | https://www.federalregister.gov/d/2026-22743 (91 FR 71489) | 2026-11-09 |
| 54 | The ADI in the REACH adjustment was the 2019 ADI without shrinkage. | secondary source only | "the ADI used in the HEBA has been based on the 2019 ADI and thus has not included a shrinkage adjustment" | https://doi.org/10.1093/haschl/qxae161 | 2024-11-27 |
| 55 | Which ADI version MSSP uses. | not verified | Not found in the documents read | None | n/a |
| 56 | CJR-X is mandatory nationwide from 2028, excluding TEAM participants and Maryland, with no fixed end date. | verified from primary source | "CJR-X will be mandatory nationwide and begin on January 1, 2028."; "CJR-X participants will remain CJR-X participants, unless they no longer meet the definition of CJR-X participant, CMS terminates CJR-X" | https://www.cms.gov/priorities/innovation/innovation-models/cjr-x; https://www.ecfr.gov/current/title-42/section-512.610 | Page modified 2026-12-01; eCFR as of 2026-12-28 |
| 57 | CJR-X uses the same factor and cutoff. | verified from primary source | "(A) National CDI above the 80th percentile." | https://www.ecfr.gov/current/title-42/section-512.645 (paragraph (a)(3)(i)(A)); https://www.federalregister.gov/d/2026-15833 (91 FR 50189) | eCFR as of 2026-12-28; 2026-08-04 |
| 58 | TEAM hospitals can move into CJR-X in 2031. | verified from primary source | "would permit TEAM participants that become CJR-X participants after TEAM ends to begin CJR-X participation on January 1, 2031" | https://www.federalregister.gov/d/2026-15833 (91 FR 50128) | 2026-08-04 |
| 59 | GUIDE (through June 2032) adds CDI to a composite score and adjusts monthly payments by percentile among its patients: +$15 at >=80, -$6 at <=50. Applied since July 2025. | verified from primary source | "(0.1 x CDIg) + (10 x LISb or Deb)"; "≥ 80 percentile of patients" (+$15) | https://www.cms.gov/priorities/innovation/files/guide-payment-methodology-paper.pdf | v3.0, 2026-06-01 |
| 60 | Primary Care AHEAD (Maryland, 2027) uses the top 20% of CDI within its attributed population, in tiers that add to LIS or dual status. | verified from primary source | "The beneficiary has a CDI score in the top 20% of the applicable population." | https://www.cms.gov/priorities/innovation/files/ahead-fin-specs-epcp-2027.pdf | 2026-10-12 |
| 61 | AHEAD hospital global budgets use national CDI plus 50 for low income in a continuous hospital score worth 0-2%. AHEAD ends in 2035. | verified from primary source | "The beneficiary SRS is equal to the National CDI for their assigned census block group and a beneficiary level binary indicator" | https://www.cms.gov/priorities/innovation/files/ahead-tech-specs-v3-2.pdf | v3.2, 2026-09-01 |
| 62 | IBH (2025-2032) uses CDI percentile to adjust its support payment. The cutoffs are not given. | verified from primary source | "with further categorization based on their CDI percentile" | https://www.cms.gov/priorities/innovation/files/ibh-rfa-behavioral-cohort1-webinar-slides.pdf | 2026-04-30 |
| 63 | TMaH includes the CDI in episode risk adjustment. The CMS fact sheet and FAQ I read do not mention it. | secondary source only | "Apply area-level community deprivation index (CDI) to reflect non-clinical factors for episode resource needs" | https://www.integratedcare.dc.gov/wp-content/uploads/2026/08/2026_08_11_TMaH-Webinar-4_Physician-Groups-FQHCs-FINAL.pdf | 2026-08-11 |
| 64 | ASM (2027-2031) bases its social adjustment on the dual-eligible proportion. Its regulation has no CDI. | verified from primary source | "Social complex patient scoring adjustment component = 1.5 + 4 * associated dual proportion standardized score." | https://www.ecfr.gov/current/title-42/section-512.745 | eCFR as of 2026-12-28 |
| 65 | The ACCESS RFA, technical guide and FAQ contain no CDI. ACCESS has a rural add-on. | verified from primary source | "for rural beneficiaries in these tracks a fixed add-on payment amount is applied" | https://www.cms.gov/priorities/innovation/files/access-rfa.pdf | 2026-12-09 |
| 66 | The MAHA ELEVATE page, fact sheet, FAQ and narrative template contain no CDI. The funding notice was not read. | verified from primary source | "through cooperative agreements" (no CDI mention) | https://www.cms.gov/priorities/innovation/files/maha-elevate-fs.pdf | November 2026 |
| 67 | The EOM and Geo AHEAD payment documents contain no CDI. | verified from primary source | No CDI mention | https://www.cms.gov/priorities/innovation/media/document/eom-payment-methodology; https://www.cms.gov/priorities/innovation/files/geo-ahead-tech-specs-v1.pdf | EOM v7.0, PDF 2026-09; Geo AHEAD 2026-08-31 |
| 68 | Whether KCC uses the CDI. Only a fact sheet was read. | not verified | No mention in the fact sheet | https://www.cms.gov/priorities/innovation/files/kcc-model-fs-2026.pdf | PDF 2026-01-07 |
| 69 | The Medicare Advantage VBID model has ended. Its use of the ADI was not checked. | verified from primary source | "The Medicare Advantage (MA) Value-Based Insurance Design (VBID) Model terminated at the end of 2025." | https://www.cms.gov/priorities/innovation/innovation-models/vbid | Undated page, read 2026-12-30 |

Notes on the searches. For LEAD I searched the RFA, the financial methodology paper, both risk-adjustment documents, the quality methodology, fact sheets, slides, transcripts, the model page, the FAQ and the K-LEAD page for "depriv", "ADI", "CDI", "census", "socioeconomic", "population adjustment", "underserved", "social risk", "vulnerability index", "area-level" and "neighborhood". The only hits were unrelated (home-health eligibility wording and a mention of census data for community needs assessment). CMS's May 2026 comparison of ACO models (https://www.cms.gov/priorities/innovation/files/aco-model-comparison.pdf) lists only a prior savings adjustment under "Other Benchmark Adjustments" for LEAD. The same table describes the REACH population adjustment in MSSP wording and omits the CDI, so cite the REACH guide for that. In the current eCFR, "Community Deprivation Index" appears only in the TEAM and CJR-X rules and "Area Deprivation Index" only in 42 CFR 425.512 and 425.630.

## 4. Corrections to the brief and plan

### Brief

1. **Specification date and URL (3.2, 5, 6.1).** Cite the September 2026 version at `https://www.cms.gov/priorities/innovation/files/team-cdi-calc-specs.pdf`. The September 2025 version is available through the Wayback Machine. The 3.4 summary already matches the 2026 version, since PY2 and PY3 vintages first appear there.
2. **Vintages (3.4).** PY1-PY3 are correct. Add PY4 (2022-2026) and PY5 (2023-2027).
3. **Annual re-estimation of weights (A2).** "CMS re-estimates weights each year" is a reasonable inference from the specification. Word it that way.
4. **What the CDI changed (5).** Besides standardizing and adding uninsurance, the CDI redefined both education variables, updated the income-disparity brackets, replaced telephone access with internet access, re-estimated the weights and added shrinkage.
5. **REACH composite (5).** The score adds 50 points for full or partial dual eligibility or LIS. Upward adjustments start at the 70th percentile of the composite, with further steps at 80 and 90 and a deduction below 30. The PY2025-2026 composite uses the CDI.
6. **LEAD (5).** The absence of an area index is now confirmed by text search of the RFA and the November 2026 methodology.
7. **MSSP (5, RQ6).** The eCFR text is current and limits the criterion to PY2023-PY2025. Describe RQ6 as mirroring a former MSSP criterion. The one live MSSP use of ADI 85 is the top payment band for advance investment payments, a small program for new low-revenue ACOs, which ends after PY2027.
8. **"ADI through 2024" (1, 5).** This holds for ACO REACH. MSSP used the ADI in quality scoring through PY2025 and in advance investment payments through PY2027. TEAM adopted the ADI in rule in 2024 and never operated with it.
9. **VBID (5).** The model ended at the end of 2025.
10. **Cutoff direction (RQ2, A3).** These passages define `p_above` as rank >= c. For the CDI it must be > 80, which the plan already does.
11. **Only public specification (6.1).** Appendix C of the REACH guides and the SAS code are also public.
12. **No CMS contact needed (3.2, 11).** This holds for the REACH-era CDI. Open questions about TEAM production remain (section 7).

### A0 report and open questions

13. **Education (A0 7.1, OQ-A-CDI-SPEC).** There is no difference. The specification's "16+ years of schooling" uses B15003_022-025, bachelor's degree or higher, the same cells as the SAS code.
14. **Group quarters (A0 7.1, OQ-A-CDI-SPEC, OQ-A-CDI-GQ).** The difference is that the TEAM specification has no group-quarters rule and no suppression at all. The proxy for B09019 is needed only to carry the REACH-era rule forward.
15. **Sign convention (A0 7.1).** The specification states the direction: "A high score indicates an area with the higher deprivation relative to other areas."
16. **Log of income disparity (A0 7.1).** The 2026 text omits it. The 2025 version specified "Log {100 * [...]}".
17. **REACH bands (A0 7.4, OQ-A-CDI-CUTOFFS).** The bands are confirmed, but they apply to the composite score ranked within the aligned population, use >= at the lower bound, and end with 2026.
18. **Published coefficients (A1, "none were found").** Appendix C of both REACH guides lists 18 scoring coefficients. They differ from the A0 7.3 values (for example 0.201 against 0.109 for below 150% of poverty, and 0.028 against 0.069 for insurance, which the guide labels "Has insurance"). The A0 values match Table 1 of Robst et al. I could not explain the discrepancy.

### Plan

19. **Section 1** defines `p_above` generically as "at or above c". Section 3 and Amendment 4 correctly use > 80 for the CDI.
20. **Section 2.2.** The vintage mapping is correct. "Production vintage" could be read as production values; "the ACS vintage TEAM uses for PY2" is safer. The label "computed with the CMS-published code" is accurate and should add that the code is the REACH-era version.
21. **Section 4 sensitivities.** Drop "16+ years of schooling". Add the differences listed in section 5.2 below, especially scoring the suppressed block groups, replacing zero-denominator proportions, and the ratio formula for the unemployment margin of error. A3 reports that these sensitivities have not been run.

## 5. Specification differences

### 5.1 Items recorded in A0 7.1

| Item | REACH-era SAS code | TEAM specification, September 2026 | Finding |
|---|---|---|---|
| Plumbing | (B25016_007 + B25016_016) / B25016_001, occupied units | B25047_003 / B25047_001, all housing units including vacant | Difference confirmed |
| Internet | B28002_013 (no internet access) | B28002_003 + B28002_013 (adds dial-up only) | Difference confirmed |
| Education | B15003_002-016 and B15003_022-025 | Same cells | No difference; label only |
| Group quarters | Suppressed if B09019_026 / B09019_001 >= 0.3333 | No rule. Group quarters appear only in an appendix column describing table universes | Difference confirmed and broader than recorded |
| Income disparity, zero cells | Set to missing, then filled from tract, county or state | Zero numerator gets the minimum observed ratio; zero denominator gets the maximum | Difference confirmed |
| Income disparity, scale | 100 x ratio, shrunk, then natural log | Plain ratio; no multiplier or log mentioned | Unresolved; see 5.3 |
| PCA factors | One factor, no rotation, unweighted, fit on non-suppressed block groups | Number of factors, rotation and weighting not stated; one weight per component implies one factor | Not stated in the specification |
| Shrinkage | w = (1/S²)/(1/S² + 1/t²); t² = sum (X - Z)²/(b - 1); S = MOE/1.645; no shrinkage if S or t is missing or zero | Same formulas and same fallback | Formulas identical; inputs to t² differ (5.2) |

### 5.2 Other differences

- **Low-population block groups.** Both use fewer than 100 people (B01001) or fewer than 30 housing units (B25032). The SAS code gives them no rank. The specification flags them for replacement, excludes them from shrinkage, and says "all replaced values are included in the calculations." The natural reading is that every component of such a block group is replaced by the tract value and the block group is then scored and ranked. Step 5 speaks only of invalid values, so this is an interpretation.
- **Zero denominators.** The SAS code sets the proportion to 0 and includes that 0 in the tract variance. The specification flags the value, leaves it out of shrinkage and replaces it from a higher geography.
- **Definition of b.** The SAS code counts every block group in the tract, including suppressed ones and those with missing values. The specification says only "There are b census block groups" and excludes flagged values from the shrinkage calculation.
- **Margin of error for ratios.** The SAS code tries the proportion formula for every component and falls back to the ratio formula when the term under the root is not positive. The specification always uses the ratio formula for income disparity and unemployment. Unemployment moved to the ratio group in 2026.
- **Scale of percentages.** The specification multiplies by 100 and the SAS code uses proportions. This has no effect after standardization.
- **Open-ended medians.** The specification replaces "$250,000+" with $250,001. The SAS code has no explicit rule, so the treatment depends on how its input files encode such values.
- **Percentile assignment.** The SAS code uses `PROC RANK GROUPS=100` plus 1. The specification gives no formula.
- **Typo.** Both specification versions print "B11013_016" for the second one-parent cell. That cell does not exist; the 2025 description and the SAS code show it is B11003_016.
- **Matching cells.** Apart from plumbing and internet, all components use the same cells in both sources (reading the typo as B11003_016), including unemployment over the total labor force (B23025_002).

### 5.3 Changes between September 2025 and September 2026

- The sentence about an internally constructed codebase and the footnote citing the REACH guide were removed.
- Table 2 with all five vintages and an outputs table were added.
- The descriptive appendix column was dropped, and with it the only statement that income disparity is "Log {100 * [...]}". Neither version says whether the log comes before or after shrinkage.
- Unemployment moved from the proportion to the ratio margin-of-error formula.
- Invalid values are now "set to null" where the 2025 text said "set to 0".
- A closing paragraph on merging ranks to beneficiaries was added. It mentions the beneficiary's "census block group and zip code" without explaining the use of the zip code.

### 5.4 Gaps in the current specification

The specification does not cover: income disparity when both cells are zero; the margin of error and shrinkage for min/max-replaced income disparity, where Step 3 also says any zero denominator is flagged; whether the minimum and maximum are national; whether b excludes flagged values; the number of PCA factors; the ranking formula; whether Puerto Rico is in the ranking universe (the REACH file includes it); and what happens when a beneficiary has no block group.

## 6. Implications for the paper's framing

The core motivation holds. A mandatory Medicare model applies a hard cutoff at the 80th national percentile of the CDI through 2030, and CJR-X carries the same cutoff nationwide from 2028. CJR-X widens the relevance considerably, because TEAM covers only selected areas.

Describe the consequence precisely. Crossing the cutoff sets one binary covariate in a regression that adjusts episode target prices. It matters only for fee-for-service Medicare beneficiaries having one of five kinds of surgery who have neither LIS nor full Medicaid. The available evidence suggests an adjustment of a few percent of the target price, offset elsewhere through normalization. That is comparable to the 1.5-2% CMS discount, which is a fair way to convey scale if the secondary sourcing is stated. Population counts from ACS overstate the number of people whose payment could change, and the paper should keep its existing disclaimer on that point.

Use the current name, "beneficiary economic risk adjustment factor". "Social risk" is acceptable as general description.

The choice of primary specification deserves another look now that the CDI is the headline. The SAS code is the only implementation that can be validated, and the FY2026 rule promised the REACH method. The TEAM specification is nevertheless CMS's own description of TEAM production, and its differences go beyond two input definitions. The most defensible course is to run a combined TEAM-specification variant and report how much the above-80 set and the ambiguity estimates move. If the SAS version stays primary, say that it follows the public REACH-era code and that the TEAM specification departs from it in listed ways.

The secondary cutoffs at 70 and 90 have lost their policy anchor. They came from REACH composite bands that end with 2026. Present them as generic sensitivity points, consistent with the descriptive cutoff sweep in Amendment 4. No other model I found applies a fixed cutoff to the national CDI rank itself: GUIDE and REACH rank a composite within their own populations, Primary Care AHEAD ranks within its attributed population, and AHEAD hospital budgets use a continuous score. The paper should therefore attribute the > 80 rule to TEAM and CJR-X specifically.

The history is less tidy than "ADI through 2024, CDI since 2025". A more accurate account is that CMS began replacing the ADI with the CDI in 2025, that after 2026 the CDI operates in episode-based, condition-specific and state-based models, and that the main ACO programs are moving away from area deprivation indices (LEAD has none, and MSSP drops its last ADI use after 2027). CMS's own reasons for leaving the ADI, chiefly its lack of standardization, support the ADI-CDI comparison and H5.

Two further points from the rules are usable. CMS acknowledged that no consensus threshold exists, which motivates examining a range of cutoffs. In reply to commenters who raised rural areas, CMS promised to monitor the CDI's impact, which gives the rural-urban breakdown a direct audience. Annual updating of the ACS vintage means classification can also shift between performance years; the two vintages in the plan allow a descriptive comment on that.

If CJR-X is cited, note that it extends to U.S. territories, which bears on whether Puerto Rico belongs in the ranking universe.

## 7. Open items

- Actual CMS coefficients for the economic risk factor by episode type, and the provenance of the DataGen figures.
- The number or share of beneficiaries flagged through the CDI alone.
- Whether CMS will publish TEAM CDI values, and whether participants see CDI ranks or only the combined flag.
- Whether TEAM production follows the written specification where it departs from the SAS code, particularly for low-population and group-quarters block groups.
- Whether and when income disparity is logged in production, and the other gaps in section 5.4.
- Whether PCA weights are refit each year, and which CDI vintage is applied to baseline episodes.
- The role of the zip code in matching beneficiaries to a CDI rank, and the mismatch between "first day of the episode" in the regulation and the discharge date in the specification.
- Why the coefficients in REACH Appendix C differ from those produced by the public code.
- The ACS vintage and construction CJR-X will use.
- CDI cutoffs in IBH, primary confirmation for TMaH, and any use in KCC, the MAHA ELEVATE funding notice, or models I did not examine.
- The ADI version used by MSSP and whether VBID used the ADI.
