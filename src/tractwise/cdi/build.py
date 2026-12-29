"""CDI construction following the CMS SAS programs cdi_construction_s1.sas / _s2.sas (ACO REACH), step by step.

Steps: components at BG/tract/county/state -> BG margins of error (Census approximation, as in the SAS macros) -> BG suppression flags ->
shrinkage of BG values toward the tract (inter-BG variance within tract, S = MOE/1.645) -> imputation (tract, county, state; log of the shrunk
income-disparity ratio) -> standardize over unsuppressed BGs -> one-factor PCA (method=principal, correlation matrix) -> score -> national rank
(PROC RANK GROUPS=100: floor(rank*100/(n+1)) + 1).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd
import yaml

from tractwise.acs.metadata import load_variables
from tractwise.paths import CONFIG_DIR
from tractwise.shrinkage import tract_shrink


@dataclass(frozen=True)
class Component:
    id: str
    kind: str
    num: dict[str, str]
    den: dict[str, str]


@lru_cache(maxsize=1)
def _raw() -> dict:
    return yaml.safe_load((CONFIG_DIR / "cdi_inputs.yaml").read_text(encoding="utf-8"))


def components() -> list[Component]:
    return [Component(c["id"], c["kind"], dict(c["num"]), dict(c.get("den", {}))) for c in _raw()["components"]]


def suppression_cells() -> dict[str, str]:
    return dict(_raw()["suppression"])


def all_cells(include_suppression: bool = True) -> list[str]:
    out: list[str] = []
    for c in components():
        out += [*c.num, *c.den]
    if include_suppression:
        out += list(suppression_cells())
    return list(dict.fromkeys(out))


def assert_labels(year: int, strict: bool = True) -> pd.DataFrame:
    var = load_variables(year)
    rows = []
    cells = [(c.id, cell, needle) for c in components() for cell, needle in {**c.num, **c.den}.items()] + [("suppression", k, v) for k, v in suppression_cells().items()]
    for cid, cell, needle in cells:
        label = var.get(cell + "E", {}).get("label", "<missing>").replace("Estimate!!", "")
        rows.append({"component": cid, "cell": cell, "expected": needle, "label": label, "ok": needle.replace(":", "") in label.replace(":", "")})
    df = pd.DataFrame(rows)
    if strict and (~df["ok"]).any():
        raise RuntimeError("CDI label assertion failed:\n" + df[~df["ok"]].to_string(index=False))
    return df


def _sum(df: pd.DataFrame, cells, suffix: str) -> pd.Series:
    cols = [c + suffix for c in cells]
    return df[cols].sum(axis=1, min_count=1)  # SAS sum(): ignores missing arguments


def component_values(df: pd.DataFrame) -> pd.DataFrame:
    """Component values at any geography (SAS calcvars). Proportions are fractions; income disparity is 100*ratio."""
    out = pd.DataFrame(index=df.index)
    for c in components():
        if any(k + "E" not in df.columns for k in [*c.num, *c.den]):
            out[c.id] = np.nan  # cells not loaded (partial frames are used for replicate-based SEs)
        elif c.kind == "median":
            out[c.id] = df[next(iter(c.num)) + "E"]
        elif c.kind == "prop":
            n, d = _sum(df, c.num, "E"), _sum(df, c.den, "E")
            out[c.id] = (n / d.where(d != 0)).where(d != 0, 0.0).where(d.notna())
        else:  # ratio100
            n, d = _sum(df, c.num, "E"), _sum(df, c.den, "E")
            out[c.id] = (100 * n / d).where((n != 0) & (d != 0))
    return out


def component_moe(df: pd.DataFrame) -> pd.DataFrame:
    """BG margins of error as in the SAS %moe1/%moe2/%moe3 macros (moe2 with one numerator cell and moe3 collapse to the same formula)."""
    out = pd.DataFrame(index=df.index)
    for c in components():
        if c.kind == "median":
            out[c.id] = df[next(iter(c.num)) + "M"]
            continue
        n, d = _sum(df, c.num, "E"), _sum(df, c.den, "E")
        n_moe = np.sqrt(sum(df[k + "M"] ** 2 for k in c.num))  # NaN if any MOE missing (SAS sum() would skip; Census MOE missing is rare for counts)
        d_moe = np.sqrt(sum(df[k + "M"] ** 2 for k in c.den))
        p = n / d.where(d != 0)
        x_sub, x_add = n_moe**2 - p**2 * d_moe**2, n_moe**2 + p**2 * d_moe**2
        moe = np.sqrt(x_sub.where(x_sub > 0, x_add)) / d.where(d != 0)
        if c.kind == "ratio100":
            moe = moe * 100
            moe = moe.where((n != 0) & (d != 0))
        out[c.id] = moe
    return out


def suppression_flag(bg: pd.DataFrame) -> pd.Series:
    pop1, hu, pop2, gqpop = (bg[k + "E"] for k in ("B01001_001", "B25032_001", "B09019_001", "B09019_026"))
    gq_share = (gqpop / pop2).where(pop2 > 0)
    ph = (pop1 < 100) | (hu < 30)
    gq = ((gqpop != 0) | (pop2 != 0)) & (gq_share >= 0.3333)
    if pop2.notna().sum() == 0 and "B25008_001E" in bg:
        # B09019 is not published at block-group level from ACS 2023; CMS code cannot be run as written. Same 1/3 threshold on the
        # group-quarters share of population, with GQ population = B01003 - B25008 (population not in occupied housing units).
        tot = bg["B01003_001E"]
        gq = (((tot - bg["B25008_001E"]) / tot.where(tot > 0)) >= 0.3333).fillna(False)
    return pd.Series(np.select([ph & gq, gq, ph], ["GQ-PH", "GQ", "PH"], ""), index=bg.index)


def impute(shrunk: pd.DataFrame, tract: pd.DataFrame, county: pd.DataFrame, state: pd.DataFrame, bg_index: pd.Index) -> pd.DataFrame:
    out = pd.DataFrame(index=shrunk.index)
    geo = {"t": bg_index.str[:11], "c": bg_index.str[:5], "s": bg_index.str[:2]}
    for c in shrunk.columns:
        levels = [shrunk[c], pd.Series(tract[c].reindex(geo["t"]).to_numpy(), index=shrunk.index),
                  pd.Series(county[c].reindex(geo["c"]).to_numpy(), index=shrunk.index), pd.Series(state[c].reindex(geo["s"]).to_numpy(), index=shrunk.index)]
        if c == "Inc_dis_upd":
            valid = [lv.where((lv.notna()) & (lv != 0)) for lv in levels]
            v = valid[0]
            for lv in valid[1:]:
                v = v.fillna(lv)
            out[c] = np.log(v)
        else:
            v = levels[0]
            for lv in levels[1:]:
                v = v.fillna(lv)
            out[c] = v
    return out


def pca_one_factor(z: pd.DataFrame) -> pd.Series:
    """PROC FACTOR method=principal NFACTORS=1 on the correlation matrix of complete cases; returns the (unscaled) scoring direction,
    signed so that the poverty component loads positively (SAS leaves the sign arbitrary; ranks only depend on direction and sign)."""
    zc = z.dropna()
    corr = np.corrcoef(zc.to_numpy(), rowvar=False)
    w, v = np.linalg.eigh(corr)
    vec = v[:, -1]
    coef = pd.Series(vec / np.sqrt(w[-1]), index=z.columns)  # standardized scoring coefficients = loading / eigenvalue
    if coef["Fam_bel_pov"] < 0:
        coef = -coef
    return coef


def sas_groups100(score: pd.Series) -> pd.Series:
    """PROC RANK GROUPS=100 then +1: floor(rank * 100 / (n + 1)) + 1, mean ranks for ties."""
    n = score.notna().sum()
    return np.floor(score.rank(method="average") * 100 / (n + 1)) + 1


def construct(bg: pd.DataFrame, tract: pd.DataFrame, county: pd.DataFrame, state: pd.DataFrame, *, do_shrink: bool = True) -> pd.DataFrame:
    """Full CDI from raw cell frames (E and M columns, sentinels already NaN). Returns score, rank, flags, standardized components."""
    vals, moe = component_values(bg), component_moe(bg)
    tv, cv, sv = component_values(tract), component_values(county), component_values(state)
    flag = suppression_flag(bg)
    tract_of = pd.Series(bg.index.str[:11], index=bg.index)
    shrunk, w = tract_shrink(vals, moe, tv, tract_of, apply=do_shrink)
    imp = impute(shrunk, tv, cv, sv, bg.index)
    ns = flag == ""
    z = (imp[ns] - imp[ns].mean()) / imp[ns].std(ddof=1)
    coef = pca_one_factor(z)
    raw = (z * coef).sum(axis=1, min_count=len(coef))
    out = pd.DataFrame({"flag": flag, "score": raw.reindex(bg.index)})
    out["rank"] = sas_groups100(out["score"])
    out.attrs["coef"] = coef.to_dict()
    out.attrs["shrink_weight_mean"] = w.mean().to_dict()
    return out


def load_official(path=None) -> pd.DataFrame:
    from tractwise.paths import RAW_DIR

    p = path or RAW_DIR / "benchmarks" / "cdi" / "repo" / "CDI_NATRANK.csv"
    d = pd.read_csv(p, dtype=str)
    d["FIPS_BG"] = d["FIPS_BG"].str.zfill(12)
    d = d.set_index("FIPS_BG")
    return pd.DataFrame({"code": d["CDI_NATRANK"].where(~d["CDI_NATRANK"].str.fullmatch(r"\d+"), ""), "rank": pd.to_numeric(d["CDI_NATRANK"], errors="coerce")})
