"""A3 tests: metric definitions (>= vs >, ambiguity bands, expected misclassification), weights, bins, aggregation, seed reproducibility on a toy spec."""

import numpy as np
import pandas as pd

from tractwise.adi import a3, mc
from tests.test_adi_a2 import toy_spec


def test_p_above_ge_vs_gt(tmp_path):
    # percentiles 1..100 (n = 100, ADI rule ceil(rank/n*100) gives rank itself): a block group at exactly the cutoff is flagged by >= (ADI) but not by > (CDI)
    sp = toy_spec(m=100)
    sp.se[:] = 0.0
    store = mc.run(sp, tmp_path / "s", 3, 1, n_jobs=1, log=None)
    pt = mc.point_pct(sp)
    at85 = np.nonzero(pt == 85)[0]
    assert len(at85) == 1
    ge = mc.summarize(store, (85,), strict=False)["p_above85"].to_numpy()
    gt = mc.summarize(store, (85,), strict=True)["p_above85"].to_numpy()
    assert ge[at85[0]] == 1.0 and gt[at85[0]] == 0.0
    assert (ge - gt).sum() == 1.0  # only the block group exactly at the cutoff differs


def test_class_metrics_definitions():
    p = np.array([0.0, 0.05, 0.1, 0.2, 0.5, 0.8, 0.9, 1.0])
    pc = np.array([False, False, False, False, True, True, True, True])
    m = a3.class_metrics(p, pc)
    assert m["ambiguous_0.2-0.8"] == 3  # 0.2, 0.5, 0.8 (band edges inclusive)
    assert m["ambiguous_0.1-0.9"] == 5  # 0.1, 0.2, 0.5, 0.8, 0.9 (edges inclusive)
    assert np.isclose(m["exp_misclass_sym"], np.minimum(p, 1 - p).sum())
    # point-estimate-class version: p for those below the cutoff, 1-p for those at/above
    assert np.isclose(m["exp_misclass_vs_point"], (0.0 + 0.05 + 0.1 + 0.2) + (0.5 + 0.2 + 0.1 + 0.0))
    assert m["modal_differs_from_point"] == 1  # p = 0.5 is not modal-above, but the point class is above
    assert np.isclose(m["max_mc_se_p"], np.sqrt(0.25 / 5000))


def test_class_metrics_weighted():
    p = np.array([0.5, 0.5, 0.0, 1.0])
    pc = np.array([True, False, False, True])
    w = np.array([10.0, 30.0, np.nan, 60.0])  # NaN population counts as zero
    m = a3.class_metrics(p, pc, weight=w)
    assert m["pop_total"] == 100.0 and m["pop_ambiguous_0.2-0.8"] == 40.0 and m["pop_flagged_point"] == 70.0
    assert np.isclose(m["pop_exp_misclass_sym"], 0.5 * 40)


def test_p_bins_partition():
    p = np.array([0.0, 0.01, 0.07, 0.15, 0.2, 0.5, 0.8, 0.85, 0.92, 0.97, 1.0])
    b = a3.p_bins(p)
    assert b.sum() == len(p)
    assert b["0"] == 1 and b["1"] == 1 and b["[0.2, 0.8]"] == 3 and b["(0.8, 0.9)"] == 1 and b["[0.9, 0.95)"] == 1 and b["[0.95, 1)"] == 1


def test_seed_reproducibility_and_distinct_seeds(tmp_path):
    sp = toy_spec(m=200)
    a = np.load(mc.run(sp, tmp_path / "a", 8, a3.SEED, n_jobs=1, log=None) / "pct.npy")
    b = np.load(mc.run(sp, tmp_path / "b", 8, a3.SEED, n_jobs=3, log=None) / "pct.npy")
    c = np.load(mc.run(sp, tmp_path / "c", 12, a3.SEED, n_jobs=2, log=None) / "pct.npy")
    d = np.load(mc.run(sp, tmp_path / "d", 8, a3.SEED + 1, n_jobs=1, log=None) / "pct.npy")
    assert (a == b).all() and (a == c[:8]).all() and not (a == d).all()
    assert a3.SEED == 20261228 and a3.N_HEAD == 5000


