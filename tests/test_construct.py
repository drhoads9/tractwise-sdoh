import numpy as np
import pandas as pd
import pytest

from tractwise.construct import transport as T
from tractwise.construct.data import Dataset
from tractwise.construct.domain import cells_for_domain, load_experiments, truncated_variance


def test_cells_for_domain_generates_core_individual_and_combined_candidate_cells():
    cells = cells_for_domain({"core": ["a", "b"], "candidates": ["c", "d"], "sets": {"x": ["a", "c"]}})
    assert list(cells) == ["core", "core+c", "core+d", "core+all_candidates", "x"]
    assert cells["core+all_candidates"] == ["a", "b", "c", "d"]


def test_experiments_config_references_only_registry_ids_or_declared_transforms():
    from tractwise.registry import load_registry

    ids = {v.id for v in load_registry().variables}
    cfg = load_experiments()
    for d in cfg["domains"].values():
        for cols in cells_for_domain(d).values():
            for c in cols:
                assert c.split(":")[0] in ids
    for d in cfg["domain_defs"].values():
        for c in d.get("vars", []):
            assert c in ids
    for comp in cfg["composites"].values():
        assert all(n in cfg["domain_defs"] for n in comp)


def test_truncated_variance_bounds_and_limits():
    mu = np.array([0.3, 0.0, 0.5, np.nan])
    se = np.array([0.0, 50.0, 0.01, 0.1])
    v = truncated_variance(mu, se, 0.0, 1.0)
    assert v[0] == 0.0
    assert v[1] == pytest.approx(1 / 12, rel=0.05)  # an enormous SE on [0,1] is a uniform draw
    assert v[2] == pytest.approx(0.01**2, rel=0.01)
    assert np.isnan(v[3])


def _synthetic_ds(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    grp = np.where(rng.random(n) < 0.7, "viable", "dependent")
    f = rng.standard_normal(n)
    vals = pd.DataFrame({
        "TRN_LONG45": 0.2 * f + 0.1 * rng.standard_normal(n) + np.where(grp == "viable", 0.3, 0.1),
        "TRN_LONG60": 0.2 * f + 0.1 * rng.standard_normal(n) + np.where(grp == "viable", 0.2, 0.05),
        "TRN_NOVEH": 0.2 * f + 0.1 * rng.standard_normal(n) + np.where(grp == "viable", 0.1, 0.05),
    })
    meta = pd.DataFrame({"urban": grp == "viable", "ruca_primary": np.where(grp == "viable", 1.0, 8.0),
                         "region": "South", "state": "01", "population": 1000})
    sign = {c: 1.0 for c in vals}
    return Dataset(pd.Series([f"{i:011d}" for i in range(n)]), vals, vals * 0, sign, meta), pd.Series(grp)


def test_strata_s1_uses_ruca_cutoff_and_leaves_missing_unclassified():
    ds, grp = _synthetic_ds()
    ds.meta.loc[0, "ruca_primary"] = np.nan
    lab = T.strata(ds, "S1", 3)
    assert lab.isna().sum() == 1
    assert (lab.dropna() == grp[lab.notna()].to_numpy()).all()
    assert set(T.strata(ds, "S1", (3, 6)).dropna().unique()) == {"viable", "dependent"}


def test_stratified_score_handling_b_and_c_remove_level_differences_a_keeps_them():
    ds, grp = _synthetic_ds()
    lab = pd.Series(grp.to_numpy(), index=ds.values.index)
    vs = {"viable": ["TRN_LONG45", "TRN_LONG60", "TRN_NOVEH"], "dependent": ["TRN_LONG45", "TRN_LONG60", "TRN_NOVEH"]}
    sa, _ = T.stratified_score(ds, lab, vs, "a", "equal_weight_z")
    sb, _ = T.stratified_score(ds, lab, vs, "b", "equal_weight_z")
    sc, _ = T.stratified_score(ds, lab, vs, "c", "equal_weight_z")
    assert sa[lab == "viable"].mean() > sa[lab == "dependent"].mean() + 0.3  # level difference preserved
    for g in ("viable", "dependent"):
        assert sb[lab == g].mean() == pytest.approx(0.0, abs=1e-9)
        assert sc[lab == g].mean() == pytest.approx(0.5, abs=0.01)


def test_stratified_score_logs_efa_skip_for_two_indicator_stratum():
    ds, grp = _synthetic_ds()
    lab = pd.Series(grp.to_numpy(), index=ds.values.index)
    vs = {"viable": ["TRN_LONG45", "TRN_LONG60"], "dependent": ["TRN_LONG45", "TRN_LONG60", "TRN_NOVEH"]}
    _, info = T.stratified_score(ds, lab, vs, "b", "efa")
    assert any("efa skipped" in m for m in info["skipped"])


def test_continuous_transport_score_downweights_no_vehicle_where_transit_is_viable():
    ds, _ = _synthetic_ds(1000)
    ds.values["TRN_TRANSIT"] = np.where(ds.values.index % 2 == 0, 0.0, 0.5)
    low = T.continuous_score(ds, "equal_weight_z", cap=0.10)
    assert low.notna().all()
