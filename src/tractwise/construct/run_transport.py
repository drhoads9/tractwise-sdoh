"""Run the transportation stratification grid (spec 7.1 factors 3 and 6) and write tables."""

from __future__ import annotations

import pandas as pd

from tractwise.construct import transport as T
from tractwise.construct.data import Dataset, load_dataset
from tractwise.construct.methods import construct
from tractwise.construct.run_domains import OUT_DIR, TABLES_DIR
from tractwise.registry import Registry

DEFS = {
    "S1_ruca_1-3": ("S1", 3),
    "S1_ruca_1-2": ("S1", 2),
    "S1_ruca_1-4": ("S1", 4),
    "S1_ruca_1-6": ("S1", 6),
    "S1_ruca_3way_3_6": ("S1", (3, 6)),
    "S2_transit_3pct": ("S2", 0.03),
    "S2_transit_5pct": ("S2", 0.05),
    "S2_transit_10pct": ("S2", 0.10),
    "S3_zvalt_median": ("S3", None),  # threshold set at the national median of defined tracts
}
S4_CAPS = (0.05, 0.10, 0.20)


def run_transport(registry: Registry, year: int, ds: Dataset | None = None) -> dict[str, pd.DataFrame]:
    ds = ds or load_dataset(registry, year)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    ref = {m: construct(ds.oriented(T.UNSTRATIFIED_REF), m)[0] for m in T.METHODS}
    rows, srows, trows, skipped, coh, lrows = [], [], [], [], [], []
    for name, (kind, param) in DEFS.items():
        if kind == "S3":
            param = float(ds.values["TRN_ZV_ALT"].median())
        labels = T.strata(ds, kind, param)
        counts = labels.value_counts(dropna=False).to_dict()
        srows.append({"definition": name, **{f"n_{k}": v for k, v in counts.items()}})
        st = T.stratum_structure(ds, labels, name)
        coh.append(T.stratum_coherence(ds, labels, name))
        if len(st.table):
            t = st.table.copy()
            t.columns = [f"{a}:{b}" for a, b in t.columns]
            lrows.append(t.assign(definition=name))
        for k, v in st.tucker.items():
            trows.append({"definition": name, "pair": k, "tucker": v})
        is3 = isinstance(param, tuple)
        for vs_name, vsets in T.VARSETS.items():
            vs = dict(vsets)
            if is3:  # small-town stratum uses the car-dependent set
                vs["small_town"] = vsets["dependent"]
            if kind == "S3":
                n_unclass = int(labels.isna().sum())
                skipped.append({"definition": name, "reason": f"{n_unclass:,} tracts have no TRN_ZV_ALT (undefined or tiny denominators); "
                                "run descriptively only (OQ-S3: owner does not prefer S3)"})
            for handling in ("a", "b", "c"):
                for method in T.METHODS:
                    s, info = T.stratified_score(ds, labels, vs, handling, method)
                    if info["skipped"]:
                        skipped.append({"definition": name, "reason": f"{vs_name}/{handling}/{method}: {info['skipped']}"})
                        continue
                    c = T.compare(s, ref[method], ds.meta)
                    rows.append({"definition": name, "varset": vs_name, "handling": handling, "method": method,
                                 "skipped": ";".join(info["skipped"]), **c})
    for cap in S4_CAPS:
        for method in T.METHODS:
            s = T.continuous_score(ds, method, cap)
            rows.append({"definition": f"S4_cap_{int(cap * 100)}pct", "varset": "continuous", "handling": "-",
                         "method": method, "skipped": "", **T.compare(s, ref[method], ds.meta)})
    out = {
        "transport_vs_unstratified": pd.DataFrame(rows),
        "transport_strata_counts": pd.DataFrame(srows),
        "transport_tucker": pd.DataFrame(trows),
        "transport_skipped": pd.DataFrame(skipped).drop_duplicates(),
        "transport_stratum_coherence": pd.concat(coh, ignore_index=True),
        "transport_stratum_loadings": pd.concat(lrows),
    }
    # agreement of stratum definitions with one another (share classified identically)
    labs = {n: T.strata(ds, k, (float(ds.values["TRN_ZV_ALT"].median()) if k == "S3" else p)) for n, (k, p) in DEFS.items()}
    names = [n for n in labs if "3way" not in n]
    agree = pd.DataFrame(index=names, columns=names, dtype=float)
    for a in names:
        for b in names:
            ok = labs[a].notna() & labs[b].notna()
            agree.loc[a, b] = float((labs[a][ok] == labs[b][ok]).mean())
    out["transport_strata_agreement"] = agree
    for k, v in out.items():
        v.to_csv(TABLES_DIR / f"{k}.csv", index=k.endswith(("agreement", "loadings")))
    return out
