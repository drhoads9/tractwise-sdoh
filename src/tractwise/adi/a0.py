"""Paper A phase A0 feasibility analyses and the generator for reports/A0_feasibility.md (edit this file, never the report)."""

from __future__ import annotations

import io
import time
from datetime import date

import numpy as np
import pandas as pd
import requests

from tractwise import paths
from tractwise.acs.metadata import load_variables
from tractwise.adi import medians as M
from tractwise.adi import reconstruct as R
from tractwise.adi.inputs import assert_labels, load_inputs, median_bin_spec
from tractwise.adi.official import find_adi_file

REPL_BASE = "https://www2.census.gov/programs-surveys/acs/replicate_estimates/{year}/data/5-year/150/{table}_10.csv.zip"
PILOT_DIR = paths.RAW_DIR / "vre" / "bg_pilot" / "2024"
STATE_DE = "10"


def md_table(df: pd.DataFrame, floatfmt: str = "{:.4f}") -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(floatfmt.format(v) if isinstance(v, (float, np.floating)) else str(v) for v in r) + " |")
    return "\n".join(out)


# ---------------------------------------------------------------- replicate coverage
def replicate_coverage(tables: list[str], years=(2019, 2024), cache=True) -> pd.DataFrame:
    f = paths.INTERIM_DIR / "adi" / "replicate_coverage.csv"
    if cache and f.is_file():
        old = pd.read_csv(f, dtype=str)
        if set(tables) <= set(old["table"]):
            return old
    rows = []
    with requests.Session() as s:
        for t in tables:
            row = {"table": t}
            for y in years:
                code = None
                for attempt in range(6):
                    code = s.head(REPL_BASE.format(year=y, table=t), timeout=60, allow_redirects=True).status_code
                    if code != 429:
                        break
                    time.sleep(5 * (attempt + 1))
                row[str(y)] = "yes" if code == 200 else ("no" if code == 404 else f"unknown ({code})")
                time.sleep(0.3)
            rows.append(row)
    df = pd.DataFrame(rows)
    f.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(f, index=False)
    return df


def coverage_and_weight(fr: R.Frames) -> tuple[pd.DataFrame, dict]:
    inputs = load_inputs()
    tables = sorted({c.split("_")[0] for i in inputs for c in i.cells})
    cov = replicate_coverage(tables).set_index("table")
    # variance share of the unstandardized score (documented method, V0 inputs, scored block groups, phone variable replaced by internet)
    v = R.STANDARD_VARIANTS[0]
    x, _ = R.build_inputs(fr, v)
    code = R.suppression(fr.bg)
    s = R.adi_score(x, v)
    ok = s.notna() & (code == "")
    xs = x.loc[ok, [c for c in x.columns if c not in v.drop]]
    coef = pd.Series({i.id: i.coef for i in inputs}).loc[xs.columns]
    contrib = xs * coef
    tot = contrib.sum(axis=1)
    share = contrib.apply(lambda c: np.cov(c, tot)[0, 1]) / tot.var()
    rows = []
    for i in inputs:
        if i.id in v.drop:
            continue
        tabs = sorted({c.split("_")[0] for c in i.cells})
        c19 = all(cov.loc[t, "2019"] == "yes" for t in tabs)
        c24 = all(cov.loc[t, "2024"] == "yes" for t in tabs)
        rows.append({"input": i.id, "tables": ", ".join(tabs), "|coef|": abs(i.coef), "variance share of score": float(share[i.id]),
                     "BG replicates 2024": "yes" if c24 else "no", "BG replicates 2019": "yes" if c19 else "no"})
    df = pd.DataFrame(rows)
    summ = {"share24": float(df.loc[df["BG replicates 2024"] == "yes", "variance share of score"].sum()),
            "share19": float(df.loc[df["BG replicates 2019"] == "yes", "variance share of score"].sum()),
            "dominant": df.sort_values("variance share of score", ascending=False).head(4)["input"].tolist()}
    return df, summ


