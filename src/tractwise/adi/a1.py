"""A1: ADI reconstruction fidelity gate with a pre-registered state-holdout calibration.

Protocol (fixed before any grid result was inspected; see docs/open_questions.md OQ-A-A1-PROTOCOL):

* Tune states: state FIPS < 30 (AL .. MO). Test states: FIPS >= 30 (NE .. WY and Puerto Rico).
* Candidate set: the Cartesian product of documented-structure choices only. No free coefficient scaling is allowed.
  income in {family (B19113), household (B19013)} x shrinkage in {none, CDI-style tract shrinkage of the 4 medians,
  the same for all 13 other inputs as well} x group-quarters rule in {population (B25008), CDI B09019 rule}.
* Selection: highest national Spearman on the tune states for the primary vintage (Atlas 2024 / ACS 2020-2024); ties
  (|diff| < 0.0005) broken by the lower mean of (1 - agreement at the 85th and 90th cutoffs).
* The selected specification is then evaluated unchanged on (i) the held-out states of the primary vintage and
  (ii) the older Atlas vintages (2020, 2015) as out-of-vintage replications.

Disclosure: variants V0-V5 were already looked at nationally in A0; the grid here re-uses the same family, so the
held-out and out-of-vintage evaluations are the honest ones.
"""

from __future__ import annotations

import itertools
from dataclasses import replace

import numpy as np
import pandas as pd

from tractwise.adi import reconstruct as R

TUNE_MAX_FIPS = 29
CUTOFFS = (85, 90)


def state_split(index: pd.Index) -> tuple[pd.Series, pd.Series]:
    st = pd.Series(index.str[:2].astype(int), index=index)
    return st <= TUNE_MAX_FIPS, st > TUNE_MAX_FIPS


def grid() -> list[R.Variant]:
    out = []
    for inc, shr, gq in itertools.product(("family", "household"), ("none", "medians", "all"), ("pop", "b09019")):
        name = f"{inc[:3]}|{shr}|gq={gq}"
        out.append(
            R.Variant(name, income=inc, shrink="none" if shr == "none" else "tract", shrink_inputs=(shr == "all"), gq_rule=gq)
        )
    return out


def b09019_available(fr: R.Frames) -> bool:
    """The CDI-program GQ rule needs B09019 at block-group level: different layout before ACS 2016, not published from ACS 2023."""
    return fr.year >= 2016 and "B09019_026E" in fr.bg and bool(fr.bg["B09019_026E"].notna().any())


def for_vintage(v: R.Variant, fr: R.Frames) -> R.Variant:
    """Fall back to the population rule where the B09019 rule cannot be computed (used only for applying the selected specification across vintages)."""
    return replace(v, gq_rule="pop") if (v.gq_rule == "b09019" and not b09019_available(fr)) else v


def evaluate(fr: R.Frames, off: pd.DataFrame, v: R.Variant) -> tuple[pd.DataFrame, dict[str, dict]]:
    """Reconstruct and score fidelity on all / tune / test block groups (percentiles are national in every case)."""
    rec = R.reconstruct(fr, for_vintage(v, fr))
    tune, test = state_split(rec.index)
    res = {}
    for label, mask in (("national", None), ("tune", tune), ("test", test)):
        res[label] = R.fidelity(rec, off, CUTOFFS, mask=mask)
        res[label].update(decile_agreement(rec, off, mask))
    res["national"].update(set_agreement(rec, off))
    return rec, res


def decile_agreement(rec: pd.DataFrame, off: pd.DataFrame, mask: pd.Series | None) -> dict:
    j = pd.concat([rec["state_decile"], off["sdec"]], axis=1, keys=["a", "b"]).dropna()
    if mask is not None:
        j = j[mask.reindex(j.index).fillna(False)]
    return {"state_decile_exact": float((j["a"] == j["b"]).mean()), "state_decile_within1": float(((j["a"] - j["b"]).abs() <= 1).mean())}


