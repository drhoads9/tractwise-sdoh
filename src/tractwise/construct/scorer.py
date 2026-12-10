"""Fixed-weight scorer for the Monte Carlo engine (spec 6.2: weights and standardization are fixed after estimation).

Everything is estimated once on the point estimates (national mean/SD, method weights, domain-score standardization,
composite weights) and then applied unchanged to every Monte Carlo draw, so score SEs reflect ACS sampling error only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from tractwise.construct.data import Dataset
from tractwise.construct.methods import construct


class FixedSpecScorer:
    def __init__(self, ds: Dataset, domains: dict[str, list[str]], domain_method: str, composite_method: str):
        self.domains = domains
        self.names = sorted({v for vs in domains.values() for v in vs})
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.sign = np.array([ds.sign[n] for n in self.names])
        self.fits, self.dstd = {}, {}
        dscores = {}
        for d, vs in domains.items():
            s, fit = construct(ds.oriented(vs), domain_method)
            self.fits[d] = fit
            self.dstd[d] = (float(s.mean()), float(s.std(ddof=1)))
            dscores[d] = (s - self.dstd[d][0]) / self.dstd[d][1]
        mat = pd.DataFrame(dscores)
        _, self.cfit = construct(mat, composite_method)
        self.score_names = [*domains, "composite"]

    def point_matrix(self, ds: Dataset) -> np.ndarray:
        return ds.values[self.names].to_numpy(float)

    def __call__(self, x: np.ndarray) -> np.ndarray:
        cols = []
        for d, vs in self.domains.items():
            f = self.fits[d]
            ii = [self.idx[v] for v in vs]
            z = ((x[:, ii] * self.sign[ii]) - f.mean) / f.sd
            s = z @ f.weights  # NaN propagates if any variable is missing (complete-case rule)
            cols.append((s - self.dstd[d][0]) / self.dstd[d][1])
        dom = np.column_stack(cols)
        zc = (dom - self.cfit.mean) / self.cfit.sd
        return np.column_stack([dom, zc @ self.cfit.weights])
