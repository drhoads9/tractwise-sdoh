# Checkpoint A: Data inventory and variable QA

Generated 2026-12-09 00:03 UTC by `tractwise inventory --acs-year 2024`
(tractwise 0.2.0, git `380c569`). Production vintage: **ACS 2020-2024 5-year estimates**
(`acs/acs5`, year 2024), 2020 census tract boundaries. Raw table SHA-256: `d705241c0a8db3c8...`
(data/interim/acs2024_5yr_tract_raw.parquet). No outcome data have been downloaded or opened.

## 1. Summary for the owner

- **Data layer works end to end.** 84,401 tracts (50 states + DC), 167 ACS cells with estimates and MOEs
  (334 fields), fetched in one national pull with a hashed response cache.
- **All registry cells pass the label assertion for 2020-2024**, but only after correcting three Appendix B keyword
  strings whose cell codes were right (section 3.2).
- **The legacy implementation was wrong in many places**, mostly silently (section 4). The B08303 travel-time cells
  were wrong, as the spec suspected. The `B22010`-versus-`B22003` SNAP question is resolved in favor of `B22003`.
  The four `O` social-support variables were resolved from the legacy *intent*; the elderly-living-alone numerator
  needed a correction you confirmed.
- **Exclusion rule (your decision on OQ-EXCL-1):** complete-case within each domain; the composite needs all three domains.
  1,490 tracts (1.77%) are left out of the composite; 423 of them are blocked only by the income/employment domain
  (almost all by a suppressed median household income) and still get housing and transportation scores. The left-out populated tracts are small, higher-poverty and more rural
  (section 10). This is non-random and is a limitation.
- **Median household income is the weakest core variable:** top-coded at 250,001 and null in 1,488 tracts.
- **Variance replicate tables cannot cover everything:** 10 of 28 registry tables (including core `HOU_PLUMB`,
  `HOU_KITCH`, `TRN_NOVEH`) have no tract-level replicates, so Phase 2 will default to approximation formulas.
- **Items that need your decision are listed in section 13** (and in `docs/open_questions.md`).

## 2. Scope and provenance

| Item | Value |
|---|---|
| API | `https://api.census.gov/data/2024/acs/acs5` (key supplied via `CENSUS_API_KEY`, never stored) |
| Geography | Tracts, 50 states + DC (Puerto Rico excluded) |
| Fields | Estimate (E) and 90% margin of error (M) for every registry cell |
| Cache | `data/raw/acs/2024/` (one JSON per state and variable batch); URL (key redacted), time, bytes, SHA-256 in `data/raw/manifest.jsonl`; summary in `docs/data_manifest.md` |
| RUCA | USDA ERS 2020 tract file, `data/raw/ruca/ruca2020_tracts.csv` (SHA-256 `e056ee1bcf387e39...`) |
| Sentinels | Cleaned from all E and M fields (section 6) |

## 3. Variable registry and label assertion (ACS 2020-2024)

**Result:** 225 of 225 cell checks pass (165 distinct registry cells plus the
consistency-check cells). Every numerator and denominator cell exists, has a published MOE twin, and its live
Census label satisfies the registry expectations. The label assertion is the gate for `tractwise fetch`: any failure
stops the build and writes the failing cell to `docs/open_questions.md`.

**Interpretation of `expected_label_contains` (agent decision).** Spec 5.3 says each registry cell must contain all
of its keywords, but several Appendix B keyword lists mix numerator and denominator concepts (for example
`INC_UNEMP`: "Unemployed" and "Civilian labor force"). The registry therefore applies `expected_label_contains` to
numerator cells and uses a separate `denominator_label_contains` list for denominators (default: "Total").

### 3.1 Registry (explicit cell lists)

| ID | Domain | Role | Status | Kind | Orient. | Numerator | Denominator |
|---|---|---|---|---|---|---|---|
| `AUX_POP` | aux | aux | C | ratio | context | `B01001_001E` | n/a |
| `INC_UNEMP` | income_employment | core | C | proportion | + | `B23025_005E` | `B23025_003E` |
| `INC_MEDHHI_INV` | income_employment | core | C | median | inv | `B19013_001E` | n/a |
| `INC_POV` | income_employment | core | C | proportion | + | `B17001_002E` | `B17001_001E` |
| `INC_LTHS` | income_employment | candidate | V | proportion | + | `B15003_002E`-`_016E` (15) | `B15003_001E` |
| `INC_UNINS` | income_employment | candidate | V | proportion | + | `B27001_005E`, `B27001_008E`, `B27001_011E`, `B27001_014E`, `B27001_017E`, `B27001_020E`, `B27001_023E`, `B27001_026E`, `B27001_029E`, `B27001_033E`, `B27001_036E`, `B27001_039E`, `B27001_042E`, `B27001_045E`, `B27001_048E`, `B27001_051E`, `B27001_054E`, `B27001_057E` | `B27001_001E` |
| `INC_PUBASST` | income_employment | candidate | V | proportion | + | `B19057_002E` | `B19057_001E` |
| `INC_GINI` | income_employment | candidate | C | median | + | `B19083_001E` | n/a |
| `HOU_PLUMB` | housing | core | V | proportion | + | `B25047_003E` | `B25047_001E` |
| `HOU_KITCH` | housing | core | V | proportion | + | `B25051_003E` | `B25051_001E` |
| `HOU_MOBILE` | housing | core | C | proportion | + | `B25024_010E` | `B25024_001E` |
| `HOU_CROWD` | housing | core | V | proportion | + | `B25014_005E`, `B25014_006E`, `B25014_007E`, `B25014_011E`, `B25014_012E`, `B25014_013E` | `B25014_001E` |
| `HOU_RENT50` | housing | candidate | V | proportion | + | `B25070_010E` | `B25070_001E` minus `B25070_011E` |
| `HOU_OWN50` | housing | candidate | V | proportion | + | `B25091_011E`, `B25091_022E` | `B25091_001E` minus `B25091_012E`, `B25091_023E` |
| `HOU_PRE1980` | housing | candidate | V | proportion | + | `B25034_007E`-`_011E` (5) | `B25034_001E` |
| `HOU_VACANT` | housing | candidate | C | proportion | + | `B25002_003E` | `B25002_001E` |
| `TRN_LONG45` | transportation | core | V | proportion | + | `B08303_011E` | `B08303_001E` |
| `TRN_LONG60` | transportation | core | V | proportion | + | `B08303_012E`, `B08303_013E` | `B08303_001E` |
| `TRN_NOVEH` | transportation | core | C | proportion | + | `B08201_002E` | `B08201_001E` |
| `TRN_TRANSIT` | transportation | context | C | proportion | context | `B08301_010E` | `B08301_001E` |
| `TRN_MEANTT` | transportation | candidate | V | ratio | + | `B08013_001E` | `B08301_001E` minus `B08301_021E` |
| `TRN_ZV_ALT` | transportation | context | V | proportion | context | `B08141_017E`, `B08141_022E`, `B08141_032E` | `B08141_002E` |
| `TRN_ZV_ALT_POOLED` | transportation | context | V | proportion | context | `B08141_017E`, `B08141_022E`, `B08141_027E`, `B08141_032E` | `B08141_002E` |
| `TRN_VEH_PER_WORKER` | transportation | candidate | V | proportion | + | `B08203_014E`, `B08203_020E`, `B08203_021E`, `B08203_026E`, `B08203_027E`, `B08203_028E` | `B08203_001E` minus `B08203_007E` |
| `TRN_VEH_PER_WORKER_UB` | transportation | context | V | proportion | + | `B08203_014E`, `B08203_020E`, `B08203_021E`, `B08203_026E`-`_029E` (4) | `B08203_001E` minus `B08203_007E` |
| `SUP_LIVALONE` | social_support | exploratory | C | proportion | + | `B11001_008E` | `B11001_001E` |
| `SUP_SINGLEPAR` | social_support | exploratory | O | proportion | + | `B11003_010E`, `B11003_016E` | `B11003_001E` |
| `SUP_SINGLEPAR_KIDS` | social_support | variant | O | proportion | + | `B11003_010E`, `B11003_016E` | `B11003_003E`, `B11003_010E`, `B11003_016E` |
| `SUP_DISAB` | social_support | exploratory | O | proportion | + | `C18108_003E`, `C18108_004E`, `C18108_007E`, `C18108_008E`, `C18108_011E`, `C18108_012E` | `C18108_001E` |
| `SUP_LEP` | social_support | exploratory | O | proportion | + | `B16004_006E`, `B16004_007E`, `B16004_008E`, `B16004_011E`, `B16004_012E`, `B16004_013E`, `B16004_016E`, `B16004_017E`, `B16004_018E`, `B16004_021E`, `B16004_022E`, `B16004_023E`, `B16004_028E`, `B16004_029E`, `B16004_030E`, `B16004_033E`, `B16004_034E`, `B16004_035E`, `B16004_038E`, `B16004_039E`, `B16004_040E`, `B16004_043E`, `B16004_044E`, `B16004_045E`, `B16004_050E`, `B16004_051E`, `B16004_052E`, `B16004_055E`, `B16004_056E`, `B16004_057E`, `B16004_060E`, `B16004_061E`, `B16004_062E`, `B16004_065E`, `B16004_066E`, `B16004_067E` | `B16004_001E` |
| `SUP_LEP_STRICT` | social_support | variant | O | proportion | + | `B16004_007E`, `B16004_008E`, `B16004_012E`, `B16004_013E`, `B16004_017E`, `B16004_018E`, `B16004_022E`, `B16004_023E`, `B16004_029E`, `B16004_030E`, `B16004_034E`, `B16004_035E`, `B16004_039E`, `B16004_040E`, `B16004_044E`, `B16004_045E`, `B16004_051E`, `B16004_052E`, `B16004_056E`, `B16004_057E`, `B16004_061E`, `B16004_062E`, `B16004_066E`, `B16004_067E` | `B16004_001E` |
| `SUP_ELDALONE` | social_support | exploratory | O | ratio | + | `B11010_005E`, `B11010_012E` | `B01001_020E`-`_025E` (6), `B01001_044E`-`_049E` (6) |
| `SUP_ELDALONE_HH` | social_support | variant | O | proportion | + | `B11010_005E`, `B11010_012E` | `B11001_001E` |
| `FOOD_SNAP` | food_access | exploratory | V | proportion | + | `B22003_002E` | `B22003_001E` |
| `FOOD_SNAP_POVSHARE` | food_access | exploratory | V | proportion | context | `B22003_003E` | `B22003_003E`, `B22003_006E` |
| `FOOD_SNAP_GAP` | food_access | exploratory | V | proportion | context | `B22003_006E` | `B22003_003E`, `B22003_006E` |
| `FOOD_SNAP_NET_POV` | food_access | exploratory | V | derived | + | (derived) | n/a |

### 3.2 Appendix B label strings that do not match the live Census labels

Three literal strings from Appendix B fail against 2024 labels. In each case the **cell code was right and the
keyword was stale or wrong**; no cell was substituted. The registry carries the literal spec string
(`spec_expected_label_contains`, reported, non-gating) next to the corrected keyword. The owner confirmed all three
(OQ-LABEL-1, OQ-LABEL-2). `SUP_DISAB` and `SUP_LEP` were also checked against the Census 2024 Table Shells, Subject
Definitions, and independent tables (`B18101`, `S1601`); the counts match nationally and in every Delaware tract (see
`docs/design_notes.md`).

