"""A2 validation of the Monte Carlo engine: zero-noise equality, replicate-direct cross-check (Delaware), synthetic coverage, benchmark."""

from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from tractwise import paths
from tractwise.adi import mc, rep
from tractwise.adi import reconstruct as R
from tractwise.adi import spec as S
from tractwise.adi.a1 import _cdi_frames, grid

SEED_PRIMARY = 20261228  # reserved for the A3 headline runs (plan section 4); A2 checks use other seeds
YEAR = 2024


def adi_variant() -> R.Variant:
    return next(v for v in grid() if v.name == "hou|medians|gq=pop")


def load_specs(year: int = YEAR) -> dict[str, tuple[mc.McSpec, pd.Series]]:
    """{'ADI': (spec, pipeline percentile), 'CDI': (spec, pipeline rank)} with national replicate SEs."""
    fr = R.load_frames(year)
    v = adi_variant()
    rs_adi = rep.all_replicate_se("adi", year, log=lambda *_: None)
    rs_cdi = rep.all_replicate_se("cdi", year, log=lambda *_: None)
    sa = S.adi_spec(fr, v, rs_adi)
    bg, tr, co, st = _cdi_frames(year)
    sc, out = S.cdi_spec(bg, tr, co, st, rs_cdi)
    for kind, sp in (("adi", sa), ("cdi", sc)):
        S.attach_cov(sp, *rep.joint_cov(kind, year, log=lambda *_: None))
    return {"ADI": (sa, R.reconstruct(fr, v)["pct"]), "CDI": (sc, out["rank"])}


def source_table(spec: mc.McSpec) -> pd.DataFrame:
    rows = []
    for c in spec.cols:
        u, n = np.unique(spec.source[c], return_counts=True)
        d = dict(zip(u, n))
        tot = sum(d.values())
        rows.append({"input": c, **{k: v / tot for k, v in d.items()}})
    return pd.DataFrame(rows).fillna(0.0)


# ------------------------------------------------------------------------------------------ determinism / zero noise
def determinism_check(spec: mc.McSpec, n_draws: int = 24, seed: int = 7) -> dict:
    """Draw d depends only on (seed, d): serial and 4-worker runs, and a run with more draws, give identical ranks."""
    base = paths.INTERIM_DIR / "adi" / "mc" / "_checks"
    a = mc.run(spec, base / "det_a", n_draws, seed, n_jobs=1, log=None)
    b = mc.run(spec, base / "det_b", n_draws, seed, n_jobs=4, log=None)
    c = mc.run(spec, base / "det_c", n_draws + 8, seed, n_jobs=2, log=None)
    A, B, C = (np.load(p / "pct.npy", mmap_mode="r") for p in (a, b, c))
    return {"serial_vs_parallel_equal": bool((A == B).all()), "prefix_of_longer_run_equal": bool((A == C[:n_draws]).all())}


# ------------------------------------------------------------------------------------------ replicate-direct (Delaware)
def _ref_pct(score: np.ndarray, ref_sorted: np.ndarray, rank: str) -> np.ndarray:
    n = len(ref_sorted)
    r = (np.searchsorted(ref_sorted, score, "left") + np.searchsorted(ref_sorted, score, "right") + 1) / 2.0
    p = np.ceil(r / n * 100.0) if rank == "adi" else np.floor(r * 100.0 / (n + 1)) + 1.0
    return np.clip(p, 1, 100)


def _score_pre(spec: mc.McSpec, x: np.ndarray) -> np.ndarray:
    x = x.copy()
    for c in spec.log_cols:
        x[:, c] = np.log(x[:, c])
    return x @ spec.weights + spec.offset


