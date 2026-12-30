"""M2 (replicate-based median SEs from bin-interpolated replicate medians): interpolation, reliability rules, SE formula, joint covariance block, comparison metrics."""

import numpy as np
import pandas as pd
import pytest

from tractwise.adi import m2, mc
from tractwise.adi import spec as S
from tests.test_adi_a2 import toy_spec

LO = np.array([0.0, 10.0, 20.0, 30.0])
HI = np.array([10.0, 20.0, 30.0, np.inf])


def test_linear_interpolation_known_median():
    counts = np.array([[10, 10, 10, 0.0], [0, 0, 40, 0], [10, 10, 10, 10]])
    med, top = m2.interp(counts, LO, HI, "linear")
    assert med[0] == pytest.approx(15.0)  # half = 15: 10 below, 5 of the 10 in [10, 20)
    assert med[1] == pytest.approx(25.0)  # everything in [20, 30)
    assert med[2] == pytest.approx(20.0)
    assert not top[:2].any()


def test_open_top_bin_gives_nan_and_flag_and_empty_gives_nan():
    counts = np.array([[1, 1, 1, 10.0], [0, 0, 0, 0.0]])
    med, top = m2.interp(counts, LO, HI, "linear")
    assert np.isnan(med[0]) and top[0]
    assert np.isnan(med[1]) and not top[1]


def test_pareto_within_bounds_and_close_to_linear_for_flat_density():
    counts = np.array([[10.0, 10, 10, 10]])
    lin, _ = m2.interp(counts, LO, np.array([10.0, 20, 30, 40]), "linear")
    par, _ = m2.interp(counts, LO, np.array([10.0, 20, 30, 40]), "pareto")
    assert par[0] == pytest.approx(20.0, abs=0.05) and lin[0] == pytest.approx(20.0)


def test_replicate_se_is_successive_difference_formula():
    rng = np.random.default_rng(3)
    pt = np.array([100.0, 50.0])
    reps = pt[:, None] + rng.normal(0, [[3.0], [1.0]], (2, 80))
    nat = {"geoid": np.array(["100010000001", "100010000002"]), "point": pt, "reps": reps.astype(np.float32), "top_point": np.zeros(2, bool), "top_any_rep": np.zeros(2, bool),
           "n_total": np.array([500.0, 500.0]), "n_valid_rep": np.array([80, 80])}
    sm = m2.summary_frame(m2.MEDS[1], nat)
    assert sm["se_rep"].to_numpy() == pytest.approx(np.sqrt(4 / 80 * ((reps - pt[:, None]) ** 2).sum(1)), rel=1e-5)
    nat["n_valid_rep"] = np.array([80, 79])
    assert np.isnan(m2.summary_frame(m2.MEDS[1], nat)["se_rep"].iloc[1])  # an undefined replicate median -> no replicate SE


def _sm(**kw):
    base = {"interp": 100.0, "se_rep": 5.0, "n_total": 200.0, "top_point": False, "top_any_rep": False, "n_valid_rep": 80}
    rows = [{**base, **r} for r in kw["rows"]]
    return pd.DataFrame(rows, index=pd.Index([f"10001000000{i}" for i in range(len(rows))], name="GEOID"))


def test_reliability_rules_and_reasons():
    sm = _sm(rows=[{}, {}, {"top_any_rep": True}, {"n_total": 10.0}, {"interp": 150.0}, {"se_rep": 0.0}, {"interp": np.nan, "n_valid_rep": 0}, {}])
    pub = pd.DataFrame({"pub": [100.0, np.nan, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0], "moe": 8.0}, index=sm.index)
    r = m2.reliable(sm, pub)
    assert r["usable"].tolist() == [True, False, False, False, False, False, False, True]
    assert r["reason"].iloc[1].startswith("no published")
    assert r["reason"].iloc[2] == "open top bin"
    assert r["reason"].iloc[3].startswith("fewer than")
    assert r["reason"].iloc[4].startswith("interpolation gap")
    assert r["reason"].iloc[5] == "replicate SE = 0"
    assert r["reason"].iloc[6].startswith("no replicate")


