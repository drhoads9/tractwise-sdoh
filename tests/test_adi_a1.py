"""A1 tests: vintage-aware registry, GISJOIN decoding, input MOEs, GQ fallbacks, pre-registered selection rule."""

import numpy as np
import pandas as pd

from tractwise.adi import a1, reconstruct as R
from tractwise.adi.inputs import aux_for, drop_for, input_moe, load_inputs
from tractwise.cdi import build as C


def test_vintage_specific_cells():
    assert drop_for(2015) == ["NOINT"] and drop_for(2020) == ["NOPHONE"]
    assert "B09019_026" not in aux_for(2015) and "B09019_026" in aux_for(2020)


def test_geoid_from_gisjoin():
    gj = pd.Series(["G01000100201001", "G39003501204002", "G72000304305022"])
    geoid = gj.str[1:3] + gj.str[4:7] + gj.str[8:14] + gj.str[14]
    assert geoid.tolist() == ["010010201001", "390351204002", "720034305022"]


def test_input_moe_prop_and_median():
    cols = {}
    for inp in load_inputs():
        for k in inp.cells:
            cols[k + "E"], cols[k + "M"] = [100.0], [10.0]
    df = pd.DataFrame(cols, index=["x"])
    m = input_moe(df)
    med = next(i for i in load_inputs() if i.kind == "median")
    assert m[med.id].iloc[0] == 10.0
    own = next(i for i in load_inputs() if i.id == "OWN")
    assert m[own.id].iloc[0] > 0  # proportion margin of error positive


def test_select_rule_prefers_simpler_on_ties():
    tab = pd.DataFrame({"variant": ["hou|all|gq=pop", "hou|medians|gq=pop", "fam|none|gq=pop"], "tune_spearman": [0.99, 0.9899, 0.97],
                        "tune_agree85": [0.975, 0.975, 0.95], "tune_agree90": [0.98, 0.98, 0.95]})
    assert a1.select(tab) == "hou|medians|gq=pop"


def test_gq_fallback_when_b09019_missing():
    idx = [f"{i:012d}" for i in range(3)]
    bg = pd.DataFrame({"B01001_001E": [500.0, 500.0, 500.0], "B25032_001E": [200.0, 200.0, 200.0], "B09019_001E": np.nan, "B09019_026E": np.nan,
                       "B01003_001E": [500.0, 500.0, 500.0], "B25008_001E": [500.0, 100.0, 400.0]}, index=idx)
    assert C.suppression_flag(bg).tolist() == ["", "GQ", ""]


def test_b09019_available_flag():
    fr = R.Frames(bg=pd.DataFrame({"B09019_026E": [np.nan]}), tract=pd.DataFrame(), county=pd.DataFrame(), year=2024)
    assert not a1.b09019_available(fr)
    fr2 = R.Frames(bg=pd.DataFrame({"B09019_026E": [3.0]}), tract=pd.DataFrame(), county=pd.DataFrame(), year=2020)
    assert a1.b09019_available(fr2)
    assert a1.for_vintage(R.Variant("x", gq_rule="b09019"), fr).gq_rule == "pop"
