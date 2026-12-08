"""SE formulas must reproduce the numbers published in the Census Bureau's 2024 "Worked Examples for
Approximating Standard Errors Using American Community Survey Data" (data/raw/docs, registered in the
data manifest). Each test cites the example it reproduces."""

import numpy as np
import pytest

from tractwise.uncertainty.formulas import (
    moe_to_se,
    se_product,
    se_proportion,
    se_ratio,
    se_sum,
    z_score,
)

# Example 1: males never married (B12001, 2017): MOE 89,037 -> SE 54,126
# Example 2: females never married 41,142,530, MOE 84,363 -> SE 51,284; sum SE 74,563
MALES, MALES_MOE = 47_194_876, 89_037
FEMALES, FEMALES_MOE = 41_142_530, 84_363


def test_example1_moe_to_se():
    assert round(moe_to_se(MALES_MOE)) == 54_126


def test_example2_sum():
    se_m, se_f = moe_to_se(MALES_MOE), moe_to_se(FEMALES_MOE)
    assert round(moe_to_se(FEMALES_MOE)) == 51_284
    assert round(se_sum(se_m, se_f)) == 74_563


def test_example3_proportion_percent():
    # Published: 46.57% with SE 0.04 percentage points. The Census text rounds 54,126 / 51,284 / 74,563.
    total = MALES + FEMALES
    se_total = se_sum(moe_to_se(MALES_MOE), moe_to_se(FEMALES_MOE))
    se, fallback = se_proportion(np.array(FEMALES, float), moe_to_se(FEMALES_MOE), np.array(total, float), se_total)
    assert round(100 * FEMALES / total, 2) == 46.57
    assert round(float(100 * se), 2) == 0.04
    assert not bool(fallback)


def test_example4_ratio():
    # Published: ratio 1.147, SE 0.002, MOE 0.003.
    se = se_ratio(np.array(MALES, float), 54_126.0, np.array(FEMALES, float), 51_284.0)
    assert round(MALES / FEMALES, 3) == 1.147
    assert round(float(se), 3) == 0.002
    assert round(float(1.645 * se), 3) == 0.003


def test_example5_product():
    # Published: SE 123,102 for 75,022,569 owner-occupied units x 0.825 single-unit-detached share.
    se = se_product(75_022_569.0, 227_992 / 1.645, 0.825, 0.001 / 1.645)
    assert round(float(moe_to_se(227_992))) == 138_597
    assert round(float(se)) == 123_102


def test_proportion_falls_back_to_ratio_when_radicand_negative():
    # SE_X small relative to p^2 SE_Y^2 -> negative radicand -> ratio formula (Census: "use the ratio formula")
    x, se_x, y, se_y = np.array(90.0), 1.0, np.array(100.0), 5.0
    se, fb = se_proportion(x, se_x, y, se_y)
    assert bool(fb)
    assert float(se) == pytest.approx(float(se_ratio(x, se_x, y, se_y)))


def test_statistical_test_example():
    # "Z = 1.857 > 1.645" for X1 = 6.0 (SE 0.5) and X2 = 5.0 (SE 0.2).
    assert round(float(z_score(6.0, 0.5, 5.0, 0.2)), 3) == 1.857


def test_example_b_sum_overestimates_when_controlled_estimates_are_summed():
    # B05003 (2009): males 151,375,321, published MOE 27,279 -> SE 16,583.0
    published = 27_279 / 1.645
    assert round(published, 1) == 16_583.0
    first = se_sum(moe_to_se(24_365), moe_to_se(23_525))  # under 18 + 18 and over
    assert round(float(first) / published, 2) == 1.24
    six = se_sum(*(moe_to_se(m) for m in (31_397, 10_289, 20_228, 70_210, 39_658, 65_533)))
    assert round(float(six) / published, 2) == 4.07


def test_example_c_six_age_groups_is_about_3_6_times_published():
    # B09017/B01001 (2009): published SE for people 65+ is 20,689 / 1.645 = 12,577
    published = 20_689 / 1.645
    assert round(published) == 12_577
    approx = se_sum(*(moe_to_se(m) for m in (30_854, 30_398, 34_466, 29_913, 30_987, 26_381)))
    assert round(float(approx) / published, 1) == 3.6


def test_controlled_estimate_has_zero_se():
    # Census: a '*****' MOE (sentinel -555555555) means a controlled estimate; use SE 0 in later formulas.
    assert se_sum(0.0, 3.0) == 3.0
