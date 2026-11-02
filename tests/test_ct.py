import pandas as pd

from tractwise.geo.ct import attach_legacy_geoid, is_legacy_ct, to_current_geoid

XW = pd.DataFrame({"geoid_legacy": ["09013528100", "09009125200"], "geoid_current": ["09110528100", "09140125200"]})


def test_to_current_maps_legacy_and_leaves_others():
    g = pd.Series(["09013528100", "09110528100", "36061000100", "09001990000"])
    out = to_current_geoid(g, XW)
    assert out.iloc[0] == "09110528100"
    assert out.iloc[1] == "09110528100"
    assert out.iloc[2] == "36061000100"
    assert pd.isna(out.iloc[3])  # unmatched legacy tract is reported, not dropped


def test_attach_legacy_geoid():
    t = pd.DataFrame({"GEOID": ["09110528100", "09120990000", "36061000100"]})
    out = attach_legacy_geoid(t, XW)
    assert out["GEOID_LEGACY"].iloc[0] == "09013528100"
    assert pd.isna(out["GEOID_LEGACY"].iloc[1])
    assert out["GEOID_LEGACY"].iloc[2] == "36061000100"


def test_is_legacy_ct():
    assert is_legacy_ct(pd.Series(["09001000100", "09110000100", "01001000100"])).tolist() == [True, False, False]
