"""Composite grid (spec 7.1 factor 5, 7.3, 7.4): domain scores by method, composite by method."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score

from tractwise.construct import factor as fa
from tractwise.construct import transport as T
from tractwise.construct.data import Dataset
from tractwise.construct.domain import quintile
from tractwise.construct.methods import construct

METHODS = ("equal_weight_z", "equal_weight_rank", "pca", "efa")


def _std(s: pd.Series) -> pd.Series:
    return (s - s.mean()) / s.std(ddof=1)


def domain_score(ds: Dataset, d: dict, method: str) -> tuple[pd.Series | None, str]:
    """Standardized (national z over scored tracts) domain score, higher = more deprived. Returns (None, reason)
    when the cell is invalid (for example EFA with fewer than 3 indicators)."""
    if "vars" in d:
        if method == "efa" and len(d["vars"]) < 3:
            return None, f"efa skipped: k={len(d['vars'])}<3 (spec 7.2)"
        return _std(construct(ds.oriented(d["vars"]), method)[0]), ""
    if "strat" in d:
        c = d["strat"]
        if method == "equal_weight_rank":
            return None, "rank method not defined for stratified handling (used equal_weight_z elsewhere)"
        labels = T.strata(ds, c["kind"], c["param"])
        s, info = T.stratified_score(ds, labels, T.VARSETS[c["varset"]], c["handling"], method)
        if info["skipped"]:
            return None, ";".join(info["skipped"])
        return _std(s), ""
    if "continuous" in d:
        if method == "equal_weight_rank":
            return None, "rank method not defined for continuous transport score"
        return _std(T.continuous_score(ds, method, d["continuous"]["cap"])), ""
    raise ValueError(d)


def composite_diagnostics(scores: pd.DataFrame) -> dict:
    """Coherence of the domain-score matrix."""
    ok = scores.notna().all(axis=1)
    z = scores[ok].to_numpy()
    r = fa.corr(z)
    p = z.shape[1]
    out = {"n": int(ok.sum()), "k_domains": p, "max_offdiag_r": float(np.abs(r - np.eye(p)).max()),
           "vif_max": float(fa.vif(r).max()), "pc1_share": float(fa.pca_first(r).explained[0])}
    if p >= 3:
        out["kmo"] = fa.kmo(r)[0]
        eig = np.sort(np.linalg.eigvalsh(r))[::-1]
        out["parallel_factors"] = int(fa.parallel_analysis(len(z), p, eig, n_sim=30, seed=0)[1])
        ml = fa.efa_ml(r, 1)
        out["efa_loadings"] = ";".join(f"{c}={l:.2f}" for c, l in zip(scores.columns, ml.loadings[:, 0]))
        out["efa_min_loading"] = float(ml.loadings[:, 0].min())
        out["efa_heywood"] = bool(ml.heywood)
    out["pca_loadings"] = ";".join(f"{c}={l:.2f}" for c, l in zip(scores.columns, fa.pca_first(r).loadings))
    return out


def run_grid(ds: Dataset, cfg: dict) -> dict[str, pd.DataFrame]:
    defs = cfg["domain_defs"]
    cache: dict[tuple[str, str], pd.Series | None] = {}
    skipped: list[dict] = []

    def dscore(name, method):
        key = (name, method)
        if key not in cache:
            s, why = domain_score(ds, defs[name], method)
            cache[key] = s
            if s is None:
                skipped.append({"domain_def": name, "domain_method": method, "reason": why})
        return cache[key]

    diag_rows, cell_rows, corr_rows = [], [], []
    scores_store: dict[tuple[str, str, str], pd.Series] = {}
    for cname, dnames in cfg["composites"].items():
        for dm in METHODS:
            parts = {n: dscore(n, dm) for n in dnames}
            if any(v is None for v in parts.values()):
                continue
            mat = pd.DataFrame(parts)
            if dm in ("equal_weight_z", "pca", "efa"):  # diagnostics once per domain method
                d = composite_diagnostics(mat)
                diag_rows.append({"composite": cname, "domain_method": dm, **d})
                if dm == "equal_weight_z":
                    corr_rows.append(mat.corr().assign(composite=cname))
            for cm in METHODS:
                if cm == "efa" and len(dnames) < 3:
                    continue
                s = construct(mat, cm)[0]
                scores_store[(cname, dm, cm)] = s
                cell_rows.append({"composite": cname, "domain_method": dm, "composite_method": cm, "n": int(s.notna().sum())})
    return {
        "diagnostics": pd.DataFrame(diag_rows),
        "cells": pd.DataFrame(cell_rows),
        "skipped": pd.DataFrame(skipped).drop_duplicates(),
        "domain_corr": pd.concat(corr_rows),
        "scores": scores_store,
        "domain_scores": cache,
    }


def agreement(a: pd.Series, b: pd.Series, meta: pd.DataFrame) -> dict:
    ok = a.notna() & b.notna()
    qa, qb = quintile(a[ok]), quintile(b[ok])
    chg = qa != qb
    top_a = a[ok] >= a[ok].quantile(0.9)
    top_b = b[ok] >= b[ok].quantile(0.9)
    return {
        "n": int(ok.sum()),
        "pearson": float(a[ok].corr(b[ok])),
        "spearman": float(a[ok].corr(b[ok], method="spearman")),
        "weighted_kappa": float(cohen_kappa_score(qa, qb, weights="linear")),
        "share_changed_quintile": float(chg.mean()),
        "share_changed_2plus": float(((qa - qb).abs() >= 2).mean()),
        "top_decile_overlap": float((top_a & top_b).sum() / top_a.sum()),
        "changed_share_urban": float(chg[(meta.loc[ok.index[ok], "urban"] == True).to_numpy()].mean()),  # noqa: E712
        "changed_share_rural": float(chg[(meta.loc[ok.index[ok], "urban"] == False).to_numpy()].mean()),  # noqa: E712
    }
