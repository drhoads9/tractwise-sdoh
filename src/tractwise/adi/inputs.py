"""ADI input registry (the 17 Singh variables), label assertion and input computation from block-group ACS cells."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd
import yaml

from tractwise.acs.metadata import load_variables
from tractwise.paths import CONFIG_DIR


@dataclass(frozen=True)
class AdiInput:
    id: str
    name: str
    coef: float
    kind: str  # median | prop | prop_complement | log_ratio | log_prop
    num: dict[str, str]
    den: dict[str, str] = field(default_factory=dict)
    confirmed: bool = False
    note: str = ""

    @property
    def cells(self) -> list[str]:
        return [*self.num, *self.den]


@lru_cache(maxsize=1)
def _raw() -> dict:
    return yaml.safe_load((CONFIG_DIR / "adi_inputs.yaml").read_text(encoding="utf-8"))


def load_inputs() -> list[AdiInput]:
    return [AdiInput(id=d["id"], name=d["name"], coef=float(d["coef"]), kind=d["kind"], num=dict(d["num"]), den=dict(d.get("den", {})),
                     confirmed=bool(d.get("confirmed", False)), note=d.get("note", "")) for d in _raw()["inputs"]]


def aux_cells() -> dict[str, str]:
    return dict(_raw()["aux"])


def median_bin_spec() -> dict[str, dict]:
    return dict(_raw()["median_bins"])


def all_cells(include_aux: bool = True, only: list[str] | None = None) -> list[str]:
    out: list[str] = []
    for inp in load_inputs():
        if only is None or inp.id in only:
            out += inp.cells
    if include_aux:
        out += list(aux_cells())
    return list(dict.fromkeys(out))


def assert_labels(year: int, inputs: list[AdiInput] | None = None, strict: bool = True) -> pd.DataFrame:
    """Every cell's Census label must contain its expected substring (case-sensitive); returns the full table, raises on failure."""
    variables = load_variables(year)
    rows = []
    for inp in inputs or load_inputs():
        for role, cells in (("numerator", inp.num), ("denominator", inp.den)):
            for cell, needle in cells.items():
                label = variables.get(cell + "E", {}).get("label", "<missing>").replace("Estimate!!", "")
                rows.append({"input": inp.id, "role": role, "cell": cell, "expected": needle, "label": label, "ok": needle in label})
    for cell, needle in aux_cells().items():
        label = variables.get(cell + "E", {}).get("label", "<missing>").replace("Estimate!!", "")
        rows.append({"input": "aux", "role": "aux", "cell": cell, "expected": needle, "label": label, "ok": needle in label})
    df = pd.DataFrame(rows)
    bad = df[~df["ok"]]
    if len(bad) and strict:
        raise RuntimeError("ADI label assertion failed:\n" + bad.to_string(index=False))
    return df


def _sum(df: pd.DataFrame, cells: dict[str, str] | list[str], suffix: str = "E") -> pd.Series:
    cols = [c + suffix for c in cells]
    return df[cols].sum(axis=1, min_count=len(cols))  # any missing component makes the sum missing


def compute_inputs(df: pd.DataFrame, *, medfi_col: str | None = None) -> pd.DataFrame:
    """Compute the 17 raw ADI inputs (not standardized) from a frame with E-suffixed cell columns, indexed by block-group GEOID.

    Missing stays missing (no imputation here); a zero denominator gives NaN for proportions (the Atlas rule for such cases is
    undocumented; see the A0 report). `medfi_col`, if given, replaces the median family income column (for imputation or sensitivity).
    """
    out = pd.DataFrame(index=df.index)
    for inp in load_inputs():
        if inp.kind == "median":
            col = medfi_col if (inp.id == "MEDFI" and medfi_col) else next(iter(inp.num)) + "E"
            x = df[col].astype(float)
            out[inp.id] = x.where(x > 0)  # sentinel/zero medians are not valid
            continue
        n, d = _sum(df, inp.num), (_sum(df, inp.den) if inp.den else None)
        if inp.kind == "prop":
            out[inp.id] = 100.0 * n / d.where(d > 0)
        elif inp.kind == "prop_complement":
            out[inp.id] = 100.0 - 100.0 * n / d.where(d > 0)
        elif inp.kind == "log_ratio":
            out[inp.id] = np.log(100.0 * (n + 1.0) / (d + 1.0))
        elif inp.kind == "log_prop":
            out[inp.id] = np.log(100.0 * (n + 1.0) / (d + 1.0))
        else:  # pragma: no cover
            raise ValueError(inp.kind)
    return out


def coefficients(ids: list[str] | None = None) -> pd.Series:
    return pd.Series({i.id: i.coef for i in load_inputs() if ids is None or i.id in ids})


def raw_score(x: pd.DataFrame, *, standardize: bool = False, drop: list[str] | None = None) -> pd.Series:
    """Unstandardized Singh ADI score = sum(coef * input) over the inputs present (any missing input -> missing score)."""
    ids = [c for c in x.columns if c not in (drop or [])]
    coef = coefficients(ids)
    z = x[ids]
    if standardize:
        z = (z - z.mean()) / z.std(ddof=1)
    return (z * coef).sum(axis=1, min_count=len(ids))
