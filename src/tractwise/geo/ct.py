"""Connecticut identifier crosswalk (OQ-CT, option A).

ACS 2020-2024 identifies Connecticut tracts with the 2022+ planning-region county-equivalent codes (09110-09190).
Sources keyed to the legacy county codes (09001-09015) must be joined through a tract crosswalk. Tract boundaries did
not change; only the 5-digit state+county prefix did, and the six-digit tract code is identical. The canonical key
in this project is the current GEOID. The legacy GEOID is carried as `GEOID_LEGACY` so loaders can join either way.

The crosswalk comes from the USDA ERS 2020 RUCA file (`TractFIPS20` = legacy, `TractFIPS23` = current).
County-level mapping is NOT one to one (7 of 8 legacy counties split over 2-3 planning regions), so this module only
maps tracts, never counties.
"""

from __future__ import annotations

import pandas as pd

from tractwise.geo.ruca import ruca_path

LEGACY_CT_COUNTIES = ("09001", "09003", "09005", "09007", "09009", "09011", "09013", "09015")
CURRENT_CT_COUNTIES = ("09110", "09120", "09130", "09140", "09150", "09160", "09170", "09180", "09190")


def ct_crosswalk() -> pd.DataFrame:
    """Tract crosswalk with columns `geoid_legacy`, `geoid_current` (one row per Connecticut tract with both codes)."""
    d = pd.read_csv(ruca_path(), dtype=str, encoding="latin1", usecols=["TractFIPS20", "TractFIPS23"])
    d = d.dropna()
    d = d[d["TractFIPS20"].str.startswith("09") & d["TractFIPS23"].str.startswith("09")]
    out = d.rename(columns={"TractFIPS20": "geoid_legacy", "TractFIPS23": "geoid_current"}).reset_index(drop=True)
    assert out["geoid_legacy"].is_unique and out["geoid_current"].is_unique
    assert (out["geoid_legacy"].str[5:] == out["geoid_current"].str[5:]).all(), "tract codes must be identical"
    return out


def is_legacy_ct(geoid: pd.Series) -> pd.Series:
    return geoid.str[:5].isin(LEGACY_CT_COUNTIES)


def to_current_geoid(geoid: pd.Series, xwalk: pd.DataFrame | None = None) -> pd.Series:
    """Map legacy Connecticut GEOIDs to current ones; every other GEOID is returned unchanged.

    Legacy Connecticut GEOIDs with no match (for example water-only 99xx tracts) become NaN so the caller can count
    them; nothing is dropped silently.
    """
    xw = ct_crosswalk() if xwalk is None else xwalk
    mapping = dict(zip(xw["geoid_legacy"], xw["geoid_current"], strict=True))
    legacy = is_legacy_ct(geoid)
    out = geoid.copy()
    out[legacy] = geoid[legacy].map(mapping)
    return out


def attach_legacy_geoid(tracts: pd.DataFrame, xwalk: pd.DataFrame | None = None) -> pd.DataFrame:
    """Add `GEOID_LEGACY`: equal to GEOID outside Connecticut, the legacy code for matched Connecticut tracts, NaN otherwise."""
    xw = ct_crosswalk() if xwalk is None else xwalk
    mapping = dict(zip(xw["geoid_current"], xw["geoid_legacy"], strict=True))
    out = tracts.copy()
    ct = out["GEOID"].str[:5].isin(CURRENT_CT_COUNTIES)
    out["GEOID_LEGACY"] = out["GEOID"].where(~ct)
    out.loc[ct, "GEOID_LEGACY"] = out.loc[ct, "GEOID"].map(mapping)
    return out
