import numpy as np
import pandas as pd
import pytest

from tractwise.derive import derive_all
from tractwise.registry import load_registry, moe_cell
from tractwise.uncertainty.nullse import impute_coded_income_se, sensitivity_to_k
from tractwise.uncertainty.variables import derive_se


def _synthetic_clean(n=400, seed=0):
    reg = load_registry()
    rng = np.random.default_rng(seed)
    cells = reg.estimate_cells()
    data = {"GEOID": [f"{i:011d}" for i in range(n)]}
    for c in cells:
        data[c] = rng.integers(20, 500, n).astype(float)
        data[moe_cell(c)] = np.round(np.sqrt(data[c]) * 3.0, 1)
    df = pd.DataFrame(data)
    # make income realistic and keep proportions' numerators <= denominators plausible enough
    df["B19013_001E"] = rng.integers(20_000, 200_000, n).astype(float)
    df["B19013_001M"] = np.round(df["B19013_001E"] * 0.1, 0)
    return reg, df


def test_se_is_null_exactly_where_value_is_null_and_nonnegative():
    reg, clean = _synthetic_clean()
    clean.loc[0, "B01001_001E"] = np.nan  # a missing cell
    clean.loc[0, "B01001_001M"] = np.nan
    d = derive_all(clean, reg)
    res = derive_se(clean, d.values, reg, None, net_pov_fit=d.net_pov_fit)
    assert (res.se.notna() == d.values.notna()).all().all()
    assert (res.se.dropna(how="all").fillna(0) >= 0).all().all()
    assert {m for m in res.method.to_numpy().ravel() if isinstance(m, str)} <= {
        "sum", "proportion", "proportion_ratio_fallback", "ratio", "published_moe", "imputed_cv", "derived_independent",
    }


def test_proportion_se_matches_hand_calculation():
    reg, clean = _synthetic_clean()
    d = derive_all(clean, reg)
    res = derive_se(clean, d.values, reg, None, net_pov_fit=d.net_pov_fit)
    v = reg.by_id["INC_UNEMP"]
    x = clean[list(v.numerator_cells)].sum(axis=1)
    y = clean[list(v.denominator_cells)].sum(axis=1)
    se_x = np.sqrt(sum((clean[moe_cell(c)] / 1.645) ** 2 for c in v.numerator_cells))
    se_y = np.sqrt(sum((clean[moe_cell(c)] / 1.645) ** 2 for c in v.denominator_cells))
    p = x / y
    rad = se_x**2 - p**2 * se_y**2
    expect = np.where(rad >= 0, np.sqrt(rad.clip(lower=0)) / y, np.sqrt(se_x**2 + p**2 * se_y**2) / y)
    assert res.se["INC_UNEMP"].to_numpy() == pytest.approx(expect)


def test_median_uses_published_moe_and_ratio_variables_use_ratio_formula():
    reg, clean = _synthetic_clean()
    d = derive_all(clean, reg)
    res = derive_se(clean, d.values, reg, None, net_pov_fit=d.net_pov_fit)
    assert res.se["INC_MEDHHI_INV"].to_numpy() == pytest.approx((clean["B19013_001M"] / 1.645).to_numpy())
    assert (res.method["INC_MEDHHI_INV"] == "published_moe").all()
    assert (res.method["SUP_ELDALONE"] == "ratio").all()
    assert (res.method["AUX_POP"] == "sum").all()


def test_net_pov_se_combines_input_se_with_fixed_slope():
    reg, clean = _synthetic_clean()
    d = derive_all(clean, reg)
    res = derive_se(clean, d.values, reg, None, net_pov_fit=d.net_pov_fit)
    b = d.net_pov_fit["slope"]
    expect = np.sqrt(res.se["FOOD_SNAP"] ** 2 + (b * res.se["INC_POV"]) ** 2)
    assert res.se["FOOD_SNAP_NET_POV"].to_numpy() == pytest.approx(expect.to_numpy())


# ---- OQ-NULLSE -----------------------------------------------------------------------------------


def _income_frame():
    rng = np.random.default_rng(1)
    n = 1000
    e = rng.integers(10_000, 200_000, n).astype(float)
    m = np.round(e * 0.15 * 1.645 * rng.uniform(0.5, 1.5, n))  # MOE = 1.645 * SE, CV about 0.15
    clean = pd.DataFrame({"B19013_001E": e, "B19013_001M": m})
    coded = pd.Series(False, index=clean.index)
    clean.loc[:4, "B19013_001E"] = 250_001.0  # top-coded, no MOE
    clean.loc[:4, "B19013_001M"] = np.nan
    clean.loc[5:6, "B19013_001E"] = 2_499.0   # bottom-coded
    clean.loc[5:6, "B19013_001M"] = np.nan
    coded.iloc[:7] = True
    return clean, coded


def test_imputation_uses_relative_error_of_nearest_uncoded_tracts():
    clean, coded = _income_frame()
    se, info = impute_coded_income_se(clean, coded, k=100)
    assert se[~coded].isna().all()
    assert {i.code for i in info} == {2_499.0, 250_001.0}
    ref = clean[~coded]
    for i in info:
        nearest = ref.iloc[(ref["B19013_001E"] - i.code).abs().argsort(kind="stable")[:100]]
        cv = float(np.median(nearest["B19013_001M"] / 1.645 / nearest["B19013_001E"]))
        assert i.cv == pytest.approx(cv)
        assert se[coded & (clean["B19013_001E"] == i.code)].eq(cv * i.code).all()
    bottom = [i for i in info if i.code == 2_499.0][0]
    assert bottom.se < bottom.code  # a relative error cannot exceed the possible range below the code


def test_imputation_flags_and_policy_a_leaves_null():
    reg, clean = _synthetic_clean()
    coded = pd.Series(False, index=clean.index)
    coded.iloc[:3] = True
    clean.loc[coded, "B19013_001E"] = 250_001.0
    clean.loc[coded, "B19013_001M"] = np.nan
    d = derive_all(clean, reg)
    a = derive_se(clean, d.values, reg, None, net_pov_fit=d.net_pov_fit)  # policy A: no imputation
    c = derive_se(clean, d.values, reg, coded, net_pov_fit=d.net_pov_fit)  # owner's choice
    assert a.se.loc[coded, "INC_MEDHHI_INV"].isna().all()
    assert c.se.loc[coded, "INC_MEDHHI_INV"].notna().all()
    assert c.se_imputed.loc[coded, "INC_MEDHHI_INV"].all()
    assert not c.se_imputed.loc[~coded, "INC_MEDHHI_INV"].any()
    assert (c.method.loc[coded, "INC_MEDHHI_INV"] == "imputed_cv").all()
    # every other variable is unaffected
    other = [col for col in c.se.columns if col != "INC_MEDHHI_INV"]
    pd.testing.assert_frame_equal(a.se[other], c.se[other])


def test_sensitivity_to_k_reports_each_k_and_code():
    clean, coded = _income_frame()
    t = sensitivity_to_k(clean, coded, ks=(50, 100, 200))
    assert sorted(t["k"].unique()) == [50, 100, 200]
    assert len(t) == 6
