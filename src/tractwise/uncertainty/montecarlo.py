"""Monte Carlo engine (spec 6.2).

Each draw samples every input variable independently from a normal distribution centred on its estimate
with its SE, truncated to the variable's valid range (rates in [0, 1], and so on), runs a scoring function
and streams the scores into reducers. Nothing holds all draws for all variables.

Design choices and deviations (documented in docs/design_notes.md):
- Ordered by draw, not by tract chunk. Percentile ranks and quintiles are defined across all tracts of a
  draw, so a draw needs every tract at once. Memory is O(tracts x variables) per draw plus compact reducer
  state; per-draw score and percentile storage is optional and can be memory-mapped.
- Reproducible and order-independent: draw d uses its own generator spawned from numpy SeedSequence(seed),
  so results do not depend on chunking, parallelism or the number of draws requested after d.
- Independence across tracts and across variables within a tract (no covariance; the Census tables used
  here do not publish it). The scoring function is a closure with fixed weights (the spec's default design).
- Sampling is by inverse CDF of the truncated normal, which is vectorized and fast enough for ~85k tracts x
  tens of variables x 500 draws. Truncation shifts the mean of values near a bound (for example an estimate
  of 0 becomes a half-normal draw); this is the spec's stated convention.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.special import ndtr, ndtri
from scipy.stats import rankdata

from tractwise.registry import Registry

DEFAULT_DRAWS = 500
DEFAULT_SEED = 20261208


def variable_bounds(registry: Registry, names: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
    """Valid range per variable: proportions [0, 1]; Gini [0, 1]; the SNAP-net-of-poverty residual [-1, 1];
    medians and ratios [0, inf)."""
    lo, hi = [], []
    for n in names:
        v = registry.by_id[n]
        if v.kind == "proportion" or n == "INC_GINI":
            lo.append(0.0), hi.append(1.0)
        elif v.kind == "derived" and v.derived_op is not None:  # Phase 3b sum/max of proportions
            lo.append(0.0), hi.append(1.0)
        elif v.kind == "derived":
            lo.append(-1.0), hi.append(1.0)
        else:
            lo.append(0.0), hi.append(np.inf)
    return np.array(lo), np.array(hi)


def sample_truncated_normal(mu: np.ndarray, se: np.ndarray, lo, hi, rng: np.random.Generator) -> np.ndarray:
    """One draw per element from N(mu, se^2) truncated to [lo, hi]. NaN mu or se gives NaN; se == 0 gives mu."""
    mu = np.asarray(mu, dtype=float)
    se = np.asarray(se, dtype=float)
    lo = np.broadcast_to(np.asarray(lo, dtype=float), mu.shape)
    hi = np.broadcast_to(np.asarray(hi, dtype=float), mu.shape)
    valid = np.isfinite(mu) & np.isfinite(se)
    out = np.full(mu.shape, np.nan)
    m = np.clip(np.where(valid, mu, 0.0), lo, hi)
    s = np.where(valid, se, 0.0)
    pos = valid & (s > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        safe_s = np.where(pos, s, 1.0)
        a = (lo - m) / safe_s
        b = (hi - m) / safe_s
        fa, fb = ndtr(a), ndtr(b)
        u = rng.random(mu.shape)
        q = np.clip(fa + u * (fb - fa), 1e-300, 1 - 1e-16)
        x = m + safe_s * ndtri(q)
    x = np.clip(x, lo, hi)
    out[valid] = np.where(pos, x, m)[valid]
    return out


# ---- reducers ----------------------------------------------------------------------------------------------


class Reducer:
    def update(self, draw: int, scores: np.ndarray) -> None:  # scores: n x m, NaN allowed
        raise NotImplementedError


class MomentReducer(Reducer):
    """Streaming (Welford) mean and sample SD across draws, per tract and score."""

    def __init__(self, n: int, m: int):
        self.count = np.zeros((n, m), dtype=np.int32)
        self.mean = np.zeros((n, m))
        self.m2 = np.zeros((n, m))

    def update(self, draw: int, scores: np.ndarray) -> None:
        ok = np.isfinite(scores)
        x = np.where(ok, scores, 0.0)
        self.count += ok
        delta = np.where(ok, x - self.mean, 0.0)
        with np.errstate(invalid="ignore", divide="ignore"):
            self.mean += np.where(ok, delta / np.maximum(self.count, 1), 0.0)
        self.m2 += np.where(ok, delta * (x - self.mean), 0.0)

    @property
    def sd(self) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            out = np.sqrt(self.m2 / (self.count - 1))
        out[self.count < 2] = np.nan
        return out


def percentile_rank(scores: np.ndarray) -> np.ndarray:
    """Percentile rank in (0, 1] among the valid tracts of one draw (average ranks for ties), per column."""
    out = np.full(scores.shape, np.nan)
    for j in range(scores.shape[1]):
        col = scores[:, j]
        ok = np.isfinite(col)
        if ok.any():
            out[ok, j] = rankdata(col[ok], method="average") / ok.sum()
    return out


class ClassReducer(Reducer):
    """Counts of quintile membership (0 = least deprived ... 4 = most deprived) and of the top decile."""

    def __init__(self, n: int, m: int):
        self.quintile = np.zeros((n, m, 5), dtype=np.int32)
        self.top_decile = np.zeros((n, m), dtype=np.int32)
        self.count = np.zeros((n, m), dtype=np.int32)

    def update(self, draw: int, scores: np.ndarray) -> None:
        pr = percentile_rank(scores)
        ok = np.isfinite(pr)
        q = np.clip(np.ceil(np.where(ok, pr, 0.5) * 5).astype(int) - 1, 0, 4)
        for k in range(5):
            self.quintile[:, :, k] += ok & (q == k)
        self.top_decile += ok & (pr > 0.9)
        self.count += ok

    def quintile_probabilities(self) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            return self.quintile / self.count[:, :, None]

    def top_decile_probability(self) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            return self.top_decile / self.count


class DrawStore(Reducer):
    """Stores per-draw scores (float32) and optionally percentile ranks (uint16, per-ten-thousand) for
    later quantile summaries. Use `path` to memory-map to disk (n x m x n_draws)."""

    def __init__(self, n: int, m: int, n_draws: int, *, path: Path | None = None, ranks: bool = True):
        def make(name: str, dtype):
            if path is None:
                return np.zeros((n, m, n_draws), dtype=dtype)
            path.mkdir(parents=True, exist_ok=True)
            return np.lib.format.open_memmap(path / f"{name}.npy", mode="w+", dtype=dtype, shape=(n, m, n_draws))

        self.scores = make("scores", np.float32)
        self.ranks = make("ranks", np.uint16) if ranks else None

    def update(self, draw: int, scores: np.ndarray) -> None:
        self.scores[:, :, draw] = scores.astype(np.float32)
        if self.ranks is not None:
            pr = percentile_rank(scores)
            self.ranks[:, :, draw] = np.where(np.isfinite(pr), np.round(pr * 10000), 0).astype(np.uint16)


# ---- engine ------------------------------------------------------------------------------------------------


@dataclass
class RunInfo:
    seed: int
    n_draws: int
    n_tracts: int
    variables: list[str]


def run(
    values: np.ndarray,
    se: np.ndarray,
    names: Sequence[str],
    registry: Registry,
    score_fn: Callable[[np.ndarray], np.ndarray],
    reducers: Sequence[Reducer],
    *,
    n_draws: int = DEFAULT_DRAWS,
    seed: int = DEFAULT_SEED,
    log: Callable[[str], None] | None = None,
) -> RunInfo:
    """Run the engine. `values` and `se` are n x p arrays aligned with `names`; `score_fn` maps a sampled
    n x p array to an n x m score array (fixed weights; NaN where a score is not defined)."""
    lo, hi = variable_bounds(registry, names)
    children = np.random.SeedSequence(seed).spawn(n_draws)
    for d in range(n_draws):
        rng = np.random.default_rng(children[d])
        draw = sample_truncated_normal(values, se, lo, hi, rng)
        scores = score_fn(draw)
        for r in reducers:
            r.update(d, scores)
        if log and (d + 1) % 100 == 0:
            log(f"  draw {d + 1}/{n_draws}")
    return RunInfo(seed=seed, n_draws=n_draws, n_tracts=values.shape[0], variables=list(names))
