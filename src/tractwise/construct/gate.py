"""Justification gate for optional domains and candidate variables (spec 2.3), from saved Phase 3 tables.

Criteria (all must hold): (1) coherence: EFA loading >= 0.4 and positive, no Heywood case, first factor still the only
retained parallel-analysis factor, and the core domain itself coherent; (2) non-redundancy: abs(r) < 0.85 with every
core variable (or other domain score) and VIF < 5; (3) stability: Tucker congruence >= 0.95 across regions and
urban/rural, PCA and EFA. A rationale (criterion 0) is recorded in the registry description for every item.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise.construct.domain import cells_for_domain, load_experiments
from tractwise.construct.run_domains import OUT_DIR, TABLES_DIR

LOADING_MIN, R_MAX, VIF_MAX, TUCKER_MIN = 0.4, 0.85, 5.0, 0.95


def _cell_dir(domain: str, cell: str):
    return OUT_DIR / "cells" / f"{domain}__{cell.replace('+', '_plus_').replace('|', '_')}"


def run_gate() -> pd.DataFrame:
    cfg = load_experiments()
    summ = pd.read_csv(TABLES_DIR / "domain_cells_summary.csv")
    stab = pd.read_csv(TABLES_DIR / "stability_subgroups.csv")
    summ = summ[~summ["rank_transformed"]].set_index(["domain", "cell"])
    rows = []
    for dom, dcfg in cfg["domains"].items():
        core_cell = summ.loc[(dom, "core")]
        core_ok = bool(core_cell.get("efa_negative_loading") is False and core_cell.get("n_loading_below_0_4", 1) == 0
                       and not core_cell.get("efa_heywood", True) and core_cell.get("parallel_factors", 9) == 1) \
            if core_cell["p"] >= 3 else False
        for cand in dcfg.get("candidates", []):
            cell = f"core+{cand}"
            row_s = summ.loc[(dom, cell)]
            ld = pd.read_csv(_cell_dir(dom, cell) / "loadings.csv", index_col=0)
            pr = pd.read_csv(_cell_dir(dom, cell) / "pearson.csv", index_col=0)
            core_vars = list(dcfg["core"])
            st = stab[(stab.domain == dom) & (stab.cell == cell)]
            rows.append({
                "item": cand, "type": "candidate", "domain": dom, "cell": cell,
                "efa_loading": float(ld.loc[cand, "efa_ml_loading"]),
                "max_abs_r_with_core": float(pr.loc[cand, core_vars].abs().max()),
                "vif": float(ld.loc[cand, "vif"]),
                "cell_heywood": bool(row_s["efa_heywood"]), "cell_parallel_factors": float(row_s["parallel_factors"]),
                "domain_core_coherent": core_ok,
                "min_tucker": float(st[["tucker_pca", "tucker_efa_ml"]].min().min()),
            })
        if dom in ("social_support", "food_access"):
            cell = "core"
            ld = pd.read_csv(_cell_dir(dom, cell) / "loadings.csv", index_col=0)
            st = stab[(stab.domain == dom) & (stab.cell == cell)]
            rows.append({
                "item": dom, "type": "optional_domain", "domain": dom, "cell": cell,
                "efa_loading": float(ld["efa_ml_loading"].min()) if "efa_ml_loading" in ld else np.nan,
                "max_abs_r_with_core": np.nan, "vif": float(ld["vif"].max()),
                "cell_heywood": bool(core_cell.get("efa_heywood", False)),
                "cell_parallel_factors": float(core_cell.get("parallel_factors", np.nan)),
                "domain_core_coherent": core_ok,
                "min_tucker": float(st[["tucker_pca", "tucker_efa_ml"]].min().min()) if len(st) else np.nan,
            })
    out = pd.DataFrame(rows)
    # cross-domain redundancy for optional domains from the composite grid (equal-weight domain scores)
    corr = pd.read_csv(TABLES_DIR / "composite_domain_corr.csv", index_col=0)
    c9 = corr[corr.composite == "C9_plus_both"].drop(columns="composite")
    for item in ("support", "food"):
        dom = {"support": "social_support", "food": "food_access"}[item]
        others = [c for c in c9.columns if c != item and not np.isnan(c9.loc[item, c])]
        out.loc[(out.item == dom), "max_abs_r_with_core"] = float(c9.loc[item, others].abs().max())
        out.loc[(out.item == dom), "most_correlated_domain"] = str(c9.loc[item, others].abs().idxmax())
    diag = pd.read_csv(TABLES_DIR / "composite_diagnostics.csv")
    v = diag[(diag.composite == "C9_plus_both") & (diag.domain_method == "equal_weight_z")]["vif_max"].iloc[0]
    out.loc[out.type == "optional_domain", "vif"] = v

    def verdict(r) -> str:
        fails = []
        if not r["domain_core_coherent"]:
            fails.append("core domain not coherent")
        if np.isnan(r["efa_loading"]):
            fails.append("coherence not testable (fewer than 3 indicators, no factor model)")
        elif not (r["efa_loading"] >= LOADING_MIN):
            fails.append(f"loading {r['efa_loading']:.2f} < {LOADING_MIN}")
        if r["type"] == "candidate" and (r["cell_heywood"] or r["cell_parallel_factors"] > 1):
            fails.append("cell has Heywood case or >1 parallel factor")
        if not (r["max_abs_r_with_core"] < R_MAX):
            fails.append(f"max abs r {r['max_abs_r_with_core']:.3f} >= {R_MAX}")
        if not (r["vif"] < VIF_MAX):
            fails.append(f"VIF {r['vif']:.1f} >= {VIF_MAX}")
        if np.isnan(r["min_tucker"]):
            fails.append("stability not testable (fewer than 3 indicators)")
        elif not (r["min_tucker"] >= TUCKER_MIN):
            fails.append(f"Tucker {r['min_tucker']:.3f} < {TUCKER_MIN}")
        return "PASS" if not fails else "FAIL: " + "; ".join(fails)

    out["gate"] = out.apply(verdict, axis=1)
    out.to_csv(TABLES_DIR / "gate_decisions.csv", index=False)
    return out
