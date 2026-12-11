# Tractwise (tractwise-sdoh)

Open, refreshable census tract-level Social Determinants of Health (SDOH) index built from ACS 5-year estimates, with ACS
sampling uncertainty carried into the scores. The work plan, gates, and design decisions are in
[`sdoh_index_agent_spec.md`](sdoh_index_agent_spec.md); running notes are in [`docs/`](docs/).

**Status: Phase 1 (data layer) complete; awaiting owner review at Checkpoint A** ([`reports/A_data_inventory.md`](reports/A_data_inventory.md)).
Nothing here makes a predictive claim. The validation target is non-inferiority to established indices, to be tested only
after the analysis plan is frozen.

## Layout

| Path | Purpose |
|------|---------|
| `config/variables.yaml` | Variable registry: every ACS cell, numerator/denominator, orientation, expected labels |
| `config/legacy_definitions.yaml` | Pre-rewrite variable logic, kept only for the Report A diff |
| `src/tractwise/` | Package (`acs/` fetch and label assertion, `geo/` RUCA and regions, `derive.py`, `exclusions.py`, `inventory.py`) |
| `tests/` | Unit tests (`pytest`) |
| `docs/` | `design_notes.md`, `open_questions.md`, `data_manifest.md` |
| `reports/` | Checkpoint reports |
| `data/` | Local raw/interim/processed data (gitignored) |

## Setup

Requires Python 3.10+ (developed on 3.12).

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e . --no-deps
export CENSUS_API_KEY="your_key"   # never commit; request at https://api.census.gov/data/key_signup.html
```

## Phase 1 commands

```bash
tractwise verify-labels --acs-year 2024      # label assertion; stops with exit code 3 on any mismatch
tractwise fetch   --acs-year 2024            # label gate, then national tract pull (E and MOE), cached
tractwise derive  --acs-year 2024            # sentinel cleaning, derived variables, RUCA, exclusions
tractwise inventory --acs-year 2024          # writes reports/A_data_inventory.md
tractwise uncertainty --acs-year 2024        # Phase 2: SE for every variable (coded-income SEs imputed, OQ-NULLSE)
tractwise validate-vre --acs-year 2024       # Phase 2: approximation vs replicate SEs (add --download first time)
tractwise mc-trial --acs-year 2024           # Phase 2: Monte Carlo engine trial with the REFERENCE scorer (not the index)
tractwise construct-domains --acs-year 2024  # Phase 3: domain grid (about 8 min)
tractwise construct-transport --acs-year 2024  # Phase 3: transportation stratification grid
tractwise construct-composite --acs-year 2024  # Phase 3: composite grid
tractwise fetch-replication                  # Phase 3: ACS 2015-2019 and 2018-2022 for replication/stability
tractwise construct-stability                # Phase 3: subgroup and vintage stability of loadings
tractwise construct-convergent               # Phase 3: SVI / SDI (ADI when supplied) / poverty
tractwise construct-gate                     # Phase 3: optional-domain and candidate gate
tractwise construct-mc                       # Phase 3: Monte Carlo reliability for candidate specs
tractwise construct-report-tables            # Phase 3: changer tables and figures
tractwise construct-report                   # Phase 3: writes reports/B_construction.md (Checkpoint B)
tractwise housing3b-a                        # Phase 3b Part A: housing variant tests (docs/addenda/sdoh_phase3b_addendum.md)
tractwise housing3b-svi                      # Phase 3b: SVI housing-item reproduction on ACS 2022
tractwise housing3b-b --mc --convergent      # Phase 3b Part B: composites, importance weights, Monte Carlo, convergent validity
tractwise housing3b-report                   # Phase 3b: writes reports/B2_housing_composite.md (Checkpoint B2)
tractwise housing3b-a                        # Phase 3b Part A: housing variant tests (docs/addenda/sdoh_phase3b_addendum.md)
tractwise housing3b-svi                      # Phase 3b: SVI housing-item reproduction on ACS 2022
tractwise housing3b-b --mc --convergent      # Phase 3b Part B: composites, importance weights, Monte Carlo, convergent validity
tractwise housing3b-report                   # Phase 3b: writes reports/B2_housing_composite.md (Checkpoint B2)
.venv/bin/pytest
```

The production vintage is ACS 2020-2024 (`--acs-year 2024`) on 2020 tract boundaries; 50 states + DC.

## License

Code: Apache License 2.0 (`LICENSE`, `NOTICE`).

Published index values and reports are intended to be released under CC BY 4.0 (to be attached to the release
package in Phase 7). Input and comparison data keep their own terms (`docs/data_manifest.md`). ADI data from the
Neighborhood Atlas may not be redistributed and must never be committed; `data/` is gitignored.
