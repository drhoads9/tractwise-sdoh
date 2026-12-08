"""Standard errors for every registry variable (spec 6.1), using Census approximation formulas.

Policy (decided under OQ-VRE, option A): approximation formulas for all variables, uniform treatment,
validated against replicate-based SEs where tract-level replicates exist. Covariance between cells is
ignored (stated limitation: SEs are conservative for rare variables, see the Delaware pilot).

Cell SEs come from the cleaned MOEs: sentinel -555555555 (controlled estimate) is already 0,
other sentinels are NaN. The only cell with an estimate but no MOE is B19013_001 in coded tracts; its
SE is imputed by `nullse` (OQ-NULLSE) and flagged.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from tractwise.registry import Registry, Variable, moe_cell
from tractwise.uncertainty.formulas import moe_to_se, se_proportion, se_ratio, se_sum
from tractwise.uncertainty.nullse import (
    DEFAULT_K,
    INCOME_E,
    ImputationInfo,
    impute_coded_income_se,
)

METHODS = [
    "sum",
    "proportion",
    "proportion_ratio_fallback",
    "ratio",
    "published_moe",
    "imputed_cv",
    "derived_independent",
]


@dataclass
class SEResult:
    se: pd.DataFrame  # columns = registry IDs; NaN where the value or any needed SE is missing
    method: pd.DataFrame  # same shape, strings (NaN where se is NaN)
    se_imputed: pd.DataFrame  # boolean, same shape; True where a cell SE was imputed (OQ-NULLSE)
    imputation: list[ImputationInfo]


def cell_se(clean: pd.DataFrame, cell: str, income_se: pd.Series | None = None) -> pd.Series:
    """SE of one estimate cell. For B19013_001E, coded tracts take the imputed SE."""
    se = moe_to_se(clean[moe_cell(cell)])
    if cell == INCOME_E and income_se is not None:
        se = se.where(income_se.isna(), income_se)
    return se


def _sum_se(clean: pd.DataFrame, cells, income_se) -> pd.Series:
    parts = [cell_se(clean, c, income_se) for c in cells]
    out = se_sum(*parts)
    # se_sum propagates NaN through the addition; keep that.
    return out


def _sum_est(clean: pd.DataFrame, cells) -> pd.Series:
    return clean[list(cells)].sum(axis=1, skipna=False)


def _one(clean, v: Variable, values: pd.Series, income_se, net_pov_fit, se_cache):
    n = len(clean)
    nan = pd.Series(np.nan, index=clean.index)
    if v.kind == "derived":  # FOOD_SNAP_NET_POV = y - (a + b x), national fit held fixed
        if net_pov_fit is None:
            return nan, pd.Series(np.nan, index=clean.index, dtype=object)
        b = net_pov_fit["slope"]
        se = (se_cache["FOOD_SNAP"] ** 2 + (b * se_cache["INC_POV"]) ** 2) ** 0.5
        se = se.where(values.notna())
        return se, se.where(se.isna(), "derived_independent").astype(object)

    x = _sum_est(clean, v.numerator_cells)
    se_x = _sum_se(clean, v.numerator_cells, income_se)

    if v.kind == "median":  # single published cell: use its MOE directly (no derivation)
        assert len(v.numerator_cells) == 1 and v.denominator_cells is None
        se = se_x.where(values.notna())
        method = pd.Series("published_moe", index=clean.index, dtype=object)
        if income_se is not None and v.numerator_cells[0] == INCOME_E:
            method[income_se.notna()] = "imputed_cv"
        return se, method.where(se.notna())

    if v.denominator_cells is None:  # e.g. AUX_POP, a (sum of) count(s)
        se = se_x.where(values.notna())
        return se, pd.Series("sum", index=clean.index, dtype=object).where(se.notna())

    y = _sum_est(clean, v.denominator_cells)
    se_y_parts = [cell_se(clean, c, income_se) for c in v.denominator_cells]
    se_y_parts += [cell_se(clean, c, income_se) for c in v.denominator_subtract_cells]
    se_y = se_sum(*se_y_parts)  # a difference of cells adds variances (formula 2)
    if v.denominator_subtract_cells:
        y = y - _sum_est(clean, v.denominator_subtract_cells)

    valid = values.notna() & (y > 0)
    xs, ys = x.where(valid), y.where(valid)
    if v.kind == "proportion":
        se, fallback = se_proportion(xs, se_x, ys, se_y)
        method = pd.Series("proportion", index=clean.index, dtype=object)
        method[fallback.fillna(False).astype(bool)] = "proportion_ratio_fallback"
    else:  # "ratio": numerator is not a subset of the denominator
        se = se_ratio(xs, se_x, ys, se_y)
        method = pd.Series("ratio", index=clean.index, dtype=object)
    se = se.where(valid & se_x.notna() & se_y.notna())
    return se, method.where(se.notna())


def derive_se(
    clean: pd.DataFrame,
    values: pd.DataFrame,
    registry: Registry,
    coded_income: pd.Series | None,
    *,
    net_pov_fit: dict | None = None,
    k: int = DEFAULT_K,
) -> SEResult:
    """SE for every registry variable. `values` is the Phase 1 derived-values frame (aligned to `clean`).

    `coded_income` is a boolean Series marking tracts whose median income is top- or bottom-coded
    (flags.INC_MEDHHI_CENSORED); pass None to leave their SE null (policy A).
    """
    income_se, info = (None, [])
    if coded_income is not None:
        income_se, info = impute_coded_income_se(clean, coded_income, k=k)

    se_cols: dict[str, pd.Series] = {}
    method_cols: dict[str, pd.Series] = {}
    # Non-derived first, so derived variables can use their inputs' SEs.
    for v in sorted(registry.variables, key=lambda v: v.kind == "derived"):
        s, m = _one(clean, v, values[v.id], income_se, net_pov_fit, se_cols)
        se_cols[v.id], method_cols[v.id] = s, m

    order = [v.id for v in registry.variables]
    se = pd.DataFrame(se_cols)[order]
    method = pd.DataFrame(method_cols)[order]
    imputed = pd.DataFrame(False, index=clean.index, columns=order)
    if income_se is not None:
        for v in registry.variables:
            if INCOME_E in v.all_cells:
                imputed[v.id] = income_se.notna() & se[v.id].notna()
    return SEResult(se=se, method=method, se_imputed=imputed, imputation=info)
