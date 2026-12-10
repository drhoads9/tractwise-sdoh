"""Score construction for one set of oriented variables (spec 7.2).

All four methods return scores where higher = more deprived, estimated on the rows complete on the
variable set (the `fit` rows) with national standardization from those rows. Weights are fixed after
estimation (spec 6.2 fixed-weight design), so scores for any other rows can be computed from `Fit`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from tractwise.construct import factor as fa

METHODS = ("equal_weight_z", "equal_weight_rank", "pca", "efa")


@dataclass
class Fit:
    method: str
    variables: list[str]
    mean: np.ndarray
    sd: np.ndarray
    weights: np.ndarray  # applied to standardized oriented variables to get the score
    n_fit: int
    loadings: np.ndarray | None = None
    diagnostics: dict = field(default_factory=dict)

    def score(self, oriented: pd.DataFrame) -> pd.Series:
        x = oriented[self.variables].to_numpy(float)
        if self.method == "equal_weight_rank":
            raise RuntimeError("rank scores need the fit sample; use construct()")
        z = (x - self.mean) / self.sd
        out = pd.Series(z @ self.weights, index=oriented.index)
        return out.where(np.isfinite(x).all(axis=1))


def _pct_rank(x: np.ndarray) -> np.ndarray:
    return pd.DataFrame(x).rank(pct=True).to_numpy()


def construct(oriented: pd.DataFrame, method: str, *, efa_method: str = "ml", score_kind: str = "regression",
              ) -> tuple[pd.Series, Fit]:
    """Fit `method` on the complete rows of `oriented` (columns = variables, already oriented so higher is
    more deprived) and return (scores for the complete rows, NaN elsewhere; Fit)."""
    cols = list(oriented.columns)
    ok = oriented.notna().all(axis=1).to_numpy()
    x = oriented.to_numpy(float)[ok]
    mean, sd = x.mean(axis=0), x.std(axis=0, ddof=1)
    z = (x - mean) / sd
    p = x.shape[1]
    diag: dict = {}
    loadings = None
    if method == "equal_weight_z":
        w = np.full(p, 1.0 / p)
        s = z @ w
    elif method == "equal_weight_rank":
        w = np.full(p, 1.0 / p)
        s = _pct_rank(x) @ w
    else:
        r = fa.corr(z)
        if method == "pca":
            res = fa.pca_first(r)
            w, loadings = res.weights, res.loadings
            diag.update(eigenvalues=res.eigenvalues, explained=res.explained)
            s = z @ w
        elif method == "efa":
            if p < 3:
                raise ValueError("EFA needs at least 3 indicators (skip and log, spec 7.2)")
            fit = fa.efa_ml(r, 1) if efa_method == "ml" else fa.efa_pa(r, 1)
            loadings = fit.loadings[:, 0]
            diag.update(uniqueness=fit.uniqueness, heywood=fit.heywood, converged=fit.converged,
                        negative_loading=bool(np.any(loadings < 0)), efa_method=efa_method)
            if score_kind == "regression":
                w = np.linalg.solve(r, loadings)
            else:
                wb = loadings / fit.uniqueness
                w = wb / (loadings @ wb)
            s = z @ w
        else:
            raise ValueError(method)
    scores = pd.Series(np.nan, index=oriented.index)
    scores[ok] = s
    return scores, Fit(method, cols, mean, sd, np.asarray(w), int(ok.sum()), loadings, diag)
