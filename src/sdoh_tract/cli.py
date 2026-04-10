"""CLI entrypoint for ACS tract pulls."""

from __future__ import annotations

import argparse
import os
import sys

from sdoh_tract.census import fetch_acs_tracts_nationwide, rates_from_raw_acs


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Fetch ACS 5-year tract data and build SDOH rate columns.")
    p.add_argument("--year", type=int, required=True, help="ACS data year (e.g. 2023, 2024).")
    p.add_argument(
        "--output",
        "-o",
        type=str,
        default="data/acs_tract_rates.parquet",
        help="Output Parquet path for tract rates.",
    )
    p.add_argument(
        "--raw-output",
        type=str,
        default="",
        help="Optional path to save raw estimate columns (Parquet) before rate construction.",
    )
    p.add_argument(
        "--states",
        type=str,
        default="",
        help="Comma-separated state FIPS for a test pull (e.g. '01,04'). Empty = all states.",
    )
    p.add_argument(
        "--api-key",
        type=str,
        default=os.environ.get("CENSUS_API_KEY", ""),
        help="Census API key (default: CENSUS_API_KEY env var). Prefer env var; do not log this.",
    )
    p.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Print progress to stderr (column resolution, per-state row counts).",
    )
    args = p.parse_args(argv)

    states = [s.strip().zfill(2) for s in args.states.split(",") if s.strip()] or None

    raw = fetch_acs_tracts_nationwide(
        args.year,
        api_key=args.api_key or None,
        states=states,
        verbose=args.verbose,
    )
    if raw.empty:
        print("No rows returned; check year, key, and network.", file=sys.stderr)
        return 2

    if args.verbose:
        print("Computing tract-level rates...", file=sys.stderr, flush=True)

    if args.raw_output:
        rd = args.raw_output
        os.makedirs(os.path.dirname(rd) or ".", exist_ok=True)
        raw.to_parquet(rd, index=False)

    rates = rates_from_raw_acs(raw, year=args.year, api_key=args.api_key or None)
    out_path = args.output
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    rates.to_parquet(out_path, index=False)
    print(f"Wrote {len(rates)} tracts to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
