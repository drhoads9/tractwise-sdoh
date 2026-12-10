"""Factor-analytic building blocks (spec 7.2-7.3), implemented directly on numpy/scipy.

`factor_analyzer` is incompatible with the pinned scikit-learn, and the spec's one-factor-per-domain
design needs only a small, testable core: correlation matrices, PCA, maximum-likelihood and principal-axis
common factor extraction, regression (Thomson) and Bartlett factor scores, KMO, Horn's parallel analysis,
Tucker's congruence, VIF, oblimin rotation (exploratory two-factor diagnostics only) and a Schmid-Leiman
decomposition for ECV and omega-hierarchical. All inputs are oriented, standardized variables.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import minimize

PSI_MIN = 0.005  # lower bound on uniquenesses; a variable at the bound is a Heywood case


def corr(z: np.ndarray) -> np.ndarray:
    return np.corrcoef(z, rowvar=False)


# ---- PCA -------------------------------------------------------------------------------------------------------


@dataclass
class PCAResult:
    eigenvalues: np.ndarray
    explained: np.ndarray  # share of total variance per component
    weights: np.ndarray  # unit-length eigenvector of PC1, sign-fixed so higher = more deprived
    loadings: np.ndarray  # PC1 weights * sqrt(eigenvalue) (correlation of each variable with PC1)


def pca_first(r: np.ndarray) -> PCAResult:
    w, v = np.linalg.eigh(r)
    order = np.argsort(w)[::-1]
    w, v = w[order], v[:, order]
    v1 = v[:, 0]
    if v1.sum() < 0:  # equal-weight direction is positive for oriented variables
        v1 = -v1
    return PCAResult(w, w / w.sum(), v1, v1 * np.sqrt(w[0]))


# ---- common factor model ---------------------------------------------------------------------------------------


@dataclass
class FactorResult:
    loadings: np.ndarray  # p x m
    uniqueness: np.ndarray  # p
    method: str
    converged: bool
    heywood: bool
    objective: float = float("nan")
    extra: dict = field(default_factory=dict)

    @property
    def communalities(self) -> np.ndarray:
        return 1.0 - self.uniqueness


def _ml_objective(psi: np.ndarray, r: np.ndarray, m: int) -> float:
    sc = 1.0 / np.sqrt(psi)
    rs = r * np.outer(sc, sc)
    e = np.linalg.eigvalsh(rs)[::-1][m:]
    return float(-np.sum(np.log(e) - e) + 0.0)


def _ml_loadings(psi: np.ndarray, r: np.ndarray, m: int) -> np.ndarray:
    sc = 1.0 / np.sqrt(psi)
    rs = r * np.outer(sc, sc)
    w, v = np.linalg.eigh(rs)
    idx = np.argsort(w)[::-1][:m]
    return np.sqrt(psi)[:, None] * v[:, idx] * np.sqrt(np.maximum(w[idx] - 1.0, 0.0))


def efa_ml(r: np.ndarray, m: int = 1) -> FactorResult:
    """Maximum-likelihood factor analysis of a correlation matrix (Joreskog's concentrated likelihood, as in
    R's factanal). One factor needs p >= 3 (p == 3 is just-identified)."""
    p = r.shape[0]
    start = (1 - 0.5 * m / p) / np.diag(np.linalg.inv(r))
    res = minimize(_ml_objective, start, args=(r, m), method="L-BFGS-B", bounds=[(PSI_MIN, 1.0)] * p,
                   options={"maxiter": 2000, "ftol": 1e-12, "gtol": 1e-8})
    psi = res.x
    lam = _ml_loadings(psi, r, m)
    lam = lam * np.where(lam.sum(axis=0) < 0, -1.0, 1.0)
    return FactorResult(lam, psi, "ml", bool(res.success), bool(np.any(psi <= PSI_MIN * 1.0001)), float(res.fun))


def efa_pa(r: np.ndarray, m: int = 1, tol: float = 1e-8, max_iter: int = 1000) -> FactorResult:
    """Iterated principal-axis factoring (communalities start at squared multiple correlations)."""
    h = 1.0 - 1.0 / np.diag(np.linalg.inv(r))
    for it in range(max_iter):
        rr = r.copy()
        np.fill_diagonal(rr, h)
        w, v = np.linalg.eigh(rr)
        idx = np.argsort(w)[::-1][:m]
        lam = v[:, idx] * np.sqrt(np.maximum(w[idx], 0.0))
        h_new = np.minimum((lam**2).sum(axis=1), 1.0)
        if np.max(np.abs(h_new - h)) < tol:
            h = h_new
            break
        h = h_new
    lam = lam * np.where(lam.sum(axis=0) < 0, -1.0, 1.0)
    psi = 1.0 - h
    return FactorResult(lam, psi, "pa", it < max_iter - 1, bool(np.any(psi <= PSI_MIN * 1.0001)))


def factor_scores(z: np.ndarray, fit: FactorResult, r: np.ndarray, kind: str = "regression") -> np.ndarray:
    """Scores for a one-factor model. Regression (Thomson): z R^-1 lambda; Bartlett: z Psi^-1 lambda / (lambda' Psi^-1 lambda)."""
    lam = fit.loadings[:, 0]
    if kind == "regression":
        return z @ np.linalg.solve(r, lam)
    if kind == "bartlett":
        w = lam / fit.uniqueness
        return z @ (w / (lam @ w))
    raise ValueError(kind)


# ---- diagnostics -----------------------------------------------------------------------------------------------


def kmo(r: np.ndarray) -> tuple[float, np.ndarray]:
    """Kaiser-Meyer-Olkin measure of sampling adequacy: overall and per variable."""
    inv = np.linalg.inv(r)
    d = np.sqrt(np.outer(np.diag(inv), np.diag(inv)))
    partial = -inv / d
    np.fill_diagonal(partial, 0.0)
    rr = r.copy()
    np.fill_diagonal(rr, 0.0)
    overall = (rr**2).sum() / ((rr**2).sum() + (partial**2).sum())
    per_var = (rr**2).sum(axis=0) / ((rr**2).sum(axis=0) + (partial**2).sum(axis=0))
    return float(overall), per_var


def vif(r: np.ndarray) -> np.ndarray:
    return np.diag(np.linalg.inv(r))


def parallel_analysis(n: int, p: int, observed: np.ndarray, *, n_sim: int = 50, quantile: float = 0.95,
                      seed: int = 0) -> tuple[np.ndarray, int]:
    """Horn's parallel analysis on correlation-matrix eigenvalues: threshold = `quantile` of eigenvalues from
    n_sim normal-noise datasets of the same shape. Returns (thresholds, number of factors retained)."""
    rng = np.random.default_rng(seed)
    sims = np.empty((n_sim, p))
    for i in range(n_sim):
        sims[i] = np.sort(np.linalg.eigvalsh(np.corrcoef(rng.standard_normal((n, p)), rowvar=False)))[::-1]
    thr = np.quantile(sims, quantile, axis=0)
    k = 0
    for o, t in zip(observed, thr, strict=True):
        if o > t:
            k += 1
        else:
            break
    return thr, k


def tucker_congruence(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(a @ b / np.sqrt((a @ a) * (b @ b)))


# ---- rotation and bifactor-style decomposition (diagnostics only) ---------------------------------------------


def oblimin(a: np.ndarray, gamma: float = 0.0, max_iter: int = 2000, tol: float = 1e-6) -> tuple[np.ndarray, np.ndarray]:
    """Direct oblimin rotation by gradient projection (Jennrich 2002; Bernaards and Jennrich 2005).
    Returns (pattern loadings, factor correlation matrix). Exploratory diagnostics only."""
    p, k = a.shape

    def crit(lam):
        x = (lam**2) @ (np.ones((k, k)) - np.eye(k))
        if gamma != 0:
            x = (np.eye(p) - gamma / p * np.ones((p, p))) @ x
        return float(np.sum(lam**2 * x) / 4), lam * x

    t = np.eye(k)
    lam = a @ np.linalg.inv(t).T
    f, gq = crit(lam)
    g = -(lam.T @ gq @ np.linalg.inv(t)).T
    al = 1.0
    for _ in range(max_iter):
        gp = g - t @ np.diag((t * g).sum(axis=0))
        s = np.linalg.norm(gp)
        if s < tol:
            break
        al *= 2
        for _ in range(11):
            x = t - al * gp
            tt = x @ np.diag(1.0 / np.sqrt((x**2).sum(axis=0)))
            lam = a @ np.linalg.inv(tt).T
            ft, gq = crit(lam)
            if ft < f - 0.5 * s**2 * al:
                break
            al /= 2
        t, f = tt, ft
        g = -(lam.T @ gq @ np.linalg.inv(t)).T
    return lam, t.T @ t


def schmid_leiman(pattern: np.ndarray, phi: np.ndarray, uniqueness: np.ndarray) -> dict:
    """Schmid-Leiman decomposition of an oblique two-factor solution into a general factor plus specifics,
    with ECV and omega-hierarchical. For diagnostics by analogy only (spec 7.3)."""
    # second-order general factor from the factor correlation matrix (two factors: loadings sqrt(phi12) each)
    k = pattern.shape[1]
    if k != 2:
        raise ValueError("Schmid-Leiman here supports two first-order factors")
    g2 = np.sqrt(max(phi[0, 1], 0.0))
    gamma = np.array([g2, g2])
    general = pattern @ gamma
    spec = pattern * np.sqrt(np.maximum(1 - gamma**2, 0.0))
    ecv = (general**2).sum() / ((general**2).sum() + (spec**2).sum())
    total_var = ((general.sum()) ** 2 + (spec.sum(axis=0) ** 2).sum() + uniqueness.sum())
    omega_h = (general.sum() ** 2) / total_var
    return {"general": general, "specific": spec, "ecv": float(ecv), "omega_h": float(omega_h)}


def disattenuate(r: np.ndarray, err_var: np.ndarray) -> np.ndarray:
    """Correlation matrix of the *true* values under independent measurement error: remove the mean sampling-error
    variance (in standardized units) from the diagonal of the covariance matrix, then rescale to correlations.
    Variables whose error variance exceeds their variance are floored at a small positive value."""
    cov = r.copy()
    d = np.maximum(1.0 - err_var, 1e-6)
    np.fill_diagonal(cov, d)
    s = np.sqrt(d)
    out = cov / np.outer(s, s)
    np.fill_diagonal(out, 1.0)
    return np.clip(out, -1.0, 1.0)
