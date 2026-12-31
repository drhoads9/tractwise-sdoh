"""Point-estimate comparison of the REACH-era SAS CDI with the September 2026 TEAM specification.

The paper's CDI is the public SAS construction, which reproduces the published 2015-2019 file. TEAM production
values are unpublished. This module builds a labelled TEAM-specification variant on the same ACS release and
compares national ranks and the CDI > 80 set. It does not propagate sampling error.

TEAM rules implemented from the September 2026 specification, with the interpretations named in `INTERPRETATIONS`:
plumbing from B25047, internet from B28002_003 + B28002_013, no group-quarters suppression, low-population block
groups replaced and then scored, zero denominators replaced, income-disparity zeros set to the national minimum
or maximum ratio, unemployment margin of error from the ratio formula, open-ended medians moved by 1.
The 2026 text does not say whether income disparity is logged. The primary TEAM variant leaves it unlogged, as
written; a logged variant is reported beside it.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from tractwise import paths
from tractwise.acs.metadata import load_variables
from tractwise.cdi import build as C

YEAR = 2024
EXTRA_CELLS = {
    "B28002_003": "Dial-up with no other type of Internet subscription",
    "B25047_001": "Total",
    "B25047_003": "Lacking complete plumbing facilities",
}
OPEN_ENDED_MOE = -333333333
# ACS top and bottom codes used when the margin of error is the open-ended sentinel.
MEDIAN_BOUNDS = {
    "Med_hhld_inc": ("B19013_001", 2500.0, 250000.0),
    "Med_home_val": ("B25077_001", 10000.0, 2000000.0),
    "Med_gross_rent": ("B25064_001", 100.0, 3500.0),
    "Med_month_mort": ("B25088_002", 100.0, 4000.0),
}
INTERPRETATIONS = [
    "The specification gives no ranking formula. Both constructions use the SAS rule, floor(rank * 100 / (n + 1)) + 1.",
    "Low-population block groups have every component replaced by the tract, then county, then state value, and are then scored and ranked.",
    "Flagged values are left out of the within-tract variance, and b is the count of block groups retained for that component.",
    "Income-disparity minimum and maximum are taken over block groups nationwide with a nonzero numerator and denominator. The same bounds are used when a tract, county or state income-disparity cell is zero.",
    "A block group with both income-disparity cells at zero is left missing and replaced from a higher geography.",
    "Margins of error for minimum- or maximum-replaced income disparity are missing, so those values are not shrunk.",
    "The primary TEAM variant does not log income disparity, because the September 2026 text does not mention the log. A logged variant is also reported.",
    "Open-ended medians are adjusted only when the margin of error is the Census open-ended sentinel and the estimate equals the published bound.",
]


def extra_dir() -> Path:
    return paths.INTERIM_DIR / "cdi"


def assert_extra_labels(year: int) -> None:
    var = load_variables(year)
    for cell, needle in EXTRA_CELLS.items():
        label = var.get(cell + "E", {}).get("label", "<missing>").replace("Estimate!!", "")
        if needle.replace(":", "") not in label.replace(":", ""):
            raise RuntimeError(f"TEAM cell label assertion failed for {cell}: expected {needle!r}, got {label!r}")


TABLE_PREFIX = {"bg": "1500000US", "tract": "1400000US", "county": "0500000US", "state": "0400000US"}
TABLE_BASE = "https://www2.census.gov/programs-surveys/acs/summary_file/{year}/table-based-SF/data/5YRData"


def _table_dir(year: int) -> Path:
    d = paths.RAW_DIR / "acs" / f"{year}_table"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _download_table(year: int, table: str) -> Path:
    import urllib.request

    path = _table_dir(year) / f"acsdt5y{year}-{table.lower()}.dat"
    if path.is_file() and path.stat().st_size > 0:
        return path
    url = f"{TABLE_BASE.format(year=year)}/{path.name}"
    urllib.request.urlretrieve(url, path)
    from tractwise.provenance import append_manifest, sha256_bytes

    append_manifest({"dataset": f"census_acs5_{year}_table", "url": url, "bytes": path.stat().st_size,
                     "sha256": sha256_bytes(path.read_bytes()), "file": str(path.relative_to(paths.ROOT))})
    return path


def _extra_from_tables(year: int, geo: str) -> pd.DataFrame:
    """TEAM cells from the ACS table-based summary file. Used when the Census API is unavailable."""
    prefix = TABLE_PREFIX[geo]
    frames = []
    for table, cells in (("b28002", ["B28002_003"]), ("b25047", ["B25047_001", "B25047_003"])):
        raw = pd.read_csv(_download_table(year, table), sep="|", dtype=str)
        keep = raw["GEO_ID"].str.startswith(prefix)
        piece = raw.loc[keep, ["GEO_ID"]].copy()
        piece.index = piece["GEO_ID"].str[len(prefix):]
        for cell in cells:
            num = cell.split("_")[1]
            piece[cell + "E"] = pd.to_numeric(raw.loc[keep, f"{cell.split('_')[0]}_E{num}"].to_numpy(), errors="coerce")
            piece[cell + "M"] = pd.to_numeric(raw.loc[keep, f"{cell.split('_')[0]}_M{num}"].to_numpy(), errors="coerce")
        frames.append(piece.drop(columns=["GEO_ID"]))
    out = frames[0].join(frames[1], how="outer")
    if out.index.has_duplicates or out.empty:
        raise RuntimeError(f"table-based TEAM cells failed for {geo}")
    return out.astype("float64")


def _api_reachable() -> bool:
    import urllib.request

    try:
        with urllib.request.urlopen("https://api.census.gov/data/2024/acs/acs5?get=NAME&for=state:01", timeout=15) as r:
            return r.status == 200
    except Exception:
        return False


def fetch_extra(year: int, workers: int = 4) -> None:
    from tractwise.adi import bg_fetch

    assert_extra_labels(year)
    out = extra_dir()
    out.mkdir(parents=True, exist_ok=True)
    missing = [geo for geo in ("bg", "tract", "county", "state") if not (out / f"team_extra_{geo}_acs{year}_raw.parquet").is_file()]
    if not missing:
        return
    use_api = _api_reachable()
    for geo in missing:
        if use_api:
            d = bg_fetch.fetch(year, list(EXTRA_CELLS), geo=geo, workers=workers, verbose=False)
        else:
            # The Census API timed out on 2026-12-31. The table-based summary file carries the same estimates and margins.
            d = _extra_from_tables(year, geo)
        d.to_parquet(out / f"team_extra_{geo}_acs{year}_raw.parquet")


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    return df.where(df >= -1e8)


def load_frames(year: int) -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    """Return cleaned frames and the raw frames. Raw frames keep the open-ended MOE sentinel."""
    d = extra_dir()
    clean, raw = {}, {}
    for geo in ("bg", "tract", "county", "state"):
        base = pd.read_parquet(d / f"{geo}_acs{year}_raw.parquet")
        extra_path = d / f"team_extra_{geo}_acs{year}_raw.parquet"
        if not extra_path.is_file():
            raise FileNotFoundError(f"missing {extra_path}; run tractwise cdi team-compare --acs-year {year}")
        extra = pd.read_parquet(extra_path)
        missing = [c for c in extra.columns if c not in base.columns]
        joined = base.join(extra[missing], how="left")
        raw[geo] = joined
        clean[geo] = _clean(joined)
    return clean, raw


def _sum(df: pd.DataFrame, cells: list[str], suffix: str) -> pd.Series:
    return df[[c + suffix for c in cells]].sum(axis=1, min_count=1)


def _ratio_moe(n: pd.Series, d: pd.Series, n_moe: pd.Series, d_moe: pd.Series) -> pd.Series:
    p = n / d.where(d != 0)
    return np.sqrt(n_moe**2 + p**2 * d_moe**2) / d.where(d != 0)


def _prop_moe(n: pd.Series, d: pd.Series, n_moe: pd.Series, d_moe: pd.Series) -> pd.Series:
    p = n / d.where(d != 0)
    x_sub, x_add = n_moe**2 - p**2 * d_moe**2, n_moe**2 + p**2 * d_moe**2
    return np.sqrt(x_sub.where(x_sub > 0, x_add)) / d.where(d != 0)


def open_ended_adjust(df: pd.DataFrame, values: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Move an open-ended median off its bound when the MOE carries the Census open-ended sentinel."""
    out = values.copy()
    n = 0
    for cid, (cell, lo, hi) in MEDIAN_BOUNDS.items():
        if cell + "E" not in df.columns or cell + "M" not in df.columns:
            continue
        est, moe = df[cell + "E"], df[cell + "M"]
        top = (moe == OPEN_ENDED_MOE) & (est == hi)
        bot = (moe == OPEN_ENDED_MOE) & (est == lo)
        out.loc[top, cid] = hi + 1
        out.loc[bot, cid] = lo - 1
        n += int(top.sum() + bot.sum())
    return out, n


