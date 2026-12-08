"""USDA ERS 2020 RUCA tract crosswalk.

The 2020 RUCA file is defined on 2020 census tracts (the same tract vintage as ACS 2020-2024), so no
2010->2020 mapping is needed for the production index. The file carries two tract keys:
`TractFIPS20` (2020 Census tract codes) and `TractFIPS23` (2023 geography). They differ only where
county-equivalents changed (Connecticut: counties replaced by planning regions in 2022+ ACS products).
Both keys are loaded so ACS GEOIDs can be matched whichever convention the vintage uses.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from tractwise import paths
from tractwise.provenance import append_manifest, sha256_file

RUCA_URL = "https://ers.usda.gov/media/5443/2020-rural-urban-commuting-area-codes-census-tracts.csv?v=95931"
RUCA_FILE = "ruca2020_tracts.csv"


def ruca_path() -> Path:
    return paths.RAW_DIR / "ruca" / RUCA_FILE


def download_ruca(force: bool = False) -> Path:
    import requests

    p = ruca_path()
    if p.is_file() and not force:
        return p
    p.parent.mkdir(parents=True, exist_ok=True)
    r = requests.get(RUCA_URL, timeout=300)
    r.raise_for_status()
    p.write_bytes(r.content)
    append_manifest(
        {
            "dataset": "usda_ers_ruca_2020_tracts",
            "url": RUCA_URL,
            "bytes": len(r.content),
            "sha256": sha256_file(p),
        }
    )
    return p


def load_ruca() -> pd.DataFrame:
    """Long lookup keyed by GEOID (union of TractFIPS20 and TractFIPS23)."""
    p = download_ruca()
    d = pd.read_csv(p, dtype=str, encoding="latin1")
    keep = ["PrimaryRUCA", "SecondaryRUCA", "Population", "LandArea", "PopDensity"]
    parts = []
    for key in ("TractFIPS20", "TractFIPS23"):
        t = d[[key, *keep]].rename(columns={key: "GEOID"})
        t["ruca_key"] = key
        parts.append(t)
    out = pd.concat(parts, ignore_index=True).drop_duplicates(subset=["GEOID"], keep="first")
    out["ruca_primary"] = pd.to_numeric(out["PrimaryRUCA"], errors="coerce")
    out["ruca_secondary"] = pd.to_numeric(out["SecondaryRUCA"], errors="coerce")
    # 99 = not coded (e.g., zero-population tracts)
    out["ruca_primary"] = out["ruca_primary"].mask(out["ruca_primary"] == 99)
    out["ruca_pop2020"] = pd.to_numeric(out["Population"], errors="coerce")
    out["ruca_density"] = pd.to_numeric(out["PopDensity"], errors="coerce")
    return out[["GEOID", "ruca_primary", "ruca_secondary", "ruca_pop2020", "ruca_density", "ruca_key"]]


def attach_ruca(tracts: pd.DataFrame, *, urban_max: int = 3) -> pd.DataFrame:
    """Left-join RUCA onto a frame with GEOID; add `rural` (RUCA > urban_max). urban_max is configurable."""
    ruca = load_ruca()
    out = tracts.merge(ruca, on="GEOID", how="left", validate="one_to_one")
    # float 1.0 / 0.0 / NaN so it stays numeric (urban = RUCA 1..urban_max)
    out["ruca_urban"] = (out["ruca_primary"] <= urban_max).astype("float64").where(out["ruca_primary"].notna())
    return out
