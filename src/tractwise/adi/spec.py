"""Build Monte Carlo specs (`mc.McSpec`) for the reconstructed ADI and the CDI from the cleaned ACS frames.

Standard errors (mixed design, owner-accepted):
* inputs with block-group variance replicates: exact replicate SE of the derived input (if the replicate SE is 0 or missing: Census approximation);
* inputs without replicates (the four ADI medians; plumbing): published MOE / 1.645 for medians, Census approximation for plumbing;
* medians with an estimate but no MOE (top-coded and similar): CV borrowed from the k = 200 block groups with the nearest estimates (OQ-NULLSE, re-estimated at
  block-group level, per median);
* block-group values imputed from the tract, county or state carry the published SE of that geography (a lower bound: within-tract block-group variation is not added);
* M3 sensitivity: `median_se_scale` multiplies the median SEs.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise.adi import mc
from tractwise.adi import reconstruct as R
from tractwise.adi.inputs import compute_inputs, input_moe, load_inputs
from tractwise.shrinkage import tract_shrink

Z90 = 1.645


def cv_impute(est: pd.Series, moe: pd.Series, target: pd.Series, k: int = 200) -> pd.Series:
    """CV (SE/estimate) for `target` values, borrowed as the median CV of the k valid block groups with the nearest estimates (rolling window on sorted estimates)."""
    ok = (est > 0) & (moe > 0)
    e, cv = est[ok].to_numpy(), (moe[ok] / Z90 / est[ok]).to_numpy()
    o = np.argsort(e)
    e, cv = e[o], cv[o]
    roll = pd.Series(cv).rolling(k, center=True, min_periods=max(10, k // 4)).median().bfill().ffill().to_numpy()
    idx = np.clip(np.searchsorted(e, target.to_numpy(float)), 0, len(e) - 1)
    return pd.Series(roll[idx], index=target.index)


def _tract_idx(index: pd.Index) -> np.ndarray:
    return pd.factorize(index.str[:11])[0]


def adi_spec(fr: R.Frames, variant: R.Variant, rep_se: pd.DataFrame | None, *, median_se_scale: float = 1.0, name: str = "adi") -> mc.McSpec:
    """Spec for the reconstructed ADI (variant must be per-tract shrinkage of the four medians; the other inputs are not shrunk)."""
    if variant.shrink_inputs or variant.shrink not in ("none", "tract"):
        raise ValueError("A2 engine supports tract shrinkage of the four medians only (the selected specification)")
    rec = R.reconstruct(fr, variant)
    scored = rec["pct"].notna()
    bg = fr.bg
    idx_all = bg.index
    tract_of = pd.Series(idx_all.str[:11], index=idx_all)
    drop = R._drop(variant, fr.year)
    inputs = [i for i in load_inputs() if i.id not in drop]
    cols = [i.id for i in inputs]
    n, p = len(idx_all), len(cols)
    mu, se, w, Z, zse = (np.full((n, p), np.nan) for _ in range(5))
    w[:] = 1.0
    lo, hi = np.full(p, 0.0), np.full(p, 100.0)
    source: dict[str, np.ndarray] = {}
    inc_cell = R.MEDIANS["MEDFI"] if variant.income == "family" else R.MEDIANS["MEDHH"]
    med_cell = {"MEDFI": inc_cell, "MEDHV": R.MEDIANS["MEDHV"], "MEDRNT": R.MEDIANS["MEDRNT"], "MEDMORT": R.MEDIANS["MEDMORT"]}

    raw = compute_inputs(bg)
    approx = input_moe(bg) / Z90
    for j, inp in enumerate(inputs):
        if inp.kind == "median":
            cell = med_cell[inp.id]
            v = bg[cell + "E"].astype(float)
            v = v.where(v > 0)
            M = bg[cell + "M"].astype(float).where(lambda s: s > 0)
            Zt = pd.Series(idx_all.str[:11].map(fr.tract[cell + "E"]), index=idx_all)
            Mt = pd.Series(idx_all.str[:11].map(fr.tract[cell + "M"]), index=idx_all).where(lambda s: s > 0)
            c = pd.Series(idx_all.str[:5].map(fr.county[cell + "E"]), index=idx_all)
            Mc = pd.Series(idx_all.str[:5].map(fr.county[cell + "M"]), index=idx_all).where(lambda s: s > 0)
            tt = Zt.fillna(c)
            if variant.shrink == "tract":
                _, wts = tract_shrink(pd.DataFrame({"x": bg[cell + "E"]}), pd.DataFrame({"x": M}), pd.DataFrame({"x": fr.tract[cell + "E"]}), tract_of)
                ww = wts["x"]
            else:
                ww = pd.Series(np.nan, index=idx_all)
            shrunk_row = ww.notna() & v.notna()
            mu_j = v.where(v.notna(), tt)
            w_j = pd.Series(1.0, index=idx_all).where(~shrunk_row, ww)
            # SE: own BG value -> published MOE, else CV imputed; imputed from tract/county -> that geography's SE (CV imputed if its MOE is missing)
            cv = cv_impute(v, M, mu_j)
            se_pub = (M / Z90).where(M.notna(), cv * mu_j)
            se_src = np.where(v.isna(), np.where(Zt.notna(), "imputed from tract", np.where(c.notna(), "imputed from county", "none")),
                              np.where(M.notna(), "published MOE", "CV imputed"))
            se_imp = np.where(Zt.notna(), (Mt / Z90).where(Mt.notna(), cv * mu_j), (Mc / Z90).where(Mc.notna(), cv * mu_j))
            se_j = pd.Series(np.where(v.isna(), se_imp, se_pub), index=idx_all) * median_se_scale
            mu[:, j], se[:, j], w[:, j] = mu_j.to_numpy(), se_j.fillna(0.0).to_numpy(), w_j.to_numpy()
            Z[:, j] = Zt.fillna(0.0).to_numpy()
            zse[:, j] = (Mt / Z90).fillna(0.0).to_numpy() * median_se_scale
            lo[j], hi[j] = 1.0, np.inf
            source[inp.id] = se_src
            continue
        mu[:, j] = raw[inp.id].to_numpy()
        rs = rep_se[inp.id].reindex(idx_all) if (rep_se is not None and inp.id in rep_se.columns) else pd.Series(np.nan, index=idx_all)
        ap = approx[inp.id]
        use_rep = rs.notna() & (rs > 0)
        se[:, j] = np.where(use_rep, rs, ap).astype(float)
        src = np.where(use_rep, "replicate", np.where(rs.notna(), "approximation (replicate SE = 0)", "approximation (no replicates)"))
        source[inp.id] = src
        if inp.kind in ("log_ratio", "log_prop"):
            lo[j], hi[j] = -np.inf, (np.log(100.0) if inp.kind == "log_prop" else np.inf)
    se = np.nan_to_num(se, nan=0.0)
    coef = np.array([i.coef for i in inputs], dtype=float)
    keep = scored.to_numpy()
    tr = _tract_idx(idx_all[keep])
    spec = mc.McSpec(name=name, index=idx_all[keep].to_numpy(), cols=cols, mu=mu[keep], se=se[keep], lo=lo, hi=hi, w=w[keep], Z=np.nan_to_num(Z[keep]), weights=coef,
                     rank="adi", zse=np.where(w[keep] < 1, np.nan_to_num(zse[keep]), 0.0), tract_idx=tr, source={k: v[keep] for k, v in source.items()},
                     meta={"index": "ADI", "acs_year": fr.year, "variant": variant.name, "median_se_scale": median_se_scale})
    spec.meta["point_pct"] = None
    return spec


def check_zero_noise(spec: mc.McSpec, pct_ref: pd.Series) -> dict:
    """The spec at zero noise must reproduce the pipeline's own percentile exactly."""
    got = pd.Series(mc.point_pct(spec), index=spec.index)
    ref = pct_ref.reindex(got.index)
    return {"n": len(got), "n_equal": int((got.astype(float) == ref).sum()), "max_abs_diff": float((got.astype(float) - ref).abs().max())}


