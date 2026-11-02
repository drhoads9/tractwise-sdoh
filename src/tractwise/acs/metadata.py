"""ACS variable metadata and the authoritative label assertion (spec Section 5.3)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from tractwise import paths
from tractwise.provenance import (
    append_manifest,
    replace_auto_block,
    sha256_bytes,
)
from tractwise.registry import Registry, Variable, moe_cell

CENSUS_HOST = "https://api.census.gov"
DATASET = "acs/acs5"


class LabelAssertionError(RuntimeError):
    """Raised when a registry cell is missing or its Census label contradicts the registry."""


def variables_url(year: int, period: int = 5) -> str:
    if period != 5:
        raise ValueError("only ACS 5-year (period=5) is supported")
    return f"{CENSUS_HOST}/data/{year}/{DATASET}/variables.json"


def variables_path(year: int) -> Path:
    return paths.RAW_DIR / "meta" / f"variables_{year}.json"


def load_variables(year: int, *, refresh: bool = False, timeout: int = 180) -> dict[str, dict[str, Any]]:
    """Return the Census variable dictionary for a vintage (cached; provenance-logged)."""
    p = variables_path(year)
    if refresh or not p.is_file():
        url = variables_url(year)
        r = requests.get(url, timeout=timeout)
        r.raise_for_status()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(r.content)
        append_manifest(
            {
                "dataset": f"census_acs5_variables_{year}",
                "url": url,
                "bytes": len(r.content),
                "sha256": sha256_bytes(r.content),
                "year": year,
            }
        )
    return json.loads(p.read_text(encoding="utf-8"))["variables"]


def _has_moe(variables: dict[str, dict[str, Any]], cell: str) -> bool:
    """The MOE twin is listed in the E variable's `attributes` field (variables.json has no M rows)."""
    meta = variables.get(cell)
    if not meta:
        return False
    return moe_cell(cell) in str(meta.get("attributes", "")).split(",")


def _contains_all(label: str, needles: tuple[str, ...]) -> bool:
    low = label.lower()
    return all(n.lower() in low for n in needles)


def _regex_ok(label: str, pattern: str | None) -> bool:
    return True if not pattern else re.search(pattern, label, flags=re.IGNORECASE) is not None


def _expectation_text(contains: tuple[str, ...], regex: str | None, extra: tuple[str, ...] = ()) -> str:
    parts = [f'contains "{c}"' for c in (*contains, *extra)]
    if regex:
        parts.append(f"matches /{regex}/")
    return "; ".join(parts) if parts else "(exists)"


