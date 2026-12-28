"""Benchmark indices for convergent validity (spec 7.4, 9.x). Benchmarks are not outcome data.

SVI 2022 (CDC/ATSDR; ACS 2018-2022, 2020 tracts) and SDI 2022 (Robert Graham Center; ACS 2018-2022). ADI (Neighborhood
Atlas) must be downloaded by the owner (registration) and is never committed or redistributed.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise import paths
from tractwise.provenance import ensure_manifest_entry

BENCH_DIR = paths.RAW_DIR / "benchmarks"
FILES = {
    "svi_2022": ("svi_2022_us.csv", "https://svi.cdc.gov/Documents/Data/2022/csv/states/SVI_2022_US.csv"),
    "sdi_2022": ("sdi_census_2022.csv", "https://www.aafp.org/assets/raw/upload/v1790365903/xl_sdi_census_2022.csv"),
    "sdi_2022_loadings": ("sdi_factor_loading_2018_2022.csv",
                          "https://www.aafp.org/assets/raw/upload/v1790368003/xl_sdi_factor_loading_2018_2022.csv"),
}


def register() -> None:
    for ds, (name, url) in FILES.items():
        f = BENCH_DIR / name
        if f.is_file():
            ensure_manifest_entry(f"benchmark_{ds}", url, f)


def load_svi_2022() -> pd.DataFrame:
    """SVI 2022 tract file: overall and theme percentile ranks (RPL_*, higher = more vulnerable; -999 = missing) and a
    like-for-like SVI without the minority-status theme (theme 3): percentile rank of SPL_THEME1 + 2 + 4."""
    cols = ["FIPS", "E_TOTPOP", "SPL_THEME1", "SPL_THEME2", "SPL_THEME3", "SPL_THEME4", "SPL_THEMES",
            "RPL_THEME1", "RPL_THEME2", "RPL_THEME3", "RPL_THEME4", "RPL_THEMES"]
    d = pd.read_csv(BENCH_DIR / FILES["svi_2022"][0], usecols=cols, dtype={"FIPS": str})
    d["GEOID"] = d["FIPS"].str.zfill(11)
    num = [c for c in cols if c not in ("FIPS",)]
    d[num] = d[num].where(d[num] > -900)
    ex = d["SPL_THEME1"] + d["SPL_THEME2"] + d["SPL_THEME4"]
    d["RPL_EX_MINORITY"] = ex.rank(pct=True)
    return d.drop(columns=["FIPS"]).set_index("GEOID")


def load_sdi_2022() -> pd.DataFrame:
    d = pd.read_csv(BENCH_DIR / FILES["sdi_2022"][0], encoding="utf-8-sig")
    d["GEOID"] = d["CENSUSTRACT_FIPS"].astype(str).str.zfill(11)
    return d.set_index("GEOID")[["SDI_score", "sdi", "CensusTract_population"]]


def adi_path():
    return BENCH_DIR / "adi"


SVI_HOUSING_ITEMS = {  # SVI 2022 housing items: our registry variable -> SVI estimate/percent columns (SVI documentation)
    "HOU_SVI_HBURD": ("E_HBURD", "EP_HBURD"),
    "HOU_MUNIT10": ("E_MUNIT", "EP_MUNIT"),
    "HOU_MOBILE": ("E_MOBILE", "EP_MOBILE"),
    "HOU_CROWD": ("E_CROWD", "EP_CROWD"),
}


def load_svi_housing_items() -> pd.DataFrame:
    """SVI 2022 housing items per tract: estimates (E_), percentages (EP_) and housing-unit denominators."""
    want = ["FIPS", "E_HU", "E_HH", "E_HBURD", "EP_HBURD", "E_MUNIT", "EP_MUNIT", "E_MOBILE", "EP_MOBILE", "E_CROWD", "EP_CROWD"]
    head = pd.read_csv(BENCH_DIR / FILES["svi_2022"][0], nrows=0).columns
    cols = [c for c in want if c in head]
    d = pd.read_csv(BENCH_DIR / FILES["svi_2022"][0], usecols=cols, dtype={"FIPS": str})
    d["GEOID"] = d["FIPS"].str.zfill(11)
    num = [c for c in cols if c != "FIPS"]
    d[num] = d[num].where(d[num] > -900)
    return d.drop(columns=["FIPS"]).set_index("GEOID")