# --------------------------------------------------------------------------------------------------- CDI
def cdi_spec(bg: pd.DataFrame, tract: pd.DataFrame, county: pd.DataFrame, state: pd.DataFrame, rep_se: pd.DataFrame | None, *, median_se_scale: float = 1.0,
             do_shrink: bool = True, name: str = "cdi") -> tuple[mc.McSpec, pd.DataFrame]:
    """Spec for the CDI (CMS SAS logic). Returns (spec, the pipeline's own `construct` output for verification)."""
    from tractwise.cdi import build as C

    comps = C.components()
    cols = [c.id for c in comps]
    out = C.construct(bg, tract, county, state, do_shrink=do_shrink)
    vals, moe = C.component_values(bg), C.component_moe(bg)
    lv = {"t": C.component_values(tract), "c": C.component_values(county), "s": C.component_values(state)}
    lm = {"t": C.component_moe(tract), "c": C.component_moe(county), "s": C.component_moe(state)}
    gk = {"t": bg.index.str[:11], "c": bg.index.str[:5], "s": bg.index.str[:2]}
    tract_of = pd.Series(bg.index.str[:11], index=bg.index)
    _, wts = tract_shrink(vals, moe, lv["t"], tract_of, apply=do_shrink)
    n, p = len(bg), len(cols)
    mu, se, w, Z, zse = (np.full((n, p), np.nan) for _ in range(5))
    w[:] = 1.0
    lo, hi = np.zeros(p), np.ones(p)
    source: dict[str, np.ndarray] = {}
    for j, c in enumerate(comps):
        v = vals[c.id]
        own = v.notna() & ((v != 0) if c.id == "Inc_dis_upd" else True)
        mu_j, se_j = v.where(own).copy(), pd.Series(np.nan, index=bg.index)
        src = pd.Series(np.where(own, "", "none"), index=bg.index, dtype=object)
        if c.kind == "median":
            ok = own & (bg[next(iter(c.num)) + "M"] > 0)
            cvv = cv_impute(v, bg[next(iter(c.num)) + "M"].where(lambda s: s > 0), v.fillna(v.median()))
            se_own = (moe[c.id] / Z90).where(ok, cvv * v)
            src = src.where(~own, np.where(ok, "published MOE", "CV imputed"))
        else:
            rs = rep_se[c.id].reindex(bg.index) if (rep_se is not None and c.id in rep_se.columns) else pd.Series(np.nan, index=bg.index)
            ap = (moe[c.id] / Z90)
            use = rs.notna() & (rs > 0)
            se_own = pd.Series(np.where(use, rs, ap), index=bg.index)
            src = src.where(~own, np.where(use, "replicate", np.where(rs.notna(), "approximation (replicate SE = 0)", "approximation (no replicates)")))
        se_j = se_own.where(own)
        # values imputed from a higher geography, in the order tract, county, state (log-ratio column: zero/NaN invalid)
        for lvl, label in (("t", "imputed from tract"), ("c", "imputed from county"), ("s", "imputed from state")):
            val = pd.Series(lv[lvl][c.id].reindex(gk[lvl]).to_numpy(), index=bg.index)
            m_l = pd.Series(lm[lvl][c.id].reindex(gk[lvl]).to_numpy(), index=bg.index)
            valid = val.notna() & ((val != 0) if c.id == "Inc_dis_upd" else True)
            fill = mu_j.isna() & valid
            mu_j = mu_j.where(~fill, val)
            se_l = (m_l / Z90) if c.kind != "median" else (m_l / Z90)
            se_j = se_j.where(~fill, se_l.fillna(0.0))
            src = src.where(~fill, label)
        ww = wts[c.id].fillna(1.0) if do_shrink else pd.Series(1.0, index=bg.index)
        sh_row = own & wts[c.id].notna() if do_shrink else pd.Series(False, index=bg.index)
        w_j = ww.where(sh_row, 1.0)
        mu[:, j], se[:, j], w[:, j] = mu_j.to_numpy(), se_j.fillna(0.0).to_numpy() * (median_se_scale if c.kind == "median" else 1.0), w_j.to_numpy()
        Z[:, j] = lv["t"][c.id].reindex(gk["t"]).fillna(0.0).to_numpy()
        zse[:, j] = (lm["t"][c.id].reindex(gk["t"]).fillna(0.0) / Z90).to_numpy() * (median_se_scale if c.kind == "median" else 1.0)
        source[c.id] = src.to_numpy()
        if c.kind == "median":
            lo[j], hi[j] = 1.0, np.inf
        elif c.kind == "ratio100":
            lo[j], hi[j] = 1e-6, np.inf
    flag = C.suppression_flag(bg)
    scored = ((flag == "") & out["score"].notna()).to_numpy()
    coef = pd.Series(out.attrs["coef"]).reindex(cols).to_numpy()
    # standardization constants from the point-estimate imputed values of the unsuppressed block groups (as in the SAS code), held fixed in draws
    shrunk, _ = tract_shrink(vals, moe, lv["t"], tract_of, apply=do_shrink)
    imp = C.impute(shrunk, lv["t"], lv["c"], lv["s"], bg.index)
    ns = (flag == "").to_numpy()
    m_c, s_c = imp[ns].mean().reindex(cols).to_numpy(), imp[ns].std(ddof=1).reindex(cols).to_numpy()
    weights = coef / s_c
    offset = float(-(coef * m_c / s_c).sum())
    keep = scored
    log_cols = [cols.index("Inc_dis_upd")]
    spec = mc.McSpec(name=name, index=bg.index[keep].to_numpy(), cols=cols, mu=mu[keep], se=np.nan_to_num(se[keep]), lo=lo, hi=hi, w=w[keep], Z=np.nan_to_num(Z[keep]), weights=weights,
                     log_cols=log_cols, offset=offset, rank="cdi", zse=np.where(w[keep] < 1, zse[keep], 0.0), tract_idx=_tract_idx(bg.index[keep]), source={k: v[keep] for k, v in source.items()},
                     meta={"index": "CDI", "do_shrink": do_shrink, "median_se_scale": median_se_scale})
    return spec, out


