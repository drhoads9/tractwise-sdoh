# Data manifest

Provenance for every external dataset (spec Section 13): URL, retrieval date, hash, license or terms, vintage,
geography, and transformation steps. No outcome data have been downloaded (Phase 5 has not started; outcome loaders
are not yet written and `data/outcomes/` is empty).

## Datasets in use

| Dataset | Vintage / geography | License / terms | Transformation |
|---|---|---|---|
| Census ACS 5-year detailed tables (`acs/acs5`, year 2024) via the Census Data API | 2020-2024 estimates; tracts on 2020 boundaries (Connecticut with 2022+ planning-region county codes); 50 states + DC | U.S. Census Bureau data, public domain; API key required (`CENSUS_API_KEY`), not stored | Responses cached verbatim under `data/raw/acs/2024/`; merged into one lossless numeric table `data/interim/acs2024_5yr_tract_raw.parquet`; sentinels cleaned into `acs2024_5yr_tract_clean.parquet`; variables derived into `data/processed/acs2024_derived_values.parquet` |
| Census variable metadata (`variables.json`) per vintage | 2015, 2019, 2022, 2023, 2024 | Public domain | Used only for the label assertion and availability report |
| USDA ERS 2020 RUCA codes, census tracts | 2020 tract boundaries; file last updated 2025-07-31 | USDA ERS public data | Joined on tract GEOID using both `TractFIPS20` and `TractFIPS23`; primary code 99 treated as not coded |
| Census ACS 2024 5-year Table Shells and 2024 Subject Definitions (documentation) | 2024 | Public domain | Used only to verify cell sets and definitions for the label deviations (see `docs/design_notes.md`) |
| Census ACS Variance Replicate Estimate table list | 2020-2024 | Public domain | Used only to determine which tables have tract-level replicates (see Report A, VERIFY item 3) |

## Not fetched / pending

- Benchmarks (SVI, SDI, ADI, poverty baseline): not fetched. ADI requires a registered download that the owner will supply.
- Outcomes (USALEEP, CDC WONDER, COVID, overdose, PLACES, Medicare GV): not fetched; blocked by the analysis-plan freeze.
- USDA RUCA 2010 and a 2010/2020 crosswalk: needed for the 2015-2019 and USALEEP-matched runs; not fetched.
- Non-ACS food access and transit supply data: not fetched (owner decisions OQ-FOOD, OQ-S5: default is not to use).

## Auto-generated download summary

Rewritten by `tractwise fetch` (the `inventory` command was removed in the 2026-12-28 pivot cleanup).

