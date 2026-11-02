import json

import pytest

from tractwise import paths
from tractwise.acs.metadata import run_label_assertion
from tractwise.registry import RegistryError, load_registry, moe_cell


def test_registry_loads_and_validates():
    reg = load_registry()
    assert len(reg.variables) >= 30
    ids = [v.id for v in reg.variables]
    assert len(ids) == len(set(ids))
    assert all(c.endswith("E") for c in reg.estimate_cells())


def test_resolved_cells_encode_label_findings():
    by = load_registry().by_id
    # B08303: 45-59 is _011 and 60+ is _012 + _013 (the earlier design's _013/_014/_015 was wrong)
    assert by["TRN_LONG45"].numerator_cells == ("B08303_011E",)
    assert by["TRN_LONG60"].numerator_cells == ("B08303_012E", "B08303_013E")
    # SNAP by poverty is B22003, not B22010
    assert all(c.startswith("B22003") for v in ("FOOD_SNAP", "FOOD_SNAP_POVSHARE", "FOOD_SNAP_GAP") for c in by[v].all_cells)
    # Owner-confirmed elderly-alone correction
    assert by["SUP_ELDALONE"].numerator_cells == ("B11010_005E", "B11010_012E")
    assert len(by["SUP_LEP"].numerator_cells) == 36
    assert len(by["INC_UNINS"].numerator_cells) == 18


def test_moe_cell():
    assert moe_cell("B19013_001E") == "B19013_001M"
    with pytest.raises(RegistryError):
        moe_cell("B19013_001M")


def test_validate_rejects_malformed_cell(tmp_path):
    p = tmp_path / "v.yaml"
    p.write_text(
        "registry_version: 1\nvariables:\n"
        "  - {id: X, domain: housing, role: core, status: C, kind: proportion, description: d,"
        " numerator_cells: [B1_1E], denominator_cells: [B25047_001E], orientation: '+',"
        " expected_label_contains: []}\n"
    )
    with pytest.raises(RegistryError):
        load_registry(p)


def _fake_variables(labels: dict[str, str]):
    out = {}
    for cell, lab in labels.items():
        out[cell] = {"label": lab, "attributes": f"{cell}A,{cell[:-1]}M,{cell[:-1]}MA"}
    return out


def test_label_assertion_fails_on_wrong_cell_and_stale_label(tmp_path):
    """The earlier B08303_013E for '45 to 59 minutes' must be rejected by label (spec 5.3)."""
    reg = load_registry()
    labels = {c: "Estimate!!Total:" for c in reg.estimate_cells()}
    labels["B08303_011E"] = "Estimate!!Total:!!45 to 59 minutes"
    labels["B08303_013E"] = "Estimate!!Total:!!90 or more minutes"
    df = run_label_assertion(reg, 2024, _fake_variables(labels))
    row = df[(df.variable_id == "TRN_LONG45") & (df.cell == "B08303_011E")].iloc[0]
    assert row["passed"]
    # point the check at the wrong cell by swapping labels: 011 now says 90+
    labels["B08303_011E"] = "Estimate!!Total:!!90 or more minutes"
    df = run_label_assertion(reg, 2024, _fake_variables(labels))
    row = df[(df.variable_id == "TRN_LONG45") & (df.cell == "B08303_011E")].iloc[0]
    assert not row["passed"] and "45 to 59 minutes" in row["failure"]


def test_label_assertion_fails_when_cell_or_moe_missing():
    reg = load_registry()
    labels = {c: "Estimate!!Total:" for c in reg.estimate_cells() if c != "B25047_003E"}
    vars_ = _fake_variables(labels)
    vars_["B25051_003E"]["attributes"] = ""  # no MOE twin
    df = run_label_assertion(reg, 2024, vars_)
    missing = df[df.cell == "B25047_003E"].iloc[0]
    assert not missing["passed"] and "not published" in missing["failure"]
    no_moe = df[(df.cell == "B25051_003E") & (df.role == "numerator")].iloc[0]
    assert not no_moe["passed"]


@pytest.mark.skipif(not (paths.RAW_DIR / "meta" / "variables_2024.json").is_file(), reason="needs cached 2024 metadata")
def test_registry_passes_against_cached_2024_labels():
    reg = load_registry()
    variables = json.loads((paths.RAW_DIR / "meta" / "variables_2024.json").read_text())["variables"]
    df = run_label_assertion(reg, 2024, variables)
    assert df["passed"].all(), df[~df["passed"]][["variable_id", "cell", "failure"]].to_string()


def test_zv_alt_excludes_pooled_cell_and_variant_includes_it():
    reg = load_registry()
    assert "B08141_027E" not in reg.by_id["TRN_ZV_ALT"].numerator_cells
    assert "B08141_027E" in reg.by_id["TRN_ZV_ALT_POOLED"].numerator_cells
    assert set(reg.by_id["TRN_ZV_ALT"].numerator_cells) < set(reg.by_id["TRN_ZV_ALT_POOLED"].numerator_cells)


def test_veh_per_worker_upper_bound_adds_only_the_ambiguous_cell():
    reg = load_registry()
    lo = reg.by_id["TRN_VEH_PER_WORKER"]
    ub = reg.by_id["TRN_VEH_PER_WORKER_UB"]
    assert set(ub.numerator_cells) - set(lo.numerator_cells) == {"B08203_029E"}
    assert set(lo.numerator_cells) < set(ub.numerator_cells)
    assert ub.denominator_cells == lo.denominator_cells
    assert ub.denominator_subtract_cells == lo.denominator_subtract_cells