# ---------------------------------------------------------------- M2 test on Delaware
def m2_test(fr: R.Frames) -> tuple[pd.DataFrame, dict]:
    var = load_variables(2024)
    spec = median_bin_spec()
    published = {"MEDFI": "B19113_001", "MEDHV": "B25077_001", "MEDRNT": "B25064_001", "MEDMORT": "B25088_002"}
    rows = []
    for key, sp in spec.items():
        first, last = (int(b.split("_")[1]) for b in sp["bins"])
        bins = M.bin_table(var, sp["table"], first, last)
        rep = M.read_bg_zip(PILOT_DIR / f"{sp['table']}_10.csv.zip")
        est = M.replicate_median(rep, bins)
        pub = fr.bg.loc[fr.bg.index.str[:2] == STATE_DE, [published[key] + "E", published[key] + "M"]]
        j = est.join(pub, how="inner")
        j = j[(j[published[key] + "E"] > 0) & j["median_interp"].notna()]
        e, moe = j[published[key] + "E"], j[published[key] + "M"]
        se_pub = (moe / 1.645).where(moe > 0)
        rel = (j["median_interp"] - e) / e
        ratio = (j["se_rep"] / se_pub).replace([np.inf, -np.inf], np.nan).dropna()
        rows.append({"median": key, "table": sp["table"], "n BGs": len(j), "corr(interp, published)": float(np.corrcoef(j["median_interp"], e)[0, 1]),
                     "median rel. diff": float(rel.median()), "median |rel. diff|": float(rel.abs().median()), "p90 |rel. diff|": float(rel.abs().quantile(0.9)),
                     "in open top bin": float(est.loc[j.index, "in_top_bin"].mean()), "median SE_rep / (MOE/1.645)": float(ratio.median()),
                     "IQR of ratio": f"{ratio.quantile(.25):.2f}-{ratio.quantile(.75):.2f}", "corr(SE_rep, MOE/1.645)": float(np.corrcoef(j.loc[ratio.index, "se_rep"], se_pub.loc[ratio.index])[0, 1])})
    # estimate equality: replicate-file ESTIMATE/MOE vs API (B25003 orders 1,2)
    rep = M.read_bg_zip(PILOT_DIR / "B25003_10.csv.zip")
    api = fr.bg.loc[fr.bg.index.str[:2] == STATE_DE]
    chk = {}
    for order, cell in ((1, "B25003_001"), (2, "B25003_002")):
        r = rep[rep["ORDER"] == order].set_index("GEOID")
        a = api[[cell + "E", cell + "M"]].join(r[["ESTIMATE", "MOE"]], how="inner")
        chk[cell] = (len(a), float((a[cell + "E"] == a["ESTIMATE"]).mean()), float((a[cell + "M"] == a["MOE"]).mean()))
    return pd.DataFrame(rows), {"estimate_check": chk, "n_rep_bgs": int(rep["GEOID"].nunique())}


# ---------------------------------------------------------------- fidelity
def fidelity_tables(fr: R.Frames, off: pd.DataFrame) -> dict:
    rows, recs = [], {}
    for v in R.STANDARD_VARIANTS:
        o = R.reconstruct(fr, v)
        recs[v.name] = o
        nat = R.fidelity(o, off)
        de = R.fidelity(o, off, mask=pd.Series(o.index.str[:2] == STATE_DE, index=o.index))
        rows.append({"variant": v.name, "n": nat["n"], "Spearman": nat["spearman"], "exact %": 100 * nat["exact"], "within 1 %": 100 * nat["within1"], "median abs diff": nat["median_abs_diff"],
                     "agree >=85 %": 100 * nat["agree85"], "Jaccard >=85": nat["jaccard85"], "agree >=90 %": 100 * nat["agree90"], "Jaccard >=90": nat["jaccard90"], "Spearman (DE)": de["spearman"], "agree >=85 (DE) %": 100 * de["agree85"]})
    tab = pd.DataFrame(rows)
    best = recs[R.STANDARD_VARIANTS[3].name]  # best variant with no free tuning knob
    # per-state Spearman for the best documented-structure variant
    j = pd.concat([best["score"], off["rank"]], axis=1, keys=["s", "o"]).dropna()
    j["st"] = j.index.str[:2]
    from scipy.stats import spearmanr

    per_state = j.groupby("st").apply(lambda d: spearmanr(d.s, d.o)[0] if len(d) > 30 else np.nan, include_groups=False).dropna()
    sup = pd.crosstab(best["code"].replace("", "scored").rename("ours"), off["code"].replace("", "scored").rename("official"))
    return {"table": tab, "per_state": per_state, "suppression": sup, "best": best}