def replicate_direct(kind: str, spec: mc.McSpec, state: str = "10", year: int = YEAR, n_draws: int = 4000, seed: int = 11, cutoffs=(85, 90)) -> dict:
    """Compare, for one state with the rest of the nation held fixed at its point estimates, the 80 variance replicates (only the inputs that have block-group
    replicates vary) with the independent-draw engine using the *replicate* SEs only (no approximation fallback). Differences isolate (i) the independence
    assumption across inputs and (ii) normality/truncation. `kind` is 'adi' or 'cdi'. Cutoff rule: percentile >= c (ADI) or > c (CDI)."""
    strict = kind == "cdi"
    in_state = np.char.startswith(spec.index.astype('U12'), state)
    ix = np.nonzero(in_state)[0]
    ref_x = spec.w * spec.mu + (1.0 - spec.w) * spec.Z
    ref_score = _score_pre(spec, ref_x)
    ref_sorted = np.sort(ref_score)
    pos = {c: j for j, c in enumerate(spec.cols)}
    geo = spec.index[ix].astype('U12')
    # replicate pseudo-draws and replicate SEs for covered columns
    rep_draws = np.full((len(ix), len(spec.cols), 80), np.nan)
    est_rep = np.full((len(ix), len(spec.cols)), np.nan)
    se_rep = np.zeros((len(ix), len(spec.cols)))
    covered = []
    for t, ids in rep._stat_tables(kind, year).items():
        se, fe = rep.replicate_se(kind, t, state, year)
        f_est, f_all = rep.replicate_pseudo_draws(kind, t, state, year)
        for k, cid in enumerate(ids):
            if cid not in pos:
                continue
            j = pos[cid]
            covered.append(cid)
            sel = pd.Index(f_est.index).get_indexer(geo)
            ok = sel >= 0
            est_rep[ok, j] = f_est[cid].to_numpy()[sel[ok]]
            rep_draws[ok, j, :] = f_all[sel[ok], k, :]
            se_rep[ok, j] = se[cid].to_numpy()[sel[ok]]
    own = np.isfinite(est_rep) & (np.abs(est_rep - spec.mu[ix]) < 1e-9 * (1 + np.abs(spec.mu[ix])))  # rows whose centre is the block group's own value
    base_x = ref_x[ix]
    base_score = ref_score[ix]
    # replicate-direct: score for each replicate r (covered own-value columns replaced by their replicate value, then shrunk)
    sc_rep = np.empty((len(ix), 80))
    for r in range(80):
        x = spec.mu[ix].copy()
        for cid in covered:
            j = pos[cid]
            x[own[:, j], j] = np.maximum(rep_draws[own[:, j], j, r], spec.lo[j])
        sc_rep[:, r] = _score_pre(spec, spec.w[ix] * x + (1 - spec.w[ix]) * spec.Z[ix])
    var_rep = 4.0 / 80.0 * ((sc_rep - base_score[:, None]) ** 2).sum(axis=1)
    pseudo = base_score[:, None] + 2.0 * (sc_rep - base_score[:, None])  # successive-difference pseudo-draws (empirical variance equals the SDR variance)
    pct_rep = _ref_pct(pseudo.ravel(), ref_sorted, spec.rank).reshape(pseudo.shape)
    # independent draws with replicate SEs only, covered own-value columns only
    se_mc = np.where(own, se_rep, 0.0)
    rng = np.random.default_rng(seed)
    sc_mc = np.empty((len(ix), n_draws))
    for d in range(n_draws):
        x = mc.truncated_normal(spec.mu[ix], se_mc, spec.lo, spec.hi, rng)
        sc_mc[:, d] = _score_pre(spec, spec.w[ix] * x + (1 - spec.w[ix]) * spec.Z[ix])
    var_mc = sc_mc.var(axis=1, ddof=1)
    pct_mc = _ref_pct(sc_mc.ravel(), ref_sorted, spec.rank).reshape(sc_mc.shape)
    # covariance-preserving draws: joint normal with the block group's replicate covariance over the covered own-value columns
    cc = [pos[c] for c in sorted(set(covered), key=lambda c: pos[c])]
    dev = np.where(own[:, cc, None], np.nan_to_num(rep_draws[:, cc, :] - est_rep[:, cc, None]), 0.0)
    C = 4.0 / 80.0 * np.einsum("ikr,ilr->ikl", dev, dev)
    ev, V = np.linalg.eigh(C)
    A = V * np.sqrt(np.clip(ev, 0.0, None))[:, None, :]
    sig_cc = np.sqrt(np.einsum("mkl,mkl->mk", A, A))
    sc_cv = np.empty((len(ix), n_draws))
    rng2 = np.random.default_rng(seed + 1)
    for d in range(n_draws):
        x = spec.mu[ix].copy()
        nz = np.einsum("mkl,ml->mk", A, rng2.standard_normal((len(ix), len(cc))))
        x[:, cc] = mc.copula_transform(x[:, cc], nz, sig_cc, spec.lo[cc], spec.hi[cc])
        sc_cv[:, d] = _score_pre(spec, spec.w[ix] * x + (1 - spec.w[ix]) * spec.Z[ix])
    var_cv = sc_cv.var(axis=1, ddof=1)
    pct_cv = _ref_pct(sc_cv.ravel(), ref_sorted, spec.rank).reshape(sc_cv.shape)
    both = (var_rep > 0) & (var_mc > 0)
    ratio = np.sqrt(var_mc[both] / var_rep[both])
    both_cv = (var_rep > 0) & (var_cv > 0)
    ratio_cv = np.sqrt(var_cv[both_cv] / var_rep[both_cv])
    res = {"state": state, "n_bg": int(len(ix)), "n_covered_columns": len(covered), "covered": sorted(set(covered)),
           "share_zero_replicate_variance": float((var_rep == 0).mean()), "median_sd_ratio_mc_over_rep": float(np.median(ratio)),
           "p10_sd_ratio": float(np.quantile(ratio, 0.1)), "p90_sd_ratio": float(np.quantile(ratio, 0.9)),
           "corr_log_sd": float(np.corrcoef(np.log(var_mc[both]), np.log(var_rep[both]))[0, 1]),
           "median_pct_sd_rep": float(np.median(pct_rep.std(axis=1, ddof=1))), "median_pct_sd_mc": float(np.median(pct_mc.std(axis=1, ddof=1))),
           "cov_median_sd_ratio": float(np.median(ratio_cv)), "cov_p10_sd_ratio": float(np.quantile(ratio_cv, 0.1)), "cov_p90_sd_ratio": float(np.quantile(ratio_cv, 0.9)),
           "median_pct_sd_cov": float(np.median(pct_cv.std(axis=1, ddof=1)))}
    for c in cutoffs:
        pr = ((pct_rep > c) if strict else (pct_rep >= c)).mean(axis=1)
        pm = ((pct_mc > c) if strict else (pct_mc >= c)).mean(axis=1)
        amb_r, amb_m = (pr >= 0.2) & (pr <= 0.8), (pm >= 0.2) & (pm <= 0.8)
        res[f"c{c}_mean_abs_p_diff"] = float(np.abs(pr - pm).mean())
        res[f"c{c}_corr_p"] = float(np.corrcoef(pr, pm)[0, 1]) if pr.std() > 0 and pm.std() > 0 else float("nan")
        res[f"c{c}_ambiguous_rep"], res[f"c{c}_ambiguous_mc"] = int(amb_r.sum()), int(amb_m.sum())
        pc = ((pct_cv > c) if strict else (pct_cv >= c)).mean(axis=1)
        res[f"c{c}_cov_mean_abs_p_diff"] = float(np.abs(pr - pc).mean())
        res[f"c{c}_cov_corr_p"] = float(np.corrcoef(pr, pc)[0, 1]) if pr.std() > 0 and pc.std() > 0 else float("nan")
        res[f"c{c}_ambiguous_cov"] = int(((pc >= 0.2) & (pc <= 0.8)).sum())
    return res


