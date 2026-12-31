"""H4 (revised after the owner's review, plan Amendment 6): which inputs carry the sampling variability of the score, and what standardization alone changes.

Decomposition. For each block group and input j, the contribution to the variance of the score across draws is cov(w_j x_j, score). Summed over a set of
block groups and divided by the summed score variance, the shares add to 1 and split shared (correlated) noise equally between the inputs involved. The same
formula across block groups at the point estimate gives each input's share of the variation in the score itself.

Controlled comparison. The same CDI inputs, shrinkage and draws are scored with and without standardization, under the CDI's PCA coefficients and under
Singh's coefficients. All variants use the CDI rank rule and are flagged if the percentile is above the cutoff.

Draws are the first `N_DRAWS` of the headline seed. Only aggregates are cached (data/interim/adi/h4, gitignored).
"""

from __future__ import annotations

import gc
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from tractwise import paths
from tractwise.adi import mc

YEAR = 2024
SEED = 20261228
N_DRAWS = 500
WINDOW = 5
CUTS = (70, 80, 85, 90)
ROOT = paths.INTERIM_DIR / "adi" / "h4"

# ADI input -> the CDI component that plays the same role
ADI_TO_CDI = {"MEDFI": "Med_hhld_inc", "INCDIS": "Inc_dis_upd", "BELPL": "Fam_bel_pov", "PL150": "Pop_bel_150", "EDU9": "Educ_12less", "HSPLUS": "Educ_ba_pl",
              "WHITECOL": "Emp_white_col", "UNEMP": "Unemp", "SNGPNT": "One_par_hhld", "OWN": "Own_occ_hous", "MEDHV": "Med_home_val", "MEDRNT": "Med_gross_rent",
              "MEDMORT": "Med_month_mort", "NOVEH": "Hhld_no_veh", "NOINT": "Hhld_no_int", "NOPLUM": "Hous_no_plumb", "CROWD": "Hhld_1pl_room"}
MEDIANS = ["Med_hhld_inc", "Med_home_val", "Med_gross_rent", "Med_month_mort"]
POVERTY = "poverty and income disparity"
GROUPS = {POVERTY: ["Pop_bel_150", "Fam_bel_pov", "Inc_dis_upd"], "median income": ["Med_hhld_inc"],
          "housing medians (value, rent, mortgage)": ["Med_home_val", "Med_gross_rent", "Med_month_mort"], "education": ["Educ_12less", "Educ_ba_pl"],
          "employment": ["Emp_white_col", "Unemp"], "single-parent households": ["One_par_hhld"],
          "other housing and access": ["Own_occ_hous", "Hhld_no_veh", "Hhld_no_int", "Hous_no_plumb", "Hhld_1pl_room"], "uninsured": ["No_ins"]}
GROUP_OF = {c: g for g, cs in GROUPS.items() for c in cs}
LABELS = {"Pop_bel_150": "population below 150% of poverty", "Fam_bel_pov": "families below poverty", "Inc_dis_upd": "income disparity", "Med_hhld_inc": "median household income",
          "Med_home_val": "median home value", "Med_gross_rent": "median gross rent", "Med_month_mort": "median monthly mortgage", "Educ_12less": "low education",
          "Educ_ba_pl": "high education", "Emp_white_col": "white-collar employment", "Unemp": "unemployment", "One_par_hhld": "single-parent households",
          "Own_occ_hous": "owner occupancy", "Hhld_no_veh": "no vehicle", "Hhld_no_int": "no internet", "Hous_no_plumb": "incomplete plumbing",
          "Hhld_1pl_room": "crowding", "No_ins": "uninsured"}
VARIANTS = {"z_pca": "standardized, CDI coefficients", "raw_pca": "unstandardized, CDI coefficients", "z_singh": "standardized, Singh coefficients",
            "raw_singh": "unstandardized, Singh coefficients", "adi": "ADI reconstruction"}
SCENARIOS = {"base": "headline settings", "noshrink": "no shrinkage of any input", "independent": "independent draws", "m2joint": "median errors drawn jointly (M2-joint)",
             "med2": "median errors x2", "imp2": "errors of imputed medians x2", "medonly": "only the four medians shrunk (diagnostic)",
             "refnoise": "shared tract noise (reference-noise run)", "calibrated": "shared tract noise, weights recomputed per draw", "adi": "ADI reconstruction, headline settings"}


