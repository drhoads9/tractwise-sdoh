Cached ACS group layouts live in `{year}/*.json` (for example `2024/B15003.json`).

Populate them with network access:

```bash
export CENSUS_API_KEY="…"
python scripts/download_acs_group_metadata.py --year 2024
```

The ingestion code falls back to these files when present so label-based column selection works without repeated metadata calls.