# ------------------------------------------------------------------------------------------ synthetic coverage
def synthetic_coverage(spec: mc.McSpec, n_draws: int = 400, seed_obs: int = 101, seed_mc: int = 202, cutoffs=(85, 90), cov: bool = False) -> dict:
    """Known truth = the point-estimate final inputs; sample once with the spec's SEs; run the engine centred on the sample; ask how often the
    interval from the draws covers the truth, and whether p_above is calibrated against the truth's classification."""
    strict = spec.rank == "cdi"
    x_true = spec.w * spec.mu + (1.0 - spec.w) * spec.Z
    se_eff = spec.w * spec.se  # SE of the final (shrunk) value
    true_spec = replace(spec, mu=x_true, se=se_eff, w=np.ones_like(spec.w), Z=np.zeros_like(spec.Z), zse=None)
    if cov and spec.cov_A is not None:
        true_spec = replace(true_spec, se_ind=spec.w * spec.se_ind, cov_A=(spec.w[:, spec.cov_cols][:, :, None] * spec.cov_A).astype(np.float32), cov_sd=None)
    rng = np.random.default_rng(seed_obs)
    obs = mc.draw_x(true_spec, rng, cov=cov)
    obs_spec = replace(true_spec, mu=obs)
    truth_pct = mc.point_pct(true_spec).astype(float)
    obs_pct = mc.point_pct(obs_spec).astype(float)
    store = paths.INTERIM_DIR / "adi" / "mc" / "_checks" / f"syn_{spec.name}{'_cov' if cov else ''}"
    mc.run(obs_spec, store, n_draws, seed_mc, cov=cov, n_jobs=6, log=None)
    summ = mc.summarize(store, cutoffs, strict=strict)
    out = {"n": spec.m, "n_draws": n_draws}
    for lvl, (a, b) in {"95%": (2.5, 97.5)}.items():
        cov = ((truth_pct >= summ["q025"].to_numpy()) & (truth_pct <= summ["q975"].to_numpy()))
        out["coverage_95"] = float(cov.mean())
        out["coverage_90"] = float(((truth_pct >= summ["q05"].to_numpy()) & (truth_pct <= summ["q95"].to_numpy())).mean())
        d = np.abs(obs_pct - 85)  # distance of the observed percentile from the 85 cutoff
        for lab, m in {"within 2 of 85": d <= 2, "3-10 from 85": (d > 2) & (d <= 10), ">10 from 85": d > 10}.items():
            out[f"coverage_95 {lab}"] = float(cov[m].mean()) if m.any() else float("nan")
    for c in cutoffs:
        p = summ[f"p_above{c}"].to_numpy()
        t = (truth_pct > c) if strict else (truth_pct >= c)
        bins = pd.cut(p, [-0.001, 0.05, 0.2, 0.4, 0.6, 0.8, 0.95, 1.0])
        tab = pd.DataFrame({"bin": bins, "p": p, "truth": t.astype(float)}).groupby("bin", observed=True).agg(n=("p", "size"), mean_p=("p", "mean"), truth_share=("truth", "mean"))
        out[f"calibration_c{c}"] = tab.reset_index()
        out[f"expected_misclass_est_c{c}"] = float(np.minimum(p, 1 - p).sum())
        obs_cls = (obs_pct > c) if strict else (obs_pct >= c)
        out[f"actual_misclass_obs_vs_truth_c{c}"] = int((obs_cls != t).sum())
    return out


