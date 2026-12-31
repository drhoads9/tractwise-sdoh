"""Area Deprivation Index (Neighborhood Atlas) aggregated from block groups to tracts, for convergent validity only.

The ADI file is owner-downloaded (registration required), lives in `data/raw/benchmarks/adi/` (gitignored) and must never
be committed or redistributed. The Atlas states that linking ADI to tracts is "not a validated approach"; the tract values
here are a population-weighted mean of block-group national percentile ranks, used only as a benchmark.

What the file contains: ADI_NATRANK (national percentile 1-100, higher = more deprived) and ADI_STATERNK (state decile),
or a suppression code (GQ, PH, GQ-PH, QDI). The "standardized ADI" of the Medical Care 2025 comparison (standardized input
elements, equal weights) cannot be reconstructed from this file; it needs the 17 block-group inputs. That is an owner
decision (OQ-ADI-STD), so only the published (non-standardized) rank is provided here.

Block-group populations (ACS 2020-2024 B01003_001E, public) are fetched once and cached in the same gitignored folder.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from tractwise import benchmarks, paths
from tractwise.acs.metadata import CENSUS_HOST, DATASET, census_api_key

POP_CACHE = "bg_population_acs{year}.parquet"
MIN_SCORED_POP_SHARE = 0.5  # primary tract value requires scored block groups to cover >= 50% of the tract's population


def find_adi_file(path: str | Path | None = None, vintage: int = 2024) -> Path:
    """Official Atlas block-group file. Files live in data/raw/benchmarks/adi/<vintage>/ (never committed)."""
    p = Path(path) if path else benchmarks.adi_path()
    if p.is_dir() and (p / str(vintage)).is_dir():
        p = p / str(vintage)
    if p.is_dir():
        files = sorted(p.glob("*block_group*.csv")) or sorted(f for f in p.glob("*.csv"))
        if not files:
            raise FileNotFoundError(f"no ADI csv in {p}")
        return files[0]
    return p


def load_adi_blockgroups(path: str | Path | None = None, vintage: int = 2024) -> pd.DataFrame:
    f = find_adi_file(path, vintage)
    d = pd.read_csv(f, dtype=str)
    gj = d["GISJOIN"]  # the 2015 file's FIPS column is corrupted (scientific notation); GISJOIN is intact in every vintage
    d["FIPS"] = gj.str[1:3] + gj.str[4:7] + gj.str[8:14] + gj.str[14]
    raw = d["ADI_NATRANK"].str.strip()
    d["adi_natrank"] = pd.to_numeric(raw, errors="coerce")
    d["suppression"] = np.where(d["adi_natrank"].isna(), raw, "")
    return d[["FIPS", "adi_natrank", "suppression"]]


def fetch_bg_population(year: int = 2024) -> pd.DataFrame:
    """ACS 5-year B01003_001E by block group (cached parquet, gitignored)."""
    cache = benchmarks.adi_path() / POP_CACHE.format(year=year)
    if cache.is_file():
        return pd.read_parquet(cache)
    key = census_api_key()
    states = [f"{i:02d}" for i in range(1, 57) if i not in (3, 7, 14, 43, 52)]  # 50 states + DC
    rows = []
    with requests.Session() as s:
        for st in states:
            r = s.get(f"{CENSUS_HOST}/data/{year}/{DATASET}",
                      params={"get": "B01003_001E", "for": "block group:*", "in": f"state:{st} county:* tract:*", "key": key},
                      timeout=180)
            r.raise_for_status()
            j = json.loads(r.content)
            df = pd.DataFrame(j[1:], columns=j[0])
            df["FIPS"] = df["state"] + df["county"] + df["tract"] + df["block group"]
            rows.append(df[["FIPS", "B01003_001E"]])
    out = pd.concat(rows, ignore_index=True)
    out["pop"] = pd.to_numeric(out["B01003_001E"], errors="coerce").clip(lower=0)
    out = out[["FIPS", "pop"]]
    cache.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(cache)
    return out


def load_adi_tracts(path: str | Path | None = None, year: int = 2024) -> pd.DataFrame:
    """Tract-level ADI benchmark columns (index GEOID):
    ADI_natrank_popw  population-weighted mean of scored block-group national ranks (primary; needs >= 50% scored pop share)
    ADI_natrank_mean  unweighted mean of scored block-group ranks (sensitivity; same tract set)
    """
    bg = load_adi_blockgroups(path)
    pop = fetch_bg_population(year)
    d = bg.merge(pop, on="FIPS", how="left")
    d["GEOID"] = d["FIPS"].str[:11]
    d["pop"] = d["pop"].fillna(0.0)
    scored = d["adi_natrank"].notna()
    g = d.assign(w=np.where(scored, d["pop"], 0.0), wr=lambda x: x["w"] * x["adi_natrank"].fillna(0.0)).groupby("GEOID")
    agg = pd.DataFrame({
        "n_bg": g.size(), "n_bg_scored": g["adi_natrank"].count(),
        "pop_total": g["pop"].sum(), "pop_scored": g["w"].sum(), "sum_wr": g["wr"].sum(),
        "mean_unw": g["adi_natrank"].mean(),
    })
    share = (agg["pop_scored"] / agg["pop_total"].replace(0, np.nan)).fillna(0.0)
    ok = (share >= MIN_SCORED_POP_SHARE) & (agg["pop_scored"] > 0)
    out = pd.DataFrame(index=agg.index)
    out["ADI_natrank_popw"] = (agg["sum_wr"] / agg["pop_scored"]).where(ok)
    out["ADI_natrank_mean"] = agg["mean_unw"].where(ok)
    out.attrs["coverage"] = {
        "block_groups": int(len(d)), "block_groups_scored": int(scored.sum()),
        "suppressed": d.loc[~scored, "suppression"].value_counts().to_dict(),
        "tracts": int(len(agg)), "tracts_with_value": int(ok.sum()),
        "tracts_partial_scored": int(((agg["n_bg_scored"] < agg["n_bg"]) & ok).sum()),
    }
    return out
