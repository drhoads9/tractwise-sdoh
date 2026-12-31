"""TEAM-specification helpers: income-disparity bounds, open-ended medians, and the >80 comparison."""

import numpy as np
import pandas as pd

from tractwise.cdi import team as T


def test_income_minmax_uses_national_bounds():
    df = pd.DataFrame({
        "B19001_002E": [0.0, 4.0, 2.0],
        "B19001_003E": [0.0, 0.0, 0.0],
        "B19001_004E": [0.0, 0.0, 0.0],
        "B19001_014E": [5.0, 0.0, 2.0],
        "B19001_015E": [0.0, 0.0, 0.0],
        "B19001_016E": [0.0, 0.0, 0.0],
        "B19001_017E": [0.0, 0.0, 0.0],
    })
    _, _, ratio = T.income_ratio(df)
    out = T.apply_income_minmax(df, ratio, 0.5, 3.0)
    assert out.iloc[0] == 0.5
    assert out.iloc[1] == 3.0
    assert out.iloc[2] == 1.0


def test_open_ended_median_moves_off_the_bound():
    raw = pd.DataFrame({
        "B19013_001E": [250000.0, 180000.0],
        "B19013_001M": [-333333333.0, 1000.0],
        "B25077_001E": [10000.0, 200000.0],
        "B25077_001M": [-333333333.0, 1000.0],
        "B25064_001E": [900.0, 900.0],
        "B25064_001M": [20.0, 20.0],
        "B25088_002E": [1200.0, 1200.0],
        "B25088_002M": [20.0, 20.0],
    })
    vals = pd.DataFrame({
        "Med_hhld_inc": [250000.0, 180000.0],
        "Med_home_val": [10000.0, 200000.0],
        "Med_gross_rent": [900.0, 900.0],
        "Med_month_mort": [1200.0, 1200.0],
    })
    out, n = T.open_ended_adjust(raw, vals)
    assert n == 2
    assert out.loc[0, "Med_hhld_inc"] == 250001.0
    assert out.loc[0, "Med_home_val"] == 9999.0
    assert out.loc[1, "Med_hhld_inc"] == 180000.0


def test_compare_pair_counts_cutoff_disagreement():
    base = pd.DataFrame({"rank": [70.0, 81.0, 90.0, np.nan]}, index=list("abcd"))
    alt = pd.DataFrame({"rank": [70.0, 79.0, 91.0, 85.0]}, index=list("abcd"))
    pop = pd.Series([10.0, 20.0, 30.0, 40.0], index=list("abcd"))
    r = T.compare_pair(base, alt, pop)
    assert r["scored_both"] == 3
    assert r["disagree_among_common"] == 1
    assert r["alt_only_scored_and_flagged"] == 1
    assert r["pop_disagree_common"] == 20.0
