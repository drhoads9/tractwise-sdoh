import numpy as np
import pandas as pd
import pytest

from tractwise.registry import load_registry
from tractwise.uncertainty.montecarlo import (
    ClassReducer,
    DrawStore,
    MomentReducer,
    percentile_rank,
    run,
    sample_truncated_normal,
    variable_bounds,
)
from tractwise.uncertainty.outputs import per_tract_outputs, reliability, reliability_table, region_of
from tractwise.uncertainty.reference_scorer import ReferenceScorer


def test_samples_stay_in_bounds_and_recover_moments_in_the_interior():
    rng = np.random.default_rng(0)
    mu = np.full(200_000, 0.5)
    x = sample_truncated_normal(mu, np.full_like(mu, 0.02), 0.0, 1.0, rng)
    assert x.min() >= 0 and x.max() <= 1
    assert x.mean() == pytest.approx(0.5, abs=1e-3)
    assert x.std() == pytest.approx(0.02, abs=1e-3)


def test_truncation_at_a_bound_gives_half_normal():
    rng = np.random.default_rng(1)
    x = sample_truncated_normal(np.zeros(200_000), np.full(200_000, 0.1), 0.0, 1.0, rng)
    assert x.min() >= 0
    assert x.mean() == pytest.approx(0.1 * np.sqrt(2 / np.pi), rel=0.02)  # half-normal mean


def test_zero_se_returns_estimate_and_nan_is_preserved():
    rng = np.random.default_rng(2)
    mu = np.array([0.3, np.nan, 0.4, 0.5])
    se = np.array([0.0, 0.1, np.nan, 0.1])
    x = sample_truncated_normal(mu, se, 0.0, 1.0, rng)
    assert x[0] == 0.3
    assert np.isnan(x[1]) and np.isnan(x[2])
    assert 0 <= x[3] <= 1


def test_estimate_outside_bounds_is_clipped_not_nan():
    x = sample_truncated_normal(np.array([1.2]), np.array([0.05]), 0.0, 1.0, np.random.default_rng(3))
    assert 0 <= x[0] <= 1


def test_bounds_by_kind():
    reg = load_registry()
    lo, hi = variable_bounds(reg, ["INC_POV", "INC_MEDHHI_INV", "INC_GINI", "FOOD_SNAP_NET_POV", "TRN_MEANTT"])
    assert list(lo) == [0, 0, 0, -1, 0]
    assert hi[0] == 1 and hi[2] == 1 and hi[3] == 1 and np.isinf(hi[1]) and np.isinf(hi[4])


def _toy(n=300, p=3, seed=0):
    rng = np.random.default_rng(seed)
    values = rng.uniform(0.1, 0.9, (n, p))
    se = np.full((n, p), 0.03)
    return values, se


def _identity_registry_names():
    reg = load_registry()
    return reg, ["INC_POV", "INC_UNEMP", "HOU_CROWD"]


def test_engine_is_reproducible_and_independent_of_draw_count_prefix():
    reg, names = _identity_registry_names()
    values, se = _toy()
    score = lambda x: x.mean(axis=1, keepdims=True)  # noqa: E731

    def go(n_draws):
        store = DrawStore(len(values), 1, n_draws)
        run(values, se, names, reg, score, [store], n_draws=n_draws, seed=7)
        return store.scores

    a, b, c = go(10), go(10), go(25)
    assert np.array_equal(a, b)
    assert np.array_equal(a, c[:, :, :10])  # draw d depends only on (seed, d)


def test_moment_reducer_matches_stored_draws():
    reg, names = _identity_registry_names()
    values, se = _toy()
    score = lambda x: x.sum(axis=1, keepdims=True)  # noqa: E731
    mom, store = MomentReducer(len(values), 1), DrawStore(len(values), 1, 200, ranks=False)
    run(values, se, names, reg, score, [mom, store], n_draws=200, seed=3)
    s = store.scores[:, 0, :].astype(float)
    assert mom.mean[:, 0] == pytest.approx(s.mean(axis=1), abs=1e-5)
    assert mom.sd[:, 0] == pytest.approx(s.std(axis=1, ddof=1), abs=1e-5)
    # sum of 3 independent SE 0.03 inputs -> SD about 0.052
    assert np.median(mom.sd) == pytest.approx(0.03 * np.sqrt(3), rel=0.1)


def test_memmapped_store(tmp_path):
    reg, names = _identity_registry_names()
    values, se = _toy(50)
    store = DrawStore(50, 1, 5, path=tmp_path / "mc")
    run(values, se, names, reg, lambda x: x.mean(axis=1, keepdims=True), [store], n_draws=5, seed=1)
    assert (tmp_path / "mc" / "scores.npy").is_file() and (tmp_path / "mc" / "ranks.npy").is_file()


