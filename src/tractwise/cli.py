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


def cmd_construct_domains(args: argparse.Namespace) -> int:
    from tractwise.construct.run_domains import run_domains

    out = run_domains(load_registry(), args.acs_year, domains=args.domains.split(",") if args.domains else None)
    print(f"{len(out)} domain cells written")
    return 0


def cmd_construct_transport(args: argparse.Namespace) -> int:
    from tractwise.construct.run_transport import run_transport

    out = run_transport(load_registry(), args.acs_year)
    print({k: v.shape for k, v in out.items()})
    return 0


def cmd_construct_composite(args: argparse.Namespace) -> int:
    from tractwise.construct.run_composite import run_composite

    out = run_composite(load_registry(), args.acs_year)
    print({k: v.shape for k, v in out.items()})
    return 0


def cmd_fetch_replication(args: argparse.Namespace) -> int:
    from tractwise.construct.replication import fetch_replication

    _, dropped = fetch_replication(load_registry(), args.acs_year, workers=args.workers)
    print(f"ACS {args.acs_year} fetched and derived; context/variant variables dropped (labels differ): {dropped}")
    return 0


def cmd_construct_convergent(args: argparse.Namespace) -> int:
    from tractwise import benchmarks
    from tractwise.construct.convergent import convergent
    from tractwise.construct.data import load_dataset
    from tractwise.construct.replication import replication_registry
    from tractwise.construct.run_domains import TABLES_DIR

    benchmarks.register()
    reg = load_registry()
    sub, _ = replication_registry(reg, args.acs_year) if args.acs_year != 2024 else (reg, [])
    ds = load_dataset(sub, args.acs_year, with_se=args.acs_year == 2024)
    adi = None
    if args.adi and args.acs_year == 2024:  # ADI 2024 v4.0.1 is built on ACS 2020-2024; not vintage-matched to other runs
        from tractwise.adi.official import load_adi_tracts

        adi = load_adi_tracts(args.adi if args.adi != "auto" else None)
        print("ADI coverage:", adi.attrs["coverage"])
    out = convergent(ds, adi=adi)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    for k, v in out.items():
        v.to_csv(TABLES_DIR / f"{k}_{args.acs_year}.csv", index=k.endswith("corr"))
    print({k: v.shape for k, v in out.items()})
    return 0


def cmd_construct_stability(args: argparse.Namespace) -> int:
    from tractwise.construct.data import load_dataset
    from tractwise.construct.replication import replication_registry
    from tractwise.construct.run_domains import TABLES_DIR
    from tractwise.construct.stability import run_subgroup_stability, vintage_stability

    reg = load_registry()
    ds = load_dataset(reg, args.acs_year)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    run_subgroup_stability(ds).to_csv(TABLES_DIR / "stability_subgroups.csv", index=False)
    for other, name in ((args.replication_year, "structural_replication"), (args.refresh_year, "refresh_overlapping")):
        sub, _ = replication_registry(reg, other)
        ds_o = load_dataset(sub, other, with_se=False)
        t = vintage_stability(ds_o, ds, str(other), str(args.acs_year))
        t.to_csv(TABLES_DIR / f"stability_vintage_{name}_{other}_vs_{args.acs_year}.csv", index=False)
        print(name, other, t.shape)
    return 0


