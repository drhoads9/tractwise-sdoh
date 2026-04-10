"""Pull ACS 5-year tract estimates from api.census.gov and assemble rate features."""

from __future__ import annotations

import os
import sys
import time
from typing import Iterable

import pandas as pd
import requests

from sdoh_tract.sentinel import clean_sentinel_dataframe
from sdoh_tract.variables import build_rate_columns, raw_columns_to_fetch

CENSUS_HOST = "https://api.census.gov"

# 50 states + DC (no Puerto Rico in this scaffold; add 72 if needed)
STATE_FIPS = [
    "01",
    "02",
    "04",
    "05",
    "06",
    "08",
    "09",
    "10",
    "11",
    "12",
    "13",
    "15",
    "16",
    "17",
    "18",
    "19",
    "20",
    "21",
    "22",
    "23",
    "24",
    "25",
    "26",
    "27",
    "28",
    "29",
    "30",
    "31",
    "32",
    "33",
    "34",
    "35",
    "36",
    "37",
    "38",
    "39",
    "40",
    "41",
    "42",
    "44",
    "45",
    "46",
    "47",
    "48",
    "49",
    "50",
    "51",
    "53",
    "54",
    "55",
    "56",
]


def _api_key(explicit: str | None) -> str:
    key = explicit or os.environ.get("CENSUS_API_KEY", "")
    if not key.strip():
        raise ValueError(
            "Census API key missing. Set environment variable CENSUS_API_KEY "
            "(never commit keys to the repository)."
        )
    return key.strip()


def _chunks(seq: list[str], size: int) -> Iterable[list[str]]:
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


def _get_json(
    url: str,
    params: dict[str, str],
    *,
    timeout: int = 120,
    max_retries: int = 6,
    sleep_base: float = 0.35,
) -> list:
    last_err: Exception | None = None
    for attempt in range(max_retries):
        try:
            r = requests.get(url, params=params, timeout=timeout)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(sleep_base * (2**attempt))
                continue
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            last_err = e
            time.sleep(sleep_base * (2**attempt))
    raise RuntimeError(f"Failed GET after retries: {url}") from last_err


def _rows_to_df(rows: list) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame()
    header, *body = rows
    return pd.DataFrame(body, columns=header)


def _tract_url(year: int) -> str:
    return f"{CENSUS_HOST}/data/{year}/acs/acs5"


def fetch_counties_for_state(year: int, state: str, api_key: str) -> list[str]:
    url = _tract_url(year)
    params = {"get": "NAME", "for": "county:*", "in": f"state:{state}", "key": api_key}
    df = _rows_to_df(_get_json(url, params))
    if df.empty:
        return []
    return df["county"].astype(str).str.zfill(3).tolist()


def _fetch_tract_chunk(
    year: int,
    variables: list[str],
    state: str,
    api_key: str,
    *,
    county: str | None,
    include_name: bool,
) -> pd.DataFrame:
    url = _tract_url(year)
    var_list = ",".join(["NAME"] + variables if include_name else variables)
    params: dict[str, str] = {"get": var_list, "for": "tract:*", "in": f"state:{state}", "key": api_key}
    if county is not None:
        params["in"] = f"state:{state} county:{county}"
    return _rows_to_df(_get_json(url, params))


def _merge_var_batches(
    year: int,
    state: str,
    api_key: str,
    var_batches: list[list[str]],
    *,
    county: str | None,
) -> pd.DataFrame:
    parts: list[pd.DataFrame] = []
    for i, batch in enumerate(var_batches):
        df = _fetch_tract_chunk(
            year,
            batch,
            state,
            api_key,
            county=county,
            include_name=(i == 0),
        )
        if df.empty:
            return pd.DataFrame()
        if i > 0 and "NAME" in df.columns:
            df = df.drop(columns=["NAME"])
        parts.append(df)
    out = parts[0]
    keys = ["state", "county", "tract"]
    for d in parts[1:]:
        out = out.merge(d, on=keys, how="outer")
    return out


def _fetch_state_tracts(
    year: int,
    state: str,
    api_key: str,
    var_batches: list[list[str]],
    *,
    sleep_s: float,
) -> pd.DataFrame:
    """Try all tracts in state; fall back to county-by-county if needed."""
    try:
        df = _merge_var_batches(year, state, api_key, var_batches, county=None)
        if not df.empty:
            time.sleep(sleep_s)
            return df
    except Exception:
        pass

    counties = fetch_counties_for_state(year, state, api_key)
    frames: list[pd.DataFrame] = []
    for co in counties:
        try:
            dfc = _merge_var_batches(year, state, api_key, var_batches, county=co)
            if not dfc.empty:
                frames.append(dfc)
        except Exception:
            continue
        time.sleep(sleep_s)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def fetch_acs_tracts_nationwide(
    year: int,
    api_key: str | None = None,
    *,
    states: list[str] | None = None,
    var_chunk_size: int = 42,
    sleep_s: float = 0.25,
    verbose: bool = False,
) -> pd.DataFrame:
    """
    Download ACS 5-year tract-level estimates for all variables needed by the 25 candidates.

    Parameters
    ----------
    year:
        ACS release year (e.g. 2024 for ``acs/acs5`` when published).
    api_key:
        Census API key; defaults to ``CENSUS_API_KEY`` env var.
    states:
        Optional subset of state FIPS (2-digit strings) for debugging.
    var_chunk_size:
        Variables per request (keep URL length within Census limits).
    sleep_s:
        Pause between state / county calls to reduce throttling.
    verbose:
        If True, print progress to stderr (state FIPS and row counts).
    """
    key = _api_key(api_key)
    if verbose:
        print(
            "Resolving ACS column list (hits Census API if group JSON is not cached)...",
            file=sys.stderr,
            flush=True,
        )
    cols = raw_columns_to_fetch(year, api_key=key)
    batches = list(_chunks(cols, var_chunk_size))
    if verbose:
        print(
            f"  {len(cols)} estimate columns; {len(batches)} variable batches per geography call.",
            file=sys.stderr,
            flush=True,
        )
    st_list = states if states is not None else STATE_FIPS
    frames: list[pd.DataFrame] = []
    for st in st_list:
        if verbose:
            print(f"State {st}: fetching tracts...", file=sys.stderr, flush=True)
        df = _fetch_state_tracts(year, st, key, batches, sleep_s=sleep_s)
        if verbose:
            print(f"  -> {len(df)} tract rows", file=sys.stderr, flush=True)
        if not df.empty:
            frames.append(df)
        time.sleep(sleep_s)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    est_cols = [c for c in out.columns if c.endswith("E")]
    out = clean_sentinel_dataframe(out, columns=est_cols)
    for c in ("state", "county", "tract"):
        if c in out.columns:
            out[c] = out[c].astype(str).str.zfill({"state": 2, "county": 3, "tract": 6}[c])
    return out


def rates_from_raw_acs(
    raw: pd.DataFrame,
    year: int,
    api_key: str | None = None,
) -> pd.DataFrame:
    """Clean sentinel values again (idempotent) and compute the 25 tract rates."""
    key = api_key  # only used for metadata cache misses when building rates
    est_cols = [c for c in raw.columns if c.endswith("E")]
    cleaned = clean_sentinel_dataframe(raw, columns=est_cols)
    return build_rate_columns(cleaned, year=year, api_key=key)
