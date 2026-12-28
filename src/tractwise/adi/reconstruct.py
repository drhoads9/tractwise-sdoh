"""Reconstruction of the Neighborhood Atlas block-group ADI from public ACS data (Paper A, phase A0 pilot / A1 gate).

Everything here is a pure function of the raw fetched frames. The Atlas method is only partly documented, so each undocumented choice is an
explicit, named option (`Variant`); the A0 report compares them. Nothing here imports from `construct/`.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

from tractwise import paths
from tractwise.adi.inputs import compute_inputs, coefficients
from tractwise.adi.official import find_adi_file
from tractwise.shrinkage import tract_shrink

MEDIANS = {"MEDFI": "B19113_001", "MEDHH": "B19013_001", "MEDHV": "B25077_001", "MEDRNT": "B25064_001", "MEDMORT": "B25088_002"}
SENTINEL = -1e8  # Census annotation sentinels are around -666,666,666 / -222,222,222 etc.


@dataclass(frozen=True)
class Variant:
    name: str
    income: str = "family"  # family (B19113, Singh's definition) | household (B19013)
    shrink: str = "none"  # none | tract (CMS CDI-style per-tract shrinkage) | abs | log (global empirical-Bayes toward the tract value)
    shrink_vars: tuple[str, ...] = ("MEDINC", "MEDHV", "MEDRNT", "MEDMORT")
    income_scale: float = 1.0  # multiplier on the income coefficient (1 = Singh); a diagnostic knob, NOT a documented Atlas choice
    drop: tuple[str, ...] = ("NOPHONE",)  # v4.0.1 uses internet (assumed), so the phone input is dropped
    impute: bool = True  # missing BG medians -> tract median -> county median
    note: str = ""


@dataclass
class Frames:
    bg: pd.DataFrame
    tract: pd.DataFrame
    county: pd.DataFrame


def load_frames(year: int) -> Frames:
    d = paths.INTERIM_DIR / "adi"
    out = []
    for f in (f"bg_acs{year}_raw", f"tract_medians_acs{year}_raw", f"county_medians_acs{year}_raw"):
        df = pd.read_parquet(d / f"{f}.parquet")
        df = df.where(df >= SENTINEL)  # sentinels -> NaN (raw is kept on disk; cleaning is a pure function of raw)
        out.append(df)
    return Frames(*out)


def _median_series(fr: Frames, cell: str, variant: Variant, key: str) -> tuple[pd.Series, pd.Series]:
    """(value after optional shrinkage and imputation, source label)."""
    bg = fr.bg
    t = pd.Series(bg.index.str[:11].map(fr.tract[cell + "E"]), index=bg.index)
    c = pd.Series(bg.index.str[:5].map(fr.county[cell + "E"]), index=bg.index)
    tt = t.fillna(c)
    v = bg[cell + "E"]
    if variant.shrink == "tract" and key in variant.shrink_vars:
        sh, _ = tract_shrink(pd.DataFrame({"x": v}), pd.DataFrame({"x": bg[cell + "M"].where(bg[cell + "M"] > 0)}),
                             pd.DataFrame({"x": fr.tract[cell + "E"]}), pd.Series(bg.index.str[:11], index=bg.index))
        v = sh["x"]
    elif variant.shrink != "none" and key in variant.shrink_vars:
        se = bg[cell + "M"].where(bg[cell + "M"] > 0) / 1.645
        if variant.shrink == "log":
            lv, lt, lse = np.log(v), np.log(tt), se / v
            d = lv - lt
            ok = d.notna() & lse.notna()
            tau2 = max(d[ok].var() - (lse[ok] ** 2).mean(), 1e-9)
            w = tau2 / (tau2 + lse**2)
            v = np.exp(w * lv + (1 - w) * lt).where(lse.notna(), v)
        else:
            d = v - tt
            ok = d.notna() & se.notna()
            tau2 = max(d[ok].var() - (se[ok] ** 2).mean(), 1e-9)
            w = tau2 / (tau2 + se**2)
            v = (w * v + (1 - w) * tt).where(se.notna(), v)
    src = pd.Series(np.where(bg[cell + "E"].notna(), "bg", np.where(t.notna(), "tract", np.where(c.notna(), "county", "none"))), index=bg.index)
    if variant.impute:
        v = v.fillna(tt)
    return v, src


def build_inputs(fr: Frames, variant: Variant) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (the 17 inputs with the variant's median choices, imputation-source table)."""
    work = fr.bg.copy()
    srcs = {}
    inc_cell = MEDIANS["MEDFI"] if variant.income == "family" else MEDIANS["MEDHH"]
    for key, cell in (("MEDINC", inc_cell), ("MEDHV", MEDIANS["MEDHV"]), ("MEDRNT", MEDIANS["MEDRNT"]), ("MEDMORT", MEDIANS["MEDMORT"])):
        v, s = _median_series(fr, cell, variant, key)
        srcs[key] = s
        target = {"MEDINC": MEDIANS["MEDFI"], "MEDHV": cell, "MEDRNT": cell, "MEDMORT": cell}[key]
        work[target + "E"] = v
    x = compute_inputs(work)
    return x, pd.DataFrame(srcs)