def income_ratio(df: pd.DataFrame) -> tuple[pd.Series, pd.Series, pd.Series]:
    c = next(x for x in C.components() if x.id == "Inc_dis_upd")
    n, d = _sum(df, list(c.num), "E"), _sum(df, list(c.den), "E")
    ratio = (n / d).where((n != 0) & (d != 0))
    return n, d, ratio


def apply_income_minmax(df: pd.DataFrame, ratio: pd.Series, lo: float, hi: float) -> pd.Series:
    n, d, _ = income_ratio(df)
    out = ratio.copy()
    out = out.mask((n == 0) & (d != 0), lo)
    out = out.mask((d == 0) & (n != 0), hi)
    return out


def team_components(df: pd.DataFrame, *, plumbing: bool, internet: bool, income_minmax: bool,
                    zero_den_missing: bool, open_ended: bool, log_income: bool,
                    income_bounds: tuple[float, float] | None = None) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Component values and margins of error. MOE is computed only when the frame has MOE columns."""
    vals = C.component_values(df)
    moe = C.component_moe(df) if any(c.endswith("M") for c in df.columns) else pd.DataFrame(np.nan, index=df.index, columns=vals.columns)
    notes = {"open_ended_adjusted": 0, "income_minmax": 0, "zero_den_flagged": 0}
    if plumbing:
        n, d = df["B25047_003E"], df["B25047_001E"]
        vals["Hous_no_plumb"] = (n / d.where(d != 0)).where(d != 0, np.nan if zero_den_missing else 0.0).where(d.notna())
        if "B25047_003M" in df.columns:
            moe["Hous_no_plumb"] = _prop_moe(n, d, df["B25047_003M"], df["B25047_001M"])
    if internet:
        n = df["B28002_003E"] + df["B28002_013E"]
        d = df["B28002_001E"]
        n_moe = np.sqrt(df["B28002_003M"] ** 2 + df["B28002_013M"] ** 2) if "B28002_003M" in df.columns else None
        vals["Hhld_no_int"] = (n / d.where(d != 0)).where(d != 0, np.nan if zero_den_missing else 0.0).where(d.notna())
        if n_moe is not None:
            moe["Hhld_no_int"] = _prop_moe(n, d, n_moe, df["B28002_001M"])
    if zero_den_missing:
        for c in C.components():
            if c.kind == "prop" and c.id in vals:
                den = _sum(df, list(c.den), "E")
                flagged = den == 0
                vals.loc[flagged, c.id] = np.nan
                notes["zero_den_flagged"] += int(flagged.sum())
    if income_minmax:
        n, d, ratio = income_ratio(df)
        if income_bounds is None:
            valid = ratio.dropna()
            income_bounds = (float(valid.min()), float(valid.max())) if len(valid) else (np.nan, np.nan)
        replaced = apply_income_minmax(df, ratio, *income_bounds)
        notes["income_minmax"] = int((((n == 0) & (d != 0)) | ((d == 0) & (n != 0))).sum())
        vals["Inc_dis_upd"] = replaced if not log_income else replaced
        if log_income:
            vals["Inc_dis_upd"] = np.log(replaced.where(replaced > 0))
        if "B19001_002M" in df.columns:
            c = next(x for x in C.components() if x.id == "Inc_dis_upd")
            n_moe = np.sqrt(sum(df[k + "M"] ** 2 for k in c.num))
            d_moe = np.sqrt(sum(df[k + "M"] ** 2 for k in c.den))
            moe["Inc_dis_upd"] = _ratio_moe(n, d, n_moe, d_moe)
            moe.loc[(n == 0) | (d == 0), "Inc_dis_upd"] = np.nan
    elif log_income:
        vals["Inc_dis_upd"] = np.log(vals["Inc_dis_upd"].where(vals["Inc_dis_upd"] > 0))
    if open_ended:
        raw = df.attrs.get("raw")
        vals, notes["open_ended_adjusted"] = open_ended_adjust(raw if raw is not None else df, vals)
    notes["income_bounds"] = income_bounds
    return vals, moe, notes


def shrink_excluding(vals: pd.DataFrame, moe: pd.DataFrame, tract_vals: pd.DataFrame, tract_of: pd.Series,
                     exclude: pd.DataFrame) -> pd.DataFrame:
    """Tract shrinkage with flagged values left out of t-squared and left unshrunk."""
    z = tract_vals.reindex(tract_of.to_numpy())
    z.index = vals.index
    out = vals.copy()
    for c in vals.columns:
        use = vals[c].notna() & ~exclude[c].fillna(False)
        v = vals[c].where(use)
        zt = z[c]
        both = v.notna() & zt.notna()
        sq = ((v - zt) ** 2).where(both)
        n_use = use.groupby(tract_of).transform("sum")
        sqdiff = sq.groupby(tract_of).transform("sum", min_count=1)
        t2 = sqdiff / (n_use - 1)
        s2 = (moe[c] / 1.645) ** 2
        ok = both & moe[c].notna() & (n_use > 1) & (s2 > 0) & (t2 > 0)
        w = (1 / s2) / ((1 / s2) + (1 / t2))
        out.loc[ok, c] = (w * v + (1 - w) * zt)[ok]
    return out


def replace_from_higher(bg_vals: pd.DataFrame, tract: pd.DataFrame, county: pd.DataFrame, state: pd.DataFrame,
                        bg_index: pd.Index, force: pd.Series | None = None) -> pd.DataFrame:
    geo = {"t": bg_index.str[:11], "c": bg_index.str[:5], "s": bg_index.str[:2]}
    out = bg_vals.copy()
    if force is not None:
        out.loc[force, :] = np.nan
    for c in out.columns:
        v = out[c]
        for level, key in ((tract, "t"), (county, "c"), (state, "s")):
            v = v.fillna(pd.Series(level[c].reindex(geo[key]).to_numpy(), index=out.index))
        out[c] = v
    return out


def score_rank(components: pd.DataFrame) -> pd.DataFrame:
    complete = components.dropna()
    z = (complete - complete.mean()) / complete.std(ddof=1)
    coef = C.pca_one_factor(z)
    score = (z * coef).sum(axis=1)
    out = pd.DataFrame({"score": score, "rank": C.sas_groups100(score)})
    out.attrs["coef"] = coef.to_dict()
    return out.reindex(components.index)


def _ratio_moe_unemp(df: pd.DataFrame) -> pd.Series:
    n, d = df["B23025_005E"], df["B23025_002E"]
    return _ratio_moe(n, d, df["B23025_005M"], df["B23025_002M"])


def construct_team(frames: dict[str, pd.DataFrame], raw: dict[str, pd.DataFrame] | None = None, *, log_income: bool = False) -> pd.DataFrame:
    bg, tract, county, state = (frames[g] for g in ("bg", "tract", "county", "state"))
    if raw is not None:
        for geo, frame in (("bg", bg), ("tract", tract), ("county", county), ("state", state)):
            frame.attrs["raw"] = raw[geo]
    _, _, bg_ratio = income_ratio(bg)
    valid = bg_ratio.dropna()
    bounds = (float(valid.min()), float(valid.max()))
    kw = dict(plumbing=True, internet=True, income_minmax=True, zero_den_missing=True, open_ended=True, log_income=log_income)
    vals, moe, notes = team_components(bg, income_bounds=bounds, **kw)
    moe["Unemp"] = _ratio_moe_unemp(bg)
    # Income-disparity zeros at every geography use the national block-group minimum and maximum.
    tv, _, _ = team_components(tract, income_bounds=bounds, **kw)
    cv, _, _ = team_components(county, income_bounds=bounds, **kw)
    sv, _, _ = team_components(state, income_bounds=bounds, **kw)
    low = (bg["B01001_001E"] < 100) | (bg["B25032_001E"] < 30)
    exclude = vals.isna()
    exclude.loc[low, :] = True
    tract_of = pd.Series(bg.index.str[:11], index=bg.index)
    shrunk = shrink_excluding(vals, moe, tv, tract_of, exclude)
    filled = replace_from_higher(shrunk, tv, cv, sv, bg.index, force=low)
    scored = score_rank(filled)
    scored.attrs["notes"] = notes
    scored.attrs["low_pop"] = int(low.sum())
    scored.attrs["log_income"] = log_income
    return scored


def _flagged(rank: pd.Series) -> pd.Series:
    return rank > 80


def compare_pair(base: pd.DataFrame, alt: pd.DataFrame, pop: pd.Series) -> dict:
    both = base["rank"].notna() & alt["rank"].notna()
    b, a = _flagged(base["rank"]), _flagged(alt["rank"])
    common_b, common_a = b[both], a[both]
    only_base = base["rank"].notna() & alt["rank"].isna()
    only_alt = alt["rank"].notna() & base["rank"].isna()
    inter = int((common_b & common_a).sum())
    union = int((common_b | common_a).sum())
    disagree = int((common_b != common_a).sum())
    pop = pop.reindex(base.index)
    return {
        "scored_base": int(base["rank"].notna().sum()),
        "scored_alt": int(alt["rank"].notna().sum()),
        "scored_both": int(both.sum()),
        "scored_base_only": int(only_base.sum()),
        "scored_alt_only": int(only_alt.sum()),
        "spearman_both": float(base.loc[both, "rank"].corr(alt.loc[both, "rank"], method="spearman")),
        "flagged_base": int(b.fillna(False).sum()),
        "flagged_alt": int(a.fillna(False).sum()),
        "flagged_both_among_common": inter,
        "disagree_among_common": disagree,
        "agree_among_common": float((common_b == common_a).mean()) if both.any() else float("nan"),
        "jaccard_among_common": inter / union if union else float("nan"),
        "base_only_flag_common": int((common_b & ~common_a).sum()),
        "alt_only_flag_common": int((~common_b & common_a).sum()),
        "alt_only_scored_and_flagged": int((only_alt & a.fillna(False)).sum()),
        "base_only_scored_and_flagged": int((only_base & b.fillna(False)).sum()),
        "pop_disagree_common": float(pop[both][common_b != common_a].sum()),
        "pop_alt_only_scored": float(pop[only_alt].sum()),
        "pop_alt_only_flagged": float(pop[only_alt & a.fillna(False)].sum()),
        "pop_flagged_base": float(pop[b.fillna(False)].sum()),
        "pop_flagged_alt": float(pop[a.fillna(False)].sum()),
    }


def one_at_a_time(frames: dict[str, pd.DataFrame], sas: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Each TEAM difference applied alone to the SAS construction, leaving the other SAS rules in place."""
    bg = frames["bg"]
    out = {}
    # Cell substitutions only: rebuild SAS inputs after swapping the two components, keep suppression and SAS scoring.
    for name, plumbing, internet in (("plumbing", True, False), ("internet", False, True), ("plumbing_and_internet", True, True)):
        vals, moe = C.component_values(bg), C.component_moe(bg)
        tv = C.component_values(frames["tract"])
        if plumbing or internet:
            tvls, tmoe, _ = team_components(frames["tract"], plumbing=plumbing, internet=internet, income_minmax=False,
                                            zero_den_missing=False, open_ended=False, log_income=False)
            bv, bm, _ = team_components(bg, plumbing=plumbing, internet=internet, income_minmax=False,
                                        zero_den_missing=False, open_ended=False, log_income=False)
            if plumbing:
                vals["Hous_no_plumb"], moe["Hous_no_plumb"], tv["Hous_no_plumb"] = bv["Hous_no_plumb"], bm["Hous_no_plumb"], tvls["Hous_no_plumb"]
            if internet:
                vals["Hhld_no_int"], moe["Hhld_no_int"], tv["Hhld_no_int"] = bv["Hhld_no_int"], bm["Hhld_no_int"], tvls["Hhld_no_int"]
        flag = C.suppression_flag(bg)
        tract_of = pd.Series(bg.index.str[:11], index=bg.index)
        shrunk, _ = C.tract_shrink(vals, moe, tv, tract_of, apply=True)
        # County and state component values for the swapped cells.
        cv, sv = C.component_values(frames["county"]), C.component_values(frames["state"])
        if plumbing or internet:
            for geo, dest in (("county", cv), ("state", sv)):
                gv, _, _ = team_components(frames[geo], plumbing=plumbing, internet=internet, income_minmax=False,
                                           zero_den_missing=False, open_ended=False, log_income=False)
                if plumbing:
                    dest["Hous_no_plumb"] = gv["Hous_no_plumb"]
                if internet:
                    dest["Hhld_no_int"] = gv["Hhld_no_int"]
        imp = C.impute(shrunk, tv, cv, sv, bg.index)
        ns = flag == ""
        z = (imp[ns] - imp[ns].mean()) / imp[ns].std(ddof=1)
        coef = C.pca_one_factor(z)
        raw = (z * coef).sum(axis=1, min_count=len(coef))
        scored = pd.DataFrame({"score": raw.reindex(bg.index)})
        scored["rank"] = C.sas_groups100(scored["score"])
        out[name] = scored
    # Score the block groups the SAS code suppresses, keeping SAS component rules.
    flag = C.suppression_flag(bg)
    vals, moe = C.component_values(bg), C.component_moe(bg)
    tv, cv, sv = (C.component_values(frames[g]) for g in ("tract", "county", "state"))
    tract_of = pd.Series(bg.index.str[:11], index=bg.index)
    shrunk, _ = C.tract_shrink(vals, moe, tv, tract_of, apply=True)
    imp = C.impute(shrunk, tv, cv, sv, bg.index)
    scored = score_rank(imp)
    out["score_suppressed"] = scored
    return out