def cmd_construct_mc(args: argparse.Namespace) -> int:
    import json

    from tractwise.construct.data import load_dataset
    from tractwise.construct.run_domains import TABLES_DIR
    from tractwise.construct.run_mc import SPECS, run_mc_spec

    reg = load_registry()
    ds = load_dataset(reg, args.acs_year)
    out = [run_mc_spec(reg, ds, spec, args.acs_year, n_draws=args.draws, seed=args.seed) for spec in SPECS]
    (TABLES_DIR / "mc_summary.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    return 0


def cmd_construct_gate(args: argparse.Namespace) -> int:
    from tractwise.construct.gate import run_gate

    out = run_gate()
    print(out[["item", "type", "gate"]].to_string(index=False))
    return 0


def cmd_construct_report_tables(args: argparse.Namespace) -> int:
    from tractwise.construct.changers import run_changers
    from tractwise.construct.data import load_dataset
    from tractwise.construct.figures import make_figures

    ds = load_dataset(load_registry(), args.acs_year)
    run_changers(ds)
    print(make_figures(ds))
    return 0


def cmd_construct_report(args: argparse.Namespace) -> int:
    from tractwise.construct.report_b import write

    print(write())
    return 0


def cmd_housing3b_a(args: argparse.Namespace) -> int:
    from tractwise.construct.data import load_dataset
    from tractwise.construct.housing3b import decision_table, run_part_a

    ds = load_dataset(load_registry(), args.acs_year)
    only = [x for x in args.sets.split(",") if x] or None
    out = run_part_a(load_registry(), args.acs_year, ds, only=only)
    print(decision_table(out["summary"]).to_string(index=False))
    return 0


def cmd_housing3b_b(args: argparse.Namespace) -> int:
    """Part B point analysis; optional Monte Carlo (--mc) and convergent validity (--convergent) in the same run."""
    from tractwise.construct.data import load_dataset
    from tractwise.construct.run_housing3b import run_convergent_3b, run_mc_all, run_part_b
    from tractwise.construct.replication import replication_registry

    reg = load_registry()
    ds = load_dataset(reg, args.acs_year)
    r = run_part_b(reg, args.acs_year, ds)
    from tractwise.construct.run_housing3b import direction_diagnostics

    direction_diagnostics(ds, r["built"])
    if args.mc:
        run_mc_all(reg, args.acs_year, ds, r["built"], n_draws=args.draws)
    if args.convergent:
        from tractwise.adi.official import load_adi_tracts
        from tractwise.construct.housing3b import load_cfg
        from tractwise.construct.housing3b_composite import build_composites, load_decisions
        from tractwise.construct.run_housing3b import candidate_names

        run_convergent_3b(ds, r["built"], 2024, adi=load_adi_tracts())
        sub, _ = replication_registry(reg, 2022)
        ds22 = load_dataset(sub, 2022, with_se=False)
        dec = load_decisions()
        b22 = build_composites(ds22, load_cfg(), dec, candidate_names(dec), log=lambda *_: None)
        run_convergent_3b(ds22, b22, 2022)
    return 0


def cmd_housing3b_report(args: argparse.Namespace) -> int:
    from tractwise.construct.report_b2 import write

    print(write())
    return 0


def cmd_housing3b_svi(args: argparse.Namespace) -> int:
    from tractwise.construct.replication import replication_registry
    from tractwise.construct.svi_check import svi_reproduction

    sub, _ = replication_registry(load_registry(), 2022)
    print(svi_reproduction(sub, 2022).T.to_string())
    return 0


def cmd_uncertainty(args: argparse.Namespace) -> int:
    from tractwise.uncertainty.stage import se_paths, uncertainty_stage

    res, sens = uncertainty_stage(load_registry(), args.acs_year, k=args.k)
    n = len(res.se)
    print(f"standard errors for {res.se.shape[1]} variables x {n:,} tracts "
          f"-> {se_paths(args.acs_year)['se']}")
    for i in res.imputation:
        print(f"  imputed median SE ({i.cell}) for {i.n_tracts:,} tracts coded at {i.code:,.0f}: "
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


def cmd_adi_verify(args: argparse.Namespace) -> int:
    from tractwise.adi.inputs import assert_labels

    df = assert_labels(args.acs_year)
    print(f"OK: {len(df)} ADI cell assertions passed for ACS 5-year {args.acs_year}")
    return 0


def cmd_adi_fetch(args: argparse.Namespace) -> int:
    from tractwise import paths
    from tractwise.adi import bg_fetch
    from tractwise.adi.inputs import all_cells, assert_labels

    assert_labels(args.acs_year)
    states = _states(args.states)
    out = paths.INTERIM_DIR / "adi"
    out.mkdir(parents=True, exist_ok=True)
    from tractwise.adi.inputs import aux_for, drop_for, load_inputs

    cells = list(dict.fromkeys([k for i in load_inputs() if i.id not in drop_for(args.acs_year) for k in i.cells] + list(aux_for(args.acs_year))))
    bg = bg_fetch.fetch(args.acs_year, cells, geo="bg", states=states, workers=args.workers)
    bg.to_parquet(out / f"bg_acs{args.acs_year}_raw.parquet")
    print(f"block groups: {len(bg):,} x {bg.shape[1]} columns")
    med = ["B19113_001", "B19013_001", "B25077_001", "B25064_001", "B25088_002"]
    # tract values of every ADI input are also needed for per-tract shrinkage of proportion inputs (A1)
    for geo, use in (("tract", cells), ("county", med)):
        d = bg_fetch.fetch(args.acs_year, use, geo=geo, states=states, workers=args.workers, verbose=False)
        d.to_parquet(out / f"{geo}_{'allcells' if geo == 'tract' else 'medians'}_acs{args.acs_year}_raw.parquet")
        print(f"{geo}: {len(d):,} rows")
    return 0


def cmd_adi_a1(args: argparse.Namespace) -> int:
    from tractwise import paths
    from tractwise.adi import a1

    text = a1.build_report(primary=args.acs_year)
    out = paths.ROOT / "reports" / "A1_reconstruction.md"
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out} ({len(text.splitlines())} lines)")
    return 0


def cmd_adi_a2(args: argparse.Namespace) -> int:
    from tractwise import paths
    from tractwise.adi import a2

    text = a2.build_report(year=args.acs_year)
    out = paths.ROOT / "reports" / "A2_uncertainty.md"
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out} ({len(text.splitlines())} lines)")
    return 0


