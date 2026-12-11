import numpy as np
import pandas as pd
import pytest

from tractwise.construct import housing3b as h3
from tractwise.construct import housing3b_composite as h3c
from tractwise.derive import derive_all
from tractwise.registry import load_registry
from tractwise.uncertainty.nullse import detect_coded_median, impute_coded_se


def _clean(n=3):
    reg = load_registry()
    return reg, pd.DataFrame(0.0, index=range(n), columns=reg.estimate_cells())


def test_config_references_registry_ids_and_sensitivity_parents():
    ids = {v.id for v in load_registry().variables}
    cfg = h3.load_cfg()
    sets = h3.all_sets(cfg)
    for info in sets.values():
        assert all(v in ids for v in info["vars"])
        assert info["sensitivity_of"] is None or info["sensitivity_of"] in sets
    for d in (*cfg["held_fixed"].values(), cfg["reference_housing"]):
        assert all(v in ids for v in d["vars"])


def test_no_set_contains_a_numerator_subset_pair():
    """Addendum A.3 design rule: never two variables in a set where one numerator is a subset of the other."""
    reg = load_registry().by_id
    for name, info in h3.all_sets(h3.load_cfg()).items():
        base = [v for v in info["vars"] if reg[v].kind != "derived"]
        for i, a in enumerate(base):
            for b in base[i + 1:]:
                na, nb = set(reg[a].numerator_cells), set(reg[b].numerator_cells)
                assert not (na <= nb or nb <= na), (name, a, b)


def test_housing_group_variables_use_disjoint_cells():
    reg = load_registry().by_id
    groups = ["HOU_RENT30P_INC_LT35", "HOU_RENT30P_INC_35_74", "HOU_OWN30P_INC_LT35", "HOU_OWN30P_INC_35_74"]
    cells = [set(reg[g].numerator_cells) for g in groups]
    for i in range(4):
        for j in range(i + 1, 4):
            assert not cells[i] & cells[j]
    # the SVI-style detail replicate is exactly the union of the four group numerators
    assert set(reg["HOU_HBURD75_DETAIL"].numerator_cells) == set().union(*cells)
    assert set(reg["HOU_SVI_HBURD_COND"].numerator_cells) == set().union(*cells)


def test_group_variable_ignores_not_computed_and_uses_only_30_plus_cells():
    reg, df = _clean(1)
    v = reg.by_id["HOU_RENT30P_INC_LT35"]
    for c in v.denominator_cells:
        df[c] = 100.0
    for c in v.denominator_subtract_cells:
        df[c] = 20.0
    for c in v.numerator_cells:
        df[c] = 10.0
    res = derive_all(df, reg)
    assert res.values["HOU_RENT30P_INC_LT35"].iloc[0] == pytest.approx(120 / 240)  # 3 brackets x 4 cells x 10, over 3 x (100 - 20)


def test_facil_sum_is_capped_and_facil_max_is_max():
    reg, df = _clean(3)
    df["B25047_001E"], df["B25051_001E"] = 100.0, 100.0
    df["B25047_003E"] = [1.0, 70.0, 5.0]
    df["B25051_003E"] = [2.0, 60.0, 0.0]
    res = derive_all(df, reg)
    assert res.values["HOU_FACIL_SUM"].tolist() == pytest.approx([0.03, 1.0, 0.05])
    assert res.values["HOU_FACIL_MAX"].tolist() == pytest.approx([0.02, 0.70, 0.05])


