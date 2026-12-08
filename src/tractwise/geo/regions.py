"""U.S. Census Bureau regions by state FIPS (50 states + DC)."""

from __future__ import annotations

REGIONS: dict[str, list[str]] = {
    "Northeast": ["09", "23", "25", "33", "34", "36", "42", "44", "50"],
    "Midwest": ["17", "18", "19", "20", "26", "27", "29", "31", "38", "39", "46", "55"],
    "South": ["01", "05", "10", "11", "12", "13", "21", "22", "24", "28", "37", "40", "45", "47",
              "48", "51", "54"],
    "West": ["02", "04", "06", "08", "15", "16", "30", "32", "35", "41", "49", "53", "56"],
}

STATE_TO_REGION: dict[str, str] = {s: r for r, ss in REGIONS.items() for s in ss}


def region_of(state_fips: str) -> str | None:
    return STATE_TO_REGION.get(str(state_fips).zfill(2))
