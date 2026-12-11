"""Phase 3b, Part A: housing component variants through the Phase 3 coherence machinery (addendum A.1-A.6).

Reuses `run_cell` (diagnostics, scores, method agreement) and the subgroup-Tucker helper; adds the per-criterion pass/fail
lines of A.5, exclusion reporting (A.4) and correlations with the held-fixed Income and Transportation domain scores.
No outcome data are used.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from tractwise.construct import factor as fa
from tractwise.construct.composite import domain_score
from tractwise.construct.data import Dataset
from tractwise.construct.domain import load_experiments, registry_bounds, run_cell
from tractwise.construct.stability import _loadings
from tractwise.paths import CONFIG_DIR, PROCESSED_DIR, ROOT
from tractwise.registry import Registry

TABLES_DIR = ROOT / "reports" / "B2_tables"
OUT_DIR = PROCESSED_DIR / "phase3b"
METHOD_KEYS = ("equal_weight_z", "pca", "efa")


def load_cfg(path: Path | None = None) -> dict:
    return yaml.safe_load((path or CONFIG_DIR / "housing_3b.yaml").read_text(encoding="utf-8"))


def all_sets(cfg: dict) -> dict[str, dict]:
    out = {}
    for test, sets in cfg["tests"].items():
        for name, d in sets.items():
            out[name] = {"test": test, "vars": list(d["vars"]), "sensitivity_of": d.get("sensitivity_of")}
    return out


def held_fixed_scores(ds: Dataset, cfg: dict) -> pd.DataFrame:
    cols = {}
    for k, d in {**cfg["held_fixed"], "reference_housing": cfg["reference_housing"]}.items():
        cols[k], _ = domain_score(ds, {"vars": d["vars"]}, d["method"])
    return pd.DataFrame(cols)


def composite_eligible(ds: Dataset, year: int) -> pd.Series:
    ex = pd.read_parquet(PROCESSED_DIR / f"acs{year}_exclusions.parquet")
    s = pd.Series(ex["composite_eligible"].to_numpy(), index=ds.values.index)
    assert (ex["GEOID"].to_numpy() == ds.geoid.to_numpy()).all()
    return s


def tucker_subgroups(ds: Dataset, cols: list[str], rank: bool, min_n: int = 500) -> pd.DataFrame:
    """Tucker congruence of each region / urban-rural group's loadings against the loadings of all other tracts."""
    oriented = ds.oriented(cols)
    if rank:
        oriented = oriented.rank(pct=True).where(oriented.notna())
    x = oriented.dropna()
    groups = {"region": ds.meta["region"], "urban_rural": ds.meta["urban"].map({True: "urban", False: "rural"})}
    rows = []
    for gtype, g in groups.items():
        gi = g.reindex(x.index)
        for lab in sorted(g.dropna().unique()):
            xi, rest = x[gi == lab], x[gi.notna() & (gi != lab)]
            if len(xi) < min_n or len(rest) < min_n:
                rows.append({"group_type": gtype, "group": lab, "n": len(xi), "note": "too few tracts"})
                continue
            nat, li = _loadings(rest), _loadings(xi)
            row = {"group_type": gtype, "group": lab, "n": len(xi)}
            for m in nat:
                row[f"tucker_{m}"] = fa.tucker_congruence(nat[m], li[m])
            rows.append(row)
    return pd.DataFrame(rows)


def exclusion_table(ds: Dataset, elig: pd.Series, cols: list[str]) -> dict:
    """Tracts that are composite-eligible in the base (Phase 3) definition but incomplete on this set."""
    complete = ds.values[cols].notna().all(axis=1)
    lost = elig & ~complete
    base = elig
    pop = ds.meta["population"]
    out = {"n_base": int(base.sum()), "n_complete": int((base & complete).sum()), "n_lost": int(lost.sum()),
           "share_lost": float(lost.sum() / base.sum()), "pop_lost": float(pop[lost].sum()),
           "pop_share_lost": float(pop[lost].sum() / pop[base].sum()),
           "urban_share_lost": float(ds.meta["urban"][lost].astype(float).mean()) if lost.any() else np.nan,
           "urban_share_base": float(ds.meta["urban"][base].astype(float).mean())}
    for r in sorted(ds.meta["region"].dropna().unique()):
        out[f"region_share_lost_{r}"] = float((ds.meta["region"][lost] == r).mean()) if lost.any() else np.nan
        out[f"region_share_base_{r}"] = float((ds.meta["region"][base] == r).mean())
    per_var = {f"missing_{c}": int((base & ds.values[c].isna()).sum()) for c in cols}
    return {**out, **per_var}


