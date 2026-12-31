"""Reference noise (plan section 4 and Amendment 7): sampling error in the tract values that shrinkage pulls block-group inputs toward.

The A3 headline holds each tract value Z fixed. A tract estimate is built from the same survey responses as its block groups, so its error is positively
correlated with theirs and adds to the variance of the shrunk value w*x + (1-w)*Z.

Variants, all driven by the same block-group draws as the A3 headline run (common random numbers):
* `shared`      Z moves by the sum of its block groups' deviations, each weighted by the block group's share of the tract denominator, plus independent
                noise for the share not covered by scored block groups with their own value.
* `rescaled`    as `shared`, scaled in each tract and input so that the SD of Z equals the published tract SE.
* `calibrated`  as `shared`, with the shrinkage weights recomputed in every draw from the drawn block-group and tract values. Draws add noise on top of
                estimates that are already noisy, which inflates t2 and so raises w; t2 is therefore scaled by one factor per input so that the mean weight
                over draws equals the mean weight at the point estimate. `reweighted` (no rescaling) appears in the validation only.
* `independent` Z gets independent normal noise with SD = published tract SE (understates the effect; kept for comparison).
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp

from tractwise import paths
from tractwise.adi import mc

YEAR = 2024
SEED = 20261228
REF_SEED = 20261230
N_HEAD = 5000
ROOT = paths.INTERIM_DIR / "adi" / "refnoise"
STORES = paths.INTERIM_DIR / "adi" / "mc"
Z90 = 1.645
VARIANTS = {"shared": "shared tract noise", "rescaled": "shared, rescaled to the published tract SE", "calibrated": "shared, shrinkage weights recomputed per draw",
            "independent": "independent tract noise"}
PRIMARY_VARIANT = "shared"


@dataclass
class RefModel:
    tid: np.ndarray  # m, tract of each scored block group
    M: sp.csr_matrix  # nt x m indicator
    Zt: np.ndarray  # nt x p tract values
    zse: np.ndarray  # nt x p published tract SE
    a: np.ndarray  # m x p weight of each block group's deviation in the tract deviation
    resid: np.ndarray  # nt x p SD of the uncovered part
    implied: np.ndarray  # nt x p SD implied by the covered part (nominal SEs)
    scale: np.ndarray  # nt x p factor for `rescaled`
    mu_c: np.ndarray
    s2: np.ndarray | None = None  # m x p squared SE used by the shrinkage formula
    b: np.ndarray | None = None  # nt, block groups per tract (all of them)
    fixed_ss: np.ndarray | None = None  # nt x p sum of squared deviations from unscored members
    shrunk: np.ndarray | None = None  # m x p bool
    has_val: np.ndarray | None = None  # m x p bool, own value that enters t2
    calib: np.ndarray | None = None  # p, factor on t2 for `calibrated`

    @property
    def nt(self) -> int:
        return self.Zt.shape[0]


def make_model(spec: mc.McSpec, tid, Zt, zse, den, tden, own, s2=None, b=None, fixed_ss=None) -> RefModel:
    """`den` (m x p) and `tden` (nt x p) are the denominators behind each input; `own` marks block groups with their own value."""
    tid = np.asarray(tid)
    nt = Zt.shape[0]
    M = sp.csr_matrix((np.ones(spec.m), (tid, np.arange(spec.m))), shape=(nt, spec.m))
    used = (M @ (spec.w < 1).astype(float)) > 0
    zse = np.where(used, np.nan_to_num(zse), 0.0)
    den = np.where(own, np.nan_to_num(den), 0.0)
    tden = np.nan_to_num(tden)
    with np.errstate(all="ignore"):
        a = np.where(tden[tid] > 0, den / tden[tid], 0.0)
    tot = M @ a
    a = a / np.maximum(tot[tid], 1.0)
    resid = zse * np.sqrt(np.clip(1.0 - tot, 0.0, 1.0))
    implied = np.sqrt(M @ (a * spec.se) ** 2)
    total = np.sqrt(implied**2 + resid**2)
    with np.errstate(all="ignore"):
        scale = np.where((total > 0) & (zse > 0), zse / total, 1.0)
    return RefModel(tid, M, Zt, zse, a, resid, implied, scale, np.clip(spec.mu, spec.lo, spec.hi), s2, b, fixed_ss, spec.w < 1, own)


def tract_draw(spec, rm: RefModel, x, r, variant: str) -> np.ndarray:
    """Tract values (nt x p) for one draw. `r` is an nt x p matrix of standard normals."""
    if variant == "fixed":
        return rm.Zt
    if variant == "independent":
        dz = rm.zse * r
    else:
        dz = rm.M @ (rm.a * (x - rm.mu_c)) + rm.resid * r
        if variant == "rescaled":
            dz = dz * rm.scale
    return np.clip(rm.Zt + dz, spec.lo, spec.hi)


def within_ss(rm: RefModel, x, z) -> np.ndarray:
    return rm.M @ np.where(rm.has_val, (x - z) ** 2, 0.0) + rm.fixed_ss


def _w(rm: RefModel, ss, factor=1.0) -> np.ndarray:
    t2 = (ss * factor / np.maximum(rm.b - 1, 1)[:, None])[rm.tid]
    with np.errstate(all="ignore"):
        w = np.where(t2 > 0, t2 / (t2 + rm.s2), 1.0)
    return np.where(rm.shrunk, w, 1.0)


def reweight(spec, rm: RefModel, x, z, factor=1.0) -> np.ndarray:
    """Shrinkage weights from the drawn values: w = t2 / (t2 + s2), t2 = sum (x - Z)^2 / (b - 1). The set of shrunk values is held fixed."""
    return _w(rm, within_ss(rm, x, z), factor)


def calibrate(spec, rm: RefModel, sss: list, mask=None) -> np.ndarray:
    """One factor per input on t2 such that the mean recomputed weight over the draws in `sss` equals the mean point-estimate weight."""
    mask = rm.shrunk if mask is None else mask
    cnt = np.maximum(mask.sum(0), 1)
    target = (spec.w * mask).sum(0) / cnt
    lo, hi = np.full(len(cnt), 0.01), np.full(len(cnt), 4.0)
    for _ in range(22):
        mid = np.sqrt(lo * hi)
        mean = sum((_w(rm, q, mid) * mask).sum(0) for q in sss) / (cnt * len(sss))
        hi, lo = np.where(mean > target, mid, hi), np.where(mean > target, lo, mid)
    return np.where(mask.any(0), np.sqrt(lo * hi), 1.0)


def weights_for(spec, rm, x, z, variant):
    if variant == "reweighted":
        return reweight(spec, rm, x, z)
    if variant == "calibrated":
        return reweight(spec, rm, x, z, rm.calib)
    return spec.w


def shrunk_inputs(spec, rm: RefModel, x, r, variant: str) -> np.ndarray:
    """Inputs after shrinkage (before the log) under one variant."""
    if variant == "fixed":
        return spec.w * x + (1.0 - spec.w) * spec.Z
    z = tract_draw(spec, rm, x, r, variant)[rm.tid]
    w = weights_for(spec, rm, x, z, variant)
    return w * x + (1.0 - w) * z


def all_variants(spec, rm: RefModel, x, r, names) -> dict:
    """Shrunk inputs for several variants of one draw, sharing the common steps."""
    out = {}
    dz = rm.M @ (rm.a * (x - rm.mu_c)) + rm.resid * r
    z = np.clip(rm.Zt + dz, spec.lo, spec.hi)[rm.tid]
    ss = within_ss(rm, x, z) if ("reweighted" in names or "calibrated" in names) else None
    for v in names:
        if v == "shared":
            out[v] = spec.w * x + (1.0 - spec.w) * z
        elif v in ("reweighted", "calibrated"):
            w = _w(rm, ss, rm.calib if v == "calibrated" else 1.0)
            out[v] = w * x + (1.0 - w) * z
        elif v == "rescaled":
            out[v] = spec.w * x + (1.0 - spec.w) * np.clip(rm.Zt + dz * rm.scale, spec.lo, spec.hi)[rm.tid]
        else:
            out[v] = shrunk_inputs(spec, rm, x, r, v)
    return out


def to_score(spec, y) -> np.ndarray:
    if spec.log_cols:
        y = y.copy()
        for c in spec.log_cols:
            y[:, c] = np.log(y[:, c])
    return y @ spec.weights + spec.offset


def ref_normals(rm: RefModel, kid) -> np.ndarray:
    return np.random.default_rng(kid).standard_normal(rm.Zt.shape)


# ------------------------------------------------------------------------------------------ building the model from ACS frames
_MED_PROXY = {"Med_hhld_inc": "all", "Med_home_val": "own", "Med_gross_rent": "rent", "Med_month_mort": "own"}


def _tenure(f: pd.DataFrame, which: str) -> pd.Series:
    tot, own = f["B25003_001E"], f["B25003_002E"]
    return {"all": tot, "own": own, "rent": tot - own}[which]


def median_counts(index: pd.Index, year: int = YEAR) -> pd.DataFrame:
    """Households or units behind each median, from the distribution tables cached by M2 (columns = CDI ids)."""
    from tractwise.adi import m2

    out = {}
    for m in m2.MEDS:
        z = np.load(m2.cache_path(m, year, m2.METHOD), allow_pickle=False)
        out[m.cdi] = pd.Series(z["n_total"], index=pd.Index(z["geoid"]))
    return pd.DataFrame(out).reindex(index)


def _frames(kind: str, year: int):
    """(values, moe, tract values, tract moe, denominators, tract denominators) for every block group, columns in spec order."""
    from tractwise.adi import m2
    from tractwise.adi import reconstruct as R
    from tractwise.adi.a1 import _cdi_frames
    from tractwise.cdi import build as C

    if kind == "cdi":
        bg, tr, _, _ = _cdi_frames(year)
        vals, moe, tv, tm = C.component_values(bg), C.component_moe(bg), C.component_values(tr), C.component_moe(tr)
        mc_ = median_counts(bg.index, year)
        den, tden = pd.DataFrame(index=bg.index), pd.DataFrame(index=tr.index)
        for c in C.components():
            if c.kind == "median":
                den[c.id] = mc_[c.id].fillna(_tenure(bg, _MED_PROXY[c.id]))
                tden[c.id] = den[c.id].groupby(bg.index.str[:11]).sum()
            else:
                den[c.id], tden[c.id] = C._sum(bg, c.den, "E"), C._sum(tr, c.den, "E")
        return vals, moe, tv, tm, den, tden
    fr = R.load_frames(year)
    mc_ = median_counts(fr.bg.index, year)
    cells = {m.key: m.published for m in m2.MEDS}
    vals = pd.DataFrame({k: fr.bg[c + "E"].astype(float) for k, c in cells.items()})
    moe = pd.DataFrame({k: fr.bg[c + "M"].astype(float).where(lambda s: s > 0) for k, c in cells.items()})
    tv = pd.DataFrame({k: fr.tract[c + "E"].astype(float) for k, c in cells.items()})
    tm = pd.DataFrame({k: fr.tract[c + "M"].astype(float).where(lambda s: s > 0) for k, c in cells.items()})
    den = pd.DataFrame({m.key: mc_[m.cdi].fillna(_tenure(fr.bg, _MED_PROXY[m.cdi])) for m in m2.MEDS})
    tden = den.groupby(fr.bg.index.str[:11]).sum()
    return vals, moe, tv, tm, den, tden


def build_model(kind: str, spec: mc.McSpec, year: int = YEAR, frames=None) -> RefModel:
    vals, moe, tv, tm, den, tden = frames if frames is not None else _frames(kind, year)
    idx = pd.Index(spec.index.astype(str))
    tid, ut = pd.factorize(idx.str[:11])
    cols = [c for c in spec.cols if c in vals.columns]
    pos = [spec.cols.index(c) for c in cols]

    def wide(arr, n, fill=0.0):
        out = np.full((n, len(spec.cols)), fill)
        out[:, pos] = arr
        return out

    g = pd.Series(vals.index.str[:11], index=vals.index)
    zall = tv[cols].reindex(g.to_numpy()).set_axis(vals.index)
    v = vals[cols]
    sq = ((v - zall) ** 2).fillna(0.0)
    unscored = ~vals.index.isin(idx)
    fixed = sq[unscored].groupby(g[unscored]).sum().reindex(ut).fillna(0.0)
    b = g.value_counts().reindex(ut).to_numpy(float)
    Zt = np.nan_to_num(wide(tv[cols].reindex(ut).to_numpy(float), len(ut)))
    own = wide(v.reindex(idx).notna().to_numpy(float), spec.m) > 0
    rm = make_model(spec, tid, Zt, wide((tm[cols].reindex(ut) / Z90).to_numpy(float), len(ut)), wide(den[cols].reindex(idx).to_numpy(float), spec.m),
                    wide(tden[cols].reindex(ut).to_numpy(float), len(ut)), own,
                    s2=np.nan_to_num(wide((moe[cols].reindex(idx).to_numpy(float) / Z90) ** 2, spec.m)), b=b, fixed_ss=wide(fixed.to_numpy(float), len(ut)))
    w0 = reweight(spec, rm, spec.mu, Zt[tid])
    err = np.abs(w0 - spec.w)[rm.shrunk].max() if rm.shrunk.any() else 0.0
    if err > 1e-6:
        raise RuntimeError(f"GATE FAILED: recomputed shrinkage weights differ from the pipeline by {err}")
    if np.abs(Zt[tid] - spec.Z)[rm.shrunk].max(initial=0.0) > 1e-6:
        raise RuntimeError("GATE FAILED: tract values differ from the spec")
    return rm


def subset(spec: mc.McSpec, rm: RefModel, rows: np.ndarray) -> tuple[mc.McSpec, RefModel]:
    """Spec and model restricted to `rows` (whole tracts)."""
    tid, ut = pd.factorize(rm.tid[rows])
    sub = replace(spec, index=spec.index[rows], mu=spec.mu[rows], se=spec.se[rows], w=spec.w[rows], Z=spec.Z[rows], zse=None, tract_idx=None,
                  source={k: np.asarray(v)[rows] for k, v in spec.source.items()}, cov_A=None if spec.cov_A is None else spec.cov_A[rows],
                  se_ind=None if spec.se_ind is None else spec.se_ind[rows], cov_sd=None if spec.cov_sd is None else spec.cov_sd[rows])
    M = sp.csr_matrix((np.ones(len(rows)), (tid, np.arange(len(rows)))), shape=(len(ut), len(rows)))
    return sub, RefModel(tid, M, rm.Zt[ut], rm.zse[ut], rm.a[rows], rm.resid[ut], rm.implied[ut], rm.scale[ut], rm.mu_c[rows], rm.s2[rows], rm.b[ut],
                         rm.fixed_ss[ut], rm.shrunk[rows], rm.has_val[rows], rm.calib)


# ------------------------------------------------------------------------------------------ validation against replicates
VAL_STATES = ("10", "19", "21", "28", "32", "41", "49")  # DE, IA, KY, MS, NV, OR, UT
N_VAL = 500


def _counts(table: str, cells: list[str], state: str, year: int) -> tuple[pd.Index, np.ndarray]:
    from tractwise.adi import rep
    from tractwise.adi.medians import REPS, read_bg_zip

    d = read_bg_zip(rep.bg_dir(year) / f"{table}_{state}.csv.zip")
    geo = pd.Index(sorted(d["GEOID"].unique()))
    out = np.zeros((len(geo), len(cells), 81))
    for k, c in enumerate(cells):
        s = d[d["ORDER"] == int(c.split("_")[1])].set_index("GEOID").reindex(geo)
        out[:, k, :] = s[["ESTIMATE", *REPS]].to_numpy(float)
    return geo, out


def _derive(kind: str, num: np.ndarray, den: np.ndarray) -> np.ndarray:
    """Same definitions as `cdi.build.component_values`."""
    with np.errstate(all="ignore"):
        if kind == "prop":
            return np.where(den != 0, num / den, 0.0)
        return np.where((num != 0) & (den != 0), 100 * num / den, np.nan)


def replicate_block(kind: str, state: str, year: int = YEAR) -> dict:
    """{input: (bg geoids, bg values n x 81, tract geoids, tract values nt x 81)}; column 0 is the estimate. Tract values come from summed counts."""
    from tractwise.adi import m2, rep
    from tractwise.cdi import build as C

    def agg(geo):
        tid, ut = pd.factorize(geo.str[:11])
        return ut, sp.csr_matrix((np.ones(len(geo)), (tid, np.arange(len(geo)))), shape=(len(ut), len(geo)))

    out = {}
    if kind == "cdi":
        comps = {c.id: c for c in C.components()}
        for t, ids in rep._stat_tables("cdi", year).items():
            if not rep.available(t, state, year):
                continue
            cells = sorted({c for i in ids for c in [*comps[i].num, *comps[i].den]})
            geo, arr = _counts(t, cells, state, year)
            ut, A = agg(geo)
            for i in ids:
                c = comps[i]
                num = arr[:, [cells.index(k) for k in c.num]].sum(1)
                den = arr[:, [cells.index(k) for k in c.den]].sum(1)
                out[i] = (geo, _derive(c.kind, num, den), ut, _derive(c.kind, A @ num, A @ den))
    for m in m2.MEDS:
        geo, arr = m2._state_arrays(m, state, year)
        b = m2.bins_for(m, year)
        lo, hi = b["lo"].to_numpy(), b["hi"].to_numpy()
        ut, A = agg(geo)
        tarr = (A @ arr.reshape(len(geo), -1)).reshape(len(ut), arr.shape[1], 81)
        f = lambda a: np.column_stack([m2.interp(a[:, :, r], lo, hi)[0] for r in range(81)])  # noqa: E731
        out[m.key if kind == "adi" else m.cdi] = (geo, f(arr), ut, f(tarr), arr[:, :, 0].sum(1))
    return out


def validate_state(kind: str, spec, rm: RefModel, state: str, year: int = YEAR, n: int = N_VAL, ref_sorted=None) -> tuple[list[dict], list[dict]]:
    """Per-input and score-level comparison of the reference-noise variants with tract values rebuilt from the replicates."""
    from tractwise.adi import a2, m2

    rows = np.nonzero(np.char.startswith(spec.index.astype("U12"), state))[0]
    s, r = subset(spec, rm, rows)
    geo = pd.Index(s.index.astype(str))
    tgeo = pd.Index(geo.str[:11]).unique()
    blk = replicate_block(kind, state, year)
    p = len(s.cols)
    dx = np.zeros((s.m, p, 80))
    dz = np.zeros((r.nt, p, 80))
    use = np.zeros((s.m, p), bool)
    meds = set(m2.IDS[kind])
    for c, (g, v, ut, tv, *extra) in blk.items():
        j = s.cols.index(c)
        i, k = g.get_indexer(geo), ut.get_indexer(tgeo)
        v, tv = v[i], tv[k]
        okx = (i >= 0) & r.has_val[:, j] & np.isfinite(v).all(1)
        okz = (k >= 0) & np.isfinite(tv).all(1)
        if c in meds:
            with np.errstate(all="ignore"):
                okx &= (extra[0][i] >= m2.MIN_TOTAL) & (np.abs(v[:, 0] - s.mu[:, j]) / s.mu[:, j] <= m2.MAX_REL_GAP)
                okz &= np.abs(tv[:, 0] - r.Zt[:, j]) / r.Zt[:, j] <= m2.MAX_REL_GAP
            # a tract is used only if every member with its own value is usable
            okz &= (r.M @ (r.has_val[:, j] & ~okx).astype(float)) == 0
        else:
            okx &= np.isclose(v[:, 0], s.mu[:, j], rtol=1e-6, atol=1e-9)
            okz &= np.isclose(tv[:, 0], r.Zt[:, j], rtol=1e-6, atol=1e-9)
        use[:, j] = okx & okz[r.tid]
        dx[use[:, j], j] = v[use[:, j], 1:] - v[use[:, j], :1]
        dz[okz, j] = tv[okz, 1:] - tv[okz, :1]
    ev = use & r.shrunk
    ev_t = (r.M @ ev.astype(float)) > 0

    def fin(y):
        y = y.copy()
        for c in s.log_cols:
            y[..., c] = np.log(y[..., c])
        return y

    y0 = s.w * s.mu + (1 - s.w) * s.Z
    f0 = fin(y0)
    sc0 = f0 @ s.weights + s.offset
    cnt = [j for j, c in enumerate(s.cols) if c in blk and c not in meds]
    groups = {"count inputs": cnt, "count inputs except income disparity": [j for j in cnt if j not in s.log_cols], "medians": [j for j, c in enumerate(s.cols) if c in meds]}
    groups = {k: v for k, v in groups.items() if v}

    def gscore(f, cols):
        return (f[:, cols] - f0[:, cols]) @ s.weights[cols]

    # replicate truth: standard successive-difference estimator, variance = 4/80 * sum of squared deviations
    rnames = ("fixed", "true", "formula", "reweighted", "calibrated")
    acc = {k: np.zeros((s.m, p)) for k in rnames}
    zacc = {k: np.zeros((r.nt, p)) for k in ("true", "formula")}
    zcross = np.zeros((r.nt, p))
    sacc = {(g, k): np.zeros((s.m, 80)) for g in groups for k in rnames}

    def rep_draw(q):
        return np.clip(s.mu + dx[:, :, q], s.lo, s.hi), np.clip(r.Zt + dz[:, :, q], s.lo, s.hi)

    rcal = calibrate(s, r, [within_ss(r, x, zt[r.tid]) for x, zt in map(rep_draw, range(0, 80, 4))], ev)
    for q in range(80):
        x, zt = rep_draw(q)
        zf = np.clip(r.Zt + r.M @ (r.a * (x - r.mu_c)), s.lo, s.hi)
        zacc["true"] += (zt - r.Zt) ** 2 * 0.05
        zacc["formula"] += (zf - r.Zt) ** 2 * 0.05
        zcross += (zt - r.Zt) * (zf - r.Zt) * 0.05
        z = zt[r.tid]
        for k in rnames:
            zk = {"fixed": s.Z, "formula": zf[r.tid]}.get(k, z)
            w = reweight(s, r, x, z) if k == "reweighted" else (reweight(s, r, x, z, rcal) if k == "calibrated" else s.w)
            f = fin(w * x + (1 - w) * zk)
            acc[k] += (f - f0) ** 2 * 0.05
            for g, cols in groups.items():
                sacc[(g, k)][:, q] = gscore(f, cols)

    # engine draws on the same cells
    s2 = replace(s, se=np.where(use, s.se, 0.0), se_ind=np.where(use, s.se_ind, 0.0))
    s2.cov_sd = np.where(use[:, s.cov_cols], s.cov_sd, 0.0).astype(np.float32)
    r2 = replace(r, resid=np.where(ev_t, r.resid, 0.0), zse=np.where(ev_t, r.zse, 0.0))
    rng = np.random.default_rng(REF_SEED + int(state))
    sss = []
    for _ in range(20):
        x = mc.draw_x(s2, rng, cov=True)
        sss.append(within_ss(r2, x, tract_draw(s2, r2, x, rng.standard_normal(r.Zt.shape), "shared")[r.tid]))
    r2.calib = calibrate(s2, r2, sss, ev)
    names = ["fixed", *VARIANTS, "reweighted"]
    S1 = {k: np.zeros((s.m, p)) for k in names}
    S2 = {k: np.zeros((s.m, p)) for k in names}
    Z1 = {k: np.zeros((r.nt, p)) for k in names}
    Z2 = {k: np.zeros((r.nt, p)) for k in names}
    msc = {(g, k): np.zeros((s.m, n)) for g in groups for k in names}
    for d in range(n):
        x = mc.draw_x(s2, rng, cov=True)
        rn = rng.standard_normal(r.Zt.shape)
        for k in names:
            zt = tract_draw(s2, r2, x, rn, k)
            Z1[k] += zt - r.Zt
            Z2[k] += (zt - r.Zt) ** 2
            z = zt[r.tid]
            w = weights_for(s2, r2, x, z, k)
            f = fin(w * x + (1 - w) * z)
            S1[k] += f - f0
            S2[k] += (f - f0) ** 2
            for g, cols in groups.items():
                msc[(g, k)][:, d] = gscore(f, cols)

    inp = []
    for j, c in enumerate(s.cols):
        if c not in blk:
            continue
        e, et = ev[:, j], ev_t[:, j]
        row = {"index": kind, "state": state, "input": c, "n": int(e.sum()), "n_tracts": int(et.sum()), "z_true": zacc["true"][et, j].sum(),
               "z_formula": zacc["formula"][et, j].sum(), "z_cross": zcross[et, j].sum(), "z_published": (r.zse[et, j] ** 2).sum()}
        V = {f"rep_{k}": v[e, j] for k, v in acc.items()}
        V.update({f"mc_{k}": np.maximum(S2[k][e, j] / n - (S1[k][e, j] / n) ** 2, 0) for k in names})
        V.update({f"zmc_{k}": np.maximum(Z2[k][et, j] / n - (Z1[k][et, j] / n) ** 2, 0) for k in names})
        for k, v in V.items():
            row[k], row["sd_" + k] = v.sum(), np.sqrt(v).sum()
        inp.append(row)
    sc = []
    from tractwise.adi import a3

    for g in groups:
        for src, D, ks in (("rep", sacc, list(acc)), ("mc", msc, names)):
            for k in ks:
                d = D[(g, k)]
                var = 0.05 * (d**2).sum(1) if src == "rep" else d.var(1)
                ps = sc0[:, None] + (2.0 * d if src == "rep" else d)  # pseudo-draws as in a2.replicate_direct
                pct = a2._ref_pct(ps.ravel(), ref_sorted, s.rank).reshape(ps.shape)
                row = {"index": kind, "state": state, "group": g, "source": src, "variant": k, "n": s.m, "var": float(var.sum()), "sd_sum": float(np.sqrt(var).sum())}
                for c in a3.PRIMARY[kind]:
                    pp = ((pct > c) if kind == "cdi" else (pct >= c)).mean(1)
                    row[f"amb{c}"] = int(((pp >= 0.2) & (pp <= 0.8)).sum())
                    row[f"em{c}"] = float(np.minimum(pp, 1 - pp).sum())
                sc.append(row)
    return inp, sc


def validate(kind: str, spec, rm, year: int = YEAR, states=VAL_STATES, n: int = N_VAL, log=print) -> None:
    a, b = ROOT / f"val_inputs_{kind}_acs{year}.csv", ROOT / f"val_score_{kind}_acs{year}.csv"
    if a.is_file() and b.is_file():
        return
    ROOT.mkdir(parents=True, exist_ok=True)
    ref = np.sort(mc.point_score(spec))
    I, S_ = [], []
    for st in states:
        i, s_ = validate_state(kind, spec, rm, st, year, n, ref)
        I += i
        S_ += s_
        log(f"[refnoise {kind}] validated state {st}")
    pd.DataFrame(I).to_csv(a, index=False)
    pd.DataFrame(S_).to_csv(b, index=False)


# ------------------------------------------------------------------------------------------ national runs
def store_path(kind: str, variant: str, year: int = YEAR) -> Path:
    return STORES / f"refnoise_{kind}_{variant}_acs{year}"


def ref_kids(n: int) -> list:
    return np.random.SeedSequence(REF_SEED).spawn(n)


def fit_calibration(spec, rm: RefModel, n_pilot: int = 20, n_jobs: int = 4) -> np.ndarray:
    kids = np.random.SeedSequence(REF_SEED + 1).spawn(n_pilot)

    def one(k):
        rng = np.random.default_rng(k)
        x = mc.draw_x(spec, rng, cov=True)
        return within_ss(rm, x, tract_draw(spec, rm, x, rng.standard_normal(rm.Zt.shape), "shared")[rm.tid])

    with ThreadPoolExecutor(n_jobs) as pool:
        return calibrate(spec, rm, list(pool.map(one, kids)))


def diagnostics(kind, spec, rm) -> pd.DataFrame:
    cov = rm.M @ rm.a
    rows = []
    for j, c in enumerate(spec.cols):
        e = (rm.M @ rm.shrunk[:, j].astype(float)) > 0
        if not e.any():
            continue
        tot = np.sqrt(rm.implied[e, j] ** 2 + rm.resid[e, j] ** 2)
        ok = rm.zse[e, j] > 0
        rows.append({"index": kind, "input": c, "tracts": int(e.sum()), "covered": float(cov[e, j].mean()), "no_tract_se": float(1 - ok.mean()),
                     "implied_over_published": float(np.median(tot[ok] / rm.zse[e, j][ok])), "calib": float(rm.calib[j]), "mean_w": float(spec.w[rm.shrunk[:, j], j].mean())})
    return pd.DataFrame(rows)


def run_draws(kind, spec, rm, plan: dict, year=YEAR, n_jobs=5, base_store=None, n_score=500, log=print, stores=None):
    """Write one store per variant in `plan` ({variant: n draws}) from shared block-group draws. Returns the score SD of the primary variant over the first draws."""
    nmax = max(plan.values())
    kids, rk = np.random.SeedSequence(SEED).spawn(nmax), ref_kids(nmax)
    stores = stores or {v: store_path(kind, v, year) for v in plan}
    mms = {}
    for v, n in plan.items():
        stores[v].mkdir(parents=True, exist_ok=True)
        (stores[v] / "meta.json").unlink(missing_ok=True)
        mms[v] = np.lib.format.open_memmap(stores[v] / "pct.npy", mode="w+", dtype=np.uint8, shape=(n, spec.m))
        np.save(stores[v] / "index.npy", spec.index.astype("U12"))
    sc0 = mc.point_score(spec)
    draw = mc.fast_drawer(spec)
    head = np.zeros((min(n_score, nmax), spec.m))

    def one(d):
        x = draw(np.random.default_rng(kids[d]))
        if base_store is not None and d < 5 and not (mc.percentile(to_score(spec, shrunk_inputs(spec, rm, x, None, "fixed")), spec.rank) == np.asarray(base_store[d])).all():
            raise RuntimeError(f"GATE FAILED: {kind} draw {d} differs from the stored headline draw")
        r = ref_normals(rm, rk[d])
        for v, y in all_variants(spec, rm, x, r, [v for v, n in plan.items() if d < n]).items():
            sc = to_score(spec, y)
            mms[v][d] = mc.percentile(sc, spec.rank)
            if v == PRIMARY_VARIANT and d < len(head):
                head[d] = sc - sc0

    t0 = time.time()
    with ThreadPoolExecutor(n_jobs) as pool:
        for i, _ in enumerate(pool.map(one, range(nmax)), 1):
            if i % 500 == 0:
                log(f"  [refnoise {kind}] {i}/{nmax} draws ({time.time() - t0:.0f}s)")
    for v, n in plan.items():
        mms[v].flush()
        meta = {"name": f"{kind}_{v}", "seed": SEED, "ref_seed": REF_SEED, "n_draws": n, "n_scored": spec.m, "cols": spec.cols, "rank": spec.rank, "cov": True,
                "ref_noise": v, "fingerprint": spec.fingerprint(), "meta": spec.meta, "seconds": round(time.time() - t0, 1), "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
        (stores[v] / "meta.json").write_text(json.dumps(meta, indent=1, default=str))
    return head.std(0, ddof=1)


def summary_path(kind, variant, year=YEAR) -> Path:
    return ROOT / f"summary_{kind}_{variant}_acs{year}.parquet"


def summarize(kind, variant, year=YEAR, force=False) -> pd.DataFrame:
    from tractwise.adi import a3

    f = summary_path(kind, variant, year)
    if f.is_file() and not force:
        return pd.read_parquet(f)
    s = mc.summarize(store_path(kind, variant, year), a3.CUTS[kind], strict=(kind == "cdi"), block=10000)
    s = s.join(pd.read_parquet(a3.ROOT / f"static_{kind}_cov.parquet"))
    s.to_parquet(f)
    return s


def curve(kind, variant=PRIMARY_VARIANT, year=YEAR) -> pd.DataFrame:
    from tractwise.adi import a3

    f = ROOT / f"curve_{kind}_{variant}_acs{year}.csv"
    if not f.is_file():
        mm, index, _ = mc.open_store(store_path(kind, variant, year))
        a3.curve_from_draws(mm, summarize(kind, variant, year)["pct_pt"].reindex(pd.Index(index)).to_numpy(), kind).to_csv(f, index=False)
    return pd.read_csv(f)


def available(year=YEAR) -> bool:
    return all(summary_path(k, v, year).is_file() for k in ("cdi", "adi") for v in VARIANTS)


def run_all(year: int = YEAR, n: int = N_HEAD, n_jobs: int = 6, log=print) -> None:
    import gc

    from tractwise.adi import a3, h4

    ROOT.mkdir(parents=True, exist_ok=True)
    stylized(year)
    plan = {v: n for v in VARIANTS}
    for kind in ("cdi", "adi"):
        spec, ref = a3.build_spec(f"{kind}_cov", year)
        a3.gate_zero_noise(spec, ref)
        mm, _, meta = mc.open_store(a3.store_path(f"{kind}_cov", year))
        if meta["fingerprint"] != spec.fingerprint():
            raise RuntimeError(f"GATE FAILED: {kind} spec does not match the stored run")
        rm = build_model(kind, spec, year)
        validate(kind, spec, rm, year, log=log)
        rm.calib = fit_calibration(spec, rm)
        diagnostics(kind, spec, rm).to_csv(ROOT / f"diag_{kind}_acs{year}.csv", index=False)
        if not all((store_path(kind, v, year) / "meta.json").is_file() for v in plan):
            need = sum(plan.values()) * spec.m / 1e9 + 3
            if a3._free_gb() < need:
                raise RuntimeError(f"GATE FAILED: need about {need:.1f} GB free")
            sd = run_draws(kind, spec, rm, plan, year, n_jobs, mm, log=log)
            pd.DataFrame({"score": mc.point_score(spec), "score_sd": sd, "n_draws": min(500, n)}, index=pd.Index(spec.index, name="GEOID")).to_parquet(ROOT / f"score_noise_{kind}_acs{year}.parquet")
        for v in plan:
            summarize(kind, v, year)
        curve(kind, year=year)
        log(f"[refnoise {kind}] summaries cached")
        if kind == "cdi":
            rk = ref_kids(h4.N_DRAWS)

            def base(d, x, v):
                y = shrunk_inputs(spec, rm, x, ref_normals(rm, rk[d]), v)
                for c in spec.log_cols:
                    y[:, c] = np.log(y[:, c])
                return y

            for nm, v in (("refnoise", PRIMARY_VARIANT), ("calibrated", "calibrated")):
                h4.run_refnoise(spec, lambda d, x, v=v: base(d, x, v), year, log=log, name=nm)
            del base
        del spec, rm
        gc.collect()


def stylized_check(cases=((3, 1.0), (3, 0.7), (2, 1.0), (4, 1.0)), nt: int = 10000, reps: int = 150, seed: int = REF_SEED) -> pd.DataFrame:
    """Stylized one-input simulation with a known truth. True values = tract mean + N(0, tau^2); SEs around 1; Z = mean of the b block groups.
    Returns the reduction in mean SD (against no shrinkage) when draws are centred on the truth and when they are centred on one noisy observation."""
    rng = np.random.default_rng(seed)
    rows = []
    for b, tau in cases:
        th = rng.normal(0, 2, (nt, 1)) + rng.normal(0, tau, (nt, b))
        S = np.exp(rng.normal(0, 0.3, (nt, b)))

        def t2z(x):
            z = x.mean(1, keepdims=True)
            return ((x - z) ** 2).sum(1, keepdims=True) / (b - 1), z

        def W(t2):
            return t2 / (t2 + S**2)

        def draw(c):
            return c + S * rng.normal(size=c.shape)

        x0 = draw(th)
        w0 = W(t2z(x0)[0])
        pil = [t2z(draw(x0))[0] for _ in range(20)]
        lo, hi = 0.05, 3.0
        for _ in range(30):
            f = (lo + hi) / 2
            lo, hi = (lo, f) if np.mean([W(f * t).mean() for t in pil]) > w0.mean() else (f, hi)

        def red(center, f=1.0):
            acc = {k: [0.0, 0.0] for k in ("off", "shared", "rew", "cal")}
            for _ in range(reps):
                x = draw(center)
                t2, z = t2z(x)
                for k, w in (("off", 1.0), ("shared", w0), ("rew", W(t2)), ("cal", W(f * t2))):
                    y = w * x + (1 - w) * z
                    acc[k][0] = acc[k][0] + y
                    acc[k][1] = acc[k][1] + y * y
            sd = {k: np.sqrt(np.maximum(q / reps - (a / reps) ** 2, 0)).mean() for k, (a, q) in acc.items()}
            return {k: 1 - sd[k] / sd["off"] for k in ("shared", "rew", "cal")}

        tr, ob = red(th), red(x0, f)
        rows.append({"b": b, "tau": tau, "mean_w": float(w0.mean()), "truth_shared": tr["shared"], "obs_shared": ob["shared"], "truth_rew": tr["rew"],
                     "obs_rew": ob["rew"], "obs_cal": ob["cal"]})
    return pd.DataFrame(rows)


def stylized(year: int = YEAR) -> pd.DataFrame:
    f = ROOT / "stylized_check.csv"
    if not f.is_file():
        ROOT.mkdir(parents=True, exist_ok=True)
        stylized_check().to_csv(f, index=False)
    return pd.read_csv(f)


CUT_CASES = {"base (b = 3, tau = 1)": {}, "tau = 0.5": {"tau": 0.5}, "tau = 2": {"tau": 2.0}, "tau varies across tracts": {"het": True},
             "heavy-tailed true values": {"heavy": True}, "unequal block-group sizes": {"uneq": True}, "b = 2": {"b": 2}, "b = 6": {"b": 6}}


def stylized_cutoff(b=3, tau=1.0, het=False, heavy=False, uneq=False, nt=20000, reps=200, seed=REF_SEED) -> dict:
    """As `stylized_check`, measured by the reduction in the number of ambiguous values at the 80th percentile of each version, under varied assumptions."""
    rng = np.random.default_rng(seed)
    T = tau * (np.exp(rng.normal(-0.25, 0.7, (nt, 1))) if het else np.ones((nt, 1)))
    e = rng.standard_t(3, (nt, b)) / np.sqrt(3) if heavy else rng.normal(size=(nt, b))
    th = rng.normal(0, 2, (nt, 1)) + T * e
    S = np.exp(rng.normal(0, 0.3, (nt, b)))
    a = rng.dirichlet(np.full(b, 3.0), nt) if uneq else np.full((nt, b), 1 / b)

    def t2z(x):
        z = (a * x).sum(1, keepdims=True)
        return ((x - z) ** 2).sum(1, keepdims=True) / (b - 1), z

    def W(t2):
        return t2 / (t2 + S**2)

    def draw(c):
        return c + S * rng.normal(size=c.shape)

    def versions(x, c, w0, f):
        t2, z = t2z(x)
        w = W(f * t2)
        return {"off": x, "fixed": w0 * x + (1 - w0) * (a * c).sum(1, keepdims=True), "shared": w0 * x + (1 - w0) * z, "rew": w * x + (1 - w) * z}

    x0 = draw(th)
    w0 = W(t2z(x0)[0])
    pil = [t2z(draw(x0))[0] for _ in range(20)]
    lo, hi = 0.05, 3.0
    for _ in range(30):
        f = (lo + hi) / 2
        lo, hi = (lo, f) if np.mean([W(f * t).mean() for t in pil]) > w0.mean() else (f, hi)

    def red(c, f):
        cut = {k: np.quantile(v, 0.8) for k, v in versions(draw(c), c, w0, f).items()}
        cnt = dict.fromkeys(cut, 0.0)
        for _ in range(reps):
            for k, v in versions(draw(c), c, w0, f).items():
                cnt[k] = cnt[k] + (v > cut[k])
        amb = {k: (((n / reps) >= 0.2) & ((n / reps) <= 0.8)).sum() for k, n in cnt.items()}
        return {k: 1 - amb[k] / amb["off"] for k in ("fixed", "shared", "rew")}

    tr, ob = red(th, 1.0), red(x0, f)
    return {"mean_w": float(w0.mean()), **{f"truth_{k}": v for k, v in tr.items()}, **{f"obs_{k}": v for k, v in ob.items()}}


def stylized_cutoffs() -> pd.DataFrame:
    f = ROOT / "stylized_cutoff.csv"
    if not f.is_file():
        ROOT.mkdir(parents=True, exist_ok=True)
        pd.DataFrame([{"case": k, **stylized_cutoff(**kw)} for k, kw in CUT_CASES.items()]).to_csv(f, index=False)
    return pd.read_csv(f)
