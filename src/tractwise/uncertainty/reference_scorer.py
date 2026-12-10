"""Reference scorer for engine tests and trial runs ONLY. This is not the Tractwise index.

The index construction (PCA / EFA / equal weights, stratification, domain definitions) is decided in Phase 3.
This scorer exists so the Monte Carlo engine, reliability and classification-stability outputs can be built
and tested now. It standardizes each core variable with fixed national means and SDs of the point estimates,
orients it (higher = more deprived), averages within the three domains with equal weights, and averages the
three domain scores for the composite. A domain is undefined unless every one of its core variables is present.
"""

from __future__ import annotations

import numpy as np

from tractwise.registry import Registry

DOMAINS = ("income_employment", "housing", "transportation")


class ReferenceScorer:
    def __init__(self, registry: Registry, names: list[str], point_values: np.ndarray):
        self.names = list(names)
        self.sign = np.array([-1.0 if registry.by_id[n].orientation == "inv" else 1.0 for n in names])
        self.mean = np.nanmean(point_values, axis=0)
        self.sd = np.nanstd(point_values, axis=0, ddof=1)
        self.domain_cols = {
            d: [i for i, n in enumerate(names) if registry.by_id[n].domain == d and registry.by_id[n].role == "core"]
            for d in DOMAINS
        }
        self.score_names = [*DOMAINS, "composite"]

    def __call__(self, x: np.ndarray) -> np.ndarray:
        z = (x - self.mean) / self.sd * self.sign
        cols = []
        for d in DOMAINS:
            block = z[:, self.domain_cols[d]]
            cols.append(block.mean(axis=1))  # NaN if any core variable of the domain is NaN
        dom = np.column_stack(cols)
        return np.column_stack([dom, dom.mean(axis=1)])
