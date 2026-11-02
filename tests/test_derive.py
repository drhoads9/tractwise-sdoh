import numpy as np
import pandas as pd

from tractwise.derive import derive_all, run_consistency_checks
from tractwise.exclusions import build_exclusion_table, core_variable_ids
from tractwise.registry import load_registry


def _clean(n=4):
    reg = load_registry()
    cols = reg.estimate_cells()
    df = pd.DataFrame(0.0, index=range(n), columns=cols)
    return reg, df


def test_proportion_and_zero_denominator_and_missing():
    reg, df = _clean(4)
    df["B17001_001E"] = [100.0, 0.0, 50.0, np.nan]
    df["B17001_002E"] = [25.0, 0.0, 5.0, 3.0]
    res = derive_all(df, reg)
    pov = res.values["INC_POV"]
    assert pov.iloc[0] == 0.25 and pov.iloc[2] == 0.1
    assert np.isnan(pov.iloc[1]) and np.isnan(pov.iloc[3])
    r = res.reasons["INC_POV"].astype(str).tolist()
    assert r == ["ok", "zero_denominator", "ok", "missing_denominator"]


def test_any_missing_component_nulls_the_sum():
    reg, df = _clean(2)
    cells = reg.by_id["HOU_CROWD"].numerator_cells
    df["B25014_001E"] = 100.0
    df[list(cells)] = 1.0
    df.loc[1, cells[2]] = np.nan
    res = derive_all(df, reg)
    assert res.values["HOU_CROWD"].iloc[0] == 0.06
    assert np.isnan(res.values["HOU_CROWD"].iloc[1])
    assert res.reasons["HOU_CROWD"].astype(str).iloc[1] == "missing_numerator"


def test_denominator_subtraction_rent_and_commuters():
    reg, df = _clean(1)
    df["B25070_001E"], df["B25070_010E"], df["B25070_011E"] = 200.0, 30.0, 40.0
    df["B08013_001E"], df["B08301_001E"], df["B08301_021E"] = 3000.0, 150.0, 50.0
    res = derive_all(df, reg)
    assert res.values["HOU_RENT50"].iloc[0] == 30 / 160
    assert res.values["TRN_MEANTT"].iloc[0] == 30.0


def test_median_passes_through_and_net_pov_residual_is_centered():
    reg, df = _clean(50)
    rng = np.random.default_rng(1)
    pov = rng.uniform(0.02, 0.4, 50)
    df["B17001_001E"], df["B17001_002E"] = 1000.0, pov * 1000
    df["B22003_001E"] = 1000.0
    df["B22003_002E"] = (0.05 + 0.6 * pov + rng.normal(0, 0.01, 50)) * 1000
    df["B19013_001E"] = 55000.0
    res = derive_all(df, reg)
    assert (res.values["INC_MEDHHI_INV"] == 55000).all()
    assert abs(res.values["FOOD_SNAP_NET_POV"].mean()) < 1e-9
    assert abs(res.net_pov_fit["slope"] - 0.6) < 0.1


def test_consistency_check_detects_mismatch():
    reg, df = _clean(3)
    df["B08301_001E"], df["B08301_021E"] = 100.0, 20.0
    df["B08303_001E"] = [80.0, 80.0, 79.0]
    chk = run_consistency_checks(df, reg).set_index("check").loc["CHK_COMMUTERS"]
    assert chk["n_differ"] == 1 and chk["max_abs_diff"] == 1.0


def test_exclusion_table_reasons():
    reg, df = _clean(4)
    for c in ["B23025_003E", "B17001_001E", "B25047_001E", "B25051_001E", "B25024_001E", "B25014_001E",
              "B08303_001E", "B08201_001E"]:
        df[c] = 100.0
    df["B01001_001E"] = [500.0, 0.0, 500.0, 500.0]
    df["B19013_001E"] = [50000.0, 50000.0, np.nan, 50000.0]
    df["B08201_001E"] = [100.0, 100.0, 100.0, 0.0]
    res = derive_all(df, reg)
    tracts = pd.DataFrame({"GEOID": list("abcd")})
    ex = build_exclusion_table(tracts, res, reg)
    assert ex["composite_excluded"].tolist() == [False, True, True, True]
    # Domain-level rule: missing income blocks only the income domain, not housing or transportation.
    assert ex["domain_eligible_income_employment"].tolist() == [True, False, False, True]
    assert ex["domain_eligible_housing"].tolist() == [True, False, True, True]
    assert ex["domain_eligible_transportation"].tolist() == [True, False, True, False]
    assert ex["blocking_domains"].tolist() == ["", "income_employment;housing;transportation",
                                               "income_employment", "transportation"]
    assert ex["primary_reason"].tolist() == ["included", "zero_population", "missing_numerator", "zero_denominator"]
    assert set(core_variable_ids(reg)) >= {"INC_MEDHHI_INV", "TRN_NOVEH"}


def test_topcode_flags_do_not_change_values():
    import pandas as pd

    from tractwise.flags import build_flags

    clean = pd.DataFrame({"GEOID": list("abcd"), "B19013_001E": [250001.0, 2499.0, 80000.0, np.nan]})
    fl = build_flags(clean)
    assert fl["INC_MEDHHI_TOPCODED"].tolist() == [True, False, False, False]
    assert fl["INC_MEDHHI_BOTTOMCODED"].tolist() == [False, True, False, False]
    assert fl["INC_MEDHHI_CENSORED"].tolist() == [True, True, False, False]
    assert clean["B19013_001E"].tolist()[0] == 250001.0
