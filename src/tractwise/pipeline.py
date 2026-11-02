"""Phase 1 orchestration: label gate -> fetch -> sentinel clean -> derive -> RUCA -> exclusions."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from tractwise import paths
from tractwise.acs import fetch as acs_fetch
from tractwise.acs.metadata import assert_labels_or_stop
from tractwise.acs.sentinel import clean_frame
from tractwise.derive import DerivedResult, derive_all
from tractwise.exclusions import build_exclusion_table
from tractwise.flags import build_flags
from tractwise.geo.ct import attach_legacy_geoid
from tractwise.geo.ruca import attach_ruca
from tractwise.provenance import write_data_manifest_block
from tractwise.registry import Registry, moe_cell


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def derived_paths(year: int) -> dict[str, Path]:
    return {
        "values": paths.PROCESSED_DIR / f"acs{year}_derived_values.parquet",
        "reasons": paths.PROCESSED_DIR / f"acs{year}_derived_reasons.parquet",
        "tracts": paths.PROCESSED_DIR / f"acs{year}_tracts.parquet",
        "exclusions": paths.PROCESSED_DIR / f"acs{year}_exclusions.parquet",
        "flags": paths.PROCESSED_DIR / f"acs{year}_flags.parquet",
        "sentinels": paths.INTERIM_DIR / f"acs{year}_sentinel_counts.parquet",
        "fit": paths.PROCESSED_DIR / f"acs{year}_net_pov_fit.json",
    }


def fetch_stage(registry: Registry, year: int, *, states: list[str] | None = None, workers: int = 4) -> pd.DataFrame:
    """Label gate (stops on failure), then fetch and persist the lossless raw numeric table."""
    _log(f"[1/2] label assertion for ACS 5-year {year} ...")
    assert_labels_or_stop(registry, year)
    _log("      all registry cells pass; fetching tracts ...")
    raw = acs_fetch.fetch_tracts(registry, year, states=states, workers=workers)
    paths.INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    out = acs_fetch.raw_parquet_path(year) if states is None else acs_fetch.raw_parquet_path(year).with_name(
        f"acs{year}_5yr_tract_raw_subset.parquet"
    )
    raw.to_parquet(out, index=False)
    write_data_manifest_block()
    _log(f"      wrote {len(raw):,} tracts x {raw.shape[1]} columns -> {out.relative_to(paths.ROOT)}")
    return raw


@dataclass
class Phase1Output:
    tracts: pd.DataFrame
    clean: pd.DataFrame
    derived: DerivedResult
    exclusions: pd.DataFrame
    sentinel_counts: pd.DataFrame
    flags: pd.DataFrame


def derive_stage(registry: Registry, year: int, raw: pd.DataFrame | None = None, *, urban_max: int = 3) -> Phase1Output:
    if raw is None:
        raw = pd.read_parquet(acs_fetch.raw_parquet_path(year))
    cells = registry.estimate_cells()
    clean_cells, sentinel_counts = clean_frame(raw, cells, moe_cell)
    meta = raw[["GEOID", "NAME", "state", "county", "tract"]].copy()
    clean = pd.concat([meta, clean_cells], axis=1)

    derived = derive_all(clean, registry)
    tracts = attach_ruca(meta, urban_max=urban_max)
    tracts.index = meta.index
    tracts = attach_legacy_geoid(tracts)
    excl = build_exclusion_table(tracts, derived, registry)
    flags = build_flags(clean)

    p = derived_paths(year)
    paths.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    paths.INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    acs_fetch.clean_parquet_path(year).parent.mkdir(parents=True, exist_ok=True)
    clean.to_parquet(acs_fetch.clean_parquet_path(year), index=False)
    derived.values.assign(GEOID=meta["GEOID"].to_numpy()).to_parquet(p["values"], index=False)
    derived.reasons.astype(str).assign(GEOID=meta["GEOID"].to_numpy()).to_parquet(p["reasons"], index=False)
    tracts.to_parquet(p["tracts"], index=False)
    excl.to_parquet(p["exclusions"], index=False)
    flags.to_parquet(p["flags"], index=False)
    sentinel_counts.to_parquet(p["sentinels"], index=False)
    if derived.net_pov_fit is not None:
        p["fit"].write_text(json.dumps(derived.net_pov_fit, indent=2))
    return Phase1Output(tracts, clean, derived, excl, sentinel_counts, flags)


def load_phase1(registry: Registry, year: int) -> Phase1Output:
    """Re-load persisted Phase 1 artifacts (for the inventory report)."""
    p = derived_paths(year)
    clean = pd.read_parquet(acs_fetch.clean_parquet_path(year))
    tracts = pd.read_parquet(p["tracts"])
    vals = pd.read_parquet(p["values"]).drop(columns=["GEOID"])
    reas = pd.read_parquet(p["reasons"]).drop(columns=["GEOID"]).astype("category")
    fit = json.loads(p["fit"].read_text()) if p["fit"].is_file() else None
    excl = pd.read_parquet(p["exclusions"])
    sent = pd.read_parquet(p["sentinels"])
    flags = pd.read_parquet(p["flags"]) if p["flags"].is_file() else build_flags(clean)
    return Phase1Output(tracts, clean, DerivedResult(vals, reas, fit), excl, sent, flags)
