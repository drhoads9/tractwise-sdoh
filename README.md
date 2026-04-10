# Tractwise (tractwise-sdoh)

Tractwise is a toolkit and notebook workflow for census tract-level Social Determinants of Health (SDOH) scoring using **ACS 5-year** estimates via the [Census Bureau API](https://www.census.gov/data/developers/data-sets/acs-5year.html). Higher constructed rates indicate **greater deprivation** unless noted (e.g. median income is inverted after z-scoring in analysis).

## Layout

| Path | Purpose |
|------|---------|
| `data/` | Local extracts (gitignored) |
| `notebooks/` | Redundancy screening and EFA pipeline |
| `src/sdoh_tract/` | Importable Python package |
| `tests/` | Unit tests |

## Setup

### Python on macOS (recommended)

Apple's system `python3` often links against **LibreSSL**, which triggers `urllib3` v2 `NotOpenSSLWarning` and is a poor fit for scientific stacks. Use Homebrew Python 3.11+ (OpenSSL-linked), then recreate the venv:

```bash
brew install python@3.12   # or python@3.11

cd tractwise-sdoh
chmod +x scripts/recreate_venv_brew.sh
./scripts/recreate_venv_brew.sh
source .venv/bin/activate
```

The script picks `python@3.12` or `python@3.11` from Homebrew (`brew --prefix`), creates `.venv`, upgrades `pip`, and runs `pip install -e ".[analysis]"`. The last line it prints should show **`ssl.OPENSSL_VERSION: ... OpenSSL ...`** (not LibreSSL).

### Manual venv (Linux, CI, or non-Homebrew Python)

Requires **Python 3.10+**.

```bash
cd tractwise-sdoh
python -m venv .venv
source .venv/bin/activate
pip install -U pip setuptools wheel
pip install -e ".[analysis]"
```

Dependencies pin **`urllib3<2`**, which removes the common macOS LibreSSL + urllib3 v2 warning even if you temporarily use Apple's `python3`; Homebrew Python remains the better long-term base.

Set your API key (required for large pulls). **Never commit keys.** If a key was pasted into chat or a public issue, rotate it at the [Census key signup page](https://api.census.gov/data/key_signup.html).

```bash
export CENSUS_API_KEY="your_key"
```

Optional but recommended before a long nationwide pull (caches table shells for label-based columns):

```bash
python scripts/download_acs_group_metadata.py --year 2024
```

## Fetch tract-level ACS

Programmatic use:

```python
from sdoh_tract import fetch_acs_tracts_nationwide, rates_from_raw_acs

raw = fetch_acs_tracts_nationwide(year=2024, api_key=None)  # or os.environ["CENSUS_API_KEY"]
tracts = rates_from_raw_acs(raw, year=2024)
tracts.to_parquet("data/acs_tract_rates_2024.parquet")
```

CLI (after `pip install -e .`):

```bash
tractwise-fetch-acs --year 2024 --output data/acs_tract_rates_2024.parquet
# Long pulls: progress lines on stderr
tractwise-fetch-acs --year 2024 --states 01 --verbose -o data/al.parquet
```

**Notes**

- The API returns **strings**; numeric columns are coerced after **sentinel cleaning** (`-666666666`, `-999999999`, and other negative integer sentinels → null).
- Nationwide tract pulls iterate **state FIPS** (and counties when required). Respect Census [query limits](https://www.census.gov/data/developers/guidance/api-user-guide.html); use caching and backoff (implemented with basic retry).
- **Validate** B-table suffixes against the official variable list for your vintage:  
  `https://api.census.gov/data/{year}/acs/acs5/variables.html`  
  Shell changes between ACS releases can shift line numbers (especially `B01001`, `B15003`, `C24010`, `B28002`).

## Methods alignment

The notebooks mirror the staged pipeline: domain definition → redundancy → KMO/Bartlett → diagnostic EFA (parallel analysis / scree) → domain PAF/MINRES → component scores → second-order composite. Transportation stratification (RUCA) is stubbed for merge with USDA ERS crosswalks.

## License

MIT (adjust if your institution requires otherwise).
