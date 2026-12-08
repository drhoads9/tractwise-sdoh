import numpy as np
import pandas as pd

from tractwise.acs.sentinel import clean_estimate, clean_frame, clean_moe


def test_estimate_sentinels_become_nan_and_are_counted():
    s = pd.Series(["10", "-666666666", "-999999999", "-888888888", "-222222222", None, "0", "3.5"])
    r = clean_estimate(s)
    assert r.values.isna().sum() == 5  # four sentinels + API null
    assert r.values.iloc[0] == 10 and r.values.iloc[6] == 0 and r.values.iloc[7] == 3.5
    assert r.counts[-666666666] == 1 and r.counts[-999999999] == 1
    assert r.unrecognized_negative == 0


def test_unrecognized_negative_is_nulled_and_counted():
    r = clean_estimate(pd.Series(["-1", "5"]))
    assert np.isnan(r.values.iloc[0]) and r.unrecognized_negative == 1


def test_moe_controlled_is_zero_other_sentinels_null():
    s = pd.Series(["-555555555", "-333333333", "-222222222", "-666666666", "120"])
    r = clean_moe(s)
    assert r.values.iloc[0] == 0.0
    assert r.values.iloc[1:4].isna().all()
    assert r.values.iloc[4] == 120
    assert r.counts[-555555555] == 1


def test_zero_estimate_is_not_a_sentinel():
    r = clean_estimate(pd.Series(["0", "0.0"]))
    assert (r.values == 0).all()


def test_clean_frame_fails_loudly_on_missing_column():
    raw = pd.DataFrame({"B01001_001E": ["5"]})
    try:
        clean_frame(raw, ["B01001_001E"], lambda e: e[:-1] + "M")
    except KeyError as e:
        assert "B01001_001M" in str(e)
    else:
        raise AssertionError("expected KeyError")


def test_clean_frame_counts_per_cell():
    raw = pd.DataFrame({"B19013_001E": ["-666666666", "50000"], "B19013_001M": ["-222222222", "4000"]})
    clean, counts = clean_frame(raw, ["B19013_001E"], lambda e: e[:-1] + "M")
    assert clean["B19013_001E"].isna().tolist() == [True, False]
    e_row = counts[counts.field == "E"].iloc[0]
    m_row = counts[counts.field == "M"].iloc[0]
    assert e_row["-666666666"] == 1 and m_row["-222222222"] == 1
