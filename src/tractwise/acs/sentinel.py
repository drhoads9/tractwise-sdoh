"""Census sentinel / annotation values (spec Section 5.2).

Source: Census Bureau, "Notes on ACS Estimate and Annotation Values"
(https://www.census.gov/data/developers/data-sets/acs-1year/notes-on-acs-estimate-and-annotation-values.html,
read 2026-11-01). Meanings below are quoted/paraphrased from that table.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# code -> (annotation, short meaning)
SENTINELS: dict[int, tuple[str, str]] = {
    -666666666: ("-", "insufficient sample observations to compute the estimate (for a 5-year median: "
                      "MOE larger than the median, or open-ended interval)"),
    -999999999: ("N", "insufficient sample cases in the geographic area; estimate/MOE cannot be displayed"),
    -888888888: ("(X)", "not applicable or not available"),
    -222222222: ("**", "MOE could not be computed: insufficient sample observations"),
    -333333333: ("***", "MOE could not be computed: median in lowest/highest open-ended interval"),
    -555555555: ("*****", "estimate is controlled to an independent total; MOE may be treated as zero"),
}

SENTINEL_CODES = np.array(sorted(SENTINELS), dtype="int64")

# MOE policy (documented in docs/design_notes.md and reports/A_data_inventory.md):
#   -555555555 -> MOE = 0 (controlled; SE = 0). Flag kept in counts.
#   every other sentinel -> MOE = NaN (null SE). Phase 2 owns the null-SE policy; Phase 1 only counts.
MOE_CONTROLLED = -555555555


@dataclass(frozen=True)
class CleanResult:
    values: pd.Series
    counts: dict[int, int]
    unrecognized_negative: int


def to_numeric(series: pd.Series) -> pd.Series:
    """Census API returns strings (and nulls); coerce to float64 without altering sentinel ints."""
    return pd.to_numeric(series, errors="coerce").astype("float64")


def clean_estimate(raw: pd.Series) -> CleanResult:
    """Estimate columns: every recognized sentinel -> NaN. Unrecognized negatives -> NaN and counted."""
    s = to_numeric(raw)
    counts = {int(code): int((s == code).sum()) for code in SENTINEL_CODES}
    known = s.isin(SENTINEL_CODES)
    neg_other = (s < 0) & ~known
    out = s.mask(known | neg_other)
    return CleanResult(out, {k: v for k, v in counts.items() if v}, int(neg_other.sum()))


def clean_moe(raw: pd.Series) -> CleanResult:
    """MOE columns: controlled (-555555555) -> 0.0; other sentinels and unrecognized negatives -> NaN."""
    s = to_numeric(raw)
    counts = {int(code): int((s == code).sum()) for code in SENTINEL_CODES}
    controlled = s == MOE_CONTROLLED
    known = s.isin(SENTINEL_CODES)
    neg_other = (s < 0) & ~known
    out = s.mask((known & ~controlled) | neg_other)
    out = out.mask(controlled, 0.0)
    return CleanResult(out, {k: v for k, v in counts.items() if v}, int(neg_other.sum()))


def clean_frame(
    raw: pd.DataFrame,
    cells: list[str],
    moe_of,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean E and M columns for `cells`; return (clean_frame, sentinel_count_table).

    `moe_of` maps an E cell to its M cell. Columns missing from `raw` raise KeyError (fail loudly).
    """
    out: dict[str, pd.Series] = {}
    rows: list[dict[str, object]] = []
    for e in cells:
        m = moe_of(e)
        for col, fn, kind in ((e, clean_estimate, "E"), (m, clean_moe, "M")):
            if col not in raw.columns:
                raise KeyError(f"expected column {col} missing from fetched data")
            res = fn(raw[col])
            out[col] = res.values
            n_null_raw = int(raw[col].isna().sum())
            row: dict[str, object] = {
                "cell": e,
                "field": kind,
                "n_rows": len(raw),
                "n_api_null": n_null_raw,
                "n_unrecognized_negative": res.unrecognized_negative,
            }
            for code in SENTINEL_CODES:
                row[str(int(code))] = res.counts.get(int(code), 0)
            rows.append(row)
    return pd.DataFrame(out, index=raw.index), pd.DataFrame(rows)
