"""Null-MOE policy (OQ-NULLSE, owner decision 2026-12-08): impute the median-income SE for coded tracts.

Census sentinel `-333333333` means the median falls in an open-ended interval, so no MOE is published
(Worked Examples / Accuracy of the Data, exception 3). After Phase 1 cleaning, the only cell that has
an estimate but no MOE is B19013_001 in top-coded (250,001) and bottom-coded (2,499) tracts.

Rule (one rule for both ends, one parameter k): for every coded tract set

    SE = CV * code,   CV = median( SE_j / E_j ) over the k uncoded tracts j whose estimate is nearest
                      to the code (SE_j = MOE_j / 1.645)

A relative error (not an absolute SE) is borrowed so the imputed SE cannot exceed the possible range
below the 2,499 bottom code. The imputed tracts are flagged `SE_IMPUTED`. Caveats (see
docs/design_notes.md): for top-coded tracts the true value is >= the code, so a symmetric normal
draw is only a convention; for the 5 bottom-coded tracts the nearest uncoded tracts are 2-7x above the
code, so this is an extrapolation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from tractwise.uncertainty.formulas import Z90

INCOME_E = "B19013_001E"
INCOME_M = "B19013_001M"
DEFAULT_K = 200


@dataclass
class ImputationInfo:
    code: float
    n_tracts: int
    k: int
    n_reference: int
    cv: float
    se: float
    reference_min: float
    reference_max: float
    cell: str = INCOME_E


def impute_coded_se(
    clean: pd.DataFrame, e_cell: str, m_cell: str, coded: pd.Series, *, k: int = DEFAULT_K
) -> tuple[pd.Series, list[ImputationInfo]]:
    """OQ-NULLSE rule for one median cell. Return (se, info). `se` is NaN except for coded tracts; `coded` is boolean."""
    e, m = clean[e_cell], clean[m_cell]
    coded = coded.astype(bool)
    ref = e.notna() & m.notna() & (m > 0) & ~coded
    ref_e = e[ref].to_numpy()
    ref_cv = (m[ref] / Z90 / e[ref]).to_numpy()
    order = np.argsort(ref_e)
    ref_e, ref_cv = ref_e[order], ref_cv[order]

    se = pd.Series(np.nan, index=clean.index)
    info: list[ImputationInfo] = []
    for code in sorted(e[coded].dropna().unique()):
        idx = np.argsort(np.abs(ref_e - code), kind="stable")[:k]
        cv = float(np.median(ref_cv[idx]))
        sel = coded & (e == code)
        se[sel] = cv * float(code)
        info.append(
            ImputationInfo(
                code=float(code), n_tracts=int(sel.sum()), k=min(k, len(ref_e)), n_reference=int(len(ref_e)),
                cv=cv, se=cv * float(code), reference_min=float(ref_e[idx].min()), reference_max=float(ref_e[idx].max()),
                cell=e_cell,
            )
        )
    return se, info


def impute_coded_income_se(
    clean: pd.DataFrame, coded: pd.Series, *, k: int = DEFAULT_K
) -> tuple[pd.Series, list[ImputationInfo]]:
    """Median household income (B19013_001): coded tracts are those flagged top/bottom-coded in Phase 1."""
    return impute_coded_se(clean, INCOME_E, INCOME_M, coded, k=k)


def detect_coded_median(clean: pd.DataFrame, e_cell: str, m_cell: str) -> tuple[pd.Series, dict]:
    """Phase 3b medians (rent / owner-cost burden): the published value sits at the lowest or highest code of the
    distribution and has no published MOE (annotation -333333333). Same rule as income (OQ-NULLSE): coded tracts are those
    with an estimate, no MOE, and an estimate at the observed minimum or maximum. Any other estimate-without-MOE tracts are
    counted in the returned report (and left without an SE)."""
    e, m = clean[e_cell], clean[m_cell]
    no_moe = e.notna() & m.isna()
    lo, hi = e.min(), e.max()
    coded = no_moe & e.isin([lo, hi])
    return coded, {"cell": e_cell, "lowest_code": float(lo), "highest_code": float(hi),
                   "n_coded_low": int((coded & (e == lo)).sum()), "n_coded_high": int((coded & (e == hi)).sum()),
                   "n_estimate_without_moe_not_coded": int((no_moe & ~coded).sum()),
                   "n_valid": int(e.notna().sum())}


def sensitivity_to_k(clean: pd.DataFrame, coded: pd.Series, ks=(100, 200, 400)) -> pd.DataFrame:
    rows = []
    for k in ks:
        _, info = impute_coded_income_se(clean, coded, k=k)
        for i in info:
            rows.append({"k": k, "code": i.code, "n_tracts": i.n_tracts, "cv": i.cv, "se": i.se})
    return pd.DataFrame(rows)