def attach_cov(spec: mc.McSpec, geoid: np.ndarray, cov: np.ndarray, ids: list[str], usable_sources: tuple[str, ...] = ("replicate",)) -> mc.McSpec:
    """Covariance-preserving mode: columns that use a replicate SE are drawn jointly from the block group's replicate covariance matrix; their independent SE is zeroed.
    `usable_sources`: the SE-source labels that mark a column/block group as covered by the joint block (M2-joint adds "M2 replicate" for the interpolated medians)."""
    pos = {c: j for j, c in enumerate(spec.cols)}
    cols = [i for i in ids if i in pos]
    sel_ids = [ids.index(i) for i in cols]
    row = pd.Index(geoid).get_indexer(spec.index.astype("U12"))
    ok = row >= 0
    C = np.zeros((spec.m, len(cols), len(cols)), dtype=np.float64)
    C[ok] = cov[np.ix_(row[ok], sel_ids, sel_ids)] if False else cov[row[ok]][:, sel_ids][:, :, sel_ids]
    # a column whose SE comes from the approximation (replicate SE zero or missing) is not in the joint block for that block group
    for k, c in enumerate(cols):
        usable = np.isin(spec.source[c], list(usable_sources))
        C[~usable, k, :] = 0.0
        C[~usable, :, k] = 0.0
    w, V = np.linalg.eigh(C)
    A = (V * np.sqrt(np.clip(w, 0.0, None))[:, None, :]).astype(np.float32)
    se_ind = spec.se.copy()
    for k, c in enumerate(cols):
        se_ind[np.isin(spec.source[c], list(usable_sources)), pos[c]] = 0.0
    spec.cov_cols, spec.cov_A, spec.se_ind = [pos[c] for c in cols], A, se_ind
    spec.cov_sd = np.sqrt(np.einsum("mkl,mkl->mk", A, A, dtype=np.float64)).astype(np.float32)
    return spec