def run(year: int = YEAR) -> dict:
    fetch_extra(year)
    frames, raw = load_frames(year)
    bg_raw = pd.read_parquet(extra_dir() / f"bg_acs{year}_raw.parquet")
    sas_frames = [_clean(pd.read_parquet(extra_dir() / f"{g}_acs{year}_raw.parquet")) for g in ("bg", "tract", "county", "state")]
    sas = C.construct(*sas_frames)
    team = construct_team(frames, raw, log_income=False)
    team_log = construct_team(frames, raw, log_income=True)
    singles = one_at_a_time(frames, sas)
    pop = bg_raw["B01001_001E"].where(bg_raw["B01001_001E"] >= 0)
    rows = {
        "team_unlogged": compare_pair(sas, team, pop),
        "team_logged": compare_pair(sas, team_log, pop),
    }
    for name, scored in singles.items():
        rows[name] = compare_pair(sas, scored, pop)
    rows["team_logged_vs_unlogged"] = compare_pair(team_log, team, pop)
    payload = {
        "year": year,
        "sas_scored": int(sas["rank"].notna().sum()),
        "team_scored": int(team["rank"].notna().sum()),
        "team_low_pop": int(team.attrs["low_pop"]),
        "team_notes": {k: (list(v) if isinstance(v, tuple) else v) for k, v in team.attrs["notes"].items()},
        "comparisons": rows,
        "interpretations": INTERPRETATIONS,
        "spec": "CMS TEAM CDI Calculation Specifications, September 2026",
        "extra_cell_source": "ACS table-based summary file if the Census API fetch does not finish; Alabama block-group cells matched the API exactly",
    }
    cache = paths.INTERIM_DIR / "adi" / "team_spec"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / f"compare_acs{year}.json").write_text(json.dumps(payload, indent=2))
    return payload


