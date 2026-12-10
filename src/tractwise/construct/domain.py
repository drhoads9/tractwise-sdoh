"""Domain-level diagnostics for one variable set (spec 7.2-7.4): coherence, stability inputs, method comparison."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import cohen_kappa_score

from tractwise.construct import factor as fa
from tractwise.construct.data import Dataset
from tractwise.construct.methods import construct
from tractwise.paths import CONFIG_DIR

LOADING_FLAG = 0.4  # convention, not a threshold with strong authority (spec 7.3)
SCORE_KEYS = ["equal_weight_z", "equal_weight_rank", "pca", "efa", "efa_pa", "efa_bartlett"]


def load_experiments(path: Path | None = None) -> dict:
    return yaml.safe_load((path or CONFIG_DIR / "experiments.yaml").read_text(encoding="utf-8"))


def cells_for_domain(cfg: dict) -> dict[str, list[str]]:
    """Named variable sets for a domain config: core, core+each candidate, core+all candidates, named sets."""
    core, cand = list(cfg["core"]), list(cfg.get("candidates", []))
    cells = {"core": core}
    for c in cand:
        cells[f"core+{c}"] = core + [c]
    if len(cand) > 1:
        cells["core+all_candidates"] = core + cand
    cells.update({k: list(v) for k, v in (cfg.get("sets") or {}).items()})
    return cells


def quintile(s: pd.Series) -> pd.Series:
    return pd.qcut(s.rank(method="first"), 5, labels=False)


@dataclass
class CellResult:
    domain: str
    cell: str
    variables: list[str]
    n_fit: int
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    summary: dict = field(default_factory=dict)
    scores: pd.DataFrame | None = None


def truncated_variance(mu: np.ndarray, se: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """Variance of N(mu, se^2) truncated to [lo, hi]: the sampling-error variance the Phase 2 Monte Carlo
    engine actually draws from. Plain se^2 is wrong for bounded variables because approximation SEs of
    proportions can be many times the possible range in tiny tracts (OQ-VRE)."""
    from scipy.stats import truncnorm

    out = np.full(mu.shape, np.nan)
    ok = np.isfinite(mu) & np.isfinite(se)
    m = np.clip(mu, lo, hi)
    pos = ok & (se > 0)
    out[ok & ~pos] = 0.0
    a = (lo - m[pos]) / se[pos]
    b = (hi - m[pos]) / se[pos]
    out[pos] = truncnorm.var(a, b, loc=m[pos], scale=se[pos])
    return out


def error_variance(ds: Dataset, cols: list[str], ok: np.ndarray, registry_bounds: dict) -> np.ndarray:
    """Mean sampling-error variance of each variable relative to its between-tract variance (Phase 2 SEs,
    truncated to the variable's valid range). Variables with no analytic SE (rank transform) get 0."""
    out = []
    for c in cols:
        x = ds.values.loc[ok, c].to_numpy(float)
        se = ds.se.loc[ok, c].to_numpy(float)
        if not np.isfinite(se).any():
            out.append(0.0)
            continue
        lo, hi = registry_bounds.get(c.split(":")[0], (0.0, np.inf))
        if ":" in c:  # log transform: delta-method SE, unbounded
            lo, hi = -np.inf, np.inf
        out.append(np.nanmean(truncated_variance(x, se, lo, hi)) / x.var(ddof=1))
    return np.array(out)


def registry_bounds(registry) -> dict:
    from tractwise.uncertainty.montecarlo import variable_bounds

    names = [v.id for v in registry.variables]
    lo, hi = variable_bounds(registry, names)
    return {n: (float(a), float(b)) for n, a, b in zip(names, lo, hi)}


def run_cell(ds: Dataset, domain: str, cell: str, cols: list[str], *, pa_cfg: dict, bounds: dict, seed: int = 0,
             keep_scores: bool = True, rank: bool = False) -> CellResult:
    oriented = ds.oriented(cols)
    if rank:  # OQ-ZEROINFLATE: run the whole diagnostic on national percentile ranks (Spearman-type structure)
        oriented = oriented.rank(pct=True).where(oriented.notna())
    ok = oriented.notna().all(axis=1).to_numpy()
    x = oriented.to_numpy(float)[ok]
    z = (x - x.mean(0)) / x.std(0, ddof=1)
    n, p = z.shape
    res = CellResult(domain, cell, cols, n)
    r = fa.corr(z)
    rho = pd.DataFrame(x).corr(method="spearman").to_numpy()
    res.tables["pearson"] = pd.DataFrame(r, index=cols, columns=cols)
    res.tables["spearman"] = pd.DataFrame(rho, index=cols, columns=cols)

    s: dict = {"domain": domain, "cell": cell, "rank_transformed": rank, "p": p, "n_fit": n, "variables": ",".join(cols)}
    if p >= 2:
        s["max_abs_offdiag_r"] = float(np.abs(r - np.eye(p)).max())
    eig = np.sort(np.linalg.eigvalsh(r))[::-1]
    s["pc1_share"] = float(eig[0] / p)
    s["eigenvalues"] = ";".join(f"{e:.3f}" for e in eig)
    if p >= 3:
        kmo_all, kmo_var = fa.kmo(r)
        s["kmo"] = kmo_all
        thr, k = fa.parallel_analysis(n, p, eig, n_sim=pa_cfg["n_sim"], quantile=pa_cfg["quantile"], seed=seed)
        s["parallel_factors"] = int(k)
        s["vif_max"] = float(fa.vif(r).max())
    else:
        kmo_var = np.full(p, np.nan)
        s["kmo"] = np.nan
        s["parallel_factors"] = np.nan
        s["vif_max"] = float(fa.vif(r).max()) if p == 2 else np.nan

    pca = fa.pca_first(r)
    tab = pd.DataFrame({"pca_loading": pca.loadings, "pca_weight": pca.weights, "kmo_var": kmo_var,
                        "vif": fa.vif(r) if p >= 2 else np.nan}, index=cols)
    if p >= 3:
        ml, pa_ = fa.efa_ml(r, 1), fa.efa_pa(r, 1)
        tab["efa_ml_loading"] = ml.loadings[:, 0]
        tab["communality"] = ml.communalities
        tab["efa_pa_loading"] = pa_.loadings[:, 0]
        s.update(efa_ml_converged=ml.converged, efa_heywood=bool(ml.heywood),
                 efa_negative_loading=bool((ml.loadings[:, 0] < 0).any()),
                 efa_min_loading=float(ml.loadings[:, 0].min()),
                 n_loading_below_0_4=int((ml.loadings[:, 0] < LOADING_FLAG).sum()))
        s["efa_variance_explained"] = float((ml.loadings[:, 0] ** 2).sum() / p)
    else:
        s["efa_skipped"] = f"k={p}<3 (spec 7.2)"
    res.tables["loadings"] = tab

    # two-factor exploratory fit (diagnostic only); identified when df = ((p-2)^2 - (p+2))/2 >= 0, i.e. p >= 5
    if p >= 5:
        f2 = fa.efa_ml(r, 2)
        pat, phi = fa.oblimin(f2.loadings)
        sl = fa.schmid_leiman(pat, phi, f2.uniqueness)
        s.update(ecv=sl["ecv"], omega_h=sl["omega_h"], two_factor_phi=float(phi[0, 1]))
        res.tables["two_factor_pattern"] = pd.DataFrame(pat, index=cols, columns=["F1", "F2"])
    elif p == 4:
        s["two_factor_note"] = "two-factor model not identified with 4 indicators; ECV/omega_h not computed"

    # noise effect: disattenuated correlations from Phase 2 error variances
    ev = np.full(p, np.nan) if rank else error_variance(ds, cols, ok, bounds)
    tab["noise_share"] = ev
    s["noise_share_max"] = float(np.nanmax(ev)) if not rank else np.nan
    s["noise_share_mean"] = float(np.nanmean(ev)) if not rank else np.nan
    if p >= 2 and not rank:
        rd = fa.disattenuate(r, ev)
        eig_d = np.sort(np.linalg.eigvalsh(rd))[::-1]
        s["pc1_share_disattenuated"] = float(max(eig_d[0], 0) / p)
        if p >= 3 and np.linalg.eigvalsh(rd).min() > 1e-6:
            tab["efa_ml_loading_disattenuated"] = fa.efa_ml(rd, 1).loadings[:, 0]
            thr, kd = fa.parallel_analysis(n, p, eig_d, n_sim=pa_cfg["n_sim"], quantile=pa_cfg["quantile"], seed=seed)
            s["parallel_factors_disattenuated"] = int(kd)
        res.tables["pearson_disattenuated"] = pd.DataFrame(rd, index=cols, columns=cols)

    # scores
    scores = pd.DataFrame(index=oriented.index, columns=SCORE_KEYS, dtype=float)
    for m in ("equal_weight_z", "equal_weight_rank", "pca"):
        scores[m] = construct(oriented, m)[0]
    if p >= 3:
        scores["efa"] = construct(oriented, "efa")[0]
        scores["efa_pa"] = construct(oriented, "efa", efa_method="pa")[0]
        scores["efa_bartlett"] = construct(oriented, "efa", score_kind="bartlett")[0]
    sc = scores.loc[ok]
    keys = [k for k in SCORE_KEYS if sc[k].notna().all()]
    res.tables["method_pearson"] = sc[keys].corr()
    res.tables["method_spearman"] = sc[keys].corr(method="spearman")
    q = sc[keys].apply(quintile)
    kap = pd.DataFrame(index=keys, columns=keys, dtype=float)
    chg = pd.DataFrame(index=keys, columns=keys, dtype=float)
    for a_ in keys:
        for b_ in keys:
            kap.loc[a_, b_] = cohen_kappa_score(q[a_], q[b_], weights="linear")
            chg.loc[a_, b_] = float((q[a_] != q[b_]).mean())
    res.tables["method_weighted_kappa"] = kap
    res.tables["method_share_changed_quintile"] = chg
    res.summary = s
    if keep_scores:
        res.scores = scores
    return res
