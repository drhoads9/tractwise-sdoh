"""Run the domain-level grid (spec 7.1 factors 1, 2, 4 and optional domains) and write tables."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from tractwise.construct.data import Dataset, load_dataset
from tractwise.construct.domain import cells_for_domain, load_experiments, registry_bounds, run_cell
from tractwise.paths import ROOT, PROCESSED_DIR
from tractwise.registry import Registry

TABLES_DIR = ROOT / "reports" / "B_tables"
OUT_DIR = PROCESSED_DIR / "phase3"


def run_domains(registry: Registry, year: int, domains: list[str] | None = None, ds: Dataset | None = None,
                ) -> pd.DataFrame:
    cfg = load_experiments()
    ds = ds or load_dataset(registry, year)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "cells").mkdir(parents=True, exist_ok=True)
    bounds = registry_bounds(registry)
    summaries = []
    for dom, dcfg in cfg["domains"].items():
        if domains and dom not in domains:
            continue
        for cell, cols in cells_for_domain(dcfg).items():
            for rank in (False, True):
                name = f"{cell}|rank" if rank else cell
                res = run_cell(ds, dom, name, cols, pa_cfg=cfg["parallel_analysis"], bounds=bounds,
                               seed=cfg["seed"], rank=rank)
                summaries.append(res.summary)
                d = OUT_DIR / "cells" / f"{dom}__{name.replace('+', '_plus_').replace('|', '_')}"
                d.mkdir(exist_ok=True)
                for tname, t in res.tables.items():
                    t.to_csv(d / f"{tname}.csv")
                res.scores.to_parquet(d / "scores.parquet")
                print(f"{dom:18s} {name:30s} p={res.summary['p']} n={res.summary['n_fit']:,}", flush=True)
    out = pd.DataFrame(summaries)
    out.to_csv(TABLES_DIR / "domain_cells_summary.csv", index=False)
    return out