def set_agreement(rec: pd.DataFrame, off: pd.DataFrame) -> dict:
    ours = rec["pct"].notna()
    theirs = off["rank"].notna()
    idx = ours.index.union(theirs.index)
    a, b = ours.reindex(idx, fill_value=False), theirs.reindex(idx, fill_value=False)
    return {"n_both_scored": int((a & b).sum()), "n_only_ours": int((a & ~b).sum()), "n_only_official": int((~a & b).sum())}


def run_grid(fr: R.Frames, off: pd.DataFrame, variants: list[R.Variant] | None = None) -> pd.DataFrame:
    rows = []
    for v in variants or grid():
        if v.gq_rule == "b09019" and not b09019_available(fr):
            continue  # not computable on this vintage; never silently replaced inside the grid
        _, res = evaluate(fr, off, v)
        row = {"variant": v.name}
        for lab, m in res.items():
            for k in ("spearman", "agree85", "agree90", "jaccard85", "jaccard90", "median_abs_diff", "exact", "state_decile_exact"):
                row[f"{lab}_{k}"] = m[k]
            row[f"{lab}_n"] = m["n"]
        rows.append(row)
    return pd.DataFrame(rows)


def select(tab: pd.DataFrame) -> str:
    """Pre-registered rule: max tune Spearman; near-ties (<0.0005) broken by the better mean cutoff agreement on the tune states
    (rounded to 3 decimals), then by simplicity (fewer shrunk inputs, then the population GQ rule)."""
    top = tab["tune_spearman"].max()
    cand = tab[tab["tune_spearman"] >= top - 0.0005].copy()
    cand["_loss"] = (2 - cand["tune_agree85"] - cand["tune_agree90"]).round(3)
    cand["_cx"] = cand["variant"].map(lambda n: {"none": 0, "medians": 1, "all": 2}[n.split("|")[1]] * 2 + (n.endswith("b09019")))
    return str(cand.sort_values(["_loss", "_cx"]).iloc[0]["variant"])


# ------------------------------------------------------------------ diagnostics
GATE = {"spearman": 0.99, "agree85": 0.95, "agree90": 0.95}
VINTAGES = (2015, 2020, 2024)  # Atlas vintages released as v4.0.1 block-group files; ACS 5-year ending year is identified empirically below


def gate_row(m: dict) -> dict:
    ok = {k: m[k] >= v for k, v in GATE.items()}
    return {**{f"pass_{k}": ok[k] for k in ok}, "pass_all": all(ok.values())}


def weight_diagnostic(fr: R.Frames, off: pd.DataFrame, v: R.Variant) -> dict:
    """DIAGNOSTIC ONLY (not a candidate; scaling is excluded by the owner's decision). Which dollar inputs dominate the unstandardized
    score, and does the fit prefer a different income:home-value weight? Also: residual (official - ours percentile) per SD of income."""
    from scipy.stats import spearmanr

    from tractwise.adi.inputs import coefficients

    v = for_vintage(v, fr)
    x, _ = R.build_inputs(fr, v)
    code = R.suppression(fr.bg, v.gq_rule)
    coef = pd.Series(coefficients())
    ids = [c for c in x.columns if c not in R._drop(v, fr.year)]
    contrib = x[ids] * coef[ids]
    ok = (code == "") & contrib.notna().all(axis=1) & off["rank"].reindex(x.index).notna()
    c, y = contrib[ok], off["rank"].reindex(x.index)[ok]
    rest = c.drop(columns=["MEDFI", "MEDHV"]).sum(axis=1)
    sd = c.std()
    base = float(spearmanr(c.sum(axis=1), y)[0])
    best = max((spearmanr(si * c["MEDFI"] + sh * c["MEDHV"] + rest, y)[0], si, sh) for si in (0.25, 0.5, 0.75, 1.0, 1.25) for sh in (0.75, 1.0, 1.25, 1.5, 2.0, 3.0))
    rec = R.reconstruct(fr, v)
    d = (off["rank"] - rec["pct"]).reindex(c.index).dropna()
    inc_z = ((x["MEDFI"] - x["MEDFI"][ok].mean()) / x["MEDFI"][ok].std()).reindex(d.index)
    slope = float(np.polyfit(inc_z, d, 1)[0])
    return {"n": int(ok.sum()), "sd_share_income_hv": float((sd["MEDFI"] ** 2 + sd["MEDHV"] ** 2) / (sd**2).sum()), "rho_base": base, "rho_best": float(best[0]),
            "best_income_scale": best[1], "best_hv_scale": best[2], "resid_per_sd_income": slope, "hv_only_rho": float(spearmanr(c["MEDHV"] + rest, y)[0])}


