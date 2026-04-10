#!/usr/bin/env python3
"""Download ACS 5-year group JSON files for offline label-based column selection."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT / "src"))

from sdoh_tract.acs_metadata import fetch_group_layout  # noqa: E402

GROUPS = [
    "B27001",
    "B11001",
    "B11003",
    "B16004",
    "C18108",
    "B25047",
    "B25051",
    "B25014",
    "B25024",
    "B25003",
    "B08201",
    "B28002",
    "C24010",
    "B25070",
]


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--year", type=int, required=True)
    p.add_argument(
        "--out",
        type=Path,
        default=_REPO_ROOT / "src" / "sdoh_tract" / "support",
    )
    p.add_argument("--api-key", default=os.environ.get("CENSUS_API_KEY", ""))
    args = p.parse_args()
    key = (args.api_key or "").strip()
    if not key:
        print("Set CENSUS_API_KEY or pass --api-key (do not commit keys).", flush=True)
        return 2

    dest = args.out / str(args.year)
    dest.mkdir(parents=True, exist_ok=True)
    n = len(GROUPS)
    for i, gid in enumerate(GROUPS, start=1):
        print(f"[{i}/{n}] Fetching {gid} ...", flush=True)
        layout = fetch_group_layout(args.year, gid, api_key=key)
        out_path = dest / f"{gid}.json"
        out_path.write_text(json.dumps(layout, indent=2), encoding="utf-8")
        print(f"    Wrote {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
