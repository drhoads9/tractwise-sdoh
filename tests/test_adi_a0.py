import numpy as np
import pandas as pd
import pytest

from tractwise.adi import medians as M
from tractwise.adi import reconstruct as R
from tractwise.adi.inputs import compute_inputs, load_inputs, raw_score


def test_registry_has_17_singh_inputs_plus_internet():
    ids = [i.id for i in load_inputs()]
    assert len(ids) == 18 and "NOINT" in ids and "NOPHONE" in ids


def test_parse_bin():
    assert M.parse_bin("Estimate!!Total:!!Less than $10,000") == (0.0, 10000.0)
    assert M.parse_bin("Estimate!!Total:!!$10,000 to $14,999") == (10000.0, 15000.0)
    lo, hi = M.parse_bin("Estimate!!Total:!!$200,000 or more")
    assert lo == 200000.0 and np.isinf(hi)


def test_interp_median_linear_and_top_bin():
    lo = np.array([0.0, 10.0, 20.0])
    hi = np.array([10.0, 20.0, np.inf])
    med, top = M.interp_median(np.array([[10, 10, 0], [0, 0, 5], [0, 0, 0]], float), lo, hi)
    assert med[0] == pytest.approx(10.0)  # half of 20 is reached exactly at the end of bin 1
    assert np.isnan(med[1]) and top[1]
    assert np.isnan(med[2])


def test_compute_inputs_complement_and_log_prop():
    cols = {}
    for inp in load_inputs():
        for c in inp.cells:
            cols[c + "E"] = 10.0
    df = pd.DataFrame(cols, index=["x"])
    out = compute_inputs(df)
    assert out.loc["x", "OWN"] == pytest.approx(100.0)  # 10/10 (num and den share cell values)
    assert np.isfinite(out.loc["x"]).all()


def test_raw_score_missing_input_gives_missing():
    x = pd.DataFrame({"MEDFI": [1.0, np.nan], "MEDHV": [2.0, 2.0]})
    s = raw_score(x)
    assert s.iloc[0] == pytest.approx(-0.0977 + -0.0688 * 2) and np.isnan(s.iloc[1])


def test_national_percentile_range_and_suppression_codes():
    s = pd.Series(np.arange(1, 201, dtype=float))
    p = R.national_percentile(s)
    assert p.min() == 1 and p.max() == 100 and p.iloc[0] == 1
    bg = pd.DataFrame({"B01003_001E": [50.0, 500, 500], "B25001_001E": [100.0, 20, 200], "B25008_001E": [50.0, 500, 100]})
    code = R.suppression(bg)
    assert list(code) == ["PH", "PH", "GQ"]


def test_cdi_sas_groups100_and_prop_zero_denominator():
    from tractwise.cdi import build as C

    s = pd.Series(np.arange(1.0, 100.0))  # n = 99 -> floor(rank*100/100)+1 = rank+1 (SAS GROUPS=100 uses n+1)
    g = C.sas_groups100(s)
    assert g.iloc[0] == 2 and g.iloc[-1] == 100
    cols = {c + "E": 0.0 for c in C.all_cells()}
    df = pd.DataFrame(cols, index=["x"])
    vals = C.component_values(df)
    assert vals.loc["x", "Own_occ_hous"] == 0.0  # SAS sets proportions to 0 when the denominator is 0
    assert np.isnan(vals.loc["x", "Inc_dis_upd"])  # ratio is missing when numerator or denominator is 0


def test_tract_shrink_weights_and_single_bg_tract():
    from tractwise.shrinkage import tract_shrink

    idx = pd.Index(["01001000100" + "1", "01001000100" + "2", "01001000200" + "1"])
    vals = pd.DataFrame({"x": [10.0, 14.0, 50.0]}, index=idx)
    moe = pd.DataFrame({"x": [1.645 * 2, 1.645 * 2, 1.645 * 2]}, index=idx)
    tract_of = pd.Series(idx.str[:11], index=idx)
    tv = pd.DataFrame({"x": [12.0, 50.0]}, index=pd.Index(["01001000100", "01001000200"]))
    out, w = tract_shrink(vals, moe, tv, tract_of)
    t2 = (4 + 4) / (2 - 1)  # sum of squared deviations / (b - 1)
    wexp = (1 / 4) / (1 / 4 + 1 / t2)
    assert w["x"].iloc[0] == pytest.approx(wexp)
    assert out["x"].iloc[0] == pytest.approx(wexp * 10 + (1 - wexp) * 12)
    assert np.isnan(w["x"].iloc[2]) and out["x"].iloc[2] == 50.0  # one BG in tract: not shrunk