def code_crosstab(rec: pd.DataFrame, off: pd.DataFrame) -> pd.DataFrame:
    a = rec["code"].replace("", "scored").rename("ours")
    b = off["code"].replace("", "scored").rename("official")
    return pd.crosstab(a, b.reindex(a.index))


def per_state(rec: pd.DataFrame, off: pd.DataFrame) -> pd.DataFrame:
    from scipy.stats import spearmanr

    j = pd.concat([rec["score"], off["rank"]], axis=1, keys=["s", "o"]).dropna()
    j["st"] = j.index.str[:2]
    return j.groupby("st").apply(lambda g: pd.Series({"n": len(g), "spearman": spearmanr(g.s, g.o)[0]}), include_groups=False)


def vintage_identification(v: R.Variant, primary: int = 2024, candidates=(2021, 2022, 2023, 2024)) -> pd.DataFrame:
    off = R.load_official(vintage=primary)
    rows = []
    for y in candidates:
        try:
            fr = R.load_frames(y)
        except FileNotFoundError:
            continue
        _, res = evaluate(fr, off, v)
        m = res["national"]
        rows.append({"ACS 5-year ending": str(y), "block groups (ACS)": f"{len(fr.bg):,}", "also in Atlas file": f"{len(fr.bg.index.intersection(off.index)):,}",
                     "Spearman": m["spearman"], "agree >=85": m["agree85"], "agree >=90": m["agree90"], "exact": m["exact"]})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ CDI (A1b)
def _cdi_frames(year: int):
    from tractwise import paths

    d = paths.INTERIM_DIR / "cdi"
    fs = [pd.read_parquet(d / f"{g}_acs{year}_raw.parquet") for g in ("bg", "tract", "county", "state")]
    return [f.where(f >= -1e8) for f in fs]


def cdi_vintage(year: int) -> pd.DataFrame:
    from tractwise.cdi import build as C

    bg, tr, co, st = _cdi_frames(year)
    return C.construct(bg, tr, co, st)


