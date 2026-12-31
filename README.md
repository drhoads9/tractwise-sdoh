# Tractwise (tractwise-sdoh)

Research code on **existing** area-deprivation indices (ADI, SVI, SDI): how ACS sampling error propagates into their scores and
into the classifications made at policy cutoffs. The project originally set out to build a new tract-level SDOH index; that
line was retired on 2026-12-16 (see [`docs/pivot_triage.md`](docs/pivot_triage.md) and the briefs in
[`docs/paper_dev_instructions/`](docs/paper_dev_instructions/)). The pre-pivot state is tagged `pre-pivot-index-construction`.

**Status:** Paper A (outcome-free; ADI classification ambiguity at the 85th/90th percentile cutoffs), phase A0 (feasibility).
No public software release is planned. Nothing here makes a predictive or causal claim.

## Layout

| Path | Purpose |
|------|---------|
| `src/tractwise/acs/` | ACS fetch (label-asserted, hashed cache), sentinel handling |
| `src/tractwise/uncertainty/` | Approximation and replicate-based SEs, coded-median SE imputation, seeded Monte Carlo engine |
| `src/tractwise/adi/` | Neighborhood Atlas ADI file loaders (Paper A reconstruction code goes here) |
| `src/tractwise/geo/`, `benchmarks.py`, `provenance.py` | Connecticut keys, RUCA/regions, SVI/SDI/ADI comparator loaders, provenance manifest |
| `src/tractwise/construct/` | **Frozen** index-construction code (kept for papers B/C/E); run through `tractwise legacy ...` |
| `src/tractwise/{derive,exclusions,pipeline}.py` | Tract SDOH derivation (frozen, still imported by `uncertainty/`) |
| `config/variables.yaml` | Tract SDOH variable registry (ACS cells, labels, orientation) |
| `docs/` | `open_questions.md` (decision log), `design_notes.md`, `data_manifest.md`, `pivot_triage.md`, `archive/` (retired spec and addendum) |
| `reports/` | Reports generated from code (`A_*`, `B_*`, `B2_*` are the frozen index-construction evidence) |
| `data/` | Local raw/interim/processed data (gitignored). ADI data is never committed or redistributed |

## Setup

Requires Python 3.10+ (developed on 3.12).

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e . --no-deps
export CENSUS_API_KEY="your_key"   # never commit; request at https://api.census.gov/data/key_signup.html
```

## Commands

```bash
tractwise verify-labels --acs-year 2024      # label assertion; stops with exit code 3 on any mismatch
tractwise fetch   --acs-year 2024            # label gate, then national tract pull (E and MOE), cached
tractwise derive  --acs-year 2024            # sentinel cleaning, derived variables, RUCA, exclusions
tractwise uncertainty --acs-year 2024        # SE for every registry variable (coded-median SEs imputed, OQ-NULLSE)
tractwise validate-vre --acs-year 2024       # approximation vs replicate SEs (add --download the first time)
tractwise mc-trial --acs-year 2024           # Monte Carlo engine trial with the reference scorer
tractwise check-release --acs-year 2025      # is ACS 2021-2025 on the Census API yet?
tractwise legacy --help                      # frozen index-construction commands (construct-*, housing3b-*, fetch-replication)
.venv/bin/pytest
```

The production vintage is ACS 2020-2024 (`--acs-year 2024`). Every stage takes `--acs-year`; no year is hard-coded.

## License

Code: Apache License 2.0 (`LICENSE`, `NOTICE`).

Published index values and reports are intended to be released under CC BY 4.0 (to be attached to the release
package in Phase 7). Input and comparison data keep their own terms (`docs/data_manifest.md`). ADI data from the
Neighborhood Atlas may not be redistributed and must never be committed; `data/` is gitignored.
