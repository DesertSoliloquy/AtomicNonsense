"""Figures for step 3, from the CSV files test_effects.py writes.

Usage: python plot_effects.py [--dir ..\\data\\analysis]
Writes PNG files into <dir>/figures/.
"""
import argparse
import os
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#9c9c9c"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
LABEL = {"clock_all": "Clock time, swapped\nacross all charts",
         "sunrise_all": "Hours after sunrise,\nswapped across all charts",
         "sunrise_matched": "Hours after sunrise, swapped\nwithin country, setting, decade"}

SHORT = {"clock_all": "Control: clock time, all charts",
         "sunrise_all": "Control: hours after sunrise, all charts",
         "sunrise_matched": "Main control: hours after sunrise, matched"}


def style(ax, title, sub=None, width=90):
    if sub:
        sub = textwrap.fill(sub, width)
    ax.set_title(title, loc="left", fontsize=12, color=TEXT, pad=(10 + 12 * sub.count("\n") + 12) if sub else 8,
                 fontweight="bold")
    if sub:
        ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=TEXT2, va="bottom")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRAY)
    ax.tick_params(colors=TEXT2, labelsize=9)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def hbar(ax, labels, values, ref=None, ref_label=None):
    y = np.arange(len(labels))[::-1]
    ax.barh(y, values, color=BLUE, height=0.55)
    for yi, v in zip(y, values):
        ax.text(v, yi, f"  {v:,}", va="center", fontsize=9, color=TEXT)
    ax.set_yticks(y, labels)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    if ref is not None:
        ax.axvline(ref, color=TEXT2, lw=1, ls="--")
        ax.text(ref, len(labels) - 0.4, f" {ref_label}", fontsize=8, color=TEXT2, va="bottom")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "analysis"))
    a = ap.parse_args()
    out = os.path.join(a.dir, "figures")
    os.makedirs(out, exist_ok=True)
    cells = pd.read_csv(os.path.join(a.dir, "scan_cells.csv"))
    grp = pd.read_csv(os.path.join(a.dir, "group_tests.csv"))
    power = pd.read_csv(os.path.join(a.dir, "planted_effect.csv"))
    controls = [c for c in LABEL if c in cells.control.unique()]
    main_c = controls[-1]
    plt.rcParams.update({"font.family": "DejaVu Sans", "figure.dpi": 150})

    # 1. "significant" placements found, by control
    fig, ax = plt.subplots(figsize=(8, 3.4))
    hits = [int((cells[cells.control == c].q < 0.05).sum()) for c in controls]
    n = int(cells[cells.control == main_c].p.notna().sum())
    hbar(ax, [LABEL[c] for c in controls], hits)
    style(ax, "Placements that pass a 5% false-discovery test, by control",
          f"Out of about {n:,} placements tested. If the control matched the real charts in every "
          "way but astrology, this would be near 0.")
    ax.set_xlabel("placements with q < 0.05", color=TEXT2, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "1_hits_by_control.png"))
    plt.close(fig)

    # 2. the Sun's 10-degree sector: real charts against two controls
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    for ax, c in zip(axes, [controls[0], main_c]):
        s = cells[(cells.control == c) & (cells.feature == "sector10") & (cells.body == "Sun")].sort_values("cell")
        x = s.cell.to_numpy()
        ax.bar(x, s.observed, color=BLUE, width=0.75, label="real charts")
        ax.fill_between(x, s.control_mean - 1.96 * s.control_sd, s.control_mean + 1.96 * s.control_sd,
                        step="mid", color=GRAY, alpha=0.35, lw=0, label="control, 95% range")
        ax.step(x, s.control_mean, where="mid", color=TEXT, lw=1.2, label="control average")
        style(ax, SHORT[c])
        ax.set_xlabel("Sun's 10° sector (1 = just above the Ascendant, 36 = just below)",
                      color=TEXT2, fontsize=8)
    axes[0].set_ylabel("charts", color=TEXT2)
    axes[0].legend(frameon=False, fontsize=8, loc="upper right")
    fig.suptitle(
        "Where the Sun sits: real charts against two controls (morning tests put it just above the Ascendant)",
                 x=0.01, ha="left", fontsize=11, fontweight="bold", color=TEXT)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "2_sun_sectors.png"))
    plt.close(fig)

    # 3. p-value histogram, main control
    fig, ax = plt.subplots(figsize=(8, 3.6))
    p = cells[cells.control == main_c].p.dropna()
    bins = np.linspace(0, 1, 21)
    ax.hist(p, bins=bins, color=BLUE, rwidth=0.9)
    ax.axhline(len(p) / 20, color=TEXT2, ls="--", lw=1)
    ax.text(1, len(p) / 20, "  flat line = no effect anywhere", fontsize=8, color=TEXT2, va="bottom", ha="right")
    style(ax, "p-values of every placement test, main control",
          "With no effect at all the bars would be level. A tall first bar means some placements "
          "differ from the control.")
    ax.set_xlabel("p-value", color=TEXT2, fontsize=9)
    ax.set_ylabel("placements", color=TEXT2, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "3_pvalues_main.png"))
    plt.close(fig)

    # 4. planted effect
    fig, ax = plt.subplots(figsize=(7, 3.6))
    x = power.planted_share * 100
    ax.plot(x, power.z, color=BLUE, lw=2, marker="o", ms=8)
    for xi, zi, m in zip(x, power.z, power.charts_moved):
        ax.annotate(f"{m} charts", (xi, zi), textcoords="offset points", xytext=(6, -12), fontsize=8, color=TEXT2)
    thr = cells[(cells.control == main_c) & (cells.q < 0.05)].z.abs().min()
    if np.isfinite(thr):
        ax.axhline(thr, color=TEXT2, ls="--", lw=1)
        ax.text(x.min(), thr, " detection line (q < 0.05)", fontsize=8, color=TEXT2, va="bottom")
    style(ax, "Planted fake effect: Mars in the 10th house (Placidus)",
          "z-score of Mars in house 10 when that share of charts is moved there on purpose")
    ax.set_xlabel("extra charts given Mars in house 10 (% of 1,852)", color=TEXT2, fontsize=9)
    ax.set_ylabel("z", color=TEXT2, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "4_planted_effect.png"))
    plt.close(fig)

    # 5. group comparisons
    fig, ax = plt.subplots(figsize=(8, 3.4))
    order = ["yield: top vs bottom quarter, USA underground", "yield: top vs bottom quarter, USSR underground",
             "country: USA vs USSR", "setting: atmospheric vs underground"]
    g = [int((grp[grp.comparison == o].q < 0.05).sum()) for o in order]
    hbar(ax, ["High vs low yield,\nUSA underground", "High vs low yield,\nUSSR underground",
              "USA vs USSR", "Atmospheric vs\nunderground"], g)
    style(ax, "Placements that differ between groups of events (q < 0.05)",
          f"Out of {int((grp.comparison == order[0]).sum())} placements per comparison. "
          "Large counts track when and where each group tested, not astrology.")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "5_group_comparisons.png"))
    plt.close(fig)
    print("figures in", out)


if __name__ == "__main__":
    main()