def final_inputs(spec: mc.McSpec, x: np.ndarray) -> np.ndarray:
    """Inputs as they enter the score (shrunk, logged where required)."""
    y = spec.w * x + (1.0 - spec.w) * spec.Z
    for c in spec.log_cols:
        y[:, c] = np.log(y[:, c])
    return y


def signal_shares(x0: np.ndarray, w: np.ndarray) -> np.ndarray:
    parts = x0 * w
    parts = parts - parts.mean(0)
    s = parts.sum(1)
    return (parts * s[:, None]).mean(0) / s.var()


def effective_n(shares) -> float:
    return float(1.0 / np.sum(np.asarray(shares, float) ** 2))


def raw_units(cols: list[str]) -> np.ndarray:
    """Multiplier that puts CDI proportions on the 0-100 scale used by the ADI."""
    return np.array([1.0 if c in MEDIANS or c == "Inc_dis_upd" else 100.0 for c in cols])


def singh_on_cdi(cols: list[str]) -> np.ndarray:
    from tractwise.adi.inputs import coefficients

    coef = coefficients()
    m = {c: float(coef[a]) for a, c in ADI_TO_CDI.items()}
    return np.array([m.get(c, 0.0) for c in cols])


def variant_weights(spec: mc.McSpec, names) -> dict[str, np.ndarray]:
    """Score weights on the CDI inputs. `spec.weights` is coefficient / SD, so multiplying by SD recovers the coefficient."""
    sd = final_inputs(spec, spec.mu).std(0, ddof=1)
    unit, singh = raw_units(spec.cols), singh_on_cdi(spec.cols)
    allw = {"z_pca": spec.weights, "raw_pca": spec.weights * sd * unit, "z_singh": singh / sd, "raw_singh": singh * unit}
    return {n: allw[n] for n in names}


@dataclass
class Variant:
    scenario: str
    name: str
    x0: np.ndarray  # point inputs
    w: np.ndarray
    transform: object = None  # (draw x, base deviation) -> deviation; None = base deviation
    cuts: tuple = (80,)