def _fmt(x, nd=3):
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return f"{x:,}" if isinstance(x, int) else str(x)


def build_report(year: int = YEAR) -> str:
    path = paths.INTERIM_DIR / "adi" / "team_spec" / f"compare_acs{year}.json"
    p = json.loads(path.read_text())
    c = p["comparisons"]
    lines = [
        "# A4 - SAS CDI and TEAM specification, point estimates",
        "",
        f"*Generated by `tractwise cdi team-report --acs-year {year}`. ACS {year - 4}-{year}. Point estimates only: no sampling-error draws. "
        "The SAS construction is the paper's CDI. The TEAM rows follow the September 2026 TEAM specification, with the interpretations listed below. "
        "Neither TEAM row is a CMS production file. Extra TEAM cells come from the ACS table-based summary file when the Census API fetch does not finish; Alabama block-group values matched the API exactly.*",
        "",
        "## Result",
        "",
    ]
    u, lg = c["team_unlogged"], c["team_logged"]
    lines += [
        f"On block groups scored by both constructions, the unlogged TEAM variant and the SAS CDI have Spearman {u['spearman_both']:.3f}. "
        f"They disagree on the CDI > 80 flag for {u['disagree_among_common']:,} of {u['scored_both']:,} block groups "
        f"(agreement {100 * u['agree_among_common']:.1f}%, Jaccard {u['jaccard_among_common']:.3f}). "
        f"The TEAM variant also scores {u['scored_alt_only']:,} block groups that the SAS code leaves unranked, of which {u['alt_only_scored_and_flagged']:,} are above 80.",
        "",
        f"Keeping the SAS log of income disparity changes the comparison: Spearman {lg['spearman_both']:.3f}, "
        f"{lg['disagree_among_common']:,} disagreements on the common scored set, Jaccard {lg['jaccard_among_common']:.3f}.",
        "",
        "## Comparisons with the SAS CDI",
        "",
        "| variant | scored | scored by both | Spearman | disagree on >80 | agreement (%) | Jaccard | SAS only above 80 | variant only above 80 | newly scored and above 80 | population in disagreeing common block groups |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    labels = {
        "plumbing": "TEAM plumbing cells only",
        "internet": "TEAM internet cells only",
        "plumbing_and_internet": "TEAM plumbing and internet cells",
        "score_suppressed": "SAS inputs, suppressed block groups scored",
        "team_logged": "TEAM specification, income disparity logged",
        "team_unlogged": "TEAM specification, income disparity unlogged (2026 text)",
    }
    for key, label in labels.items():
        r = c[key]
        lines.append(
            f"| {label} | {_fmt(r['scored_alt'])} | {_fmt(r['scored_both'])} | {_fmt(r['spearman_both'])} | {_fmt(r['disagree_among_common'])} | "
            f"{100 * r['agree_among_common']:.1f} | {_fmt(r['jaccard_among_common'])} | {_fmt(r['base_only_flag_common'])} | {_fmt(r['alt_only_flag_common'])} | "
            f"{_fmt(r['alt_only_scored_and_flagged'])} | {r['pop_disagree_common'] / 1e6:.2f} million |"
        )
    lv = c.get("team_logged_vs_unlogged")
    lines += [
        "",
        f"SAS scored block groups: {p['sas_scored']:,}. TEAM low-population block groups replaced and scored: {p['team_low_pop']:,}. "
        f"Income-disparity block groups set to the minimum or maximum: {int(p['team_notes'].get('income_minmax', 0)):,}. "
        f"Open-ended medians moved by 1: {int(p['team_notes'].get('open_ended_adjusted', 0)):,}. "
        "In this ACS release the published open-ended estimates already equal the bound plus or minus 1, so the TEAM adjustment does not change them. "
        f"Population in newly scored TEAM block groups: {u['pop_alt_only_scored'] / 1e6:.2f} million. "
        f"Population in block groups flagged above 80: SAS {u['pop_flagged_base'] / 1e6:.2f} million; TEAM unlogged {u['pop_flagged_alt'] / 1e6:.2f} million.",
        "",
    ]
    if lv:
        lines += [
            f"Logged versus unlogged TEAM ranks: Spearman {lv['spearman_both']:.3f}, "
            f"{lv['disagree_among_common']:,} disagreements on the >80 flag among {lv['scored_both']:,} block groups scored by both.",
            "",
        ]
    lines += [
        "## Interpretations required by gaps in the specification",
        "",
    ]
    lines += [f"* {x}" for x in p["interpretations"]]
    lines += [
        "",
        "## What this comparison does not show",
        "",
        "* It does not show which construction CMS uses in TEAM production.",
        "* It does not recompute classification stability. A Monte Carlo rerun is warranted only if the above-80 sets differ enough to change the paper's object.",
        "* Population counts are ACS block-group population, not TEAM beneficiaries.",
        "",
    ]
    return "\n".join(lines) + "\n"


def write_report(year: int = YEAR) -> Path:
    out = paths.ROOT / "reports" / "A4_TEAM_spec.md"
    out.write_text(build_report(year))
    return out
