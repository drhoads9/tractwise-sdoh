import pandas as pd

from sdoh_tract.sentinel import clean_sentinel_numeric, is_acs_sentinel


def test_sentinels() -> None:
    assert is_acs_sentinel("-666666666")
    assert is_acs_sentinel(-1)
    assert not is_acs_sentinel(0)
    assert not is_acs_sentinel(12.5)


def test_clean_series() -> None:
    s = pd.Series(["10", "-666666666", "-1", "3"])
    out = clean_sentinel_numeric(s)
    assert pd.isna(out.iloc[1])
    assert pd.isna(out.iloc[2])
    assert out.iloc[0] == 10