def suppression(bg: pd.DataFrame, gq_rule: str = "pop") -> pd.Series:
    """Atlas suppression codes from the public rules.

    PH: population < 100 and/or < 30 housing units (matches the official file exactly in A0).
    GQ: "> 33.3% of housing units are group quarters". B26001 is not published for block groups; the closest ACS construction is
    group-quarters population = B01003 - B25008, divided by total population (gq_rule='pop') or housing units (gq_rule='hu').
    Neither reproduces the official GQ flags exactly (see the A0 report): the Atlas GQ source is unverified.
    """
    pop, hu = bg["B01003_001E"], bg["B25001_001E"]
    gqp = pop - bg["B25008_001E"]
    gq_f = (gqp / (pop if gq_rule == "pop" else hu)) > (1 / 3)
    ph = (pop < 100) | (hu < 30) | pop.isna() | hu.isna()
    return pd.Series(np.select([gq_f & ph, gq_f, ph], ["GQ-PH", "GQ", "PH"], ""), index=bg.index)


def adi_score(x: pd.DataFrame, variant: Variant) -> pd.Series:
    ids = [c for c in x.columns if c not in variant.drop]
    coef = coefficients(ids)
    coef.loc["MEDFI"] *= variant.income_scale
    return (x[ids] * coef).sum(axis=1, min_count=len(ids))


def national_percentile(score: pd.Series) -> pd.Series:
    """Integer 1-100 national percentile among scored block groups (ceil of mid-rank share; higher = more deprived)."""
    n = score.notna().sum()
    return np.ceil(score.rank(method="average") / n * 100).clip(1, 100)


def state_decile(score: pd.Series, state: pd.Series) -> pd.Series:
    r = score.groupby(state).rank(method="average") / score.groupby(state).transform("count")
    return np.ceil(r * 10).clip(1, 10)


def reconstruct(fr: Frames, variant: Variant) -> pd.DataFrame:
    x, src = build_inputs(fr, variant)
    supp = suppression(fr.bg)
    s = adi_score(x, variant)
    qdi = s.isna() & (supp == "")
    code = supp.where(supp != "", np.where(qdi, "QDI", ""))
    s = s.where(code == "")
    out = pd.DataFrame({"score": s, "code": code, "pct": national_percentile(s)})
    out["state_decile"] = state_decile(s, pd.Series(out.index.str[:2], index=out.index))
    return out


def load_official(path=None) -> pd.DataFrame:
    path = find_adi_file(path)
    df = pd.read_csv(path, dtype=str)
    df = df.set_index(df["FIPS"].str.zfill(12))
    out = pd.DataFrame({"code": df["ADI_NATRANK"].where(~df["ADI_NATRANK"].str.fullmatch(r"\d+"), "")})
    out["rank"] = pd.to_numeric(df["ADI_NATRANK"], errors="coerce")
    out["sdec"] = pd.to_numeric(df["ADI_STATERNK"], errors="coerce")
    return out


def fidelity(ours: pd.DataFrame, off: pd.DataFrame, cutoffs=(85, 90), mask: pd.Series | None = None) -> dict:
    """Fidelity metrics on block groups scored in both. Percentiles are recomputed over `mask` universe by the caller if needed."""
    from scipy.stats import spearmanr

    j = pd.concat([ours["score"], ours["pct"], off["rank"]], axis=1, keys=["score", "pct", "off"]).dropna()
    if mask is not None:
        j = j[mask.reindex(j.index).fillna(False)]
    d = (j["pct"] - j["off"]).abs()
    res = {"n": len(j), "spearman": float(spearmanr(j["score"], j["off"])[0]), "exact": float((d == 0).mean()), "within1": float((d <= 1).mean()), "median_abs_diff": float(d.median())}
    for c in cutoffs:
        a, b = j["pct"] >= c, j["off"] >= c
        res[f"agree{c}"] = float((a == b).mean())
        res[f"jaccard{c}"] = float((a & b).sum() / max((a | b).sum(), 1))
        res[f"n_ours{c}"], res[f"n_off{c}"] = int(a.sum()), int(b.sum())
    return res


STANDARD_VARIANTS = [
    Variant("V0 family income, no shrinkage, Singh coefficients"),
    Variant("V1 household income (B19013), no shrinkage", income="household"),
    Variant("V2 family income + CDI-style per-tract shrinkage of the 4 medians", shrink="tract"),
    Variant("V3 household income + CDI-style per-tract shrinkage of the 4 medians", income="household", shrink="tract"),
    Variant("V4 V3 with the income coefficient scaled 0.35 (diagnostic only)", income="household", shrink="tract", income_scale=0.35),
    Variant("V5 household income + global empirical-Bayes shrinkage (abs scale)", income="household", shrink="abs"),
]
