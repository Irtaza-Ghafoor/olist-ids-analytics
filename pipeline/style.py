"""Shared chart style for all notebooks (one consistent, presentation-ready look)."""
import matplotlib.pyplot as plt, matplotlib as mpl

NAVY, TEAL, CORAL, GOLD, GREY, LIGHT = "#14213D", "#0F9D8A", "#E4572E", "#F2A541", "#6B7A90", "#E8EDF4"
PALETTE = [TEAL, NAVY, GOLD, CORAL, "#5B8DEF", "#9B5DE5", "#43AA8B", "#F28482"]


def apply():
    mpl.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
        "font.family": "Segoe UI", "font.size": 10.5,
        "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.labelcolor": GREY, "axes.edgecolor": "#C9D2E0", "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": LIGHT, "grid.linewidth": 0.8, "axes.axisbelow": True,
        "xtick.color": GREY, "ytick.color": GREY, "legend.frameon": False,
        "axes.prop_cycle": mpl.cycler(color=PALETTE),
    })


def save(fig, name, folder="../reports/figures"):
    import os
    os.makedirs(folder, exist_ok=True)
    fig.savefig(f"{folder}/{name}.png", facecolor="white")
