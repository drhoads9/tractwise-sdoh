"""Phase 3b, Part B: composites for the housing candidates, importance diagnostics and importance-equalized weights
(addendum B.1-B.4). Construction is independent of outcomes; weights are fixed after estimation (spec 6.2)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import yaml
from scipy.optimize import minimize
from sklearn.metrics import cohen_kappa_score

from tractwise.construct import factor as fa
from tractwise.construct.data import Dataset
from tractwise.construct.domain import quintile
from tractwise.construct.housing3b import TABLES_DIR, composite_eligible, held_fixed_scores, load_cfg
from tractwise.construct.methods import Fit, construct
from tractwise.paths import CONFIG_DIR

SCHEMES = ("W_nominal", "W_importance", "W_rank", "W_pca")


def load_decisions() -> dict:
    return yaml.safe_load((CONFIG_DIR / "housing_3b_decisions.yaml").read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------ scorer
def _midrank_pct(v: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """Percentile rank of `v` against the fixed sorted reference sample `ref` (average-rank ties, as pandas rank(pct=True));
    identical to the in-sample percentile rank at the point estimates, and a fixed monotone map for Monte Carlo draws."""
    out = np.full(v.shape, np.nan)
    ok = np.isfinite(v)
    lo, hi = np.searchsorted(ref, v[ok], side="left"), np.searchsorted(ref, v[ok], side="right")
    out[ok] = (lo + hi + 1) / 2.0 / len(ref)
    return out


@dataclass
class _Pillar:
    vars: list[str]
    fit: Fit
    mean: float = 0.0
    sd: float = 1.0
    refs: list[np.ndarray] | None = None  # fixed reference samples when the indicators enter as national percentile ranks


class Spec3bScorer:
    """Three-domain fixed-weight scorer: every constant (indicator standardization, within-domain weights, pillar and domain
    standardization, composite weights, composite standardization) is estimated once on the point estimates and then applied
    unchanged, so it can be used for Monte Carlo draws (FixedSpecScorer interface)."""

    def __init__(self, ds: Dataset, domains: dict[str, list[dict]], weights: np.ndarray | None = None):
        self.domains = domains
        self.names = sorted({v for ps in domains.values() for p in ps for v in p["vars"]})
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.sign = np.array([ds.sign[n] for n in self.names])
        self.pillars: dict[str, list[_Pillar]] = {}
        raw = {}
        for d, ps in domains.items():
            built, scores = [], []
            for p in ps:
                if p["method"] == "equal_weight_rank":
                    raise ValueError("rank-based scores cannot be propagated by the fixed-weight engine")
                oriented = ds.oriented(p["vars"])
                refs = None
                if p.get("transform") == "rank":  # owner-approved rank-run pass (addendum A.5 / decision 2026-12-11)
                    refs = [np.sort(oriented[c].dropna().to_numpy()) for c in p["vars"]]
                    oriented = oriented.rank(pct=True).where(oriented.notna())
                s, fit = construct(oriented, p["method"])
                built.append(_Pillar(p["vars"], fit, refs=refs))
                scores.append(s)
            if len(built) > 1:  # standardize each pillar over the common complete-case sample, average, (domain z below)
                common = pd.concat(scores, axis=1).notna().all(axis=1)
                for b, s in zip(built, scores):
                    b.mean, b.sd = float(s[common].mean()), float(s[common].std(ddof=1))
                raw[d] = pd.concat([(s - b.mean) / b.sd for b, s in zip(built, scores)], axis=1).mean(axis=1, skipna=False)
            else:
                raw[d] = scores[0]
            self.pillars[d] = built
        self.dnames = list(domains)
        raw = pd.DataFrame(raw)
        self.composite_sample = raw.notna().all(axis=1)
        self.dmean = raw[self.composite_sample].mean().to_numpy()
        self.dsd = raw[self.composite_sample].std(ddof=1).to_numpy()
        self.weights = np.full(len(self.dnames), 1.0 / len(self.dnames)) if weights is None else np.asarray(weights, float)
        z = (raw - self.dmean) / self.dsd
        y = z.to_numpy() @ self.weights
        ok = self.composite_sample.to_numpy()
        self.cmean, self.csd = float(y[ok].mean()), float(y[ok].std(ddof=1))
        self.score_names = [*self.dnames, "composite"]

    def set_weights(self, w: np.ndarray, ds: Dataset) -> None:
        self.weights = np.asarray(w, float)
        x = self.point_matrix(ds)
        z = self._domain_z(x)
        y = z @ self.weights
        ok = np.isfinite(z).all(axis=1)
        self.cmean, self.csd = float(y[ok].mean()), float(y[ok].std(ddof=1))

    def point_matrix(self, ds: Dataset) -> np.ndarray:
        return ds.values[self.names].to_numpy(float)

    def _domain_raw(self, x: np.ndarray) -> np.ndarray:
        cols = []
        for d in self.dnames:
            parts = []
            for p in self.pillars[d]:
                ii = [self.idx[v] for v in p.vars]
                xv = x[:, ii] * self.sign[ii]
                if p.refs is not None:
                    xv = np.column_stack([_midrank_pct(xv[:, j], p.refs[j]) for j in range(len(ii))])
                zv = (xv - p.fit.mean) / p.fit.sd
                s = zv @ p.fit.weights
                parts.append(s if len(self.pillars[d]) == 1 else (s - p.mean) / p.sd)
            cols.append(np.mean(parts, axis=0) if len(parts) > 1 else parts[0])
        return np.column_stack(cols)

    def _domain_z(self, x: np.ndarray) -> np.ndarray:
        return (self._domain_raw(x) - self.dmean) / self.dsd

    def __call__(self, x: np.ndarray) -> np.ndarray:
        z = self._domain_z(x)
        y = (z @ self.weights - self.cmean) / self.csd
        return np.column_stack([z, y])

    def indicator_table(self) -> pd.DataFrame:
        """Within-domain weights and the implied weight of each indicator on the composite (B.3)."""
        rows = []
        for j, d in enumerate(self.dnames):
            n_p = len(self.pillars[d])
            for p in self.pillars[d]:
                a = np.asarray(p.fit.weights, float)
                # coefficient of each indicator's national z in the (unstandardized) domain score
                coef = a / (p.sd if n_p > 1 else 1.0) / n_p
                for v, c, loading in zip(p.vars, coef, a):
                    rows.append({"domain": d, "indicator": v, "within_domain_coefficient": c, "domain_scale": self.dsd[j]})
        t = pd.DataFrame(rows)
        t["within_domain_share"] = t.groupby("domain")["within_domain_coefficient"].transform(lambda s: s / s.abs().sum())
        for k, w in (("nominal", np.full(len(self.dnames), 1 / len(self.dnames))), ("current", self.weights)):
            dw = dict(zip(self.dnames, w))
            t[f"domain_weight_{k}"] = t["domain"].map(dw)
            eff = t["domain"].map(dw) * t["within_domain_coefficient"] / t["domain_scale"]
            t[f"implied_coefficient_{k}"] = eff
            t[f"implied_weight_{k}"] = eff / eff.abs().sum()
        return t


# ------------------------------------------------------------------------------------------------ importance
def importance(z: np.ndarray, w: np.ndarray, y: np.ndarray | None = None, bins: int = 100) -> dict[str, np.ndarray]:
    """First-order importance of domain i = squared Pearson correlation between standardized D_i and Y = sum w_i D_i;
    check: nonparametric correlation ratio (variance of 100 quantile-bin means of Y over var(Y))."""
    y = z @ w if y is None else y
    r2 = np.array([np.corrcoef(z[:, i], y)[0, 1] ** 2 for i in range(z.shape[1])])
    eta = []
    vy = y.var()
    for i in range(z.shape[1]):
        b = pd.qcut(pd.Series(z[:, i]).rank(method="first"), bins, labels=False).to_numpy()
        g = pd.DataFrame({"b": b, "y": y}).groupby("b")["y"].agg(["mean", "size"])
        m = np.average(g["mean"], weights=g["size"])
        eta.append(np.average((g["mean"] - m) ** 2, weights=g["size"]) / vy)
    return {"importance": r2, "share": r2 / r2.sum(), "eta2": np.array(eta), "eta2_share": np.array(eta) / np.sum(eta)}


def _shares(R: np.ndarray, w: np.ndarray) -> np.ndarray:
    cov = R @ w
    r2 = cov**2 / (w @ R @ w)
    return r2 / r2.sum()


def fit_importance_weights(z: np.ndarray, n_starts: int = 30, grid_step: float = 0.005, seed: int = 0) -> dict:
    """Weights w >= 0, sum w = 1 minimizing sum_i (share_i(w) - 1/k)^2. SLSQP from several starts, checked on a simplex grid."""
    R = np.corrcoef(z, rowvar=False)
    k = R.shape[0]
    target = 1.0 / k

    def obj(w):
        return float(np.sum((_shares(R, np.clip(w, 1e-12, None)) - target) ** 2))

    rng = np.random.default_rng(seed)
    starts = [np.full(k, 1 / k)] + [rng.dirichlet(np.ones(k)) for _ in range(n_starts)]
    best = None
    for x0 in starts:
        res = minimize(obj, x0, method="SLSQP", bounds=[(0, 1)] * k, constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
                       options={"ftol": 1e-14, "maxiter": 500})
        if best is None or res.fun < best.fun:
            best = res
    # coarse grid check over the simplex (k = 3: all (i, j) with i + j <= n)
    n = int(round(1 / grid_step))
    gbest, gw = np.inf, None
    if k == 3:
        for i in range(n + 1):
            for j in range(n + 1 - i):
                w = np.array([i, j, n - i - j], float) / n
                if w @ R @ w <= 0:
                    continue
                f = obj(w)
                if f < gbest:
                    gbest, gw = f, w
    w = best.x / best.x.sum()
    sh = _shares(R, w)
    return {"weights": w, "shares": sh, "max_dev": float(np.abs(sh - target).max()), "objective": float(best.fun),
            "grid_best_weights": gw, "grid_best_objective": float(gbest) if gw is not None else np.nan,
            "within_001": bool(np.abs(sh - target).max() <= 0.01), "R": R}


def round_weights(w: np.ndarray, digits: int = 3) -> np.ndarray:
    r = np.round(w, digits)
    r[np.argmax(r)] += 1.0 - r.sum()  # absorb rounding remainder in the largest weight
    return np.round(r, digits)


# ------------------------------------------------------------------------------------------------ agreement
def agreement_row(a: pd.Series, b: pd.Series, ds: Dataset) -> dict:
    ok = a.notna() & b.notna()
    qa, qb = quintile(a[ok]), quintile(b[ok])
    chg = (qa != qb).to_numpy()
    ta, tb = a[ok] >= a[ok].quantile(0.9), b[ok] >= b[ok].quantile(0.9)
    meta = ds.meta.loc[ok]
    pop_t = pd.qcut(meta["population"], 3, labels=["small", "medium", "large"])
    row = {"n": int(ok.sum()), "pearson": float(a[ok].corr(b[ok])), "spearman": float(a[ok].corr(b[ok], method="spearman")),
           "weighted_kappa": float(cohen_kappa_score(qa, qb, weights="linear")), "share_changed_quintile": float(chg.mean()),
           "share_changed_2plus": float((np.abs(qa.to_numpy() - qb.to_numpy()) >= 2).mean()),
           "top_decile_overlap": float((ta & tb).sum() / ta.sum())}
    for lab, mask in (("urban", meta["urban"] == True), ("rural", meta["urban"] == False)):  # noqa: E712
        row[f"changed_{lab}"] = float(chg[mask.to_numpy()].mean())
    for lab in ("small", "medium", "large"):
        row[f"changed_pop_{lab}"] = float(chg[(pop_t == lab).to_numpy()].mean())
    for r in sorted(meta["region"].dropna().unique()):
        row[f"changed_region_{r}"] = float(chg[(meta["region"] == r).to_numpy()].mean())
    return row


# ------------------------------------------------------------------------------------------------ build
def candidate_domains(cfg: dict, dec: dict, name: str) -> dict[str, list[dict]]:
    """Domain definitions (income, housing candidate, transportation) for one housing candidate (B.1)."""
    fx = cfg["held_fixed"]
    inc = [{"vars": fx["income"]["vars"], "method": dec.get("income_method", fx["income"]["method"])}]
    trn = [{"vars": fx["transportation"]["vars"], "method": fx["transportation"]["method"]}]
    if name == "C1_base":
        hou = [{"vars": cfg["reference_housing"]["vars"], "method": cfg["reference_housing"]["method"]}]
    else:
        hou = [{"vars": p["vars"], "method": p["method"], "transform": p.get("transform")} for p in dec["candidates"][name]["pillars"]]
    return {"income": inc, "housing": hou, "transportation": trn}


def build_composites(ds: Dataset, cfg: dict, dec: dict, names: list[str], log=print) -> dict:
    """For each candidate: scorer (nominal and importance weights), score frames for the four schemes, importance tables."""
    out = {}
    for name in names:
        sc = Spec3bScorer(ds, candidate_domains(cfg, dec, name))
        x = sc.point_matrix(ds)
        zdom = sc._domain_z(x)
        ok = np.isfinite(zdom).all(axis=1)
        dn = sc.dnames
        # nominal
        nominal = pd.DataFrame(sc(x), index=ds.values.index, columns=sc.score_names)
        imp_nom = importance(zdom[ok], sc.weights)
        fit = fit_importance_weights(zdom[ok])
        w_fit = fit["weights"]
        w_round = round_weights(w_fit)
        sc_imp = Spec3bScorer(ds, candidate_domains(cfg, dec, name), weights=w_round)
        importance_scores = pd.DataFrame(sc_imp(sc_imp.point_matrix(ds)), index=ds.values.index, columns=sc_imp.score_names)
        imp_after = importance(zdom[ok], w_round)
        imp_fit_unrounded = importance(zdom[ok], w_fit)
        D = pd.DataFrame(zdom, index=ds.values.index, columns=dn).where(pd.Series(ok, index=ds.values.index), np.nan)
        rank_c, _ = construct(D, "equal_weight_rank")
        pca_c, pca_fit = construct(D, "pca")
        schemes = {"W_nominal": nominal["composite"], "W_importance": importance_scores["composite"],
                   "W_rank": rank_c, "W_pca": pca_c}
        out[name] = {"scorer_nominal": sc, "scorer_importance": sc_imp, "domains": D, "schemes": pd.DataFrame(schemes),
                     "sample": pd.Series(ok, index=ds.values.index),
                     "importance_nominal": imp_nom, "importance_fitted_unrounded": imp_fit_unrounded, "importance_rounded": imp_after,
                     "fit": fit, "weights_rounded": w_round, "pca_weights": dict(zip(dn, pca_fit.weights))}
        log(f"{name:12s} n={int(ok.sum()):,} nominal shares={np.round(imp_nom['share'], 3)} -> weights {w_round} "
            f"shares {np.round(imp_after['share'], 3)} (max dev {np.abs(imp_after['share'] - 1 / len(dn)).max():.4f})")
    return out


def importance_tables(built: dict) -> dict[str, pd.DataFrame]:
    rows, wrows = [], []
    for name, b in built.items():
        dn = b["scorer_nominal"].dnames
        for stage, key in (("nominal weights", "importance_nominal"), ("importance-fitted (unrounded)", "importance_fitted_unrounded"),
                           ("importance-fitted (rounded to 3 decimals)", "importance_rounded")):
            imp = b[key]
            for i, d in enumerate(dn):
                rows.append({"candidate": name, "stage": stage, "domain": d, "importance_r2": imp["importance"][i], "share": imp["share"][i],
                             "eta2_nonparametric": imp["eta2"][i], "eta2_share": imp["eta2_share"][i]})
        f = b["fit"]
        wrows.append({"candidate": name, **{f"w_{d}": w for d, w in zip(dn, b["weights_rounded"])},
                      **{f"w_unrounded_{d}": w for d, w in zip(dn, f["weights"])},
                      "max_deviation_from_equal_share_unrounded": f["max_dev"],
                      "max_deviation_rounded": float(np.abs(b["importance_rounded"]["share"] - 1 / len(dn)).max()),
                      "within_0.01": f["within_001"], "optimizer_objective": f["objective"], "grid_best_objective": f["grid_best_objective"],
                      "grid_best_weights": ";".join(f"{w:.3f}" for w in f["grid_best_weights"]) if f["grid_best_weights"] is not None else "",
                      "n": int(b["sample"].sum()),
                      **{f"domain_corr_{dn[i]}_{dn[j]}": float(f["R"][i, j]) for i in range(len(dn)) for j in range(i + 1, len(dn))}})
    return {"importance": pd.DataFrame(rows), "importance_weights": pd.DataFrame(wrows)}


def indicator_weight_tables(built: dict, ds: Dataset) -> pd.DataFrame:
    rows = []
    for name, b in built.items():
        for scheme, sc in (("W_nominal", b["scorer_nominal"]), ("W_importance", b["scorer_importance"])):
            t = sc.indicator_table()
            comp = b["schemes"][scheme]
            for _, r in t.iterrows():
                ok = comp.notna() & ds.values[r["indicator"]].notna()
                x = ds.oriented([r["indicator"]])[r["indicator"]]
                imp = float(comp[ok].corr(x[ok]) ** 2)
                rows.append({"candidate": name, "scheme": scheme, "domain": r["domain"], "indicator": r["indicator"],
                             "within_domain_share": r["within_domain_share"],
                             "domain_weight": r["domain_weight_nominal"] if scheme == "W_nominal" else r["domain_weight_current"],
                             "implied_weight": r["implied_weight_nominal"] if scheme == "W_nominal" else r["implied_weight_current"],
                             "indicator_importance_r2": imp})
    return pd.DataFrame(rows)


def comparison_tables(built: dict, ds: Dataset, ref: str = "C1_base") -> dict[str, pd.DataFrame]:
    schemes_rows, cand_rows = [], []
    for name, b in built.items():
        S = b["schemes"]
        for a, c in (("W_nominal", "W_importance"), ("W_nominal", "W_rank"), ("W_nominal", "W_pca"), ("W_importance", "W_rank"), ("W_importance", "W_pca")):
            schemes_rows.append({"candidate": name, "a": a, "b": c, **agreement_row(S[a], S[c], ds)})
    # candidates vs each other and vs C1_base, on the common sample (owner decision 2026-12-11)
    common = pd.concat([b["sample"] for b in built.values()], axis=1).all(axis=1)
    cand_names = list(built)
    for scheme in ("W_nominal", "W_importance"):
        mat = pd.DataFrame({n: built[n]["schemes"][scheme] for n in cand_names}).where(common, np.nan)
        for i, a in enumerate(cand_names):
            for c in cand_names[i + 1:]:
                cand_rows.append({"scheme": scheme, "a": a, "b": c, "common_n": int(common.sum()), **agreement_row(mat[a], mat[c], ds)})
    # housing domain scores themselves, on the common sample
    hmat = pd.DataFrame({n: built[n]["domains"]["housing"] for n in cand_names}).where(common, np.nan)
    house_rows = []
    for i, a in enumerate(cand_names):
        for c in cand_names[i + 1:]:
            house_rows.append({"a": a, "b": c, "common_n": int(common.sum()), **agreement_row(hmat[a], hmat[c], ds)})
    return {"schemes": pd.DataFrame(schemes_rows), "candidates": pd.DataFrame(cand_rows), "housing_domain": pd.DataFrame(house_rows)}
