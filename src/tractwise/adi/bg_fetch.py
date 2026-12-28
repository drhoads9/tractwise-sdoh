"""Fetch ACS 5-year block-group estimates and MOEs (state-wise, hashed on-disk cache, provenance manifest)."""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests

from tractwise import paths
from tractwise.acs.fetch import STATE_FIPS, _batch_tag, _get_json, make_batches
from tractwise.acs.metadata import CENSUS_HOST, DATASET, census_api_key
from tractwise.provenance import append_manifest, sha256_bytes

STATES_WITH_PR = [*STATE_FIPS, "72"]  # Paper A includes Puerto Rico in the ranking universe (OQ-A-PR)


def cache_dir(year: int, geo: str = "bg") -> Path:
    d = paths.RAW_DIR / "acs" / f"{year}_{geo}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _one(session: requests.Session, year: int, state: str, batch: list[str], key: str, geo: str, cdir: Path) -> list[list[str]]:
    tag = _batch_tag(batch)
    f = cdir / f"state{state}_{tag}.json"
    if f.is_file():
        return json.loads(f.read_text(encoding="utf-8"))
    if geo == "bg":
        params = {"get": ",".join(batch), "for": "block group:*", "in": f"state:{state} county:* tract:*", "key": key}
    elif geo == "tract":
        params = {"get": ",".join(batch), "for": "tract:*", "in": f"state:{state} county:*", "key": key}
    elif geo == "county":
        params = {"get": ",".join(batch), "for": "county:*", "in": f"state:{state}", "key": key}
    else:  # state
        params = {"get": ",".join(batch), "for": f"state:{state}", "key": key}
    content, url = _get_json(session, f"{CENSUS_HOST}/data/{year}/{DATASET}", params)
    rows = json.loads(content)
    if not rows or len(rows) < 2:
        raise RuntimeError(f"empty response: state {state} batch {tag} geo {geo}")
    f.write_bytes(content)
    from tractwise.provenance import redact_url

    append_manifest({"dataset": f"census_acs5_{year}_{geo}", "url": redact_url(url), "bytes": len(content), "sha256": sha256_bytes(content),
                     "rows": len(rows) - 1, "n_vars": len(batch), "state": state, "year": year, "file": str(f.relative_to(paths.ROOT))})
    return rows


def _state_frame(session, year, state, batches, key, geo, cdir) -> pd.DataFrame:
    geo_cols = {"bg": ["state", "county", "tract", "block group"], "tract": ["state", "county", "tract"], "county": ["state", "county"], "state": ["state"]}[geo]
    parts = []
    for b in batches:
        rows = _one(session, year, state, b, key, geo, cdir)
        parts.append(pd.DataFrame(rows[1:], columns=rows[0]))
    base = parts[0]
    n0 = len(base)
    for p in parts[1:]:
        if len(p) != n0:
            raise RuntimeError(f"state {state}: batch row counts disagree ({n0} vs {len(p)})")
        base = base.merge(p, on=geo_cols, how="outer", validate="one_to_one")
    if len(base) != n0:
        raise RuntimeError(f"state {state}: merge changed the row count")
    return base


def fetch(year: int, cells: list[str], *, geo: str = "bg", states: list[str] | None = None, workers: int = 4, verbose: bool = True) -> pd.DataFrame:
    """Return a frame indexed by GEOID (12-digit block group, 11-digit tract, 5-digit county) with raw numeric E and M columns.

    Raw numeric: strings coerced to float64, Census sentinel integers still present (cleaning is a pure function of raw, as for tracts).
    """
    key = census_api_key()
    cols = [c + s for c in cells for s in ("E", "M")]
    batches = make_batches(cols, 48)
    cdir = cache_dir(year, geo)
    st_list = states or STATES_WITH_PR
    frames: dict[str, pd.DataFrame] = {}
    t0 = time.time()
    with requests.Session() as session, ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_state_frame, session, year, st, batches, key, geo, cdir): st for st in st_list}
        for fut in as_completed(futs):
            st = futs[fut]
            frames[st] = fut.result()
            if verbose:
                print(f"  {geo} state {st}: {len(frames[st]):>6} rows ({time.time() - t0:5.0f}s)", file=sys.stderr, flush=True)
    df = pd.concat([frames[s] for s in st_list], ignore_index=True)
    width = {"bg": [("state", 2), ("county", 3), ("tract", 6), ("block group", 1)], "tract": [("state", 2), ("county", 3), ("tract", 6)], "county": [("state", 2), ("county", 3)], "state": [("state", 2)]}[geo]
    geoid = df[width[0][0]].astype(str).str.zfill(width[0][1])
    for c, w in width[1:]:
        geoid = geoid + df[c].astype(str).str.zfill(w)
    df.insert(0, "GEOID", geoid)
    if df["GEOID"].duplicated().any():
        raise RuntimeError("duplicate GEOIDs after fetch")
    num = [c for c in df.columns if c not in ("GEOID", *[w[0] for w in width])]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce").astype("float64")
    return df.set_index("GEOID").drop(columns=[w[0] for w in width])