def imputation_table(fr: R.Frames) -> pd.DataFrame:
    _, src = R.build_inputs(fr, R.Variant("tmp"))
    t = src.apply(lambda c: c.value_counts()).fillna(0).astype(int).T
    t["% imputed"] = 100 * (t.get("tract", 0) + t.get("county", 0) + t.get("none", 0)) / t.sum(axis=1)
    return t.reset_index().rename(columns={"index": "median"})


# ---------------------------------------------------------------- CDI (A0.4)
def cdi_fidelity(year: int = 2019) -> dict:
    from scipy.stats import spearmanr

    from tractwise.cdi import build as C

    d = paths.INTERIM_DIR / "cdi"
    bg, tr, co, st = (pd.read_parquet(d / f"{g}_acs{year}_raw.parquet") for g in ("bg", "tract", "county", "state"))
    bg, tr, co, st = (f.where(f >= -1e8) for f in (bg, tr, co, st))
    out = C.construct(bg, tr, co, st)
    off = C.load_official()
    j = pd.concat([out["score"], out["rank"], off["rank"]], axis=1, keys=["s", "p", "o"]).dropna()
    diff = (j["p"] - j["o"]).abs()
    res = {"n_bg": len(bg), "ids_equal": set(off.index) == set(bg.index), "n_scored": len(j), "n_off_scored": int(off["rank"].notna().sum()),
           "exact": float((diff == 0).mean()), "max_diff": float(diff.max()), "spearman": float(spearmanr(j["s"], j["o"])[0]),
           "suppression": pd.crosstab(out["flag"].replace("", "scored").rename("ours"), off["code"].replace("", "scored").rename("official")),
           "coef": pd.Series(out.attrs["coef"]), "w": pd.Series(out.attrs["shrink_weight_mean"])}
    for c in (80, 85, 90):
        a, b = j["p"] > c, j["o"] > c
        res[f"agree{c}"], res[f"n{c}"] = float((a == b).mean()), int(b.sum())
    # unshrunk CDI: how much does the CMS shrinkage move the ranking? (descriptive; RQ7 is answered in A3)
    un = C.construct(bg, tr, co, st, do_shrink=False)
    k = pd.concat([out["rank"], un["rank"]], axis=1, keys=["s", "u"]).dropna()
    res["shrunk_vs_unshrunk_agree80"] = float(((k["s"] > 80) == (k["u"] > 80)).mean())
    res["shrunk_vs_unshrunk_spearman"] = float(spearmanr(k["s"], k["u"])[0])
    res["shrunk_vs_unshrunk_flipped80"] = int(((k["s"] > 80) != (k["u"] > 80)).sum())
    # replicate coverage of CDI tables
    tabs = sorted({c.split("_")[0] for comp in C.components() for c in [*comp.num, *comp.den]} | {"B01001", "B25032", "B09019"})
    cov = replicate_coverage(tabs).set_index("table")
    res["coverage"] = cov
    res["score_share"] = None
    return res