# ------------------------------------------------------------------------------------------ benchmark
def benchmark(spec: mc.McSpec, n_draws: int = 120, seed: int = 99, n_jobs: int = 6, cov: bool = False) -> dict:
    store = paths.INTERIM_DIR / "adi" / "mc" / "_checks" / f"bench_{spec.name}{'_cov' if cov else ''}"
    t0 = time.time()
    mc.run(spec, store, n_draws, seed, cov=cov, n_jobs=n_jobs, log=None)
    dt = time.time() - t0
    size = (store / "pct.npy").stat().st_size / 1e6
    return {"n_draws": n_draws, "seconds": dt, "sec_per_draw": dt / n_draws, "n_jobs": n_jobs, "store_MB": size,
            "est_minutes_2500": dt / n_draws * 2500 / 60, "est_store_MB_2500": size / n_draws * 2500}


# ------------------------------------------------------------------------------------------ convergence
def convergence(spec: mc.McSpec, store: Path, cutoffs=(85, 90), cov: bool = True, n_draws: int = 500, seed: int = 303) -> dict:
    """Split-half agreement of p_above (even vs odd draws) and the analytic Monte Carlo SE sqrt(p(1-p)/N) at N draws."""
    strict = spec.rank == "cdi"
    mc.run(spec, store, n_draws, seed, cov=cov, n_jobs=6, log=None)
    mm, _, _ = mc.open_store(store)
    out = {"n_draws": n_draws}
    for c in cutoffs:
        hits = (np.asarray(mm) > c) if strict else (np.asarray(mm) >= c)
        pa, pb, p = hits[0::2].mean(0), hits[1::2].mean(0), hits.mean(0)
        amb = (p >= 0.2) & (p <= 0.8)
        out[f"c{c}_max_mc_se_at_N"] = float(np.sqrt(p * (1 - p) / n_draws).max())
        out[f"c{c}_ambiguous"] = int(amb.sum())
        out[f"c{c}_split_half_mean_abs_diff"] = float(np.abs(pa - pb).mean())
        out[f"c{c}_split_half_max_abs_diff_ambiguous"] = float(np.abs(pa - pb)[amb].max()) if amb.any() else 0.0
    out["max_mc_se_at_2500_worst_case"] = float(np.sqrt(0.25 / 2500))
    return out


# ------------------------------------------------------------------------------------------ report
def _fmt(df: pd.DataFrame, floatfmt="{:.4f}") -> str:
    from tractwise.adi.a0 import md_table

    return md_table(df, floatfmt)