def test_percentile_rank_handles_nan_and_ties():
    pr = percentile_rank(np.array([[1.0], [2.0], [np.nan], [2.0], [4.0]]))
    assert np.isnan(pr[2, 0])
    assert pr[0, 0] == 0.25 and pr[4, 0] == 1.0 and pr[1, 0] == pr[3, 0] == 0.625


def test_class_probabilities_sum_to_one_and_are_deterministic_when_se_is_zero():
    reg, names = _identity_registry_names()
    values, _ = _toy(500)
    cls = ClassReducer(500, 1)
    run(values, np.zeros_like(values), names, reg, lambda x: x.mean(axis=1, keepdims=True), [cls], n_draws=20, seed=1)
    qp = cls.quintile_probabilities()
    assert np.allclose(qp.sum(axis=2), 1)
    assert set(np.unique(qp)) <= {0.0, 1.0}  # no noise -> every tract keeps its quintile
    assert cls.top_decile_probability().mean() == pytest.approx(0.1, abs=0.01)


def test_noise_lowers_stability_and_reliability():
    reg, names = _identity_registry_names()
    values, se = _toy(2000)
    score = lambda x: x.mean(axis=1, keepdims=True)  # noqa: E731
    out = {}
    for label, s in (("small", se * 0.1), ("large", se * 3)):
        mom, cls = MomentReducer(2000, 1), ClassReducer(2000, 1)
        run(values, s, names, reg, score, [mom, cls], n_draws=100, seed=5)
        point = score(values)
        rel = reliability(point[:, 0], mom.sd[:, 0])
        stable = (cls.quintile_probabilities().max(axis=2) >= 0.8).mean()
        out[label] = (rel, stable)
    assert out["small"][0] > out["large"][0]
    assert out["small"][1] > out["large"][1]
    assert out["small"][0] > 0.99


def test_per_tract_outputs_columns_and_intervals():
    reg, names = _identity_registry_names()
    values, se = _toy(400)
    score = lambda x: x.mean(axis=1, keepdims=True)  # noqa: E731
    mom, cls, store = MomentReducer(400, 1), ClassReducer(400, 1), DrawStore(400, 1, 200)
    run(values, se, names, reg, score, [mom, cls, store], n_draws=200, seed=9)
    geoid = pd.Series([f"{i:011d}" for i in range(400)])
    df = per_tract_outputs(geoid, ["idx"], score(values), mom, cls, store)["idx"]
    assert {"score", "se", "lo95", "hi95", "pct_rank", "pct_lo95", "pct_hi95", "p_top_decile", "quintile_stable"} <= set(df)
    assert (df.lo95 <= df.score + 1e-6).mean() > 0.95 and (df.hi95 >= df.score - 1e-6).mean() > 0.95
    assert (df.pct_lo95 <= df.pct_hi95).all()
    # approximately 95% of point scores should be inside a 95% interval around the mean draw; here the
    # interval is centred on the point score so coverage of the mean draw is near-perfect
    assert ((df.hi95 - df.lo95) / 2 / df.se).median() == pytest.approx(1.96, abs=0.15)


def test_reliability_table_and_regions():
    point = pd.DataFrame({"a": np.arange(100.0)})
    sd = pd.DataFrame({"a": np.full(100, 1.0)})
    groups = {"half": pd.Series(["x"] * 50 + ["y"] * 50)}
    t = reliability_table(point, sd, groups)
    assert set(t.group) == {"all", "half"}
    assert t[t.group == "all"].reliability.iloc[0] == pytest.approx(1 - 1 / np.var(np.arange(100.0), ddof=1))
    assert list(region_of(pd.Series(["06001000100", "36061000100", "48201000100", "17031000100"]))) == [
        "West", "Northeast", "South", "Midwest"]


def test_reference_scorer_defined_only_when_all_core_variables_present():
    reg = load_registry()
    names = ["INC_UNEMP", "INC_MEDHHI_INV", "INC_POV", "HOU_PLUMB", "HOU_KITCH", "HOU_MOBILE", "HOU_CROWD",
             "TRN_LONG45", "TRN_LONG60", "TRN_NOVEH"]
    rng = np.random.default_rng(0)
    pt = rng.uniform(0.01, 0.3, (200, len(names)))
    pt[:, 1] = rng.uniform(30_000, 120_000, 200)
    sc = ReferenceScorer(reg, names, pt)
    x = pt.copy()
    x[0, 2] = np.nan  # INC_POV missing -> income domain, and so the composite, undefined; housing still defined
    out = sc(x)
    assert np.isnan(out[0, 0]) and np.isnan(out[0, 3]) and np.isfinite(out[0, 1]) and np.isfinite(out[0, 2])
    # higher income lowers deprivation (orientation "inv")
    hi, lo = pt.copy(), pt.copy()
    hi[:, 1] += 50_000
    assert (sc(hi)[:, 0] < sc(lo)[:, 0]).all()
