"""Fetch ACS 5-year tract data (estimates and MOEs) with a hashed on-disk response cache."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests

from tractwise import paths
from tractwise.acs.metadata import CENSUS_HOST, DATASET, census_api_key
from tractwise.provenance import append_manifest, redact_url, sha256_bytes
from tractwise.registry import Registry, moe_cell

# 50 states + DC. Puerto Rico (72) is excluded and the exclusion is documented
# (docs/design_notes.md, docs/open_questions.md OQ-PR): most benchmark and outcome sources are
# 50-state + DC, and PR RUCA/tract coverage differs.
STATE_FIPS = [
    "01", "02", "04", "05", "06", "08", "09", "10", "11", "12", "13", "15", "16", "17", "18", "19",
    "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35",
    "36", "37", "38", "39", "40", "41", "42", "44", "45", "46", "47", "48", "49", "50", "51", "53",
    "54", "55", "56",
]

BATCH_SIZE = 45  # Census limit is 50 variables per call (NAME counts)
GEO_COLS = ["state", "county", "tract"]


def raw_cache_dir(year: int) -> Path:
    d = paths.RAW_DIR / "acs" / str(year)
    d.mkdir(parents=True, exist_ok=True)
    return d


def request_columns(registry: Registry) -> list[str]:
    """Every E cell and its M twin, in deterministic order."""
    cols: list[str] = []
    for e in registry.estimate_cells():
        cols += [e, moe_cell(e)]
    return cols


def make_batches(columns: list[str], size: int = BATCH_SIZE) -> list[list[str]]:
    return [columns[i : i + size] for i in range(0, len(columns), size)]


def _batch_tag(batch: list[str]) -> str:
    return hashlib.sha256(",".join(batch).encode()).hexdigest()[:10]


def _get_json(session: requests.Session, url: str, params: dict[str, str], retries: int = 6) -> tuple[bytes, str]:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = session.get(url, params=params, timeout=180)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (2**attempt))
                continue
            if r.status_code == 204:
                return b"[]", r.url
            r.raise_for_status()
            return r.content, r.url
        except (requests.RequestException, ValueError) as e:  # pragma: no cover - network
            last = e
            time.sleep(1.5 * (2**attempt))
    raise RuntimeError(f"GET failed after {retries} attempts: {redact_url(url)}") from last


def _fetch_one(
    session: requests.Session,
    year: int,
    state: str,
    batch: list[str],
    include_name: bool,
    key: str,
    cache_dir: Path,
    county: str | None = None,
) -> list[list[str]]:
    tag = _batch_tag(batch)
    suffix = f"_c{county}" if county else ""
    cache_file = cache_dir / f"state{state}{suffix}_{tag}{'_n' if include_name else ''}.json"
    if cache_file.is_file():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    get = ",".join((["NAME"] if include_name else []) + batch)
    params = {"get": get, "for": "tract:*", "in": f"state:{state}" + (f" county:{county}" if county else ""), "key": key}
    url = f"{CENSUS_HOST}/data/{year}/{DATASET}"
    content, full_url = _get_json(session, url, params)
    rows = json.loads(content)
    if not rows or len(rows) < 2:
        raise RuntimeError(f"empty response for state {state} batch {tag} ({redact_url(full_url)})")
    cache_file.write_bytes(content)
    append_manifest(
        {
            "dataset": f"census_acs5_{year}_tract",
            "url": full_url,
            "bytes": len(content),
            "sha256": sha256_bytes(content),
            "rows": len(rows) - 1,
            "n_vars": len(batch),
            "state": state,
            "county": county,
            "year": year,
            "file": str(cache_file.relative_to(paths.ROOT)),
        }
    )
    return rows


def _state_frame(
    session: requests.Session,
    year: int,
    state: str,
    batches: list[list[str]],
    key: str,
    cache_dir: Path,
) -> pd.DataFrame:
    parts: list[pd.DataFrame] = []
    for i, b in enumerate(batches):
        rows = _fetch_one(session, year, state, b, i == 0, key, cache_dir)
        df = pd.DataFrame(rows[1:], columns=rows[0])
        parts.append(df)
    base = parts[0]
    base_n = len(base)
    for p in parts[1:]:
        if len(p) != base_n:
            raise RuntimeError(f"state {state}: batch row counts disagree ({base_n} vs {len(p)})")
        base = base.merge(p, on=GEO_COLS, how="outer", validate="one_to_one")
    if len(base) != base_n:
        raise RuntimeError(f"state {state}: merge changed row count ({base_n} -> {len(base)})")
    return base


def fetch_tracts(
    registry: Registry,
    year: int,
    *,
    states: list[str] | None = None,
    workers: int = 4,
    verbose: bool = True,
) -> pd.DataFrame:
    """Return a DataFrame (one row per tract) with GEOID, NAME, state/county/tract, and raw numeric E/M columns.

    Raw numeric means strings coerced to float64 with sentinel integers still present (lossless).
    """
    key = census_api_key()
    cols = request_columns(registry)
    batches = make_batches(cols)
    cache_dir = raw_cache_dir(year)
    st_list = states or STATE_FIPS
    session = requests.Session()
    frames: dict[str, pd.DataFrame] = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_state_frame, session, year, st, batches, key, cache_dir): st for st in st_list}
        for f in as_completed(futs):
            st = futs[f]
            frames[st] = f.result()  # raises (fail loudly) on any state failure
            if verbose:
                print(f"  state {st}: {len(frames[st]):>5} tracts  ({time.time() - t0:5.0f}s)", file=sys.stderr, flush=True)
    df = pd.concat([frames[s] for s in st_list], ignore_index=True)
    for c, w in (("state", 2), ("county", 3), ("tract", 6)):
        df[c] = df[c].astype(str).str.zfill(w)
    df.insert(0, "GEOID", df["state"] + df["county"] + df["tract"])
    if df["GEOID"].duplicated().any():
        raise RuntimeError("duplicate GEOIDs after fetch")
    num_cols = [c for c in df.columns if c not in ("GEOID", "NAME", *GEO_COLS)]
    df[num_cols] = df[num_cols].apply(pd.to_numeric, errors="coerce").astype("float64")
    return df


def raw_parquet_path(year: int) -> Path:
    return paths.INTERIM_DIR / f"acs{year}_5yr_tract_raw.parquet"


def clean_parquet_path(year: int) -> Path:
    return paths.INTERIM_DIR / f"acs{year}_5yr_tract_clean.parquet"