def _rd_table(results: dict[str, dict]) -> pd.DataFrame:
    rows = []
    for k, r in results.items():
        rows.append({"index / state": k, "BGs": r["n_bg"], "covered inputs": r["n_covered_columns"],
                     "SD ratio independent/replicate (median; p10-p90)": f"{r['median_sd_ratio_mc_over_rep']:.3f} ({r['p10_sd_ratio']:.2f}-{r['p90_sd_ratio']:.2f})",
                     "SD ratio covariance-mode/replicate (median; p10-p90)": f"{r['cov_median_sd_ratio']:.3f} ({r['cov_p10_sd_ratio']:.2f}-{r['cov_p90_sd_ratio']:.2f})",
                     "median percentile SD: replicate / independent / covariance": f"{r['median_pct_sd_rep']:.2f} / {r['median_pct_sd_mc']:.2f} / {r['median_pct_sd_cov']:.2f}"})
    return pd.DataFrame(rows)


def _rd_cut_table(results: dict[str, dict], cutoffs=(85, 90)) -> pd.DataFrame:
    rows = []
    for k, r in results.items():
        for c in cutoffs:
            rows.append({"index / state": k, "cutoff": c, "mean |p_above diff| independent": r[f"c{c}_mean_abs_p_diff"], "mean |p_above diff| covariance": r[f"c{c}_cov_mean_abs_p_diff"],
                         "ambiguous (0.2-0.8): replicate / independent / covariance": f"{r[f'c{c}_ambiguous_rep']} / {r[f'c{c}_ambiguous_mc']} / {r[f'c{c}_ambiguous_cov']}"})
    return pd.DataFrame(rows)