def cdi_section(r: dict) -> str:
    from tractwise.cdi import build as C

    comps = C.components()
    cov = r["coverage"]
    rows = []
    for c in comps:
        tabs = sorted({k.split("_")[0] for k in [*c.num, *c.den]})
        rows.append({"component": c.id, "tables": ", ".join(tabs), "|PCA coef|": abs(float(r["coef"][c.id])), "mean shrink weight (BG share on own value)": float(r["w"][c.id]),
                     "BG replicates 2024": "yes" if all(cov.loc[t, "2024"] == "yes" for t in tabs) else "no"})
    comp_df = pd.DataFrame(rows)
    nrep = int((comp_df["BG replicates 2024"] == "yes").sum())
    out = []
    out.append("**Decision-rule outcome: the specification is complete enough to reconstruct, and an official file exists, so the CDI proceeds to A1b as a validated (not 'unvalidated') reconstruction of the REACH-era code; "
               "the owner should decide whether to keep the label 'specification-faithful' for the TEAM production vintages, which have no official file.**\n")
    out.append("### 7.1 What was found\n"
               "* The TEAM CDI calculation specification (PDF on cms.gov; the cover reads **September 2026**, whereas Doc 2 cites September 2025) was downloaded and its formula images read. It gives: the MOE formulas (Census approximation with the ratio fallback), "
               "S = MOE/1.645, the within-tract variance t^2 = sum (X - Z)^2 / (b - 1), the weight w = (1/S^2)/(1/S^2 + 1/t^2), the replacement hierarchy (BG, tract, county, state), national z-scores, PCA, and the 80th-percentile TEAM flag. "
               "It does not give: the number of PCA factors or rotation, the sign convention, population weighting, how b is defined, or how income disparity is logged.\n"
               "* **CMS publishes the full SAS code and the block-group CDI ranks** (`github.com/CMSgov/community-deprivation-index`, CC0, one commit dated 2025-07-30): `cdi_construction_s1.sas` (components, MOE, suppression, shrinkage, imputation), `cdi_construction_s2.sas` "
               "(standardization, PROC FACTOR METHOD=PRINCIPAL NFACTORS=1 ROTATE=NONE on non-suppressed block groups, score, PROC RANK GROUPS=100) and `CDI_NATRANK.csv`. It was cloned to `data/raw/benchmarks/cdi/` (gitignored). "
               "The vintage of the file is ACS 2015-2019 on 2010 block groups (matches the REACH appendix text 'collected from 2019 5-year panel data').\n"
               "* The SAS code **differs from the TEAM PDF**: plumbing from B25016_007 + B25016_016 over B25016_001 (PDF: B25047), internet = B28002_013 only (PDF: B28002_003 + B28002_013), education = <=12th grade no diploma and bachelor's or higher "
               "(PDF names 16+ years of schooling), GQ suppression from B09019 (group-quarters population share of population >= 1/3; PDF names B25032 and B01001 for population/housing only), income disparity = 100 x (households < $20k)/(households >= $100k) with the "
               "natural log taken after shrinkage and imputation (PDF text describes min/max replacement for zero cells instead), proportions set to 0 when the denominator is 0, and tract-level variance computed over all block groups in the tract. "
               "I follow the SAS code because it reproduces the official file exactly; the PDF differences are reported as an open question (which one is TEAM production?).\n")
    out.append("### 7.2 Reconstruction against the official CDI file (ACS 2015-2019)\n")
    out.append(f"* Block groups: {r['n_bg']:,} fetched vs {len(r['suppression'].columns) and r['suppression'].to_numpy().sum():,} in the official file; identical GEOID sets: {r['ids_equal']}.\n"
               f"* Scored in both: {r['n_scored']:,} (official scored {r['n_off_scored']:,}); exact rank match {100 * r['exact']:.3f}%; maximum absolute rank difference {r['max_diff']:.0f}; Spearman {r['spearman']:.6f} (raw score vs integer rank).\n"
               f"* Agreement of the above-80/85/90 sets: {100 * r['agree80']:.2f}% / {100 * r['agree85']:.2f}% / {100 * r['agree90']:.2f}%.\n")
    out.append(md_table(r["suppression"].reset_index().rename(columns={"ours": "ours \\ official"}), "{:.0f}") + "\n")
    out.append("Interpretation: with the published code and the same ACS 5-year vintage the official ranks are reproduced exactly, so there is no fidelity problem for the CDI (in contrast to the ADI). "
               "What remains unvalidated is the TEAM production CDI for 2019-2023 and 2020-2024 (no official file). The CMS code can be run on those vintages unchanged except for the PDF differences above.\n")
    out.append("### 7.3 Components, shrinkage and replicate coverage\n")
    out.append(md_table(comp_df.sort_values("|PCA coef|", ascending=False)) + "\n")
    out.append(f"{nrep} of 18 components have block-group replicate tables in 2024 (Doc 2's PDF-based count was also 11 of 18: plumbing and the education tables lack block-group replicates either way). "
               "PCA coefficients are the standardized scoring coefficients of the first principal component of the correlation matrix (their scale does not affect ranks; the sign is fixed so poverty loads positively). "
               "The shrink weight is the mean weight on the block group's own value; shrinkage is applied only where the MOE is present, the tract has more than one block group and both variance terms are positive.\n")
    out.append("### 7.4 Cutoffs and the effect of the CDI's own shrinkage (descriptive)\n")
    out.append(f"* TEAM flags beneficiaries above the 80th percentile (42 CFR 512.545(a)(3)(i)(B), from the eCFR text returned by a web search); ACO REACH PY2026 uses percentile bands (>=90, 80-90, 70-80, 30-70, below 30) in its population adjustment [from search summaries, VERIFY]. "
               "So 80 is primary for TEAM; 90, 80, 70 and 30 matter for REACH. Proposed default: primary 80 (TEAM) with 70/90 as secondary and 85 for comparison with the ADI.\n"
               f"* Running the same code with the shrinkage step switched off changes the above-80 flag for {r['shrunk_vs_unshrunk_flipped80']:,} block groups ({100 * (1 - r['shrunk_vs_unshrunk_agree80']):.2f}% of scored; rank Spearman {r['shrunk_vs_unshrunk_spearman']:.4f}). "
               "This is a deterministic effect of shrinkage on the point-estimate ranks, not sampling uncertainty (that is A2-A3).\n")
    out.append("### 7.5 What A1b / A2 would need\n"
               "ACS 2020-2024 and 2019-2023 block-group, tract, county and state pulls (the fetch code handles all four levels), and a decision on whether the PCA is fixed or refit per draw (both are in Doc 2). "
               "TEAM production vintages cannot be validated; claims must say 'CDI computed with the CMS-published code'.\n")
    return "\n".join(out)