| ID | Appendix B expected | Actual 2024 label (first numerator cell) | Spec string passes? | Resolution |
|---|---|---|---|---|
| `TRN_TRANSIT` | "Public transportation (excluding taxicab)" | Estimate!!Total:!!Public transportation: | no | Appendix B expects "Public transportation (excluding taxicab)". The 2024 label is "Public transportation:" with Bus / Subway or elevated rail / Long-distance train or commuter rail / Light rail / Ferryboat sub-cells. Taxi was already a separate cell in 2023 (B08301_016E, "Taxicab"); in 2024 it became "Taxi or ride-hailing services". Cell code unchanged; keyword relaxed. Owner confirmed 2026-11-01 (OQ-LABEL-1). Census Subject Definitions 2024 (Means of Transportation to Work): since 2004 "Public transportation" excludes taxicab; in 2024 only the taxicab category was relabelled. |
| `SUP_DISAB` | "With a disability" | Estimate!!Total:!!Under 18 years:!!With one type of disability | no | The literal string "With a disability" does not occur in C18108 labels; the table splits "With one type of disability" and "With two or more types of disability" (OQ-LABEL-2). The legacy pattern "With a disability" matched zero cells. Owner confirmed 2026-11-01. Verified against the Census 2024 5-year Table Shells (the six cells are exactly the C18108 lines labelled "With ..."; universe civilian noninstitutionalized population) and against B18101, whose "With a disability" cells (the literal spec string) sum to the same count: 43,869,797 nationally and identical in all 262 Delaware tracts. |
| `SUP_LEP` | "Speak English less than" | Estimate!!Total:!!5 to 17 years:!!Speak Spanish:!!Speak English "well" | no | B16004 labels are Speak English "very well" / "well" / "not well" / "not at all"; the string "Speak English less than" never occurs (OQ-LABEL-2). The legacy pattern selected the "very well" cells, i.e. the English-proficient population (inverse of the intended measure). Owner confirmed 2026-11-01. Verified against the Census 2024 Subject Definitions (the "Well", "Not well" and "Not at all" answers are "less than 'very well'"), the 5-year Table Shells (the 36 cells are exactly the B16004 lines with those labels), and the Census subject table S1601_C05_001E ("Speak English less than 'very well'"), which equals the registry numerator: 27,139,643 nationally and identical in all 262 Delaware tracts. |

### 3.3 Full cell-level label table (actual labels retrieved)

