"""Thesis-style figures for Chapter 2 (no in-chart titles; captions and sources are set in LaTeX).
Data:
  - Eurostat JSON-stat extract: THESIS_RESEARCH_DATA/02_PROCESSED_DATA/CSV/eurostat_observations.csv
  - IW survey figures verified on page: THESIS_RESEARCH_DATA/02_PROCESSED_DATA/CSV/gov_kpi_register_verified.csv
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).parent
DATA = HERE.parents[1] / "THESIS_RESEARCH_DATA" / "02_PROCESSED_DATA" / "CSV"
OUT = HERE.parent / "figures"
BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, INK2, GRID = "#111111", "#4a4a4a", "#e2e2e2"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"], "font.size": 9,
                     "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.6, "savefig.dpi": 300, "savefig.bbox": "tight", "legend.frameon": False})

# Figure: Germany vs EU27 (Eurostat)
eu = pd.read_csv(DATA / "eurostat_observations.csv")
fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.6))
for ax, code, ylab, ttl in [(axes[0], "E_AI_TANY", "% of enterprises", "(a) Enterprises using at least one AI technology"),
                            (axes[1], "I_DSK2_BAB", "% of individuals", "(b) Individuals with at least basic digital skills")]:
    s = eu[eu.indicator_code == code]
    for g, col, lab, mk in [("DE", BLUE, "Germany", "o"), ("EU27_2020", ORANGE, "EU27", "s")]:
        q = s[s.geo_code == g].sort_values("time_period")
        other = s[s.geo_code != g].set_index("time_period").value
        ax.plot(q.time_period, q.value, color=col, lw=1.8, marker=mk, ms=4.5, label=lab)
        for x, y in zip(q.time_period, q.value):
            ax.annotate(f"{y + 1e-9:.1f}", (x, y), textcoords="offset points", xytext=(0, 6 if y >= other.get(x, y) else -11),
                        ha="center", fontsize=7, color=INK)
    lo, hi = s.value.min(), s.value.max(); ax.set_ylim(lo - (hi - lo) * 0.2, hi + (hi - lo) * 0.2)
    ax.set_xticks(sorted(s.time_period.unique())); ax.set_ylabel(ylab); ax.set_title(ttl, fontsize=8.5, loc="left", color=INK)
axes[0].legend(fontsize=7.5, loc="upper left")
fig.tight_layout()
fig.savefig(OUT / "fig_ch2_eurostat_de_eu.png"); plt.close(fig)

# Figure: IW survey 2023 - automotive firms vs comparison group
g = pd.read_csv(DATA / "gov_kpi_register_verified.csv").set_index("kpi_id")
items = [("Affected by the ecological and\ndigital transformation", "IW_AUTO_AFFECTED_2023", "IW_ALL_AFFECTED_2023", "all sectors"),
         ("Training needs in soft skills", "IW_AUTO_SOFTSKILL_NEED_2023", "IW_OTHER_SOFTSKILL_NEED_2023", "other sectors"),
         ("Large or medium training needs\nin technical competences", "IW_AUTO_HARDSKILL_NEED_2023", "IW_OTHER_HARDSKILL_NEED_2023", "other sectors"),
         ("Training costs named as a\ncentral barrier", "IW_COST_BARRIER_AUTO_2023", "IW_OTHER_COST_BARRIER_2023", "other sectors")]
fig, ax = plt.subplots(figsize=(6.2, 2.9))
h = 0.36
for k, (lab, a, b, grp) in enumerate(items):
    va, vb = float(g.loc[a, "value"]), float(g.loc[b, "value"])
    ax.barh(k - h / 2, va, height=h - 0.04, color=BLUE, label="Automotive firms" if k == 0 else None)
    ax.barh(k + h / 2, vb, height=h - 0.04, color=ORANGE, label="Comparison group" if k == 0 else None)
    ax.text(va + 1, k - h / 2, f"{va:g}", va="center", fontsize=7.5, color=INK)
    ax.text(vb + 1, k + h / 2, f"{vb:g} ({grp})", va="center", fontsize=7.5, color=INK)
ax.set_yticks(range(len(items))); ax.set_yticklabels([i[0] for i in items], fontsize=8); ax.invert_yaxis()
ax.set_xlim(0, 100); ax.set_xlabel("% of firms surveyed"); ax.grid(axis="y", visible=False)
ax.legend(fontsize=7.5, loc="lower right")
fig.tight_layout()
fig.savefig(OUT / "fig_ch2_iw_survey.png"); plt.close(fig)

print("ok")
