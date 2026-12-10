"""`tractwise` command line interface (single entry point)."""

from __future__ import annotations

import argparse
import sys

from tractwise.registry import load_registry


def _states(arg: str) -> list[str] | None:
    return [s.strip().zfill(2) for s in arg.split(",") if s.strip()] or None


def cmd_verify_labels(args: argparse.Namespace) -> int:
    from tractwise.acs.metadata import LabelAssertionError, assert_labels_or_stop

    reg = load_registry()
    try:
        df = assert_labels_or_stop(reg, args.acs_year)
    except LabelAssertionError as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 3
    print(f"OK: {len(df)} cells verified for ACS 5-year {args.acs_year}")
    return 0


def cmd_check_release(args: argparse.Namespace) -> int:
    from tractwise.acs.metadata import five_year_available

    ok = five_year_available(args.acs_year)
    print(f"ACS 5-year {args.acs_year - 4}-{args.acs_year} on the Census API: {'AVAILABLE' if ok else 'not yet available'}")
    return 0 if ok else 10


def cmd_fetch(args: argparse.Namespace) -> int:
    from tractwise.pipeline import fetch_stage

    fetch_stage(load_registry(), args.acs_year, states=_states(args.states), workers=args.workers)
    return 0


def cmd_derive(args: argparse.Namespace) -> int:
    from tractwise.pipeline import derive_stage

    out = derive_stage(load_registry(), args.acs_year, urban_max=args.urban_max)
    ex = out.exclusions
    n = len(out.tracts)
    n_ex = int(ex["composite_excluded"].sum())
    per_dom = ", ".join(
        f"{c.removeprefix('domain_eligible_')}={int(ex[c].sum()):,}" for c in ex.columns if c.startswith("domain_eligible_")
    )
    print(f"derived {out.derived.values.shape[1]} variables for {n:,} tracts; domains scored: {per_dom}; "
          f"composite excluded {n_ex:,} ({n_ex / n:.2%})")
    return 0


def cmd_uncertainty(args: argparse.Namespace) -> int:
    from tractwise.uncertainty.stage import se_paths, uncertainty_stage

    res, sens = uncertainty_stage(load_registry(), args.acs_year, k=args.k)
    n = len(res.se)
    print(f"standard errors for {res.se.shape[1]} variables x {n:,} tracts "
          f"-> {se_paths(args.acs_year)['se']}")
    for i in res.imputation:
        print(f"  imputed median-income SE for {i.n_tracts:,} tracts coded at {i.code:,.0f}: "
              f"CV {i.cv:.3f} (k={i.k}, reference {i.reference_min:,.0f}-{i.reference_max:,.0f}) -> SE {i.se:,.0f}")
    print("  sensitivity to k (CV): " + "; ".join(
        f"code {r.code:,.0f}, k={r.k}: {r.cv:.3f}" for r in sens.itertuples()))
    return 0


def cmd_mc_trial(args: argparse.Namespace) -> int:
    from tractwise.uncertainty.stage import trial_run

    r = trial_run(load_registry(), args.acs_year, n_draws=args.draws, seed=args.seed, keep_draws=args.keep_draws,
                  log=lambda m: print(m, file=sys.stderr))
    print(r["summary"])
    print(r["reliability"][r["reliability"].group.isin(["all", "urban_rural"])].round(3).to_string(index=False))
    return 0


def cmd_validate_vre(args: argparse.Namespace) -> int:
    from tractwise.uncertainty import vre
    from tractwise.uncertainty.stage import vre_validate_stage

    reg = load_registry()
    if args.download:
        tables = sorted({t for _, t, _, _ in vre.validation_variables(reg)})
        vre.download(tables, args.acs_year, log=lambda m: print(m, file=sys.stderr))
    r = vre_validate_stage(reg, args.acs_year, log=lambda m: print(m, file=sys.stderr))
    print(r["check"])
    print(r["by_variable"].round(3).to_string())
    print(r["by_numerator_bin"].round(3).to_string())
    return 0


def cmd_inventory(args: argparse.Namespace) -> int:
    from tractwise.inventory import write_report_a

    path = write_report_a(load_registry(), args.acs_year, compare_vintages=args.compare_vintages)
    print(f"wrote {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tractwise", description="Tract-level SDOH index toolkit.")
    sub = p.add_subparsers(dest="command", required=True)

    def add_year(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--acs-year", type=int, default=2024, help="ACS 5-year end year (default 2024 = 2020-2024)")
        sp.add_argument("--period", type=int, default=5, choices=[5], help="ACS period (only 5-year supported)")

    sp = sub.add_parser("verify-labels", help="Run the label assertion for a vintage")
    add_year(sp)
    sp.set_defaults(func=cmd_verify_labels)

    sp = sub.add_parser("check-release", help="Check whether a new ACS 5-year vintage is on the Census API (exit 10 if not)")
    sp.add_argument("--acs-year", type=int, default=2025, help="ACS 5-year end year to look for (default 2025 = 2021-2025)")
    sp.set_defaults(func=cmd_check_release)

    sp = sub.add_parser("fetch", help="Label gate, then fetch tract estimates and MOEs")
    add_year(sp)
    sp.add_argument("--states", default="", help="Comma-separated state FIPS for a test pull")
    sp.add_argument("--workers", type=int, default=4)
    sp.set_defaults(func=cmd_fetch)

    sp = sub.add_parser("derive", help="Clean sentinels, derive variables, attach RUCA, build exclusions")
    add_year(sp)
    sp.add_argument("--urban-max", type=int, default=3, help="Urban = RUCA 1..N (default 3)")
    sp.set_defaults(func=cmd_derive)

    sp = sub.add_parser("uncertainty", help="Phase 2: standard errors for every registry variable")
    add_year(sp)
    sp.add_argument("--k", type=int, default=200, help="Reference tracts for coded-income SE imputation (default 200)")
    sp.set_defaults(func=cmd_uncertainty)

    sp = sub.add_parser("mc-trial", help="Phase 2: Monte Carlo engine trial with the REFERENCE scorer (not the index)")
    add_year(sp)
    sp.add_argument("--draws", type=int, default=500)
    sp.add_argument("--seed", type=int, default=None, help="default 20261208; always logged in the summary")
    sp.add_argument("--keep-draws", action="store_true", help="keep the memory-mapped per-draw arrays")
    sp.set_defaults(func=cmd_mc_trial)

    sp = sub.add_parser("validate-vre", help="Phase 2: approximation SEs vs replicate-based SEs, national (OQ-VRE)")
    add_year(sp)
    sp.add_argument("--download", action="store_true", help="download missing replicate zips first (throttled, ~850 MB)")
    sp.set_defaults(func=cmd_validate_vre)

    sp = sub.add_parser("inventory", help="Write reports/A_data_inventory.md (Checkpoint A)")
    add_year(sp)
    sp.add_argument("--compare-vintages", default="2015,2019,2022,2023",
                    help="Other vintages to report label availability for (comma-separated)")
    sp.set_defaults(func=cmd_inventory)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(args, "compare_vintages") and isinstance(args.compare_vintages, str):
        args.compare_vintages = [int(x) for x in args.compare_vintages.split(",") if x.strip()]
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
