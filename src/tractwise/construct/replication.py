"""Structural-replication vintage (spec 7.3: non-overlapping windows, preferred pair 2015-2019 vs 2020-2024).

The registry is built for 2020-2024 labels. For an earlier vintage we run the label assertion and drop only
*context or variant* variables whose labels differ (recorded in the returned list); any failure in a core,
candidate or exploratory variable stops the build, exactly as in Phase 1 (no substituted cells).
Loadings are national parameters, so the 2010/2020 tract-boundary break needs no crosswalk for this use.
"""

from __future__ import annotations

from dataclasses import replace

import pandas as pd

from tractwise.acs import fetch as acs_fetch
from tractwise.acs.metadata import run_label_assertion
from tractwise.pipeline import derive_stage
from tractwise.registry import Registry

DROPPABLE_ROLES = {"context", "variant"}


def replication_registry(registry: Registry, year: int) -> tuple[Registry, list[str]]:
    df = run_label_assertion(registry, year)
    failed = sorted(set(df.loc[~df["passed"], "variable_id"]))
    unknown = [f for f in failed if f not in registry.by_id]
    blocking = [f for f in failed if f in registry.by_id and registry.by_id[f].role not in DROPPABLE_ROLES]
    if unknown or blocking:
        raise RuntimeError(f"label assertion failed for ACS {year} on non-droppable items: {unknown + blocking}")
    keep = tuple(v for v in registry.variables if v.id not in failed)
    return replace(registry, variables=keep), failed


def fetch_replication(registry: Registry, year: int, *, workers: int = 4) -> tuple[Registry, list[str]]:
    sub, dropped = replication_registry(registry, year)
    raw = acs_fetch.fetch_tracts(sub, year, workers=workers)
    acs_fetch.raw_parquet_path(year).parent.mkdir(parents=True, exist_ok=True)
    raw.to_parquet(acs_fetch.raw_parquet_path(year), index=False)
    derive_stage(sub, year, raw)
    return sub, dropped
