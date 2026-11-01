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
| Census ACS Variance Replicate Estimate table list | 2020-2024 | Public domain | Used only to determine which tables have tract-level replicates (see Report A, VERIFY item 3) |

## Not fetched / pending

- Benchmarks (SVI, SDI, ADI, poverty baseline): not fetched. ADI requires a registered download that the owner will supply.
- Outcomes (USALEEP, CDC WONDER, COVID, overdose, PLACES, Medicare GV): not fetched; blocked by the analysis-plan freeze.
- USDA RUCA 2010 and a 2010/2020 crosswalk: needed for the 2015-2019 and USALEEP-matched runs; not fetched.
- Non-ACS food access and transit supply data: not fetched (owner decisions OQ-FOOD, OQ-S5: default is not to use).

## Auto-generated download summary

Rewritten by `tractwise fetch` and `tractwise inventory`.

<!-- BEGIN AUTO: raw-download-summary -->
<!-- END AUTO: raw-download-summary -->
