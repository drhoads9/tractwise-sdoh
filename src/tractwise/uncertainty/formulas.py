"""Census approximation formulas for standard errors (spec 6.1).

Source: Census Bureau, "Worked Examples for Approximating Standard Errors Using American Community
Survey Data" (2024), formulas (2)-(7). Every formula ignores covariance between estimates, as the
Census document states. All functions are vectorized over numpy arrays / pandas Series and return
NaN where an input is NaN.
"""

from __future__ import annotations

import numpy as np

Z90 = 1.645  # ACS margins of error are published at the 90% level


def moe_to_se(moe):
    """Standard Error = Margin of Error / 1.645 (Census formula, Example 1)."""
    return moe / Z90


def se_sum(*ses):
    """SE of a sum or difference of estimates: sqrt(sum SE_i^2) (formula 2)."""
    total = 0.0
    for s in ses:
        total = total + s**2
    return total**0.5


def se_product(x, se_x, y, se_y):
    """SE of a product X*Y: sqrt(X^2 SE_Y^2 + Y^2 SE_X^2) (formula 6)."""
    return (x**2 * se_y**2 + y**2 * se_x**2) ** 0.5


def se_ratio(x, se_x, y, se_y):
    """SE of a ratio R = X/Y where X is not a subset of Y (formula 4):
    (1/Y) sqrt(SE_X^2 + R^2 SE_Y^2)."""
    r = x / y
    return (se_x**2 + r**2 * se_y**2) ** 0.5 / y


def se_proportion(x, se_x, y, se_y):
    """SE of a proportion P = X/Y where X is a subset of Y (formula 3):
    (1/Y) sqrt(SE_X^2 - P^2 SE_Y^2); if the radicand is negative, use the ratio formula.

    Returns (se, used_ratio_fallback) where used_ratio_fallback is a boolean array.
    """
    p = x / y
    radicand = se_x**2 - p**2 * se_y**2
    use_fallback = radicand < 0
    se = np.where(use_fallback, se_ratio(x, se_x, y, se_y), np.sqrt(np.where(use_fallback, 0.0, radicand)) / y)
    if hasattr(x, "index"):  # keep pandas alignment when called with Series
        import pandas as pd

        se = pd.Series(se, index=x.index)
        use_fallback = pd.Series(use_fallback, index=x.index)
    return se, use_fallback


def z_score(est1, se1, est2, se2):
    """Z statistic for the difference between two estimates (formula 7)."""
    return (est1 - est2) / (se1**2 + se2**2) ** 0.5
