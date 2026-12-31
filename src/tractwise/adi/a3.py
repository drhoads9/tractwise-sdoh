"""A3: headline national runs (ADI reconstruction and CDI, ACS 2020-2024), per-block-group summaries and the analyses of plan section 3.

Stage 1 (`run_all`, CLI `tractwise adi a3-run`): build the specs, check zero-noise equality, run the Monte Carlo stores (seed 20261228, draw d depends only on
(seed, d)), cache per-block-group summaries / static covariates / leave-one-input-out variances / RQ6 aggregates under data/interim/adi/a3 (gitignored).
Stage 2 (`build_report`, CLI `tractwise adi a3-report`): reports/A3_results.md from those caches. Reports contain aggregates only; per-block-group values
(including anything derived from the Atlas files) stay in the gitignored data/ tree.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp

from tractwise import paths
from tractwise.adi import a2, mc, rep
from tractwise.adi import reconstruct as R
from tractwise.adi import spec as S
from tractwise.adi.a1 import _cdi_frames, grid

YEAR = 2024
SEED = a2.SEED_PRIMARY  # 20261228
N_HEAD = 5000
N_LOO = 300
ROOT = paths.INTERIM_DIR / "adi" / "a3"
STORES = paths.INTERIM_DIR / "adi" / "mc"
CUTS = {"adi": (80, 85, 90, 95), "cdi": (70, 80, 85, 90)}
PRIMARY = {"adi": (85, 90), "cdi": (80,)}
MEDIANS = {"adi": ["MEDFI", "MEDHV", "MEDRNT", "MEDMORT"], "cdi": ["Med_hhld_inc", "Med_home_val", "Med_gross_rent", "Med_month_mort"]}
# fidelity of the primary (Atlas 2024) reconstruction, stated with every ADI result (A1; owner accepted 2026-12-28)
FIDELITY = "ADI = our reconstruction of Atlas v4.0.1 (2024): national Spearman 0.9897 (0.9894 held-out states), agreement with the published top sets 97.4% (>=85) / 97.8% (>=90), Jaccard 0.85 / 0.82; primary per the owner's acceptance"
# reference counts from the A2 development-seed 500-draw covariance-mode runs (same point estimates), used for the A3 consistency gate
A2_REF_AMBIGUOUS = {("adi", 85): 12980, ("adi", 90): 10622, ("cdi", 85): 14241, ("cdi", 90): 10945}


@dataclass(frozen=True)
class Run:
    name: str
    index: str  # adi | cdi | adiz
    mode: str  # cov | ind
    variant: str  # main | noshrink | z
    label: str

    @property
    def kind(self) -> str:  # 'adi' | 'cdi' (replicate/cutoff family)
        return "cdi" if self.index == "cdi" else "adi"


RUNS = {r.name: r for r in [
    Run("adi_cov", "adi", "cov", "main", "ADI reconstruction, covariance mode (headline)"),
    Run("cdi_cov", "cdi", "cov", "main", "CDI (CMS code), covariance mode (headline)"),
    Run("adi_ind", "adi", "ind", "main", "ADI reconstruction, independent draws (plan v1; sensitivity)"),
    Run("cdi_ind", "cdi", "ind", "main", "CDI (CMS code), independent draws (plan v1; sensitivity)"),
    Run("adi_cov_noshrink", "adi", "cov", "noshrink", "ADI reconstruction without tract shrinkage, covariance mode (H3)"),
    Run("cdi_cov_noshrink", "cdi", "cov", "noshrink", "CDI without tract shrinkage, covariance mode (H3)"),
    Run("adiz_cov", "adiz", "cov", "z", "ADI with standardized inputs (Singh coefficients on z-scores), covariance mode (RQ8/H5)"),
]}


def _quiet(*_a, **_k):
    return None


def store_path(name: str, year: int = YEAR) -> Path:
    return STORES / f"a3_{name}_acs{year}"


def git_head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=paths.ROOT, capture_output=True, text=True).stdout.strip()
    except Exception:  # pragma: no cover
        return "unknown"


# ------------------------------------------------------------------------------------------ specs
def build_spec(name: str, year: int = YEAR) -> tuple[mc.McSpec, pd.Series]:
    """(spec with covariance attached, pipeline percentile at the point estimate for the zero-noise gate)."""
    r = RUNS[name]
    if r.kind == "adi":
        fr = R.load_frames(year)
        rs = rep.all_replicate_se("adi", year, log=_quiet)
        v_main = a2.adi_variant()
        v = next(g for g in grid() if g.name == "hou|none|gq=pop") if r.variant == "noshrink" else v_main
        spec = S.adi_spec(fr, v, rs)
        S.attach_cov(spec, *rep.joint_cov("adi", year, log=_quiet))
        ref = R.reconstruct(fr, v)["pct"]
        if r.variant == "z":
            x = spec.w * spec.mu + (1.0 - spec.w) * spec.Z
            m, s = x.mean(0), x.std(0)
            s = np.where(s > 0, s, 1.0)
            zscore = ((x - m) / s) @ spec.weights
            ref = pd.Series(mc.percentile(zscore, "adi").astype(float), index=spec.index)
            spec = replace(spec, weights=spec.weights / s, offset=float(-(m / s) @ spec.weights))
            spec.meta = {**spec.meta, "standardized": True}
        return spec, ref
    bg, tr, co, st = _cdi_frames(year)
    rs = rep.all_replicate_se("cdi", year, log=_quiet)
    spec, out = S.cdi_spec(bg, tr, co, st, rs, do_shrink=(r.variant != "noshrink"))
    S.attach_cov(spec, *rep.joint_cov("cdi", year, log=_quiet))
    return spec, out["rank"]


def gate_zero_noise(spec: mc.McSpec, ref: pd.Series, tol: float = 0.0) -> dict:
    pt = mc.point_pct(spec).astype(float)
    r = ref.reindex(spec.index).to_numpy(float)
    n_eq = int((pt == r).sum())
    if n_eq < spec.m * (1.0 - tol):
        raise RuntimeError(f"GATE FAILED: zero-noise percentile differs from the pipeline for {spec.m - n_eq} of {spec.m} block groups ({spec.name})")
    return {"n": spec.m, "n_equal": n_eq}


def static_frame(spec: mc.McSpec) -> pd.DataFrame:
    """Point-estimate percentile, top variance contributor (and whether it has replicates), delta-method score SD and the dollar-median CVs."""
    xfin = spec.w * spec.mu + (1.0 - spec.w) * spec.Z
    scale = np.ones_like(xfin)
    for c in spec.log_cols:
        scale[:, c] = 1.0 / np.maximum(xfin[:, c], 1e-9)
    contrib = (spec.weights[None, :] * scale * spec.w * spec.se) ** 2
    top = contrib.argmax(1)
    no_rep = np.zeros(spec.m, bool)
    for j, c in enumerate(spec.cols):
        msk = top == j
        no_rep[msk] = np.asarray(spec.source[c])[msk] != "replicate"
    df = pd.DataFrame({"pct_pt": mc.point_pct(spec), "top_input": np.asarray(spec.cols, dtype=object)[top], "top_no_replicates": no_rep,
                       "score_sd_delta": np.sqrt(contrib.sum(1))}, index=pd.Index(spec.index, name="GEOID"))
    for c in MEDIANS["cdi" if "Med_hhld_inc" in spec.cols else "adi"]:
        j = spec.cols.index(c)
        df["cv_" + c] = spec.w[:, j] * spec.se[:, j] / np.maximum(xfin[:, j], 1e-9)
    return df


def covariance_variance_share(spec: mc.McSpec) -> dict[str, float]:
    """Share of the variance of the unstandardized score attributable to each input: cov(w_j x_j, score) / var(score), point estimates (A0 definition)."""
    x = spec.w * spec.mu + (1.0 - spec.w) * spec.Z
    for c in spec.log_cols:
        x[:, c] = np.log(x[:, c])
    parts = x * spec.weights[None, :]
    score = parts.sum(1)
    v = score.var()
    return {c: float(np.cov(parts[:, j], score)[0, 1] / v) for j, c in enumerate(spec.cols)}


# ------------------------------------------------------------------------------------------ runs
def _timings() -> dict:
    f = ROOT / "timings.json"
    return json.loads(f.read_text()) if f.is_file() else {}


def _save_timing(name: str, rec: dict) -> None:
    t = _timings()
    t[name] = rec
    (ROOT / "timings.json").write_text(json.dumps(t, indent=1))


def _free_gb(path: Path = paths.ROOT) -> float:
    return shutil.disk_usage(path).free / 1e9


def run_one(name: str, year: int = YEAR, n: int = N_HEAD, force: bool = False, log=print) -> dict:
    ROOT.mkdir(parents=True, exist_ok=True)
    store = store_path(name, year)
    r = RUNS[name]
    spec, ref = build_spec(name, year)
    gate = gate_zero_noise(spec, ref, tol=1e-4 if r.variant == 'z' else 0.0)  # z variant: reference computed by a separate floating-point path
    need = n * spec.m / 1e9 + 2.0
    if _free_gb() < need:
        raise RuntimeError(f"GATE FAILED: only {_free_gb():.1f} GB free, need about {need:.1f} GB for {name}")
    meta_f = store / "meta.json"
    if meta_f.is_file() and not force:
        m = json.loads(meta_f.read_text())
        if m.get("fingerprint") == spec.fingerprint() and m.get("n_draws") == n and m.get("seed") == SEED and m.get("cov") == (r.mode == "cov"):
            log(f"[{name}] already complete (fingerprint {m['fingerprint']}), skipped")
            st = static_frame(spec)
            st.to_parquet(ROOT / f"static_{name}.parquet")
            return {"name": name, "skipped": True}
    spec.meta = {**spec.meta, "a3_run": name, "label": r.label, "mode": r.mode, "git_head": git_head(), "zero_noise_gate": gate}
    log(f"[{name}] {r.label}: {spec.m:,} block groups, N={n}, seed={SEED}, mode={r.mode}, free disk {_free_gb():.0f} GB")
    t0 = time.time()
    mc.run(spec, store, n, SEED, cov=(r.mode == "cov"), n_jobs=6, log=log)
    dt = time.time() - t0
    st = static_frame(spec)
    st.to_parquet(ROOT / f"static_{name}.parquet")
    if r.mode == "cov" and r.variant == "main":
        (ROOT / f"varshare_{name}.json").write_text(json.dumps(covariance_variance_share(spec), indent=1))
    mm = json.loads(meta_f.read_text())
    rec = {"seconds": round(dt, 1), "minutes": round(dt / 60, 2), "n_draws": n, "n_scored": spec.m, "fingerprint": spec.fingerprint(), "seed": SEED, "mode": r.mode,
           "store_MB": round((store / "pct.npy").stat().st_size / 1e6, 1), "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "git_head": git_head(), "created": mm.get("created")}
    _save_timing(name, rec)
    log(f"[{name}] done in {dt / 60:.1f} min")
    return rec


def run_loo(index: str, year: int = YEAR, n: int = N_LOO, log=print) -> Path:
    """Leave-one-input-noise-out: variance of the percentile across the first n draws with all inputs noisy vs with input j held at its point estimate.
    Same seed as the headline run, so draws are common random numbers (identical noise for the inputs left active)."""
    name = f"{index}_cov"
    out = ROOT / f"loo_{index}.npz"
    if out.is_file():
        return out
    spec, ref = build_spec(name, year)
    base = np.asarray(mc.open_store(store_path(name, year))[0][:n], dtype=np.float32)
    var_all = base.var(0, ddof=1).astype(np.float32)
    del base
    var_minus = np.zeros((spec.m, len(spec.cols)), np.float32)
    tmp = STORES / f"_loo_tmp_{index}"
    for j, c in enumerate(spec.cols):
        t0 = time.time()
        mc.run(spec, tmp, n, SEED, cov=True, active=[k for k in spec.cols if k != c], n_jobs=6, log=None)
        var_minus[:, j] = np.asarray(mc.open_store(tmp)[0], dtype=np.float32).var(0, ddof=1)
        shutil.rmtree(tmp)
        log(f"  [{name}] leave out {c}: {time.time() - t0:.0f}s")
    np.savez(out, cols=np.array(spec.cols), var_all=var_all, var_minus=var_minus, index=spec.index.astype("U12"), n=n)
    return out


# ------------------------------------------------------------------------------------------ population
def pop65_cells() -> dict[str, str]:
    from tractwise.adi.inputs import _raw

    return dict(_raw()["pop65"])


def assert_pop65_labels(year: int = YEAR) -> None:
    v = json.loads((paths.RAW_DIR / "meta" / f"variables_{year}.json").read_text())["variables"]
    for c, e in pop65_cells().items():
        lab = v[c + "E"]["label"].replace(":", "")
        if e.replace(":", "") not in lab:
            raise RuntimeError(f"label assertion failed for {c}: expected {e!r}, got {lab!r}")


def load_pop65(year: int = YEAR, log=print) -> pd.Series:
    f = ROOT / f"pop65_acs{year}.parquet"
    if f.is_file():
        return pd.read_parquet(f)["pop65"]
    from tractwise.adi.medians import read_bg_zip

    assert_pop65_labels(year)
    rep.download(["B01001"], year, log=_quiet)
    orders = {int(c.split("_")[1]) for c in pop65_cells()}
    parts = []
    for s in rep.STATES:
        if not rep.available("B01001", s, year):
            log(f"  WARNING: B01001 state {s} unavailable; pop65 missing for that state")
            continue
        d = read_bg_zip(rep.bg_dir(year) / f"B01001_{s}.csv.zip")
        d = d[d["ORDER"].isin(orders)]
        parts.append(d.groupby("GEOID")["ESTIMATE"].sum())
    out = pd.concat(parts).rename("pop65")
    ROOT.mkdir(parents=True, exist_ok=True)
    out.to_frame().to_parquet(f)
    return out


def load_covariates(year: int = YEAR) -> pd.DataFrame:
    """Per block group (all): total population, population 65+, ownership share, county, state, parent-tract RUCA class. Not committed."""
    from tractwise.geo.ruca import load_ruca

    fr = R.load_frames(year)
    bg = fr.bg
    pop = bg["B01003_001E"].where(lambda s: s >= 0)
    own = (bg["B25003_002E"].where(lambda s: s >= 0) / bg["B25003_001E"].where(lambda s: s > 0))
    df = pd.DataFrame({"pop": pop, "own_share": own}, index=bg.index)
    df["pop65"] = load_pop65(year).reindex(df.index)
    df["state"] = df.index.str[:2]
    df["county"] = df.index.str[:5]
    ru = load_ruca().set_index("GEOID")["ruca_primary"]
    code = df.index.str[:11].map(ru)
    cls = pd.Series(np.select([code.isin([1, 2, 3]), code.isin([4, 5, 6]), code.isin([7, 8, 9]), code == 10], ["Metropolitan (1-3)", "Micropolitan (4-6)", "Small town (7-9)", "Rural (10)"], "not coded"), index=df.index)
    df["ruca"] = cls
    return df


# ------------------------------------------------------------------------------------------ summaries and RQ6 (caches)
def summarize_run(name: str, year: int = YEAR, force: bool = False) -> pd.DataFrame:
    f = ROOT / f"summary_{name}.parquet"
    if f.is_file() and not force:
        return pd.read_parquet(f)
    r = RUNS[name]
    summ = mc.summarize(store_path(name, year), CUTS[r.kind], strict=(r.kind == "cdi"), block=10000)
    st = pd.read_parquet(ROOT / f"static_{name}.parquet")
    summ = summ.join(st)
    summ.to_parquet(f)
    return summ


def rq6(year: int = YEAR, name: str = "adi_cov", cutoff: int = 85, chunk: int = 250) -> Path:
    """County/state/national share of population (total, 65+) living in block groups with ADI >= cutoff, per draw -> point value and 95% interval."""
    out = ROOT / f"rq6_{name}.npz"
    if out.is_file():
        return out
    mm, index, _ = mc.open_store(store_path(name, year))
    cov = load_covariates(year)
    pt = pd.read_parquet(ROOT / f"static_{name}.parquet")["pct_pt"].reindex(pd.Index(index)).to_numpy() >= cutoff
    res = {}
    for geo, key in (("county", cov["county"]), ("state", cov["state"])):
        codes = pd.Index(sorted(key.dropna().unique()))
        den = {v: cov[v].fillna(0).groupby(key).sum().reindex(codes).to_numpy() for v in ("pop", "pop65")}
        row = pd.Index(index).str[:5 if geo == "county" else 2]
        ci = codes.get_indexer(row)
        for v in ("pop", "pop65"):
            w = cov[v].fillna(0).reindex(pd.Index(index)).to_numpy()
            M = sp.csr_matrix((w, (ci, np.arange(len(index)))), shape=(len(codes), len(index)))
            share_pt = (M @ pt.astype(float)) / np.maximum(den[v], 1)
            draws = np.empty((mm.shape[0], len(codes)), np.float32)
            for d0 in range(0, mm.shape[0], chunk):
                flag = (np.asarray(mm[d0:d0 + chunk]) >= cutoff).astype(np.float32)
                draws[d0:d0 + chunk] = ((M @ flag.T).T / np.maximum(den[v], 1)).astype(np.float32)
            q = np.percentile(draws, [2.5, 97.5], axis=0)
            res[f"{geo}_{v}_codes"] = np.array(codes)
            res[f"{geo}_{v}_den"] = den[v]
            res[f"{geo}_{v}_point"] = share_pt
            res[f"{geo}_{v}_q025"], res[f"{geo}_{v}_q975"] = q[0], q[1]
            res[f"{geo}_{v}_mean"] = draws.mean(0)
            res[f"{geo}_{v}_p40"] = (draws >= 0.4).mean(0)  # illustrative threshold only
            res[f"{geo}_{v}_p20"] = (draws >= 0.2).mean(0)
    # national
    for v in ("pop", "pop65"):
        w = cov[v].fillna(0).reindex(pd.Index(index)).to_numpy()
        den = cov[v].fillna(0).sum()
        dn = np.empty(mm.shape[0])
        for d0 in range(0, mm.shape[0], chunk):
            dn[d0:d0 + chunk] = (np.asarray(mm[d0:d0 + chunk]) >= cutoff).astype(np.float32) @ w / den
        res[f"nation_{v}"] = np.array([(pt * w).sum() / den, *np.percentile(dn, [2.5, 97.5]), dn.mean()])
    np.savez(out, **res)
    return out


def run_all(year: int = YEAR, only: list[str] | None = None, n: int = N_HEAD, skip_loo: bool = False, log=print) -> dict:
    ROOT.mkdir(parents=True, exist_ok=True)
    t_all = time.time()
    recs = {}
    for name in only or list(RUNS):
        recs[name] = run_one(name, year, n, log=log)
        summarize_run(name, year)
        log(f"[{name}] summary cached")
        if name in ("adi_cov", "cdi_cov"):
            gate_consistency(year, log=log)
    if not skip_loo and (only is None or "adi_cov" in only):
        for idx in ("adi", "cdi"):
            run_loo(idx, year, log=log)
    if only is None or "adi_cov" in only:
        rq6(year)
    log(f"A3 stage 1 total wall-clock {(time.time() - t_all) / 60:.1f} min")
    return recs


def gate_consistency(year: int = YEAR, log=print) -> dict:
    """Headline ambiguity counts must agree (within 5%) with the A2 development-seed runs on the same point estimates; MC SE of p_above must be <= 0.01."""
    out = {}
    for name in ("adi_cov", "cdi_cov"):
        f = ROOT / f"summary_{name}.parquet"
        if not f.is_file():
            continue
        s = pd.read_parquet(f)
        kind = RUNS[name].kind
        for c in (85, 90):
            p = s[f"p_above{c}"].to_numpy()
            amb = int(((p >= 0.2) & (p <= 0.8)).sum())
            ref = A2_REF_AMBIGUOUS[(kind, c)]
            out[(name, c)] = (amb, ref, abs(amb - ref) / ref)
            if abs(amb - ref) / ref > 0.05:
                raise RuntimeError(f"GATE FAILED: {name} ambiguous at {c}: {amb} vs A2 reference {ref}")
        n = N_HEAD
        mcse = float(np.sqrt(s[[f"p_above{c}" for c in CUTS[kind]]].to_numpy() * (1 - s[[f"p_above{c}" for c in CUTS[kind]]].to_numpy()) / n).max())
        if mcse > 0.01:
            raise RuntimeError(f"GATE FAILED: MC SE {mcse}")
    log(f"consistency gate OK: {out}")
    return out


# ================================================================================================ metrics (plan section 3)
BINS = [(-1e-9, 0.0, "0"), (0.0, 0.05, "(0, 0.05]"), (0.05, 0.1, "(0.05, 0.1]"), (0.1, 0.2, "(0.1, 0.2]"), (0.2, 0.8, "(0.2, 0.8)"), (0.8, 0.9, "[0.8, 0.9)"),
        (0.9, 0.95, "[0.9, 0.95)"), (0.95, 1.0, "[0.95, 1)"), (1.0, 2.0, "1")]


def p_bins(p: np.ndarray) -> pd.Series:
    """Binned distribution of p_above (counts); bins: exactly 0, (0,.05], (.05,.1], (.1,.2], (.2,.8) [the 0.2-0.8 band interior], [.8,.9), [.9,.95), [.95,1), exactly 1."""
    p = np.asarray(p, float)
    c = {
        "0": (p == 0).sum(), "(0, 0.05]": ((p > 0) & (p <= 0.05)).sum(), "(0.05, 0.1]": ((p > 0.05) & (p <= 0.1)).sum(), "(0.1, 0.2)": ((p > 0.1) & (p < 0.2)).sum(),
        "[0.2, 0.8]": ((p >= 0.2) & (p <= 0.8)).sum(), "(0.8, 0.9)": ((p > 0.8) & (p < 0.9)).sum(), "[0.9, 0.95)": ((p >= 0.9) & (p < 0.95)).sum(),
        "[0.95, 1)": ((p >= 0.95) & (p < 1)).sum(), "1": (p == 1).sum()}
    return pd.Series({k: int(v) for k, v in c.items()})


def class_metrics(p, point_class, width=None, weight=None, n_draws: int = N_HEAD) -> dict:
    """Aggregates for one index/mode/cutoff. `p` = p_above (>= c for the ADI, > c for the CDI, decided when the summary was made); `point_class` = point-estimate
    classification (same rule). ambiguity band 0.2 <= p <= 0.8 (and 0.1-0.9); expected misclassification = sum min(p, 1-p) (symmetric, i.e. relative to the
    modal class) and the point-estimate-class version sum of p over block groups below the cutoff plus (1-p) over those at/above it; modal class = p > 0.5."""
    p = np.asarray(p, float)
    pc = np.asarray(point_class, bool)
    amb2, amb1 = (p >= 0.2) & (p <= 0.8), (p >= 0.1) & (p <= 0.9)
    em_sym, em_pt = np.minimum(p, 1 - p), np.where(pc, 1 - p, p)
    out = {"n": len(p), "flagged_point": int(pc.sum()), "ambiguous_0.2-0.8": int(amb2.sum()), "ambiguous_0.1-0.9": int(amb1.sum()), "exp_misclass_sym": float(em_sym.sum()),
           "exp_misclass_vs_point": float(em_pt.sum()), "modal_differs_from_point": int(((p > 0.5) != pc).sum()), "max_mc_se_p": float(np.sqrt(np.max(p * (1 - p)) / n_draws))}
    if width is not None:
        out["mean_width_95"] = float(np.mean(width))
    if weight is not None:
        w = np.asarray(weight, float)
        w = np.where(np.isfinite(w), w, 0.0)
        out.update({"pop_total": float(w.sum()), "pop_flagged_point": float((w * pc).sum()), "pop_ambiguous_0.2-0.8": float((w * amb2).sum()), "pop_ambiguous_0.1-0.9": float((w * amb1).sum()),
                    "pop_exp_misclass_sym": float((w * em_sym).sum()), "pop_exp_misclass_vs_point": float((w * em_pt).sum())})
    return out


def point_class(summ: pd.DataFrame, kind: str, c: int) -> np.ndarray:
    pt = summ["pct_pt"].to_numpy()
    return (pt > c) if kind == "cdi" else (pt >= c)


def metrics_table(summ: dict[str, pd.DataFrame], cov: pd.DataFrame, names: list[str], weight_col: str | None = None) -> pd.DataFrame:
    rows = []
    for nm in names:
        r, s = RUNS[nm], summ[nm]
        w = cov[weight_col].reindex(s.index).to_numpy() if weight_col else None
        for c in CUTS[r.kind]:
            m = class_metrics(s[f"p_above{c}"], point_class(s, r.kind, c), width=(s["q975"] - s["q025"]).to_numpy(), weight=w)
            rows.append({"run": nm, "cutoff": ("%s%d" % (">" if r.kind == "cdi" else ">=", c)), **m})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------ breakdowns
def decile_labels(x: pd.Series) -> pd.Series:
    return pd.qcut(x.rank(method="first"), 10, labels=[f"D{i}" for i in range(1, 11)])


def breakdown(summ: pd.DataFrame, cov: pd.DataFrame, kind: str, c: int, by: pd.Series, min_n: int = 1) -> pd.DataFrame:
    p = summ[f"p_above{c}"]
    pc = pd.Series(point_class(summ, kind, c), index=summ.index)
    amb = ((p >= 0.2) & (p <= 0.8)).astype(float)
    df = pd.DataFrame({"g": by.reindex(summ.index), "amb": amb, "em": np.minimum(p, 1 - p), "width": summ["q975"] - summ["q025"], "flag": pc.astype(float),
                       "pop": cov["pop"].reindex(summ.index).fillna(0), "pop65": cov["pop65"].reindex(summ.index).fillna(0)})
    df["amb_pop"] = df["amb"] * df["pop"]
    df["amb_pop65"] = df["amb"] * df["pop65"]
    g = df.groupby("g", observed=True)
    out = pd.DataFrame({"block groups": g.size(), "flagged at point estimate (%)": 100 * g["flag"].mean(), "ambiguous 0.2-0.8 (%)": 100 * g["amb"].mean(),
                        "expected misclass per 100 BGs": 100 * g["em"].mean(), "mean 95% width (pct points)": g["width"].mean(),
                        "ambiguous, pop-weighted (%)": 100 * g["amb_pop"].sum() / g["pop"].sum().replace(0, np.nan),
                        "ambiguous, 65+-weighted (%)": 100 * g["amb_pop65"].sum() / g["pop65"].sum().replace(0, np.nan)})
    out.index.name = by.name or "group"
    return out[out["block groups"] >= min_n]


def breakdowns(summ: pd.DataFrame, cov: pd.DataFrame, kind: str, c: int) -> dict[str, pd.DataFrame]:
    cv = cov.reindex(summ.index)
    return {"state": breakdown(summ, cov, kind, c, cv["state"]),
            "RUCA class of the parent tract": breakdown(summ, cov, kind, c, cv["ruca"]),
            "homeownership decile (D1 = lowest owner-occupied share)": breakdown(summ, cov, kind, c, decile_labels(cv["own_share"].dropna())),
            "block-group population decile (D1 = smallest)": breakdown(summ, cov, kind, c, decile_labels(cv["pop"].dropna())),
            "top variance-contributing input has no block-group replicates": breakdown(summ, cov, kind, c, summ["top_no_replicates"].map({True: "yes (median or approximation)", False: "no (replicates)"}))}


# ------------------------------------------------------------------------------------------ variance decomposition
def loo_shares(index: str, summ: pd.DataFrame, c: int) -> pd.DataFrame:
    z = np.load(ROOT / f"loo_{index}.npz", allow_pickle=False)
    cols = [str(x) for x in z["cols"]]
    idx = pd.Index(z["index"])
    va, vm = z["var_all"].astype(float), z["var_minus"].astype(float)
    p = summ[f"p_above{c}"].reindex(idx).to_numpy()
    amb = (p >= 0.2) & (p <= 0.8)
    rows = []
    for j, col in enumerate(cols):
        red_all = (va - vm[:, j]).sum() / va.sum()
        red_amb = (va[amb] - vm[amb, j]).sum() / va[amb].sum()
        rows.append({"input": col, "reduction, all BGs": red_all, "reduction, ambiguous BGs": red_amb})
    df = pd.DataFrame(rows).set_index("input")
    df["normalized share, all"] = df["reduction, all BGs"] / df["reduction, all BGs"].sum()
    df["normalized share, ambiguous"] = df["reduction, ambiguous BGs"] / df["reduction, ambiguous BGs"].sum()
    df["n_loo_draws"] = int(z["n"])
    return df


# ------------------------------------------------------------------------------------------ RQ8 overlap
def _flag(s: pd.DataFrame, kind: str, c: int) -> pd.Series:
    return pd.Series(point_class(s, kind, c), index=s.index)


def _amb(s: pd.DataFrame, c: int) -> pd.Series:
    p = s[f"p_above{c}"]
    return (p >= 0.2) & (p <= 0.8)


def _overlap(a: pd.Series, b: pd.Series) -> dict:
    ix = a.index.intersection(b.index)
    a, b = a.reindex(ix).astype(bool), b.reindex(ix).astype(bool)
    both, either = int((a & b).sum()), int((a | b).sum())
    return {"|A|": int(a.sum()), "|B|": int(b.sum()), "A and B": both, "Jaccard": both / either if either else np.nan, "agreement (%)": 100 * float((a == b).mean()),
            "P(B | A) (%)": 100 * both / max(int(a.sum()), 1), "block groups compared": len(ix)}


def overlap_table(summ: dict[str, pd.DataFrame]) -> pd.DataFrame:
    A, C, Z = summ["adi_cov"], summ["cdi_cov"], summ["adiz_cov"]
    sets = {"flagged": {"ADI >= 85": _flag(A, "adi", 85), "z-ADI >= 85": _flag(Z, "adi", 85), "CDI > 80": _flag(C, "cdi", 80), "CDI > 85": _flag(C, "cdi", 85)},
            "ambiguous (0.2-0.8)": {"ADI @85": _amb(A, 85), "z-ADI @85": _amb(Z, 85), "CDI @80": _amb(C, 80), "CDI @85": _amb(C, 85)}}
    pairs = {"flagged": [("ADI >= 85", "CDI > 85"), ("ADI >= 85", "CDI > 80"), ("z-ADI >= 85", "CDI > 85"), ("z-ADI >= 85", "CDI > 80"), ("ADI >= 85", "z-ADI >= 85")],
             "ambiguous (0.2-0.8)": [("ADI @85", "CDI @85"), ("ADI @85", "CDI @80")]}  # the z-ADI noise run is not used for instability (Amendment 6)
    rows = []
    for kind, pl in pairs.items():
        for a, b in pl:
            rows.append({"set": kind, "A": a, "B": b, **_overlap(sets[kind][a], sets[kind][b])})
    return pd.DataFrame(rows)


def rank_correlations(summ: dict[str, pd.DataFrame]) -> dict:
    from scipy.stats import spearmanr

    A, C, Z = summ["adi_cov"]["pct_pt"], summ["cdi_cov"]["pct_pt"], summ["adiz_cov"]["pct_pt"]
    ix = A.index.intersection(C.index)
    return {"adi_cdi": float(spearmanr(A.reindex(ix), C.reindex(ix))[0]), "zadi_cdi": float(spearmanr(Z.reindex(ix), C.reindex(ix))[0]), "adi_zadi": float(spearmanr(A.reindex(ix), Z.reindex(ix))[0]), "n": len(ix)}


# ------------------------------------------------------------------------------------------ cutoff sensitivity (added after the A3 review, Amendment 4)
CURVE_CUTS = tuple(range(10, 96))
CURVE_TABLE_CUTS = (50, 60, 70, 75, 80, 85, 90, 95)
FIG_DIR = "A3_figures"


def cutoff_metrics(p, pc) -> dict:
    """Absolute and flagged-set-relative ambiguity at one cutoff. `flagged_unstable` = share of the block groups flagged at the point estimate whose
    p_above is <= 0.8 (the upper edge of the ambiguity band, so it includes any below 0.2); `flagged_exp_drop` = mean of 1 - p over the flagged set,
    the expected share of flagged block groups that fall below the cutoff in a draw (no band involved)."""
    p, pc = np.asarray(p, float), np.asarray(pc, bool)
    pf = p[pc]
    return {"flagged": int(pc.sum()), "ambiguous": int(((p >= 0.2) & (p <= 0.8)).sum()), "exp_misclass": float(np.minimum(p, 1 - p).sum()),
            "flagged_unstable": float((pf <= 0.8).mean()) if len(pf) else float("nan"), "flagged_exp_drop": float((1 - pf).mean()) if len(pf) else float("nan")}


def curve_from_draws(draws, pt, kind: str, cuts=CURVE_CUTS, block: int = 5000) -> pd.DataFrame:
    """cutoff_metrics at every cutoff in `cuts` from a (draws x block groups) percentile matrix; same >= (ADI) / > (CDI) rule as `mc.summarize`."""
    n, m = draws.shape
    ge = np.empty((m, 102), np.int32)  # ge[:, k] = draws with percentile >= k
    for i in range(0, m, block):
        x = np.asarray(draws[:, i:i + block]).astype(np.int64)
        b = x.shape[1]
        h = np.bincount((x + 102 * np.arange(b)[None, :]).ravel(), minlength=102 * b).reshape(b, 102)
        ge[i:i + b] = np.cumsum(h[:, ::-1], axis=1)[:, ::-1]
    pt = np.asarray(pt)
    rows = []
    for c in cuts:
        k = c + 1 if kind == "cdi" else c
        rows.append({"cutoff": c, **cutoff_metrics(ge[:, k] / n, pt >= k)})
    return pd.DataFrame(rows)


def cutoff_curve(name: str, summ: pd.DataFrame, year: int = YEAR) -> pd.DataFrame:
    """Aggregates only (one row per cutoff), cached from the stored draws; no new draws."""
    f = ROOT / f"cutoff_curve_{name}_acs{year}.csv"
    if f.is_file():
        return pd.read_csv(f)
    mm, index, _ = mc.open_store(store_path(name, year))
    out = curve_from_draws(mm, summ["pct_pt"].reindex(pd.Index(index)).to_numpy(), RUNS[name].kind)
    out.to_csv(f, index=False)
    return out


def cutoff_figure(curves: dict[str, pd.DataFrame], out: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    style = {"cdi": ("CDI (CMS code), flagged if > cutoff", "#1f5fa8", "-"), "adi": ("ADI (reconstruction, Spearman 0.9897), flagged if >= cutoff", "#c0562a", "--")}
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.6), sharex=True)
    panels = [("ambiguous", "exp_misclass", 1e-3, "Absolute: block groups (thousands)", "Ambiguous (0.2-0.8)", "Expected misclassifications"),
              ("flagged_unstable", None, 100, "Flagged block groups with p_above <= 0.8 (%)", None, None),
              ("flagged_exp_drop", None, 100, "Expected share of flagged set below cutoff (%)", None, None)]
    for ax, (a, b, sc, title, la, lb) in zip(axes, panels):
        ax.axvspan(70, 95, color="0.92", zorder=0)
        for kind in ("cdi", "adi"):
            d = curves[kind].set_index("cutoff")
            lab, col, ls = style[kind]
            ax.plot(d.index, d[a] * sc, color=col, ls=ls, lw=2, label=lab)
            ax.plot(list(PRIMARY[kind]), d.loc[list(PRIMARY[kind]), a] * sc, "o", color=col, ms=7, mec="white")
            if b:
                ax.plot(d.index, d[b] * sc, color=col, ls=":", lw=1.6)
        if b:
            ax.plot([], [], color="0.3", lw=2, label=la)
            ax.plot([], [], color="0.3", ls=":", lw=1.6, label=lb)
            h, t = ax.get_legend_handles_labels()
            ax.legend(h[2:], t[2:], frameon=False, fontsize=9, loc="lower center")
        ax.set_title(title, fontsize=11)
        ax.set_ylim(bottom=0)
        ax.set_xlim(10, 96)
        ax.set_xlabel("Cutoff (national percentile)")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="0.9", lw=0.8)
    h, t = axes[1].get_legend_handles_labels()
    fig.legend(h, t, loc="upper center", ncol=2, frameon=False, fontsize=10)
    fig.text(0.5, 0.01, "Dots mark the primary cutoffs; shading marks cutoffs 70-95. ADI >= c flags about one percentile more than CDI > c. Covariance mode, 5,000 draws, ACS 2020-2024.", ha="center", fontsize=9, color="0.35")
    fig.tight_layout(rect=(0, 0.04, 1, 0.93))
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def ownership_gradient(summ: pd.DataFrame, cov: pd.DataFrame, kind: str, c: int, window: int = 5) -> pd.DataFrame:
    """By homeownership decile: ambiguity rate, share of block groups within +-window of the cutoff, ambiguity rate among those, flagged rate, mean width."""
    dec = decile_labels(cov["own_share"].reindex(summ.index).dropna())
    s = summ.loc[dec.index]
    amb = _amb(s, c).astype(float)
    near = ((s["pct_pt"] >= c - window) & (s["pct_pt"] <= c + window)).astype(float)
    d = pd.DataFrame({"rate": amb, "near": near, "flag": point_class(s, kind, c).astype(float), "width": s["q975"] - s["q025"], "rate_near": amb.where(near == 1)})
    return d.groupby(dec, observed=True).mean()


def _lo_hi(t: pd.DataFrame, col: str) -> tuple[float, float, float]:
    lo, hi = float(t[col].iloc[:3].mean()), float(t[col].iloc[-3:].mean())
    return lo, hi, (lo / hi if hi > 0 else np.inf)


# ------------------------------------------------------------------------------------------ score-scale noise (exploratory, added after the A3 review, Amendment 5)
N_SCORE = 500
N_SCORE_CHECK = 5


def run_score_noise(name: str, year: int = YEAR, n: int = N_SCORE, n_jobs: int = 3, log=print) -> Path:
    """Per-block-group point score and SD of the drawn score over the first n draws of the headline seed. The first draws are ranked and must equal the stored headline draws."""
    out = ROOT / f"score_noise_{name}_acs{year}.parquet"
    if out.is_file():
        return out
    spec, ref = build_spec(name, year)
    gate_zero_noise(spec, ref)
    mm, index, meta = mc.open_store(store_path(name, year))
    if meta["fingerprint"] != spec.fingerprint() or not (np.asarray(index) == spec.index.astype("U12")).all():
        raise RuntimeError(f"GATE FAILED: {name} spec does not match the stored headline run")

    def check(d, sc):
        if d < N_SCORE_CHECK and not (mc.percentile(sc, spec.rank) == np.asarray(mm[d])).all():
            raise RuntimeError(f"GATE FAILED: {name} draw {d} of the score path differs from the stored headline draw")

    t0 = time.time()
    sd = mc.score_sd(spec, n, SEED, cov=(RUNS[name].mode == "cov"), n_jobs=n_jobs, check=check)
    pd.DataFrame({"score": mc.point_score(spec), "score_sd": sd, "n_draws": n}, index=pd.Index(spec.index, name="GEOID")).to_parquet(out)
    log(f"[{name}] score noise over {n} draws in {(time.time() - t0) / 60:.1f} min; first {N_SCORE_CHECK} draws identical to the headline store")
    return out


def score_spacing(score, lo: float, hi: float) -> float:
    """Score distance per percentile point between percentiles lo and hi (0-100) of `score`. Edges are held inside 1-99 so that extreme scores do not set the spacing."""
    lo, hi = max(lo, 1.0), min(hi, 99.0)
    a, b = np.quantile(np.asarray(score, float), [lo / 100, hi / 100])
    return float((b - a) / (hi - lo))


def _noise_row(d: pd.DataFrame, score, lo: int, hi: int) -> dict:
    """Statistics for block groups whose integer point percentile is in lo..hi (which covers the score range from percentile lo-1 to hi)."""
    w = d[(d["pct_pt"] >= lo) & (d["pct_pt"] <= hi)]
    gap = score_spacing(score, lo - 1, hi)
    return {"noise_median": float(w["noise"].median()), "noise_mean": float(w["noise"].mean()), "spacing": gap, "noise_over_spacing": float(w["noise"].median()) / gap,
            "rank_sd_median": float(w["sd"].median()), "rank_sd_mean": float(w["sd"].mean()), "width_mean": float(w["width"].mean())}


def _noise_frame(sn: pd.DataFrame, summ: pd.DataFrame) -> pd.DataFrame:
    """Score and noise in units of the between-block-group SD of the point score, joined to the headline rank summaries."""
    unit = float(sn["score"].std(ddof=0))
    return pd.DataFrame({"score": sn["score"] / unit, "noise": sn["score_sd"] / unit, "pct_pt": summ["pct_pt"].reindex(sn.index).astype(int),
                         "sd": summ["sd"].reindex(sn.index), "width": (summ["q975"] - summ["q025"]).reindex(sn.index)})


def noise_by_bin(sn: pd.DataFrame, summ: pd.DataFrame, step: int = 5) -> pd.DataFrame:
    d = _noise_frame(sn, summ)
    return pd.DataFrame([{"lo": a + 1, "hi": a + step, **_noise_row(d, d["score"], a + 1, a + step)} for a in range(0, 100, step)])


def noise_ratios(sn: pd.DataFrame, summ: pd.DataFrame, c: int, window: int = 5) -> dict:
    """Near the cutoff (+-window) divided by percentiles 30-70, the same windows as the original H2 rule."""
    d = _noise_frame(sn, summ)
    near, ref = _noise_row(d, d["score"], c - window, c + window), _noise_row(d, d["score"], 30, 70)
    return {"near": near, "ref": ref, "ratio": {k: near[k] / ref[k] for k in near}}


def noise_figure(bins: dict[str, pd.DataFrame], out: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    titles = {"cdi": "CDI (CMS code)", "adi": "ADI (reconstruction, Spearman 0.9897)"}
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.6), sharex=True)
    for col, kind in enumerate(("cdi", "adi")):
        b = bins[kind]
        b = b[(b["lo"] > 5) & (b["hi"] <= 95)]  # the outermost bins' spacing dwarfs the rest
        x = (b["lo"] - 1 + b["hi"]) / 2
        top, bot = axes[0, col], axes[1, col]
        top.plot(x, b["noise_median"], color="#1f5fa8", lw=2, marker="o", ms=3.5, label="Score noise (median SD across draws)")
        top.plot(x, b["noise_mean"], color="#1f5fa8", lw=1.2, ls=":", label="Score noise (mean)")
        top.plot(x, b["spacing"], color="#c0562a", lw=2, ls="--", marker="s", ms=3.5, label="Score spacing per percentile point")
        top.set_title(titles[kind], fontsize=12)
        top.set_ylabel("Units of between-block-group SD")
        bot.plot(x, b["noise_over_spacing"], color="#5b3a8c", lw=2, marker="o", ms=3.5, label="Noise / spacing")
        bot.plot(x, b["rank_sd_median"], color="0.35", lw=1.6, ls="--", label="Observed rank SD (median, headline run)")
        bot.set_ylabel("Percentile points")
        bot.set_xlabel("Point-estimate national percentile")
        for ax in (top, bot):
            for c in PRIMARY[kind]:
                ax.axvline(c, color="0.6", lw=1, ls="-.")
            ax.set_ylim(bottom=0)
            ax.set_xlim(5, 95)
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(axis="y", color="0.9", lw=0.8)
    axes[0, 0].set_ylim(0, axes[0, 0].get_ylim()[1] * 1.25)
    axes[1, 0].set_ylim(0, axes[1, 0].get_ylim()[1] * 1.2)
    axes[0, 0].legend(frameon=False, fontsize=9, loc="upper left", ncol=1)
    axes[1, 0].legend(frameon=False, fontsize=9, loc="upper left")
    fig.text(0.5, 0.01, f"Exploratory: score noise from the first {N_SCORE} headline draws, 5-point bins over percentiles 6-95. Dash-dot lines mark the primary cutoffs. Vertical scales differ by index.", ha="center", fontsize=9, color="0.35")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


# ------------------------------------------------------------------------------------------ hypotheses
# The numeric rules were fixed in code before the results were read. H1 (CDI first) and H2 (descriptive) were revised after the owner's review
# (plan Amendment 4), as were H4 and H5 (Amendment 6); the outcome under the original rule is kept in `original`.
def width_by_percentile(summ: pd.DataFrame, kind: str, c: int) -> pd.DataFrame:
    pt = summ["pct_pt"].astype(int)
    b = pd.cut(pt, list(range(0, 101, 5)), labels=[f"{i + 1}-{i + 5}" for i in range(0, 100, 5)])
    w = (summ["q975"] - summ["q025"])
    p = summ[f"p_above{c}"]
    amb = ((p >= 0.2) & (p <= 0.8)).astype(float)
    return pd.DataFrame({"block groups": w.groupby(b, observed=True).size(), "mean 95% width": w.groupby(b, observed=True).mean(),
                         "mean SD": summ["sd"].groupby(b, observed=True).mean(), f"ambiguous at {c} (%)": 100 * amb.groupby(b, observed=True).mean()})


def hypotheses(summ: dict[str, pd.DataFrame], cov: pd.DataFrame, loo: dict[str, pd.DataFrame], vs: dict, curves: dict[str, pd.DataFrame] | None = None, F: dict | None = None) -> list[dict]:
    H = []
    # H1: ambiguity concentrates in low-homeownership block groups (ADI, c = 85)
    A = summ["adi_cov"]
    dec = decile_labels(cov["own_share"].reindex(A.index).dropna())
    amb = ((A["p_above85"] >= 0.2) & (A["p_above85"] <= 0.8)).astype(float)
    rate = amb.reindex(dec.index).groupby(dec, observed=True).mean()
    lo, hi = rate.iloc[:3].mean(), rate.iloc[-3:].mean()
    ratio = lo / hi if hi > 0 else np.inf
    cvmed = A["cv_MEDHV"].reindex(dec.index).groupby(dec, observed=True).mean()
    v1 = "supported" if ratio >= 1.5 else ("not supported" if ratio <= 1.1 else "mixed")
    orig1 = (f"original rule on the ADI only: {v1} (rate D1-D3 {100 * lo:.2f}% vs D8-D10 {100 * hi:.2f}%, ratio {ratio:.2f}; mean CV of median home value D1 {cvmed.iloc[0]:.2f} vs D10 {cvmed.iloc[-1]:.2f}). "
             "Rule: ambiguity rate at ADI >= 85 in the 3 lowest-ownership deciles / in the 3 highest; supported if >= 1.5, not supported if <= 1.1, else mixed")
    nums = []
    for nm, kind, c, lab in (("cdi_cov", "cdi", 80, "CDI > 80 (headline)"), ("adi_cov", "adi", 85, "ADI >= 85 (comparison)")):
        t = ownership_gradient(summ[nm], cov, kind, c)
        l1, h1, r1 = _lo_hi(t, "rate")
        l2, h2, _ = _lo_hi(t, "near")
        l3, h3, r3 = _lo_hi(t, "rate_near")
        nums.append(f"**{lab}:** ambiguity {100 * l1:.1f}% in D1-D3 vs {100 * h1:.1f}% in D8-D10 (ratio {r1:.2f}); block groups within 5 points of the cutoff {100 * l2:.1f}% vs {100 * h2:.1f}%; "
                    f"ambiguity among those {100 * l3:.0f}% vs {100 * h3:.0f}% (ratio {r3:.2f})")
    H.append({"id": "H1", "claim": "Ambiguity rates differ by homeownership: CDI (headline) with the ADI as comparison (revised after review; original H1: ADI instability concentrates where the dollar medians are noisy, in low-homeownership block groups)",
              "rule": "same 3-lowest vs 3-highest decile comparison, shown for the CDI first, with the share of block groups near the cutoff and the ambiguity rate among them; no new verdict rule was set after seeing the results",
              "verdict": "descriptive", "numbers": ". ".join(nums) + ". See section 8.1", "original": orig1})
    # H2: 85th/90th percentiles not more unstable than other percentiles in rank-width terms
    parts, ratios = [], []
    for nm, kind, cs in (("cdi_cov", "cdi", (80,)), ("adi_cov", "adi", (85, 90))):
        s = summ[nm]
        w = s["q975"] - s["q025"]
        ref = w[(s["pct_pt"] >= 30) & (s["pct_pt"] <= 70)].mean()
        for c in cs:
            near = w[(s["pct_pt"] >= c - 5) & (s["pct_pt"] <= c + 5)].mean()
            ratios.append(near / ref)
            parts.append(f"{kind.upper()} c={c}: width {near:.2f} vs {ref:.2f} (ratio {near / ref:.2f})")
    v2 = "supported" if max(ratios) <= 1.1 else ("not supported" if max(ratios) >= 1.3 else "mixed")
    orig2 = (f"original rule: {v2} (" + "; ".join(parts) + "). Rule: mean 95% interval width of block groups whose point percentile is within +-5 of the cutoff / that of percentiles 30-70; "
             "supported if all ratios <= 1.1, not supported if any >= 1.3, else mixed")
    nums = []
    for kind, sym in (("cdi", ">"), ("adi", ">=")):
        if curves and kind in curves:
            d = curves[kind].set_index("cutoff")
            c0, c1 = CUTS[kind][0], CUTS[kind][-1]
            nums.append(f"**{kind.upper()} {sym} {c0} to {sym} {c1}:** ambiguous {int(d.loc[c0, 'ambiguous']):,} to {int(d.loc[c1, 'ambiguous']):,}; flagged block groups with p_above <= 0.8 "
                        f"{100 * d.loc[c0, 'flagged_unstable']:.1f}% to {100 * d.loc[c1, 'flagged_unstable']:.1f}%; expected share of the flagged set below the cutoff {100 * d.loc[c0, 'flagged_exp_drop']:.1f}% to {100 * d.loc[c1, 'flagged_exp_drop']:.1f}%")
    H.append({"id": "H2", "claim": "Classification ambiguity is present at every cutoff examined and is not confined to one particular percentile (revised after review; original H2: the 85th/90th percentiles are not more unstable than other percentiles in rank-width terms)",
              "rule": "descriptive cutoff-sensitivity table and figure (section 8.2); no pass/fail rule. The original rank-width comparison is kept for the record: width in percentile points mixes measurement noise with the spacing of scores, so it cannot by itself show whether measurement noise differs (section 8.4 separates the two)",
              "verdict": "descriptive", "numbers": ". ".join(nums) + (". " if nums else "") + "See section 8.2", "original": orig2})
    # H3: shrinkage reduces but does not remove ambiguity
    parts, flags = [], []
    for idx, kind, cs in (("adi", "adi", (85, 90)), ("cdi", "cdi", (80,))):
        for c in cs:
            on = int(_amb(summ[f"{idx}_cov"], c).sum())
            off = int(_amb(summ[f"{idx}_cov_noshrink"], c).sum())
            flags.append((on < off, on > 0))
            parts.append(f"{kind.upper()} c={c}: shrinkage on {on:,} vs off {off:,}")
    allred = all(f[0] for f in flags)
    anyred = any(f[0] for f in flags)
    v3 = "supported" if (allred and all(f[1] for f in flags)) else ("mixed" if anyred else "not supported")
    orig3 = (f"original rule: {v3} (" + "; ".join(parts) + "). "
             "Rule: ambiguous counts (0.2-0.8), covariance mode, shrinkage on vs off, at each primary cutoff; supported if on < off everywhere and on > 0, mixed if reduced at some cutoffs only, else not supported. "
             "That rule uses the fixed-tract counts only")
    H.append({"id": "H3", "claim": "Shrinkage reduces but does not remove ambiguity. The size of that reduction depends on whether the tract values used by shrinkage are held fixed (revised after review; original H3 used a pass/fail rule on the fixed-tract counts)",
              "rule": "descriptive comparison of ambiguous counts with shrinkage on and off, then the shared-tract-noise sensitivity (section 8.5); no pass/fail rule. The headline holds tract values fixed. Shared tract noise stays a sensitivity and is reported with H3 because it changes the size of the reduction",
              "verdict": "descriptive", "numbers": "; ".join(parts) + " (shrinkage changes the point estimates and the scored percentile distribution as well, so this compares the two complete pipelines)",
              "original": orig3})
    from tractwise.adi import followup as FU

    if F and F["rn"]:
        H[-1]["numbers"] += ". " + FU.h3_numbers(F, summ, cov)
    # H4: CDI ambiguity is spread across inputs rather than concentrated in the medians
    def med_share(idx, kind):
        d = loo[idx]
        return float(d.loc[MEDIANS[kind], "normalized share, ambiguous"].sum()), float(d["normalized share, ambiguous"].max()), str(d["normalized share, ambiguous"].idxmax())

    ma, ta, na = med_share("adi", "adi")
    mc_, tc, nc = med_share("cdi", "cdi")
    cond = (mc_ < ma, tc < 0.4)
    v4 = "supported" if all(cond) else ("mixed" if any(cond) else "not supported")
    orig4 = (f"original rule: {v4} (medians' combined share: ADI {ma:.2f}, CDI {mc_:.2f}; largest single input: ADI {na} {ta:.2f}, CDI {nc} {tc:.2f}). "
             "Rule: leave-one-input-noise-out, normalized shares among ambiguous block groups; supported if the four medians' combined share is smaller for the CDI than the ADI and the CDI's largest single-input share < 0.40; mixed if one holds")
    H.append({"id": "H4", "claim": FU.H4_CLAIM + " (revised after review; original H4: because the CDI standardizes inputs, its ambiguity is spread across inputs rather than concentrated in the medians)",
              "rule": "descriptive covariance-based shares of sampling variability by input group, beside shares of score variation, and a controlled comparison on identical inputs at a common cutoff (section 6); no pass/fail rule",
              "verdict": "descriptive", "numbers": FU.h4_numbers(F) if F else "See section 6", "original": orig4})
    # H5: ADI-CDI disagreement driven by standardization
    J = overlap_table(summ)
    ja = J[(J["set"] == "flagged") & (J["A"] == "ADI >= 85") & (J["B"] == "CDI > 85")]["Jaccard"].iloc[0]
    jz = J[(J["set"] == "flagged") & (J["A"] == "z-ADI >= 85") & (J["B"] == "CDI > 85")]["Jaccard"].iloc[0]
    dr, dj = vs["zadi_cdi"] - vs["adi_cdi"], jz - ja
    v5 = "supported" if (dr >= 0.10 and dj >= 0.10) else ("not supported" if dr < 0.03 else "mixed")
    orig5 = (f"original rule: {v5} (Spearman ADI-CDI {vs['adi_cdi']:.3f} -> z-ADI-CDI {vs['zadi_cdi']:.3f}; Jaccard {ja:.3f} -> {jz:.3f}). "
             "Rule: Spearman (on point percentiles) and Jaccard of flagged sets (ADI >= 85 vs CDI > 85) with the unstandardized vs z-scored ADI; supported if Spearman rises >= 0.10 and Jaccard rises >= 0.10, not supported if Spearman rises < 0.03, else mixed")
    H.append({"id": "H5", "claim": FU.H5_CLAIM + " (revised after review; original H5: the ADI-CDI disagreement at their cutoffs is driven mostly by standardization, not by data)",
              "rule": "descriptive context replicating prior work: share of disagreements removed at a common cutoff (> c), the reverse direction, and a comparison with sampling noise (section 7); no pass/fail rule",
              "verdict": "descriptive", "numbers": FU.h5_numbers(F) if F else "See section 7", "original": orig5})
    return H


# ================================================================================================ report
def _tab(df: pd.DataFrame, dec: int | dict = 2, index: bool = False) -> str:
    from tractwise.adi.a0 import md_table

    d = df.reset_index() if index else df.copy()
    out = d.copy().astype(object)
    for c in d.columns:
        dc = dec.get(c, 2) if isinstance(dec, dict) else dec
        out[c] = [("" if pd.isna(v) else (f"{int(v):,}" if isinstance(v, (int, np.integer)) else (f"{v:,.{dc}f}" if isinstance(v, (float, np.floating)) else str(v)))) for v in d[c]]
    return md_table(out)


def _load_summaries() -> dict[str, pd.DataFrame]:
    return {n: pd.read_parquet(ROOT / f"summary_{n}.parquet") for n in RUNS if (ROOT / f"summary_{n}.parquet").is_file()}


def _idx_label(run: str) -> str:
    return "ADI (reconstruction; rho 0.9897 vs published)" if run.startswith("adi") else "CDI (CMS code)"


def _headline_table(summ, cov) -> pd.DataFrame:
    t = metrics_table(summ, cov, ["adi_cov", "adi_ind", "cdi_cov", "cdi_ind"])
    t["% of scored BGs ambiguous"] = 100 * t["ambiguous_0.2-0.8"] / t["n"]
    t["mode"] = t["run"].map(lambda r: "covariance (headline)" if r.endswith("_cov") else "independent (sensitivity)")
    t["index"] = t["run"].map(_idx_label)
    cols = ["index", "mode", "cutoff", "n", "flagged_point", "ambiguous_0.2-0.8", "% of scored BGs ambiguous", "ambiguous_0.1-0.9", "exp_misclass_sym", "exp_misclass_vs_point", "modal_differs_from_point", "mean_width_95", "max_mc_se_p"]
    t = t[cols]
    t.columns = ["index", "draw mode", "cutoff", "scored BGs", "flagged at point estimate", "ambiguous (0.2-0.8)", "% ambiguous", "ambiguous (0.1-0.9)", "expected misclass. (sum min(p,1-p))",
                 "expected misclass. vs point-estimate class", "modal class differs from point class", "mean 95% width (pct pts)", "max MC SE of p"]
    return t


def _pop_table(summ, cov, names=("adi_cov", "adi_ind", "cdi_cov", "cdi_ind")) -> str:
    out = []
    for lab, col in (("ACS total population", "pop"), ("ACS population 65+", "pop65")):
        t = metrics_table(summ, cov, list(names), weight_col=col)
        t = t[t["cutoff"].isin([">=85", ">=90", ">80"])]
        d = pd.DataFrame({"index": t["run"].map(_idx_label), "draw mode": t["run"].map(lambda r: "covariance" if r.endswith("_cov") else "independent"), "cutoff": t["cutoff"],
                          "population in scored BGs (M)": t["pop_total"] / 1e6, "flagged at point estimate (M)": t["pop_flagged_point"] / 1e6,
                          "ambiguous 0.2-0.8 (M)": t["pop_ambiguous_0.2-0.8"] / 1e6, "ambiguous 0.2-0.8 (% of pop)": 100 * t["pop_ambiguous_0.2-0.8"] / t["pop_total"],
                          "ambiguous 0.1-0.9 (M)": t["pop_ambiguous_0.1-0.9"] / 1e6, "expected misclassified (M)": t["pop_exp_misclass_sym"] / 1e6,
                          "expected misclass. vs point class (M)": t["pop_exp_misclass_vs_point"] / 1e6})
        out.append(f"**{lab}** (persons; ACS estimates, a stand-in for beneficiaries)\n\n" + _tab(d, 3) + "\n")
    return "\n".join(out)


def _bin_table(summ) -> str:
    rows = []
    for nm, cs in (("adi_cov", (85, 90)), ("adi_ind", (85, 90)), ("cdi_cov", (80,)), ("cdi_ind", (80,))):
        for c in cs:
            b = p_bins(summ[nm][f"p_above{c}"].to_numpy())
            rows.append({"run": nm, "cutoff": c, **b.to_dict()})
    return _tab(pd.DataFrame(rows), 0)


def _noise_section(summ: dict[str, pd.DataFrame], year: int = YEAR) -> str:
    sn = {k: pd.read_parquet(run_score_noise(f"{k}_cov", year)) for k in ("cdi", "adi")}
    n = int(sn["cdi"]["n_draws"].iloc[0])
    noise_figure({k: noise_by_bin(sn[k], summ[f"{k}_cov"]) for k in sn}, paths.ROOT / "reports" / FIG_DIR / "score_noise.png")
    L = ["### 8.4 H2 supplement: score noise and score spacing (exploratory, post hoc)\n"]
    L.append(f"**Exploratory.** Score noise is the SD of each block group's score across the first {n} draws of the headline run (covariance mode, seed {SEED}); ranking the first {N_SCORE_CHECK} of these draws reproduces the stored headline percentiles exactly. "
             "Noise and spacing are in units of the between-block-group SD of the point-estimate score. Spacing = the score distance covered by one percentile point in the window (window edges held inside percentiles 1-99). "
             "Noise / spacing uses the median noise and approximates the rank SD in percentile points; the observed rank SD comes from the 5,000-draw headline run. No pass/fail verdict is attached. **ADI rows carry the fidelity statement above.**\n")
    rows, rr = [], {}
    for k in ("cdi", "adi"):
        for c in PRIMARY[k]:
            r = rr[(k, c)] = noise_ratios(sn[k], summ[f"{k}_cov"], c)["ratio"]
            rows.append({"index": _idx_label(k), "cutoff": c, "score noise (median)": r["noise_median"], "score noise (mean)": r["noise_mean"], "spacing": r["spacing"],
                         "noise / spacing": r["noise_over_spacing"], "observed rank SD (median)": r["rank_sd_median"], "original rank-width ratio": r["width_mean"]})
    L.append("**Ratios: block groups within 5 points of the cutoff / block groups at percentiles 30-70** (same windows as the original H2 rule)\n\n" + _tab(pd.DataFrame(rows), 2) + "\n")
    L.append(f"![Score noise, score spacing and rank SD across percentiles]({FIG_DIR}/score_noise.png)\n")
    c80, a85, a90 = rr[("cdi", 80)], rr[("adi", 85)], rr[("adi", 90)]
    A = summ["adi_cov"]
    cv_ref, cv_near = (100 * A.loc[(A["pct_pt"] >= lo) & (A["pct_pt"] <= hi), "cv_MEDHV"].median() for lo, hi in ((30, 70), (80, 90)))
    L.append(f"**Reading.** Noise divided by spacing tracks the observed rank SD closely, so the two factors account for the shape of the rank-width curve. "
             f"For the **CDI**, score noise near 80 is {c80['noise_median']:.2f} times that at percentiles 30-70, but scores there are {c80['spacing']:.2f} times further apart, so the rank width is narrower (ratio {c80['width_mean']:.2f}). "
             "The original H2 result therefore holds for rank instability and does not carry over to measurement noise in score units: CDI scores are noisier in more deprived block groups. "
             f"For the **ADI**, score noise near 85 and 90 is {a85['noise_median']:.2f} and {a90['noise_median']:.2f} times the reference. The unstandardized ADI score is driven by dollar medians (mainly home value and income), and their absolute errors scale with the dollar level, "
             f"so noise in score units falls as deprivation rises and dollar values fall. In relative terms the pattern reverses: the median coefficient of variation of home value (after shrinkage) is {cv_near:.1f}% near 85 against {cv_ref:.1f}% at percentiles 30-70. "
             "Lower ADI score noise at high percentiles reflects the dollar scale and does not indicate better measurement. "
             f"ADI scores near 85 are in fact {a85['spacing']:.2f} times as far apart as the 30-70 average, so the narrower rank width there comes from the smaller score noise. "
             "For both indices the cutoff-sensitivity results in section 8.2 are unaffected, because classification depends on rank.\n")
    for k, lab in (("cdi", "**CDI**"), ("adi", "**ADI** (fidelity statement applies)")):
        b = noise_by_bin(sn[k], summ[f"{k}_cov"], step=10)
        t = pd.DataFrame({"percentile": [f"{a}-{z}" for a, z in zip(b["lo"], b["hi"])], "score noise (median)": b["noise_median"], "score noise (mean)": b["noise_mean"], "spacing per pct point": b["spacing"],
                          "noise / spacing": b["noise_over_spacing"], "observed rank SD (median)": b["rank_sd_median"], "observed rank SD (mean)": b["rank_sd_mean"]})
        L.append(lab + "\n\n" + _tab(t, {"score noise (median)": 3, "score noise (mean)": 3, "spacing per pct point": 3}) + "\n")
    return "\n".join(L)


def build_report(year: int = YEAR) -> str:  # noqa: C901
    summ = _load_summaries()
    missing = [n for n in RUNS if n not in summ]
    if missing:
        raise RuntimeError(f"A3 stage 1 incomplete, missing summaries: {missing}")
    cov = load_covariates(year)
    tim = _timings()
    metas = {n: json.loads((store_path(n, year) / "meta.json").read_text()) for n in RUNS}
    gate = gate_consistency(year, log=_quiet)
    loo = {i: loo_shares(i, summ[f"{i}_cov"], PRIMARY[i][0]) for i in ("adi", "cdi")}
    vs = rank_correlations(summ)
    curves = {k: cutoff_curve(f"{k}_cov", summ[f"{k}_cov"], year) for k in ("cdi", "adi")}
    fig_name = "cutoff_sensitivity.png"
    cutoff_figure(curves, paths.ROOT / "reports" / FIG_DIR / fig_name)
    from tractwise.adi import followup as FU

    F = FU.load(year)
    H = hypotheses(summ, cov, loo, vs, curves, F)
    head = _headline_table(summ, cov)
    hm = metrics_table(summ, cov, ["adi_cov", "adi_ind", "cdi_cov", "cdi_ind"])

    def g(run, cut, key):
        return hm[(hm["run"] == run) & (hm["cutoff"] == cut)][key].iloc[0]

    L = []
    L.append("# A3 - Results: how reliably do ACS-based indices classify block groups at policy cutoffs?\n")
    L.append("*Generated by `tractwise adi a3-report` (edit `src/tractwise/adi/a3.py`, not this file) from the cached outputs of `tractwise adi a3-run`, `h4-run`, `h5-run` and `refnoise-run`. Aggregates and tables from our reconstruction only: Neighborhood Atlas values are never reproduced, and per-block-group outputs stay in the gitignored `data/` tree. ACS 2020-2024, 50 states + DC + Puerto Rico, seed 20261228, N = 5,000 draws.*\n")
    L.append(f"> **ADI fidelity statement (applies to every ADI number below):** {FIDELITY}. "
             "CDI = computed with the CMS-published SAS logic (no official file for this vintage). Ambiguous does not mean wrong: it means the classification of the block group would flip in 20-80% of ACS samples under the stated assumptions.\n")
    L.append("## 0. Result\n")
    L.append(f"* Headline (covariance mode, N = 5,000): **ADI >= 85: {g('adi_cov', '>=85', 'ambiguous_0.2-0.8'):,} of {g('adi_cov', '>=85', 'n'):,} block groups ambiguous (0.2-0.8)**, expected misclassifications {g('adi_cov', '>=85', 'exp_misclass_sym'):,.0f} "
             f"({g('adi_cov', '>=85', 'exp_misclass_vs_point'):,.0f} vs the point-estimate class), {g('adi_cov', '>=85', 'flagged_point'):,} flagged at the point estimate; **ADI >= 90: {g('adi_cov', '>=90', 'ambiguous_0.2-0.8'):,}** ambiguous, {g('adi_cov', '>=90', 'exp_misclass_sym'):,.0f} expected misclassifications.\n"
             f"* **CDI > 80: {g('cdi_cov', '>80', 'ambiguous_0.2-0.8'):,} of {g('cdi_cov', '>80', 'n'):,} ambiguous**, expected misclassifications {g('cdi_cov', '>80', 'exp_misclass_sym'):,.0f} ({g('cdi_cov', '>80', 'exp_misclass_vs_point'):,.0f} vs point class), {g('cdi_cov', '>80', 'flagged_point'):,} flagged.\n"
             f"* Independent draws (plan v1, labelled sensitivity): ADI >= 85 {g('adi_ind', '>=85', 'ambiguous_0.2-0.8'):,} ambiguous / {g('adi_ind', '>=85', 'exp_misclass_sym'):,.0f} expected; ADI >= 90 {g('adi_ind', '>=90', 'ambiguous_0.2-0.8'):,} / {g('adi_ind', '>=90', 'exp_misclass_sym'):,.0f}; CDI > 80 {g('cdi_ind', '>80', 'ambiguous_0.2-0.8'):,} / {g('cdi_ind', '>80', 'exp_misclass_sym'):,.0f}. The gap between modes is itself a result (section 3).\n"
             + FU.headline(F, summ, cov) +
             "* Hypotheses: " + "; ".join(f"{h['id']} {h['verdict']}" for h in H) + " (section 8).\n"
             f"* Wall-clock (stage 1): " + "; ".join(f"{n} {t['minutes']:.1f} min" for n, t in tim.items()) + ".\n")
    L.append("## 1. Runs, seeds and fingerprints\n")
    rows = []
    for n, r in RUNS.items():
        m = metas[n]
        rows.append({"run": n, "description": r.label, "draw mode": r.mode, "draws": m["n_draws"], "seed": str(m["seed"]), "scored BGs": m["n_scored"], "spec fingerprint": m["fingerprint"],
                     "wall-clock (min)": tim.get(n, {}).get("minutes", float("nan")), "store (MB)": tim.get(n, {}).get("store_MB", float("nan")), "git HEAD at run": m["meta"].get("git_head", "")})
    L.append(_tab(pd.DataFrame(rows), {"wall-clock (min)": 1, "store (MB)": 0}) + "\n")
    L.append("Draw d depends only on (seed, d) (`SeedSequence(20261228).spawn(5000)[d]`); stores are `uint8` percentile matrices (draws x scored block groups) under `data/interim/adi/mc/` (gitignored). The shrinkage-off and z-scored ADI runs are the minimum needed for H3 and RQ8/H5; no other A4 sensitivity was run at that stage. The reference-noise runs are in section 8.5. The noise draws of `adiz_cov` are no longer used (section 6.4).\n")
    L.append("## 2. Gates and sanity checks\n")
    zrows = [{"run": n, "zero-noise percentile identical to pipeline": f"{metas[n]['meta']['zero_noise_gate']['n_equal']:,} / {metas[n]['meta']['zero_noise_gate']['n']:,}"} for n in RUNS]
    L.append(_tab(pd.DataFrame(zrows)) + "\n")
    grows = [{"run": k[0], "cutoff": k[1], "ambiguous (A3 headline)": v[0], "A2 dev-seed reference": v[1], "relative difference": v[2]} for k, v in gate.items()]
    L.append(_tab(pd.DataFrame(grows), {"relative difference": 4}) + "\n")
    mx = max(float(hm["max_mc_se_p"].max()), 0.0)
    L.append(f"Consistency with A2 (same point estimates, development seed, 500 draws): ambiguous counts agree within 5% (gate). Maximum Monte Carlo SE of any `p_above` at N = 5,000 is {mx:.4f} (plan threshold 0.01: **met**; worst case sqrt(0.25/5000) = 0.0071).\n")
    L.append("## 3. Headline metrics (plan section 3)\n")
    L.append("`p_above(c)` = share of draws with national percentile >= c (ADI) or > c (CDI). Ambiguous: 0.2 <= p <= 0.8 (and 0.1-0.9). Expected misclassification: sum of min(p, 1-p) (relative to the modal class); the point-estimate-class version sums p over block groups below the cutoff plus 1-p over those at or above it. "
             "ADI primary cutoffs 85/90, secondary 80/95; CDI primary 80, secondary 70/90, 85 for the ADI comparison. **ADI rows carry the fidelity statement above.**\n")
    L.append(_tab(head, {"mean 95% width (pct pts)": 2, "max MC SE of p": 4, "% ambiguous": 2, "expected misclass. (sum min(p,1-p))": 0, "expected misclass. vs point-estimate class": 0}) + "\n")
    L.append("### 3.1 Distribution of `p_above` (so readers can apply their own band)\n")
    L.append("Counts of scored block groups by `p_above` (the 0.2-0.8 column is the ambiguity band):\n\n" + _bin_table(summ) + "\n")
    L.append("### 3.2 Independent vs covariance draws\n")
    cmp_rows = []
    for idx, cs in (("adi", (">=85", ">=90")), ("cdi", (">80", ">90"))):
        for c in cs:
            a, b = g(f"{idx}_cov", c, "ambiguous_0.2-0.8"), g(f"{idx}_ind", c, "ambiguous_0.2-0.8")
            ea, eb = g(f"{idx}_cov", c, "exp_misclass_sym"), g(f"{idx}_ind", c, "exp_misclass_sym")
            cmp_rows.append({"index": _idx_label(idx), "cutoff": c, "ambiguous, covariance": a, "ambiguous, independent": b, "ratio independent / covariance": b / a, "expected misclass., covariance": ea, "expected misclass., independent": eb})
    L.append(_tab(pd.DataFrame(cmp_rows), {"ratio independent / covariance": 3, "expected misclass., covariance": 0, "expected misclass., independent": 0}) + "\n")
    L.append("### 3.3 Population-weighted versions\n")
    L.append(_pop_table(summ, cov) + "\n")
    L.append("## 4. Breakdowns (covariance mode; ADI >= 85 and CDI > 80)\n")
    bda, bdc = breakdowns(summ["adi_cov"], cov, "adi", 85), breakdowns(summ["cdi_cov"], cov, "cdi", 80)
    for key in bda:
        if key == "state":
            continue
        L.append(f"### {key}\n")
        L.append("**ADI >= 85** (fidelity statement applies)\n\n" + _tab(bda[key], {"block groups": 0}, index=True) + "\n")
        L.append("**CDI > 80**\n\n" + _tab(bdc[key], {"block groups": 0}, index=True) + "\n")
        if key.startswith("top variance"):
            L.append("(For the ADI the top variance-contributing input is a dollar median in almost every block group, so this split is nearly degenerate; the table is reported because the plan asks for it. The delta-method contribution ignores correlations.)\n")
    st = pd.DataFrame({"BGs (ADI)": bda["state"]["block groups"], "ADI >=85 flagged (%)": bda["state"]["flagged at point estimate (%)"], "ADI >=85 ambiguous (%)": bda["state"]["ambiguous 0.2-0.8 (%)"],
                       "ADI exp. misclass per 100 BGs": bda["state"]["expected misclass per 100 BGs"], "CDI >80 flagged (%)": bdc["state"]["flagged at point estimate (%)"],
                       "CDI >80 ambiguous (%)": bdc["state"]["ambiguous 0.2-0.8 (%)"], "CDI exp. misclass per 100 BGs": bdc["state"]["expected misclass per 100 BGs"]})
    st.index.name = "state FIPS"
    L.append("### State\n")
    L.append(_tab(st, {"BGs (ADI)": 0}, index=True) + "\n")
    L.append("## 5. RQ6: county and state share of population in block groups with ADI >= 85 (threshold illustration only)\n")
    z = np.load(rq6(year), allow_pickle=False)
    nat = z["nation_pop"], z["nation_pop65"]
    L.append(f"National share of ACS population in block groups with ADI >= 85: point estimate {100 * nat[0][0]:.2f}%, mean of draws {100 * nat[0][3]:.2f}%, 95% interval of the draws {100 * nat[0][1]:.2f}-{100 * nat[0][2]:.2f}%; population 65+: {100 * nat[1][0]:.2f}% (draws: mean {100 * nat[1][3]:.2f}%, {100 * nat[1][1]:.2f}-{100 * nat[1][2]:.2f}%). "
             "The national count of flagged block groups is fixed by construction in every draw (a percentile rule), so the national interval is narrow and the point estimate can sit just outside it: the draws re-rank block groups symmetrically in score but not in population. "
             "Shares use the total ACS population of all block groups in the area as the denominator; numerators count only scored block groups. The cutoff is used as a **threshold illustration**: we do not claim any program uses county shares.\n")
    rows = []
    for geo in ("county", "state"):
        for v, lab in (("pop", "total pop"), ("pop65", "pop 65+")):
            pt, lo, hi = z[f"{geo}_{v}_point"], z[f"{geo}_{v}_q025"], z[f"{geo}_{v}_q975"]
            ok = z[f"{geo}_{v}_den"] > 0
            w = (hi - lo)[ok] * 100
            p40, p20 = z[f"{geo}_{v}_p40"][ok], z[f"{geo}_{v}_p20"][ok]
            rows.append({"geography": geo, "weight": lab, "areas": int(ok.sum()), "median point share (%)": 100 * np.median(pt[ok]), "median 95% interval width (pct pts)": np.median(w),
                         "90th pct of width": np.quantile(w, 0.9), "max width": w.max(), "areas with point share >= 40%": int((pt[ok] >= 0.4).sum()),
                         "areas with P(share >= 40%) in 0.2-0.8": int(((p40 >= 0.2) & (p40 <= 0.8)).sum()),
                         "areas with P(share >= 20%) in 0.2-0.8": int(((p20 >= 0.2) & (p20 <= 0.8)).sum())})
    L.append(_tab(pd.DataFrame(rows), {"areas": 0}) + "\n")
    L.append("The 40% and 20% thresholds are illustrative only. `P(share >= t)` is the share of draws in which the area's share of population in ADI >= 85 block groups is at least t. "
             "The point estimate can fall slightly outside its own 95% interval (as nationally above): every draw flags the same number of block groups by construction, but noise changes *which* ones, and population-weighted shares shift a little (noisier, smaller block groups move across the cutoff more easily). County and state tables are cached under `data/interim/adi/a3/`; they are aggregates of our reconstruction and are not committed.\n")
    L.append(FU.h4_section(F, loo))
    L.append(FU.h5_section(F))
    L.append("## 8. Hypotheses\n")
    L.append("The numeric rules were written into `hypotheses()` before the results were read. The hypotheses themselves were formed after A0 and A1, which had already shown that the dollar medians dominate the ADI and that standardization closes most of the ADI-CDI gap (plan section 9). "
             "**H1, H2, H4 and H5 were revised after the owner reviewed the results (2026-12-30, plan Amendments 4 and 6) and are reported descriptively.** H3 was revised on 2026-12-31 (Amendment 8) and is also descriptive. Their outcomes under the original rules are listed below the table. The H3 numbers include the shared-tract-noise sensitivity: holding tract values fixed overstates how much shrinkage reduces ambiguity.\n")
    L.append(_tab(pd.DataFrame([{"": h["id"], "claim": h["claim"], "verdict": h["verdict"].upper(), "numbers": h["numbers"]} for h in H])) + "\n")
    for h in H:
        L.append(f"* **{h['id']} - {h['verdict']}.** Rule: {h['rule']}." + (f" For the record, {h['original']}." if h.get("original") else "") + "\n")
    L.append("\n### 8.1 H1: ambiguity by homeownership decile (CDI headline, ADI comparison)\n")
    L.append("D1 = lowest owner-occupied share. `near cutoff` = point-estimate percentile within 5 points of the cutoff. A decile can have a high overall ambiguity rate because more of its block groups sit near the cutoff, because those near the cutoff are less stable, or both; the last two columns help separate these (the distribution of distances within the window can still differ between deciles). **ADI rows carry the fidelity statement above.**\n")
    for nm, kind, c, lab in (("cdi_cov", "cdi", 80, "**CDI > 80** (headline)"), ("adi_cov", "adi", 85, "**ADI >= 85** (comparison; fidelity statement applies)")):
        t = ownership_gradient(summ[nm], cov, kind, c)
        t = pd.DataFrame({"flagged at point estimate (%)": 100 * t["flag"], "ambiguous 0.2-0.8 (%)": 100 * t["rate"], "mean 95% width (pct points)": t["width"],
                          "near cutoff (%)": 100 * t["near"], "ambiguous among those near cutoff (%)": 100 * t["rate_near"]})
        t.index.name = "homeownership decile"
        L.append(lab + "\n\n" + _tab(t, 1, index=True) + "\n")
    L.append("### 8.2 H2: cutoff sensitivity\n")
    L.append(f"![Ambiguity and reliability of the flagged set across cutoffs]({FIG_DIR}/{fig_name})\n")
    L.append("Computed from the stored headline draws (no new draws). `ambiguous` and `expected misclassifications` count block groups on both sides of the cutoff. "
             "`flagged, p_above <= 0.8` is the share of block groups flagged at the point estimate that stay flagged in 80% of draws or fewer. "
             "`expected share of flagged below cutoff` is the mean of 1 - p_above over the flagged set and uses no band. Rows marked `plan` are the cutoffs of plan section 3 (which also lists ADI decile boundaries as secondary); the others extend the range so both indices can be compared at the same cutoffs. **ADI rows carry the fidelity statement above.**\n")
    rows = []
    for kind, sym in (("cdi", ">"), ("adi", ">=")):
        d = curves[kind].set_index("cutoff")
        for c in CURVE_TABLE_CUTS:
            r = d.loc[c]
            rows.append({"index": _idx_label(kind), "cutoff": f"{sym}{c}", "status": "plan, primary" if c in PRIMARY[kind] else ("plan" if c in CUTS[kind] else ("plan, decile" if kind == "adi" and c % 10 == 0 else "extension")),
                         "flagged at point estimate": int(r["flagged"]), "ambiguous (0.2-0.8)": int(r["ambiguous"]), "expected misclassifications": int(round(r["exp_misclass"])),
                         "flagged, p_above <= 0.8 (%)": 100 * r["flagged_unstable"], "expected share of flagged below cutoff (%)": 100 * r["flagged_exp_drop"]})
    L.append(_tab(pd.DataFrame(rows), 1) + "\n")
    pk = {k: curves[k].loc[curves[k]["ambiguous"].idxmax()] for k in curves}
    mn = {k: curves[k].loc[curves[k]["ambiguous"].idxmin()] for k in curves}
    L.append(f"Across cutoffs {CURVE_CUTS[0]}-{CURVE_CUTS[-1]} the ambiguous count peaks at {int(pk['cdi']['ambiguous']):,} (CDI > {int(pk['cdi']['cutoff'])}) and {int(pk['adi']['ambiguous']):,} (ADI >= {int(pk['adi']['cutoff'])}); "
             f"its minimum is {int(mn['cdi']['ambiguous']):,} (CDI > {int(mn['cdi']['cutoff'])}) and {int(mn['adi']['ambiguous']):,} (ADI >= {int(mn['adi']['cutoff'])}). "
             "The rise in the flagged-set shares at higher cutoffs is largely arithmetic: an unstable band of block groups surrounds any cutoff, and as the cutoff rises the flagged set shrinks in proportion faster than that band. "
             "It describes what a stricter cutoff means for the reliability of the selected group; it does not show that measurement noise is larger there.\n")
    L.append("### 8.3 Interval width and ambiguity by point-estimate percentile\n")
    L.append("Rank width = the 97.5th minus the 2.5th percentile of a block group's national percentile across draws, in percentile points. These widths mix measurement noise with the spacing of scores (separated in section 8.4).\n")
    L.append("**ADI** (c = 85; fidelity statement applies)\n\n" + _tab(width_by_percentile(summ["adi_cov"], "adi", 85), {"block groups": 0}, index=True) + "\n")
    L.append("**CDI** (c = 80)\n\n" + _tab(width_by_percentile(summ["cdi_cov"], "cdi", 80), {"block groups": 0}, index=True) + "\n")
    L.append(_noise_section(summ, year))
    if F["rn"]:
        L.append(FU.rn_section(F, summ, cov, curves, year))
    L.append("## 9. Caveats that apply to every result\n")
    L.append("* **ADI is a reconstruction** (Spearman 0.9897 with the published 2024 ranks; top sets overlap with Jaccard 0.85 / 0.82). Results describe the stability of our reconstruction of the ADI, not of the Atlas file.\n"
             "* **Medians** (income, home value, rent, mortgage) have no block-group replicates: they are drawn independently with SE = published MOE / 1.645, CV borrowed from similar block groups where the MOE is missing (e.g. top-coded home values), and the tract/county SE (a lower bound) where the block-group value was imputed. They dominate ADI uncertainty, so ADI ambiguity is conditional on these SEs (the M2 sensitivity is reported separately in `reports/A4_M2.md`).\n"
             "* **North Dakota**: block-group replicates for B23025 (unemployment) could not be downloaded from the Census host; ND unemployment SEs use the approximation.\n"
             "* **Held fixed across draws**: scored set, shrinkage weights and tract/county reference values, suppression flags, CDI PCA weights and standardization constants. Ambiguity is more likely a floor than an overstatement; section 8.5 measures the effect of releasing the tract values and shrinkage weights.\n"
             "* **Neighbouring block groups** are drawn independently; the medians are independent of the other inputs.\n"
             "* **Ambiguous is not wrong**: expected misclassification counts are shown beside ambiguous counts; the two answer different questions. Population-weighted versions use ACS population (total and 65+) as a stand-in for beneficiaries; no outcome or beneficiary data are used.\n"
             "* Independent draws (plan v1) are a labelled sensitivity; the covariance mode (Gaussian copula over truncated-normal marginals, replicate covariance) is the headline per owner decision after A2.\n")
    L.append("## 10. Owner decisions recorded after the A3 review\n")
    L.append("1. Shared tract noise stays a sensitivity. It is reported with H3 because the change is material: CDI > 80 ambiguous block groups rise by about 30%, and the reduction attributed to shrinkage falls from 39% to 21%. The paper headline remains the fixed-tract counts. Recomputed weights stay a further sensitivity.\n"
             "2. H3 is descriptive, like H1, H2, H4 and H5.\n"
             "3. The TEAM specification is a point-estimate sensitivity (`reports/A4_TEAM_spec.md`). The SAS construction remains the paper CDI. A 2019-2023 CDI uncertainty run is optional robustness and is not required for this paper.\n"
             "4. Score noise (section 8.4) and the M2 median standard errors (`reports/A4_M2.md`) go in the supplement.\n"
             "5. The headline ambiguity band is 0.2-0.8. The 0.1-0.9 counts and the `p_above` bins remain available.\n"
             "6. Still open if wanted later: RQ6 beyond a threshold illustration, the 2020 Atlas-vintage replication, and the independent-draw sensitivity at other cutoffs.\n")
    return "\n".join(L)