def _check_cell(
    v: Variable,
    cell: str,
    role: str,
    variables: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    meta = variables.get(cell)
    label = meta["label"] if meta else None
    row: dict[str, Any] = {
        "variable_id": v.id,
        "cell": cell,
        "role": role,
        "label": label,
        "moe_exists": _has_moe(variables, cell),
    }
    if label is None:
        row.update(passed=False, expected="(exists)", failure="cell code not published")
        return row

    if role == "numerator":
        contains: tuple[str, ...] = v.expected_label_contains + v.expected_label_by_cell.get(cell, ())
        regex = v.expected_label_regex
    elif role == "denominator":
        contains, regex = v.denominator_label_contains, v.denominator_label_regex
    else:
        contains, regex = v.denominator_subtract_label_contains, None

    ok = _contains_all(label, contains) and _regex_ok(label, regex) and row["moe_exists"]
    row["expected"] = _expectation_text(contains, regex)
    row["passed"] = bool(ok)
    if not ok:
        missing = [c for c in contains if c.lower() not in label.lower()]
        why = []
        if missing:
            why.append("missing " + ", ".join(f'"{m}"' for m in missing))
        if not _regex_ok(label, regex):
            why.append(f"regex /{regex}/ did not match")
        if not row["moe_exists"]:
            why.append("MOE twin not published")
        row["failure"] = "; ".join(why)

    # Literal Appendix B strings (reported, never gating).
    if role == "numerator" and v.spec_expected_label_contains:
        row["spec_expected"] = _expectation_text(v.spec_expected_label_contains, None)
        row["spec_passed"] = _contains_all(label, v.spec_expected_label_contains)
    return row


def run_label_assertion(
    registry: Registry,
    year: int,
    variables: dict[str, dict[str, Any]] | None = None,
) -> pd.DataFrame:
    """Check every registry cell against the live label. Returns one row per (variable, cell, role)."""
    variables = variables if variables is not None else load_variables(year)
    rows: list[dict[str, Any]] = []
    for v in registry.variables:
        if v.kind == "derived":
            continue
        for c in v.numerator_cells:
            rows.append(_check_cell(v, c, "numerator", variables))
        for c in v.denominator_cells or ():
            rows.append(_check_cell(v, c, "denominator", variables))
        for c in v.denominator_subtract_cells:
            rows.append(_check_cell(v, c, "denominator_subtract", variables))
    for chk in registry.consistency_checks:
        for c in (*chk.lhs, *chk.rhs_plus, *chk.rhs_minus):
            meta = variables.get(c)
            rows.append(
                {
                    "variable_id": chk.id,
                    "cell": c,
                    "role": "consistency_check",
                    "label": meta["label"] if meta else None,
                    "moe_exists": _has_moe(variables, c),
                    "expected": "(exists)",
                    "passed": meta is not None and _has_moe(variables, c),
                    "failure": None if meta else "cell code not published",
                }
            )
    df = pd.DataFrame(rows)
    df.insert(0, "vintage", year)
    return df


def failures_markdown(df: pd.DataFrame, year: int) -> str:
    bad = df[~df["passed"]]
    lines = [f"### Label-assertion failures, ACS 5-year {year}", ""]
    if bad.empty:
        lines.append("None.")
    else:
        lines += [
            "The build was stopped (spec 5.3). No substitute cell was used.",
            "",
            "| Variable | Cell | Expected | Actual label | Problem |",
            "|---|---|---|---|---|",
        ]
        for _, r in bad.iterrows():
            lines.append(
                f"| {r['variable_id']} | `{r['cell']}` | {r['expected']} | "
                f"{r['label'] if r['label'] else '(not published)'} | {r.get('failure')} |"
            )
    return "\n".join(lines)


def assert_labels_or_stop(registry: Registry, year: int) -> pd.DataFrame:
    """Gate used by the build: on any failure write docs/open_questions.md and raise."""
    df = run_label_assertion(registry, year)
    replace_auto_block(
        paths.DOCS_DIR / "open_questions.md",
        f"label-assertion-{year}",
        failures_markdown(df, year),
        header="# Open questions for the owner\n",
    )
    if not df["passed"].all():
        n = int((~df["passed"]).sum())
        raise LabelAssertionError(
            f"{n} registry cell(s) failed the label assertion for ACS {year}; see docs/open_questions.md"
        )
    return df


def label_drift(
    registry: Registry,
    year_a: int,
    year_b: int,
) -> pd.DataFrame:
    """Cells whose label (or existence) differs between two vintages, for cells the registry uses."""
    va, vb = load_variables(year_a), load_variables(year_b)
    rows = []
    for c in registry.estimate_cells():
        la = va.get(c, {}).get("label")
        lb = vb.get(c, {}).get("label")
        if la != lb:
            rows.append({"cell": c, f"label_{year_a}": la, f"label_{year_b}": lb})
    return pd.DataFrame(rows)


def census_api_key() -> str:
    key = os.environ.get("CENSUS_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "CENSUS_API_KEY is not set. Request a key at https://api.census.gov/data/key_signup.html "
            "and export it (never commit it); stopping per spec 5.1."
        )
    return key


def five_year_available(year: int, *, timeout: float = 30.0) -> bool:
    """True if the Census API serves the ACS 5-year dataset for `year` (checks one small variable endpoint)."""
    import requests

    url = f"https://api.census.gov/data/{year}/acs/acs5/variables/B01001_001E.json"
    r = requests.get(url, timeout=timeout)
    if r.status_code == 200:
        return True
    if r.status_code in (404, 400):
        return False
    r.raise_for_status()
    return False
