"""M2 (plan section 4 / section 6): replicate-based standard errors for the four dollar medians from bin-interpolated replicate medians.

The four medians that dominate the ADI score (and four of the CDI's components) have no block-group replicate table. M1 (headline, A3) uses the published
MOE / 1.645. M2 re-computes each median from the published bin counts of the matching distribution table on every one of the 80 variance replicates
(`rep.py` files), takes the successive-difference SE sqrt(4/80 * sum_r (m_r - m_0)^2), and uses it in place of the M1 SE where the interpolation is reliable.

Tables (the ADI reconstruction and the CDI both use *household* income, B19013; the plan text named the family-income table B19101, whose published
counterpart B19113 is not the median used - see OQ-A-M2-INCOME):
    MEDFI / Med_hhld_inc    B19001 (household income bins, cells 002-017)  vs published B19013_001
    MEDHV / Med_home_val    B25075 (value bins, 002-027)                    vs B25077_001
    MEDRNT / Med_gross_rent B25063 (cash-rent bins, 003-026)                vs B25064_001
    MEDMORT / Med_month_mort B25087 (with-a-mortgage bins, 003-019)         vs B25088_002

Where the interpolation is unreliable the block group keeps its M1 SE (and is labelled so): see `reliable`. Two variants:
* **M2-independent** (`m2ind`): median SEs replaced, medians still drawn independently of the other inputs (as in M1).
* **M2-joint** (`m2joint`): the interpolated median replicates enter the replicate covariance block with the other replicate inputs (same replicates r),
  so medians and the other inputs are drawn jointly through the Gaussian copula.
Per block group the cache holds aggregates and replicate deviations only; it lives under data/interim (gitignored) and is never committed.
"""

from __future__ import annotations

import io
import json
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from tractwise import paths
from tractwise.adi import mc, rep
from tractwise.adi import medians as M
from tractwise.adi import reconstruct as R
from tractwise.adi import spec as S

YEAR = 2024
ROOT = paths.INTERIM_DIR / "adi" / "m2"
STORES = paths.INTERIM_DIR / "adi" / "mc"
SEED = 20261228
N_HEAD = 5000
CUTS = {"adi": (80, 85, 90, 95), "cdi": (70, 80, 85, 90)}
PRIMARY = {"adi": (85, 90), "cdi": (80,)}


@dataclass(frozen=True)
class Med:
    key: str  # ADI input id
    cdi: str  # CDI component id
    table: str
    first: int
    last: int
    published: str  # published median cell
    label: str


MEDS = [
    Med("MEDFI", "Med_hhld_inc", "B19001", 2, 17, "B19013_001", "median household income"),
    Med("MEDHV", "Med_home_val", "B25075", 2, 27, "B25077_001", "median home value"),
    Med("MEDRNT", "Med_gross_rent", "B25063", 3, 26, "B25064_001", "median gross rent"),
    Med("MEDMORT", "Med_month_mort", "B25087", 3, 19, "B25088_002", "median monthly owner cost, with a mortgage"),
]
BY_KEY = {m.key: m for m in MEDS}
IDS = {"adi": [m.key for m in MEDS], "cdi": [m.cdi for m in MEDS]}

# Reliability rules (fixed from the interpolation-agreement diagnostics in the report, before any M2 ambiguity results were computed; see `reliable`)
MIN_TOTAL = 30.0  # minimum households/units in the distribution table (ACS estimate; below it the replicate medians are too coarse)
MAX_REL_GAP = 0.10  # |interpolated point median - published median| / published, above which the interpolation is considered unreliable for this block group
METHOD = "linear"  # linear | pareto (chosen by agreement with the published medians, report section 1)


# --------------------------------------------------------------------------------------------- interpolation
def bins_for(m: Med, year: int = YEAR) -> pd.DataFrame:
    from tractwise.acs.metadata import load_variables

    return M.bin_table(load_variables(year), m.table, m.first, m.last)


def interp(counts: np.ndarray, lo: np.ndarray, hi: np.ndarray, method: str = METHOD) -> tuple[np.ndarray, np.ndarray]:
    """Median per row of `counts` (n x k bins). Returns (median, median_in_open_top_bin). Rows without counts give NaN.

    linear: uniform within the bin containing the 50th percentile. pareto: Pareto density within that bin (fitted through the cumulative shares at the
    bin's two edges), falling back to linear for the first bin (lower edge 0) and where the upper cumulative share is 1."""
    counts = np.asarray(counts, float)
    n = len(counts)
    total = counts.sum(axis=1)
    half = total / 2.0
    cum = counts.cumsum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        idx = (cum >= half[:, None]).argmax(axis=1)
        r = np.arange(n)
        c_i = counts[r, idx]
        below = cum[r, idx] - c_i
        a, b = lo[idx], hi[idx]
        med = a + (half - below) / c_i * (b - a)
        if method == "pareto":
            fa, fb = below / total, cum[r, idx] / total
            theta = np.log((1 - fa) / (1 - fb)) / np.log(b / a)
            par = a * ((1 - fa) / 0.5) ** (1.0 / theta)
            ok = (a > 0) & np.isfinite(b) & (fb < 1) & np.isfinite(theta) & (theta > 0) & np.isfinite(par) & (par >= a) & (par <= b)
            med = np.where(ok, par, med)
    top = ~np.isfinite(hi[idx])
    med = np.where(top, np.nan, med)
    bad = (total <= 0) | ~np.isfinite(total)
    med[bad] = np.nan
    return med, top & ~bad


def _state_arrays(m: Med, state: str, year: int) -> tuple[pd.Index, np.ndarray]:
    """(geoids, counts array n x k x 81): estimate and the 80 replicates for the bin cells, from one state's replicate zip."""
    f = rep.bg_dir(year) / f"{m.table}_{state}.csv.zip"
    if not rep.available(m.table, state, year):
        return pd.Index([]), np.zeros((0, m.last - m.first + 1, 81))
    with zipfile.ZipFile(f) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        d = pd.read_csv(io.BytesIO(z.read(name)), dtype={"GEOID": str}, usecols=["GEOID", "ORDER", "ESTIMATE", *M.REPS], encoding="latin-1")
    d = d.dropna(subset=["GEOID"])
    d["GEOID"] = d["GEOID"].str[-12:]
    d["ORDER"] = d["ORDER"].astype(float).astype(int)
    d = d[(d["ORDER"] >= m.first) & (d["ORDER"] <= m.last)].sort_values(["GEOID", "ORDER"])
    k = m.last - m.first + 1
    g = d["GEOID"].to_numpy()
    uniq, start, cnt = np.unique(g, return_index=True, return_counts=True)
    if not (cnt == k).all():
        raise RuntimeError(f"{m.table} {state}: block groups with a missing bin row")
    vals = d[["ESTIMATE", *M.REPS]].to_numpy(float).reshape(len(uniq), k, 81)
    return pd.Index(uniq), vals


def compute_state(m: Med, state: str, year: int, method: str) -> dict:
    geoid, arr = _state_arrays(m, state, year)
    b = bins_for(m, year)
    lo, hi = b["lo"].to_numpy(), b["hi"].to_numpy()
    n = len(geoid)
    out = np.full((n, 81), np.nan, dtype=np.float64)
    top = np.zeros((n, 81), bool)
    for r in range(81):
        out[:, r], top[:, r] = interp(arr[:, :, r], lo, hi, method)
    return {"geoid": geoid.to_numpy().astype("U12"), "point": out[:, 0], "reps": out[:, 1:].astype(np.float32), "top_point": top[:, 0], "top_any_rep": top[:, 1:].any(axis=1),
            "n_total": arr[:, :, 0].sum(axis=1), "n_valid_rep": np.isfinite(out[:, 1:]).sum(axis=1)}


