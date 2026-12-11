"""Derive registry variables (rates, aggregates, residual) from cleaned ACS cells.

Phase 1 produces point estimates and reasons for missingness only. Standard errors for derived
variables are the Phase 2 uncertainty layer (spec Section 6).

Missing-data policy: a derived value is null if ANY contributing cell (numerator or denominator) is
null. A zero or negative denominator is null with reason `zero_denominator`.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from tractwise.registry import Registry, Variable

REASONS = ["ok", "missing_numerator", "missing_denominator", "zero_denominator", "derived_input_missing"]


@dataclass
class DerivedResult:
    values: pd.DataFrame  # index = clean.index, columns = registry IDs
    reasons: pd.DataFrame  # same shape, categorical
    net_pov_fit: dict[str, float] | None


def _sum(df: pd.DataFrame, cells: tuple[str, ...]) -> pd.Series:
    return df[list(cells)].sum(axis=1, skipna=False)


def _derive_one(df: pd.DataFrame, v: Variable) -> tuple[pd.Series, pd.Series]:
    num = _sum(df, v.numerator_cells)
    reason = pd.Series("ok", index=df.index, dtype="object")
    reason[num.isna()] = "missing_numerator"
    if v.denominator_cells is None:
        return num, reason.astype("category")

    den = _sum(df, v.denominator_cells)
    if v.denominator_subtract_cells:
        den = den - _sum(df, v.denominator_subtract_cells)
    den_missing = den.isna() & (reason == "ok")
    reason[den_missing] = "missing_denominator"
    zero = (den <= 0) & den.notna() & (reason == "ok")
    reason[zero] = "zero_denominator"
    val = (num / den).where(reason == "ok")
    return val, reason.astype("category")


def derive_all(clean: pd.DataFrame, registry: Registry) -> DerivedResult:
    vals: dict[str, pd.Series] = {}
    reas: dict[str, pd.Series] = {}
    fit: dict[str, float] | None = None
    for v in registry.variables:
        if v.kind == "derived":
            continue
        vals[v.id], reas[v.id] = _derive_one(clean, v)

    # FOOD_SNAP_NET_POV: national OLS residual of FOOD_SNAP on INC_POV (complete cases).
    if "FOOD_SNAP_NET_POV" in registry.by_id:
        y, x = vals["FOOD_SNAP"], vals["INC_POV"]
        ok = y.notna() & x.notna()
        r = pd.Series("ok", index=clean.index, dtype="object")
        r[~ok] = "derived_input_missing"
        reas["FOOD_SNAP_NET_POV"] = r.astype("category")
        if ok.sum() >= 3 and x[ok].std() > 0:
            slope, intercept = np.polyfit(x[ok].to_numpy(), y[ok].to_numpy(), 1)
            vals["FOOD_SNAP_NET_POV"] = (y - (intercept + slope * x)).where(ok)
            fit = {"intercept": float(intercept), "slope": float(slope), "n": int(ok.sum()),
                   "r": float(np.corrcoef(x[ok], y[ok])[0, 1])}
        else:  # too few complete cases to fit (for example a tiny test fixture): leave null
            vals["FOOD_SNAP_NET_POV"] = pd.Series(np.nan, index=clean.index)

    # Phase 3b derived variables: simple functions of two derived proportions (no cell inputs).
    for v in registry.variables:
        if v.kind != "derived" or v.derived_op is None:
            continue
        a, b = (vals[i] for i in v.derived_from)
        ok = a.notna() & b.notna()
        r = pd.Series("ok", index=clean.index, dtype="object")
        r[~ok] = "derived_input_missing"
        reas[v.id] = r.astype("category")
        vals[v.id] = (np.minimum(1.0, a + b) if v.derived_op == "sum_cap1" else np.maximum(a, b)).where(ok)

    order = [v.id for v in registry.variables]
    return DerivedResult(
        values=pd.DataFrame(vals)[order],
        reasons=pd.DataFrame(reas)[order],
        net_pov_fit=fit,
    )


def run_consistency_checks(clean: pd.DataFrame, registry: Registry) -> pd.DataFrame:
    rows = []
    for chk in registry.consistency_checks:
        lhs = _sum(clean, chk.lhs)
        rhs = _sum(clean, chk.rhs_plus) - (_sum(clean, chk.rhs_minus) if chk.rhs_minus else 0.0)
        ok = lhs.notna() & rhs.notna()
        diff = (lhs - rhs)[ok]
        bad = diff.abs() > chk.tolerance_abs
        rows.append(
            {
                "check": chk.id,
                "description": chk.description,
                "n_compared": int(ok.sum()),
                "n_differ": int(bad.sum()),
                "share_differ": float(bad.mean()) if len(diff) else float("nan"),
                "max_abs_diff": float(diff.abs().max()) if len(diff) else float("nan"),
                "tolerance_abs": chk.tolerance_abs,
            }
        )
    return pd.DataFrame(rows)


def range_anomalies(values: pd.DataFrame, registry: Registry) -> pd.DataFrame:
    rows = []
    for v in registry.variables:
        if v.kind != "proportion":
            continue
        s = values[v.id].dropna()
        rows.append(
            {
                "variable_id": v.id,
                "n_valid": len(s),
                "n_lt_0": int((s < 0).sum()),
                "n_gt_1": int((s > 1).sum()),
                "max": float(s.max()) if len(s) else float("nan"),
            }
        )
    return pd.DataFrame(rows)