def evaluate(set_name: str, info: dict, run: str, res, ds: Dataset, fixed: pd.DataFrame, cfg: dict, tucker: pd.DataFrame) -> dict:
    """Per-criterion pass/fail lines for one set on one run (raw or rank). A.5."""
    crit = cfg["criteria"]
    s, k = res.summary, len(info["vars"])
    row = {"set": set_name, "test": info["test"], "sensitivity_of": info["sensitivity_of"] or "", "run": run, "k": k,
           "n_fit": s["n_fit"], "pc1_share": s["pc1_share"], "kmo": s.get("kmo", np.nan),
           "parallel_factors": s.get("parallel_factors", np.nan),
           "pc1_share_disattenuated": s.get("pc1_share_disattenuated", np.nan),
           "parallel_factors_disattenuated": s.get("parallel_factors_disattenuated", np.nan),
           "noise_share_mean": s.get("noise_share_mean", np.nan), "noise_share_max": s.get("noise_share_max", np.nan)}
    if k < 3:
        row.update(testable=False, c1_k_ge_3="NOT TESTABLE", passed="NOT TESTABLE")
        return row
    ld = res.tables["loadings"]["efa_ml_loading"]
    row["testable"] = True
    row["c1_k_ge_3"] = "PASS"
    row["c2_one_factor"] = "PASS" if s["parallel_factors"] == 1 else f"FAIL ({int(s['parallel_factors'])} factors)"
    ok3 = bool((ld >= crit["loading_min"]).all())
    row["efa_loadings"] = ";".join(f"{v}={l:.2f}" for v, l in ld.items())
    row["efa_min_loading"] = float(ld.min())
    row["c3_loadings"] = "PASS" if ok3 else f"FAIL (min {ld.min():.2f}: {', '.join(v for v, l in ld.items() if l < crit['loading_min'])})"
    row["c4_no_boundary"] = "PASS" if not s["efa_heywood"] else "FAIL (boundary solution)"
    tt = tucker[[c for c in ("tucker_pca", "tucker_efa_ml") if c in tucker]]
    mt = float(np.nanmin(tt.to_numpy())) if len(tt) else np.nan
    row["min_tucker"] = mt
    row["c5_tucker"] = "PASS" if mt >= crit["tucker_min"] else f"FAIL (min {mt:.3f})"
    # criterion 6: redundancy with Income and Transportation domain scores (scores from this run, three methods)
    sc = res.scores
    rs = {}
    for m in METHOD_KEYS:
        if m not in sc or sc[m].isna().all():
            continue
        for d in ("income", "transportation"):
            ok = sc[m].notna() & fixed[d].notna()
            rs[(m, d)] = float(sc.loc[ok, m].corr(fixed.loc[ok, d]))
    maxr = max(abs(v) for v in rs.values())
    row["max_abs_r_income_transport"] = maxr
    for (m, d), v in rs.items():
        row[f"r_{m}_{d}"] = v
    ok = sc["equal_weight_z"].notna() & fixed["income"].notna() & fixed["transportation"].notna()
    r3 = fa.corr(np.column_stack([sc.loc[ok, "equal_weight_z"], fixed.loc[ok, "income"], fixed.loc[ok, "transportation"]]))
    vif = float(fa.vif(r3)[0])
    row["vif_with_income_transport"] = vif
    row["c6_redundancy"] = "PASS" if (maxr < crit["r_max"] and vif < crit["vif_max"]) else f"FAIL (max |r| {maxr:.2f}, VIF {vif:.1f})"
    cs = [row[c].startswith("PASS") for c in ("c1_k_ge_3", "c2_one_factor", "c3_loadings", "c4_no_boundary", "c5_tucker", "c6_redundancy")]
    row["passed"] = "PASS" if all(cs) else "FAIL"
    return row