def cache_path(m: Med, year: int, method: str) -> Path:
    return ROOT / f"medrep_{m.key}_acs{year}_{method}.npz"


def national(m: Med, year: int = YEAR, method: str = METHOD, force: bool = False, log=print) -> dict:
    """National interpolated medians for one median (cached): geoid, point, reps (n x 80, float32), top flags, n_total."""
    f = cache_path(m, year, method)
    if f.is_file() and not force:
        z = np.load(f, allow_pickle=False)
        return {k: z[k] for k in z.files}
    ROOT.mkdir(parents=True, exist_ok=True)
    parts = []
    missing = []
    for s in rep.STATES:
        if not rep.available(m.table, s, year):
            missing.append(s)
            continue
        parts.append(compute_state(m, s, year, method))
    if missing:
        log(f"  WARNING: {m.table} files missing for states {missing}; those block groups keep M1")
    out = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    out["missing_states"] = np.array(missing, dtype="U2")
    np.savez(f, **out)
    return out


def summary_frame(m: Med, nat: dict) -> pd.DataFrame:
    """Per block group: interpolated point median, replicate SE (all 80 usable), n_total, top-bin flags."""
    reps, pt = nat["reps"].astype(np.float64), nat["point"]
    with np.errstate(invalid="ignore"):
        se = np.sqrt(4.0 / 80.0 * np.nansum((reps - pt[:, None]) ** 2, axis=1))
    ok = (nat["n_valid_rep"] == 80) & np.isfinite(pt)
    return pd.DataFrame({"interp": pt, "se_rep": np.where(ok, se, np.nan), "n_total": nat["n_total"], "top_point": nat["top_point"], "top_any_rep": nat["top_any_rep"],
                         "n_valid_rep": nat["n_valid_rep"]}, index=pd.Index(nat["geoid"], name="GEOID"))


def published(fr: R.Frames, m: Med) -> pd.DataFrame:
    """Published estimate and MOE (sentinels already NaN) of the median, all block groups."""
    return pd.DataFrame({"pub": fr.bg[m.published + "E"].astype(float).where(lambda s: s > 0), "moe": fr.bg[m.published + "M"].astype(float).where(lambda s: s > 0)})


def reliable(sm: pd.DataFrame, pub: pd.DataFrame, own_se_col: bool = True) -> pd.DataFrame:
    """Per block group reliability of the M2 SE and the reason it is not used. Rules (fixed before M2 ambiguity results were seen):
    (1) a published block-group median exists (otherwise the value is imputed from the tract/county and keeps its M1 SE: the replicate file describes the block group, not the tract);
    (2) the interpolated point median and all 80 replicate medians exist (none in the open top bin, which has no upper bound);
    (3) at least MIN_TOTAL units in the table; (4) |interpolated - published| / published <= MAX_REL_GAP; (5) replicate SE > 0."""
    j = sm.join(pub, how="right")
    gap = (j["interp"] - j["pub"]).abs() / j["pub"]
    reason = np.select([j["pub"].isna(), j["top_point"].fillna(False) | j["top_any_rep"].fillna(False), j["interp"].isna() | (j["n_valid_rep"].fillna(0) < 80), j["n_total"].fillna(0) < MIN_TOTAL,
                        gap > MAX_REL_GAP, ~(j["se_rep"] > 0)],
                       ["no published BG median (imputed)", "open top bin", "no replicate/interpolated median", "fewer than %d units" % MIN_TOTAL, "interpolation gap > %.0f%%" % (100 * MAX_REL_GAP),
                        "replicate SE = 0"], "")
    j["reason"] = reason
    j["usable"] = j["reason"] == ""
    j["gap"] = gap
    return j


def all_reliability(year: int = YEAR, method: str = METHOD) -> dict[str, pd.DataFrame]:
    fr = R.load_frames(year)
    out = {}
    for m in MEDS:
        out[m.key] = reliable(summary_frame(m, national(m, year, method)), published(fr, m))
    return out


