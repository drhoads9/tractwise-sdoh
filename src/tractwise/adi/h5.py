"""H5 (revised after the owner's review, plan Amendment 6): ADI-CDI disagreement at a common cutoff, how much of it standardization removes, and how it
compares with sampling noise. Every index is flagged if its percentile is above the cutoff. Only aggregates are cached (data/interim/adi/h5, gitignored)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise import paths
from tractwise.adi import mc
from tractwise.adi.h4 import ADI_TO_CDI, MEDIANS

YEAR = 2024
CUTS = (80, 85, 90)
ROOT = paths.INTERIM_DIR / "adi" / "h5"
N_JACCARD = 100


def jaccard(a, b) -> float:
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else float("nan")


def disagreement(P: pd.DataFrame, c: int) -> dict:
    """`P` has percentile columns adi, zadi (standardized ADI), cdi, rawcdi (CDI without standardization)."""
    f = {k: P[k].to_numpy() > c for k in ("adi", "zadi", "cdi", "rawcdi")}
    d0, d1, dr = int((f["adi"] != f["cdi"]).sum()), int((f["zadi"] != f["cdi"]).sum()), int((f["rawcdi"] != f["cdi"]).sum())
    return {"cutoff": c, "n": len(P), "disagree": d0, "share": d0 / len(P), "disagree_z": d1, "removed": 1 - d1 / d0, "jaccard": jaccard(f["adi"], f["cdi"]),
            "jaccard_z": jaccard(f["zadi"], f["cdi"]), "disagree_rev": dr, "recreated": dr / d0, "jaccard_rev": jaccard(f["rawcdi"], f["cdi"]),
            "jaccard_rev_adi": jaccard(f["rawcdi"], f["adi"])}


def noise_comparison(pt_a, pt_c, p_a, p_c, c: int) -> dict:
    """Disagreement between the indices against the number of classifications one noisy draw changes. Confident = p > 0.8 in one index and < 0.2 in the other."""
    fa, fc = np.asarray(pt_a) > c, np.asarray(pt_c) > c
    p_a, p_c = np.asarray(p_a, float), np.asarray(p_c, float)
    d = fa != fc
    conf = ((p_a > 0.8) & (p_c < 0.2)) | ((p_a < 0.2) & (p_c > 0.8))
    na, nc = float(np.where(fa, 1 - p_a, p_a).sum()), float(np.where(fc, 1 - p_c, p_c).sum())
    amb = lambda p: (p >= 0.2) & (p <= 0.8)  # noqa: E731
    return {"cutoff": c, "disagree": int(d.sum()), "noise_adi": na, "noise_cdi": nc, "ratio_adi": d.sum() / na, "ratio_cdi": d.sum() / nc,
            "confident": float(conf[d].mean()) if d.any() else float("nan"), "jaccard": jaccard(fa, fc), "jaccard_amb": jaccard(amb(p_a), amb(p_c))}


def _pct(s: pd.Series) -> pd.Series:
    return pd.Series(mc.percentile(s.to_numpy(), "cdi").astype(float), index=s.index)


def build_percentiles(year: int = YEAR) -> pd.DataFrame:
    """Point percentiles of the four constructions on the block groups scored by both indices (all ranked with the CDI rule)."""
    from tractwise.adi import a2
    from tractwise.adi import reconstruct as R
    from tractwise.adi.a1 import _cdi_frames
    from tractwise.adi.inputs import coefficients
    from tractwise.cdi import build as C
    from tractwise.shrinkage import tract_shrink

    def raw(x):
        return x * pd.Series({c: 1.0 if c in MEDIANS or c == "Inc_dis_upd" else 100.0 for c in x.columns})

    def z(x):
        return (x - x.mean()) / x.std(ddof=1)

    fr = R.load_frames(year)
    v = a2.adi_variant()
    rec = R.reconstruct(fr, v)
    x, _ = R.build_inputs(fr, v)
    x = x.loc[rec["score"].notna(), list(ADI_TO_CDI)]
    coef = pd.Series(coefficients())[list(ADI_TO_CDI)].astype(float)
    adi, zadi = _pct((x * coef).sum(axis=1)), _pct((z(x) * coef).sum(axis=1))

    bg, tr, co, st = _cdi_frames(year)
    out = C.construct(bg, tr, co, st)
    tv, cv, sv = (C.component_values(f) for f in (tr, co, st))
    sh, _ = tract_shrink(C.component_values(bg), C.component_moe(bg), tv, pd.Series(bg.index.str[:11], index=bg.index))
    imp = C.impute(sh, tv, cv, sv, bg.index).loc[out["score"].notna()]
    w = C.pca_one_factor(z(imp))
    cdi, rawcdi = _pct((z(imp) * w).sum(axis=1)), _pct((raw(imp) * w).sum(axis=1))
    if not (cdi == out["rank"].loc[cdi.index]).all():
        raise RuntimeError("GATE FAILED: H5 CDI percentiles differ from the pipeline")
    return pd.DataFrame({"adi": adi, "zadi": zadi, "cdi": cdi, "rawcdi": rawcdi}).dropna()


def run_point(year: int = YEAR, log=print) -> pd.DataFrame:
    f = ROOT / f"point_acs{year}.csv"
    if f.is_file():
        return pd.read_csv(f)
    from scipy.stats import spearmanr

    P = build_percentiles(year)
    rho = {f"rho_{k}": float(spearmanr(P[k], P["cdi"])[0]) for k in ("adi", "zadi", "rawcdi")}
    t = pd.DataFrame([{**disagreement(P, c), **rho} for c in CUTS])
    ROOT.mkdir(parents=True, exist_ok=True)
    t.to_csv(f, index=False)
    log(f"[h5] point comparison for ACS {year} cached")
    return t


def _strict(store, cuts=CUTS):
    """p_above under the common rule (> c) and the first draws."""
    mm, index, _ = mc.open_store(store)
    cnt = np.zeros((len(cuts), mm.shape[1]))
    for i in range(0, len(mm), 500):
        b = np.asarray(mm[i:i + 500])
        for q, c in enumerate(cuts):
            cnt[q] += (b > c).sum(0)
    idx = pd.Index(np.asarray(index).astype(str))
    return pd.DataFrame((cnt / len(mm)).T, index=idx, columns=list(cuts)), np.asarray(mm[:N_JACCARD]), idx


def run_noise(label: str, store_a, pt_a: pd.Series, store_c, pt_c: pd.Series, year: int = YEAR) -> pd.DataFrame:
    f = ROOT / f"noise_{label}_acs{year}.csv"
    if f.is_file():
        return pd.read_csv(f)
    (A, ma, ia), (B, mb, ib) = _strict(store_a), _strict(store_c)
    ix = ia.intersection(ib)
    ja, jb = ia.get_indexer(ix), ib.get_indexer(ix)
    a, b = pt_a.reindex(ix).to_numpy(float), pt_c.reindex(ix).to_numpy(float)
    rows = []
    for c in CUTS:
        r = noise_comparison(a, b, A.loc[ix, c], B.loc[ix, c], c)
        r["jaccard_draw_adi"] = float(np.mean([jaccard(m[ja] > c, a > c) for m in ma]))
        r["jaccard_draw_cdi"] = float(np.mean([jaccard(m[jb] > c, b > c) for m in mb]))
        rows.append({"setting": label, **r})
    t = pd.DataFrame(rows)
    ROOT.mkdir(parents=True, exist_ok=True)
    t.to_csv(f, index=False)
    return t


SETTINGS = {"base": "headline settings (tract values fixed)", "refnoise": "shared tract noise", "calibrated": "shared tract noise, weights recomputed",
            "noshrink": "no shrinkage"}


def run_all(year: int = YEAR, log=print) -> None:
    from tractwise.adi import a3, refnoise

    run_point(year, log)
    run_point(year - 1, log)
    pt = {k: a3.summarize_run(f"{k}_cov", year)["pct_pt"] for k in ("adi", "cdi")}
    run_noise("base", a3.store_path("adi_cov", year), pt["adi"], a3.store_path("cdi_cov", year), pt["cdi"], year)
    run_noise("noshrink", a3.store_path("adi_cov_noshrink", year), a3.summarize_run("adi_cov_noshrink", year)["pct_pt"],
              a3.store_path("cdi_cov_noshrink", year), a3.summarize_run("cdi_cov_noshrink", year)["pct_pt"], year)
    if refnoise.available(year):
        for lab, v in (("refnoise", refnoise.PRIMARY_VARIANT), ("calibrated", "calibrated")):
            run_noise(lab, refnoise.store_path("adi", v, year), pt["adi"], refnoise.store_path("cdi", v, year), pt["cdi"], year)
    log("[h5] noise comparison cached")


def load(year: int = YEAR) -> tuple[pd.DataFrame, pd.DataFrame]:
    pt = pd.read_csv(ROOT / f"point_acs{year}.csv")
    nz = [pd.read_csv(ROOT / f"noise_{k}_acs{year}.csv") for k in SETTINGS if (ROOT / f"noise_{k}_acs{year}.csv").is_file()]
    return pt, pd.concat(nz, ignore_index=True)
