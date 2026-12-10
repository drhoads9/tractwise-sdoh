import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from tractwise.uncertainty import vre
from tractwise.uncertainty.formulas import se_proportion


def _write_zip(path, geoids, numerator, denominator, num_reps, den_reps):
    rows = []
    for i, g in enumerate(geoids):
        for order, est, reps in ((1, denominator[i], den_reps[i]), (2, numerator[i], num_reps[i])):
            rows.append({"GEOID": f"1400000US{g}", "NAME": "Doña Ana", "ORDER": str(order), "ESTIMATE": est,
                         "MOE": 10.0, **{f"Var_Rep{r + 1}": reps[r] for r in range(80)}})
    buf = io.StringIO()
    pd.DataFrame(rows).to_csv(buf, index=False)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("X_10.csv", buf.getvalue().encode("latin-1"))


def test_read_zip_strips_geoid_prefix_and_ignores_non_utf8_names(tmp_path):
    rng = np.random.default_rng(0)
    geoids = ["10001040100", "10001040201"]
    num, den = np.array([30.0, 5.0]), np.array([100.0, 50.0])
    f = tmp_path / "X_10.csv.zip"
    _write_zip(f, geoids, num, den, num[:, None] + rng.normal(0, 3, (2, 80)), den[:, None] + rng.normal(0, 5, (2, 80)))
    d = vre.read_zip(f)
    assert set(d.GEOID) == set(geoids)
    assert set(d.ORDER) == {1, 2}


def test_exact_se_matches_the_successive_difference_formula(tmp_path):
    rng = np.random.default_rng(1)
    geoids = ["10001040100"]
    num, den = np.array([30.0]), np.array([100.0])
    nr, dr = num[:, None] + rng.normal(0, 3, (1, 80)), den[:, None] + rng.normal(0, 5, (1, 80))
    f = tmp_path / "X_10.csv.zip"
    _write_zip(f, geoids, num, den, nr, dr)
    out = vre.exact_proportion_se(vre.read_zip(f), [2], [1])
    p, p_rep = 30 / 100, nr[0] / dr[0]
    assert out.se_exact.iloc[0] == pytest.approx(np.sqrt(4 / 80 * ((p_rep - p) ** 2).sum()))
    assert out.vre_estimate.iloc[0] == pytest.approx(p)


def test_summarize_ratio_and_zero_handling():
    cmp = pd.DataFrame({
        "variable": ["V"] * 4, "GEOID": list("abcd"),
        "vre_estimate": [0.1, 0.2, 0.3, 0.4], "pipeline_estimate": [0.1, 0.2, 0.3, 0.4],
        "vre_numerator": [5.0, 20.0, 100.0, 300.0],
        "se_exact": [0.01, 0.02, 0.0, 0.04], "se_approx": [0.02, 0.02, 0.03, 0.02],
    })
    by_var, by_bin, check = vre.summarize(cmp)
    assert by_var.loc["V", "n_exact_zero"] == 1 and by_var.loc["V", "n_tracts"] == 3
    assert by_var.loc["V", "median_ratio"] == pytest.approx(1.0)
    assert check["max_abs_estimate_diff"] == 0.0
    assert set(by_bin.index.get_level_values("numerator_bin")) == {"1-10", "11-50", ">200"}


def test_validation_variables_exclude_uncovered_tables():
    from tractwise.registry import load_registry

    got = {v for v, *_ in vre.validation_variables(load_registry())}
    assert {"INC_POV", "INC_UNEMP", "HOU_CROWD", "HOU_MOBILE", "TRN_LONG45", "TRN_LONG60"} == got  # not HOU_PLUMB, HOU_KITCH, TRN_NOVEH


def test_formula_used_in_validation_is_the_pipeline_formula():
    # exact-vs-approx comparison reads the pipeline SE; spot-check the underlying proportion formula
    se, fb = se_proportion(np.array(30.0), 5.0, np.array(100.0), 8.0)
    assert float(se) == pytest.approx(np.sqrt(25 - 0.09 * 64) / 100)
    assert not bool(fb)