def decompose(spec: mc.McSpec, variants: list[Variant], n: int = N_DRAWS, seed: int = SEED, *, cov: bool = True, n_jobs: int = 3, base=None, check=None,
              rank: str = "cdi") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run n draws and return (per-input shares, per-variant metrics). `base(d, x)` returns the final inputs of draw d (default: fixed tract values)."""
    cols = [ADI_TO_CDI.get(c, c) for c in spec.cols]
    p, m = len(cols), spec.m
    kids = np.random.SeedSequence(seed).spawn(n)
    x_base = final_inputs(spec, spec.mu)
    scores = [v.x0 @ v.w for v in variants]
    # scale weights so that cross moments are of order 1
    unit = [float(s.std()) or 1.0 for s in scores]
    W = [v.w / u for v, u in zip(variants, unit)]
    pts = [mc.percentile(sc, rank).astype(float) for sc in scores]
    # per-row cross moments are kept only for rows inside some window; the all-rows total is summed on the fly
    wins = [[np.nonzero(np.abs(pt - c) <= WINDOW)[0] for c in v.cuts] for v, pt in zip(variants, pts)]
    sub = [np.unique(np.concatenate(w)) for w in wins]
    keys = []
    for v in variants:
        if id(v.transform) not in keys:
            keys.append(id(v.transform))
    tkey = [keys.index(id(v.transform)) for v in variants]
    tfun = {id(v.transform): v.transform for v in variants}
    K = len(variants)
    S1 = [np.zeros((m, p)) for _ in keys]
    S2 = [np.zeros((m, p)) for _ in keys]
    C = [np.zeros((len(i), p)) for i in sub]
    Call = np.zeros((K, p))
    T1, T2, R1, R2 = (np.zeros((K, m)) for _ in range(4))
    F = [np.zeros((len(v.cuts), m)) for v in variants]
    lock = threading.Lock()

    draw = mc.fast_drawer(spec) if cov else (lambda rng: mc.draw_x(spec, rng, cov=False))

    def one(d):
        x = draw(np.random.default_rng(kids[d]))
        y = final_inputs(spec, x) if base is None else base(d, x)
        if check is not None:
            check(d, y)
        e0 = y - x_base
        E = [e0 if tfun[k] is None else tfun[k](x, e0) for k in keys]
        res = []
        for i in range(K):
            e = E[tkey[i]]
            t = e @ W[i]
            r = mc.percentile(scores[i] / unit[i] + t, rank).astype(float)
            res.append((t, e[sub[i]] * t[sub[i], None], t @ e, r))
        with lock:
            for k, e in enumerate(E):
                S1[k] += e
                S2[k] += e * e
            for i, (t, c, ca, r) in enumerate(res):
                C[i] += c
                Call[i] += ca
                T1[i] += t
                T2[i] += t * t
                R1[i] += r
                R2[i] += r * r
                for q, cut in enumerate(variants[i].cuts):
                    F[i][q] += r > cut

    with ThreadPoolExecutor(max(1, n_jobs)) as pool:
        list(pool.map(one, range(n)))

    shares, metrics = [], []
    for i, v in enumerate(variants):
        m1 = S1[tkey[i]] / n
        own = np.maximum(S2[tkey[i]] / n - m1**2, 0) * W[i] ** 2
        tm = T1[i] / n
        tv = np.maximum(T2[i] / n - tm**2, 0)
        con = (C[i] / n - m1[sub[i]] * tm[sub[i], None]) * W[i]
        call = (Call[i] / n - tm @ m1) * W[i]
        rsd = np.sqrt(np.maximum(R2[i] / n - (R1[i] / n) ** 2, 0) * n / (n - 1))
        pt = pts[i]
        sig = signal_shares(v.x0, v.w)
        key = {"scenario": v.scenario, "variant": v.name}
        tot = tv.sum()
        shares.append(pd.DataFrame({**key, "window": "all", "input": cols, "signal": sig, "noise": call / tot, "own": own.sum(0) / tot}))
        for q, cut in enumerate(v.cuts):
            near = wins[i][q]
            tn = tv[near].sum()
            sh = con[np.searchsorted(sub[i], near)].sum(0) / tn
            shares.append(pd.DataFrame({**key, "window": str(cut), "input": cols, "signal": sig, "noise": sh, "own": own[near].sum(0) / tn}))
            pp = F[i][q] / n
            fl = pt > cut
            metrics.append({**key, "cutoff": cut, "n_draws": n, "ambiguous": int(((pp >= 0.2) & (pp <= 0.8)).sum()), "exp_misclass": float(np.minimum(pp, 1 - pp).sum()),
                            "flagged_unstable": float((pp[fl] <= 0.8).mean()), "flagged_exp_drop": float((1 - pp[fl]).mean()), "rank_sd": float(rsd.mean()),
                            "rank_sd_near": float(rsd[near].mean()), "eff_n": effective_n(sh), "eff_n_signal": effective_n(sig), "shared": float(1 - own.sum() / tot)})
    return pd.concat(shares, ignore_index=True), pd.DataFrame(metrics)


def group_shares(sh: pd.DataFrame) -> pd.DataFrame:
    d = sh.assign(group=sh["input"].map(GROUP_OF))
    return d.groupby(["scenario", "variant", "window", "group"], sort=False)[["signal", "noise", "own"]].sum().reset_index()


def summarize(sh: pd.DataFrame, met: pd.DataFrame) -> pd.DataFrame:
    """Metrics joined with the headline shares near each cutoff."""
    rows = []
    for r in met.to_dict("records"):
        d = sh[(sh.scenario == r["scenario"]) & (sh.variant == r["variant"]) & (sh.window == str(r["cutoff"]))].set_index("input")
        top = d["noise"].idxmax()
        rows.append({**r, "medians": float(d["noise"].reindex(MEDIANS).sum()), "poverty": float(d["noise"].reindex(GROUPS[POVERTY]).sum()),
                     "top": top, "top_share": float(d.loc[top, "noise"])})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------ runs
def _paths(name: str, year: int = YEAR):
    return ROOT / f"shares_{name}_acs{year}.csv", ROOT / f"metrics_{name}_acs{year}.csv"


def _save(name, out, year=YEAR):
    ROOT.mkdir(parents=True, exist_ok=True)
    a, b = _paths(name, year)
    out[0].to_csv(a, index=False)
    out[1].to_csv(b, index=False)


def done(name: str, year: int = YEAR) -> bool:
    return all(f.is_file() for f in _paths(name, year))


def load(year: int = YEAR) -> tuple[pd.DataFrame, pd.DataFrame]:
    sh, met = [], []
    for f in sorted(ROOT.glob(f"shares_*_acs{year}.csv")):
        sh.append(pd.read_csv(f, dtype={"window": str}))
        met.append(pd.read_csv(str(f).replace("shares_", "metrics_")))
    if not sh:
        raise FileNotFoundError("H4 decomposition has not been run (tractwise adi h4-run)")
    return pd.concat(sh, ignore_index=True), pd.concat(met, ignore_index=True)


def checked_spec(name: str, year: int = YEAR):
    """Spec of a stored A3 run plus a check that the first draws equal the stored ones."""
    from tractwise.adi import a3

    spec, ref = a3.build_spec(name, year)
    a3.gate_zero_noise(spec, ref)
    mm, _, meta = mc.open_store(a3.store_path(name, year))
    if meta["fingerprint"] != spec.fingerprint():
        raise RuntimeError(f"GATE FAILED: {name} spec does not match the stored run")

    def check(d, y):
        if d < 5 and not (mc.percentile(y @ spec.weights + spec.offset, spec.rank) == np.asarray(mm[d])).all():
            raise RuntimeError(f"GATE FAILED: {name} draw {d} differs from the stored draw")

    return spec, check


def _variants(spec, scenario, names=("z_pca", "raw_pca"), cuts=(80,), transform=None, x0=None):
    x0 = final_inputs(spec, spec.mu) if x0 is None else x0
    return [Variant(scenario, k, x0, w, transform, cuts) for k, w in variant_weights(spec, names).items()]


def _scaled(scale):
    return lambda x, e: e * scale


def run_all(year: int = YEAR, n: int = N_DRAWS, n_jobs: int = 3, log=print) -> None:
    from tractwise.adi import m2

    def timed(name, fn):
        if done(name, year):
            log(f"[h4 {name}] cached")
            return
        t0 = time.time()
        _save(name, fn(), year)
        gc.collect()
        log(f"[h4 {name}] {n} draws in {(time.time() - t0) / 60:.1f} min")

    def base():
        spec, check = checked_spec("cdi_cov", year)
        mj = [spec.cols.index(c) for c in MEDIANS]
        s2 = np.ones(len(spec.cols))
        s2[mj] = 2.0
        s3 = np.ones_like(spec.mu)
        for j in mj:
            s3[np.char.startswith(np.asarray(spec.source[spec.cols[j]]).astype(str), "imputed"), j] = 2.0
        # diagnostic: the unequal shrinkage of the stored z-scored ADI run
        w = np.ones_like(spec.w)
        w[:, mj] = spec.w[:, mj]
        half = replace(spec, w=w)
        xh = final_inputs(half, spec.mu)
        vs = _variants(spec, "base", tuple(k for k in VARIANTS if k != "adi"), CUTS)
        vs += _variants(spec, "med2", transform=_scaled(s2)) + _variants(spec, "imp2", transform=_scaled(s3))
        vs += _variants(half, "medonly", ("z_singh", "raw_singh"), transform=lambda x, e: final_inputs(half, x) - xh, x0=xh)
        return decompose(spec, vs, n, n_jobs=n_jobs, check=check)

    def noshrink():
        spec, check = checked_spec("cdi_cov_noshrink", year)
        return decompose(spec, _variants(spec, "noshrink"), n, n_jobs=n_jobs, check=check)

    def independent():
        spec, check = checked_spec("cdi_ind", year)
        return decompose(spec, _variants(spec, "independent"), n, cov=False, n_jobs=n_jobs, check=check)

    def joint():
        spec, _, _ = m2.build_spec("cdi_m2joint", year)
        return decompose(spec, _variants(spec, "m2joint"), n, n_jobs=n_jobs)

    def adi():
        spec, check = checked_spec("adi_cov", year)
        return decompose(spec, [Variant("adi", "adi", final_inputs(spec, spec.mu), spec.weights, None, CUTS)], n, n_jobs=n_jobs, check=check, rank="adi")

    for name, fn in (("base", base), ("noshrink", noshrink), ("independent", independent), ("m2joint", joint), ("adi", adi)):
        timed(name, fn)


def run_refnoise(spec, base, year: int = YEAR, n: int = N_DRAWS, n_jobs: int = 3, log=print, name: str = "refnoise") -> None:
    if done(name, year):
        return
    t0 = time.time()
    _save(name, decompose(spec, _variants(spec, name, cuts=(80, 85, 90)), n, n_jobs=n_jobs, base=base), year)
    log(f"[h4 {name}] {n} draws in {(time.time() - t0) / 60:.1f} min")
