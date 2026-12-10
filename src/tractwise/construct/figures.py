"""Figures for Checkpoint B (matplotlib, Agg backend)."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from tractwise.construct.data import Dataset  # noqa: E402
from tractwise.construct.run_domains import OUT_DIR, TABLES_DIR  # noqa: E402
from tractwise.paths import ROOT  # noqa: E402

FIG_DIR = ROOT / "reports" / "B_figures"
CORE = ["income_employment", "housing", "transportation", "social_support", "food_access"]


def _heat(ax, m: pd.DataFrame, title: str, vmin=-1, vmax=1, fmt="{:.2f}"):
    im = ax.imshow(m.to_numpy(float), vmin=vmin, vmax=vmax, cmap="RdBu_r")
    short = [c.split("_", 1)[1] if "_" in c else c for c in m.columns]
    ax.set_xticks(range(len(m.columns)), short, rotation=90, fontsize=7)
    ax.set_yticks(range(len(m.index)), [i.split("_", 1)[1] if "_" in i else i for i in m.index], fontsize=7)
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m.iloc[i, j]
            if np.isfinite(v):
                ax.text(j, i, fmt.format(v), ha="center", va="center", fontsize=6, color="black")
    ax.set_title(title, fontsize=9)
    return im


def make_figures(ds: Dataset) -> list[str]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    made = []
    # 1. correlation matrices of the core cells
    fig, axes = plt.subplots(1, 5, figsize=(22, 4.6), gridspec_kw={"wspace": 0.35})
    for ax, d in zip(axes, CORE):
        m = pd.read_csv(OUT_DIR / "cells" / f"{d}__core" / "pearson.csv", index_col=0)
        im = _heat(ax, m, d)
    fig.colorbar(im, ax=axes, shrink=0.8, label="Pearson r (oriented, national)")
    f = FIG_DIR / "fig1_core_correlations.png"
    fig.savefig(f, dpi=130, bbox_inches="tight")
    plt.close(fig)
    made.append(f.name)
    # 2. loadings: PCA vs EFA (ML) for core cells
    fig, axes = plt.subplots(1, 5, figsize=(22, 4))
    for ax, d in zip(axes, CORE):
        t = pd.read_csv(OUT_DIR / "cells" / f"{d}__core" / "loadings.csv", index_col=0)
        x = np.arange(len(t))
        ax.bar(x - 0.2, t["pca_loading"], 0.4, label="PCA PC1")
        if "efa_ml_loading" in t:
            ax.bar(x + 0.2, t["efa_ml_loading"], 0.4, label="EFA (ML, 1 factor)")
        ax.axhline(0.4, color="grey", lw=0.8, ls="--")
        ax.axhline(0, color="k", lw=0.5)
        ax.set_xticks(x, [i.split("_", 1)[1] for i in t.index], rotation=60, fontsize=7)
        ax.set_title(d, fontsize=9)
        ax.set_ylim(-0.4, 1.05)
    axes[0].legend(fontsize=7)
    fig.suptitle("First-factor loadings, core cells (dashed = 0.4 convention)", fontsize=10)
    f = FIG_DIR / "fig2_core_loadings.png"
    fig.savefig(f, dpi=130, bbox_inches="tight")
    plt.close(fig)
    made.append(f.name)
    # 3. method agreement for the base composite
    t = pd.read_csv(TABLES_DIR / "composite_base_method_cross.csv")
    t["pair"] = t["domain_method"].str.replace("equal_weight_", "ew_") + " > " + t["composite_method"].str.replace("equal_weight_", "ew_")
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(t["pair"], t["weighted_kappa"], color="#4477aa")
    ax.set_xlabel("weighted kappa of composite quintiles vs equal-weight z / equal-weight z")
    ax.set_title("C1_base: domain method > composite method", fontsize=9)
    ax.axvline(0.8, color="grey", ls="--", lw=0.8)
    f = FIG_DIR / "fig3_method_agreement.png"
    fig.savefig(f, dpi=130, bbox_inches="tight")
    plt.close(fig)
    made.append(f.name)
    # 4. TRN_TRANSIT distribution with candidate thresholds
    t = ds.values["TRN_TRANSIT"].dropna()
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    axes[0].hist(t[t > 0], bins=80, color="#66aa99")
    axes[0].set_yscale("log")
    for thr in (0.03, 0.05, 0.10):
        axes[0].axvline(thr, color="k", ls="--", lw=0.8)
        axes[0].text(thr, axes[0].get_ylim()[1] * 0.5, f"{thr:.0%}", rotation=90, fontsize=7)
    axes[0].set_xlabel("TRN_TRANSIT (tracts with a positive share)")
    axes[0].set_ylabel("tracts (log)")
    a = pd.read_csv(TABLES_DIR / "transport_strata_agreement.csv", index_col=0)
    _heat(axes[1], a, "share of tracts classified identically", vmin=0, vmax=1)
    f = FIG_DIR / "fig4_transit_threshold_and_strata_agreement.png"
    fig.savefig(f, dpi=130, bbox_inches="tight")
    plt.close(fig)
    made.append(f.name)
    # 5. convergent validity (vintage-matched 2022 run)
    c = pd.read_csv(TABLES_DIR / "convergent_2022.csv")
    c = c[(c.kind == "composite") & (c.method == "equal_weight_z") & c.score.isin(["C1_base", "C4_transport_S2", "C7_plus_support", "C8_plus_food", "C9_plus_both"])]
    c = c[c.benchmark.isin(["SVI_overall", "SVI_ex_minority", "SDI", "Poverty_only"])]
    p = c.pivot(index="score", columns="benchmark", values="spearman")
    fig, ax = plt.subplots(figsize=(8, 4))
    p.plot.bar(ax=ax)
    ax.set_ylabel("Spearman correlation (ACS 2018-2022 run)")
    ax.set_ylim(0, 1)
    ax.legend(fontsize=7)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=8)
    f = FIG_DIR / "fig5_convergent_validity.png"
    fig.savefig(f, dpi=130, bbox_inches="tight")
    plt.close(fig)
    made.append(f.name)
    return made