def cmd_adi_a3_run(args: argparse.Namespace) -> int:
    from tractwise.adi import a3

    a3.run_all(year=args.acs_year, only=args.only, n=args.n_draws, skip_loo=args.skip_loo)
    return 0


def cmd_adi_a3_score_noise(args: argparse.Namespace) -> int:
    from tractwise.adi import a3

    for name in ("cdi_cov", "adi_cov"):
        a3.run_score_noise(name, year=args.acs_year, n=args.n_draws)
    return 0


def cmd_adi_h4_run(args: argparse.Namespace) -> int:
    from tractwise.adi import h4

    h4.run_all(year=args.acs_year, n=args.n_draws)
    return 0


def cmd_adi_h5_run(args: argparse.Namespace) -> int:
    from tractwise.adi import h5

    h5.run_all(year=args.acs_year)
    return 0


def cmd_adi_refnoise_run(args: argparse.Namespace) -> int:
    from tractwise.adi import h5, refnoise

    refnoise.run_all(year=args.acs_year, n=args.n_draws)
    h5.run_all(year=args.acs_year)
    return 0


def cmd_adi_a3_report(args: argparse.Namespace) -> int:
    from tractwise import paths
    from tractwise.adi import a3

    text = a3.build_report(year=args.acs_year)
    out = paths.ROOT / "reports" / "A3_results.md"
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out} ({len(text.splitlines())} lines)")
    return 0


def cmd_adi_m2_run(args: argparse.Namespace) -> int:
    from tractwise.adi import m2

    m2.run_all(year=args.acs_year, only=args.only, n=args.n_draws)
    return 0


def cmd_adi_m2_report(args: argparse.Namespace) -> int:
    from tractwise import paths
    from tractwise.adi import m2

    text = m2.build_report(year=args.acs_year)
    out = paths.ROOT / "reports" / "A4_M2.md"
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out} ({len(text.splitlines())} lines)")
    return 0