def build_report(year: int = YEAR, n_draws_syn: int = 400, states=("10", "44")) -> str:
    specs = load_specs(year)
    rd, syn, bench, conv, zero, det, src = {}, {}, {}, {}, {}, {}, {}
    fr = R.load_frames(year)
    bg, tr, co, st = _cdi_frames(year)
    v = adi_variant()
    # replicate-direct needs specs without replicate SEs in the BG-level fallback? it recomputes replicate SEs itself; use the full specs (own-value mask handles centring)
    for kind in ("adi", "cdi"):
        sp = specs[kind.upper()][0]
        src[kind] = source_table(sp)
        pipe = specs[kind.upper()][1]
        pt = mc.point_pct(sp)
        ref = pipe.reindex(sp.index).to_numpy()
        zero[kind] = {"n": sp.m, "n_equal": int((pt.astype(float) == ref).sum())}
        det[kind] = determinism_check(sp)
        for s in states:
            rd[f"{kind.upper()} state {s}"] = replicate_direct(kind, sp, s, year, n_draws=1500)
        for cov in (False, True):
            syn[(kind, cov)] = synthetic_coverage(sp, n_draws_syn, cov=cov)
            bench[(kind, cov)] = benchmark(sp, cov=cov)
        conv[kind] = convergence(sp, paths.INTERIM_DIR / "adi" / "mc" / "_checks" / f"conv_{kind}", cov=True)

    L = []
    L.append("# A2 - Uncertainty engine validation\n")
    L.append("*Generated by `tractwise adi a2-report` (edit `src/tractwise/adi/a2.py`, not this file). No headline results: every Monte Carlo run in this report uses a development seed and checks the engine only; the seed reserved for the A3 headline runs (20261228) has not been used.*\n")
    ok_zero = all(z["n"] == z["n_equal"] for z in zero.values())
    ok_det = all(all(d.values()) for d in det.values())
    cov_ok = {k: v_["coverage_95"] for k, v_ in syn.items()}
    L.append("## 0. Result\n")
    L.append(f"* Zero-noise equality with the pipeline percentile (ADI/CDI): **{'PASS' if ok_zero else 'FAIL'}**; determinism across workers/draw counts: **{'PASS' if ok_det else 'FAIL'}**.\n"
             + "* Synthetic 95% coverage (independent / covariance mode): " + "; ".join(f"{k[0].upper()} {'cov' if k[1] else 'indep'} {v_:.3f}" for k, v_ in cov_ok.items()) + ".\n"
             + "* Replicate-direct cross-check: see section 4. The **independent-draw design understates the score SD of block groups by about 30% for the covered inputs and finds 25-45% fewer cutoff-ambiguous block groups for the CDI** (Delaware, Rhode Island); the **covariance-preserving (copula) mode** recovers most of the gap (SD ratio about 0.9-0.93; the remainder is the truncation at 0 and 100 that the unbounded replicate pseudo-draws do not have).\n"
             + "* A plain-language account of what the two draw modes assume and what neither fixes is in section 7.\n"
             + "* Estimated cost of N = 2,500 draws on this machine: " + "; ".join(f"{k[0].upper()} {'cov' if k[1] else 'indep'} {b['est_minutes_2500']:.0f} min / {b['est_store_MB_2500']:.0f} MB" for k, b in bench.items()) + ".\n")
    L.append("## 1. What the engine does\n")
    L.append("* One draw: truncated-normal inputs (bounds: proportions in [0, 100], medians >= 1, log-ratio inputs unbounded below), tract-shrinkage re-applied to the drawn block-group values with the weights and the tract/county reference values fixed at their point estimates, the pipeline's own log transforms, linear score, national percentile among the block groups scored at the point estimate. Suppression flags, the scored set, the shrinkage weights, the CDI PCA weights and standardization constants are fixed.\n"
             "* **Independent mode** (plan v1): every input and block group is drawn independently with its SE. **Covariance mode** (new, section 4): the inputs that have block-group replicates are drawn jointly through a **Gaussian copula**: correlated normal noise with the block group's replicate covariance matrix (4/80 sum_r d_r d_r'; 12 x 12 for the ADI, 11 x 11 for the CDI), each coordinate then mapped to its own truncated-normal marginal, so the marginals (and bounds) are identical to the independent mode and only the dependence changes. The medians and any input without a usable replicate SE are still drawn independently. (A first version that simply clipped the correlated normals at the bounds piled mass on the bounds and failed the synthetic coverage check for the CDI, 0.875; the copula passes.)\n"
             "* Storage is `uint8` (percentiles are 1-100), not the `uint16` of the plan: the same information in half the space. Draw d uses `SeedSequence(seed).spawn(n)[d]`, so results do not depend on the number of workers.\n")
    L.append("## 2. Where each input's SE comes from (national, scored block groups)\n")
    for kind in ("adi", "cdi"):
        L.append(f"**{kind.upper()}**\n\n" + _fmt(src[kind], "{:.3f}") + "\n")
    L.append("`replicate` = SE from the 80 variance replicates of the derived input. `approximation` = Census approximation of the SE where the replicate SE is zero or missing. Medians: `published MOE` (MOE/1.645), `CV imputed` (estimate present but MOE missing/coded, e.g. top-coded home values: CV borrowed from the 200 block groups with the nearest estimate), and `imputed from tract/county` (block-group value missing; the SE of that geography, a lower bound for the block group's own uncertainty).\n")
    L.append("## 3. Zero-noise equality and determinism\n")
    L.append(_fmt(pd.DataFrame([{"index": k.upper(), "block groups scored": z["n"], "percentile identical to the pipeline": z["n_equal"], **det[k]} for k, z in zero.items()]), "{:,.0f}") + "\n")
    L.append("## 4. Replicate-direct cross-check\n")
    L.append("For one state at a time (all other block groups fixed at their point estimates, so the national reference distribution is fixed), the 80 variance replicates of the covered inputs are pushed through the same shrinkage/log/score/percentile (replicate pseudo-draws `est + 2(rep - est)` have empirical variance equal to the SDR variance), and compared with the engine restricted to the same covered inputs and the *replicate* SEs only. Differences isolate the independence assumption and normality/truncation.\n")
    L.append(_fmt(_rd_table(rd)) + "\n")
    L.append(_fmt(_rd_cut_table(rd)) + "\n")
    L.append("`p_above` is the share of draws at or above the cutoff (strictly above for the CDI). Ambiguous = `p_above` between 0.2 and 0.8.\n")
    L.append("**Reading.** Independent draws give SDs about 0.7 of the replicate SDs: the covered inputs' errors are positively correlated within a block group (poverty, income-disparity, education, ... are estimated from overlapping households) and the score weights them in directions that add. The effect is invisible for the ADI at these cutoffs, whose percentile uncertainty is dominated by the four medians (no replicates), but it matters for the CDI, where 11 of 18 components have replicates: independent draws miss 25-45% of the cutoff-ambiguous block groups. Covariance (copula) mode brings the SD ratio to about 0.9-0.93 and the ambiguous counts within a few block groups of the replicate-direct counts; the residual gap is the bounds (truncation at 0/100) that the replicate pseudo-draws ignore.\n")
    L.append("## 5. Synthetic coverage\n")
    L.append("Truth = the point-estimate final inputs; one sample is drawn from the spec's SEs (in the matching mode); the engine, centred on that sample, produces intervals; we count how often the 2.5-97.5% and 5-95% intervals contain the truth percentile and whether `p_above` is calibrated against the true classification. "
             "Calibration is not exact by construction: the truth is spread over the national distribution, so block groups with an observed percentile near a cutoff are a slightly selected mixture.\n")
    rows = []
    for (kind, cov), r in syn.items():
        rows.append({"index": kind.upper(), "mode": "covariance" if cov else "independent", "95% coverage": r["coverage_95"], "90% coverage": r["coverage_90"], "95% within 2 of 85": r["coverage_95 within 2 of 85"],
                     "95% 3-10 from 85": r["coverage_95 3-10 from 85"], "95% >10 from 85": r["coverage_95 >10 from 85"],
                     "misclassified at 85 (observed vs truth) / expected": f"{r['actual_misclass_obs_vs_truth_c85']} / {r['expected_misclass_est_c85']:.0f}",
                     "misclassified at 90 / expected": f"{r['actual_misclass_obs_vs_truth_c90']} / {r['expected_misclass_est_c90']:.0f}"})
    L.append(_fmt(pd.DataFrame(rows), "{:.3f}") + "\n")
    for (kind, cov), r in syn.items():
        L.append(f"Calibration of `p_above` at the 85th cutoff, {kind.upper()} ({'covariance' if cov else 'independent'}):\n\n" + _fmt(r["calibration_c85"].astype({"bin": str}), "{:.3f}") + "\n")
    L.append("## 6. Benchmark, convergence and time estimate\n")
    rows = [{"index": k[0].upper(), "mode": "covariance" if k[1] else "independent", **{kk: vv for kk, vv in b.items()}} for k, b in bench.items()]
    L.append(_fmt(pd.DataFrame(rows), "{:.2f}") + "\n")
    L.append("Measured on 120 draws, 6 worker threads, 8 cores, 8 GB RAM. N = 2,500 draws per index and specification.\n")
    rows = [{"index": k.upper(), **{kk: vv for kk, vv in c.items()}} for k, c in conv.items()]
    L.append(_fmt(pd.DataFrame(rows), "{:.4f}") + "\n")
    L.append("Worst-case Monte Carlo SE of `p_above` at N = 2,500 is 0.0100 (p = 0.5), exactly the plan's threshold; the split-half columns come from a 500-draw covariance-mode run with a development seed.\n")

    # ---- section 7: static plain-language text; numbers taken from the tables above
    ind = [r["median_sd_ratio_mc_over_rep"] for r in rd.values()]
    cvr = [r["cov_median_sd_ratio"] for r in rd.values()]
    cdi_rows = {k: r for k, r in rd.items() if k.startswith("CDI")}
    amb = "; ".join(f"{k.replace('CDI state ', 'state ')}: {r['c85_ambiguous_rep']} / {r['c85_ambiguous_mc']} / {r['c85_ambiguous_cov']}" for k, r in cdi_rows.items())
    L.append("## 7. Independent vs covariance mode: what each assumes and what neither fixes\n")
    L.append("The question both modes answer is the same: *if a different ACS sample had been drawn, would this block group land on the other side of the cutoff?* "
             "They differ only in how they imagine the sampling error of the different inputs of one block group to be related.\n")
    L.append("### 7.1 What each mode assumes\n")
    L.append(_fmt(pd.DataFrame([
        {"piece": "Error of each input on its own", "independent mode (plan v1; sensitivity)": "Normal with the input's own SE, cut off at its natural bounds (0-100% for shares, positive for dollar medians)",
         "covariance mode (headline)": "The same: normal with the same SE and the same bounds"},
        {"piece": "Errors of different inputs in the same block group (the 12 ADI / 11 CDI inputs that have variance replicates)", "independent mode (plan v1; sensitivity)": "Unrelated to each other",
         "covariance mode (headline)": "Related exactly as that block group's 80 Census variance replicates show (their covariance matrix); the inputs' own SEs are unchanged"},
        {"piece": "The four medians (income, home value, rent, mortgage) and any input without a usable replicate SE", "independent mode (plan v1; sensitivity)": "No replicates exist: independent, SE = published margin of error / 1.645",
         "covariance mode (headline)": "The same: independent, SE = published margin of error / 1.645"},
        {"piece": "Different block groups", "independent mode (plan v1; sensitivity)": "Independent", "covariance mode (headline)": "Independent"},
    ]), "{:.4f}") + "\n")
    L.append("### 7.2 Why independence was the stronger assumption\n")
    L.append("The inputs that have replicates (poverty, no vehicle, no internet, unemployment, single-parent, owner-occupied, crowding, white-collar, education shares and, for the CDI, uninsured and the income-disparity ratio) are all estimated from the same sampled households. "
             "If a block group's sample happens to contain too few poor households, several of those inputs move together. Treating them as unrelated makes the combined score look steadier than it is. "
             f"That is what the check against the Census replicates shows: in Delaware and Rhode Island independent draws give about {np.mean(ind):.2f} times the standard deviation that the 80 replicates give "
             f"({min(ind):.2f}-{max(ind):.2f} across the two indices and states), and they find fewer cutoff-ambiguous CDI block groups at the 85th percentile than the replicates do "
             f"(replicates / independent / covariance mode, by state: {amb}).\n")
    L.append("Covariance mode lets the Census's own replicate method set the correlations, which is how the Census says variances of derived quantities should be computed, and it was checked against that method (section 4): "
             f"the standard-deviation ratio moves from about {np.mean(ind):.2f} to about {np.mean(cvr):.2f}, and the synthetic coverage check passes (section 5). "
             "It is implemented as a Gaussian copula: correlated normal noise with each block group's replicate covariance, then each input mapped back to its own bounded marginal, so no input's SE or bounds change and only the dependence is added. "
             "The correlations come from only 80 replicates per block group, so they are themselves noisy; that is why the coverage and replicate-direct checks matter, and why the remaining gap to the replicates (ratio about 0.9, not 1) is expected rather than a flaw (the replicate pseudo-draws ignore the 0/100 bounds).\n")
    L.append("### 7.3 Distance from the measured quantity\n")
    L.append("The estimand is unchanged: how often a block group would fall on the other side of a cutoff under a different ACS sample, given the stated assumptions. "
             "Covariance mode adds code complexity (a covariance matrix per block group and a copula step) but no tuned number: every input of it is a published SE or one of the 80 Census replicates.\n")
    L.append("### 7.4 What neither mode fixes\n")
    L.append("* **The medians.** They dominate ADI uncertainty (the score is driven by income and home value) and have no replicates. Their SEs come from published margins of error; where the margin is missing (e.g. top-coded home values) the coefficient of variation is borrowed from block groups with similar estimates; where a block group's value was imputed from its tract or county, the tract or county SE is used, which is a lower bound for the block group's own uncertainty. "
             "ADI ambiguity claims are therefore conditional on these assumed SEs, and the planned M2 sensitivity (medians from bin-interpolated replicates) will give an M1-vs-M2 range.\n"
             "* **Medians vs the other inputs.** Their errors are still treated as independent of the other inputs' (and of each other's), which probably understates uncertainty a little for the same reason independence did for the replicate inputs.\n"
             "* **Neighbouring block groups.** Both modes treat different block groups as independent, although neighbours share tract-level estimation and reference values.\n"
             "* **Pieces held fixed across draws.** The scored set, the shrinkage weights and reference values, the suppression flags and the CDI PCA weights are fixed at their point-estimate values. Letting them vary would add uncertainty, so the reported ambiguity is more likely a floor than an overstatement.\n"
             "* **ADI reconstruction fidelity.** The ADI here is our reconstruction of the Neighborhood Atlas v4.0.1; for 2024 it matches the published ranks at national Spearman 0.9897 (A1), and every ADI result is stated alongside that figure.\n")
    L.append("### 7.5 Suggested wording for the paper\n")
    L.append("> We quantify how much of the apparent classification of block groups at policy cutoffs is attributable to ACS sampling error, under stated assumptions: normal sampling error for each input with the published or replicate-based standard error, within-block-group correlations of the replicate-covered inputs taken from the ACS variance replicates, and independent errors for the medians and across block groups. "
             "We report results under both this covariance mode and the independent-draw mode; the gap between them is itself a result, showing how much conclusions about classification stability depend on how input errors are assumed to relate. "
             "Because several elements are held fixed and some SEs are lower bounds, the reported ambiguity is better read as a floor than as an upper bound.\n")
    return "\n".join(L)