def test_breakdown_aggregation_and_overlap():
    idx = pd.Index([f"0100100000{i:02d}" for i in range(10)], name="GEOID")
    summ = pd.DataFrame({"pct_pt": [90, 90, 90, 90, 90, 10, 10, 10, 10, 10], "p_above85": [1.0, 0.5, 0.5, 0.0, 1.0, 0.0, 0.0, 0.5, 0.0, 0.0],
                         "q025": 80, "q975": 90, "sd": 2.0}, index=idx)
    cov = pd.DataFrame({"pop": 100.0, "pop65": 20.0}, index=idx)
    by = pd.Series(["a"] * 5 + ["b"] * 5, index=idx)
    t = a3.breakdown(summ, cov, "adi", 85, by)
    assert t.loc["a", "ambiguous 0.2-0.8 (%)"] == 40.0 and t.loc["b", "ambiguous 0.2-0.8 (%)"] == 20.0
    assert t.loc["a", "flagged at point estimate (%)"] == 100.0 and t.loc["b", "flagged at point estimate (%)"] == 0.0
    o = a3._overlap(pd.Series([True, True, False, False], index=[0, 1, 2, 3]), pd.Series([True, False, True, False], index=[0, 1, 2, 3]))
    assert o["A and B"] == 1 and np.isclose(o["Jaccard"], 1 / 3) and o["agreement (%)"] == 50.0
    # CDI flags are strict (> c)
    assert a3.point_class(pd.DataFrame({"pct_pt": [80, 81]}), "cdi", 80).tolist() == [False, True]
    assert a3.point_class(pd.DataFrame({"pct_pt": [80, 81]}), "adi", 80).tolist() == [True, True]


def test_pop65_cells_registry():
    cells = a3.pop65_cells()
    assert len(cells) == 12 and cells["B01001_020"].startswith("Male") and cells["B01001_049"].startswith("Female")
    a3.assert_pop65_labels(2024)


def test_cutoff_metrics_flagged_share():
    p = np.array([0.5, 0.1, 0.8, 0.9, 1.0])
    pc = np.array([False, True, True, True, True])
    m = a3.cutoff_metrics(p, pc)
    assert m["flagged"] == 4 and m["ambiguous"] == 2
    assert np.isclose(m["flagged_unstable"], 0.5)  # 0.1 and 0.8 of the four flagged; the unflagged 0.5 is excluded
    assert np.isclose(m["flagged_exp_drop"], (0.9 + 0.2 + 0.1 + 0.0) / 4)
    assert np.isnan(a3.cutoff_metrics(p, np.zeros(5, bool))["flagged_unstable"])


def test_curve_from_draws_matches_summary(tmp_path):
    sp = toy_spec(m=300)
    store = mc.run(sp, tmp_path / "s", 40, 3, n_jobs=1, log=None)
    draws = np.load(store / "pct.npy")
    pt = mc.point_pct(sp)
    for kind, strict in (("adi", False), ("cdi", True)):
        summ = mc.summarize(store, (50, 80), strict=strict)
        summ["pct_pt"] = pt
        cur = a3.curve_from_draws(draws, pt, kind, cuts=(50, 80), block=128).set_index("cutoff")
        for c in (50, 80):
            ref = a3.cutoff_metrics(summ[f"p_above{c}"], a3.point_class(summ, kind, c))
            for k, v in ref.items():
                assert np.isclose(cur.loc[c, k], v)


def test_ownership_gradient_conditions_on_nearness():
    idx = pd.Index([f"g{i}" for i in range(20)])
    cov = pd.DataFrame({"own_share": np.arange(20) / 20}, index=idx)
    summ = pd.DataFrame({"pct_pt": [82, 20] * 10, "p_above80": [0.5, 0.0] * 10, "q025": 70, "q975": 90}, index=idx)
    t = a3.ownership_gradient(summ, cov, "cdi", 80)
    assert np.allclose(t["rate"], 0.5) and np.allclose(t["near"], 0.5) and np.allclose(t["rate_near"], 1.0)
    assert a3._lo_hi(t, "rate")[2] == 1.0


def test_cutoff_figure_written(tmp_path):
    cur = pd.DataFrame({"cutoff": list(a3.CURVE_CUTS), "flagged": 100, "ambiguous": 10, "exp_misclass": 5.0, "flagged_unstable": 0.1, "flagged_exp_drop": 0.05})
    assert a3.cutoff_figure({"cdi": cur, "adi": cur}, tmp_path / "f" / "c.png").stat().st_size > 0