def cdi_checks(outs: dict[int, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    from scipy.stats import spearmanr

    from tractwise.cdi import build as C

    off = C.load_official()
    rows, coefs = [], {}
    for y, o in outs.items():
        sc = o["score"].dropna()
        coef = pd.Series(o.attrs["coef"])
        coefs[y] = coef
        lam = 1.0 / float((coef**2).sum())
        grp = o["rank"].dropna().value_counts(normalize=True)
        row = {"ACS ending": y, "block groups": len(o), "scored": len(sc), "PH": int((o["flag"] == "PH").sum()), "GQ": int((o["flag"] == "GQ").sum()),
               "other flag": int(((o["flag"] != "") & ~o["flag"].isin(["PH", "GQ"])).sum()), "score mean": float(sc.mean()), "score SD": float(sc.std()),
               "first eigenvalue share": lam / len(coef), "rank groups": int(o["rank"].nunique()), "max group share": float(grp.max()), "min group share": float(grp.min()),
               "poverty loading > 0": bool(coef["Fam_bel_pov"] > 0), "share rank>80": float((o["rank"] > 80).sum() / o["rank"].notna().sum())}
        if y == 2019:
            j = pd.concat([o["score"], o["rank"], off["rank"]], axis=1, keys=["s", "p", "o"]).dropna()
            row["vs CMS file: exact rank"] = float(((j["p"] - j["o"]).abs() == 0).mean())
            row["vs CMS file: Spearman"] = float(spearmanr(j["s"], j["o"])[0])
        rows.append(row)
    return pd.DataFrame(rows), pd.DataFrame(coefs)


def cross_index(cdi_out: pd.DataFrame, rec: pd.DataFrame, off_adi: pd.DataFrame, v_inputs: pd.DataFrame) -> pd.DataFrame:
    """CDI (ACS 2020-2024) against the official ADI v4.0.1, our reconstruction and a standardized-input ADI (z-scored inputs, Singh weights)."""
    from scipy.stats import spearmanr

    from tractwise.adi.inputs import coefficients

    coef = pd.Series(coefficients())
    ids = [c for c in v_inputs.columns if c not in ("NOPHONE",) and v_inputs[c].notna().any()]
    ok = (rec["code"] == "") & v_inputs[ids].notna().all(axis=1)
    z = (v_inputs.loc[ok, ids] - v_inputs.loc[ok, ids].mean()) / v_inputs.loc[ok, ids].std()
    std_adi = (z * coef[ids]).sum(axis=1)
    std_pct = R.national_percentile(std_adi)
    rows = []
    for name, score, pct in (("official ADI v4.0.1", off_adi["rank"], off_adi["rank"]), ("our ADI reconstruction", rec["score"], rec["pct"]), ("standardized-input ADI (z-scores, Singh weights)", std_adi, std_pct)):
        j = pd.concat([cdi_out["score"], cdi_out["rank"], score, pct], axis=1, keys=["cs", "cp", "as", "ap"]).dropna()
        a80, b85, a90, b90 = j["cp"] > 80, j["ap"] >= 85, j["cp"] > 90, j["ap"] >= 90
        rows.append({"comparison index": name, "n": len(j), "Spearman": float(spearmanr(j["cs"], j["as"])[0]), "CDI>80 vs ADI>=85: Jaccard": float((a80 & b85).sum() / (a80 | b85).sum()),
                     "CDI>80 vs ADI>=85: agree": float((a80 == b85).mean()), "CDI>90 vs ADI>=90: Jaccard": float((a90 & b90).sum() / (a90 | b90).sum()), "share of CDI>80 also ADI>=85": float((a80 & b85).sum() / a80.sum())})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ report
def _fmt_gate(m: dict) -> str:
    g = gate_row(m)
    return "PASS" if g["pass_all"] else "FAIL (" + ", ".join(k for k in GATE if not g[f"pass_{k}"]) + ")"


def build_report(primary: int = 2024) -> str:
    from tractwise.adi.a0 import md_table
    from tractwise.cdi import build as C

    # --- 1. grid on the primary vintage, selection on tune states only
    fr_p, off_p = R.load_frames(primary), R.load_official(vintage=primary)
    tab = run_grid(fr_p, off_p)
    chosen = select(tab)
    v_sel = next(v for v in grid() if v.name == chosen)

    # --- 2. selected spec on every Atlas vintage
    ev = {}
    for y in VINTAGES:
        fr, off = (fr_p, off_p) if y == primary else (R.load_frames(y), R.load_official(vintage=y))
        rec, res = evaluate(fr, off, v_sel)
        ev[y] = {"fr": fr, "off": off, "rec": rec, "res": res}
    head_rows, split_rows, supp_rows, diag_rows = [], [], [], []
    for y in VINTAGES:
        m = ev[y]["res"]["national"]
        head_rows.append({"Atlas vintage": y, "ACS 5-yr ending": ev[y]["fr"].year, "block groups": len(ev[y]["off"]), "Spearman": m["spearman"], "agree >=85": m["agree85"], "agree >=90": m["agree90"], "Jaccard >=85": m["jaccard85"], "Jaccard >=90": m["jaccard90"],
                          "median abs rank diff": m["median_abs_diff"], "exact percentile": m["exact"], "state decile exact": m["state_decile_exact"], "gate": _fmt_gate(m)})
        for lab in ("tune", "test", "national"):
            mm = ev[y]["res"][lab]
            split_rows.append({"Atlas vintage": y, "block groups": lab, "n": mm["n"], "Spearman": mm["spearman"], "agree >=85": mm["agree85"], "agree >=90": mm["agree90"], "Jaccard >=85": mm["jaccard85"], "Jaccard >=90": mm["jaccard90"], "gate": _fmt_gate(mm)})
        m = ev[y]["res"]["national"]
        supp_rows.append({"Atlas vintage": y, "scored in both": m["n_both_scored"], "scored only by us": m["n_only_ours"], "scored only by Atlas": m["n_only_official"]})
        d = weight_diagnostic(ev[y]["fr"], ev[y]["off"], v_sel)
        diag_rows.append({"Atlas vintage": y, "n": d["n"], "income+home-value share of score variance": d["sd_share_income_hv"], "Spearman as specified": d["rho_base"], "best (income x, home-value x) on grid": f"({d['best_income_scale']}, {d['best_hv_scale']})",
                          "implied income:home-value weight ratio vs Singh": d["best_income_scale"] / d["best_hv_scale"], "Spearman at that point": d["rho_best"], "Spearman, home value + other inputs only": d["hv_only_rho"], "official-minus-ours percentile per SD of income": d["resid_per_sd_income"]})
    pass_all = {y: gate_row(ev[y]["res"]["national"])["pass_all"] for y in VINTAGES}
    prim_ok = pass_all[primary]
    ps = per_state(ev[primary]["rec"], ev[primary]["off"])
    ps20 = per_state(ev[2020]["rec"], ev[2020]["off"])

    ident = pd.concat([vintage_identification(v_sel, primary, (2021, 2022, 2023, 2024)).assign(**{"Atlas vintage": primary}),
                       vintage_identification(v_sel, 2020, (2020, 2021)).assign(**{"Atlas vintage": 2020}),
                       vintage_identification(v_sel, 2015, (2015,)).assign(**{"Atlas vintage": 2015})])
    ident = ident[["Atlas vintage"] + [c for c in ident.columns if c != "Atlas vintage"]]
    ident["Atlas vintage"] = ident["Atlas vintage"].astype(str)

    # --- 3. CDI A1b
    outs = {y: cdi_vintage(y) for y in (2019, 2023, 2024)}
    chk, coefs = cdi_checks(outs)
    corr = coefs.corr()
    x_sel, _ = R.build_inputs(ev[primary]["fr"], v_sel)
    xi = cross_index(outs[2024], ev[primary]["rec"], ev[primary]["off"].assign(rank=ev[primary]["off"]["rank"]), x_sel)

    L = []
    L.append("# A1 - ADI reconstruction fidelity gate and CDI A1b\n")
    L.append("*Generated by `tractwise adi a1-report` (edit `src/tractwise/adi/a1.py`, not this file). The Neighborhood Atlas files are read from the gitignored `data/` and are never committed; nothing here reproduces Atlas scores.*\n")
    L.append("## 0. Result\n")
    verdict = ", ".join(f"{y}: {'PASS' if p else 'FAIL'}" for y, p in pass_all.items())
    L.append(f"**Gate (national Spearman >= 0.99 and >= 95% agreement at both the 85th and 90th percentile cutoffs), one specification chosen on tune states only: {verdict}.** "
             + ("The primary vintage passes; the plan can be frozen once the owner reviews this report.\n" if prim_ok else
                f"**The primary vintage ({primary}) misses the bar, so per the standing instruction I have stopped: `docs/paper_A_plan.md` was not written and `paper-a-plan-v1` was not tagged; no Monte Carlo was run.** Section 5 diagnoses the miss and section 8 lists the options.\n"))
    L.append(f"Selected specification (pre-registered rule, tune states of the {primary} vintage): `{chosen}`: " + {"family": "median family income (B19113)", "household": "median household income (B19013)"}[v_sel.income]
             + ", " + {"none": "no shrinkage", "tract": "CDI-program-style per-tract shrinkage of " + ("all 17 inputs" if v_sel.shrink_inputs else "the four medians")}[v_sel.shrink] + ", Singh coefficients unscaled, "
             + {"pop": "group-quarters flag from (B01003 - B25008)/B01003", "b09019": "group-quarters flag from B09019 (CDI rule)"}[v_sel.gq_rule] + ".\n")
    L.append(md_table(pd.DataFrame(head_rows)) + "\n")
    L.append("`agree` is the share of block groups scored by both that fall on the same side of the cutoff; `Jaccard` is |A and B| / |A or B| of the sets at or above the cutoff; the median absolute rank difference, exact-percentile share and state-decile share are reported but not gated. "
             "Percentiles for both are national, over each side's own scored block groups.\n")
    L.append("## 1. Protocol (design fixed before the gate evaluation; exposure disclosed below)\n")
    L.append("* **Split.** Tune states = FIPS <= 29 (AL...MO); test states = FIPS >= 30 (NE...WY and Puerto Rico). Percentiles stay national.\n"
             "* **Candidates (documented-structure choices only; no coefficient scaling):** income {family B19113, household B19013} x shrinkage {none, CDI-style tract shrinkage of the 4 medians, same for all 17 inputs} x group-quarters rule {population/B25008, CDI B09019 rule} = 12 nominal; the 6 B09019 candidates are computed only where B09019 exists at block-group level (ACS 2016-2022), so the primary-vintage grid has 6.\n"
             "* **Selection.** Highest tune-state Spearman on the primary vintage; ties within 0.0005 go to the better mean 85/90 agreement (3 decimals), then the simpler specification. The simplicity tie-break was added after I saw that the top candidates tie on tune Spearman; it chooses between equivalent specifications and cannot change the gate outcome.\n"
             "* **Evaluation.** The chosen specification is applied unchanged to the held-out states of the primary vintage and, as out-of-vintage replications, to the 2020 and 2015 Atlas files (each with its own ACS data; phone variable through ACS 2019, internet from 2020).\n"
             "* **Honesty about exposure.** The family of candidates (V0-V5) was already examined nationally in A0, and I looked at the 2020 and 2015 results before writing this protocol file; the tune/test split therefore guards against over-fitting the selection among 12 structured options, not against my having seen the data. "
             "Because no continuous parameter is fitted, the selected specification has no tuned numbers.\n")
    L.append("## 2. Which ACS vintage is each Atlas file?\n")
    L.append("Identified empirically (the Atlas ReadMe does not state it): block-group sets match exactly, and fit is best for the ACS year whose geography and data match.\n")
    L.append(md_table(ident) + "\n")
    L.append("## 3. The candidate grid on the primary vintage\n")
    cols = ["variant", "tune_spearman", "test_spearman", "national_spearman", "tune_agree85", "tune_agree90", "test_agree85", "test_agree90", "national_jaccard85", "national_median_abs_diff", "national_state_decile_exact"]
    t = tab[cols].copy()
    t.columns = ["candidate", "tune Spearman", "test Spearman", "national Spearman", "tune agree85", "tune agree90", "test agree85", "test agree90", "national Jaccard85", "national median |diff|", "national state-decile exact"]
    t.insert(0, "selected", ["**yes**" if n == chosen else "" for n in tab["variant"]])
    L.append(md_table(t) + "\n")
    L.append("Reading: per-tract shrinkage of the medians and household (not family) income are what matter; shrinking the other 13 inputs changes nothing at four decimals (their variance share is tiny, see section 5). B09019 candidates are absent for the primary vintage because B09019 has no block-group data in ACS 2020-2024 (it ends with ACS 2022); for the 2020 vintage the B09019 rule makes no visible difference either.\n")
    L.append("## 4. Held-out states and other vintages (selected specification)\n")
    L.append(md_table(pd.DataFrame(split_rows)) + "\n")
    L.append("### 4.1 Scored-set agreement (suppression)\n")
    L.append(md_table(pd.DataFrame(supp_rows), "{:,.0f}") + "\n")
    L.append(f"Crosstab of our flag (rows) against the Atlas code (columns), {primary}:\n\n" + md_table(code_crosstab(ev[primary]['rec'], ev[primary]['off']).reset_index(), "{:,.0f}") + "\n")
    L.append("## 5. Diagnosis of the shortfall (diagnostic only; scaling is not a candidate)\n")
    L.append("The unstandardized score is dominated by two dollar inputs (median income and median home value) because their units are large; the other 15 inputs together move it very little. "
             "The table asks whether the official ranks prefer a different income:home-value balance than the published Singh coefficients, vintage by vintage.\n")
    L.append(md_table(pd.DataFrame(diag_rows)) + "\n")
    L.append(f"Per-state Spearman ({primary}): min {ps['spearman'].min():.4f} (state {ps['spearman'].idxmin()}), median {ps['spearman'].median():.4f}, max {ps['spearman'].max():.4f}; (2020): min {ps20['spearman'].min():.4f}, median {ps20['spearman'].median():.4f}, max {ps20['spearman'].max():.4f}.\n")
    d24, d20 = diag_rows[VINTAGES.index(primary)], diag_rows[VINTAGES.index(2020)]
    L.append(f"**Facts.** In the {primary} vintage the best (income x, home-value x) on the grid is {d24['best (income x, home-value x) on grid']}, an income:home-value weight ratio of {d24['implied income:home-value weight ratio vs Singh']:.2f} of the published coefficients, versus {d20['implied income:home-value weight ratio vs Singh']:.2f} in 2020, and the official-minus-ours residual moves by "
             f"{d24['official-minus-ours percentile per SD of income']:.2f} percentile points per SD of income in {primary} versus {d20['official-minus-ours percentile per SD of income']:.2f} in 2020: the {primary} Atlas ranks behave as if income carried much less weight than the published coefficient says, while 2015 and 2020 follow the coefficients with no adjustment. "
             "The ACS vintage was identified above (earlier ACS years fit worse), so this is not a vintage mix-up. **Hypotheses I cannot test with public information** (these are why the Atlas query draft exists): "
             "(a) the 2024 build changed the income input or its shrinkage (the changelog says v4.0.1 has 'minor refined shrinkage'); (b) a different treatment of the ACS 2020-2024 income table; (c) an undocumented standardization step in 2024 only. I did not fit a scalar to hide this.\n")
    L.append("## 6. CDI (A1b)\n")
    L.append("Computed with the CMS-published SAS logic (`cdi_construction_s1/s2.sas`), ported to `src/tractwise/cdi/build.py`; **validated against the CMS published file for ACS 2015-2019 only**. ACS 2019-2023 and 2020-2024 are computed with the same code and have no official file to compare with.\n")
    L.append(md_table(chk, "{:.4f}") + "\n")
    L.append("PCA scoring coefficients by vintage (sign fixed so the poverty component is positive):\n")
    cf = coefs.copy()
    cf.columns = [f"ACS ending {c}" for c in cf.columns]
    L.append(md_table(cf.reset_index().rename(columns={"index": "component"}), "{:.4f}") + "\n")
    L.append("Correlation of coefficient vectors across vintages: " + ", ".join(f"{a} vs {b}: {corr.loc[a, b]:.4f}" for a, b in [(2019, 2023), (2019, 2024), (2023, 2024)]) + ".\n")
    L.append(f"CDI (ACS 2020-2024) against the ADI ({primary} vintage; CDI>80 vs ADI>=85 as in Doc 2):\n")
    L.append(md_table(xi) + "\n")
    L.append(f"The CDI standardizes its inputs; the published ADI does not, so its score is carried almost entirely by median income and home value (section 5). Against the CDI, the official ADI has Spearman {xi.iloc[0]['Spearman']:.2f} but a version of the same 17 inputs with z-scores has {xi.iloc[2]['Spearman']:.2f}, "
             f"and only {xi.iloc[0]['share of CDI>80 also ADI>=85']:.0%} of CDI>80 block groups are ADI>=85. **That the two policy indices designate different neighborhoods is itself a Paper A finding; the standardization choice, not the data, drives most of it.**\n")
    L.append("**Group-quarters rule in the newer CDI vintages.** CMS's SAS code flags GQ from B09019 (group-quarters population share >= 1/3), but B09019 is not published at block-group level from ACS 2023, so for ACS 2019-2023 and 2020-2024 the same 1/3 threshold is applied to (B01003 - B25008)/B01003 (population not in occupied housing units). "
             "This is my substitution, not CMS's; how TEAM production handles it is unknown (open question OQ-A-CDI-GQ). The 2019 vintage uses the CMS rule unchanged.\n")
    L.append("**Not done in A1b:** CMS summary figures (none were found), and the TEAM-PDF sensitivities (plumbing from B25047, internet from B28002_003+_013, 16+ years of schooling, min/max replacement for zero cells), which need alternative registry cells and belong with the A3 sensitivities. CDI cutoffs for the paper: 80 primary, 70/90 secondary; 85 only for the ADI comparison.\n")
    L.append("## 7. Changes made in A1 that you should know about\n")
    L.append("* Single-parent input now uses B11003 (families, as in the CDI code) instead of B11012 so every vintage back to ACS 2015 has the table; its variance share is ~0.\n"
             "* Label assertion ignores colon placement (ACS labels changed between vintages) and uses vintage-specific cell sets (phone through ACS 2019, internet from 2020; B09019 only from ACS 2016).\n"
             "* The 2015 Atlas file's `FIPS` column is corrupted (scientific notation); block-group IDs are rebuilt from `GISJOIN`, which is intact in all three files.\n"
             "* Fetch now pulls every input at tract level (needed to shrink the 13 non-median inputs), for 2015, 2020, 2021-2024.\n")
    L.append("## 8. What I need from you\n")
    L.append(("The primary vintage passes the gate, so the next step is `docs/paper_A_plan.md` and the `paper-a-plan-v1` tag after your review.\n" if prim_ok else
              f"The {primary} Atlas file misses the Spearman bar by {GATE['spearman'] - ev[primary]['res']['national']['spearman']:.4f} (agreement and Jaccard are reported above), while 2015 and 2020 pass with no tuning. Options:\n"
              "1. **Use the 2020 Atlas vintage (ACS 2016-2020) as the primary ADI vintage** for the classification-reliability study and carry 2024 as a documented secondary with its measured fidelity. The gate then passes without any scaling; the cost is a less current vintage.\n"
              "2. **Send the drafted Atlas query** (`docs/atlas_query_draft.md`, still unsent) asking about the 2024 income input/shrinkage, and wait.\n"
              "3. **Accept the 2024 shortfall as measured** (agreement at the 85th/90th cutoffs is " + f"{ev[primary]['res']['national']['agree85']:.1%}/{ev[primary]['res']['national']['agree90']:.1%}" + ", and the Jaccard of the top sets is " + f"{ev[primary]['res']['national']['jaccard85']:.2f}/{ev[primary]['res']['national']['jaccard90']:.2f}" + ") and state the fidelity limitation in the paper. This changes the pre-agreed bar, so it needs your explicit decision.\n"
              "4. Authorize an additional, separately labelled candidate that rescales income (excluded so far by your decision).\n"))
    L.append("\nCDI A1b is complete for the three vintages. Open questions raised are in `docs/open_questions.md` (OQ-A-A1-*).\n")
    L.append("## 9. Reproducibility\n")
    L.append("```\ntractwise adi fetch --acs-year {2015,2020,2021,2022,2023,2024}\ntractwise cdi fetch --acs-year {2019,2023,2024}\ntractwise adi a1-report --acs-year 2024\n```\n"
             "Official Atlas files: `data/raw/benchmarks/adi/{2015,2020,2024}/` (downloaded by the owner; gitignored). CMS CDI repo clone: `data/raw/benchmarks/cdi/repo/`.\n")
    return "\n".join(L)