def run_part_a(registry: Registry, year: int, ds: Dataset, only: list[str] | None = None, log=print) -> dict[str, pd.DataFrame]:
    cfg = load_cfg()
    exp = load_experiments()
    bounds = registry_bounds(registry)
    fixed = held_fixed_scores(ds, cfg)
    elig = composite_eligible(ds, year)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "cells").mkdir(parents=True, exist_ok=True)
    rows, ld_rows, corr_rows, agree_rows, excl_rows, tucker_rows, dom_rows = [], [], [], [], [], [], []
    for name, info in all_sets(cfg).items():
        if only and name not in only:
            continue
        cols = info["vars"]
        excl_rows.append({"set": name, "test": info["test"], **exclusion_table(ds, elig, cols)})
        for rank in (False, True):
            run = "rank" if rank else "raw"
            res = run_cell(ds, info["test"], f"{name}|rank" if rank else name, cols, pa_cfg=exp["parallel_analysis"],
                           bounds=bounds, seed=cfg["seed"], rank=rank)
            tk = tucker_subgroups(ds, cols, rank) if len(cols) >= 3 else pd.DataFrame()
            if len(tk):
                tucker_rows.append(tk.assign(set=name, run=run))
            rows.append(evaluate(name, info, run, res, ds, fixed, cfg, tk))
            for v, r_ in res.tables["loadings"].iterrows():
                ld_rows.append({"set": name, "run": run, "variable": v, **r_.to_dict()})
            for kind in ("pearson", "spearman"):
                t = res.tables[kind].stack().rename("r").reset_index()
                t.columns = ["a", "b", "r"]
                corr_rows.append(t.assign(set=name, run=run, kind=kind))
            for kind in ("method_spearman", "method_weighted_kappa", "method_share_changed_quintile"):
                t = res.tables[kind].stack().rename("value").reset_index()
                t.columns = ["a", "b", "value"]
                agree_rows.append(t.assign(set=name, run=run, metric=kind))
            sc = res.scores
            for m in [c for c in sc.columns if sc[c].notna().any()]:
                for d in ("income", "transportation", "reference_housing"):
                    ok = sc[m].notna() & fixed[d].notna()
                    dom_rows.append({"set": name, "run": run, "method": m, "domain": d, "n": int(ok.sum()),
                                     "pearson": float(sc.loc[ok, m].corr(fixed.loc[ok, d])),
                                     "spearman": float(sc.loc[ok, m].corr(fixed.loc[ok, d], method="spearman"))})
            d = OUT_DIR / "cells" / f"{name}__{run}"
            d.mkdir(exist_ok=True)
            for tname, t in res.tables.items():
                t.to_csv(d / f"{tname}.csv")
            sc.to_parquet(d / "scores.parquet")
            log(f"{name:24s} {run:4s} k={len(cols)} n={res.summary['n_fit']:,} -> {rows[-1]['passed']}")
    out = {
        "summary": pd.DataFrame(rows), "loadings": pd.DataFrame(ld_rows), "corr": pd.concat(corr_rows, ignore_index=True),
        "method_agreement": pd.concat(agree_rows, ignore_index=True), "exclusions": pd.DataFrame(excl_rows),
        "tucker": pd.concat(tucker_rows, ignore_index=True) if tucker_rows else pd.DataFrame(),
        "domain_corr": pd.DataFrame(dom_rows),
    }
    suffix = "" if not only else "_partial"
    for k, v in out.items():
        v.to_csv(TABLES_DIR / f"partA_{k}{suffix}.csv", index=False)
    return out


def decision_table(summary: pd.DataFrame, basis: str = "either") -> pd.DataFrame:
    """A.6: which sets pass in each test (pass on raw OR rank, owner decision), parents and sensitivity rows separately."""
    summary = summary.assign(sensitivity_of=summary["sensitivity_of"].fillna(""))
    piv = summary.pivot_table(index=["test", "set", "sensitivity_of"], columns="run", values="passed", aggfunc="first").reset_index()
    for c in ("raw", "rank"):
        if c not in piv:
            piv[c] = ""
    def verdict(r):
        if r["raw"] == "NOT TESTABLE":
            return "NOT TESTABLE"
        if basis == "either":
            return "PASS" if "PASS" in (r["raw"], r["rank"]) else "FAIL"
        return "PASS" if r["raw"] == "PASS" else "FAIL"
    piv["decision"] = piv.apply(verdict, axis=1)
    piv["basis"] = piv.apply(lambda r: "raw+rank" if r["raw"] == r["rank"] == "PASS" else ("raw" if r["raw"] == "PASS" else ("rank only" if r["rank"] == "PASS" else "")), axis=1)
    return piv