# --------------------------------------------------------------------------------------------- diagnostics
def agreement_table(rel: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for m in MEDS:
        j = rel[m.key]
        have = j[j["pub"].notna() & j["interp"].notna()]
        e = have["pub"]
        relerr = (have["interp"] - e) / e
        ratio = (have["se_rep"] / (have["moe"] / 1.645)).replace([np.inf, -np.inf], np.nan).dropna()
        rows.append({"median": m.label, "table": m.table, "BGs with both": len(have), "corr (interp, published)": float(np.corrcoef(have["interp"], e)[0, 1]),
                     "median rel. error": float(relerr.median()), "median |rel. error|": float(relerr.abs().median()), "p90 |rel. error|": float(relerr.abs().quantile(0.9)),
                     "p99 |rel. error|": float(relerr.abs().quantile(0.99)), "share |rel. error| > 10%": float((relerr.abs() > MAX_REL_GAP).mean()),
                     "median SE ratio (M2/M1)": float(ratio.median()), "IQR of ratio": f"{ratio.quantile(.25):.2f}-{ratio.quantile(.75):.2f}", "share used by M2": float(j["usable"].mean())})
    return pd.DataFrame(rows)


def error_by_decile(rel: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for m in MEDS:
        j = rel[m.key]
        have = j[j["pub"].notna() & j["interp"].notna()].copy()
        have["dec"] = pd.qcut(have["pub"].rank(method="first"), 10, labels=[f"D{i}" for i in range(1, 11)])
        have["err"] = (have["interp"] - have["pub"]).abs() / have["pub"]
        have["ratio"] = have["se_rep"] / (have["moe"] / 1.645)
        g = have.groupby("dec", observed=True)
        t = pd.DataFrame({"median |rel. error|": g["err"].median(), "p90 |rel. error|": g["err"].quantile(0.9), "median SE ratio": g["ratio"].median()})
        t.columns = [f"{m.label}: {c}" for c in t.columns]
        rows.append(t)
    return pd.concat(rows, axis=1)


# --------------------------------------------------------------------------------------------- joint covariance (median replicates inside the copula block)
def _state_dev(kind: str, year: int, state: str) -> tuple[pd.Index, np.ndarray]:
    """(geoids, deviations n x pc x 80) of the derived replicate-covered inputs/components from their estimate, jointly over tables (as `rep._state_cov`)."""
    tabs = rep._stat_tables(kind, year)
    idx, parts = None, []
    for t in tabs:
        f_est, f_all = rep.replicate_pseudo_draws(kind, t, state, year)
        if idx is None:
            idx = f_est.index
        sel = pd.Index(f_est.index).get_indexer(idx)
        d = f_all - f_est.to_numpy()[:, :, None]
        d = np.where(sel[:, None, None] >= 0, d[np.clip(sel, 0, None)], np.nan)
        parts.append(np.nan_to_num(d))
    return idx, np.concatenate(parts, axis=1)


def joint_cov(kind: str, year: int = YEAR, method: str = METHOD, log=print) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """National (GEOIDs, covariances, ids) of the replicate-covered inputs plus the four interpolated medians, 4/80 * sum_r d_r d_r' (cached; the block
    of the original ids equals `rep.joint_cov`, which `check_joint_block` verifies)."""
    f = ROOT / f"m2_cov_{kind}_acs{year}_{method}.npz"
    ids = rep.covered_ids(kind, year) + IDS[kind]
    if f.is_file():
        z = np.load(f, allow_pickle=False)
        return z["geoid"], z["cov"], list(z["ids"])
    nat = {m.key: national(m, year, method) for m in MEDS}
    rows = {k: pd.Index(v["geoid"]) for k, v in nat.items()}
    g, c = [], []
    for s in rep.STATES:
        idx, d = _state_dev(kind, year, s)
        dm = np.zeros((len(idx), len(MEDS), 80))
        for q, m in enumerate(MEDS):
            pos = rows[m.key].get_indexer(idx.to_numpy().astype("U12"))
            ok = pos >= 0
            reps, pt = nat[m.key]["reps"], nat[m.key]["point"]
            dd = np.zeros((len(idx), 80))
            dd[ok] = reps[pos[ok]].astype(np.float64) - pt[pos[ok]][:, None]
            dm[:, q, :] = np.nan_to_num(dd)  # missing/undefined replicate medians: no deviation (those block groups are not "usable" and keep M1)
        dall = np.concatenate([d, dm], axis=1)
        cov = 4.0 / 80.0 * np.einsum("ikr,ilr->ikl", dall, dall)
        g.append(idx.to_numpy().astype("U12"))
        c.append(cov.astype(np.float32))
        log(f"  state {s}: {len(idx):,} block groups")
    geoid, cov = np.concatenate(g), np.concatenate(c)
    np.savez(f, geoid=geoid, cov=cov, ids=np.array(ids))
    return geoid, cov, ids


def check_joint_block(kind: str, year: int = YEAR, n_check: int = 20000) -> dict:
    """The original-ids block of the M2 joint covariance equals the cached A2 replicate covariance (same replicates, same code path)."""
    g1, c1, ids1 = rep.joint_cov(kind, year, log=lambda *_: None)
    g2, c2, ids2 = joint_cov(kind, year, log=lambda *_: None)
    if not (g1 == g2).all():
        pos = pd.Index(g2).get_indexer(g1)
        c2 = c2[pos]
    k = len(ids1)
    sel = np.linspace(0, len(g1) - 1, min(n_check, len(g1))).astype(int)
    a, b = c1[sel], c2[sel][:, :k, :k]
    return {"max_abs_diff": float(np.abs(a - b).max()), "max_abs": float(np.abs(a).max()), "n_checked": len(sel)}


# --------------------------------------------------------------------------------------------- specs and runs
@dataclass(frozen=True)
class Run:
    name: str
    kind: str  # adi | cdi
    variant: str  # m2ind | m2joint
    label: str


RUNS = {r.name: r for r in [
    Run("adi_m2joint", "adi", "m2joint", "ADI, M2-joint: interpolated median replicates inside the covariance block (covariance mode)"),
    Run("cdi_m2joint", "cdi", "m2joint", "CDI, M2-joint: interpolated median replicates inside the covariance block (covariance mode)"),
    Run("adi_m2ind", "adi", "m2ind", "ADI, M2-independent: replicate-based median SEs, medians drawn independently (covariance mode for the rest)"),
    Run("cdi_m2ind", "cdi", "m2ind", "CDI, M2-independent: replicate-based median SEs, medians drawn independently (covariance mode for the rest)"),
]}
M1 = {"adi": "adi_cov", "cdi": "cdi_cov"}  # A3 headline runs (M1)


def store_path(name: str, year: int = YEAR) -> Path:
    return STORES / f"m2_{name}_acs{year}"


def _base_spec(kind: str, year: int) -> tuple[mc.McSpec, pd.Series]:
    from tractwise.adi import a2
    from tractwise.adi.a1 import _cdi_frames

    if kind == "adi":
        fr = R.load_frames(year)
        spec = S.adi_spec(fr, a2.adi_variant(), rep.all_replicate_se("adi", year, log=lambda *_: None))
        return spec, R.reconstruct(fr, a2.adi_variant())["pct"]
    bg, tr, co, st = _cdi_frames(year)
    spec, out = S.cdi_spec(bg, tr, co, st, rep.all_replicate_se("cdi", year, log=lambda *_: None))
    return spec, out["rank"]


def build_spec(name: str, year: int = YEAR, method: str = METHOD) -> tuple[mc.McSpec, pd.Series, dict]:
    """(M2 spec with covariance attached, pipeline percentile for the zero-noise gate, info). Only the median SEs (and, for M2-joint, the covariance block) differ from M1."""
    r = RUNS[name]
    spec, ref = _base_spec(r.kind, year)
    m1 = {"mu": spec.mu.copy(), "w": spec.w.copy(), "Z": spec.Z.copy(), "weights": spec.weights.copy(), "se": spec.se.copy()}
    fr = R.load_frames(year)
    rel = {m.key: reliable(summary_frame(m, national(m, year, method)), published(fr, m)) for m in MEDS}
    info = {}
    for m in MEDS:
        col = m.key if r.kind == "adi" else m.cdi
        j = spec.cols.index(col)
        t = rel[m.key].reindex(spec.index)
        use = t["usable"].fillna(False).to_numpy(bool)
        old = np.asarray(spec.source[col], dtype=object)
        spec.se[use, j] = t.loc[use, "se_rep"].to_numpy(float)
        new = np.where(use, "M2 replicate", np.char.add(np.char.add(old.astype(str), "; M2 not used: "), t["reason"].fillna("not in replicate file").to_numpy(str)))
        spec.source[col] = new.astype(object)
        info[col] = {"n_scored": int(spec.m), "n_m2": int(use.sum()), "n_fallback": int((~use).sum())}
    spec.name = f"{r.kind}_{r.variant}"
    spec.meta = {**spec.meta, "m2": r.variant, "m2_method": method, "m2_min_total": MIN_TOTAL, "m2_max_rel_gap": MAX_REL_GAP}
    # the point estimates, shrinkage weights, tract references and score weights are untouched (only the noise changes)
    for k in ("mu", "w", "Z", "weights"):
        if not np.array_equal(getattr(spec, k), m1[k]):
            raise RuntimeError(f"GATE FAILED: M2 changed {k}")
    kind = r.kind
    if r.variant == "m2joint":
        g, c, ids = joint_cov(kind, year, method, log=lambda *_: None)
        S.attach_cov(spec, g, c, ids, usable_sources=("replicate", "M2 replicate"))
    else:
        S.attach_cov(spec, *rep.joint_cov(kind, year, log=lambda *_: None))
    return spec, ref, info


def _free_gb(path: Path = paths.ROOT) -> float:
    import shutil

    return shutil.disk_usage(path).free / 1e9


def static_frame(spec: mc.McSpec) -> pd.DataFrame:
    df = pd.DataFrame({"pct_pt": mc.point_pct(spec)}, index=pd.Index(spec.index, name="GEOID"))
    ids = IDS["cdi" if "Med_hhld_inc" in spec.cols else "adi"]
    for col in ids:
        df["m2_" + col] = np.asarray(spec.source[col]) == "M2 replicate"
    return df


def run_one(name: str, year: int = YEAR, n: int = N_HEAD, force: bool = False, log=print) -> dict:
    from tractwise.adi import a3

    ROOT.mkdir(parents=True, exist_ok=True)
    store = store_path(name, year)
    r = RUNS[name]
    spec, ref, info = build_spec(name, year)
    gate = a3.gate_zero_noise(spec, ref)
    need = n * spec.m / 1e9 + 2.0
    if _free_gb() < need:
        raise RuntimeError(f"GATE FAILED: only {_free_gb():.1f} GB free, need about {need:.1f} GB for {name}")
    meta_f = store / "meta.json"
    if meta_f.is_file() and not force:
        m = json.loads(meta_f.read_text())
        if m.get("fingerprint") == spec.fingerprint() and m.get("n_draws") == n and m.get("seed") == SEED and m.get("cov") is True:
            log(f"[{name}] already complete (fingerprint {m['fingerprint']}), skipped")
            static_frame(spec).to_parquet(ROOT / f"static_{name}.parquet")
            return {"name": name, "skipped": True}
    if store.exists():  # an incomplete store (no meta.json) is deleted, not resumed
        import shutil

        shutil.rmtree(store)
    spec.meta = {**spec.meta, "m2_run": name, "label": r.label, "git_head": a3.git_head(), "zero_noise_gate": gate, "m2_counts": info}
    log(f"[{name}] {r.label}: {spec.m:,} block groups, N={n}, seed={SEED}, free disk {_free_gb():.0f} GB")
    t0 = time.time()
    mc.run(spec, store, n, SEED, cov=True, n_jobs=6, log=log)
    dt = time.time() - t0
    static_frame(spec).to_parquet(ROOT / f"static_{name}.parquet")
    mm = json.loads(meta_f.read_text())
    rec = {"seconds": round(dt, 1), "minutes": round(dt / 60, 2), "n_draws": n, "n_scored": spec.m, "fingerprint": spec.fingerprint(), "seed": SEED, "store_MB": round((store / "pct.npy").stat().st_size / 1e6, 1),
           "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "git_head": a3.git_head(), "created": mm.get("created"), "counts": info}
    t = json.loads((ROOT / "timings.json").read_text()) if (ROOT / "timings.json").is_file() else {}
    t[name] = rec
    (ROOT / "timings.json").write_text(json.dumps(t, indent=1))
    log(f"[{name}] done in {dt / 60:.1f} min")
    return rec


def summarize_run(name: str, year: int = YEAR, force: bool = False) -> pd.DataFrame:
    f = ROOT / f"summary_{name}.parquet"
    if f.is_file() and not force:
        return pd.read_parquet(f)
    r = RUNS[name]
    summ = mc.summarize(store_path(name, year), CUTS[r.kind], strict=(r.kind == "cdi"), block=10000).join(pd.read_parquet(ROOT / f"static_{name}.parquet"))
    summ.to_parquet(f)
    return summ


def run_all(year: int = YEAR, only: list[str] | None = None, n: int = N_HEAD, log=print) -> dict:
    t0 = time.time()
    # interpolated medians (all four, both methods for the method comparison), reliability, joint covariance blocks
    for method in ("linear", "pareto"):
        for m in MEDS:
            national(m, year, method, log=log)
    log(f"medians cached ({time.time() - t0:.0f}s)")
    for kind in ("adi", "cdi"):
        joint_cov(kind, year, log=lambda *_: None)
        chk = check_joint_block(kind, year)
        log(f"[{kind}] joint block check: max |diff| {chk['max_abs_diff']:.3g} of max |cov| {chk['max_abs']:.3g}")
        if chk["max_abs_diff"] > 1e-4 * max(chk["max_abs"], 1.0):
            raise RuntimeError(f"GATE FAILED: M2 joint covariance block does not reproduce the A2 covariance ({chk})")
    out = {}
    for name in only or list(RUNS):
        out[name] = run_one(name, year, n, log=log)
        summarize_run(name, year)
    log(f"M2 stage 1 total wall-clock {(time.time() - t0) / 60:.1f} min")
    return out


# --------------------------------------------------------------------------------------------- SE comparison (M1 vs M2) on the scored block groups
def se_table(kind: str, year: int = YEAR, method: str = METHOD, force: bool = False) -> pd.DataFrame:
    """Per scored block group and median: M1 SE (published MOE / 1.645, CV-imputed, or the tract/county SE), M1 source, M2 SE (if usable), reason if not, and the median value."""
    f = ROOT / f"setable_{kind}_acs{year}_{method}.parquet"
    if f.is_file() and not force:
        return pd.read_parquet(f)
    spec, _ = _base_spec(kind, year)
    fr = R.load_frames(year)
    cols = {}
    for m in MEDS:
        col = m.key if kind == "adi" else m.cdi
        j = spec.cols.index(col)
        t = reliable(summary_frame(m, national(m, year, method)), published(fr, m)).reindex(spec.index)
        cols[f"{m.key}|value"] = spec.mu[:, j]
        cols[f"{m.key}|se_m1"] = spec.se[:, j]
        cols[f"{m.key}|w"] = spec.w[:, j]
        cols[f"{m.key}|src_m1"] = np.asarray(spec.source[col], dtype=object)
        cols[f"{m.key}|usable"] = t["usable"].fillna(False).to_numpy(bool)
        cols[f"{m.key}|reason"] = t["reason"].fillna("not in replicate file").to_numpy(object)
        cols[f"{m.key}|se_m2"] = np.where(cols[f"{m.key}|usable"], t["se_rep"].to_numpy(float), np.nan)
    out = pd.DataFrame(cols, index=pd.Index(spec.index, name="GEOID"))
    out.to_parquet(f)
    return out


def se_ratio_summary(tab: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for kind, t in tab.items():
        for m in MEDS:
            u = t[t[f"{m.key}|usable"]]
            r = (u[f"{m.key}|se_m2"] / u[f"{m.key}|se_m1"]).replace([np.inf, -np.inf], np.nan).dropna()
            rows.append({"index": kind.upper(), "input": m.label, "scored BGs": len(t), "M2 used (%)": 100 * len(u) / len(t), "M2/M1 SE ratio, 5th pct": r.quantile(.05), "25th": r.quantile(.25),
                         "50th (median)": r.median(), "75th": r.quantile(.75), "95th": r.quantile(.95), "share M2 > M1 (%)": 100 * (r > 1).mean()})
    return pd.DataFrame(rows)


def fallback_reasons(tab: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for kind, t in tab.items():
        for m in MEDS:
            vc = t[f"{m.key}|reason"].replace("", "M2 used").value_counts()
            for k, v in vc.items():
                rows.append({"index": kind.upper(), "median": m.label, "status": k, "scored BGs": int(v), "share (%)": 100 * v / len(t)})
    return pd.DataFrame(rows)


def ratio_by_m1_source(tab: pd.DataFrame) -> pd.DataFrame:
    """M2/M1 SE ratio where M2 is used, by the way M1's SE was obtained (published MOE vs CV-imputed MOE-less values)."""
    rows = []
    for m in MEDS:
        u = tab[tab[f"{m.key}|usable"]].copy()
        u["ratio"] = u[f"{m.key}|se_m2"] / u[f"{m.key}|se_m1"]
        for s, g in u.groupby(u[f"{m.key}|src_m1"].str.split(";").str[0]):
            rows.append({"median": m.label, "M1 SE source": s, "BGs": len(g), "median ratio": g["ratio"].median(), "25th": g["ratio"].quantile(.25), "75th": g["ratio"].quantile(.75)})
    return pd.DataFrame(rows)


def ratio_by_homeownership(tab: pd.DataFrame, cov: pd.DataFrame) -> pd.DataFrame:
    dec = pd.qcut(cov["own_share"].reindex(tab.index).rank(method="first"), 10, labels=[f"D{i}" for i in range(1, 11)])
    out = {}
    for m in MEDS:
        u = tab[f"{m.key}|usable"]
        ratio = (tab[f"{m.key}|se_m2"] / tab[f"{m.key}|se_m1"]).where(u)
        out[f"{m.label}: median ratio"] = ratio.groupby(dec, observed=True).median()
        out[f"{m.label}: M2 used (%)"] = 100 * u.groupby(dec, observed=True).mean()
    t = pd.DataFrame(out)
    t.index.name = "homeownership decile (D1 = lowest)"
    return t


# --------------------------------------------------------------------------------------------- M1 vs M2 comparison
MATERIAL_REL = 0.10  # ambiguous count differs by more than this fraction at a primary cutoff ...
MATERIAL_BG = 0.01  # ... or more than this share of scored block groups has |delta p_above| >= 0.2 (verdict rules fixed before the M2 results were read)


def load_all() -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    from tractwise.adi import a3

    summ = {"adi_m1": pd.read_parquet(a3.ROOT / "summary_adi_cov.parquet"), "cdi_m1": pd.read_parquet(a3.ROOT / "summary_cdi_cov.parquet")}
    for n in RUNS:
        if (ROOT / f"summary_{n}.parquet").is_file():
            summ[n] = pd.read_parquet(ROOT / f"summary_{n}.parquet")
    return summ, a3.load_covariates()


def _variants(kind: str) -> list[tuple[str, str]]:
    return [(f"{kind}_m1", "M1 (headline, published MOE)"), (f"{kind}_m2ind", "M2-independent"), (f"{kind}_m2joint", "M2-joint")]


def comparison_table(summ: dict, cov: pd.DataFrame, weight: str | None = None) -> pd.DataFrame:
    from tractwise.adi import a3

    rows = []
    for kind in ("adi", "cdi"):
        for nm, lab in _variants(kind):
            if nm not in summ:
                continue
            s = summ[nm]
            w = cov[weight].reindex(s.index).to_numpy() if weight else None
            for c in CUTS[kind]:
                m = a3.class_metrics(s[f"p_above{c}"], a3.point_class(s, kind, c), width=(s["q975"] - s["q025"]).to_numpy(), weight=w)
                rows.append({"index": kind.upper(), "variant": lab, "cutoff": f"{'>' if kind == 'cdi' else '>='}{c}", "c": c, "primary": c in PRIMARY[kind], **m})
    return pd.DataFrame(rows)


def p_difference(summ: dict) -> pd.DataFrame:
    """Per-block-group differences in p_above between M1 and each M2 variant at the cutoffs (aggregates only)."""
    rows = []
    for kind in ("adi", "cdi"):
        if f"{kind}_m1" not in summ:
            continue
        m1 = summ[f"{kind}_m1"]
        for nm, lab in _variants(kind)[1:]:
            if nm not in summ:
                continue
            s = summ[nm].reindex(m1.index)
            for c in CUTS[kind]:
                a, b = m1[f"p_above{c}"].to_numpy(), s[f"p_above{c}"].to_numpy()
                d = b - a
                amb1, amb2 = (a >= .2) & (a <= .8), (b >= .2) & (b <= .8)
                rows.append({"index": kind.upper(), "variant": lab, "cutoff": f"{'>' if kind == 'cdi' else '>='}{c}", "c": c, "primary": c in PRIMARY[kind], "corr(p_M1, p_M2)": float(np.corrcoef(a, b)[0, 1]),
                             "mean |dp|": float(np.abs(d).mean()), "mean dp": float(d.mean()), "99th pct |dp|": float(np.quantile(np.abs(d), .99)), "max |dp|": float(np.abs(d).max()),
                             "BGs |dp| >= 0.1": int((np.abs(d) >= .1).sum()), "BGs |dp| >= 0.2": int((np.abs(d) >= .2).sum()), "share |dp| >= 0.2 (%)": 100 * float((np.abs(d) >= .2).mean()),
                             "ambiguous in both": int((amb1 & amb2).sum()), "ambiguous only in M1": int((amb1 & ~amb2).sum()), "ambiguous only in M2": int((~amb1 & amb2).sum()),
                             "modal class differs": int(((a > .5) != (b > .5)).sum())})
    return pd.DataFrame(rows)


def materiality(cmp: pd.DataFrame, diff: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for kind in ("ADI", "CDI"):
        for lab in ("M2-independent", "M2-joint"):
            for c in PRIMARY[kind.lower()]:
                a = cmp[(cmp["index"] == kind) & (cmp["c"] == c) & cmp["variant"].str.startswith("M1")]["ambiguous_0.2-0.8"]
                b = cmp[(cmp["index"] == kind) & (cmp["c"] == c) & (cmp["variant"] == lab)]["ambiguous_0.2-0.8"]
                d = diff[(diff["index"] == kind) & (diff["c"] == c) & (diff["variant"] == lab)]
                if a.empty or b.empty or d.empty:
                    continue
                rel = float(b.iloc[0] / a.iloc[0] - 1)
                sh = float(d["share |dp| >= 0.2 (%)"].iloc[0]) / 100
                rows.append({"index": kind, "variant": lab, "cutoff": f"{'>' if kind == 'CDI' else '>='}{c}", "ambiguous M1": int(a.iloc[0]), "ambiguous M2": int(b.iloc[0]), "relative change": rel, "share |dp| >= 0.2": sh,
                             "material?": "yes" if (abs(rel) > MATERIAL_REL or sh > MATERIAL_BG) else "no"})
    return pd.DataFrame(rows)


def by_homeownership(summ: dict, cov: pd.DataFrame, kind: str, c: int) -> pd.DataFrame:
    from tractwise.adi import a3

    dec = a3.decile_labels(cov["own_share"].dropna())
    out = {}
    for nm, lab in _variants(kind):
        if nm not in summ:
            continue
        s = summ[nm]
        p = s[f"p_above{c}"]
        amb = ((p >= .2) & (p <= .8)).astype(float)
        out[f"{lab}: ambiguous (%)"] = 100 * amb.groupby(dec.reindex(s.index), observed=True).mean()
    t = pd.DataFrame(out)
    t["BGs"] = dec.reindex(summ[f"{kind}_m1"].index).value_counts().sort_index()
    t.index.name = "homeownership decile (D1 = lowest)"
    return t


def by_m2_status(summ: dict, tab: dict, kind: str, c: int) -> pd.DataFrame:
    """Ambiguity rate (M1 vs M2) by whether M2 replaced the SE of all four medians, some, or none (the rest keep M1)."""
    t = tab[kind]
    n_used = sum(t[f"{m.key}|usable"].astype(int) for m in MEDS)
    grp = pd.Series(np.select([n_used == 4, n_used == 0], ["M2 used for all four medians", "M2 used for none (all M1)"], "M2 used for 1-3 medians"), index=t.index)
    rows = []
    for g, idx in grp.groupby(grp).groups.items():
        r = {"group": g, "BGs": len(idx)}
        for nm, lab in _variants(kind):
            if nm in summ:
                p = summ[nm].reindex(idx)[f"p_above{c}"]
                r[f"{lab}: ambiguous (%)"] = 100 * ((p >= .2) & (p <= .8)).mean()
        rows.append(r)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------------------- effect on the score SD (delta method)
def delta_sd(spec: mc.McSpec) -> np.ndarray:
    """Delta-method SD of the (pre-percentile) score implied by the spec's noise model: independent columns plus the joint (covariance) block."""
    xfin = spec.w * spec.mu + (1.0 - spec.w) * spec.Z
    scale = np.ones_like(xfin)
    for c in spec.log_cols:
        scale[:, c] = 1.0 / np.maximum(xfin[:, c], 1e-9)
    g = spec.weights[None, :] * scale * spec.w
    se = spec.se_ind if spec.cov_A is not None else spec.se
    var = ((g * se) ** 2).sum(1)
    if spec.cov_A is not None:
        t = np.einsum("mk,mkl->ml", g[:, spec.cov_cols], spec.cov_A.astype(np.float64))
        var = var + (t**2).sum(1)
    return np.sqrt(var)


def score_sd_table(kind: str, year: int = YEAR, force: bool = False) -> pd.DataFrame:
    """Per scored block group delta-method score SD under M1, M2-independent and M2-joint (cached; not committed)."""
    from tractwise.adi import a3

    f = ROOT / f"scoresd_{kind}_acs{year}.parquet"
    if f.is_file() and not force:
        return pd.read_parquet(f)
    s1, _ = a3.build_spec(M1[kind], year)
    out = {"M1": delta_sd(s1)}
    idx = s1.index
    del s1
    for v in ("m2ind", "m2joint"):
        sp, _, _ = build_spec(f"{kind}_{v}", year)
        out[v] = delta_sd(sp)
        if not np.array_equal(sp.index, idx):
            raise RuntimeError("scored sets differ between M1 and M2")
        del sp
    df = pd.DataFrame(out, index=pd.Index(idx, name="GEOID"))
    df.to_parquet(f)
    return df


def score_sd_summary(sd: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for kind, t in sd.items():
        for lab, a, b in (("M2-independent / M1", "m2ind", "M1"), ("M2-joint / M2-independent", "m2joint", "m2ind"), ("M2-joint / M1", "m2joint", "M1")):
            r = (t[a] / t[b]).replace([np.inf, -np.inf], np.nan).dropna()
            rows.append({"index": kind.upper(), "ratio of delta-method score SD": lab, "5th pct": r.quantile(.05), "25th": r.quantile(.25), "50th (median)": r.median(), "75th": r.quantile(.75), "95th": r.quantile(.95)})
    return pd.DataFrame(rows)


def mc_sd_summary(summ: dict) -> pd.DataFrame:
    """Monte Carlo SD of the percentile (per block group) under M1 / M2-independent / M2-joint: means and block-group ratio quantiles."""
    rows = []
    for kind in ("adi", "cdi"):
        a, b, c = (summ[f"{kind}_{v}"] for v in ("m1", "m2ind", "m2joint"))
        r1, r2 = (b["sd"] / a["sd"]).dropna(), (c["sd"] / b["sd"]).dropna()
        rows.append({"index": kind.upper(), "mean SD of percentile: M1": a["sd"].mean(), "M2-independent": b["sd"].mean(), "M2-joint": c["sd"].mean(), "median BG ratio M2-ind / M1": r1.median(),
                     "median BG ratio M2-joint / M2-ind": r2.median(), "5th pct (joint / ind)": r2.quantile(.05), "95th pct (joint / ind)": r2.quantile(.95)})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------------------- report
def method_comparison(year: int = YEAR) -> pd.DataFrame:
    fr = R.load_frames(year)
    rows = []
    for m in MEDS:
        for method in ("linear", "pareto"):
            j = reliable(summary_frame(m, national(m, year, method)), published(fr, m))
            h = j[j["pub"].notna() & j["interp"].notna()]
            e = (h["interp"] - h["pub"]) / h["pub"]
            rows.append({"median": m.label, "method": method, "BGs": len(h), "median rel. error (bias)": float(e.median()), "median |rel. error|": float(e.abs().median()), "p90 |rel. error|": float(e.abs().quantile(.9)),
                         "share |rel. error| > 10%": float((e.abs() > MAX_REL_GAP).mean())})
    return pd.DataFrame(rows)


def build_report(year: int = YEAR) -> str:  # noqa: C901
    from tractwise.adi import a3
    from tractwise.adi.a3 import _tab

    summ, cov = load_all()
    for n in RUNS:
        if n not in summ:
            raise RuntimeError(f"missing summary for {n}: run `tractwise adi m2-run` first")
    tim = json.loads((ROOT / "timings.json").read_text())
    rel = all_reliability(year)
    tab = {k: se_table(k, year) for k in ("adi", "cdi")}
    cmp = comparison_table(summ, cov)
    cmp_pop, cmp_65 = comparison_table(summ, cov, "pop"), comparison_table(summ, cov, "pop65")
    diff = p_difference(summ)
    mat = materiality(cmp, diff)
    chk = {k: check_joint_block(k, year) for k in ("adi", "cdi")}
    L: list[str] = []
    a = L.append
    fidelity = a3.FIDELITY
    a("# A4 / M2 - replicate-based median standard errors versus the published-MOE headline (M1)\n")
    a("*Generated by `tractwise adi m2-report` (edit `src/tractwise/adi/m2.py`, not this file) from the cached outputs of `tractwise adi m2-run`. Aggregates and tables from our reconstruction only: Neighborhood Atlas values are never reproduced, and per-block-group outputs stay in the gitignored `data/` tree. "
      f"ACS 2020-2024, seed {SEED}, N = {N_HEAD:,} draws per run, covariance mode (A3 headline settings); M1 = the A3 headline runs `adi_cov` / `cdi_cov` (unchanged).*\n")
    a(f"> **ADI fidelity statement (applies to every ADI number below):** {fidelity}. CDI = computed with the CMS-published SAS logic (no official file for this vintage). Ambiguous does not mean wrong: it means the classification would flip in 20-80% of ACS samples under the stated assumptions.\n")

    # ---- 0 result
    a("## 0. Result\n")

    def pick(kind, c, variant, col):
        r = cmp[(cmp["index"] == kind) & (cmp["c"] == c) & (cmp["variant"].str.startswith(variant))]
        return r[col].iloc[0]

    for kind, c in (("ADI", 85), ("ADI", 90), ("CDI", 80)):
        op = ">" if kind == "CDI" else ">="
        a(f"* **{kind} {op}{c}:** ambiguous (0.2-0.8) M1 {pick(kind, c, 'M1', 'ambiguous_0.2-0.8'):,} / M2-independent {pick(kind, c, 'M2-independent', 'ambiguous_0.2-0.8'):,} / M2-joint {pick(kind, c, 'M2-joint', 'ambiguous_0.2-0.8'):,}; "
          f"expected misclassifications M1 {pick(kind, c, 'M1', 'exp_misclass_sym'):,.0f} / {pick(kind, c, 'M2-independent', 'exp_misclass_sym'):,.0f} / {pick(kind, c, 'M2-joint', 'exp_misclass_sym'):,.0f}.")
    n_mat = int((mat["material?"] == "yes").sum())
    a(f"* **Materiality rule** (fixed in code before the M2 results were read): material if the ambiguous count at a primary cutoff changes by more than {MATERIAL_REL:.0%} or more than {MATERIAL_BG:.0%} of scored block groups have |change in p_above| >= 0.2. "
      f"Result: {n_mat} of {len(mat)} index x variant x cutoff comparisons are material (section 6).")
    a("* M2 uses a replicate-based SE for each median only where the bin interpolation is reliable (section 3); elsewhere the block group keeps its M1 SE and is labelled so.")
    tt = {k: v for k, v in tim.items()}
    a("* Wall-clock (stage 1): " + "; ".join(f"{k} {v['minutes']:.1f} min" for k, v in tt.items()) + ".\n")

    # ---- 1 definition
    a("## 1. What M2 is\n")
    a("The ADI score is unstandardized, so its variance is carried by the dollar medians (A0/A3). They have no block-group replicate table, so M1 (the headline) takes their SE from the published MOE / 1.645. "
      "M2 recomputes each median from the published bin counts of the matching distribution table on each of the 80 variance replicates and takes the Census successive-difference SE, sqrt(4/80 * sum_r (m_r - m_0)^2).\n")
    a(_tab(pd.DataFrame([{"median (ADI input / CDI component)": f"{m.label} ({m.key} / {m.cdi})", "bin table (cells)": f"{m.table} ({m.first:03d}-{m.last:03d})", "published median compared": m.published} for m in MEDS])) + "\n")
    a("* **Household, not family, income.** The reconstruction and the CDI use household income (B19013; A0 selected it). The plan text named B19101 (family income bins), whose published counterpart B19113 is not the median in the score, so the bin table is B19001 (household income). The A0 Delaware test of B19101 is superseded (OQ-A-M2-INCOME; Amendment 3).")
    a(f"* **Interpolation method:** `{METHOD}` (section 2 compares linear and Pareto against the published medians; the choice is made on agreement with the published medians only).")
    a("* **Two variants.** *M2-independent* replaces the median SEs and draws the medians independently of the other inputs, exactly as in M1 (the other inputs stay in covariance mode). *M2-joint* puts the four interpolated median replicate series into the same replicate covariance block as the other replicate-covered inputs "
      "(12 + 4 for the ADI, 11 + 4 for the CDI; same replicates r), so medians and the other inputs are drawn jointly through the Gaussian copula. Where a median is not usable the block group keeps its M1 SE and is drawn independently for that median.")
    a("* **What does not change:** point estimates (the published medians), shrinkage weights (which come from the published MOE: pipeline-defined), tract reference values, score weights, scored set, seed and draw count. Only the noise differs. Zero-noise equality with the pipeline is re-checked for every run.\n")

    # ---- 2 interpolation fidelity
    a("## 2. How well does the bin interpolation reproduce the published medians? (national, block groups with a published median)\n")
    ag = agreement_table(rel)
    a(_tab(ag, {"corr (interp, published)": 4, "median rel. error": 4, "median |rel. error|": 4, "p90 |rel. error|": 4, "p99 |rel. error|": 4, "share |rel. error| > 10%": 4, "share used by M2": 3}) + "\n")
    a("Linear versus Pareto interpolation within the median bin:\n")
    a(_tab(method_comparison(year), {"median rel. error (bias)": 4, "median |rel. error|": 4, "p90 |rel. error|": 4, "share |rel. error| > 10%": 4}) + "\n")
    a("Relative error by decile of the published median (D1 = lowest value):\n")
    a(_tab(error_by_decile(rel), 4, index=True) + "\n")
    a("The housing medians are reproduced almost exactly (the Census appears to compute them by interpolating the same distributions; not verified against Census documentation). Household income is reproduced to a few percent (the published median is computed with information the table bins do not carry), so for income the replicate SE is an SE of the *interpolated* median.\n")

    # ---- 3 reliability
    a("## 3. When is the interpolation not used (fallback to M1, labelled)\n")
    a(f"Rules (fixed from the section 2 diagnostics before any M2 ambiguity result was computed): M2 is used for a block group's median only if (1) the block group has a published median (otherwise its value is imputed from the tract or county and keeps that geography's M1 SE; for household income and home value a missing published median is the Census's top-coded 'median in the open-ended bin' code); "
      f"(2) the interpolated point median and all 80 replicate medians exist (none in the open top bin: income $200,000+, value $2,000,000+, rent $3,500+, owner cost $4,000+; for a block group with a published median this means that some replicate, not the estimate, falls in the open bin); (3) at least {MIN_TOTAL:.0f} units in the table; "
      f"(4) |interpolated - published| / published <= {MAX_REL_GAP:.0%}; (5) replicate SE > 0. Reasons for the scored block groups:\n")
    fb = fallback_reasons(tab)
    piv = fb.pivot_table(index=["index", "median"], columns="status", values="scored BGs", fill_value=0)
    a(_tab(piv, 0, index=True) + "\n")

    # ---- 4 SE comparison
    a("## 4. M2 versus M1 standard errors (scored block groups where M2 is used)\n")
    a(_tab(se_ratio_summary(tab), {"M2 used (%)": 1, "M2/M1 SE ratio, 5th pct": 3, "25th": 3, "50th (median)": 3, "75th": 3, "95th": 3, "share M2 > M1 (%)": 1}) + "\n")
    a("By how M1 obtained its SE (CV imputed = published estimate without a usable MOE; the M1 SE there is borrowed from block groups with similar estimates):\n")
    a(_tab(ratio_by_m1_source(tab["adi"]), {"median ratio": 3, "25th": 3, "75th": 3}) + "\n")
    a("By homeownership decile of the block group (ADI scored set; D1 = lowest owner-occupied share):\n")
    a(_tab(ratio_by_homeownership(tab["adi"], cov), 2, index=True) + "\n")

    # ---- 5 gates
    a("## 5. Gates and run bookkeeping\n")
    zg = {n: tim[n] for n in tim}
    a(_tab(pd.DataFrame([{"run": n, "description": RUNS[n].label, "scored BGs": v["n_scored"], "draws": v["n_draws"], "seed": str(v["seed"]), "spec fingerprint": v["fingerprint"], "wall-clock (min)": v["minutes"], "store (MB)": round(v["store_MB"]), "git HEAD at run": v["git_head"]}
                         for n, v in zg.items()]), {"wall-clock (min)": 1}) + "\n")
    a("Zero-noise percentile equals the pipeline's percentile for every scored block group in every run (checked before the draws; the run aborts otherwise), and mu, shrinkage weights, tract references and score weights are bit-identical to M1 (checked at spec build). "
      f"The A2 replicate covariance is reproduced by the M2 joint covariance block: ADI max |difference| {chk['adi']['max_abs_diff']:.2g} (max |cov| {chk['adi']['max_abs']:.2g}), CDI {chk['cdi']['max_abs_diff']:.2g} ({chk['cdi']['max_abs']:.2g}). "
      f"Maximum Monte Carlo SE of any p_above at N = {N_HEAD:,}: {cmp['max_mc_se_p'].max():.4f} (worst case 0.0071).\n")

    # ---- 6 headline
    a("## 6. Headline comparison: M1 versus M2 (block-group counts)\n")
    show = cmp[["index", "variant", "cutoff", "n", "flagged_point", "ambiguous_0.2-0.8", "ambiguous_0.1-0.9", "exp_misclass_sym", "exp_misclass_vs_point", "modal_differs_from_point", "mean_width_95", "primary"]].copy()
    show["% ambiguous"] = 100 * cmp["ambiguous_0.2-0.8"] / cmp["n"]
    show = show[["index", "variant", "cutoff", "n", "flagged_point", "ambiguous_0.2-0.8", "% ambiguous", "ambiguous_0.1-0.9", "exp_misclass_sym", "exp_misclass_vs_point", "modal_differs_from_point", "mean_width_95", "primary"]]
    show.columns = ["index", "variant", "cutoff", "scored BGs", "flagged at point estimate", "ambiguous (0.2-0.8)", "% ambiguous", "ambiguous (0.1-0.9)", "expected misclass. (sum min(p,1-p))", "expected misclass. vs point class",
                    "modal class differs from point class", "mean 95% width (pct pts)", "primary cutoff"]
    show["primary cutoff"] = show["primary cutoff"].map({True: "yes", False: ""})
    a(_tab(show, {"% ambiguous": 2, "mean 95% width (pct pts)": 2}) + "\n")
    sdt = {k: score_sd_table(k, year) for k in ("adi", "cdi")}
    a("Effect of the SE assumptions on the score SD (delta method, per scored block group; ratio quantiles). M2-independent changes only the four median SEs; M2-joint adds the correlation between the median replicates and the other replicate inputs:\n")
    a(_tab(score_sd_summary(sdt), 3) + "\n")
    a("The same from the Monte Carlo draws (SD of the national percentile per block group, percentile points):\n")
    a(_tab(mc_sd_summary(summ), 3) + "\n")
    a("Per-block-group differences in `p_above` between M1 and each M2 variant (aggregates; the same block groups, the same seed; the largest single-block-group differences come from block groups whose M1 SE was borrowed because the published MOE is missing, section 4):\n")
    d2 = diff.drop(columns=["c", "primary"])
    a(_tab(d2, {"corr(p_M1, p_M2)": 4, "mean |dp|": 4, "mean dp": 4, "99th pct |dp|": 3, "max |dp|": 3, "share |dp| >= 0.2 (%)": 3}) + "\n")
    a("Materiality at the primary cutoffs:\n")
    a(_tab(mat, {"relative change": 3, "share |dp| >= 0.2": 4}) + "\n")

    # ---- 7 population-weighted
    a("## 7. Population-weighted versions (ACS total population and population 65+, persons in millions; stand-ins for beneficiaries)\n")
    for lab, pc in (("ACS total population", cmp_pop), ("ACS population 65+", cmp_65)):
        t = pc[pc["primary"]][["index", "variant", "cutoff", "pop_total", "pop_flagged_point", "pop_ambiguous_0.2-0.8", "pop_ambiguous_0.1-0.9", "pop_exp_misclass_sym", "pop_exp_misclass_vs_point"]].copy()
        for c in t.columns[3:]:
            t[c] = t[c] / 1e6
        t["% of population ambiguous (0.2-0.8)"] = 100 * t["pop_ambiguous_0.2-0.8"] / t["pop_total"]
        t.columns = ["index", "variant", "cutoff", "population in scored BGs (M)", "flagged at point estimate (M)", "ambiguous 0.2-0.8 (M)", "ambiguous 0.1-0.9 (M)", "expected misclassified (M)", "expected misclass. vs point class (M)", "% ambiguous (0.2-0.8)"]
        a(f"**{lab}**\n")
        a(_tab(t, 3) + "\n")

    # ---- 8 breakdowns
    a("## 8. Where does the choice of SE matter? Ambiguity share by homeownership decile and by M2 coverage\n")
    for kind, c in (("adi", 85), ("adi", 90), ("cdi", 80)):
        op = ">" if kind == "cdi" else ">="
        a(f"**{kind.upper()} {op}{c}** (ambiguous 0.2-0.8, % of block groups in the decile" + ("; ADI fidelity statement applies" if kind == "adi" else "") + ")\n")
        a(_tab(by_homeownership(summ, cov, kind, c), 2, index=True) + "\n")
        a(_tab(by_m2_status(summ, tab, kind, c), 2) + "\n")

    # ---- 9 conditional statements
    a("## 9. How to state the results (plan section 4: M1-M2 range and conditional claims)\n")
    rng = []
    for kind, c in (("ADI", 85), ("ADI", 90), ("CDI", 80)):
        vals = [int(pick(kind, c, v, "ambiguous_0.2-0.8")) for v in ("M1", "M2-independent", "M2-joint")]
        ev = [float(pick(kind, c, v, "exp_misclass_sym")) for v in ("M1", "M2-independent", "M2-joint")]
        rng.append(f"{kind} {'>' if kind == 'CDI' else '>='}{c}: ambiguous {min(vals):,}-{max(vals):,}, expected misclassifications {min(ev):,.0f}-{max(ev):,.0f}")
    a("M1-M2 range across the three SE variants (ambiguous 0.2-0.8; expected misclassifications): " + "; ".join(rng) + ".\n")
    if n_mat == 0:
        a("No comparison met the materiality rule: the ambiguity counts are stated with the M1-M2 range as a robustness band (conditional on the median SEs being approximately those of M1 or M2), not on a particular choice between them.\n")
    else:
        a(f"{n_mat} of {len(mat)} comparisons met the materiality rule (list in section 6). Per plan section 4, claims for those index x cutoff cells are stated as conditional on the assumed median SEs and the M1-M2 range is reported with them; the non-material cells are stated with the range as a robustness band.\n")
    sr = se_ratio_summary(tab)
    sra = sr[sr["index"] == "ADI"].set_index("input")
    hou = [sra.loc[m.label, "50th (median)"] for m in MEDS[1:]]
    inc = sra.loc[MEDS[0].label, "50th (median)"]
    used = [sra.loc[m.label, "M2 used (%)"] for m in MEDS]
    rd = ratio_by_homeownership(tab["adi"], cov)
    d1 = [rd.loc["D1", f"{m.label}: M2 used (%)"] for m in MEDS]
    sdsum = score_sd_summary(sdt).set_index(["index", "ratio of delta-method score SD"])
    chg = {(r["index"], r["variant"], r["cutoff"]): r["relative change"] for _, r in mat.iterrows()}
    a("**Reading (what the comparison does and does not show).**\n")
    a(f"1. *For the three housing medians M2 reproduces M1 by construction.* The median M2/M1 SE ratio is {min(hou):.3f}-{max(hou):.3f}: the ACS computes the published MOE of a median from the same variance replicates, so the bin-interpolated replicate SE is the same quantity. Agreement is therefore a consistency check of the M1 SEs (and of the interpolation), not independent evidence about them. "
      f"Only household income differs (median ratio {inc:.2f}: M2 about {100 * (1 - inc):.0f}% smaller) because its interpolation does not reproduce the published median exactly (section 2).")
    mcs = mc_sd_summary(summ).set_index("index")
    a(f"2. *The new information is in M2-joint*: dependence between the median replicates and the other replicate inputs. It changes the score SD in both directions by block group (delta-method ratio joint / independent, 5th-95th percentile: ADI {sdsum.loc[('ADI', 'M2-joint / M2-independent'), '5th pct']:.2f}-{sdsum.loc[('ADI', 'M2-joint / M2-independent'), '95th']:.2f}, "
      f"CDI {sdsum.loc[('CDI', 'M2-joint / M2-independent'), '5th pct']:.2f}-{sdsum.loc[('CDI', 'M2-joint / M2-independent'), '95th']:.2f}); the mean Monte Carlo SD of the percentile moves from {mcs.loc['ADI', 'M2-independent']:.2f} to {mcs.loc['ADI', 'M2-joint']:.2f} (ADI) and from {mcs.loc['CDI', 'M2-independent']:.2f} to {mcs.loc['CDI', 'M2-joint']:.2f} (CDI). "
      f"The ambiguous counts move by {100 * chg[('ADI', 'M2-joint', '>=85')]:+.1f}% / {100 * chg[('ADI', 'M2-joint', '>=90')]:+.1f}% (ADI >=85 / >=90) and {100 * chg[('CDI', 'M2-joint', '>80')]:+.1f}% (CDI >80): small, and in opposite directions for the two indices (the correlated inputs and the score weights differ).")
    a(f"3. *M2 is silent for a sizeable minority of block groups.* It is used for {min(used):.0f}-{max(used):.0f}% of scored block groups by median (the rest are imputed from the tract/county, top-coded, in small tables or have a large interpolation gap), and for the owner-based medians it is used in only {d1[1]:.0f}% (home value) and {d1[3]:.0f}% (mortgage cost) of the lowest-homeownership decile. "
      "Block groups where M1 relies on tract/county SEs or borrowed CVs keep those SEs in M2, so the M1-M2 agreement says nothing about those assumptions (OQ-A-A2-IMPUTEDSE); that is where the conditional-on-median-SEs caveat remains.")
    a("4. *Disagreement is not material by the pre-set rule, but the claim is still conditional*: the headline counts are conditional on median SEs equal to the ACS sampling variability (published MOE for M1; replicate-based for M2), on the Gaussian-copula dependence, and on no non-sampling error in the medians. M2 supports the first assumption where it applies; it cannot test the others.\n")

    # ---- 10 caveats
    a("## 10. Caveats\n")
    a("* M2 is a sensitivity for the SE of the medians, not a validation of the point estimates; the point estimate is always the published median. Household-income M2 is an SE of the interpolated median (section 2).\n"
      "* Where the interpolation is not usable (top-coded or missing published medians, small tables, >10% interpolation gap) the block group keeps its M1 SE, so those block groups are identical between M1 and M2 for that median.\n"
      "* Block groups imputed from the tract or county keep the tract/county M1 SE in both M1 and M2 (OQ-A-A2-IMPUTEDSE).\n"
      "* M2-joint uses the interpolated median replicates; for household income their link to the published median is looser than for housing medians (section 2).\n"
      "* All other A2/A3 assumptions (shrinkage weights from the published MOE, Gaussian copula, truncated-normal marginals, fixed scored set) are unchanged. North Dakota unemployment replicates are unavailable (OQ-A-A2-ND).\n"
      "* The delta-method score SD is a linearization that ignores truncation of the median marginals; the Monte Carlo SDs are the reference where they differ (they differ most in the tails of the joint / independent ratio).\n"
      "* No other A4 sensitivity (M3 scalar, shrinkage variants, reference-value noise, Puerto Rico in/out, 2020 vintage) was run.\n")
    return "\n".join(L)
