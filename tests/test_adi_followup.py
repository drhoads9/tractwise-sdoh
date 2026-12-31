"""Tests for the revised H4/H5 analyses and the reference-noise run."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from tests.test_adi_a2 import toy_spec
from tractwise.adi import h4, h5, mc
from tractwise.adi import refnoise as RN
from tractwise.shrinkage import tract_shrink


# ------------------------------------------------------------------------------------------------ H4
def test_signal_shares_and_effective_n():
    x = np.random.default_rng(0).normal(size=(5000, 4))
    s = h4.signal_shares(x, np.ones(4))
    assert np.isclose(s.sum(), 1) and 3.9 < h4.effective_n(s) <= 4
    assert np.isclose(h4.effective_n([1, 0, 0]), 1)


def test_decompose_shares_sum_to_one_and_match_analytic():
    sp = toy_spec(m=400)
    sp.mu = np.full_like(sp.mu, 50.0)
    sp.se = np.tile([4.0, 4.0, 4.0], (400, 1))
    sp.w = np.ones_like(sp.w)
    sp.mu = sp.mu + np.random.default_rng(1).normal(0, 3, sp.mu.shape)
    x0 = h4.final_inputs(sp, sp.mu)
    vs = [h4.Variant("base", "a", x0, sp.weights, None, (50, 80)), h4.Variant("s", "b", x0, sp.weights, h4._scaled(np.array([2.0, 1, 1])), (50,))]
    sh, met = h4.decompose(sp, vs, n=200, seed=1, cov=False, n_jobs=2)
    assert np.allclose(sh.groupby(["scenario", "window"])["noise"].sum(), 1)
    want = sp.weights**2 / (sp.weights**2).sum()
    for w in ("all", "50"):
        got = sh[(sh.scenario == "base") & (sh.window == w)]["noise"].to_numpy()
        assert np.allclose(got, want, atol=0.03)
    w2 = sp.weights**2 * [4, 1, 1]
    assert np.allclose(sh[(sh.scenario == "s") & (sh.window == "all")]["noise"], w2 / w2.sum(), atol=0.03)
    assert len(met) == 3 and (met.n_draws == 200).all()


def test_groups_cover_cdi_inputs():
    from tractwise.cdi import build as C

    assert sorted(h4.GROUP_OF) == sorted(c.id for c in C.components())
    assert set(h4.LABELS) == set(h4.GROUP_OF)


def test_variant_weights_isolate_standardization():
    sp = toy_spec(m=500)
    sp.cols = ["Pop_bel_150", "Med_home_val", "No_ins"]
    sp.mu = sp.mu * [0.01, 1000, 0.01]
    sp.Z = sp.Z * [0.01, 1000, 0.01]
    sd = h4.final_inputs(sp, sp.mu).std(0, ddof=1)
    sp.weights = np.array([0.5, -0.5, 0.2]) / sd
    w = h4.variant_weights(sp, ["z_pca", "raw_pca", "z_singh", "raw_singh"])
    assert np.allclose(w["raw_pca"], [50, -0.5, 20])
    assert np.allclose(w["z_singh"][:2] * sd[:2], w["raw_singh"][:2] / [100, 1]) and w["z_singh"][2] == 0


# ------------------------------------------------------------------------------------------------ H5
def test_disagreement_common_cutoff():
    P = pd.DataFrame({"adi": [90, 90, 80, 10], "zadi": [90, 10, 85, 10], "cdi": [90, 10, 90, 90], "rawcdi": [90, 90, 10, 10]})
    r = h5.disagreement(P, 80)
    assert r["disagree"] == 3 and r["disagree_z"] == 1 and np.isclose(r["removed"], 2 / 3) and r["recreated"] == 1


def test_noise_comparison():
    r = h5.noise_comparison([90, 90, 10, 10], [10, 10, 10, 90], [1.0, 0.5, 0.0, 0.0], [0.0, 0.0, 0.0, 0.9], 80)
    assert r["disagree"] == 3 and np.isclose(r["confident"], 2 / 3)
    assert np.isclose(r["noise_adi"], 0.5) and np.isclose(r["ratio_adi"], 6) and np.isclose(r["noise_cdi"], 0.1)


# ------------------------------------------------------------------------------------------------ reference noise
def test_ref_noise_hook():
    sp = toy_spec(m=100)
    with pytest.raises(ValueError):
        mc.draw_score(sp, np.random.default_rng(0), ref_noise=True)
    sp.w[:, 2] = 1.0
    sp.w[:, :2] = 0.5
    sp.tract_idx = np.arange(100) // 4
    sp.zse = np.full_like(sp.mu, 1e6)
    sp.zse[:, 2] = np.nan
    sp.se = np.zeros_like(sp.se)
    sc = mc.draw_score(sp, np.random.default_rng(0), ref_noise=True)
    assert np.isfinite(sc).all()
    # Z stays inside [0, 100]
    rest = sc - (0.5 * sp.mu[:, :2]) @ sp.weights[:2] - sp.mu[:, 2] * sp.weights[2]
    assert (rest >= 50 * -0.5 - 1e-6).all() and (rest <= 50 + 1e-6).all()
    sp.zse[0, 0] = np.nan
    with pytest.raises(ValueError):
        mc.draw_score(sp, np.random.default_rng(0), ref_noise=True)


def _frames(nt=150, b=3):
    rng = np.random.default_rng(3)
    idx = pd.Index([f"10001{t:06d}{i}" for t in range(nt) for i in range(b)])
    tr = pd.Index(sorted(set(idx.str[:11])))
    cols = ["a", "b", "c"]
    base = pd.DataFrame(rng.uniform(30, 60, (nt, 3)), index=tr, columns=cols)
    vals = pd.DataFrame(base.reindex(idx.str[:11]).to_numpy() + rng.normal(0, 5, (len(idx), 3)), index=idx, columns=cols)
    moe = pd.DataFrame(rng.uniform(3, 9, vals.shape), index=idx, columns=cols)
    den = pd.DataFrame(rng.uniform(50, 150, vals.shape), index=idx, columns=cols)
    g = pd.Series(idx.str[:11], index=idx)
    tden = den.groupby(g).sum()
    tv = (vals * den).groupby(g).sum() / tden
    return vals, moe, tv, tv * 0 + 3.0, den, tden


def _spec(fr, drop=()):
    vals, moe, tv, *_ = fr
    g = pd.Series(vals.index.str[:11], index=vals.index)
    _, w = tract_shrink(vals, moe, tv, g)
    keep = ~np.isin(np.arange(len(vals)), drop)
    return mc.McSpec(name="t", index=vals.index.to_numpy()[keep], cols=list(vals.columns), mu=vals.to_numpy()[keep], se=moe.to_numpy()[keep] / 1.645, lo=np.zeros(3),
                     hi=np.full(3, 100.0), w=w.to_numpy()[keep], Z=tv.reindex(g).to_numpy()[keep], weights=np.array([1.0, -0.5, 0.3]), rank="cdi")


def test_model_reproduces_pipeline_weights_and_shared_noise():
    fr = _frames()
    sp = _spec(fr, drop=(0,))
    rm = RN.build_model("cdi", sp, frames=fr)
    assert np.allclose(RN.reweight(sp, rm, sp.mu, sp.Z), sp.w)
    assert np.allclose(RN.to_score(sp, RN.shrunk_inputs(sp, rm, sp.mu, None, "fixed")), mc.point_score(sp))
    cov = rm.M @ rm.a
    assert (cov[0] < 1).all() and (rm.resid[0] > 0).all() and np.allclose(cov[1:], 1) and np.allclose(rm.resid[1:], 0, atol=1e-6)
    x = sp.mu.copy()
    x[5] += 3
    z = RN.tract_draw(sp, rm, x, np.zeros_like(rm.Zt), "shared")
    assert np.allclose(z[rm.tid[5]] - rm.Zt[rm.tid[5]], 3 * rm.a[5])
    tot = np.sqrt(rm.implied**2 + rm.resid**2) * rm.scale
    assert np.allclose(tot, rm.zse)


def test_shared_noise_adds_more_variance_than_independent():
    fr = _frames(nt=100)
    sp = _spec(fr)
    rm = RN.build_model("cdi", sp, frames=fr)
    rm.zse = rm.implied.copy()
    rm.calib = RN.fit_calibration(sp, rm, n_pilot=10, n_jobs=1)
    rng = np.random.default_rng(0)
    out = {v: [] for v in ["fixed", *RN.VARIANTS, "reweighted"]}
    ws = []
    for _ in range(150):
        x, r = mc.draw_x(sp, rng), rng.standard_normal(rm.Zt.shape)
        ys = RN.all_variants(sp, rm, x, r, list(out))
        for v in out:
            out[v].append(RN.to_score(sp, ys[v]))
        ws.append(RN.reweight(sp, rm, x, RN.tract_draw(sp, rm, x, r, "shared")[rm.tid], rm.calib).mean())
    for v in out:
        assert np.allclose(ys[v], RN.shrunk_inputs(sp, rm, x, r, v))
    sd = {v: np.std(o, 0).mean() for v, o in out.items()}
    assert sd["fixed"] < sd["independent"] < sd["shared"] < sd["reweighted"]
    assert abs(np.mean(ws) - sp.w.mean()) < 0.02


def test_run_draws_and_subset(tmp_path):
    fr = _frames(nt=60)
    sp = _spec(fr)
    rm = RN.build_model("cdi", sp, frames=fr)
    rm.calib = np.ones(3)
    sub, r2 = RN.subset(sp, rm, np.arange(30, 90))
    assert np.allclose(RN.reweight(sub, r2, sub.mu, sub.Z), sub.w)
    base = np.load(mc.run(sp, tmp_path / "b", 6, RN.SEED, cov=True, n_jobs=1, log=None) / "pct.npy")
    plan = {"shared": 6, "independent": 4}
    st = {v: tmp_path / v for v in plan}
    sd = RN.run_draws("cdi", sp, rm, plan, n_jobs=2, base_store=base, log=None, stores=st)
    assert mc.open_store(st["shared"])[0].shape == (6, sp.m) and mc.open_store(st["independent"])[0].shape == (4, sp.m) and (sd > 0).all()
    with pytest.raises(RuntimeError):
        RN.run_draws("cdi", replace(sp), rm, plan, n_jobs=1, base_store=base * 0, log=None, stores=st)


def test_derive_matches_cdi_definitions():
    from tractwise.cdi import build as C

    c = next(c for c in C.components() if c.kind == "ratio100")
    df = pd.DataFrame(0.0, index=range(3), columns=[k + "E" for k in [*c.num, *c.den]])
    df[next(iter(c.num)) + "E"], df[next(iter(c.den)) + "E"] = [10, 0, 5], [20, 4, 0]
    got = RN._derive("ratio100", np.array([10.0, 0, 5]), np.array([20.0, 4, 0]))
    assert np.allclose(got, C.component_values(df)[c.id].to_numpy(), equal_nan=True)


def test_fast_drawer_is_identical():
    sp = toy_spec(m=200)
    sp.cov_cols = [0, 2]
    sp.cov_A = np.broadcast_to(np.array([[2.0, 0.0], [1.0, 1.5]], np.float32), (200, 2, 2)).copy()
    sp.cov_A[:20] = 0
    sp.cov_sd = np.sqrt(np.einsum("mkl,mkl->mk", sp.cov_A, sp.cov_A, dtype=np.float64)).astype(np.float32)
    sp.se_ind = sp.se.copy()
    sp.se_ind[20:, [0, 2]] = 0.0
    assert np.array_equal(mc.fast_drawer(sp)(np.random.default_rng(4)), mc.draw_x(sp, np.random.default_rng(4), cov=True))


def test_stylized_check_calibration():
    r = RN.stylized_check(cases=((3, 1.0),), nt=3000, reps=80).iloc[0]
    assert r.truth_rew < r.truth_shared and abs(r.obs_cal - r.truth_rew) < abs(r.obs_rew - r.truth_rew)
