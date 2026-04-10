from __future__ import annotations

import pandas as pd


def is_acs_sentinel(value: object) -> bool:
    """True if value is an ACS missing-data sentinel (negative integer or known large sentinels)."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return True
    try:
        if isinstance(value, str) and value.strip() == "":
            return True
        iv = int(float(str(value).strip()))
    except (TypeError, ValueError):
        return False
    if iv in (-666666666, -999999999, -888888888, -555555555, -333333333, -222222222):
        return True
    return iv < 0


def clean_sentinel_numeric(series: pd.Series) -> pd.Series:
    """Coerce to numeric; replace ACS sentinels and negatives with NA."""
    s = pd.to_numeric(series, errors="coerce")
    mask = s.notna() & (s < 0)
    return s.where(~mask)


def clean_sentinel_dataframe(df: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    out = df.copy()
    cols = columns if columns is not None else [c for c in out.columns if c.endswith("E")]
    for c in cols:
        if c in out.columns:
            out[c] = clean_sentinel_numeric(out[c])
    return out
