"""ADI input registry (the 17 Singh variables), label assertion and input computation from block-group ACS cells."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd
import yaml

from tractwise.acs.metadata import load_variables
from tractwise.paths import CONFIG_DIR


def _norm(x: str) -> str:
    return x.replace(":", "")  # label punctuation differs across ACS vintages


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


def drop_for(year: int) -> list[str]:
    """Inputs not used in an ACS vintage: the phone variable was replaced by internet access from the 2020 ADI (Atlas changelog)."""
    return ["NOINT"] if year <= 2019 else ["NOPHONE"]


def aux_for(year: int) -> dict[str, str]:
    return {c: n for c, n in aux_cells().items() if not (c.startswith("B09019") and year < 2016)}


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
    for inp in inputs or [i for i in load_inputs() if i.id not in drop_for(year)]:
        for role, cells in (("numerator", inp.num), ("denominator", inp.den)):
            for cell, needle in cells.items():
                label = variables.get(cell + "E", {}).get("label", "<missing>").replace("Estimate!!", "")
                rows.append({"input": inp.id, "role": role, "cell": cell, "expected": needle, "label": label, "ok": _norm(needle) in _norm(label)})
    for cell, needle in aux_for(year).items():
        label = variables.get(cell + "E", {}).get("label", "<missing>").replace("Estimate!!", "")
        rows.append({"input": "aux", "role": "aux", "cell": cell, "expected": needle, "label": label, "ok": _norm(needle) in _norm(label)})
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
            if col not in df.columns:
                out[inp.id] = np.nan
                continue
            x = df[col].astype(float)
            out[inp.id] = x.where(x > 0)  # sentinel/zero medians are not valid
            continue
        if any(k + "E" not in df.columns for k in inp.cells):
            out[inp.id] = np.nan  # input not available in this ACS vintage (e.g. internet access before 2020)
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


def input_moe(df: pd.DataFrame) -> pd.DataFrame:
    """Approximate block-group margins of error of the computed inputs (Census approximation with the ratio fallback, as in the CMS CDI program's
    %moe macros; delta method on the log inputs). Columns follow compute_inputs; NaN where not computable. Units match compute_inputs (percent for proportions)."""
    out = pd.DataFrame(index=df.index)
    for inp in load_inputs():
        if inp.kind == "median":
            cell = next(iter(inp.num))
            m = df[cell + "M"].astype(float)
            out[inp.id] = m.where(m > 0)
            continue
        if any(k + "E" not in df.columns for k in inp.cells):
            out[inp.id] = np.nan
            continue
        n, d = _sum(df, inp.num), _sum(df, inp.den)
        n_moe = np.sqrt(sum(df[k + "M"].astype(float) ** 2 for k in inp.num))
        d_moe = np.sqrt(sum(df[k + "M"].astype(float) ** 2 for k in inp.den))
        if inp.kind in ("prop", "prop_complement"):
            p = n / d.where(d > 0)
            x_sub = n_moe**2 - p**2 * d_moe**2
            x_add = n_moe**2 + p**2 * d_moe**2
            out[inp.id] = 100.0 * np.sqrt(x_sub.where(x_sub > 0, x_add)) / d.where(d > 0)
        else:  # log_ratio, log_prop: delta method on ln((n+1)/(d+1))
            out[inp.id] = np.sqrt((n_moe / (n + 1.0)) ** 2 + (d_moe / (d + 1.0)) ** 2)
    return out