def cmd_adi_rep(args: argparse.Namespace) -> int:
    from tractwise.adi import rep

    tabs = sorted(set(rep.tables_for("adi")) | set(rep.tables_for("cdi")))
    rep.download(tabs, args.acs_year)
    for kind in ("adi", "cdi"):
        rep.all_replicate_se(kind, args.acs_year)
        rep.joint_cov(kind, args.acs_year)
    print("replicate SEs and covariances cached")
    return 0


def cmd_adi_a0(args: argparse.Namespace) -> int:
    from tractwise import paths
    from tractwise.adi import a0

    text = a0.build_report(args.acs_year)
    out = paths.ROOT / "reports" / "A0_feasibility.md"
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out}")
    return 0


def cmd_cdi_verify(args: argparse.Namespace) -> int:
    from tractwise.cdi import build as construct

    df = construct.assert_labels(args.acs_year)
    print(f"OK: {len(df)} CDI cell assertions passed for ACS 5-year {args.acs_year}")
    return 0


def cmd_cdi_team_compare(args: argparse.Namespace) -> int:
    from tractwise.cdi import team

    team.fetch_extra(args.acs_year, workers=args.workers)
    payload = team.run(args.acs_year)
    u = payload["comparisons"]["team_unlogged"]
    print(f"SAS vs TEAM (unlogged): Spearman {u['spearman_both']:.3f}; >80 disagreements {u['disagree_among_common']:,} of {u['scored_both']:,}")
    return 0


def cmd_cdi_team_report(args: argparse.Namespace) -> int:
    from tractwise.cdi import team

    print(f"wrote {team.write_report(args.acs_year)}")
    return 0