def test_attach_cov_usable_sources_controls_the_joint_block():
    spec = toy_spec(m=40, p=3)
    spec.source = {"x0": np.array(["replicate"] * 40, dtype=object), "x1": np.array(["M2 replicate"] * 20 + ["published MOE"] * 20, dtype=object), "x2": np.array(["published MOE"] * 40, dtype=object)}
    geoid = spec.index.astype("U12")
    cov = np.tile(np.array([[4.0, 1.0], [1.0, 9.0]], dtype=np.float32), (40, 1, 1))
    S.attach_cov(spec, geoid, cov, ["x0", "x1"], usable_sources=("replicate", "M2 replicate"))
    j1 = spec.cov_cols.index(1)
    assert np.allclose(spec.cov_sd[:20, j1], 3.0, atol=1e-4) and np.allclose(spec.cov_sd[20:, j1], 0.0)  # x1 only joint where it is an M2 replicate SE
    assert (spec.se_ind[:20, 1] == 0).all() and (spec.se_ind[20:, 1] > 0).all()  # independent SE kept where not in the joint block
    spec2 = toy_spec(m=40, p=3)
    spec2.source = dict(spec.source)
    S.attach_cov(spec2, geoid, cov, ["x0", "x1"])  # default: only "replicate"
    assert np.allclose(spec2.cov_sd[:, spec2.cov_cols.index(1)], 0.0)


def test_joint_draw_reproduces_the_median_input_correlation():
    spec = toy_spec(m=2000, p=3)
    spec.mu[:, :2] = 50.0
    spec.source = {"x0": np.array(["replicate"] * 2000, dtype=object), "x1": np.array(["M2 replicate"] * 2000, dtype=object), "x2": np.array(["published MOE"] * 2000, dtype=object)}
    cov = np.tile(np.array([[4.0, 3.0], [3.0, 9.0]], dtype=np.float32), (2000, 1, 1))
    S.attach_cov(spec, spec.index.astype("U12"), cov, ["x0", "x1"], usable_sources=("replicate", "M2 replicate"))
    spec.w[:] = 1.0
    x = mc.draw_x(spec, np.random.default_rng(5), cov=True)
    assert np.corrcoef(x[:, 0], x[:, 1])[0, 1] == pytest.approx(0.5, abs=0.05)  # 3 / sqrt(4 * 9)
    assert x[:, 1].std() == pytest.approx(3.0, abs=0.15)


def test_comparison_and_materiality_rules():
    rng = np.random.default_rng(0)
    n = 5000
    base = rng.uniform(0, 1, n)
    mk = lambda p: pd.DataFrame({"p_above85": p, "p_above80": p, "p_above90": p, "p_above95": p, "pct_pt": rng.integers(1, 101, n), "q975": 60.0, "q025": 50.0}, index=[f"10001{i:07d}" for i in range(n)])
    summ = {"adi_m1": mk(base), "adi_m2ind": mk(base), "adi_m2joint": mk(np.clip(base + 0.3 * (rng.uniform(size=n) < 0.05), 0, 1))}
    cov = pd.DataFrame({"pop": 100.0, "pop65": 10.0}, index=summ["adi_m1"].index)
    cmp = m2.comparison_table({k: v for k, v in summ.items()}, cov)
    assert set(cmp["variant"]) == {"M1 (headline, published MOE)", "M2-independent", "M2-joint"}
    diff = m2.p_difference(summ)
    ind = diff[(diff["variant"] == "M2-independent") & (diff["c"] == 85)].iloc[0]
    assert ind["mean |dp|"] == 0 and ind["BGs |dp| >= 0.2"] == 0
    joint = diff[(diff["variant"] == "M2-joint") & (diff["c"] == 85)].iloc[0]
    assert joint["BGs |dp| >= 0.2"] > 0 and joint["corr(p_M1, p_M2)"] < 1
    mat = m2.materiality(cmp, diff)
    assert mat[(mat["variant"] == "M2-independent")]["material?"].eq("no").all()
    assert mat[(mat["variant"] == "M2-joint") & (mat["cutoff"] == ">=85")]["material?"].iloc[0] == "yes"  # ~5% of block groups have |dp| >= 0.2


def test_fixed_settings():
    assert m2.SEED == 20261228 and m2.N_HEAD == 5000 and m2.METHOD == "linear"
    assert [m.table for m in m2.MEDS] == ["B19001", "B25075", "B25063", "B25087"]
    assert [m.published for m in m2.MEDS] == ["B19013_001", "B25077_001", "B25064_001", "B25088_002"]
