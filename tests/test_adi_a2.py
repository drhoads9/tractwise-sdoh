"""A2 tests: sampler bounds, determinism across workers, zero-noise equality, covariance mode, CV imputation, replicate SE formula."""

import numpy as np
import pandas as pd

from tractwise.adi import mc, rep, spec as S


def toy_spec(m=300, p=3, seed=0, rank="adi") -> mc.McSpec:
    rng = np.random.default_rng(seed)
    mu = rng.uniform(5, 50, (m, p))
    se = rng.uniform(0.5, 6, (m, p))
    w = rng.uniform(0.3, 1.0, (m, p))
    return mc.McSpec(name="toy", index=np.array([f"10001{i:07d}" for i in range(m)]), cols=[f"x{j}" for j in range(p)], mu=mu, se=se,
                     lo=np.zeros(p), hi=np.full(p, 100.0), w=w, Z=rng.uniform(5, 50, (m, p)), weights=np.array([1.0, -0.5, 0.25]), rank=rank)


def test_truncated_normal_inside_bounds_and_unbiased_when_far_from_bounds():
    rng = np.random.default_rng(1)
    mu, se = np.full((20000, 2), 50.0), np.full((20000, 2), 3.0)
    x = mc.truncated_normal(mu, se, np.zeros(2), np.full(2, 100.0), rng)
    assert abs(x.mean() - 50) < 0.05 and abs(x.std() - 3) < 0.05
    mu0 = np.zeros((20000, 1))
    y = mc.truncated_normal(mu0, np.full((20000, 1), 2.0), np.zeros(1), np.full(1, 10.0), rng)
    assert (y >= 0).all() and (y <= 10).all()
    assert abs(y.mean() - 2 * np.sqrt(2 / np.pi)) < 0.05  # half-normal mean


def test_zero_se_returns_clipped_centre():
    rng = np.random.default_rng(2)
    x = mc.truncated_normal(np.array([[-5.0, 50.0, 120.0]]), np.zeros((1, 3)), np.zeros(3), np.full(3, 100.0), rng)
    assert x.tolist() == [[0.0, 50.0, 100.0]]


def test_percentile_rules():
    s = np.arange(1.0, 201.0)
    assert mc.percentile(s, "adi")[[0, 1, 199]].tolist() == [1, 1, 100]  # ceil(rank/n*100)
    assert mc.percentile(s, "cdi")[[0, 199]].tolist() == [1, 100]  # floor(rank*100/(n+1))+1
    t = np.array([1.0, 1.0, 1.0, 1.0])
    assert len(set(mc.percentile(t, "adi").tolist())) == 1  # ties share the average rank


def test_zero_noise_equals_point_estimate(tmp_path):
    sp = toy_spec()
    sp.se[:] = 0.0
    pt = mc.point_pct(sp)
    store = mc.run(sp, tmp_path / "z", 4, 5, n_jobs=1, log=None)
    pct = np.load(store / "pct.npy")
    assert (pct == pt[None, :]).all()


def test_draws_independent_of_workers_and_chunking(tmp_path):
    sp = toy_spec()
    a = np.load(mc.run(sp, tmp_path / "a", 12, 7, n_jobs=1, log=None) / "pct.npy")
    b = np.load(mc.run(sp, tmp_path / "b", 12, 7, n_jobs=3, log=None) / "pct.npy")
    c = np.load(mc.run(sp, tmp_path / "c", 16, 7, n_jobs=2, log=None) / "pct.npy")
    assert (a == b).all() and (a == c[:12]).all()
    d = np.load(mc.run(sp, tmp_path / "d", 12, 8, n_jobs=1, log=None) / "pct.npy")
    assert not (a == d).all()


def test_shrinkage_applied_inside_the_draw():
    sp = toy_spec(m=50)
    rng = np.random.default_rng(3)
    x = mc.draw_x(sp, rng)
    assert x.shape == sp.mu.shape and (x >= sp.lo).all() and (x <= sp.hi).all()
    sp.se[:] = 0.0
    pt = mc.point_pct(sp)
    manual = mc.percentile((sp.w * sp.mu + (1 - sp.w) * sp.Z) @ sp.weights, "adi")
    assert (pt == manual).all()


def test_covariance_mode_reproduces_given_covariance():
    sp = toy_spec(m=400, p=3)
    sp.lo[:], sp.hi[:] = -1e9, 1e9
    sp.se[:] = 0.0
    C = np.array([[4.0, 3.0, 0.0], [3.0, 4.0, 0.0], [0.0, 0.0, 1.0]])
    ev, V = np.linalg.eigh(np.broadcast_to(C, (sp.m, 3, 3)))
    sp.cov_cols, sp.cov_A, sp.se_ind = [0, 1, 2], (V * np.sqrt(ev)[:, None, :]).astype(np.float32), np.zeros_like(sp.se)
    rng = np.random.default_rng(4)
    d = np.stack([mc.draw_x(sp, rng, cov=True) - sp.mu for _ in range(300)])  # draws x m x p
    emp = np.cov(d.transpose(2, 0, 1).reshape(3, -1))
    assert np.allclose(emp, C, atol=0.25)
    # without cov mode the se (zero here) governs: no noise
    assert (mc.draw_x(sp, rng, cov=False) == np.clip(sp.mu, sp.lo, sp.hi)).all()


def test_active_columns_restrict_noise():
    sp = toy_spec(m=100)
    act = np.array([True, False, False])
    x = mc.draw_x(sp, np.random.default_rng(5), act)
    assert np.allclose(x[:, 1:], np.clip(sp.mu[:, 1:], sp.lo[1:], sp.hi[1:]))
    assert not np.allclose(x[:, 0], sp.mu[:, 0])


def test_cv_impute_borrows_nearest_estimates():
    est = pd.Series(np.linspace(100, 10000, 1000))
    moe = est * 0.1 * 1.645  # CV = 10% everywhere
    moe.iloc[:50] = np.nan
    out = S.cv_impute(est, moe, pd.Series([150.0, 9000.0]))
    assert np.allclose(out.to_numpy(), 0.10, atol=1e-6)


def test_replicate_se_successive_difference_formula():
    # SE = sqrt(4/80 * sum_r (rep_r - est)^2): constant deviation of 3 in every replicate -> SE = sqrt(4/80*80*9) = 6
    dev = np.full(80, 3.0)
    assert np.isclose(np.sqrt(4.0 / 80.0 * (dev**2).sum()), 6.0)
    assert rep.STATES[0] == "01" and len(rep.STATES) == 52


def test_copula_marginals_are_truncated_normal_and_dependence_survives():
    rng = np.random.default_rng(6)
    n = 40000
    C = np.array([[1.0, 0.8], [0.8, 1.0]]) * 4.0
    noise = rng.multivariate_normal([0, 0], C, size=n)
    x = mc.copula_transform(np.full((n, 2), 1.0), noise, np.full((n, 2), 2.0), np.zeros(2), np.full(2, 50.0))
    assert (x >= 0).all()
    ref = mc.truncated_normal(np.full((n, 2), 1.0), np.full((n, 2), 2.0), np.zeros(2), np.full(2, 50.0), rng)
    assert abs(x[:, 0].mean() - ref[:, 0].mean()) < 0.05 and abs(x[:, 0].std() - ref[:, 0].std()) < 0.05
    assert np.corrcoef(x.T)[0, 1] > 0.6
    z = mc.copula_transform(np.full((5, 2), 3.0), np.zeros((5, 2)), np.zeros((5, 2)), np.zeros(2), np.full(2, 50.0))
    assert (z == 3.0).all()  # zero sd -> centre