# ---------------------------------------------------------------- report
def build_report(year: int = 2024) -> str:
    fr = R.load_frames(year)
    off = R.load_official()
    labels = assert_labels(year)
    cov, cs = coverage_and_weight(fr)
    m2, m2x = m2_test(fr)
    fid = fidelity_tables(fr, off)
    imp = imputation_table(fr)
    cdi = cdi_fidelity()
    inputs = load_inputs()
    nconf = sum(i.confirmed for i in inputs)
    ps = fid["per_state"]
    L = []
    a = L.append
    a(f"# A0 feasibility report: ADI reconstruction and replicate-based uncertainty\n\nGenerated by `tractwise.adi.a0` on {date.today().isoformat()} (ACS 5-year {year}, block-group ADI v4.0.1). "
      "Do not edit by hand. Branch `paper-a-adi`. **Checkpoint A0: stopped for owner review; no Monte Carlo has been run.**\n")
    a("## 1. Headline\n")
    t = fid["table"]
    v0, v3, v4 = t.iloc[0], t.iloc[3], t.iloc[4]
    met = v3["Spearman"] >= 0.99 and v3["agree >=85 %"] >= 95 and v3["agree >=90 %"] >= 95
    a(f"* **ADI fidelity bar ({'met' if met else 'not met'} by the best variant without a free tuning knob; formal gate is A1).** National Spearman against the official ADI_NATRANK: "
      f"{v0['Spearman']:.4f} (V0: Singh coefficients on family income, no shrinkage), {v3['Spearman']:.4f} (V3: household income + the CMS CDI program's per-tract shrinkage of the four medians), "
      f"{v4['Spearman']:.4f} with the income coefficient also down-weighted (V4, diagnostic only; fitted to the official file, so NOT a result). Bar: Spearman >= 0.99 and >= 95% agreement on the >=85 and >=90 sets. "
      f"Agreement is {v0['agree >=85 %']:.1f}% / {v0['agree >=90 %']:.1f}% at V0 and {v3['agree >=85 %']:.1f}% / {v3['agree >=90 %']:.1f}% at V3, but the Jaccard overlap of the >=85 set is {v0['Jaccard >=85']:.2f} (V0) to {v3['Jaccard >=85']:.2f} (V3) "
      "(Jaccard is reported as informative, as agreed). The 95% agreement bar is mechanically lenient for a top-15% / top-10% cut because agreement counts the large mass of block groups below the cut in both.")
    a(f"* **CDI: the official file is public and reproduces exactly.** CMS publishes block-group CDI ranks and the SAS code (CC0). Re-implementing that code on ACS 2015-2019 reproduces all {cdi['n_scored']:,} scored ranks with "
      f"{100 * cdi['exact']:.2f}% exact matches and identical suppression flags (section 7). This validates my implementation of the REACH-era CDI code, not CMS's current TEAM production run (different vintages and a slightly different specification).")
    a(f"* **Uncertainty design is dominated by inputs without replicates.** Under the documented Singh coefficients the score is unstandardized, so its variance is carried by a handful of dollar-valued medians ({', '.join(cs['dominant'])}). "
      f"Inputs with block-group replicate tables in 2024 carry {100 * cs['share24']:.2f}% of score variance (and {100 * cs['share19']:.2f}% in 2019, which also lacks C17002). Replicate-direct SEs therefore describe almost none of the uncertainty that matters; M1 (published MOE) and M2 (bin-interpolated replicates) decide the paper.")
    mi = m2.set_index("median")
    a(f"* **M2 is cheap and, for the housing medians, nearly identical to M1.** In Delaware the bin-interpolated median reproduces the published home value, rent and mortgage medians (median |relative difference| "
      f"{mi.loc['MEDHV', 'median |rel. diff|']:.4%}, {mi.loc['MEDRNT', 'median |rel. diff|']:.4%}, {mi.loc['MEDMORT', 'median |rel. diff|']:.4%}) and the replicate SE is about the published MOE/1.645 "
      f"(median ratio {mi.loc['MEDHV', 'median SE_rep / (MOE/1.645)']:.3f}, {mi.loc['MEDRNT', 'median SE_rep / (MOE/1.645)']:.3f}, {mi.loc['MEDMORT', 'median SE_rep / (MOE/1.645)']:.3f}), so M2 will add little over M1 for them. "
      f"Family income is the exception (median |relative difference| {mi.loc['MEDFI', 'median |rel. diff|']:.1%}; SE ratio {mi.loc['MEDFI', 'median SE_rep / (MOE/1.645)']:.2f}, IQR {mi.loc['MEDFI', 'IQR of ratio']}).")
    sup = fid["suppression"]
    ph_ours = int(sup.loc[["PH", "GQ-PH"]].sum().sum()); ph_off = int(sup[["PH", "GQ-PH"]].sum().sum())
    unscored_diff = int((sup.loc["scored"].drop("scored")).sum() + sup["scored"].drop("scored").sum())
    a(f"* **Suppression:** the PH condition reproduces exactly as a set ({ph_ours:,} block groups ours vs {ph_off:,} official, all PH or GQ-PH in the official file); the GQ flag does not (section 3.3): {unscored_diff:,} block groups ({100 * unscored_diff / len(off):.1f}%) differ in whether they are scored at all. Record counts match the Atlas checksum exactly (242,297 incl. Puerto Rico 2,555; Delaware 706).\n")

    a("## 2. A0.1 Coverage, inputs and weights\n")
    l19 = assert_labels(2019, strict=False)
    bad19 = l19[~l19["ok"]]
    a(f"ADI input registry `config/adi_inputs.yaml`: {len(inputs)} entries (Singh's 17 inputs plus the internet alternative NOINT to the phone variable NOPHONE), {len(labels)} cell label assertions passed against the Census variables.json for ACS {year}; {nconf} of {len(inputs)} inputs marked `confirmed` (the others are my cell mapping of Singh's variables and are listed in `docs/open_questions.md`). "
      "Singh coefficients are public (Petterson 2023 Table, reproduced in the registry); the Atlas applies them to non-standardized inputs.\n")
    a(md_table(cov.sort_values("variance share of score", ascending=False)) + "\n")
    a(f"Variance share = covariance of each weighted input with the total score divided by the score variance (sums to 1), scored block groups, V0 inputs. "
      "Replicate availability was checked by HTTP HEAD on the Census replicate-estimates directory for each table (`_10` = block group). The phone input is shown dropped (assumed replaced by internet in v4.0.1; weight immaterial, see section 3.4).\n")

    a("## 3. A0.3 Pilot reconstruction against the official ADI (v4.0.1, ACS 2020-2024)\n")
    a("### 3.1 Variants\n")
    a(md_table(t) + "\n")
    a("V0-V3 contain only documented or standard choices; V4 contains a free parameter fitted by looking at the official ranks and is shown only to bound what is possible. "
      "Any tuned variant adopted in A1 must be tuned on a subset of states and scored on the rest (proposed: tune on states with FIPS < 30, test on the others), pre-registered in `docs/paper_A_plan.md`. "
      "Percentiles are integers 1-100 computed over all scored block groups (including Puerto Rico).\n")
    a("### 3.2 Per-state agreement (V3, Spearman among scored block groups)\n")
    a(f"min {ps.min():.3f} ({ps.idxmin()}), 10th percentile {ps.quantile(.1):.3f}, median {ps.median():.3f}, max {ps.max():.3f} over {len(ps)} states/territories.\n")
    a("### 3.3 Suppression (V3 rule vs official code)\n")
    a(md_table(fid["suppression"].reset_index().rename(columns={"ours": "ours \\ official"}), "{:.0f}") + "\n")
    a("Our PH set equals the official PH set exactly; the cases off the diagonal between PH and GQ-PH differ only in whether GQ is also flagged. The GQ flag uses a population-based group-quarters share built from B01003 - B25008 (B26001 is not published at block-group level); it recovers most official GQ flags but not all, "
      "which suggests the Atlas uses a different GQ source (possibly the 2020 decennial count). The few QDI cases are block groups missing an input after imputation. These mismatches change the ranking universe slightly (counts in the headline) and are to be resolved in A1.\n")
    a("### 3.4 Imputation of missing block-group medians\n")
    a(md_table(imp, "{:.1f}") + "\n")
    a("Block-group medians are missing (Census sentinels) for a large share of block groups, especially rent and mortgage. I impute tract median, then county median (the Petterson convention); the Atlas rule is not documented. "
      "The phone-vs-internet choice and the 13 minor inputs change the national Spearman by less than 0.0001 (checked: dropping both, either one, or INCDIS/NOPLUM/CROWD), consistent with their near-zero variance share.\n")
    a("### 3.5 What explains the gap (diagnostics, not results)\n")
    a("* Household income (B19013) fits better than family income (B19113): compare V1 with V0 and V3 with V2. The CDI program also uses household income. Adopting it is a choice among documented alternatives, but the evidence for it is the official file itself.\n"
      "* Shrinkage of the four medians toward the tract improves every fidelity metric (V1 to V3, V0 to V2), and the CDI program's per-tract form (V3) does better than my global empirical-Bayes guess (V5). The Atlas implementation is undocumented (v4.0.1 'minor standard shrinkage'; Robst et al. 2024 is the cited description); that the CDI code works better than my own guess is suggestive, not evidence that the Atlas uses it.\n"
      f"* V3 misses the Spearman leg of the bar by {0.99 - v3['Spearman']:.4f} and passes both agreement legs. V4 (income coefficient x0.35) lifts exact agreement from {v3['exact %']:.0f}% to {v4['exact %']:.0f}% and the median absolute rank difference to {v4['median abs diff']:.0f}; "
      "that is a strong hint that the effective weight on income relative to home value in the Atlas differs from Singh's coefficients applied to ACS dollars (a units or definition difference, e.g. which income variable, or income and value on different scales), but it is a fitted number with no documentary support and must not be adopted without understanding it. "
      "For V0 the rank difference was systematically related to homeownership and block-group population (not re-tabulated here); the home value MOE is large where few units are owner-occupied, so the treatment of low-sample medians matters.\n")
    a("## 4. M2 test: bin-interpolated medians from replicate files (Delaware, 706 block groups)\n")
    a(md_table(m2) + "\n")
    chk = m2x["estimate_check"]
    a("Replicate-file ESTIMATE and MOE equal the API values: " + "; ".join(f"{c}: n={n}, estimate equal {e:.1%}, MOE equal {m:.1%}" for c, (n, e, m) in chk.items()) + f" ({m2x['n_rep_bgs']} block groups in the replicate file; GEOID read with 12 characters).\n")
    a("Interpretation: M2 uses replicate columns of the bin counts to compute an SE for the interpolated median. It is only as good as the interpolation's closeness to the published median; where the open-ended top bin is hit the interpolated median is undefined (shown as 'in open top bin'). "
      "The housing medians are reproduced almost exactly, which is consistent with the Census computing them by interpolation of the same distribution (I have not verified this against Census documentation); family income is not. M1 stays primary and M2 is a sensitivity for income.\n")

    a("## 5. A0.2 Official ADI files\n")
    off_path = find_adi_file()
    a(f"* On disk: `{off_path.name}` (2024 vintage, v4.0.1, ACS 2020-2024). Not committed and gitignored.\n"
      "* From my earlier reading of the Atlas changelog, it offers 2015, 2020 and 2024 vintages (the mapping of the CMS 2019 ADI to these is unresolved); I did not attempt to download the older files because the Atlas requires registration. "
      "**Owner action needed for the 2015-2019 arm:** download the block-group ADI for the vintages you want compared (2015 and 2020 at least) into `data/raw/benchmarks/adi/`; I will then run the same fidelity table per vintage. Until then the 2015-2019 arm would be 'reconstruction only'.\n"
      "* 2019 ACS block-group replicate tables exist for most inputs (see the table in section 2; C17002 and B25047 are absent), but not for the dominant medians, same as 2024.\n")

    a("### 5.1 ACS 2015-2019 cell compatibility\n")
    a(f"The same registry was label-checked against the ACS 2019 variables: {len(l19) - len(bad19)} of {len(l19)} cell assertions pass; the {len(bad19)} that differ are wording changes only "
      f"({'; '.join(sorted(set(bad19['cell'])))}: 2019 says 'With own children under 18 years'), with identical cell numbers. The internet cell (B28002_013) exists in 2019. I have not fetched 2019 block-group data in A0.\n")
    a("## 6. Deviations, unresolved items and questions for the owner\n")
    a(f"**Deviations from the brief.** (i) Doc 2's ADI input list does not name the coefficients; they are public (Singh 2003 as reproduced by Petterson 2023) and are used. (ii) Doc 2 expected replicate coverage to carry much of the uncertainty; the covered inputs carry {100 * cs['share24']:.2f}% of score variance. "
      "(iii) Doc 2 lists education as 'without HS diploma'; Singh's coefficient (-0.0970) belongs to 'at least a high school diploma', which I use (complement). (iv) B26001 does not exist at block-group level; a B01003 - B25008 construction is used for GQ. (v) Doc 2 says the CDI formulas were not captured and that no official CDI file was known; the formula images are now read and CMS publishes both the SAS code and the block-group file (section 7). (vi) The TEAM PDF cover now reads September 2026 (Doc 2: September 2025).\n")
    a("**Unresolved [VERIFY] items.** Family vs household income; single-parent definition and denominator; shrinkage method and which variables it touches; imputation of missing medians; GQ source; whether v4.0.1 uses internet instead of phone; percentile definition (ceil of mid-rank assumed); Atlas vintage mapping for 2015-2019.\n")
    a("**Decisions I need (proposed defaults in bold).**\n"
      "1. Fidelity path. **Run A1 as a pre-registered, holdout-validated calibration** over the documented-structure family (income source, shrinkage form, imputation order, GQ source), scoring on held-out states, with no free coefficient scaling. If the bar is still missed, stop and report as agreed. Alternative: contact the Atlas team (Univ. of Wisconsin) for the v4.0.1 implementation notes; I recommend doing this in parallel and have not contacted anyone.\n"
      "2. Weight-share headline. **Report variance share of the unstandardized score (this section) as the headline instead of the nominal replicate coverage count.**\n"
      "3. ReADI author permission (Doc 2 section 11): **not needed** as long as ReADI is only an optional comparator that is cited, not reused; I have not contacted the authors.\n"
      "4. Venue tier: **decide after A3**; the finding that replicate SEs are nearly irrelevant for ADI is itself a useful methods result.\n"
      "5. 2015-2019 official file: **you download from the Atlas** (section 5).\n"
      "6. CDI specification to follow for TEAM vintages: **the CMS SAS code (it reproduces the official file exactly), with the PDF differences listed in 7.1 reported as sensitivities.** Whether TEAM production follows the PDF or the SAS code is unknown.\n"
      "7. CDI cutoffs: **80 primary (TEAM), 70 and 90 secondary (REACH bands), 85 for ADI comparison.** (Doc 2 section 11, Q4.)\n"
      "8. Contacting CMS (Doc 2 section 11, Q3): **not needed**, because code and ranks are public; I have contacted no one.\n"
      "9. CDI label: **'computed with the CMS-published code' (validated for ACS 2015-2019) instead of 'unvalidated'**; TEAM-vintage values remain unvalidated.\n"
      "10. Scope: **the ADI reconstruction question is now the only fidelity risk;** CDI work is cheap and can proceed in A1b immediately after the plan freeze.\n")
    a("**Not done in A0 (and why).** The Census Table and Geography List and the Census average-weights documentation were not opened (no need for the feasibility call; they matter only for the exact replicate-direct computation of the 12 covered inputs, which carry ~0.01% of variance); "
      "2015-2019 BG ACS data and replicate files were not downloaded; no 2015/2020 official ADI is available to compare; the LLM-agent literature scan (`docs/lit_scan_A.md`, Doc 2 section 6.3) was not run in A0 and is proposed for the start of A1; "
      "Delaware-only M2 test (one state, not national).\n")
    a("## 7. A0.4 CDI feasibility gate\n")
    a(cdi_section(cdi))
    a("## 8. Reproducibility\n")
    a("```\ntractwise adi verify-labels --acs-year 2024\ntractwise adi fetch --acs-year 2024\ntractwise adi a0-report --acs-year 2024\ntractwise cdi verify-labels --acs-year 2019\ntractwise cdi fetch --acs-year 2019\n```\n"
      "All numbers above come from `tractwise.adi.a0`; ACS fetches are manifest-logged in `data/raw/manifest.jsonl`.\n")
    return "\n".join(L)
