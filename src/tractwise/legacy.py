"""Evaluate the legacy package's variable logic against live Census labels and diff it with the registry."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from tractwise.paths import CONFIG_DIR
from tractwise.registry import Registry


def load_legacy(path: Path | None = None) -> list[dict[str, Any]]:
    p = path or CONFIG_DIR / "legacy_definitions.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8"))["legacy"]


def _group_estimates(variables: dict[str, dict[str, Any]], group: str) -> dict[str, str]:
    out = {}
    for name, meta in variables.items():
        if name.startswith(group + "_") and name.endswith("E") and name[len(group) + 1 : -1].isdigit():
            out[name] = meta.get("label", "")
    return out


def resolve(spec: dict[str, Any] | None, variables: dict[str, dict[str, Any]]) -> list[str] | None:
    """Return the cells a legacy selector resolves to (None if the legacy item had no definition)."""
    if spec is None:
        return None
    cells: list[str] = []
    cells += list(spec.get("cells", []))
    for table, start, end in spec.get("ranges", []):
        cells += [f"{table}_{i:03d}E" for i in range(start, end + 1)]
    if "total_of" in spec:
        cells.append(f"{spec['total_of']}_001E")
    if "group" in spec:
        labels = _group_estimates(variables, spec["group"])
        rx = re.compile(spec["label_regex"]) if spec.get("label_regex") else None
        patterns = spec.get("patterns", [])
        for name, lab in labels.items():
            if rx is not None:
                if rx.search(lab):
                    cells.append(name)
            elif patterns:
                if any(p in lab for p in patterns):
                    cells.append(name)
            else:
                cells.append(name)
    return sorted(set(cells))


def _verdict(legacy_num: list[str] | None, reg_num: set[str]) -> str:
    if legacy_num is None:
        return "no legacy definition"
    ln = set(legacy_num)
    if not ln:
        return "SELECTS NOTHING (silent null)"
    if ln == reg_num:
        return "identical numerator"
    if not ln & reg_num:
        return "DISJOINT from registry numerator (wrong cells)"
    if ln > reg_num:
        return "OVER-SELECTS (superset: includes extra cells, double counting possible)"
    if ln < reg_num:
        return "UNDER-SELECTS (subset)"
    return "PARTIAL OVERLAP"


def diff_against_registry(registry: Registry, variables: dict[str, dict[str, Any]]) -> pd.DataFrame:
    rows = []
    by_id = registry.by_id
    for item in load_legacy():
        rid = item.get("registry_id")
        ln = resolve(item.get("numerator"), variables)
        ld = resolve(item.get("denominator"), variables)
        minus = (item.get("denominator") or {}).get("minus", [])
        row: dict[str, Any] = {
            "legacy_name": item["legacy_name"],
            "registry_id": rid or "(dropped)",
            "legacy_numerator_n": None if ln is None else len(ln),
            "legacy_numerator": ", ".join(ln) if ln else "",
            "legacy_denominator": ", ".join(ld or []) + (f" - {', '.join(minus)}" if minus else ""),
        }
        if rid is None:
            row.update(registry_numerator="", registry_denominator="", verdict="dropped (not in spec registry)")
        else:
            v = by_id[rid]
            reg_num = set(v.numerator_cells)
            reg_den = "+".join(v.denominator_cells or ())
            if v.denominator_subtract_cells:
                reg_den += " - " + "-".join(v.denominator_subtract_cells)
            verdict = _verdict(ln, reg_num)
            if verdict.startswith("identical"):
                reg_den_set = set(v.denominator_cells or ()) - set(v.denominator_subtract_cells)
                ld_set = set(ld or [])
                if v.denominator_subtract_cells and ld_set == set(v.denominator_cells or ()):
                    verdict += "; denominator differs (registry also removes " + ", ".join(v.denominator_subtract_cells) + ")"
                elif not item.get("denominator_equivalent_to_registry") and ld is not None and ld_set != reg_den_set and ld_set != set(v.denominator_cells or ()):
                    verdict += "; denominator differs"
            row.update(
                registry_numerator=", ".join(sorted(reg_num)),
                registry_denominator=reg_den,
                verdict=verdict,
            )
        rows.append(row)
    return pd.DataFrame(rows)