| ID | Role | Cell | Actual Census label (2024) | Assertion |
|---|---|---|---|---|
| `AUX_POP` | numerator | `B01001_001E` | Estimate!!Total: | pass |
| `INC_UNEMP` | numerator | `B23025_005E` | Estimate!!Total:!!In labor force:!!Civilian labor force:!!Unemployed | pass |
| `INC_UNEMP` | denominator | `B23025_003E` | Estimate!!Total:!!In labor force:!!Civilian labor force: | pass |
| `INC_MEDHHI_INV` | numerator | `B19013_001E` | Estimate!!Median household income in the past 12 months (in 2024 inflation-adjusted dollars) | pass |
| `INC_POV` | numerator | `B17001_002E` | Estimate!!Total:!!Income in the past 12 months below poverty level: | pass |
| `INC_POV` | denominator | `B17001_001E` | Estimate!!Total: | pass |
| `INC_LTHS` | numerator | `B15003_002E` | Estimate!!Total:!!No schooling completed | pass |
| `INC_LTHS` | numerator | `B15003_003E` | Estimate!!Total:!!Nursery school | pass |
| `INC_LTHS` | numerator | `B15003_004E` | Estimate!!Total:!!Kindergarten | pass |
| `INC_LTHS` | numerator | `B15003_005E` | Estimate!!Total:!!1st grade | pass |
| `INC_LTHS` | numerator | `B15003_006E` | Estimate!!Total:!!2nd grade | pass |
| `INC_LTHS` | numerator | `B15003_007E` | Estimate!!Total:!!3rd grade | pass |
| `INC_LTHS` | numerator | `B15003_008E` | Estimate!!Total:!!4th grade | pass |
| `INC_LTHS` | numerator | `B15003_009E` | Estimate!!Total:!!5th grade | pass |
| `INC_LTHS` | numerator | `B15003_010E` | Estimate!!Total:!!6th grade | pass |
| `INC_LTHS` | numerator | `B15003_011E` | Estimate!!Total:!!7th grade | pass |
| `INC_LTHS` | numerator | `B15003_012E` | Estimate!!Total:!!8th grade | pass |
| `INC_LTHS` | numerator | `B15003_013E` | Estimate!!Total:!!9th grade | pass |
| `INC_LTHS` | numerator | `B15003_014E` | Estimate!!Total:!!10th grade | pass |
| `INC_LTHS` | numerator | `B15003_015E` | Estimate!!Total:!!11th grade | pass |
| `INC_LTHS` | numerator | `B15003_016E` | Estimate!!Total:!!12th grade, no diploma | pass |
| `INC_LTHS` | denominator | `B15003_001E` | Estimate!!Total: | pass |
| `INC_UNINS` | numerator | `B27001_005E` | Estimate!!Total:!!Male:!!Under 6 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_008E` | Estimate!!Total:!!Male:!!6 to 18 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_011E` | Estimate!!Total:!!Male:!!19 to 25 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_014E` | Estimate!!Total:!!Male:!!26 to 34 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_017E` | Estimate!!Total:!!Male:!!35 to 44 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_020E` | Estimate!!Total:!!Male:!!45 to 54 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_023E` | Estimate!!Total:!!Male:!!55 to 64 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_026E` | Estimate!!Total:!!Male:!!65 to 74 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_029E` | Estimate!!Total:!!Male:!!75 years and over:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_033E` | Estimate!!Total:!!Female:!!Under 6 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_036E` | Estimate!!Total:!!Female:!!6 to 18 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_039E` | Estimate!!Total:!!Female:!!19 to 25 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_042E` | Estimate!!Total:!!Female:!!26 to 34 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_045E` | Estimate!!Total:!!Female:!!35 to 44 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_048E` | Estimate!!Total:!!Female:!!45 to 54 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_051E` | Estimate!!Total:!!Female:!!55 to 64 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_054E` | Estimate!!Total:!!Female:!!65 to 74 years:!!No health insurance coverage | pass |
| `INC_UNINS` | numerator | `B27001_057E` | Estimate!!Total:!!Female:!!75 years and over:!!No health insurance coverage | pass |
| `INC_UNINS` | denominator | `B27001_001E` | Estimate!!Total: | pass |
| `INC_PUBASST` | numerator | `B19057_002E` | Estimate!!Total:!!With public assistance income | pass |
| `INC_PUBASST` | denominator | `B19057_001E` | Estimate!!Total: | pass |
| `INC_GINI` | numerator | `B19083_001E` | Estimate!!Gini Index | pass |
| `HOU_PLUMB` | numerator | `B25047_003E` | Estimate!!Total:!!Lacking complete plumbing facilities | pass |
| `HOU_PLUMB` | denominator | `B25047_001E` | Estimate!!Total: | pass |
| `HOU_KITCH` | numerator | `B25051_003E` | Estimate!!Total:!!Lacking complete kitchen facilities | pass |
| `HOU_KITCH` | denominator | `B25051_001E` | Estimate!!Total: | pass |
| `HOU_MOBILE` | numerator | `B25024_010E` | Estimate!!Total:!!Mobile home | pass |
| `HOU_MOBILE` | denominator | `B25024_001E` | Estimate!!Total: | pass |
| `HOU_CROWD` | numerator | `B25014_005E` | Estimate!!Total:!!Owner occupied:!!1.01 to 1.50 occupants per room | pass |
| `HOU_CROWD` | numerator | `B25014_006E` | Estimate!!Total:!!Owner occupied:!!1.51 to 2.00 occupants per room | pass |
| `HOU_CROWD` | numerator | `B25014_007E` | Estimate!!Total:!!Owner occupied:!!2.01 or more occupants per room | pass |
| `HOU_CROWD` | numerator | `B25014_011E` | Estimate!!Total:!!Renter occupied:!!1.01 to 1.50 occupants per room | pass |
| `HOU_CROWD` | numerator | `B25014_012E` | Estimate!!Total:!!Renter occupied:!!1.51 to 2.00 occupants per room | pass |
| `HOU_CROWD` | numerator | `B25014_013E` | Estimate!!Total:!!Renter occupied:!!2.01 or more occupants per room | pass |
| `HOU_CROWD` | denominator | `B25014_001E` | Estimate!!Total: | pass |
| `HOU_RENT50` | numerator | `B25070_010E` | Estimate!!Total:!!50.0 percent or more | pass |
| `HOU_RENT50` | denominator | `B25070_001E` | Estimate!!Total: | pass |
| `HOU_RENT50` | denominator_subtract | `B25070_011E` | Estimate!!Total:!!Not computed | pass |
| `HOU_OWN50` | numerator | `B25091_011E` | Estimate!!Total:!!Housing units with a mortgage:!!50.0 percent or more | pass |
| `HOU_OWN50` | numerator | `B25091_022E` | Estimate!!Total:!!Housing units without a mortgage:!!50.0 percent or more | pass |
| `HOU_OWN50` | denominator | `B25091_001E` | Estimate!!Total: | pass |
| `HOU_OWN50` | denominator_subtract | `B25091_012E` | Estimate!!Total:!!Housing units with a mortgage:!!Not computed | pass |
| `HOU_OWN50` | denominator_subtract | `B25091_023E` | Estimate!!Total:!!Housing units without a mortgage:!!Not computed | pass |
| `HOU_PRE1980` | numerator | `B25034_007E` | Estimate!!Total:!!Built 1970 to 1979 | pass |
| `HOU_PRE1980` | numerator | `B25034_008E` | Estimate!!Total:!!Built 1960 to 1969 | pass |
| `HOU_PRE1980` | numerator | `B25034_009E` | Estimate!!Total:!!Built 1950 to 1959 | pass |
| `HOU_PRE1980` | numerator | `B25034_010E` | Estimate!!Total:!!Built 1940 to 1949 | pass |
| `HOU_PRE1980` | numerator | `B25034_011E` | Estimate!!Total:!!Built 1939 or earlier | pass |
| `HOU_PRE1980` | denominator | `B25034_001E` | Estimate!!Total: | pass |
| `HOU_VACANT` | numerator | `B25002_003E` | Estimate!!Total:!!Vacant | pass |
| `HOU_VACANT` | denominator | `B25002_001E` | Estimate!!Total: | pass |
| `TRN_LONG45` | numerator | `B08303_011E` | Estimate!!Total:!!45 to 59 minutes | pass |
| `TRN_LONG45` | denominator | `B08303_001E` | Estimate!!Total: | pass |
| `TRN_LONG60` | numerator | `B08303_012E` | Estimate!!Total:!!60 to 89 minutes | pass |
| `TRN_LONG60` | numerator | `B08303_013E` | Estimate!!Total:!!90 or more minutes | pass |
| `TRN_LONG60` | denominator | `B08303_001E` | Estimate!!Total: | pass |
| `TRN_NOVEH` | numerator | `B08201_002E` | Estimate!!Total:!!No vehicle available | pass |
| `TRN_NOVEH` | denominator | `B08201_001E` | Estimate!!Total: | pass |
| `TRN_TRANSIT` | numerator | `B08301_010E` | Estimate!!Total:!!Public transportation: | pass |
| `TRN_TRANSIT` | denominator | `B08301_001E` | Estimate!!Total: | pass |
| `TRN_MEANTT` | numerator | `B08013_001E` | Estimate!!Aggregate travel time to work (in minutes): | pass |
| `TRN_MEANTT` | denominator | `B08301_001E` | Estimate!!Total: | pass |
| `TRN_MEANTT` | denominator_subtract | `B08301_021E` | Estimate!!Total:!!Worked from home | pass |
| `TRN_ZV_ALT` | numerator | `B08141_017E` | Estimate!!Total:!!Public transportation:!!No vehicle available | pass |
| `TRN_ZV_ALT` | numerator | `B08141_022E` | Estimate!!Total:!!Walked:!!No vehicle available | pass |
| `TRN_ZV_ALT` | numerator | `B08141_032E` | Estimate!!Total:!!Worked from home:!!No vehicle available | pass |
| `TRN_ZV_ALT` | denominator | `B08141_002E` | Estimate!!Total:!!No vehicle available | pass |
| `TRN_ZV_ALT_POOLED` | numerator | `B08141_017E` | Estimate!!Total:!!Public transportation:!!No vehicle available | pass |
| `TRN_ZV_ALT_POOLED` | numerator | `B08141_022E` | Estimate!!Total:!!Walked:!!No vehicle available | pass |
| `TRN_ZV_ALT_POOLED` | numerator | `B08141_027E` | Estimate!!Total:!!Taxi or ride-hailing services, motorcycle, bicycle, or other means:!!No vehicle available | pass |
| `TRN_ZV_ALT_POOLED` | numerator | `B08141_032E` | Estimate!!Total:!!Worked from home:!!No vehicle available | pass |
| `TRN_ZV_ALT_POOLED` | denominator | `B08141_002E` | Estimate!!Total:!!No vehicle available | pass |
| `TRN_VEH_PER_WORKER` | numerator | `B08203_014E` | Estimate!!Total:!!1 worker:!!No vehicle available | pass |
| `TRN_VEH_PER_WORKER` | numerator | `B08203_020E` | Estimate!!Total:!!2 workers:!!No vehicle available | pass |
| `TRN_VEH_PER_WORKER` | numerator | `B08203_021E` | Estimate!!Total:!!2 workers:!!1 vehicle available | pass |
| `TRN_VEH_PER_WORKER` | numerator | `B08203_026E` | Estimate!!Total:!!3 or more workers:!!No vehicle available | pass |
| `TRN_VEH_PER_WORKER` | numerator | `B08203_027E` | Estimate!!Total:!!3 or more workers:!!1 vehicle available | pass |
| `TRN_VEH_PER_WORKER` | numerator | `B08203_028E` | Estimate!!Total:!!3 or more workers:!!2 vehicles available | pass |
| `TRN_VEH_PER_WORKER` | denominator | `B08203_001E` | Estimate!!Total: | pass |
| `TRN_VEH_PER_WORKER` | denominator_subtract | `B08203_007E` | Estimate!!Total:!!No workers: | pass |
| `TRN_VEH_PER_WORKER_UB` | numerator | `B08203_014E` | Estimate!!Total:!!1 worker:!!No vehicle available | pass |
| `TRN_VEH_PER_WORKER_UB` | numerator | `B08203_020E` | Estimate!!Total:!!2 workers:!!No vehicle available | pass |
| `TRN_VEH_PER_WORKER_UB` | numerator | `B08203_021E` | Estimate!!Total:!!2 workers:!!1 vehicle available | pass |
| `TRN_VEH_PER_WORKER_UB` | numerator | `B08203_026E` | Estimate!!Total:!!3 or more workers:!!No vehicle available | pass |
| `TRN_VEH_PER_WORKER_UB` | numerator | `B08203_027E` | Estimate!!Total:!!3 or more workers:!!1 vehicle available | pass |
| `TRN_VEH_PER_WORKER_UB` | numerator | `B08203_028E` | Estimate!!Total:!!3 or more workers:!!2 vehicles available | pass |
| `TRN_VEH_PER_WORKER_UB` | numerator | `B08203_029E` | Estimate!!Total:!!3 or more workers:!!3 vehicles available | pass |
| `TRN_VEH_PER_WORKER_UB` | denominator | `B08203_001E` | Estimate!!Total: | pass |
| `TRN_VEH_PER_WORKER_UB` | denominator_subtract | `B08203_007E` | Estimate!!Total:!!No workers: | pass |
| `SUP_LIVALONE` | numerator | `B11001_008E` | Estimate!!Total:!!Nonfamily households:!!Householder living alone | pass |
| `SUP_LIVALONE` | denominator | `B11001_001E` | Estimate!!Total: | pass |
| `SUP_SINGLEPAR` | numerator | `B11003_010E` | Estimate!!Total:!!Other family:!!Male householder, no spouse present:!!With own children of the householder under 18 years: | pass |
| `SUP_SINGLEPAR` | numerator | `B11003_016E` | Estimate!!Total:!!Other family:!!Female householder, no spouse present:!!With own children of the householder under 18 years: | pass |
| `SUP_SINGLEPAR` | denominator | `B11003_001E` | Estimate!!Total: | pass |
| `SUP_SINGLEPAR_KIDS` | numerator | `B11003_010E` | Estimate!!Total:!!Other family:!!Male householder, no spouse present:!!With own children of the householder under 18 years: | pass |
| `SUP_SINGLEPAR_KIDS` | numerator | `B11003_016E` | Estimate!!Total:!!Other family:!!Female householder, no spouse present:!!With own children of the householder under 18 years: | pass |
| `SUP_SINGLEPAR_KIDS` | denominator | `B11003_003E` | Estimate!!Total:!!Married-couple family:!!With own children of the householder under 18 years: | pass |
| `SUP_SINGLEPAR_KIDS` | denominator | `B11003_010E` | Estimate!!Total:!!Other family:!!Male householder, no spouse present:!!With own children of the householder under 18 years: | pass |
| `SUP_SINGLEPAR_KIDS` | denominator | `B11003_016E` | Estimate!!Total:!!Other family:!!Female householder, no spouse present:!!With own children of the householder under 18 years: | pass |
| `SUP_DISAB` | numerator | `C18108_003E` | Estimate!!Total:!!Under 18 years:!!With one type of disability | pass |
| `SUP_DISAB` | numerator | `C18108_004E` | Estimate!!Total:!!Under 18 years:!!With two or more types of disability | pass |
| `SUP_DISAB` | numerator | `C18108_007E` | Estimate!!Total:!!18 to 64 years:!!With one type of disability | pass |
| `SUP_DISAB` | numerator | `C18108_008E` | Estimate!!Total:!!18 to 64 years:!!With two or more types of disability | pass |
| `SUP_DISAB` | numerator | `C18108_011E` | Estimate!!Total:!!65 years and over:!!With one type of disability | pass |
| `SUP_DISAB` | numerator | `C18108_012E` | Estimate!!Total:!!65 years and over:!!With two or more types of disability | pass |
| `SUP_DISAB` | denominator | `C18108_001E` | Estimate!!Total: | pass |
| `SUP_LEP` | numerator | `B16004_006E` | Estimate!!Total:!!5 to 17 years:!!Speak Spanish:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_007E` | Estimate!!Total:!!5 to 17 years:!!Speak Spanish:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_008E` | Estimate!!Total:!!5 to 17 years:!!Speak Spanish:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_011E` | Estimate!!Total:!!5 to 17 years:!!Speak other Indo-European languages:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_012E` | Estimate!!Total:!!5 to 17 years:!!Speak other Indo-European languages:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_013E` | Estimate!!Total:!!5 to 17 years:!!Speak other Indo-European languages:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_016E` | Estimate!!Total:!!5 to 17 years:!!Speak Asian and Pacific Island languages:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_017E` | Estimate!!Total:!!5 to 17 years:!!Speak Asian and Pacific Island languages:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_018E` | Estimate!!Total:!!5 to 17 years:!!Speak Asian and Pacific Island languages:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_021E` | Estimate!!Total:!!5 to 17 years:!!Speak other languages:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_022E` | Estimate!!Total:!!5 to 17 years:!!Speak other languages:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_023E` | Estimate!!Total:!!5 to 17 years:!!Speak other languages:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_028E` | Estimate!!Total:!!18 to 64 years:!!Speak Spanish:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_029E` | Estimate!!Total:!!18 to 64 years:!!Speak Spanish:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_030E` | Estimate!!Total:!!18 to 64 years:!!Speak Spanish:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_033E` | Estimate!!Total:!!18 to 64 years:!!Speak other Indo-European languages:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_034E` | Estimate!!Total:!!18 to 64 years:!!Speak other Indo-European languages:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_035E` | Estimate!!Total:!!18 to 64 years:!!Speak other Indo-European languages:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_038E` | Estimate!!Total:!!18 to 64 years:!!Speak Asian and Pacific Island languages:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_039E` | Estimate!!Total:!!18 to 64 years:!!Speak Asian and Pacific Island languages:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_040E` | Estimate!!Total:!!18 to 64 years:!!Speak Asian and Pacific Island languages:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_043E` | Estimate!!Total:!!18 to 64 years:!!Speak other languages:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_044E` | Estimate!!Total:!!18 to 64 years:!!Speak other languages:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_045E` | Estimate!!Total:!!18 to 64 years:!!Speak other languages:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_050E` | Estimate!!Total:!!65 years and over:!!Speak Spanish:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_051E` | Estimate!!Total:!!65 years and over:!!Speak Spanish:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_052E` | Estimate!!Total:!!65 years and over:!!Speak Spanish:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_055E` | Estimate!!Total:!!65 years and over:!!Speak other Indo-European languages:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_056E` | Estimate!!Total:!!65 years and over:!!Speak other Indo-European languages:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_057E` | Estimate!!Total:!!65 years and over:!!Speak other Indo-European languages:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_060E` | Estimate!!Total:!!65 years and over:!!Speak Asian and Pacific Island languages:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_061E` | Estimate!!Total:!!65 years and over:!!Speak Asian and Pacific Island languages:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_062E` | Estimate!!Total:!!65 years and over:!!Speak Asian and Pacific Island languages:!!Speak English "not at all" | pass |
| `SUP_LEP` | numerator | `B16004_065E` | Estimate!!Total:!!65 years and over:!!Speak other languages:!!Speak English "well" | pass |
| `SUP_LEP` | numerator | `B16004_066E` | Estimate!!Total:!!65 years and over:!!Speak other languages:!!Speak English "not well" | pass |
| `SUP_LEP` | numerator | `B16004_067E` | Estimate!!Total:!!65 years and over:!!Speak other languages:!!Speak English "not at all" | pass |
| `SUP_LEP` | denominator | `B16004_001E` | Estimate!!Total: | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_007E` | Estimate!!Total:!!5 to 17 years:!!Speak Spanish:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_008E` | Estimate!!Total:!!5 to 17 years:!!Speak Spanish:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_012E` | Estimate!!Total:!!5 to 17 years:!!Speak other Indo-European languages:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_013E` | Estimate!!Total:!!5 to 17 years:!!Speak other Indo-European languages:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_017E` | Estimate!!Total:!!5 to 17 years:!!Speak Asian and Pacific Island languages:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_018E` | Estimate!!Total:!!5 to 17 years:!!Speak Asian and Pacific Island languages:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_022E` | Estimate!!Total:!!5 to 17 years:!!Speak other languages:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_023E` | Estimate!!Total:!!5 to 17 years:!!Speak other languages:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_029E` | Estimate!!Total:!!18 to 64 years:!!Speak Spanish:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_030E` | Estimate!!Total:!!18 to 64 years:!!Speak Spanish:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_034E` | Estimate!!Total:!!18 to 64 years:!!Speak other Indo-European languages:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_035E` | Estimate!!Total:!!18 to 64 years:!!Speak other Indo-European languages:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_039E` | Estimate!!Total:!!18 to 64 years:!!Speak Asian and Pacific Island languages:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_040E` | Estimate!!Total:!!18 to 64 years:!!Speak Asian and Pacific Island languages:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_044E` | Estimate!!Total:!!18 to 64 years:!!Speak other languages:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_045E` | Estimate!!Total:!!18 to 64 years:!!Speak other languages:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_051E` | Estimate!!Total:!!65 years and over:!!Speak Spanish:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_052E` | Estimate!!Total:!!65 years and over:!!Speak Spanish:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_056E` | Estimate!!Total:!!65 years and over:!!Speak other Indo-European languages:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_057E` | Estimate!!Total:!!65 years and over:!!Speak other Indo-European languages:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_061E` | Estimate!!Total:!!65 years and over:!!Speak Asian and Pacific Island languages:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_062E` | Estimate!!Total:!!65 years and over:!!Speak Asian and Pacific Island languages:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_066E` | Estimate!!Total:!!65 years and over:!!Speak other languages:!!Speak English "not well" | pass |
| `SUP_LEP_STRICT` | numerator | `B16004_067E` | Estimate!!Total:!!65 years and over:!!Speak other languages:!!Speak English "not at all" | pass |
| `SUP_LEP_STRICT` | denominator | `B16004_001E` | Estimate!!Total: | pass |
| `SUP_ELDALONE` | numerator | `B11010_005E` | Estimate!!Total:!!Male householder:!!Living alone:!!Householder 65 years and over | pass |
| `SUP_ELDALONE` | numerator | `B11010_012E` | Estimate!!Total:!!Female householder:!!Living alone:!!Householder 65 years and over | pass |
| `SUP_ELDALONE` | denominator | `B01001_020E` | Estimate!!Total:!!Male:!!65 and 66 years | pass |
| `SUP_ELDALONE` | denominator | `B01001_021E` | Estimate!!Total:!!Male:!!67 to 69 years | pass |
| `SUP_ELDALONE` | denominator | `B01001_022E` | Estimate!!Total:!!Male:!!70 to 74 years | pass |
| `SUP_ELDALONE` | denominator | `B01001_023E` | Estimate!!Total:!!Male:!!75 to 79 years | pass |
| `SUP_ELDALONE` | denominator | `B01001_024E` | Estimate!!Total:!!Male:!!80 to 84 years | pass |
| `SUP_ELDALONE` | denominator | `B01001_025E` | Estimate!!Total:!!Male:!!85 years and over | pass |
| `SUP_ELDALONE` | denominator | `B01001_044E` | Estimate!!Total:!!Female:!!65 and 66 years | pass |
| `SUP_ELDALONE` | denominator | `B01001_045E` | Estimate!!Total:!!Female:!!67 to 69 years | pass |
| `SUP_ELDALONE` | denominator | `B01001_046E` | Estimate!!Total:!!Female:!!70 to 74 years | pass |
| `SUP_ELDALONE` | denominator | `B01001_047E` | Estimate!!Total:!!Female:!!75 to 79 years | pass |
| `SUP_ELDALONE` | denominator | `B01001_048E` | Estimate!!Total:!!Female:!!80 to 84 years | pass |
| `SUP_ELDALONE` | denominator | `B01001_049E` | Estimate!!Total:!!Female:!!85 years and over | pass |
| `SUP_ELDALONE_HH` | numerator | `B11010_005E` | Estimate!!Total:!!Male householder:!!Living alone:!!Householder 65 years and over | pass |
| `SUP_ELDALONE_HH` | numerator | `B11010_012E` | Estimate!!Total:!!Female householder:!!Living alone:!!Householder 65 years and over | pass |
| `SUP_ELDALONE_HH` | denominator | `B11001_001E` | Estimate!!Total: | pass |
| `FOOD_SNAP` | numerator | `B22003_002E` | Estimate!!Total:!!Household received Food Stamps/SNAP in the past 12 months: | pass |
| `FOOD_SNAP` | denominator | `B22003_001E` | Estimate!!Total: | pass |
| `FOOD_SNAP_POVSHARE` | numerator | `B22003_003E` | Estimate!!Total:!!Household received Food Stamps/SNAP in the past 12 months:!!Income in the past 12 months below poverty level | pass |
| `FOOD_SNAP_POVSHARE` | denominator | `B22003_003E` | Estimate!!Total:!!Household received Food Stamps/SNAP in the past 12 months:!!Income in the past 12 months below poverty level | pass |
| `FOOD_SNAP_POVSHARE` | denominator | `B22003_006E` | Estimate!!Total:!!Household did not receive Food Stamps/SNAP in the past 12 months:!!Income in the past 12 months below poverty level | pass |
| `FOOD_SNAP_GAP` | numerator | `B22003_006E` | Estimate!!Total:!!Household did not receive Food Stamps/SNAP in the past 12 months:!!Income in the past 12 months below poverty level | pass |
| `FOOD_SNAP_GAP` | denominator | `B22003_003E` | Estimate!!Total:!!Household received Food Stamps/SNAP in the past 12 months:!!Income in the past 12 months below poverty level | pass |
| `FOOD_SNAP_GAP` | denominator | `B22003_006E` | Estimate!!Total:!!Household did not receive Food Stamps/SNAP in the past 12 months:!!Income in the past 12 months below poverty level | pass |

## 4. Reconciliation with the existing implementation

The pre-rewrite package (`sdoh_tract`, git commit `e8ad968`) has been replaced. Its variable logic was transcribed
into `config/legacy_definitions.yaml` and **re-evaluated against the live 2024 Census labels**, then diffed against
the registry. 9 of the 19 legacy variables that map to a registry ID do not select the
registry's cells; six legacy-only variables were dropped (owner decision).

| legacy_name | registry_id | verdict | legacy_numerator | registry_numerator |
|---|---|---|---|---|
| poverty_rate | INC_POV | identical numerator | B17001_002E | B17001_002E |
| unemployment_rate | INC_UNEMP | identical numerator | B23025_005E | B23025_005E |
| median_household_income | INC_MEDHHI_INV | identical numerator | B19013_001E | B19013_001E |
| less_than_hs_rate | INC_LTHS | PARTIAL OVERLAP | B15003_003E, B15003_004E, B15003_005E, B15003_006E, B15003_007E, B15003_008E, B15003_009E, B15003_010E, B15003 ... | B15003_002E, B15003_003E, B15003_004E, B15003_005E, B15003_006E, B15003_007E, B15003_008E, B15003_009E, B15003 ... |
| uninsured_rate | INC_UNINS | identical numerator | B27001_005E, B27001_008E, B27001_011E, B27001_014E, B27001_017E, B27001_020E, B27001_023E, B27001_026E, B27001 ... | B27001_005E, B27001_008E, B27001_011E, B27001_014E, B27001_017E, B27001_020E, B27001_023E, B27001_026E, B27001 ... |
| living_alone_rate | SUP_LIVALONE | SELECTS NOTHING (silent null) |  | B11001_008E |
| single_parent_rate | SUP_SINGLEPAR | SELECTS NOTHING (silent null) |  | B11003_010E, B11003_016E |
| elderly_living_alone_rate | SUP_ELDALONE | DISJOINT from registry numerator (wrong cells) | B11010_003E, B11010_008E | B11010_005E, B11010_012E |
| lep_rate | SUP_LEP | DISJOINT from registry numerator (wrong cells) | B16004_005E, B16004_010E, B16004_015E, B16004_020E, B16004_027E, B16004_032E, B16004_037E, B16004_042E, B16004 ... | B16004_006E, B16004_007E, B16004_008E, B16004_011E, B16004_012E, B16004_013E, B16004_016E, B16004_017E, B16004 ... |
| disability_rate | SUP_DISAB | SELECTS NOTHING (silent null) |  | C18108_003E, C18108_004E, C18108_007E, C18108_008E, C18108_011E, C18108_012E |
| lack_complete_plumbing_rate | HOU_PLUMB | identical numerator | B25047_003E | B25047_003E |
| lack_complete_kitchen_rate | HOU_KITCH | identical numerator | B25051_003E | B25051_003E |
| overcrowding_rate | HOU_CROWD | SELECTS NOTHING (silent null) |  | B25014_005E, B25014_006E, B25014_007E, B25014_011E, B25014_012E, B25014_013E |
| mobile_home_rate | HOU_MOBILE | identical numerator | B25024_010E | B25024_010E |
| severe_rent_burden_rate | HOU_RENT50 | identical numerator; denominator differs (registry also removes B25070_011E) | B25070_010E | B25070_010E |
| no_vehicle_household_rate | TRN_NOVEH | OVER-SELECTS (superset: includes extra cells, double counting possible) | B08201_002E, B08201_008E, B08201_014E, B08201_020E, B08201_026E | B08201_002E |
| long_commute_rate | TRN_LONG60 | PARTIAL OVERLAP | B08303_013E, B08303_014E, B08303_015E | B08303_012E, B08303_013E |
| snap_participation_rate | FOOD_SNAP | identical numerator | B22003_002E | B22003_002E |
| gini | INC_GINI | identical numerator | B19083_001E | B19083_001E |
| foreign_born_rate | (dropped) | dropped (not in spec registry) | B05002_013E |  |
| elderly_population_rate | (dropped) | dropped (not in spec registry) | B01001_020E, B01001_021E, B01001_022E, B01001_023E, B01001_024E, B01001_025E, B01001_044E, B01001_045E, B01001 ... |  |
| moderate_rent_burden_rate | (dropped) | dropped (not in spec registry) | B25070_007E, B25070_008E, B25070_009E |  |
| non_ownership_rate | (dropped) | dropped (not in spec registry) | B25003_003E |  |
| no_broadband_rate | (dropped) | dropped (not in spec registry) |  |  |
| low_wage_occupation_rate | (dropped) | dropped (not in spec registry) | C24010_019E, C24010_020E, C24010_021E, C24010_022E, C24010_023E, C24010_024E, C24010_025E, C24010_026E, C24010 ... |  |

**Reading the table.** "SELECTS NOTHING" means the legacy label pattern matched zero cells in current vintages, so the
legacy pipeline silently produced nulls for that variable (no error was raised). "DISJOINT" means it selected
different cells than intended. "OVER-SELECTS" means extra cells were summed.

**The two discrepancies flagged in spec 5.3, resolved by label:**

| Question | Resolution (2024 labels) |
|---|---|
| Travel time to work, `B08303` | The assistant's recall is correct; the earlier cells were wrong. `B08303` has 13 cells: `_011E` = "45 to 59 minutes", `_012E` = "60 to 89 minutes", `_013E` = "90 or more minutes". The earlier `_013E` + `_014E` + `_015E` for 60+ would select only the 90+ bin (`_014E` and `_015E` do not exist). |
| SNAP by poverty, `B22003` vs `B22010` | The assistant's recall is correct. `B22003` is "Receipt of Food Stamps/SNAP ... by Poverty Status" (`_002E` received, `_003E` received and below poverty, `_006E` did not receive and below poverty). `B22010` is SNAP by **disability** status. The registry uses `B22003`. |

**Additional legacy defects found** (not in the spec's list): `no_vehicle_household_rate` sums the "No vehicle
available" cell *and* its household-size breakdown cells (`B08201_008E`, `_014E`, `_020E`, `_026E`), roughly
doubling the rate; `overcrowding_rate` searched for "1.01 or more", a string that does not occur in `B25014`;
`less_than_hs_rate` used sex-split ranges (`_003E`-`_017E`, `_027E`-`_041E`; `B15003` has 25 cells and no sex split), which counts
`_017E` ("Regular high school diploma") as less than high school and omits `_002E` ("No schooling completed");
`living_alone_rate` searched for "Living alone" but the label is "Householder living alone" (case-sensitive, so
zero cells); `lep_rate` selected the "very well" cells
(the English-proficient population); `elderly_living_alone_rate` used `B11010_003E` + `_008E`, which are all-age
male householders living alone and male householders 65+ **not** living alone.

**`O`-status variables (owner decision 2026-11-01).** The existing implementation's *intent* was treated as
authoritative and resolved to explicit cells by label: `SUP_SINGLEPAR` = `B11003_010E` + `_016E` over `B11003_001E`
(all families); `SUP_DISAB` = `C18108` cells for "one type" and "two or more types" of disability over
`C18108_001E`; `SUP_LEP` = 36 "well / not well / not at all" cells over `B16004_001E`; `SUP_ELDALONE` numerator
replaced by `B11010_005E` + `_012E` (owner confirmed) over the 65+ population. Variants added as candidates:
`SUP_SINGLEPAR_KIDS`, `SUP_LEP_STRICT`, `SUP_ELDALONE_HH`.

## 5. Variable availability per vintage

The registry's cell codes, evaluated against each vintage's published labels with the same assertion (a cell
"fails" in an older vintage if it is missing or its label no longer satisfies the expectations written for 2024).
Only 2020-2024 is the production vintage; the other vintages matter for Phase 3 stability analyses and for
vintage-matched validation. **Failures here do not stop the production build; they show where per-vintage
overrides are required.** The 2015 failures are label-format differences, not missing cells: pre-2016 labels have no
trailing colons (`!!Total!!` rather than `!!Total:!!`) and older wording ("no wife present", "Worked at home"), so the regexes
written for current labels do not match even though the cells exist. A 2015 resolution (needed to pair ACS 2011-2015 with USALEEP) will
require format-normalized labels; that is a Phase 3/5 task and is not done here.

### 5.1 Pass/fail by variable and vintage

| ID | 2015 | 2019 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|
| `AUX_POP` | pass | pass | pass | pass | pass |
| `INC_UNEMP` | pass | pass | pass | pass | pass |
| `INC_MEDHHI_INV` | pass | pass | pass | pass | pass |
| `INC_POV` | pass | pass | pass | pass | pass |
| `INC_LTHS` | pass | pass | pass | pass | pass |
| `INC_UNINS` | pass | pass | pass | pass | pass |
| `INC_PUBASST` | pass | pass | pass | pass | pass |
| `INC_GINI` | pass | pass | pass | pass | pass |
| `HOU_PLUMB` | pass | pass | pass | pass | pass |
| `HOU_KITCH` | pass | pass | pass | pass | pass |
| `HOU_MOBILE` | pass | pass | pass | pass | pass |
| `HOU_CROWD` | pass | pass | pass | pass | pass |
| `HOU_RENT50` | pass | pass | pass | pass | pass |
| `HOU_OWN50` | pass | pass | pass | pass | pass |
| `HOU_PRE1980` | pass | pass | pass | pass | pass |
| `HOU_VACANT` | pass | pass | pass | pass | pass |
| `TRN_LONG45` | pass | pass | pass | pass | pass |
| `TRN_LONG60` | pass | pass | pass | pass | pass |
| `TRN_NOVEH` | pass | pass | pass | pass | pass |
| `TRN_TRANSIT` | pass | pass | pass | pass | pass |
| `TRN_MEANTT` | FAIL (1/3) | pass | pass | pass | pass |
| `TRN_ZV_ALT` | FAIL (3/4) | pass | pass | pass | pass |
| `TRN_ZV_ALT_POOLED` | FAIL (4/5) | FAIL (2/5) | FAIL (2/5) | FAIL (2/5) | pass |
| `TRN_VEH_PER_WORKER` | FAIL (6/8) | pass | pass | pass | pass |
| `TRN_VEH_PER_WORKER_UB` | FAIL (7/9) | pass | pass | pass | pass |
| `SUP_LIVALONE` | pass | pass | pass | pass | pass |
| `SUP_SINGLEPAR` | FAIL (2/3) | pass | pass | pass | pass |
| `SUP_SINGLEPAR_KIDS` | FAIL (5/5) | pass | pass | pass | pass |
| `SUP_DISAB` | pass | pass | pass | pass | pass |
| `SUP_LEP` | pass | pass | pass | pass | pass |
| `SUP_LEP_STRICT` | pass | pass | pass | pass | pass |
| `SUP_ELDALONE` | pass | pass | pass | pass | pass |
| `SUP_ELDALONE_HH` | pass | pass | pass | pass | pass |
| `FOOD_SNAP` | pass | pass | pass | pass | pass |
| `FOOD_SNAP_POVSHARE` | pass | pass | pass | pass | pass |
| `FOOD_SNAP_GAP` | pass | pass | pass | pass | pass |

Details of failures in non-production vintages:

- ACS 2015, `SUP_SINGLEPAR`: 2 cell(s) fail; e.g. `B11003_010E` label "Estimate!!Total!!Other family!!Male householder, no wife present!!With own children of the householder under 18 years" (missing "no spouse present"; regex /with own children of the householder under 18 years:$/ did not match).
- ACS 2015, `SUP_SINGLEPAR_KIDS`: 5 cell(s) fail; e.g. `B11003_010E` label "Estimate!!Total!!Other family!!Male householder, no wife present!!With own children of the householder under 18 years" (missing "no spouse present"; regex /with own children of the householder under 18 years:$/ did not match).
- ACS 2015, `TRN_MEANTT`: 1 cell(s) fail; e.g. `B08301_021E` label "Estimate!!Total!!Worked at home" (missing "Worked from home").
- ACS 2015, `TRN_VEH_PER_WORKER`: 6 cell(s) fail; e.g. `B08203_014E` label "Estimate!!Total!!1 worker!!No vehicle available" (regex /(1 worker:!!No vehicle available|2 workers:!!(No vehicle available|1 vehicle available)|3 or more workers:!!(No vehicle available|1 vehicle available|2 vehicles available))/ did not match).
- ACS 2015, `TRN_VEH_PER_WORKER_UB`: 7 cell(s) fail; e.g. `B08203_014E` label "Estimate!!Total!!1 worker!!No vehicle available" (regex /(1 worker:!!No vehicle available|2 workers:!!(No vehicle available|1 vehicle available)|3 or more workers:!!(No vehicle available|1 vehicle available|2 vehicles available|3 vehicles available))/ did not match).
- ACS 2015, `TRN_ZV_ALT`: 3 cell(s) fail; e.g. `B08141_017E` label "Estimate!!Total!!Public transportation (excluding taxicab)!!No vehicle available" (regex /(Public transportation( \(excluding taxicab\))?|Walked|Worked from home):!!No vehicle available/ did not match).
- ACS 2015, `TRN_ZV_ALT_POOLED`: 4 cell(s) fail; e.g. `B08141_017E` label "Estimate!!Total!!Public transportation (excluding taxicab)!!No vehicle available" (regex /(Public transportation|Walked|Taxi or ride-hailing services, motorcycle, bicycle, or other means|Worked from home):!!No vehicle available/ did not match).
- ACS 2019, `TRN_ZV_ALT_POOLED`: 2 cell(s) fail; e.g. `B08141_017E` label "Estimate!!Total:!!Public transportation (excluding taxicab):!!No vehicle available" (regex /(Public transportation|Walked|Taxi or ride-hailing services, motorcycle, bicycle, or other means|Worked from home):!!No vehicle available/ did not match).
- ACS 2022, `TRN_ZV_ALT_POOLED`: 2 cell(s) fail; e.g. `B08141_017E` label "Estimate!!Total:!!Public transportation (excluding taxicab):!!No vehicle available" (regex /(Public transportation|Walked|Taxi or ride-hailing services, motorcycle, bicycle, or other means|Worked from home):!!No vehicle available/ did not match).
- ACS 2023, `TRN_ZV_ALT_POOLED`: 2 cell(s) fail; e.g. `B08141_017E` label "Estimate!!Total:!!Public transportation (excluding taxicab):!!No vehicle available" (regex /(Public transportation|Walked|Taxi or ride-hailing services, motorcycle, bicycle, or other means|Worked from home):!!No vehicle available/ did not match).

### 5.2 Label drift, 2019 versus 2024

4 of 167 registry cells have a different label in 2019; 0 of them are missing in one of the two vintages. The differences are wording (the dollar year in the median-income label; "Public transportation (excluding taxicab)" versus "Public transportation"; "Taxicab" versus "Taxi or ride-hailing services"), not cell moves: every registry cell keeps its position between 2019 and 2024. Phase 3 should still resolve cells by label per vintage rather than assume this holds for other vintages.

| cell | label_2019 | label_2024 |
|---|---|---|
| `B08141_017E` | Estimate!!Total:!!Public transportation (excluding taxicab):!!No vehicle available | Estimate!!Total:!!Public transportation:!!No vehicle available |
| `B08141_027E` | Estimate!!Total:!!Taxicab, motorcycle, bicycle, or other means:!!No vehicle available | Estimate!!Total:!!Taxi or ride-hailing services, motorcycle, bicycle, or other means:!!No vehicle available |
| `B08301_010E` | Estimate!!Total:!!Public transportation (excluding taxicab): | Estimate!!Total:!!Public transportation: |
| `B19013_001E` | Estimate!!Median household income in the past 12 months (in 2019 inflation-adjusted dollars) | Estimate!!Median household income in the past 12 months (in 2024 inflation-adjusted dollars) |

## 6. Sentinel and annotation values

Source: Census Bureau, *Notes on ACS Estimate and Annotation Values* (read 2026-11-01). The raw fetch is stored
losslessly (sentinel integers intact); cleaning is applied to *all* fetched E and M fields, not only `B19013`.

| Code | Annotation | Census meaning | Estimate field | MOE field |
|---|---|---|---|---|
| -666,666,666 | - | insufficient sample observations to compute the estimate (for a 5-year median: MOE larger than the median, or open-ended interval) | NaN | NaN (null SE) |
| -999,999,999 | N | insufficient sample cases in the geographic area; estimate/MOE cannot be displayed | NaN | NaN (null SE) |
| -888,888,888 | (X) | not applicable or not available | NaN | NaN (null SE) |
| -222,222,222 | ** | MOE could not be computed: insufficient sample observations | NaN | NaN (null SE) |
| -333,333,333 | *** | MOE could not be computed: median in lowest/highest open-ended interval | NaN | NaN (null SE) |
| -555,555,555 | ***** | estimate is controlled to an independent total; MOE may be treated as zero | NaN (not expected) | 0.0 (SE = 0; controlled) |

Policy: every recognized sentinel in an estimate becomes null before any calculation. In an MOE, `-555555555`
(controlled) becomes 0 (SE = 0); every other sentinel becomes null (null SE). **The null-SE policy (what to do with a
tract whose input MOE is null) is a Phase 2 decision and is not yet made;** Phase 1 only counts them. Negative values
that are not a recognized sentinel would be set to null and counted separately (observed: 0).

Counts over all fetched cells and all 84,401 tracts:

| Field (E=estimate, M=MOE) | -999999999 | -888888888 | -666666666 | -555555555 | -333333333 | -222222222 | n_api_null | n_unrecognized_negative |
|---|---|---|---|---|---|---|---|---|
| E | 0 | 0 | 3,573 | 0 | 0 | 0 | 201 | 0 |
| M | 0 | 0 | 0 | 110 | 558 | 3,573 | 201 | 0 |

**Pairing check.** Of 3,573 estimate values equal to -666666666, 3,573 have a MOE of -222222222 in the same cell (100.0%).

**API nulls (not sentinels).** `B08013_001E` (E) is null in 201 tracts; `B08013_001E` (M) is null in 201 tracts. These are tracts with very small populations; they are treated as missing.

Note the Census definition of `-666666666` for a 5-year *median* includes "the margin of error associated with a
median was larger than the median itself", so medians (`INC_MEDHHI_INV`) can be null in tracts that do have data.

Cells with the most sentinels:

| cell | field | -666666666 | -555555555 | -333333333 | -222222222 | total_sentinels |
|---|---|---|---|---|---|---|
| `B19013_001E` | M | 0 | 0 | 558 | 1,488 | 2,046 |
| `B19013_001E` | E | 1,488 | 0 | 0 | 0 | 1,488 |
| `B19083_001E` | E | 1,130 | 0 | 0 | 0 | 1,130 |
| `B19083_001E` | M | 0 | 0 | 0 | 1,130 | 1,130 |
| `B08013_001E` | E | 955 | 0 | 0 | 0 | 955 |
| `B08013_001E` | M | 0 | 0 | 0 | 955 | 955 |
| `B01001_001E` | M | 0 | 110 | 0 | 0 | 110 |

## 7. Distributions and missingness per variable

Point estimates for all 84,401 tracts (50 states + DC). A derived value is null if any contributing cell is
null. `zero_den` = denominator is zero (typically a tract with no people in that universe); `missing_den` /
`missing_num` = a contributing cell is null; `input_missing` is for `FOOD_SNAP_NET_POV`. Values are raw (unoriented,
unstandardized). Figure: `reports/figures/A_distributions.png`.

| ID | n_valid | missing_num | missing_den | zero_den | input_missing | mean | sd | p01 | p25 | p50 | p75 | p99 | max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `AUX_POP` | 84,401 | 0 | 0 | 0 | 0 | 3,967 | 1,832 | 18 | 2,714 | 3,773 | 4,981 | 9,203 | 44,364 |
| `INC_UNEMP` | 83,456 | 0 | 0 | 945 | 0 | 0.05526 | 0.04628 | 0 | 0.02485 | 0.04428 | 0.07272 | 0.2168 | 1 |
| `INC_MEDHHI_INV` | 82,913 | 1,488 | 0 | 0 | 0 | 86,360 | 41,178 | 23,959 | 58,108 | 77,449 | 105,000 | 233,089 | 250,001 |
| `INC_POV` | 83,418 | 0 | 0 | 983 | 0 | 0.1358 | 0.1103 | 0.008002 | 0.05827 | 0.1058 | 0.1806 | 0.5214 | 1 |
| `INC_LTHS` | 83,593 | 0 | 0 | 808 | 0 | 0.1094 | 0.09765 | 0 | 0.04112 | 0.08067 | 0.147 | 0.4611 | 1 |
| `INC_UNINS` | 83,466 | 0 | 0 | 935 | 0 | 0.08489 | 0.07407 | 0.001848 | 0.03362 | 0.06435 | 0.1137 | 0.3519 | 1 |
| `INC_PUBASST` | 83,359 | 0 | 0 | 1,042 | 0 | 0.02848 | 0.03405 | 0 | 0.006833 | 0.01864 | 0.03878 | 0.1557 | 1 |
| `INC_GINI` | 83,271 | 1,130 | 0 | 0 | 0 | 0.4238 | 0.06742 | 0.2883 | 0.3783 | 0.4179 | 0.463 | 0.6124 | 0.826 |
| `HOU_PLUMB` | 83,383 | 0 | 0 | 1,018 | 0 | 0.01956 | 0.03806 | 0 | 0 | 0.003546 | 0.02446 | 0.1714 | 1 |
| `HOU_KITCH` | 83,383 | 0 | 0 | 1,018 | 0 | 0.02488 | 0.03914 | 0 | 0 | 0.01157 | 0.03453 | 0.1715 | 1 |
| `HOU_MOBILE` | 83,383 | 0 | 0 | 1,018 | 0 | 0.0588 | 0.1084 | 0 | 0 | 0.005385 | 0.06956 | 0.4918 | 1 |
| `HOU_CROWD` | 83,359 | 0 | 0 | 1,042 | 0 | 0.0365 | 0.05364 | 0 | 0.003207 | 0.01769 | 0.04637 | 0.2578 | 1 |
| `HOU_RENT50` | 82,984 | 0 | 0 | 1,417 | 0 | 0.2469 | 0.1657 | 0 | 0.1313 | 0.229 | 0.3394 | 0.7619 | 1 |
| `HOU_OWN50` | 82,726 | 0 | 0 | 1,675 | 0 | 0.1056 | 0.08315 | 0 | 0.05415 | 0.08777 | 0.1353 | 0.3933 | 1 |
| `HOU_PRE1980` | 83,383 | 0 | 0 | 1,018 | 0 | 0.5244 | 0.2802 | 0.005829 | 0.3022 | 0.5457 | 0.7618 | 0.9819 | 1 |
| `HOU_VACANT` | 83,383 | 0 | 0 | 1,018 | 0 | 0.1011 | 0.1025 | 0 | 0.03602 | 0.07317 | 0.1316 | 0.5239 | 1 |
| `TRN_LONG45` | 83,446 | 0 | 0 | 955 | 0 | 0.07824 | 0.06363 | 0 | 0.02985 | 0.06471 | 0.1114 | 0.2803 | 1 |
| `TRN_LONG60` | 83,446 | 0 | 0 | 955 | 0 | 0.08642 | 0.07813 | 0 | 0.03184 | 0.06561 | 0.1176 | 0.3698 | 1 |
| `TRN_NOVEH` | 83,359 | 0 | 0 | 1,042 | 0 | 0.08608 | 0.1184 | 0 | 0.02064 | 0.04788 | 0.1001 | 0.6509 | 1 |
| `TRN_TRANSIT` | 83,459 | 0 | 0 | 942 | 0 | 0.03392 | 0.08786 | 0 | 0 | 0.001105 | 0.02394 | 0.4977 | 1 |
| `TRN_MEANTT` | 83,245 | 1,156 | 0 | 0 | 0 | 26.28 | 7.215 | 12.35 | 21.29 | 25.55 | 30.42 | 47.17 | 87.64 |
| `TRN_ZV_ALT` | 64,865 | 0 | 0 | 19,536 | 0 | 0.345 | 0.3731 | 0 | 0 | 0.2222 | 0.6598 | 1 | 1 |
| `TRN_ZV_ALT_POOLED` | 64,865 | 0 | 0 | 19,536 | 0 | 0.442 | 0.3967 | 0 | 0 | 0.4068 | 0.8585 | 1 | 1 |
| `TRN_VEH_PER_WORKER` | 83,329 | 0 | 0 | 1,072 | 0 | 0.1247 | 0.1406 | 0 | 0.04364 | 0.08216 | 0.148 | 0.776 | 1 |
| `TRN_VEH_PER_WORKER_UB` | 83,329 | 0 | 0 | 1,072 | 0 | 0.1603 | 0.1388 | 0.006584 | 0.07766 | 0.1235 | 0.1924 | 0.7817 | 1 |
| `SUP_LIVALONE` | 83,359 | 0 | 0 | 1,042 | 0 | 0.2868 | 0.1269 | 0.05528 | 0.1979 | 0.2737 | 0.3596 | 0.6569 | 1 |
| `SUP_SINGLEPAR` | 83,293 | 0 | 0 | 1,108 | 0 | 0.1392 | 0.1111 | 0 | 0.06014 | 0.1119 | 0.1888 | 0.5148 | 1 |
| `SUP_SINGLEPAR_KIDS` | 82,831 | 0 | 0 | 1,570 | 0 | 0.3378 | 0.2206 | 0 | 0.1691 | 0.2998 | 0.4688 | 0.9804 | 1 |
| `SUP_DISAB` | 83,466 | 0 | 0 | 935 | 0 | 0.1404 | 0.06401 | 0.03488 | 0.09585 | 0.1311 | 0.1748 | 0.3276 | 1 |
| `SUP_LEP` | 83,608 | 0 | 0 | 793 | 0 | 0.08177 | 0.1085 | 0 | 0.01098 | 0.038 | 0.1071 | 0.4908 | 1 |
| `SUP_LEP_STRICT` | 83,608 | 0 | 0 | 793 | 0 | 0.04155 | 0.06885 | 0 | 0.00197 | 0.01329 | 0.04858 | 0.3212 | 0.8767 |
| `SUP_ELDALONE` | 83,262 | 0 | 0 | 1,139 | 0 | 0.2779 | 0.1493 | 0 | 0.1748 | 0.2562 | 0.3559 | 0.7473 | 1 |
| `SUP_ELDALONE_HH` | 83,359 | 0 | 0 | 1,042 | 0 | 0.1199 | 0.07137 | 0 | 0.0702 | 0.1103 | 0.157 | 0.3405 | 1 |
| `FOOD_SNAP` | 83,359 | 0 | 0 | 1,042 | 0 | 0.1305 | 0.1193 | 0 | 0.04334 | 0.09699 | 0.1821 | 0.537 | 1 |
| `FOOD_SNAP_POVSHARE` | 82,857 | 0 | 0 | 1,544 | 0 | 0.342 | 0.2574 | 0 | 0.1171 | 0.3272 | 0.5357 | 0.9411 | 1 |
| `FOOD_SNAP_GAP` | 82,857 | 0 | 0 | 1,544 | 0 | 0.658 | 0.2574 | 0.05889 | 0.4643 | 0.6728 | 0.8829 | 1 | 1 |
| `FOOD_SNAP_NET_POV` | 83,359 | 0 | 0 | 0 | 1,042 | 8.524e-18 | 0.08595 | -0.198 | -0.04596 | -0.01339 | 0.03714 | 0.2621 | 0.9722 |

![Distributions of core and candidate variables](figures/A_distributions.png)

Observations (descriptive, no outcome data used):

- **Median household income is top-coded:** 553 tracts (0.67% of tracts with a value) sit at the Census
  upper bound of 250,001 (and 5 at the 2,499 floor); in all of them the published MOE is null. A z-score or equal-weight
  composite treats the top-coded tracts as equal, understating spread at the top. **OQ-TOPCODE (resolved, option B):** values are
  left as published and flagged (`INC_MEDHHI_TOPCODED`, `INC_MEDHHI_BOTTOMCODED`, `INC_MEDHHI_CENSORED` in
  `data/processed/acs2024_flags.parquet`). **REVISIT IN PHASE 3:** the sensitivity checks must include log-income and rank-income
  variants of `INC_MEDHHI_INV` and report how scores, loadings and tract classifications change; whether log income should be primary is
  decided there, without outcome data. The null MOE in coded tracts is handled under OQ-NULLSE (Phase 2).
- **Zero-inflated housing/transport variables:** `HOU_PLUMB`, `HOU_KITCH`, `HOU_MOBILE`, `HOU_CROWD`, `TRN_NOVEH` have
  low medians (all at or below 5%) with long right tails. Correlation-based methods (PCA/EFA) on such variables are sensitive to
  skew; Phase 3 should report Spearman alongside Pearson and consider the rank variant.
- **`TRN_ZV_ALT`** is defined only where tracts have workers in zero-vehicle households: 64,865 valid
  tracts versus 83,359 for `TRN_NOVEH`. Where defined, the denominator (workers in zero-vehicle
  households) has a median of 47 workers and 24% of valid tracts have fewer than 20, so the share is very noisy in many
  tracts. Option S3 would have to drop or special-case roughly a quarter of tracts (spec 2.1.1 anticipated this).
  **Owner decision (OQ-S3, 2026-12-08): S3 is not preferred** for that coverage/noise reason; keep testing S1/S2/S4 as applicable.
  **Pooled cell (OQ-ZVALT-1, resolved):** the primary `TRN_ZV_ALT` counts transit, walking and working from home. The pooled
  "taxi/ride-hailing, motorcycle, bicycle, or other means" cell (`B08141_027E`, 9.28% of zero-vehicle workers nationally) is
  excluded because bicycle cannot be separated from it; `TRN_ZV_ALT_POOLED` keeps it as a sensitivity variant (Spearman
  0.83 with the primary over 64,865 tracts).
- **Nested pairs:** `FOOD_SNAP_GAP` = 1 - `FOOD_SNAP_POVSHARE` exactly (same denominator), so they are perfectly
  collinear and cannot both enter a scale. `SUP_LEP_STRICT` is a subset of `SUP_LEP`, `SUP_SINGLEPAR_KIDS` shares its
  numerator with `SUP_SINGLEPAR`, and `SUP_ELDALONE_HH` shares its numerator with `SUP_ELDALONE`.
- **`FOOD_SNAP_NET_POV`** residual fit (national OLS on 83,359 tracts): FOOD_SNAP = 0.0278 +
  0.7583 x INC_POV (r = 0.693). SNAP and poverty are correlated but far from
  redundant at the tract level, as expected given SNAP eligibility rules.

## 8. Geography and RUCA

- **Tracts:** 84,401 (50 states + DC; **Puerto Rico excluded** by owner decision, see OQ-PR). All on 2020 census tract boundaries
  (the 2016-2020 5-year release was the first on 2020 tract geography; later releases follow the January 1 geography
  of their end year).
- **Connecticut:** the 2020-2024 ACS identifies Connecticut tracts by the 2022 planning-region county equivalents
  (GEOIDs begin `09110`-`09190`, 884 tracts in this pull; there are 879 Connecticut 2020 census tracts) instead of the
  historical counties (`09001`-`09015`). Tract boundaries did not change; the identifiers did. The RUCA file carries both
  keys (`TractFIPS20` and `TractFIPS23`) and both are used for matching: 879 tracts matched on `TractFIPS23`
  (all Connecticut) and 83,517 on `TractFIPS20`.
  The 5 Connecticut tracts without a match are all the 99xx water-only tracts (population 0), as are the
  5 tracts overall that are absent from the RUCA file: `09120990000`, `09130990100`, `09170990000`, `09180990100`, `09190990000`.
  **OQ-CT (resolved, option A):** the current GEOID is the canonical key; `GEOID_LEGACY` (pre-2022 county-based code) is carried in
  `acs2024_tracts.parquet` for 879 of the 884 Connecticut tracts (the 5 water-only tracts have none), and `tractwise.geo.ct.to_current_geoid`
  maps legacy codes at load time and returns NaN, never a silent drop, for unmatched ones. Tracts map one to one (identical six-digit
  tract codes); counties do not (7 of 8 legacy counties split over 2-3 planning regions), so county-level sources need a separate rule in Phase 5.
- **RUCA:** USDA ERS 2020 RUCA, tract file (last updated 2025-07-31), defined on 2020 tracts, so no 2010-to-2020 mapping is
  needed for the production index. 84,081 tracts have a primary RUCA code; 320 do not
  (5 not in the RUCA file at all; the rest carry code 99 "not coded", mainly zero-population tracts).
- **Urban/rural (S1, default cutoff RUCA 1-3 = urban):** 67,602 urban, 16,479 rural tracts (19.6% rural among coded tracts).
  The cutoff is a parameter (`tractwise derive --urban-max N`).
  **Owner note (OQ-RUCA-INTENT, 2026-12-08):** the transportation-index split is **not** meant to be urbanization for its own sake.
  The construct of interest is tracts with adequate-enough public transit (transportation not necessarily car-focused) versus
  tracts without. RUCA urban/rural is only a proxy (commuting-flow urbanization, not transit adequacy), so the delineation
  may need to be re-specified in Phase 3 (favoring S2/S4-style transit-viability definitions over a pure RUCA cut).

| RUCA primary | n_tracts | share |
|---|---|---|
| 1 | 57,901 | 0.686 |
| 2 | 8,550 | 0.101 |
| 3 | 1,151 | 0.014 |
| 4 | 4,685 | 0.056 |
| 5 | 2,244 | 0.027 |
| 6 | 693 | 0.008 |
| 7 | 1,487 | 0.018 |
| 8 | 612 | 0.007 |
| 9 | 337 | 0.004 |
| 10 | 6,421 | 0.076 |

## 9. Consistency and range checks

Cross-cell identities (spec 5.3, commuter denominator):

| check | description | n_compared | n_differ | share_differ | max_abs_diff | tolerance_abs |
|---|---|---|---|---|---|---|
| CHK_COMMUTERS | B08303_001E (workers who did not work from home) equals B08301_001E - B08301_021E | 84,401 | 0 | 0 | 0 | 0 |
| CHK_ZVWORKERS | B08141_002E (workers in zero-vehicle households) equals the sum of its means-of-transportation parts | 84,401 | 0 | 0 | 0 | 0 |

`B08303_001E` (workers who did not work from home) equals `B08301_001E - B08301_021E` in every tract with both values, so the
registry's use of either denominator is equivalent. Proportion range check: 0 derived proportion values fall
outside [0, 1] across 31 proportion variables.

## 10. Exclusions (complete-case within each domain; the composite needs all three)

**Rule (owner decision on OQ-EXCL-1).** Complete-case is applied to the core variables of each fixed domain separately
(`INC_UNEMP, INC_MEDHHI_INV, INC_POV, HOU_PLUMB, HOU_KITCH, HOU_MOBILE, HOU_CROWD, TRN_LONG45, TRN_LONG60, TRN_NOVEH`). A tract receives a **domain score** if its population is above zero and every
core variable of that domain is available, whatever the status of the other domains: a missing median household income
blocks the income/employment domain only, and housing and transportation are still calculated. A tract is in the
**composite score dataset** only if all three domains are scored. The specification is not yet frozen, so this remains
the provisional rule until Checkpoint C. Per-tract flags, reasons and blocking domains are in
`data/processed/acs2024_exclusions.parquet` (local; regenerate with `tractwise derive`): `domain_eligible_<domain>`,
`domain_reason_<domain>`, `composite_eligible`, `composite_excluded`, `blocking_domains`.

**1,490 of 84,401 tracts (1.77%) are not in the composite dataset.** The sensitivity table in 10.3 shows how the
composite share changes as more variables are required.

### 10.1 Tracts scored per domain and for the composite

| scope | n_scored | share_scored | n_not_scored |
|---|---|---|---|
| income_employment | 82,913 | 0.982 | 1,488 |
| housing | 83,359 | 0.988 | 1,042 |
| transportation | 83,334 | 0.987 | 1,067 |
| composite (all three domains) | 82,911 | 0.982 | 1,490 |

Of the 1,490 tracts left out of the composite, 448 still receive a housing score and 423 still
receive a transportation score. Which domains block each composite-excluded tract:

| blocking_domains | populated | n_tracts |
|---|---|---|
| income_employment + housing + transportation | no | 793 |
| income_employment | yes | 423 |
| income_employment + housing + transportation | yes | 249 |
| income_employment + transportation | yes | 23 |
| transportation | yes | 2 |

### 10.2 Reasons (for the composite exclusion)

The primary reason ranks zero population first, then zero denominator, then missing numerator, then missing denominator.

| primary_reason | n_tracts | share |
|---|---|---|
| included | 82,911 | 0.982 |
| zero_population | 793 | 0.009 |
| missing_numerator | 422 | 0.005 |
| zero_denominator | 275 | 0.003 |

Per core variable (counts over all tracts; a tract can be unavailable on several):

| variable_id | missing_numerator | ok | zero_denominator |
|---|---|---|---|
| INC_UNEMP | 0 | 83,456 | 945 |
| INC_MEDHHI_INV | 1,488 | 82,913 | 0 |
| INC_POV | 0 | 83,418 | 983 |
| HOU_PLUMB | 0 | 83,383 | 1,018 |
| HOU_KITCH | 0 | 83,383 | 1,018 |
| HOU_MOBILE | 0 | 83,383 | 1,018 |
| HOU_CROWD | 0 | 83,359 | 1,042 |
| TRN_LONG45 | 0 | 83,446 | 955 |
| TRN_LONG60 | 0 | 83,446 | 955 |
| TRN_NOVEH | 0 | 83,359 | 1,042 |

Populated tracts left out of the composite, by household count. Tracts with zero households have people but no households, which
I infer (the group-quarters tables were not fetched) are institutional or group-quarters populations; every household-based
denominator is zero there, so no rule scores them. The 1-99 household tracts are nearly as sparse. The 500+ household tracts are
ordinary tracts whose median income was suppressed:

| households (B08201_001E) | n_tracts |
|---|---|
| 0 | 249 |
| 1-99 | 190 |
| 100-499 | 72 |
| 500+ | 186 |

### 10.3 Sensitivity of the composite share to the variable set

| Complete-case set | n_variables | n_excluded | share_excluded |
|---|---|---|---|
| core only (primary) | 10 | 1,490 | 0.018 |
| core + candidates, fixed domains (excl. context vars and variants) | 20 | 2,372 | 0.028 |
| ... + exploratory-domain primary variables (SUP_*, FOOD_SNAP) | 26 | 2,434 | 0.029 |

### 10.4 Included versus left-out tracts (composite dataset)

| metric | included | excluded (all) | excluded, population > 0 |
|---|---|---|---|
| n_tracts | 82,911 | 1,490 | 697 |
| share_of_all | 0.9823 | 0.01765 | 0.008258 |
| pop_mean | 4,022 | 928.8 | 1,986 |
| pop_median | 3,805 | 0 | 1,580 |
| pop_missing | 0 | 0 | 0 |
| share_rural_ruca4plus | 0.1952 | 0.2547 | 0.2554 |
| ruca_unmatched | 0 | 320 | 0 |
| poverty_mean_where_defined | 0.1344 | 0.3577 | 0.3577 |
| poverty_defined_share | 1 | 0.3403 | 0.7274 |
| share_Northeast | 0.1732 | 0.249 | 0.2611 |
| share_Midwest | 0.2206 | 0.2027 | 0.1894 |
| share_South | 0.383 | 0.3463 | 0.3415 |
| share_West | 0.2232 | 0.202 | 0.208 |

Tests (composite-included versus composite-excluded tracts with population > 0; with this many tracts every difference is
"significant", so read the effect sizes in the table above, not the p-values):

| comparison | test | statistic | p_value |
|---|---|---|---|
| included vs excluded(pop>0): population | Mann-Whitney U | 47,105,875 | 3.794e-181 |
| included vs excluded(pop>0): poverty rate | Mann-Whitney U | 12,047,640 | 7.683e-62 |
| included vs excluded(pop>0): rurality | chi-square | 15.55 | 8.052e-05 |
| included vs excluded(pop>0): region | chi-square | 37.64 | 3.362e-08 |

**Is the composite exclusion plausibly non-random? Yes, in the direction of the most disadvantaged and smallest tracts.** Populated
tracts left out of the composite (n=697) have a median population of 1580 versus 3805 for included tracts, a
mean poverty rate of 35.77% (defined for only 72.74% of them) versus
13.44%, a rural share of 25.54% versus 19.52%, and
over-representation in the Northeast (26.11% versus 17.32%).
695 of the 697 populated left-out tracts have a null median household income
(`INC_MEDHHI_INV`; counted whatever the primary reason in 10.2). The Census sets the median null when too few sample households exist.
423 populated tracts (894,515 people) are left out of the composite **only** because of the
income/employment domain (nearly all through the null median); they keep housing and transportation scores. Poverty is undefined for 27% of the populated
left-out tracts, so the poverty figure above describes only the part of the group where it can be computed. This belongs in the
limitations section: composite scores will not exist for a set of small, higher-poverty and more rural tracts.

## 11. Spec Section 14 VERIFY items touched in Phase 1

| Spec item | Topic | Status and finding |
|---|---|---|
| 1 | ACS table structures per vintage; B27001 uninsured; first 5-year release on 2020 tracts | **Done for Phase 1.** Cells verified by label for 2019, 2022, 2023, 2024 (section 5). B27001 'No health insurance coverage' = 18 cells (listed in 3.3). First release on 2020 tract boundaries: 2016-2020 (April 2022, per IPUMS NHGIS news); 2017-2021 used Jan 1 2021 geography. Connecticut identifiers changed in 2022+ (section 8). |
| 2 | Census annotation codes | **Done.** Verified against Census 'Notes on ACS Estimate and Annotation Values' (section 6). Pairing of -666666666 estimates with -222222222 MOEs confirmed in data. |
| 3 | Variance replicate tables at tract level | **Done (finding).** The 2020-2024 package (released 2026-01-29) has tract-level files (named table ID + state FIPS) for 133 table IDs. Of the 28 registry tables, 18 are covered (B01001, B08013, B08301, B08303, B11001, B11003, B11010, B16004, B17001, B19057, B23025, B25002, B25014, B25024, B25034, B25070, B25091, B27001) and **10 are not** (B08141, B08201, B08203, B15003, B19013, B19083, B22003, B25047, B25051, C18108). Missing tables include core variables (`HOU_PLUMB`, `HOU_KITCH`, `TRN_NOVEH`). Phase 2 default: approximation formulas for every variable (uniform treatment), with replicates used only to validate the approximation on covered variables. Not yet implemented. |
| 4 | RUCA vintages and mapping | **Done for production.** USDA ERS 2020 RUCA (tract CSV, updated 2025-07-31) is on 2020 tracts; no 2010-to-2020 mapping needed. A 2010 RUCA file and a crosswalk will be needed for USALEEP and the 2015-2019 vintage (Phase 3/5). |
| 10 | EFA package maintenance | **Done (finding).** `factor_analyzer` 0.5.1 (last release 2024-02-08) raises `TypeError: check_array() got an unexpected keyword argument 'force_all_finite'` under scikit-learn 1.9.1 (tested in a scratch environment). Decision: implement EFA directly (principal-axis and ML), validated on synthetic data. Not a dependency. |
| 11 | Every Appendix B cell by label | **Done for ACS 2020-2024** (section 3). B08303 and SNAP discrepancies resolved (section 4). |
| 13 | Census guidance on 2020 disruption | **Done (finding).** Census revised the weighting for 2020 data (entropy balancing on administrative data) and applies the modification to all 5-year estimates containing 2020 data; 5-year MOEs containing 2020 are generally larger because of fewer 2020 interviews (2020-2024 Multiyear Accuracy of the Data; ACS User Note 2022-03). A 5-year window that excludes 2020 does not currently exist for the post-2020 period (2021-2025 is not yet released); the only available non-2020 windows end in 2019 or earlier. |
| 5-9, 12, 14 | Benchmarks, outcomes, CDC WONDER, USALEEP, paper full text, non-ACS sources | Not started (later phases). |

## 12. Decisions made and deviations from the spec

| # | Decision / deviation | Reason |
|---|---|---|
| 1 | Package and CLI named `tractwise` (not `sdoh_index`) | Owner choice |
| 2 | Puerto Rico excluded (50 states + DC) | Owner decision (OQ-PR). SVI and ADI include Puerto Rico; USALEEP and PLACES do not (other outcome coverage unchecked) |
| 3 | `expected_label_contains` is applied to numerator cells; denominators have their own keyword list | Appendix B keyword lists mix numerator and denominator concepts |
| 4 | `TRN_TRANSIT`, `SUP_DISAB`, `SUP_LEP` label keywords corrected (cell codes unchanged) | Appendix B strings do not occur in current labels (section 3.2) |
| 5 | `TRN_ZV_ALT` excludes the pooled "taxi, ride-hailing, motorcycle, bicycle, or other means" cell (`B08141_027E`); `TRN_ZV_ALT_POOLED` keeps it as a sensitivity variant | Owner decision (OQ-ZVALT-1): bicycle cannot be separated, and the cell is mostly "other means" and noisy |
| 6 | `TRN_VEH_PER_WORKER` is the lower bound (excludes the ambiguous "3+ workers, exactly 3 vehicles" cell); `TRN_VEH_PER_WORKER_UB` adds it as a sensitivity variant | Owner decision (OQ-VEHWORKER, option B): cannot tell if vehicles < workers; the two bounds differ by 3.7 points nationally and change the quintile of 41% of tracts |
| 7 | Eligibility = complete-case on core variables within each domain; the composite requires all three domains | Owner decision (OQ-EXCL-1); provisional until the specification is frozen |
| 8 | Raw ACS values are stored losslessly; cleaned values are a separate table | Allows policy changes (null-SE handling) without refetching |
| 9 | Legacy-only variables (foreign-born, 65+ share, moderate rent burden, renter share, broadband, low-wage occupation) dropped | Owner decision; registry is the single source of truth |
| 10 | Production venv recreated from Anaconda Python 3.12.7; dependencies pinned in `requirements.txt` | No Homebrew Python available; the old venv was 3.9 |


## 13. Open questions for the owner

Full text and defaults in `docs/open_questions.md`. Items needing a decision are marked **DECISION**.

| ID | Question | Agent default if no reply |
|---|---|---|
| OQ-LABEL-1 | **Resolved:** relaxed `TRN_TRANSIT` keyword confirmed | As decided |
| OQ-LABEL-2 | **Resolved:** `SUP_DISAB` and `SUP_LEP` cell sets confirmed and verified against Census documentation | As decided |
| OQ-ZVALT-1 | **Resolved:** primary `TRN_ZV_ALT` excludes the pooled cell; `TRN_ZV_ALT_POOLED` is a sensitivity variant | As decided |
| OQ-EXCL-1 | **Resolved:** complete-case within each domain; composite requires all three domains (no imputation, no dropped variable) | As decided |
| OQ-TOPCODE | **Resolved (option B):** leave published values, flag coded tracts; **revisit in Phase 3** with log-income and rank-income sensitivity variants | As decided |
| OQ-PR | **Resolved (option A):** Puerto Rico stays out; documented limitation | As decided |
| OQ-CT | **Resolved (option A):** current GEOID canonical, `GEOID_LEGACY` carried; county-level sources get a separate rule in Phase 5 | As decided |
| OQ-VRE | **Resolved (option A):** approximation formulas for every variable; replicate-based validation in Phase 2 (Delaware pilot: close for 5 of 6 covered variables, conservative for `HOU_CROWD`) | As decided |
| OQ-2020-SENS | **Resolved (option A):** sensitivity check against 2021-2025 when released (fallback 2015-2019 via a 2010-to-2020 crosswalk). Owner intends to compare against and likely re-source from 2021-2025; the 5-year release date is TBD per Census (schedule updated 2026-10-29) | As decided; `tractwise check-release` detects the release |
| OQ-LICENSE | **Resolved (option A):** code Apache-2.0; published data/reports intended CC BY 4.0; ADI never redistributed | Owner to confirm institutional ownership before release |
| OQ-VEHWORKER | **Resolved (option B):** lower-bound `TRN_VEH_PER_WORKER` plus upper-bound variant `TRN_VEH_PER_WORKER_UB` | Phase 3 reports both |
| OQ-S3 | **Resolved (not preferred):** do not use S3 stratification (`TRN_ZV_ALT` threshold); coverage/noise limitation in §7 | Prefer S1/S2/S4 |
| OQ-RUCA-INTENT | Transportation split targets transit adequacy vs car-dependence, not urbanization; RUCA S1 is proxy only (§8) | Re-specify in Phase 3 (favor S2/S4) |
| OQ-ZEROINFLATE | Phase 3: for zero-inflated housing/transport vars, report Spearman with Pearson and consider rank variant | As recorded in §7 |
| OQ-NULLSE | **Resolved (2026-12-08):** coded median-income tracts get an imputed SE (CV of the 200 nearest uncoded tracts x code), flagged, with sensitivity checks | Implemented in `tractwise uncertainty` (Phase 2) |
| OQ-2015-LABELS | ACS 2011-2015 uses a different label format (Phase 3/5) | Format-normalized resolution later |
| OQ-SOCSUP-NAME | Neutral name for the "Social Support" domain (Checkpoint B) | Keep the provisional label in code |
| OQ-B1 | Interpretation of baseline model B1 (race/ethnicity composition) | Report B0 and B1 both |
| OQ-TRANSIT-THRESHOLD | Transit-viability threshold t (S2) | Choose from the national distribution without outcomes; compare 3%, 5%, 10% |
| OQ-FOOD / OQ-S5 | **Resolved:** Food Access stays ACS-only and exploratory (option A); non-ACS transit supply (S5) is not used | Redundancy gate in Phase 3 decides the domain's final name or fold-in |
| OQ-ADI | ADI download needed for Phase 3 convergent validity (you will supply the file) | Wait for file |
