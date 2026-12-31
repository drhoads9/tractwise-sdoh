"""Monte Carlo engine for block-group deprivation indices (Paper A, phase A2): ADI (reconstructed) and CDI (CMS code).

Design (see docs/paper_A_plan.md section 4):
* A `McSpec` holds, for the block groups scored at the point estimate, the draw centre `mu` and standard error `se` of every input/component,
  the (fixed) shrinkage weights `w` and tract reference values `Z`, and the fixed linear score weights. Suppression flags, the scored set, the
  shrinkage weights, the PCA weights and the CDI standardization constants are held at their point-estimate values.
* One draw: truncated-normal inputs (independent across inputs and block groups), in-draw shrinkage x = w*x_draw + (1-w)*Z, optional log of
  selected columns, linear score, national percentile among the scored block groups, stored as uint8 (1-100).
* Draw d depends only on (seed, d): `SeedSequence(seed).spawn(n_draws)[d]`; results do not depend on chunking or the number of workers.
* Output: `pct.npy`, a uint8 memory-mapped matrix (n_draws x n_scored), plus `meta.json` and `index.npy`.
"""

from __future__ import annotations

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri
from scipy.stats import rankdata

# ----------------------------------------------------------------------------------------------- sampler


def truncated_normal(mu: np.ndarray, se: np.ndarray, lo: np.ndarray, hi: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """One draw per element of N(mu, se^2) truncated to [lo, hi] (mu is first clipped into the bounds; se == 0 returns the clipped mu).

    Plain normal draws are used where they land inside the bounds; the few that do not are replaced by an inverse-CDF truncated draw, which gives
    exactly the truncated-normal distribution overall and avoids evaluating the normal CDF for every element."""
    mu = np.clip(mu, lo, hi)
    x = mu + se * rng.standard_normal(mu.shape)
    bad = (x < lo) | (x > hi)
    if bad.any():
        i, j = np.nonzero(bad)
        m, s, l, h = mu[i, j], se[i, j], lo[j], hi[j]
        s_safe = np.where(s > 0, s, 1.0)
        fa, fb = ndtr((l - m) / s_safe), ndtr((h - m) / s_safe)
        q = np.clip(fa + rng.random(len(i)) * (fb - fa), 1e-300, 1 - 1e-16)
        y = np.clip(m + s_safe * ndtri(q), l, h)
        x[i, j] = np.where(s > 0, y, m)
    return x


def copula_transform(mu: np.ndarray, noise: np.ndarray, sig: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """Gaussian-copula step for the covariance mode: `noise` ~ N(0, C) jointly (sig = sqrt(diag C), 0 = no noise); each coordinate is mapped through its
    own truncated-normal marginal N(mu, sig^2) on [lo, hi]. Marginals are exactly truncated normal (as in the independent mode); the dependence is the
    Gaussian copula of C (exactly C when the bounds do not bind)."""
    m = np.clip(mu, lo, hi)
    s = np.where(sig > 0, sig, 1.0)
    fa, fb = ndtr((lo - m) / s), ndtr((hi - m) / s)
    u = ndtr(noise / s)
    q = np.clip(fa + u * (fb - fa), 1e-300, 1 - 1e-16)
    y = np.clip(m + s * ndtri(q), lo, hi)
    return np.where(sig > 0, y, m)


# ----------------------------------------------------------------------------------------------- spec


@dataclass
class McSpec:
    name: str
    index: np.ndarray  # GEOIDs of the scored block groups (rows)
    cols: list[str]
    mu: np.ndarray  # m x p
    se: np.ndarray  # m x p (finite, >= 0)
    lo: np.ndarray  # p
    hi: np.ndarray  # p
    w: np.ndarray  # m x p shrinkage weight on the block-group value (1 = not shrunk)
    Z: np.ndarray  # m x p tract reference value (ignored where w == 1)
    weights: np.ndarray  # p linear score weights
    log_cols: list[int] = field(default_factory=list)  # applied after shrinkage, before the score
    offset: float = 0.0
    rank: str = "adi"  # adi: ceil(100 * mid-rank share); cdi: floor(100 * rank / (n + 1)) + 1
    zse: np.ndarray | None = None  # m x p SE of the tract reference (optional "reference noise" sensitivity)
    tract_idx: np.ndarray | None = None  # m, integer id of the parent tract (shared reference noise)
    source: dict[str, np.ndarray] = field(default_factory=dict)  # col -> m labels of the SE source (for reporting)
    # Covariance-preserving mode ("cov"): the columns with block-group replicates are drawn jointly from a normal with the replicate covariance
    # (4/80 * sum_r d_r d_r'), as sqrt factor A (m x pc x pc); `se_ind` is the independent part (zero where the joint draw covers the column).
    cov_cols: list[int] | None = None
    cov_A: np.ndarray | None = None
    se_ind: np.ndarray | None = None
    cov_sd: np.ndarray | None = None  # m x pc, sqrt(diag C) (computed on demand if absent)
    meta: dict = field(default_factory=dict)

    @property
    def m(self) -> int:
        return len(self.index)

    def fingerprint(self) -> str:
        h = hashlib.sha256()
        for a in (self.mu, self.se, self.w, self.Z, self.weights, self.lo, self.hi):
            h.update(np.ascontiguousarray(np.nan_to_num(a, nan=-9.99e99)).tobytes())
        h.update(self.name.encode() + self.rank.encode() + str(self.log_cols).encode() + str(self.offset).encode())
        return h.hexdigest()[:16]


def percentile(score: np.ndarray, rank: str) -> np.ndarray:
    """National percentile (1-100) among the rows of `score` (all scored)."""
    r = rankdata(score, method="average")
    n = len(score)
    if rank == "adi":
        p = np.ceil(r / n * 100.0)
    else:
        p = np.floor(r * 100.0 / (n + 1)) + 1.0
    return np.clip(p, 1, 100).astype(np.uint8)


def draw_x(spec: McSpec, rng: np.random.Generator, active: np.ndarray | None = None, ref_noise: bool = False, cov: bool = False) -> np.ndarray:
    """One draw of the final (shrunk) inputs, m x p. `active` (bool, p) restricts noise to those columns (the others stay at mu)."""
    base_se = spec.se_ind if (cov and spec.cov_A is not None) else spec.se
    se = base_se if active is None else base_se * active[None, :]
    x = truncated_normal(spec.mu, se, spec.lo, spec.hi, rng)
    if cov and spec.cov_A is not None:
        z = rng.standard_normal((spec.m, len(spec.cov_cols))).astype(np.float32)
        noise = np.einsum("mkl,ml->mk", spec.cov_A, z).astype(np.float64)
        sig = spec.cov_sd if spec.cov_sd is not None else np.sqrt(np.einsum("mkl,mkl->mk", spec.cov_A, spec.cov_A, dtype=np.float64))
        cc = spec.cov_cols
        keep = x[:, cc]  # independent part (zero-noise centre where the joint draw covers the column)
        if active is not None:
            sig = sig * active[cc][None, :]
        x[:, cc] = np.where(sig > 0, copula_transform(spec.mu[:, cc], noise, sig, spec.lo[cc], spec.hi[cc]), keep)
    return x


def fast_drawer(spec: McSpec):
    """Callable rng -> draw, identical to `draw_x(spec, rng, cov=True)`, with the constants of the copula step computed once."""
    if spec.cov_A is None:
        return lambda rng: draw_x(spec, rng, cov=True)
    cc = spec.cov_cols
    sig = spec.cov_sd if spec.cov_sd is not None else np.sqrt(np.einsum("mkl,mkl->mk", spec.cov_A, spec.cov_A, dtype=np.float64))
    lo, hi = spec.lo[cc], spec.hi[cc]
    m = np.clip(spec.mu[:, cc], lo, hi)
    s = np.where(sig > 0, sig, 1.0)
    fa, fb = ndtr((lo - m) / s), ndtr((hi - m) / s)
    span, on = fb - fa, sig > 0

    def draw(rng):
        x = truncated_normal(spec.mu, spec.se_ind, spec.lo, spec.hi, rng)
        z = rng.standard_normal((spec.m, len(cc))).astype(np.float32)
        noise = np.einsum("mkl,ml->mk", spec.cov_A, z).astype(np.float64)
        q = np.clip(fa + ndtr(noise / s) * span, 1e-300, 1 - 1e-16)
        y = np.where(sig > 0, np.clip(m + s * ndtri(q), lo, hi), m)
        x[:, cc] = np.where(on, y, x[:, cc])
        return x

    return draw


def check_ref_noise(spec: McSpec) -> None:
    """Reference noise needs `zse` and `tract_idx`; `zse` must be finite wherever an input is shrunk."""
    if spec.zse is None or spec.tract_idx is None:
        raise ValueError(f"ref_noise requested but spec {spec.name!r} has no zse / tract_idx")
    if not np.isfinite(spec.zse[spec.w < 1]).all():
        raise ValueError(f"ref_noise requested but spec {spec.name!r} has missing zse for shrunk inputs")


def draw_score(spec: McSpec, rng: np.random.Generator, active: np.ndarray | None = None, ref_noise: bool = False, cov: bool = False) -> np.ndarray:
    """One draw -> score vector before ranking. `ref_noise` adds independent noise to each tract reference (one draw per tract), bounded like the inputs;
    unshrunk inputs get none. Noise shared with the block groups is in `refnoise.py`."""
    if ref_noise:
        check_ref_noise(spec)
    x = draw_x(spec, rng, active, ref_noise=False, cov=cov)
    z = spec.Z
    if ref_noise:
        nt = int(spec.tract_idx.max()) + 1
        shrunk = spec.w < 1
        zse = np.where(shrunk, spec.zse, 0.0)
        z = np.where(shrunk, np.clip(z + zse * rng.standard_normal((nt, spec.Z.shape[1]))[spec.tract_idx], spec.lo, spec.hi), z)
    x = spec.w * x + (1.0 - spec.w) * z
    for c in spec.log_cols:
        x[:, c] = np.log(x[:, c])
    return x @ spec.weights + spec.offset


def draw_pct(spec: McSpec, rng: np.random.Generator, active: np.ndarray | None = None, ref_noise: bool = False, cov: bool = False) -> np.ndarray:
    """One draw -> uint8 percentile vector."""
    return percentile(draw_score(spec, rng, active, ref_noise, cov), spec.rank)


def point_score(spec: McSpec) -> np.ndarray:
    """The point-estimate score implied by the spec (no noise)."""
    x = spec.w * spec.mu + (1.0 - spec.w) * spec.Z
    for c in spec.log_cols:
        x[:, c] = np.log(x[:, c])
    return x @ spec.weights + spec.offset


def point_pct(spec: McSpec) -> np.ndarray:
    """The point-estimate percentile implied by the spec (no noise); must equal the pipeline's own percentile."""
    return percentile(point_score(spec), spec.rank)


def score_sd(spec: McSpec, n_draws: int, seed: int, *, cov: bool = False, n_jobs: int = 3, chunk: int = 25, check=None) -> np.ndarray:
    """Per-row SD (ddof=1) of the drawn score over draws 0..n_draws-1 of `seed`, accumulated in memory with running sums (no store).
    Sums are kept per fixed chunk and combined in order, so the result does not depend on `n_jobs`. `check(d, score)` is called for every draw."""
    kids = np.random.SeedSequence(seed).spawn(n_draws)
    shift = point_score(spec)  # centring keeps the running sums numerically stable

    def work(d0):
        s1, s2 = np.zeros(spec.m), np.zeros(spec.m)
        for d in range(d0, min(d0 + chunk, n_draws)):
            sc = draw_score(spec, np.random.default_rng(kids[d]), cov=cov)
            if check is not None:
                check(d, sc)
            v = sc - shift
            s1 += v
            s2 += v * v
        return s1, s2

    t1, t2 = np.zeros(spec.m), np.zeros(spec.m)
    with ThreadPoolExecutor(n_jobs) as pool:
        for s1, s2 in pool.map(work, range(0, n_draws, chunk)):
            t1 += s1
            t2 += s2
    return np.sqrt(np.maximum(t2 - t1 * t1 / n_draws, 0.0) / (n_draws - 1))


# ----------------------------------------------------------------------------------------------- runner

_G: dict = {}


def _work(args):
    d0, d1, store, seed, n_draws, active, ref_noise, cov = args
    spec: McSpec = _G["spec"]
    kids = np.random.SeedSequence(seed).spawn(n_draws)
    mm = np.load(store / "pct.npy", mmap_mode="r+")
    for d in range(d0, d1):
        mm[d, :] = draw_pct(spec, np.random.default_rng(kids[d]), active, ref_noise, cov)
    mm.flush()
    return d1 - d0


def run(spec: McSpec, store: Path, n_draws: int, seed: int, *, active: list[str] | None = None, ref_noise: bool = False, cov: bool = False, n_jobs: int = 6,
        log=print) -> Path:
    """Run all draws and write the uint8 rank store. Returns the store directory."""
    if ref_noise:
        check_ref_noise(spec)
    store = Path(store)
    store.mkdir(parents=True, exist_ok=True)
    act = None if active is None else np.array([c in active for c in spec.cols])
    mm = np.lib.format.open_memmap(store / "pct.npy", mode="w+", dtype=np.uint8, shape=(n_draws, spec.m))
    del mm
    np.save(store / "index.npy", spec.index.astype("U12"))
    meta = {"name": spec.name, "seed": seed, "n_draws": n_draws, "n_scored": spec.m, "cols": spec.cols, "rank": spec.rank, "active": active, "ref_noise": ref_noise, "cov": cov,
            "fingerprint": spec.fingerprint(), "meta": spec.meta, "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    _G["spec"] = spec
    chunk = max(1, int(np.ceil(n_draws / (n_jobs * 4))))
    tasks = [(d, min(d + chunk, n_draws), store, seed, n_draws, act, ref_noise, cov) for d in range(0, n_draws, chunk)]
    t0 = time.time()
    if n_jobs <= 1:
        for t in tasks:
            _work(t)
    else:
        # threads, not forked processes: fork after the parent has used the platform BLAS/LAPACK (Accelerate on macOS) can deadlock, and threads share the
        # large spec without copying it. numpy releases the GIL in the heavy operations (random numbers, sorting, linear algebra).
        with ThreadPoolExecutor(n_jobs) as pool:
            done = 0
            for k in pool.map(_work, tasks):
                done += k
                if log and (done % max(1, n_draws // 5) < chunk):
                    log(f"  {done}/{n_draws} draws ({time.time() - t0:.0f}s)")
    meta["seconds"] = round(time.time() - t0, 1)
    (store / "meta.json").write_text(json.dumps(meta, indent=1, default=str))
    return store


# ----------------------------------------------------------------------------------------------- summaries


def open_store(store: Path) -> tuple[np.ndarray, np.ndarray, dict]:
    store = Path(store)
    return np.load(store / "pct.npy", mmap_mode="r"), np.load(store / "index.npy"), json.loads((store / "meta.json").read_text())


def summarize(store: Path, cutoffs: tuple[int, ...] = (85, 90), strict: bool = False, block: int = 20000) -> pd.DataFrame:
    """Per scored block group: mean/SD of the percentile, 2.5/97.5% quantiles, and p_above(c) = share of draws with pct >= c (> c if strict)."""
    mm, index, _ = open_store(store)
    n_draws, m = mm.shape
    out = {k: np.empty(m) for k in ("mean", "sd", "q025", "q975", "q05", "q95")}
    for c in cutoffs:
        out[f"p_above{c}"] = np.empty(m)
    for i in range(0, m, block):
        x = np.asarray(mm[:, i : i + block], dtype=np.float32)
        out["mean"][i : i + block] = x.mean(0)
        out["sd"][i : i + block] = x.std(0, ddof=1)
        q = np.percentile(x, [2.5, 97.5, 5, 95], axis=0)
        out["q025"][i : i + block], out["q975"][i : i + block], out["q05"][i : i + block], out["q95"][i : i + block] = q
        for c in cutoffs:
            out[f"p_above{c}"][i : i + block] = ((x > c) if strict else (x >= c)).mean(0)
    return pd.DataFrame(out, index=pd.Index(index, name="GEOID"))
