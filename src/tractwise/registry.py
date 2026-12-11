"""Variable registry (config/variables.yaml): the single source of truth for ACS inputs."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from tractwise.paths import CONFIG_DIR

DOMAINS = {
    "income_employment",
    "housing",
    "transportation",
    "social_support",
    "food_access",
    "aux",
}
ROLES = {"core", "candidate", "exploratory", "context", "aux", "variant", "phase3b"}
KINDS = {"proportion", "ratio", "median", "derived"}
ORIENTATIONS = {"+", "inv", "context"}
CELL_RE = re.compile(r"^[A-Z]\d{5}[A-Z]{0,2}_\d{3}E$")


class RegistryError(ValueError):
    pass


def moe_cell(estimate_cell: str) -> str:
    """B19013_001E -> B19013_001M."""
    if not estimate_cell.endswith("E"):
        raise RegistryError(f"not an estimate cell: {estimate_cell}")
    return estimate_cell[:-1] + "M"


@dataclass(frozen=True)
class Variable:
    id: str
    domain: str
    role: str
    status: str
    kind: str
    description: str
    numerator_cells: tuple[str, ...]
    denominator_cells: tuple[str, ...] | None
    denominator_subtract_cells: tuple[str, ...]
    orientation: str
    expected_label_contains: tuple[str, ...]
    expected_label_regex: str | None = None
    expected_label_by_cell: dict[str, tuple[str, ...]] = field(default_factory=dict)
    denominator_label_contains: tuple[str, ...] = ()
    denominator_label_regex: str | None = None
    denominator_subtract_label_contains: tuple[str, ...] = ()
    spec_expected_label_contains: tuple[str, ...] = ()
    label_deviation: str | None = None
    derived_from: tuple[str, ...] = ()
    derived_op: str | None = None  # sum_cap1 | max (Phase 3b); None = legacy FOOD_SNAP_NET_POV residual
    notes: str = ""

    @property
    def all_cells(self) -> tuple[str, ...]:
        cells: list[str] = list(self.numerator_cells)
        cells += list(self.denominator_cells or ())
        cells += list(self.denominator_subtract_cells)
        seen: dict[str, None] = {}
        for c in cells:
            seen.setdefault(c, None)
        return tuple(seen)

    @property
    def tables(self) -> tuple[str, ...]:
        return tuple(sorted({c.split("_")[0] for c in self.all_cells}))


@dataclass(frozen=True)
class ConsistencyCheck:
    id: str
    description: str
    lhs: tuple[str, ...]
    rhs_plus: tuple[str, ...]
    rhs_minus: tuple[str, ...]
    tolerance_abs: float


@dataclass(frozen=True)
class Registry:
    version: int
    variables: tuple[Variable, ...]
    consistency_checks: tuple[ConsistencyCheck, ...]

    @property
    def by_id(self) -> dict[str, Variable]:
        return {v.id: v for v in self.variables}

    def ids(self, *, domain: str | None = None, role: str | None = None) -> list[str]:
        return [
            v.id
            for v in self.variables
            if (domain is None or v.domain == domain) and (role is None or v.role == role)
        ]

    def estimate_cells(self) -> list[str]:
        """Every E-variable that must be fetched (MOE twin is fetched for each)."""
        cells: set[str] = set()
        for v in self.variables:
            cells.update(v.all_cells)
        for chk in self.consistency_checks:
            cells.update(chk.lhs)
            cells.update(chk.rhs_plus)
            cells.update(chk.rhs_minus)
        return sorted(cells)


def _tup(x: Any) -> tuple[str, ...]:
    return tuple(x) if x else ()


def _build_variable(d: dict[str, Any]) -> Variable:
    den = d.get("denominator_cells")
    return Variable(
        id=d["id"],
        domain=d["domain"],
        role=d["role"],
        status=d["status"],
        kind=d["kind"],
        description=str(d.get("description", "")).strip(),
        numerator_cells=_tup(d.get("numerator_cells")),
        denominator_cells=tuple(den) if den else None,
        denominator_subtract_cells=_tup(d.get("denominator_subtract_cells")),
        orientation=d["orientation"],
        expected_label_contains=_tup(d.get("expected_label_contains")),
        expected_label_regex=d.get("expected_label_regex"),
        expected_label_by_cell={
            k: tuple(v) for k, v in (d.get("expected_label_by_cell") or {}).items()
        },
        denominator_label_contains=_tup(d.get("denominator_label_contains")),
        denominator_label_regex=d.get("denominator_label_regex"),
        denominator_subtract_label_contains=_tup(d.get("denominator_subtract_label_contains")),
        spec_expected_label_contains=_tup(d.get("spec_expected_label_contains")),
        label_deviation=(str(d["label_deviation"]).strip() if d.get("label_deviation") else None),
        derived_from=_tup(d.get("derived_from")),
        derived_op=d.get("derived_op"),
        notes=str(d.get("notes", "")).strip(),
    )


def validate(reg: Registry) -> None:
    ids = [v.id for v in reg.variables]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise RegistryError(f"duplicate registry IDs: {sorted(dup)}")
    by_id = reg.by_id
    for v in reg.variables:
        if v.domain not in DOMAINS:
            raise RegistryError(f"{v.id}: unknown domain {v.domain!r}")
        if v.role not in ROLES:
            raise RegistryError(f"{v.id}: unknown role {v.role!r}")
        if v.kind not in KINDS:
            raise RegistryError(f"{v.id}: unknown kind {v.kind!r}")
        if v.orientation not in ORIENTATIONS:
            raise RegistryError(f"{v.id}: unknown orientation {v.orientation!r}")
        if v.status not in {"C", "V", "O"}:
            raise RegistryError(f"{v.id}: unknown status {v.status!r}")
        for c in v.all_cells:
            if not CELL_RE.match(c):
                raise RegistryError(f"{v.id}: malformed cell code {c!r}")
        if v.kind == "derived":
            for dep in v.derived_from:
                if dep not in by_id:
                    raise RegistryError(f"{v.id}: derived_from unknown ID {dep!r}")
            if v.derived_op not in {None, "sum_cap1", "max"}:
                raise RegistryError(f"{v.id}: unknown derived_op {v.derived_op!r}")
        else:
            if not v.numerator_cells:
                raise RegistryError(f"{v.id}: no numerator cells")
            if v.kind in {"proportion", "ratio"} and v.id != "AUX_POP" and not v.denominator_cells:
                raise RegistryError(f"{v.id}: {v.kind} needs denominator cells")
        for c in v.expected_label_by_cell:
            if c not in v.numerator_cells:
                raise RegistryError(f"{v.id}: expected_label_by_cell cell {c} not a numerator")
        if len(set(v.numerator_cells)) != len(v.numerator_cells):
            raise RegistryError(f"{v.id}: repeated numerator cells")


def load_registry(path: str | Path | None = None) -> Registry:
    p = Path(path) if path else CONFIG_DIR / "variables.yaml"
    raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    variables = tuple(_build_variable(d) for d in raw["variables"])
    checks = tuple(
        ConsistencyCheck(
            id=c["id"],
            description=c["description"],
            lhs=_tup(c["lhs"]),
            rhs_plus=_tup(c.get("rhs_plus")),
            rhs_minus=_tup(c.get("rhs_minus")),
            tolerance_abs=float(c.get("tolerance_abs", 0)),
        )
        for c in raw.get("consistency_checks", [])
    )
    reg = Registry(version=int(raw["registry_version"]), variables=variables, consistency_checks=checks)
    validate(reg)
    return reg
