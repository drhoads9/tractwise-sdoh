"""Report sections for the revised H4 and H5 (plan Amendment 6) and the reference-noise run (Amendment 7). Called from `a3.build_report`."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from tractwise import paths
from tractwise.adi import h4, h5
from tractwise.adi import refnoise as RN

H4_CLAIM = ("Standardizing inputs shifts sampling variability away from median home value and income and across many inputs, with poverty and income-disparity measures "
            "contributing the largest share. It does not reduce the overall amount of classification ambiguity.")
H5_CLAIM = ("The ADI and CDI disagree on about 15% of block groups at a common cutoff, several times the number affected by sampling error. Standardizing the ADI's inputs "
            "removes about 70% of that disagreement. The rest reflects differences in input definitions, weights and the scope of shrinkage.")
ADI_LAB = "ADI (reconstruction; rho 0.9897 vs published)"
IDX = {"cdi": "CDI (CMS code)", "adi": ADI_LAB}
SYM = {"cdi": ">", "adi": ">="}
SETTINGS = {"fixed": "tract values fixed (current headline)", **RN.VARIANTS, "off": "no shrinkage"}


def _a3():
    from tractwise.adi import a3

    return a3


def pc(x, d=0):
    return f"{100 * x:.{d}f}%"


def lab(c):
    return h4.LABELS.get(h4.ADI_TO_CDI.get(c, c), c)


def load(year: int = 2024) -> dict:
    sh, met = h4.load(year)
    pt, nz = h5.load(year)
    prev = h5.ROOT / f"point_acs{year - 1}.csv"
    out = {"sh": sh, "met": h4.summarize(sh, met).set_index(["scenario", "variant", "cutoff"]), "pt": pt.set_index("cutoff"), "nz": nz.set_index(["setting", "cutoff"]),
           "prev": pd.read_csv(prev).set_index("cutoff") if prev.is_file() else None, "rn": {}}
    if RN.available(year):
        out["rn"] = {(k, v): RN.summarize(k, v, year) for k in ("cdi", "adi") for v in RN.VARIANTS}
        out["curves"] = {k: RN.curve(k, year=year) for k in ("cdi", "adi")}
    return out


# ------------------------------------------------------------------------------------------ H4
def _share(F, scen, var, window):
    s = F["sh"]
    return s[(s.scenario == scen) & (s.variant == var) & (s.window == str(window))].set_index("input")


def h4_numbers(F) -> str:
    m = F["met"]
    z, r, a = m.loc[("base", "z_pca", 80)], m.loc[("base", "raw_pca", 80)], m.loc[("adi", "adi", 80)]
    sig = _share(F, "base", "z_pca", "all")["signal"]
    t = (f"**CDI > 80:** poverty and income disparity carry {pc(z.poverty)} of sampling variability near the cutoff ({pc(sig[h4.GROUPS[h4.POVERTY]].sum())} of score variation); "
         f"the four medians {pc(z.medians)} ({pc(sig[h4.MEDIANS].sum())} of score variation). **Same inputs, unstandardized -> standardized:** medians' share {pc(r.medians)} -> {pc(z.medians)}, "
         f"effective number of inputs {r.eff_n:.1f} -> {z.eff_n:.1f}, ambiguous {int(r.ambiguous):,} -> {int(z.ambiguous):,}. **ADI > 80:** medians {pc(a.medians)}")
    if ("refnoise", "z_pca", 80) in m.index:
        z2, r2 = m.loc[("refnoise", "z_pca", 80)], m.loc[("refnoise", "raw_pca", 80)]
        t += f". **With shared tract noise:** poverty share {pc(z2.poverty)}, medians {pc(z2.medians)}, ambiguous {int(r2.ambiguous):,} -> {int(z2.ambiguous):,}"
    return t + ". See section 6"


def _group_table(F, scen, var, c=80):
    g = h4.group_shares(F["sh"])
    g = g[(g.scenario == scen) & (g.variant == var)]
    al, nr = (g[g.window == w].set_index("group") for w in ("all", str(c)))
    t = pd.DataFrame({"share of score variation (%)": 100 * al.signal, "share of sampling variability, all BGs (%)": 100 * al.noise,
                      f"share of sampling variability near {c} (%)": 100 * nr.noise}).sort_values(f"share of sampling variability near {c} (%)", ascending=False)
    t.index.name = "input group"
    return t


def _cmp_row(F, scen, var, c=80, **lead):
    r = F["met"].loc[(scen, var, c)]
    return {**lead, "medians' share (%)": 100 * r.medians, "poverty group share (%)": 100 * r.poverty, "largest input": f"{lab(r.top)} ({pc(r.top_share)})",
            "effective n of inputs": r.eff_n, "ambiguous": int(r.ambiguous), "flagged, p_above <= 0.8 (%)": 100 * r.flagged_unstable}


def h4_section(F, loo) -> str:
    from tractwise.adi import rep

    T, m = _a3()._tab, F["met"]
    n = int(m["n_draws"].iloc[0])
    L = ["## 6. H4: sources of sampling variability and the effect of standardization (revised, post hoc)\n",
         f"> {H4_CLAIM}\n",
         f"Revised after owner review (plan Amendment 6). For each block group and input j, the contribution to sampling variability is cov(c_j x_j, score) across the first {n} draws of the headline seed, "
         "where c_j is the score weight and x_j the input after shrinkage. Contributions are summed over block groups and divided by the summed score variance, so the shares add to 100% and noise shared by correlated inputs is split between them. "
         "The same formula across block groups at the point estimate gives each input's share of score variation. `near c` = block groups whose point percentile is within 5 points of c. "
         f"Effective number of inputs = 1 / sum of squared shares. All comparisons in this section flag block groups above the cutoff. Counts come from {n} draws and differ slightly from the 5,000-draw counts. **ADI rows carry the fidelity statement above.**\n",
         "### 6.1 CDI: what drives the score and what drives its variability\n", T(_group_table(F, "base", "z_pca"), 1, index=True) + "\n"]
    al, nr = _share(F, "base", "z_pca", "all"), _share(F, "base", "z_pca", 80)
    covered = set(rep.covered_ids("cdi", 2024))
    t = pd.DataFrame({"input": [lab(c) for c in nr.index], "group": [h4.GROUP_OF[c] for c in nr.index], "block-group replicates": ["yes" if c in covered else "no" for c in nr.index],
                      "score variation (%)": 100 * nr.signal.to_numpy(), "variability, all BGs (%)": 100 * al.noise.reindex(nr.index).to_numpy(),
                      "variability near 80 (%)": 100 * nr.noise.to_numpy()}).sort_values("variability near 80 (%)", ascending=False)
    L.append(T(t, 1) + "\n")
    z, r = m.loc[("base", "z_pca", 80)], m.loc[("base", "raw_pca", 80)]
    norep = [c for c in nr.index if c not in covered]
    L.append(f"The {len(norep)} CDI inputs without block-group replicates carry {pc(nr.noise[norep].sum())} of sampling variability near 80. "
             f"About {pc(z.shared)} of the CDI's sampling variance across all block groups comes from correlation between input errors.\n")
    L.append("### 6.2 Controlled comparison: the same inputs with and without standardization\n")
    L.append("The CDI inputs, shrinkage (applied to every input) and draws are identical; only the scoring changes. Unstandardized versions put proportions on the 0-100 scale used by the ADI. "
             "Singh coefficients are mapped to the CDI input with the same role (uninsured gets zero weight).\n")
    rows = [_cmp_row(F, "base", v, 80, scoring=h4.VARIANTS[v]) for v in ("raw_pca", "z_pca", "raw_singh", "z_singh")] + [_cmp_row(F, "adi", "adi", 80, scoring=ADI_LAB)]
    L.append("**Cutoff > 80**\n\n" + T(pd.DataFrame(rows), 1) + "\n")
    rows = []
    for c in h4.CUTS:
        a, b, d = m.loc[("base", "raw_pca", c)], m.loc[("base", "z_pca", c)], m.loc[("adi", "adi", c)]
        rows.append({"cutoff": f">{c}", "ambiguous, unstandardized": int(a.ambiguous), "ambiguous, standardized": int(b.ambiguous), "change (%)": 100 * (b.ambiguous / a.ambiguous - 1),
                     "medians' share, standardized (%)": 100 * b.medians, "poverty group share, standardized (%)": 100 * b.poverty, "effective n, standardized": b.eff_n,
                     "ambiguous, ADI": int(d.ambiguous), "medians' share, ADI (%)": 100 * d.medians})
    L.append("**Other cutoffs (CDI coefficients)**\n\n" + T(pd.DataFrame(rows), 1) + "\n")
    L.append("### 6.3 Sensitivity of the comparison (> 80, CDI coefficients)\n")
    rows, chg = [], {}
    for s in ("base", "refnoise", "calibrated", "noshrink", "independent", "m2joint", "med2", "imp2"):
        if (s, "z_pca", 80) not in m.index:
            continue
        a, b = m.loc[(s, "raw_pca", 80)], m.loc[(s, "z_pca", 80)]
        chg[s] = b.ambiguous / a.ambiguous - 1
        rows.append({"setting": h4.SCENARIOS[s], "ambiguous, unstandardized": int(a.ambiguous), "ambiguous, standardized": int(b.ambiguous), "change (%)": 100 * chg[s],
                     "medians' share (%)": 100 * b.medians, "poverty group share (%)": 100 * b.poverty, "largest input": f"{lab(b.top)} ({pc(b.top_share)})", "effective n": b.eff_n})
    L.append(T(pd.DataFrame(rows), 1) + "\n")
    L.append("Shares and effective n refer to the standardized version. In the two `x2` rows the deviations of the affected inputs are doubled after shrinkage.\n")
    if ("refnoise", "z_pca", 80) in m.index:
        L.append("**CDI input groups with shared tract noise (section 8.5)**\n\n" + T(_group_table(F, "refnoise", "z_pca"), 1, index=True) + "\n")
    L.append(h4_reading(F, chg) + "\n")
    L.append("### 6.4 ADI reconstruction and the retired standardized-ADI noise run\n")
    a_al, a_nr = _share(F, "adi", "adi", "all"), _share(F, "adi", "adi", 80)
    top = ["Med_home_val", "Med_hhld_inc"]
    t = pd.DataFrame({"input": [lab(c) for c in top] + ["other 15 inputs"], "score variation (%)": [*(100 * a_nr.signal[top]), 100 * a_nr.signal.drop(top).sum()],
                      "variability, all BGs (%)": [*(100 * a_al.noise[top]), 100 * a_al.noise.drop(top).sum()], "variability near 80 (%)": [*(100 * a_nr.noise[top]), 100 * a_nr.noise.drop(top).sum()]})
    L.append(f"**{ADI_LAB}**\n\n" + T(t, 2) + "\n")
    mo, ms, eq = m.loc[("medonly", "z_singh", 80)], m.loc[("medonly", "raw_singh", 80)], m.loc[("base", "z_singh", 80)]
    L.append("The split between home value and income is uncertain: the published 2024 ADI behaves as if income had less weight (OQ-A-A1-2024-INCOME). "
             f"The stored noise run of the z-scored ADI (`adiz_cov`) is no longer used for any instability claim. It shrinks only the four medians and leaves the other 13 inputs unshrunk. "
             f"Applying that uneven treatment to the CDI inputs with Singh coefficients gives {int(mo.ambiguous):,} ambiguous block groups at > 80, against {int(eq.ambiguous):,} when every input is shrunk "
             f"({int(ms.ambiguous):,} unstandardized). Only the point estimates of the standardized ADI are used (section 7).\n")
    L.append("### 6.5 Original leave-one-input-noise-out decomposition (kept for the record)\n")
    raw = {k: loo[k]["reduction, ambiguous BGs"].sum() for k in loo}
    L.append(f"Superseded by sections 6.1-6.4. Holding one correlated input fixed credits it with all of the shared noise: the raw reductions among ambiguous block groups sum to {raw['cdi']:.2f} for the CDI and {raw['adi']:.2f} for the ADI before normalization. "
             "First 300 draws; ambiguous at ADI >= 85 and CDI > 80.\n")
    for k in ("cdi", "adi"):
        d = loo[k].drop(columns="n_loo_draws").sort_values("normalized share, ambiguous", ascending=False)
        L.append(f"**{IDX[k]}**\n\n" + T(d, 3, index=True) + "\n")
    return "\n".join(L)


def h4_reading(F, chg) -> str:
    m = F["met"]
    g = lambda s, v="z_pca": m.loc[(s, v, 80)]  # noqa: E731
    zs = g("base", "z_singh")
    t = (f"**Reading.** Standardizing moves sampling variability off the two dominant medians in every setting. It does not lower the overall amount under the headline settings ({100 * chg['base']:+.0f}%) "
         f"or without shrinkage ({100 * chg['noshrink']:+.0f}%). The higher ambiguous count for the standardized version is not stable across assumptions: it is {100 * chg['imp2']:+.0f}% when errors of imputed medians are doubled, "
         f"{100 * chg['independent']:+.0f}% with independent draws and {100 * chg['med2']:+.0f}% when all median errors are doubled. "
         f"With shared tract noise it is {100 * chg['refnoise']:+.0f}%, and {100 * chg['calibrated']:+.0f}% when the weights are also recomputed. The standardized version is far less exposed to errors in the medians. "
         f"The poverty group's share falls to {pc(g('independent').poverty)} with independent draws and to {pc(zs.poverty)} with Singh coefficients, where the largest single input is {lab(zs.top)} ({pc(zs.top_share)}). "
         f"The medians' share in the CDI rises to {pc(g('m2joint').medians)} when median errors move jointly with the other inputs, and to {pc(g('med2').medians)} when all median errors are doubled. These results describe stability only and do not favour either index.")
    return t


# ------------------------------------------------------------------------------------------ H5
def h5_numbers(F) -> str:
    p, n = F["pt"].loc[80], F["nz"].loc[("base", 80)]
    t = (f"**> 80:** {int(p.disagree):,} disagreements ({pc(p.share, 1)} of {int(p.n):,} block groups); standardizing the ADI removes {pc(p.removed)} (Jaccard {p.jaccard:.2f} -> {p.jaccard_z:.2f}; "
         f"Spearman {p.rho_adi:.2f} -> {p.rho_zadi:.2f}); removing standardization from the CDI recreates {pc(p.recreated)}. One noisy draw changes {n.noise_adi:,.0f} (ADI) to {n.noise_cdi:,.0f} (CDI) classifications; "
         f"{pc(n.confident)} of disagreements are confident on both sides")
    if ("refnoise", 80) in F["nz"].index:
        q = F["nz"].loc[("refnoise", 80)]
        t += f". **With shared tract noise:** {q.noise_adi:,.0f} to {q.noise_cdi:,.0f} changed by noise, {pc(q.confident)} confident"
    return t + ". See section 7"


def h5_section(F) -> str:
    T, P, N = _a3()._tab, F["pt"], F["nz"]
    L = ["## 7. H5 / RQ8: ADI vs CDI disagreement at a common cutoff (revised, post hoc)\n", f"> {H5_CLAIM}\n",
         "Revised after owner review (plan Amendment 6) and reported as context. It replicates prior work: Robst et al. (2024, supplement) attribute most of the difference to standardization, and Petterson (2023) showed the effect of standardizing the ADI. "
         f"Every index is ranked with the CDI rule and flagged if its percentile is above the cutoff, on the {int(P.n.iloc[0]):,} block groups scored by both. Both indices use the same ACS release. "
         "Standardized ADI = Singh coefficients on z-scored ADI inputs. Unstandardized CDI = CDI coefficients on unstandardized CDI inputs. **ADI figures carry the fidelity statement above.**\n"]
    t = pd.DataFrame({"cutoff": [f">{c}" for c in P.index], "disagreements, ADI vs CDI": P.disagree.astype(int).to_numpy(), "% of BGs": 100 * P.share.to_numpy(),
                      "after standardizing the ADI": P.disagree_z.astype(int).to_numpy(), "removed (%)": 100 * P.removed.to_numpy(), "Jaccard": P.jaccard.to_numpy(),
                      "Jaccard after": P.jaccard_z.to_numpy(), "reverse: unstandardized CDI vs CDI": P.disagree_rev.astype(int).to_numpy(), "recreated (%)": 100 * P.recreated.to_numpy(),
                      "Jaccard, unstandardized CDI vs ADI": P.jaccard_rev_adi.to_numpy()})
    L.append(T(t, {"Jaccard": 2, "Jaccard after": 2, "Jaccard, unstandardized CDI vs ADI": 2, "% of BGs": 1, "removed (%)": 0, "recreated (%)": 0}) + "\n")
    s = f"Spearman correlation with the CDI: ADI {P.rho_adi.iloc[0]:.3f}, standardized ADI {P.rho_zadi.iloc[0]:.3f}, unstandardized CDI {P.rho_rawcdi.iloc[0]:.3f}."
    if F["prev"] is not None:
        q = F["prev"]
        s += f" On ACS 2019-2023 the share removed is {pc(q.removed.min())}-{pc(q.removed.max())} over the same cutoffs."
    L.append(s + " A fuller breakdown of the remaining construction differences and the geographic pattern of the disagreement are left to a separate paper.\n")
    L.append("**Index choice compared with sampling noise.** `changed by one noisy draw` = expected number of block groups whose class in a draw differs from the point-estimate class. "
             "`confident` = p_above > 0.8 under one index and < 0.2 under the other. The no-shrinkage row compares the two unshrunk indices.\n\n")
    t = pd.DataFrame({"noise setting": [h5.SETTINGS[s] for s, _ in N.index], "cutoff": [f">{c}" for _, c in N.index], "disagreements": N.disagree.astype(int).to_numpy(),
                      "changed by one noisy draw, ADI": N.noise_adi.round().astype(int).to_numpy(), "changed by one noisy draw, CDI": N.noise_cdi.round().astype(int).to_numpy(),
                      "ratio to ADI noise": N.ratio_adi.to_numpy(), "ratio to CDI noise": N.ratio_cdi.to_numpy(), "confident (%)": 100 * N.confident.to_numpy(),
                      "Jaccard ADI vs CDI": N.jaccard.to_numpy(), "Jaccard CDI vs its own draw": N.jaccard_draw_cdi.to_numpy(), "Jaccard of ambiguous sets": N.jaccard_amb.to_numpy()})
    L.append(T(t, {"ratio to ADI noise": 1, "ratio to CDI noise": 1, "confident (%)": 0}) + "\n")
    n80 = N.xs(80, level="cutoff")
    L.append(f"At > 80, switching index changes {n80.ratio_cdi.min():.1f}-{n80.ratio_adi.max():.1f} times as many classifications as one noisy draw across these settings, and {pc(n80.confident.min())}-{pc(n80.confident.max())} of the disagreements are confident. "
             f"After standardization the ADI overlaps the CDI (Jaccard {P.jaccard_z[80]:.2f}) about as much as the CDI overlaps one of its own noisy draws ({n80.jaccard_draw_cdi.min():.2f}-{n80.jaccard_draw_cdi.max():.2f}).\n")
    return "\n".join(L)


# ------------------------------------------------------------------------------------------ reference noise
def settings(F, summ, kind) -> dict:
    return {"fixed": summ[f"{kind}_cov"], **{v: F["rn"][(kind, v)] for v in RN.VARIANTS}, "off": summ[f"{kind}_cov_noshrink"]}


def rn_table(F, summ, cov) -> pd.DataFrame:
    a3 = _a3()
    rows = []
    for k in ("cdi", "adi"):
        S = settings(F, summ, k)
        for c in a3.PRIMARY[k]:
            for v, s in S.items():
                p, f = s[f"p_above{c}"].to_numpy(), a3.point_class(s, k, c)
                m = a3.cutoff_metrics(p, f)
                amb = (p >= 0.2) & (p <= 0.8)
                rows.append({"index": k, "cutoff": c, "setting": v, **m, "share": m["ambiguous"] / len(s), "width": float((s["q975"] - s["q025"]).mean()),
                             "pop": float(cov["pop"].reindex(s.index).fillna(0)[amb].sum()), "pop65": float(cov["pop65"].reindex(s.index).fillna(0)[amb].sum())})
    t = pd.DataFrame(rows).set_index(["index", "cutoff", "setting"])
    g = t["ambiguous"].groupby(level=[0, 1])
    t["vs_fixed"] = t["ambiguous"] / g.transform(lambda x: x.xs("fixed", level=2).iloc[0]) - 1
    t["reduction"] = 1 - t["ambiguous"] / g.transform(lambda x: x.xs("off", level=2).iloc[0])
    return t


def h3_numbers(F, summ, cov) -> str:
    t = rn_table(F, summ, cov)
    out = []
    for k, c in (("cdi", 80), ("adi", 85), ("adi", 90)):
        d = t.loc[(k, c)]
        out.append(f"{k.upper()} {SYM[k]} {c}: reduction {pc(d.reduction['fixed'])} with tract values fixed, {pc(d.reduction['shared'])} with shared tract noise ({int(d.ambiguous['shared']):,} ambiguous), "
                   f"{pc(d.reduction['calibrated'])} if weights are also recomputed ({int(d.ambiguous['calibrated']):,})")
    c = t.loc[("cdi", 80)]
    return ("With shared tract noise (section 8.5; sensitivity, not the headline): " + "; ".join(out)
            + f". Significance: a tract estimate comes from the same sample as its block groups, so holding it fixed overstates the reduction from shrinkage. "
            f"At CDI > 80 the ambiguous count rises from {int(c.ambiguous['fixed']):,} to {int(c.ambiguous['shared']):,} ({100 * c.vs_fixed['shared']:+.0f}%), "
            f"and the reduction against no shrinkage falls from {pc(c.reduction['fixed'])} to {pc(c.reduction['shared'])}. "
            "Shrinkage still reduces ambiguity and still leaves thousands of block groups ambiguous")


def val_inputs(kind, year=2024) -> pd.DataFrame:
    d = pd.read_csv(RN.ROOT / f"val_inputs_{kind}_acs{year}.csv").groupby("input", sort=False).sum(numeric_only=True)
    o = pd.DataFrame({"n": d.n, "z_formula": np.sqrt(d.z_formula / d.z_true), "z_corr": d.z_cross / np.sqrt(d.z_formula * d.z_true), "z_pub": np.sqrt(d.z_published / d.z_true)})
    for v in ("true", "formula", "reweighted", "calibrated"):
        o["rep_" + v] = np.sqrt(d["rep_" + v] / d.rep_fixed)
    for v in RN.VARIANTS:
        o["mc_" + v] = np.sqrt(d["mc_" + v] / d.mc_fixed)
    return o


def val_score(kind, year=2024) -> pd.DataFrame:
    """Inflation relative to fixed tract values, pooled over the validation states."""
    c = _a3().PRIMARY[kind][0]
    s = pd.read_csv(RN.ROOT / f"val_score_{kind}_acs{year}.csv").groupby(["group", "source", "variant"], sort=False).sum(numeric_only=True)
    s = pd.DataFrame({"n": s.n, "sd": np.sqrt(s["var"] / s.n), "amb": s[f"amb{c}"], "em": s[f"em{c}"]})
    f = s.xs("fixed", level="variant").reindex(s.index.droplevel(2)).set_axis(s.index)
    return s.assign(sd_x=s.sd / f.sd, amb_x=s.amb / f.amb, em_x=s.em / f.em)


def rn_figure(curves, F, out: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(14, 4.6), sharex=True)
    for ax, (a, sc, title) in zip(axes, [("ambiguous", 1e-3, "Ambiguous block groups (thousands)"), ("flagged_unstable", 100, "Flagged block groups with p_above <= 0.8 (%)"),
                                         ("flagged_exp_drop", 100, "Expected share of flagged set below cutoff (%)")]):
        for k, col, nm in (("cdi", "#1f5fa8", "CDI"), ("adi", "#c0562a", "ADI (reconstruction)")):
            ax.plot(F["curves"][k].cutoff, F["curves"][k][a] * sc, color=col, lw=2, label=f"{nm}, shared tract noise")
            ax.plot(curves[k].cutoff, curves[k][a] * sc, color=col, lw=1.5, ls="--", label=f"{nm}, tract values fixed")
        ax.set_title(title, fontsize=11)
        ax.set_ylim(bottom=0)
        ax.set_xlim(10, 96)
        ax.set_xlabel("Cutoff (national percentile)")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="0.9", lw=0.8)
    h, t = axes[0].get_legend_handles_labels()
    fig.legend(h, t, loc="upper center", ncol=4, frameon=False, fontsize=9.5)
    fig.text(0.5, 0.01, "CDI flagged if > cutoff, ADI if >= cutoff. ADI = reconstruction (Spearman 0.9897). Covariance mode, 5,000 draws, ACS 2020-2024.", ha="center", fontsize=9, color="0.35")
    fig.tight_layout(rect=(0, 0.04, 1, 0.93))
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def quintile_reduction(F, summ, cov, k, c) -> pd.DataFrame:
    a3 = _a3()
    S = settings(F, summ, k)
    q = pd.qcut(cov["pop"].reindex(S["fixed"].index).rank(method="first"), 5, labels=[f"Q{i}" for i in range(1, 6)])
    n = {v: a3._amb(s, c).groupby(q.reindex(s.index), observed=True).sum() for v, s in S.items()}
    return pd.DataFrame({v: 1 - n[v] / n["off"] for v in ("fixed", "shared", "calibrated")})


def ruca_table(s, cov, k, c) -> pd.DataFrame:
    a3 = _a3()
    amb = a3._amb(s, c).astype(float)
    near = (s.pct_pt >= c - 5) & (s.pct_pt <= c + 5)
    g = cov["ruca"].reindex(s.index)
    return pd.DataFrame({"rate": amb.groupby(g).mean(), "near": amb[near].groupby(g[near]).mean()})


def rn_section(F, summ, cov, curves, year=2024) -> str:
    a3 = _a3()
    T = a3._tab
    t = rn_table(F, summ, cov)
    meta = json.loads((RN.store_path("cdi", "shared", year) / "meta.json").read_text())
    L = ["### 8.5 H3 and reference noise: sampling error in the tract values (post hoc)\n",
         "The results above hold each tract value Z fixed. A tract estimate comes from the same survey responses as its block groups, so its sampling error is positively correlated with theirs and adds to the variance of the shrunk value "
         "w x + (1-w) Z through the term 2w(1-w) cov(x, Z). This analysis (plan section 4 and Amendment 7) was run after the A3 results and an informal 300-draw check were seen. "
         "**The headline in sections 0-8.4 stays the fixed-tract result. Shared tract noise is a sensitivity, reported with H3, because holding the tract values fixed overstates the reduction from shrinkage.** "
         f"All variants reuse the block-group draws of the headline run (covariance mode, {meta['n_draws']:,} draws, seed {RN.SEED}); point estimates and scored sets are identical. **ADI rows carry the fidelity statement above.**\n",
         "* **Shared tract noise (primary variant):** Z moves by the sum of its block groups' deviations, each weighted by that block group's share of the tract denominator (for medians, households or units in the distribution table), plus independent noise for any share not covered.\n"
         "* **Rescaled:** the same, scaled in each tract and input to the published tract SE.\n"
         "* **Weights recomputed:** shared noise, with w recomputed in every draw from the drawn values, as the pipeline would do on a new sample. A draw that moves a block group away from its tract raises the within-tract variance t2 and therefore w, which amplifies the move. "
         "Because draws add noise to estimates that are already noisy, t2 is inflated; it is scaled by one factor per input so that the mean w over draws equals the mean w at the point estimate (recalibration, checked below). The set of shrunk values is fixed.\n"
         "* **Independent:** independent noise on Z with SD = published tract SE, shown for comparison.\n",
         "#### Validation against replicates\n",
         f"In {len(RN.VAL_STATES)} states (DE, IA, KY, MS, NV, OR, UT), block-group counts were summed by tract in each of the 80 replicates to rebuild the tract values. For medians the bins of the distribution tables were summed and the median interpolated (M2 method), "
         "using only tracts in which every block-group median and the tract median pass the M2 reliability rule. Only the validated inputs vary. "
         "Values are the SD of the shrunk input (or score) relative to the same method with Z fixed, which removes the engine's general shortfall against the replicates. "
         "`formula on replicates` applies the shared-noise formula to the replicate deviations themselves. Replicate deviations are half the size of sampling deviations, which matters only for the nonlinear steps (log of income disparity, recomputed weights).\n"]
    names = {("rep", "true"): "replicates, true tract values", ("rep", "formula"): "formula on replicates", ("mc", "shared"): "engine, shared", ("mc", "rescaled"): "engine, rescaled",
             ("mc", "independent"): "engine, independent", ("rep", "reweighted"): "replicates, weights recomputed, uncalibrated", ("mc", "reweighted"): "engine, weights recomputed, uncalibrated",
             ("rep", "calibrated"): "replicates, weights recomputed", ("mc", "calibrated"): "engine, weights recomputed"}
    rows = []
    VS = {k: val_score(k, year) for k in ("cdi", "adi")}
    for k, v in VS.items():
        for g in v.index.get_level_values(0).unique():
            for (src, var), nm in names.items():
                r = v.loc[(g, src, var)]
                rows.append({"index": IDX[k], "inputs varied": g, "method": nm, "score SD ratio": r.sd_x, f"ambiguous ratio": r.amb_x, "expected misclass. ratio": r.em_x})
    L.append("Ambiguity at CDI > 80 and ADI >= 85, ranking against the rest of the nation held fixed.\n\n" + T(pd.DataFrame(rows), 2) + "\n")
    vi = pd.concat([val_inputs("cdi", year).assign(i="CDI"), val_inputs("adi", year).assign(i="ADI")])
    L.append(T(pd.DataFrame({"index": vi.i.to_numpy(), "input": [lab(c) for c in vi.index], "shrunk values": vi.n.astype(int).to_numpy(), "corr. of formula and true tract noise": vi.z_corr.to_numpy(),
                             "replicates": vi.rep_true.to_numpy(), "formula on replicates": vi.rep_formula.to_numpy(), "engine, shared": vi.mc_shared.to_numpy(), "engine, rescaled": vi.mc_rescaled.to_numpy(),
                             "engine, independent": vi.mc_independent.to_numpy(), "replicates, weights recomputed": vi.rep_calibrated.to_numpy(), "engine, weights recomputed": vi.mc_calibrated.to_numpy()}), 2) + "\n")
    L.append(val_reading(VS, vi) + "\n")
    st = RN.stylized(year)
    L.append("**Stylized check of recomputed weights.** One input, b block groups per tract with true values = tract mean + N(0, tau^2), SEs around 1, Z = their mean. Reduction in mean SD against no shrinkage, "
             "when draws are centred on the known truth and when they are centred on one noisy observation (as in the engine).\n\n" + T(pd.DataFrame({"b": st.b, "tau": st.tau, "mean w": st.mean_w,
             "fixed w, truth (%)": 100 * st.truth_shared, "fixed w, observed (%)": 100 * st.obs_shared, "recomputed w, truth (%)": 100 * st.truth_rew,
             "recomputed w, observed, uncalibrated (%)": 100 * st.obs_rew, "recomputed w, observed, recalibrated (%)": 100 * st.obs_cal}), {"tau": 1, "mean w": 2, **{c: 1 for c in ("fixed w, truth (%)", "fixed w, observed (%)", "recomputed w, truth (%)", "recomputed w, observed, uncalibrated (%)", "recomputed w, observed, recalibrated (%)")}}) + "\n")
    L.append("The same simulation measured by the reduction in ambiguous values at the 80th percentile, under varied assumptions. `truth` centres the draws on the known values; `obs` centres them on one noisy observation, as the engine does, with weights recomputed and recalibrated.\n\n" + stylized_cutoff_table(year) + "\n")
    L.append("In every case, recomputing the weights leaves a smaller reduction than holding them fixed, and the shared-noise reduction stays well below the fixed-tract reduction. The size of the remaining reduction depends on how much block groups differ within their tracts.\n")
    L.append("#### National results\n")
    r = t.reset_index()
    L.append(T(pd.DataFrame({"index": r["index"].map(IDX), "cutoff": [SYM[k] + str(c) for k, c in zip(r["index"], r.cutoff)], "setting": r.setting.map(SETTINGS), "ambiguous": r.ambiguous.astype(int),
                             "% of BGs": 100 * r.share, "change vs fixed (%)": 100 * r.vs_fixed, "reduction vs no shrinkage (%)": 100 * r.reduction, "expected misclass.": r.exp_misclass.round().astype(int),
                             "flagged, p_above <= 0.8 (%)": 100 * r.flagged_unstable, "expected share of flagged below cutoff (%)": 100 * r.flagged_exp_drop, "mean 95% width": r.width,
                             "pop in ambiguous BGs (M)": r["pop"] / 1e6, "pop 65+ (M)": r.pop65 / 1e6}), 1) + "\n")
    L.append(rn_reading(t) + "\n")
    rows = []
    for k, c in (("cdi", 80), ("adi", 85)):
        q = quintile_reduction(F, summ, cov, k, c)
        for v in q:
            rows.append({"index": IDX[k], "setting": SETTINGS[v], **{f"{i} (%)": 100 * q.loc[i, v] for i in q.index}})
    L.append("**Reduction in ambiguous count by block-group population quintile** (Q1 smallest; CDI > 80, ADI >= 85)\n\n" + T(pd.DataFrame(rows), 1) + "\n")
    L.append("These results measure stability. They do not show whether shrinkage makes classification more accurate.\n")

    L.append("#### Other noise-dependent results with shared tract noise\n")
    rows = []
    for k, c in (("cdi", 80), ("adi", 85)):
        S = settings(F, summ, k)
        for v in ("fixed", "shared", "calibrated"):
            g = a3.ownership_gradient(S[v], cov, k, c)
            l1, h1, r1 = a3._lo_hi(g, "rate")
            l3, h3, r3 = a3._lo_hi(g, "rate_near")
            rows.append({"index": IDX[k], "setting": SETTINGS[v], "D1-D3 (%)": 100 * l1, "D8-D10 (%)": 100 * h1, "ratio": r1, "near cutoff, D1-D3 (%)": 100 * l3, "near cutoff, D8-D10 (%)": 100 * h3, "ratio near cutoff": r3})
    L.append("**H1: homeownership gradient** (CDI > 80, ADI >= 85)\n\n" + T(pd.DataFrame(rows), 2) + "\n")
    rn_figure(curves, F, paths.ROOT / "reports" / a3.FIG_DIR / "cutoff_sensitivity_refnoise.png")
    L.append(f"**H2: cutoff sensitivity**\n\n![Ambiguity across cutoffs with and without shared tract noise]({a3.FIG_DIR}/cutoff_sensitivity_refnoise.png)\n")
    rows = []
    for k in ("cdi", "adi"):
        a, b = curves[k].set_index("cutoff"), F["curves"][k].set_index("cutoff")
        for c in a3.CURVE_TABLE_CUTS:
            rows.append({"index": IDX[k], "cutoff": f"{SYM[k]}{c}", "ambiguous, fixed": int(a.ambiguous[c]), "ambiguous, shared": int(b.ambiguous[c]),
                         "flagged p <= 0.8, fixed (%)": 100 * a.flagged_unstable[c], "flagged p <= 0.8, shared (%)": 100 * b.flagged_unstable[c],
                         "expected drop, fixed (%)": 100 * a.flagged_exp_drop[c], "expected drop, shared (%)": 100 * b.flagged_exp_drop[c]})
    L.append(T(pd.DataFrame(rows), 1) + "\n")
    rows = []
    for k in ("cdi", "adi"):
        sn = pd.read_parquet(RN.ROOT / f"score_noise_{k}_acs{year}.parquet")
        for c in a3.PRIMARY[k]:
            q = a3.noise_ratios(sn, F["rn"][(k, "shared")], c)["ratio"]
            rows.append({"index": IDX[k], "cutoff": c, "score noise (median)": q["noise_median"], "spacing": q["spacing"], "noise / spacing": q["noise_over_spacing"],
                         "observed rank SD (median)": q["rank_sd_median"], "rank-width ratio": q["width_mean"]})
    L.append("**Score noise near the cutoff / at percentiles 30-70** (as in section 8.4)\n\n" + T(pd.DataFrame(rows), 2) + "\n")
    rows = []
    for k, c in (("cdi", 80), ("adi", 85)):
        a, b = ruca_table(summ[f"{k}_cov"], cov, k, c), ruca_table(F["rn"][(k, "shared")], cov, k, c)
        for g in a.index:
            if g != "not coded":
                rows.append({"index": IDX[k], "RUCA class": g, "ambiguous, fixed (%)": 100 * a.rate[g], "ambiguous, shared (%)": 100 * b.rate[g],
                             "near cutoff, fixed (%)": 100 * a.near[g], "near cutoff, shared (%)": 100 * b.near[g]})
    L.append("**By RUCA class** (CDI > 80, ADI >= 85)\n\n" + T(pd.DataFrame(rows), 1) + "\n")
    L.append("H4 and H5 under shared tract noise are in sections 6.3 and 7.\n")
    L.append("Limitations: block groups in a tract are still drawn independently of one another; medians and income disparity are treated as weighted averages; imputed values keep their own independent noise; "
             "the three CDI inputs without replicates (two education inputs, plumbing) could not be validated; CDI PCA weights stay fixed.\n")
    return "\n".join(L)


def val_reading(VS, vi) -> str:
    c, a = VS["cdi"], VS["adi"]

    def x(v, g, src, var, col="sd_x"):
        return v.loc[(g, src, var), col]

    cdi = vi[vi.i == "CDI"]
    prop = cdi.drop(index=[i for i in cdi.index if i in h4.MEDIANS or i == "Inc_dis_upd"])
    med = cdi.loc[[i for i in h4.MEDIANS if i in cdi.index]]
    return ("**Reading.** For the CDI's count inputs the engine matches the replicates closely: the score SD rises by a factor of "
            f"{x(c, 'count inputs', 'mc', 'shared'):.2f} with shared tract noise, against {x(c, 'count inputs', 'rep', 'true'):.2f} when the tract values are rebuilt from the replicates, and the ambiguity ratio is "
            f"{x(c, 'count inputs', 'mc', 'shared', 'amb_x'):.2f} against {x(c, 'count inputs', 'rep', 'true', 'amb_x'):.2f}. Applying the formula to the replicate deviations gives {x(c, 'count inputs', 'rep', 'formula'):.2f}, so the formula itself is close. "
            f"Independent tract noise gives {x(c, 'count inputs', 'mc', 'independent'):.2f} and understates the effect. Across these inputs the formula's tract noise correlates {prop.z_corr.min():.2f}-{prop.z_corr.max():.2f} with the true tract noise. "
            f"Income disparity is the weak point: the correlation is {vi.z_corr['Inc_dis_upd']:.2f}, and the formula's tract SD is {vi.z_formula['Inc_dis_upd']:.2f} of the true one, because the ratio is not a weighted average. "
            f"Excluding it, the engine's shared-noise SD ratio is {x(c, 'count inputs except income disparity', 'mc', 'shared'):.2f} against {x(c, 'count inputs except income disparity', 'rep', 'true'):.2f} for the replicates. "
            f"For the medians the shared-noise formula overstates the effect (SD ratio {x(c, 'medians', 'mc', 'shared'):.2f} against {x(c, 'medians', 'rep', 'true'):.2f} for the replicates; formula-tract correlation {med.z_corr.min():.2f}-{med.z_corr.max():.2f}), and rescaling brings it to {x(c, 'medians', 'mc', 'rescaled'):.2f}. "
            "Medians carry little of the CDI's noise, so this matters more for the ADI. "
            f"For the ADI, whose shrunk inputs are the four medians, the replicate SD ratio is {x(a, 'medians', 'rep', 'true'):.2f}; the engine gives {x(a, 'medians', 'mc', 'shared'):.2f} shared and {x(a, 'medians', 'mc', 'rescaled'):.2f} rescaled, and the ambiguity ratio is "
            f"{x(a, 'medians', 'rep', 'true', 'amb_x'):.2f} for the replicates against {x(a, 'medians', 'mc', 'shared', 'amb_x'):.2f} shared. "
            f"With weights recomputed, the engine tracks the replicates: CDI count inputs {x(c, 'count inputs', 'mc', 'calibrated'):.2f} against {x(c, 'count inputs', 'rep', 'calibrated'):.2f}, ADI medians {x(a, 'medians', 'mc', 'calibrated'):.2f} against {x(a, 'medians', 'rep', 'calibrated'):.2f}. "
            "Recomputing the weights raises the SD ratio well above the shared-noise case in both the replicates and the engine.")


def rn_reading(t) -> str:
    c, a, b = t.loc[("cdi", 80)], t.loc[("adi", 85)], t.loc[("adi", 90)]
    return ("**Reading.** Allowing the tract values to carry their sampling error raises the ambiguous count and roughly halves the reduction attributed to shrinkage. "
            f"At CDI > 80 the count rises from {int(c.ambiguous['fixed']):,} with tract values fixed to {int(c.ambiguous['shared']):,} with shared tract noise ({100 * c.vs_fixed['shared']:+.0f}%), and the reduction against no shrinkage falls from {pc(c.reduction['fixed'])} to {pc(c.reduction['shared'])}. "
            f"Rescaling the tract noise to the published standard errors changes this little ({int(c.ambiguous['rescaled']):,}). Independent tract noise gives {int(c.ambiguous['independent']):,} and understates the effect, as the validation predicts. "
            f"Recomputing the shrinkage weights in every draw raises the count to {int(c.ambiguous['calibrated']):,}, leaving a reduction of {pc(c.reduction['calibrated'])}. "
            f"The flagged set is affected in the same direction: {pc(c.flagged_unstable['fixed'], 1)} of CDI block groups flagged at the point estimate have p_above of 0.8 or less with tract values fixed, {pc(c.flagged_unstable['shared'], 1)} with shared tract noise and {pc(c.flagged_unstable['calibrated'], 1)} with weights recomputed; "
            f"the expected share of the flagged set below the cutoff moves from {pc(c.flagged_exp_drop['fixed'], 1)} to {pc(c.flagged_exp_drop['shared'], 1)} and {pc(c.flagged_exp_drop['calibrated'], 1)}. "
            f"For the ADI, only the four medians are shrunk, and the shared-noise formula overstates median tract error, so the rescaled variant is the closer check: at 85 the ambiguous count goes from {int(a.ambiguous['fixed']):,} to {int(a.ambiguous['shared']):,} shared, {int(a.ambiguous['rescaled']):,} rescaled and {int(a.ambiguous['calibrated']):,} with weights recomputed (reduction {pc(a.reduction['fixed'])}, {pc(a.reduction['shared'])}, {pc(a.reduction['rescaled'])} and {pc(a.reduction['calibrated'])}); "
            f"at 90, from {int(b.ambiguous['fixed']):,} to {int(b.ambiguous['shared']):,}, {int(b.ambiguous['rescaled']):,} and {int(b.ambiguous['calibrated']):,}. "
            "Shrinkage still reduces ambiguity under every variant, and still leaves a substantial share. These figures describe stability. They do not show whether shrinkage moves classifications toward or away from each block group's true value.")


def stylized_cutoff_table(year=2024) -> str:
    st = RN.stylized_cutoffs()
    cols = ["truth_fixed", "truth_shared", "truth_rew", "obs_fixed", "obs_shared", "obs_rew"]
    return _a3()._tab(pd.DataFrame({"case": st.case, "mean w": st.mean_w, **{f"{k} (%)": 100 * st[k] for k in cols}}), {"mean w": 2, **{f"{k} (%)": 1 for k in cols}})


def headline(F, summ, cov) -> str:
    if not F["rn"]:
        return ""
    t = rn_table(F, summ, cov)
    c, a, b = t.loc[("cdi", 80)], t.loc[("adi", 85)], t.loc[("adi", 90)]
    return (f"* Shared tract noise (section 8.5; sensitivity reported with H3): with tract values allowed to vary, **CDI > 80: {int(c.ambiguous['shared']):,} ambiguous** "
            f"({100 * c.vs_fixed['shared']:+.0f}%), ADI >= 85: {int(a.ambiguous['shared']):,} ({100 * a.vs_fixed['shared']:+.0f}%), ADI >= 90: {int(b.ambiguous['shared']):,} ({100 * b.vs_fixed['shared']:+.0f}%). "
            f"The reduction attributed to shrinkage falls from {pc(c.reduction['fixed'])} to {pc(c.reduction['shared'])} at CDI > 80. "
            f"If shrinkage weights are also recomputed in each draw: CDI {int(c.ambiguous['calibrated']):,}, ADI {int(a.ambiguous['calibrated']):,} and {int(b.ambiguous['calibrated']):,}.\n")
