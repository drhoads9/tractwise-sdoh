"""Fetch ACS table group metadata (variable labels) from the Census API."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import requests

CENSUS_HOST = "https://api.census.gov"

# Bundled fallbacks when offline (minimal); prefer API or scripts/download_acs_group_metadata.py
_SUPPORT_DIR = Path(__file__).resolve().parent / "support"


def group_layout_url(year: int, dataset: str, group_id: str) -> str:
    ds = dataset.strip("/")
    return f"{CENSUS_HOST}/data/{year}/{ds}/groups/{group_id}.json"


def fetch_group_layout(
    year: int,
    group_id: str,
    dataset: str = "acs/acs5",
    api_key: str | None = None,
    timeout: int = 60,
) -> dict[str, Any]:
    params: dict[str, str] = {}
    if api_key:
        params["key"] = api_key
    r = requests.get(group_layout_url(year, dataset, group_id), params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()


def load_group_layout_cached(
    year: int,
    group_id: str,
    dataset: str = "acs/acs5",
    api_key: str | None = None,
) -> dict[str, Any]:
    path = _SUPPORT_DIR / str(year) / f"{group_id}.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return fetch_group_layout(year, group_id, dataset=dataset, api_key=api_key)


def estimate_columns(layout: dict[str, Any]) -> dict[str, str]:
    """Map variable name -> label for columns ending in E (estimates)."""
    variables = layout.get("variables") or {}
    out: dict[str, str] = {}
    for name, meta in variables.items():
        if not name.endswith("E"):
            continue
        label = (meta or {}).get("label") or ""
        out[name] = label
    return out


def columns_matching_labels(
    labels_by_var: dict[str, str],
    patterns: list[str],
    *,
    label_regex: str | None = None,
    exclude_regex: str | None = None,
) -> list[str]:
    rx = re.compile(label_regex) if label_regex else None
    ex = re.compile(exclude_regex) if exclude_regex else None
    picked: list[str] = []
    for var, lab in labels_by_var.items():
        if ex and ex.search(lab):
            continue
        if rx:
            if not rx.search(lab):
                continue
        elif patterns:
            if not any(p in lab for p in patterns):
                continue
        picked.append(var)
    return sorted(set(picked))


def total_estimate_column(labels_by_var: dict[str, str], group_prefix: str) -> str:
    """Return the usual 'Estimate!!Total:' variable for a detail table."""
    for var, lab in labels_by_var.items():
        if var.startswith(group_prefix) and var.endswith("E") and lab.rstrip(":").endswith("Total"):
            if "!!Total:" in lab or lab.endswith("Total:"):
                return var
    # Fallback: smallest suffix number for group
    cands = sorted(v for v in labels_by_var if v.startswith(group_prefix) and v.endswith("E"))
    return cands[0] if cands else f"{group_prefix}_001E"
