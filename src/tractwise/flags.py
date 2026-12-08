"""Per-tract data flags that do not change any value (OQ-TOPCODE: leave as published, flag, revisit in Phase 3)."""

from __future__ import annotations

import pandas as pd

# Census bounds for published median household income (B19013_001E). In these tracts the published MOE is the
# annotation -333333333, so the true median and its uncertainty are unknown (censored, not measured).
MEDHHI_TOPCODE = 250001.0
MEDHHI_BOTTOMCODE = 2499.0


def build_flags(clean: pd.DataFrame) -> pd.DataFrame:
    """One row per tract. Flags describe the published value; they never alter it."""
    est = clean["B19013_001E"]
    out = pd.DataFrame({"GEOID": clean["GEOID"].to_numpy()}, index=clean.index)
    out["INC_MEDHHI_TOPCODED"] = (est == MEDHHI_TOPCODE).to_numpy()
    out["INC_MEDHHI_BOTTOMCODED"] = (est == MEDHHI_BOTTOMCODE).to_numpy()
    out["INC_MEDHHI_CENSORED"] = out["INC_MEDHHI_TOPCODED"] | out["INC_MEDHHI_BOTTOMCODED"]
    return out
