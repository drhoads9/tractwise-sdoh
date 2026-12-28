"""Transportation stratification experiments (spec 2.1.1 options S1-S4; stratum handling (a)(b)(c)).

Stratum membership never uses outcome data. Handling:
  (a) national standardization, stratum-specific variable set and weights (weights fitted within the stratum and
      normalized to sum to 1, so the score is a weighted mean of national z-scores);
  (b) standardize within stratum, fit within stratum, then re-standardize the stratum score (mean 0, sd 1);
  (c) percentile of the stratum score within stratum.
(b) and (c) remove between-stratum differences in level by construction; (a) does not.
Scores from separate stratum solutions are not guaranteed to be on a common metric (spec 2.1.1).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score

from tractwise.construct import factor as fa
from tractwise.construct.data import Dataset
from tractwise.construct.domain import quintile

# Variable sets by stratum (spec 2.1.1). TRN_TRANSIT is not scored: its orientation is conceptually ambiguous
# (transit use signals reliance and access at once); it defines strata (S2, S4) instead.
VARSETS = {
    "core": {"viable": ["TRN_LONG45", "TRN_LONG60"], "dependent": ["TRN_NOVEH"]},
    "core+candidates": {
        "viable": ["TRN_LONG45", "TRN_LONG60", "TRN_MEANTT", "TRN_NOVEH"],
        "dependent": ["TRN_NOVEH", "TRN_VEH_PER_WORKER", "TRN_LONG60"],
    },
}
UNSTRATIFIED_REF = ["TRN_LONG45", "TRN_LONG60", "TRN_NOVEH"]
SHARED_CANDIDATES = ["TRN_LONG45", "TRN_LONG60", "TRN_NOVEH", "TRN_MEANTT", "TRN_VEH_PER_WORKER"]
METHODS = ("equal_weight_z", "pca", "efa")


def strata(ds: Dataset, kind: str, param) -> pd.Series:
    """Stratum label per tract: 'viable' (urban / transit-viable) or 'dependent' (rural / car-dependent);
    NaN where the definition cannot classify the tract. `small_town` gives a third stratum for S1."""
    if kind == "S1":  # RUCA primary code; param = highest urban code (default 3), or ('3way', a, b)
        code = ds.meta["ruca_primary"]
        if isinstance(param, tuple):  # three strata: urban 1..a, small town a+1..b, rural b+1..10
            a, b = param
            lab = pd.Series(np.where(code <= a, "viable", np.where(code <= b, "small_town", "dependent")), index=code.index)
        else:
            lab = pd.Series(np.where(code <= param, "viable", "dependent"), index=code.index)
        return lab.where(code.notna())
    if kind == "S2":  # transit share of workers >= param
        t = ds.values["TRN_TRANSIT"]
        return pd.Series(np.where(t >= param, "viable", "dependent"), index=t.index).where(t.notna())
    if kind == "S3":  # zero-vehicle alternative-means share, pooled-or-not, threshold param
        t = ds.values["TRN_ZV_ALT"]
        return pd.Series(np.where(t >= param, "viable", "dependent"), index=t.index).where(t.notna())
    raise ValueError(kind)


def _weights(z: np.ndarray, method: str) -> np.ndarray | None:
    p = z.shape[1]
    if p == 1:
        return np.ones(1)
    if method == "equal_weight_z":
        return np.full(p, 1.0 / p)
    r = fa.corr(z)
    if method == "pca":
        return fa.pca_first(r).weights
    if method == "efa":
        if p < 3:
            return None  # skipped and logged (spec 7.2)
        return np.linalg.solve(r, fa.efa_ml(r, 1).loadings[:, 0])
    raise ValueError(method)


def stratified_score(ds: Dataset, labels: pd.Series, varsets: dict[str, list[str]], handling: str, method: str,
                     ) -> tuple[pd.Series, dict]:
    """Transportation score for every tract with a stratum and a complete variable set in that stratum."""
    score = pd.Series(np.nan, index=labels.index)
    info: dict = {"skipped": []}
    all_vars = sorted({v for vs in varsets.values() for v in vs})
    nat = ds.oriented(all_vars)
    nat_mean, nat_sd = nat.mean(), nat.std(ddof=1)
    for g, vs in varsets.items():
        rows = (labels == g) & nat[vs].notna().all(axis=1)
        x = nat.loc[rows, vs]
        if len(x) < 50:
            info["skipped"].append(f"{g}: only {len(x)} tracts")
            continue
        within = (x - x.mean()) / x.std(ddof=1)
        w = _weights(within.to_numpy(), method)
        if w is None:
            info["skipped"].append(f"{g}: {method} skipped (k={len(vs)}<3)")
            continue
        w = w / w.sum() if handling == "a" else w
        if handling == "a":
            z = (x - nat_mean[vs]) / nat_sd[vs]
            s = z.to_numpy() @ w
        else:
            s = within.to_numpy() @ w
            s = (s - s.mean()) / s.std(ddof=1)
            if handling == "c":
                s = pd.Series(s).rank(pct=True).to_numpy()
        score[rows] = s
        info[f"n_{g}"] = int(rows.sum())
    return score, info


def continuous_score(ds: Dataset, method: str, cap: float, parts=("TRN_LONG45", "TRN_LONG60")) -> pd.Series:
    """S4: car-free burden = TRN_NOVEH * (1 - viability), viability = min(1, TRN_TRANSIT / cap), combined with the
    long-commute variables by `method` on national z-scores."""
    via = (ds.values["TRN_TRANSIT"] / cap).clip(upper=1.0)
    burden = ds.values["TRN_NOVEH"] * (1.0 - via)
    df = pd.concat([ds.values[list(parts)], burden.rename("TRN_CARFREE_BURDEN")], axis=1)
    from tractwise.construct.methods import construct

    return construct(df, method)[0]


def compare(a: pd.Series, b: pd.Series, meta: pd.DataFrame) -> dict:
    """Rank-order and quintile agreement of two scores on tracts where both exist."""
    ok = a.notna() & b.notna()
    qa, qb = quintile(a[ok]), quintile(b[ok])
    chg = qa != qb
    out = {
        "n": int(ok.sum()),
        "spearman": float(a[ok].corr(b[ok], method="spearman")),
        "pearson": float(a[ok].corr(b[ok])),
        "weighted_kappa": float(cohen_kappa_score(qa, qb, weights="linear")),
        "share_changed_quintile": float(chg.mean()),
        "share_changed_by_2plus": float(((qa - qb).abs() >= 2).mean()),
    }
    m = meta.loc[ok.index[ok]]
    out["changed_share_urban"] = float(chg[m["urban"] == True].mean())  # noqa: E712
    out["changed_share_rural"] = float(chg[m["urban"] == False].mean())  # noqa: E712
    return out


@dataclass
class StrataStats:
    name: str
    counts: dict
    tucker: dict
    table: pd.DataFrame


def stratum_structure(ds: Dataset, labels: pd.Series, name: str) -> StrataStats:
    """Fit PCA and one-factor ML on the shared candidate variables within each stratum; Tucker congruence between
    strata (structural stability across strata, spec 7.3 (i))."""
    cols = SHARED_CANDIDATES
    oriented = ds.oriented(cols)
    loads: dict[str, pd.DataFrame] = {}
    counts = {}
    for g in sorted(labels.dropna().unique()):
        x = oriented[(labels == g)].dropna()
        counts[g] = int(len(x))
        if len(x) < 200:
            continue
        r = fa.corr(((x - x.mean()) / x.std(ddof=1)).to_numpy())
        pc = fa.pca_first(r)
        ml = fa.efa_ml(r, 1)
        loads[g] = pd.DataFrame({"pca": pc.loadings, "efa_ml": ml.loadings[:, 0]}, index=cols)
    tuck = {}
    gs = list(loads)
    for i in range(len(gs)):
        for j in range(i + 1, len(gs)):
            for m in ("pca", "efa_ml"):
                tuck[f"{gs[i]}~{gs[j]}:{m}"] = fa.tucker_congruence(loads[gs[i]][m].to_numpy(), loads[gs[j]][m].to_numpy())
    table = pd.concat(loads, axis=1) if loads else pd.DataFrame()
    return StrataStats(name, counts, tuck, table)


def stratum_coherence(ds: Dataset, labels: pd.Series, name: str) -> pd.DataFrame:
    """Coherence of each stratum's own variable set (VARSETS['core+candidates']) and the relation of the
    variables to poverty / income within the stratum (is TRN_NOVEH a deprivation marker in this stratum?)."""
    rows = []
    pov, inc = ds.values["INC_POV"], ds.values["INC_MEDHHI_INV"]
    for g in sorted(labels.dropna().unique()):
        in_g = labels == g
        vs = VARSETS["core+candidates"].get(g, VARSETS["core+candidates"]["dependent"])
        x = ds.oriented(vs)[in_g].dropna()
        row = {"definition": name, "stratum": g, "n_tracts": int(in_g.sum()), "n_complete": int(len(x)),
               "variables": ",".join(vs)}
        if len(x) > 200 and len(vs) >= 2:
            z = ((x - x.mean()) / x.std(ddof=1)).to_numpy()
            r = fa.corr(z)
            row["pc1_share"] = float(fa.pca_first(r).explained[0])
            if len(vs) >= 3:
                row["kmo"] = fa.kmo(r)[0]
                ml = fa.efa_ml(r, 1)
                row["efa_loadings"] = ";".join(f"{v}={l:.2f}" for v, l in zip(vs, ml.loadings[:, 0]))
                row["efa_min_loading"] = float(ml.loadings[:, 0].min())
        for v in ("TRN_NOVEH", "TRN_LONG45", "TRN_LONG60", "TRN_MEANTT", "TRN_TRANSIT"):
            vv = ds.values[v][in_g]
            ok = vv.notna() & pov[in_g].notna()
            row[f"mean_{v}"] = float(vv.mean())
            row[f"spearman_{v}_vs_INC_POV"] = float(vv[ok].corr(pov[in_g][ok], method="spearman"))
            row[f"spearman_{v}_vs_lowincome"] = float(vv[ok].corr(-inc[in_g][ok], method="spearman"))
        rows.append(row)
    return pd.DataFrame(rows)