<!-- BEGIN AUTO: raw-download-summary -->
| Dataset | Files | Earliest retrieval (UTC) | Latest retrieval (UTC) | Base URL (query string and key omitted) |
|---|---|---|---|---|
| benchmark_sdi_2022 | 1 | 2026-12-10T21:43:30Z | 2026-12-10T21:43:30Z | `https://www.aafp.org/assets/raw/upload/v1790365903/xl_sdi_census_2022.csv` |
| benchmark_sdi_2022_loadings | 1 | 2026-12-10T21:43:30Z | 2026-12-10T21:43:30Z | `https://www.aafp.org/assets/raw/upload/v1790368003/xl_sdi_factor_loading_2018_2022.csv` |
| benchmark_svi_2022 | 1 | 2026-12-10T21:43:30Z | 2026-12-10T21:43:30Z | `https://svi.cdc.gov/Documents/Data/2022/csv/states/SVI_2022_US.csv` |
| census_acs5_2019_tract | 408 | 2026-12-10T21:38:05Z | 2026-12-10T21:41:17Z | `https://api.census.gov/data/2019/acs/acs5` |
| census_acs5_2022_tract | 421 | 2026-12-10T21:42:09Z | 2026-12-11T21:45:45Z | `https://api.census.gov/data/2022/acs/acs5` |
| census_acs5_2024_tract | 1122 | 2026-11-01T23:36:09Z | 2026-12-11T21:44:49Z | `https://api.census.gov/data/2024/acs/acs5` |
| census_acs5_2024_variance_replicates_tract_de | 5 | 2026-11-02T00:36:18Z | 2026-11-02T00:36:18Z | `https://www2.census.gov/programs-surveys/acs/replicate_estimates/2024/data/5-year/140/B08303_10.csv.zip` |
| census_acs5_2024_vre_tract_B08303 | 51 | 2026-12-08T23:19:24Z | 2026-12-08T23:19:43Z | `https://www2.census.gov/programs-surveys/acs/replicate_estimates/2024/data/5-year/140/B08303_01.csv.zip` |
| census_acs5_2024_vre_tract_B17001 | 51 | 2026-12-08T23:19:44Z | 2026-12-08T23:20:08Z | `https://www2.census.gov/programs-surveys/acs/replicate_estimates/2024/data/5-year/140/B17001_01.csv.zip` |
| census_acs5_2024_vre_tract_B23025 | 51 | 2026-12-08T22:20:00Z | 2026-12-09T00:05:35Z | `https://www2.census.gov/programs-surveys/acs/replicate_estimates/2024/data/5-year/140/B23025_01.csv.zip` |
| census_acs5_2024_vre_tract_B25014 | 51 | 2026-12-08T23:19:04Z | 2026-12-08T23:19:23Z | `https://www2.census.gov/programs-surveys/acs/replicate_estimates/2024/data/5-year/140/B25014_01.csv.zip` |
| census_acs5_2024_vre_tract_B25024 | 51 | 2026-12-08T23:18:45Z | 2026-12-08T23:19:04Z | `https://www2.census.gov/programs-surveys/acs/replicate_estimates/2024/data/5-year/140/B25024_01.csv.zip` |
| census_acs5_variables_2015 | 1 | 2026-11-01T23:44:39Z | 2026-11-01T23:44:39Z | `https://api.census.gov/data/2015/acs/acs5/variables.json` |
| census_acs5_variables_2019 | 1 | 2026-11-01T23:43:29Z | 2026-11-01T23:43:29Z | `https://api.census.gov/data/2019/acs/acs5/variables.json` |
| census_acs5_variables_2022 | 1 | 2026-11-01T23:43:30Z | 2026-11-01T23:43:30Z | `https://api.census.gov/data/2022/acs/acs5/variables.json` |
| census_acs5_variables_2023 | 1 | 2026-11-01T23:43:31Z | 2026-11-01T23:43:31Z | `https://api.census.gov/data/2023/acs/acs5/variables.json` |
| census_acs5_variables_2024 | 1 | 2026-11-01T23:49:29Z | 2026-11-01T23:49:29Z | `https://api.census.gov/data/2024/acs/acs5/variables.json` |
| census_acs_2024_5yr_table_shells | 1 | 2026-11-02T00:27:13Z | 2026-11-02T00:27:13Z | `https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/documentation/ACS20245YR_Table_Shells.txt` |
| census_acs_2024_accuracy_of_data_1yr | 1 | 2026-12-08T22:05:57Z | 2026-12-08T22:05:57Z | `https://www2.census.gov/programs-surveys/acs/tech_docs/accuracy/ACS_Accuracy_of_Data_2024.pdf` |
| census_acs_2024_instructions_statistical_testing | 1 | 2026-12-08T22:05:57Z | 2026-12-08T22:05:57Z | `https://www2.census.gov/programs-surveys/acs/tech_docs/statistical_testing/2024_Instructions_for_Stat_Testing_ACS.pdf` |
| census_acs_2024_subject_definitions | 1 | 2026-11-02T00:27:13Z | 2026-11-02T00:27:13Z | `https://www2.census.gov/programs-surveys/acs/tech_docs/subject_definitions/2024_ACSSubjectDefinitions.pdf` |
| census_acs_2024_worked_examples_moe | 1 | 2026-12-08T22:05:57Z | 2026-12-08T22:05:57Z | `https://www2.census.gov/programs-surveys/acs/tech_docs/accuracy/2024_ACS_Accuracy_Document_Worked_Examples.pdf` |
| census_acs_vre_table_list_2024 | 1 | 2026-11-01T23:49:28Z | 2026-11-01T23:49:28Z | `https://www2.census.gov/programs-surveys/acs/replicate_estimates/2024/documentation/5-year/VRE_TABLE_LIST_2024.csv` |
| usda_ers_ruca_2020_tracts | 1 | 2026-11-01T23:49:28Z | 2026-11-01T23:49:28Z | `https://ers.usda.gov/media/5443/2020-rural-urban-commuting-area-codes-census-tracts.csv` |

Per-file URL, retrieval time, byte count and SHA-256 are in `data/raw/manifest.jsonl` (local, gitignored because it can be large). Re-run `tractwise fetch` to regenerate.
<!-- END AUTO: raw-download-summary -->