def cmd_cdi_fetch(args: argparse.Namespace) -> int:
    from tractwise import paths
    from tractwise.adi import bg_fetch
    from tractwise.cdi import build as construct

    construct.assert_labels(args.acs_year)
    out = paths.INTERIM_DIR / "cdi"
    out.mkdir(parents=True, exist_ok=True)
    states = _states(args.states)
    cells = construct.all_cells()
    for geo in args.geos.split(","):
        use = cells if geo == "bg" else construct.all_cells(include_suppression=False)
        d = bg_fetch.fetch(args.acs_year, use, geo=geo, states=states, workers=args.workers, verbose=False)
        d.to_parquet(out / f"{geo}_acs{args.acs_year}_raw.parquet")
        print(f"{geo}: {len(d):,} rows x {d.shape[1]} columns")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tractwise", description="Tractwise: ACS data, uncertainty propagation and area-deprivation index research.")
    sub = p.add_subparsers(dest="command", required=True)

    adi = sub.add_parser("adi", help="Paper A: ADI inputs, reconstruction and uncertainty")
    asub = adi.add_subparsers(dest="adi_command", required=True)
    sp = asub.add_parser("verify-labels", help="Label assertion for the 17 ADI inputs")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.set_defaults(func=cmd_adi_verify)
    sp = asub.add_parser("fetch", help="Fetch block-group (and tract/county median) ACS data for the ADI inputs, incl. PR")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.add_argument("--states", default="", help="Comma-separated state FIPS (default all incl. 72)")
    sp.add_argument("--workers", type=int, default=4)
    sp.set_defaults(func=cmd_adi_fetch)

    sp = asub.add_parser("a1-report", help="Generate reports/A1_reconstruction.md (fidelity gate + CDI A1b)")
    sp.add_argument("--acs-year", type=int, default=2024, help="primary Atlas vintage / ACS year")
    sp.set_defaults(func=cmd_adi_a1)

    sp = asub.add_parser("a2-report", help="Generate reports/A2_uncertainty.md (engine validation; development seeds only)")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.set_defaults(func=cmd_adi_a2)

    sp = asub.add_parser("a3-run", help="A3 headline national Monte Carlo runs (seed 20261228, N=5000) and cached summaries")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.add_argument("--only", nargs="*", default=None, help="subset of runs (e.g. adi_cov cdi_cov)")
    sp.add_argument("--n-draws", type=int, default=5000)
    sp.add_argument("--skip-loo", action="store_true")
    sp.set_defaults(func=cmd_adi_a3_run)

    sp = asub.add_parser("a3-score-noise", help="Exploratory score-scale noise for H2 (first 500 headline draws)")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.add_argument("--n-draws", type=int, default=500)
    sp.set_defaults(func=cmd_adi_a3_score_noise)

    sp = asub.add_parser("h4-run", help="H4: covariance-based noise shares and controlled standardization comparison (first 500 headline draws)")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.add_argument("--n-draws", type=int, default=500)
    sp.set_defaults(func=cmd_adi_h4_run)

    sp = asub.add_parser("h5-run", help="H5: ADI-CDI disagreement at a common cutoff and its comparison with sampling noise")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.set_defaults(func=cmd_adi_h5_run)

    sp = asub.add_parser("refnoise-run", help="Reference noise: validate against replicates and run the tract-noise variants (N=5000)")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.add_argument("--n-draws", type=int, default=5000)
    sp.set_defaults(func=cmd_adi_refnoise_run)

    sp = asub.add_parser("a3-report", help="Generate reports/A3_results.md from the cached A3 stage")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.set_defaults(func=cmd_adi_a3_report)

    sp = asub.add_parser("m2-run", help="M2 sensitivity: replicate-based median SEs (bin-interpolated replicate medians), national runs at the A3 headline settings")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.add_argument("--only", nargs="*", default=None, help="subset of runs (adi_m2joint cdi_m2joint adi_m2ind cdi_m2ind)")
    sp.add_argument("--n-draws", type=int, default=5000)
    sp.set_defaults(func=cmd_adi_m2_run)

    sp = asub.add_parser("m2-report", help="Generate reports/A4_M2.md from the cached M2 stage")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.set_defaults(func=cmd_adi_m2_report)

    sp = asub.add_parser("replicates", help="Download national block-group variance replicates and cache replicate SEs/covariances")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.set_defaults(func=cmd_adi_rep)

    sp = asub.add_parser("a0-report", help="Generate reports/A0_feasibility.md")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.set_defaults(func=cmd_adi_a0)

    cdi = sub.add_parser("cdi", help="Paper A: CMS Community Deprivation Index")
    csub = cdi.add_subparsers(dest="cdi_command", required=True)
    sp = csub.add_parser("verify-labels", help="Label assertion for the CDI components")
    sp.add_argument("--acs-year", type=int, default=2019)
    sp.set_defaults(func=cmd_cdi_verify)
    sp = csub.add_parser("fetch", help="Fetch BG, tract, county and state ACS data for the CDI components")
    sp.add_argument("--acs-year", type=int, default=2019)
    sp.add_argument("--states", default="", help="Comma-separated state FIPS (default all incl. 72)")
    sp.add_argument("--workers", type=int, default=4)
    sp.add_argument("--geos", default="bg,tract,county,state", help="Subset of geographies to (re)fetch")
    sp.set_defaults(func=cmd_cdi_fetch)
    sp = csub.add_parser("team-compare", help="Point-estimate comparison of the SAS CDI with the September 2026 TEAM specification")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.add_argument("--workers", type=int, default=4)
    sp.set_defaults(func=cmd_cdi_team_compare)
    sp = csub.add_parser("team-report", help="Generate reports/A4_TEAM_spec.md from the cached TEAM comparison")
    sp.add_argument("--acs-year", type=int, default=2024)
    sp.set_defaults(func=cmd_cdi_team_report)

    legacy = sub.add_parser("legacy", help="Frozen index-construction pipeline (retired by the 2026-12-16 pivot; see docs/pivot_triage.md)")
    lsub = legacy.add_subparsers(dest="legacy_command", required=True)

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

    sp = lsub.add_parser("construct-domains", help="Phase 3: domain-level construction grid and diagnostics")
    add_year(sp)
    sp.add_argument("--domains", default="", help="Comma-separated domain names (default: all)")
    sp.set_defaults(func=cmd_construct_domains)

    sp = lsub.add_parser("construct-transport", help="Phase 3: transportation stratification grid")
    add_year(sp)
    sp.set_defaults(func=cmd_construct_transport)

    sp = lsub.add_parser("construct-composite", help="Phase 3: composite grid (domain method x composite method)")
    add_year(sp)
    sp.set_defaults(func=cmd_construct_composite)

    sp = lsub.add_parser("fetch-replication", help="Phase 3: fetch and derive an earlier vintage for structural replication")
    add_year(sp)
    sp.add_argument("--workers", type=int, default=4)
    sp.set_defaults(func=cmd_fetch_replication)

    sp = lsub.add_parser("construct-convergent", help="Phase 3: convergent validity vs SVI/SDI/(ADI)/poverty")
    add_year(sp)
    sp.add_argument("--adi", default="", help="Path to the owner-downloaded ADI block-group file/folder, or 'auto' for data/raw/benchmarks/adi (2024 run only)")
    sp.set_defaults(func=cmd_construct_convergent)

    sp = lsub.add_parser("construct-stability", help="Phase 3: subgroup and vintage stability of loadings")
    add_year(sp)
    sp.add_argument("--replication-year", type=int, default=2019, help="Non-overlapping vintage (default 2019 = 2015-2019)")
    sp.add_argument("--refresh-year", type=int, default=2022, help="Overlapping vintage, descriptive only (default 2022)")
    sp.set_defaults(func=cmd_construct_stability)

    sp = lsub.add_parser("construct-mc", help="Phase 3: Monte Carlo reliability and stability for candidate specifications")
    add_year(sp)
    sp.add_argument("--draws", type=int, default=500)
    sp.add_argument("--seed", type=int, default=None)
    sp.set_defaults(func=cmd_construct_mc)

    sp = lsub.add_parser("construct-gate", help="Phase 3: justification gate for optional domains and candidates")
    sp.set_defaults(func=cmd_construct_gate)

    sp = lsub.add_parser("construct-report-tables", help="Phase 3: changer tables and figures for Checkpoint B")
    add_year(sp)
    sp.set_defaults(func=cmd_construct_report_tables)

    sp = lsub.add_parser("construct-report", help="Phase 3: write reports/B_construction.md")
    sp.set_defaults(func=cmd_construct_report)

    sp = lsub.add_parser("housing3b-a", help="Phase 3b Part A: housing component variants (tests A, B, C)")
    add_year(sp)
    sp.add_argument("--sets", default="", help="Comma-separated set names (default: all)")
    sp.set_defaults(func=cmd_housing3b_a)

    sp = lsub.add_parser("housing3b-b", help="Phase 3b Part B: composites, importance weights, comparisons (+ --mc, --convergent)")
    add_year(sp)
    sp.add_argument("--mc", action="store_true")
    sp.add_argument("--draws", type=int, default=500)
    sp.add_argument("--convergent", action="store_true")
    sp.set_defaults(func=cmd_housing3b_b)

    sp = lsub.add_parser("housing3b-report", help="Phase 3b: write reports/B2_housing_composite.md")
    sp.set_defaults(func=cmd_housing3b_report)

    sp = lsub.add_parser("housing3b-svi", help="Phase 3b: SVI 2022 housing-item reproduction check on ACS 2022")
    sp.set_defaults(func=cmd_housing3b_svi)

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

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(args, "compare_vintages") and isinstance(args.compare_vintages, str):
        args.compare_vintages = [int(x) for x in args.compare_vintages.split(",") if x.strip()]
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