def test_derived_op_se_and_bounds():
    from tractwise.uncertainty.montecarlo import variable_bounds
    from tractwise.uncertainty.variables import derive_se

    reg, df = _clean(2)
    df = pd.concat([df, pd.DataFrame(0.0, index=df.index, columns=[c[:-1] + "M" for c in reg.estimate_cells()])], axis=1)
    df["B25047_001E"], df["B25051_001E"] = 100.0, 100.0
    df["B25047_003E"], df["B25051_003E"] = [10.0, 10.0], [5.0, 20.0]
    df["B25047_003M"], df["B25051_003M"] = 3.0 * 1.645, 4.0 * 1.645
    vals = derive_all(df, reg).values
    se = derive_se(df, vals, reg, coded_income=None).se
    sp, sk = se["HOU_PLUMB"], se["HOU_KITCH"]
    assert se["HOU_FACIL_SUM"].iloc[0] == pytest.approx(np.hypot(sp.iloc[0], sk.iloc[0]))
    assert se["HOU_FACIL_MAX"].iloc[0] == pytest.approx(sp.iloc[0])  # plumbing is larger in row 0
    assert se["HOU_FACIL_MAX"].iloc[1] == pytest.approx(sk.iloc[1])  # kitchen is larger in row 1
    lo, hi = variable_bounds(reg, ["HOU_FACIL_SUM", "HOU_FACIL_MAX", "FOOD_SNAP_NET_POV"])
    assert (lo == [0, 0, -1]).all() and (hi == [1, 1, 1]).all()


def test_coded_median_detection_and_imputation_follow_the_income_rule():
    rng = np.random.default_rng(0)
    n = 400
    e = pd.Series(rng.uniform(15, 40, n).round(1))
    m = e * 0.25
    e.iloc[:20], m.iloc[:20] = 9.0, np.nan  # bottom-coded, no MOE
    e.iloc[20:30], m.iloc[20:30] = 51.0, np.nan  # top-coded, no MOE
    clean = pd.DataFrame({"E": e, "M": m})
    coded, rep = detect_coded_median(clean, "E", "M")
    assert rep["n_coded_low"] == 20 and rep["n_coded_high"] == 10 and rep["n_estimate_without_moe_not_coded"] == 0
    se, info = impute_coded_se(clean, "E", "M", coded, k=50)
    assert se.notna().sum() == 30
    assert se[:20].nunique() == 1 and se.iloc[0] == pytest.approx(9.0 * info[0].cv)


def test_midrank_pct_matches_pandas_percentile_rank():
    x = np.array([3.0, 1.0, 2.0, 2.0, 5.0, np.nan, 1.0])
    ref = np.sort(x[np.isfinite(x)])
    expected = pd.Series(x).rank(pct=True).to_numpy()
    assert h3c._midrank_pct(x, ref) == pytest.approx(expected, nan_ok=True)
    # a draw between two observed values maps monotonically
    assert h3c._midrank_pct(np.array([1.4]), ref)[0] < h3c._midrank_pct(np.array([2.6]), ref)[0]


def test_importance_weights_equalize_shares_for_correlated_domains():
    rng = np.random.default_rng(3)
    L = np.linalg.cholesky(np.array([[1, 0.45, 0.15], [0.45, 1, 0.1], [0.15, 0.1, 1.0]]))
    z = rng.normal(size=(20000, 3)) @ L.T
    z = (z - z.mean(0)) / z.std(0, ddof=1)
    nominal = h3c.importance(z, np.full(3, 1 / 3))
    assert nominal["share"].max() - nominal["share"].min() > 0.05  # unequal under nominal weights
    fit = h3c.fit_importance_weights(z, n_starts=5)
    assert fit["within_001"] and fit["max_dev"] < 1e-3
    assert fit["weights"].sum() == pytest.approx(1.0) and (fit["weights"] >= 0).all()
    assert fit["objective"] <= fit["grid_best_objective"] + 1e-9
    w = h3c.round_weights(fit["weights"])
    assert w.sum() == pytest.approx(1.0)
    after = h3c.importance(z, w)
    assert np.abs(after["share"] - 1 / 3).max() < 0.01
    # the parametric and nonparametric importance agree for a linear composite
    assert np.abs(after["importance"] - after["eta2"]).max() < 0.02


def test_round_weights_absorbs_the_remainder():
    assert h3c.round_weights(np.array([0.3333333, 0.3333333, 0.3333334])).sum() == pytest.approx(1.0)
