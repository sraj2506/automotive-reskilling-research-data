"""Thesis-style figures for Chapter 4 (no in-chart titles; captions and sources are set in LaTeX).
Rules: only verified data; each company in its own panel (no cross-company ranking);
years that are not reported stay empty (never drawn as zero); scope breaks are marked.
Data (THESIS_RESEARCH_DATA):
  02_PROCESSED_DATA/CSV/kpi_register_verified.csv          (values verified on the source page)
  02_PROCESSED_DATA/CSV/extracted_evidence_dataset.csv     (theme coding of company documents)
  02_PROCESSED_DATA/CSV/company_comparison_dataset.csv     (report-years with processed documents)
  03_ANALYSIS/COMPARISON_TABLES/initiative_presence_by_report_year.csv
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).parent
RD = HERE.parents[1] / "THESIS_RESEARCH_DATA"
CSV = RD / "02_PROCESSED_DATA" / "CSV"
CMP = RD / "03_ANALYSIS" / "COMPARISON_TABLES"
OUT = HERE.parent / "figures"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID = "#111111", "#4a4a4a", "#e2e2e2"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"], "font.size": 9,
                     "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.6, "savefig.dpi": 300, "savefig.bbox": "tight", "legend.frameon": False})

kpi = pd.read_csv(CSV / "kpi_register_verified.csv", dtype=str)
kpi = kpi[kpi.verification_status.str.startswith("VERIFIED")]


def series(ids):
    s = kpi[kpi.kpi_id.isin(ids)].copy()
    s["year"] = s.reporting_period.str[:4].astype(int)
    s["v"] = s.value.astype(float)
    return s.sort_values("year")


def line(ax, s, col, mk, lab, dy=6):
    ax.plot(s.year, s.v, color=col, lw=1.6, marker=mk, ms=4, label=lab)
    for x, y in zip(s.year, s.v):
        ax.annotate(f"{y:g}", (x, y), textcoords="offset points", xytext=(0, dy), ha="center", fontsize=6.5, color=INK)


# Figure: training hours per employee, within-company series
fig, axes = plt.subplots(1, 3, figsize=(6.3, 2.9), sharey=True)
ax = axes[0]
for ids, lab, col, mk in [
        (["VW_TH_EMP_2019", "VW_TH_EMP_2020", "VW_TH_EMP_2021"], "Excl. e-learning (SR 2020-21)", BLUE, "o"),
        (["VW_TH_EMP_2022_R", "VW_TH_EMP_2023", "VW_TH_EMP_2024"], "Strategic KPI (2022 restated)", ORANGE, "s"),
        (["VW_TH_EMP_2024_ESRS", "VW_TH_EMP_2025_ESRS"], "ESRS S1 metric", AQUA, "D")]:
    line(ax, series(ids), col, mk, lab, dy=6 if col != AQUA else -10)
ax.set_title("(a) Volkswagen Group\n(worldwide)", fontsize=8, loc="left", color=INK)
ax.set_ylabel("Training hours per employee and year")
ax = axes[1]
line(ax, series([f"BMW_TH_EMP_{y}" for y in range(2017, 2026)]), BLUE, "o", "Hours of training per employee")
ax.set_title("(b) BMW Group\n(worldwide)", fontsize=8, loc="left", color=INK)
ax = axes[2]
s = series([f"MB_QH_{y}" for y in range(2015, 2024)])
ax.plot(s.year, s.v, color=BLUE, lw=1.6, marker="o", ms=4, label="Qualification hours per employee")
for x, y in zip(s.year, s.v):
    ax.annotate(f"{y:g}", (x, y), textcoords="offset points", xytext=(0, -10 if x in (2020, 2021) else 6), ha="center", fontsize=6.5, color=INK)
for x in (2020.5, 2021.5):
    ax.axvline(x, color=INK2, lw=0.7, ls="--")
ax.text(2020.4, 29, "scope\nchanges", fontsize=6.5, color=INK2, ha="right")
ax.set_title("(c) Daimler AG / Mercedes-Benz\n(German entities)", fontsize=8, loc="left", color=INK)
for ax in axes:
    ax.set_xlim(2014.5, 2025.5); ax.set_xticks([2015, 2017, 2019, 2021, 2023, 2025]); ax.tick_params(labelsize=7)
    ax.legend(fontsize=6.3, loc="lower left")
axes[0].set_ylim(0, 32)
fig.tight_layout(w_pad=0.6)
fig.savefig(OUT / "fig_ch4_training_hours.png"); plt.close(fig)

# Figure: BMW AG Academy training hours by employee category
fig, ax = plt.subplots(figsize=(6.2, 2.6))
line(ax, series([f"BMWAG_ACAD_TARIFF_{y}" for y in range(2015, 2024)]), BLUE, "o", "Tariff employees", dy=-11)
line(ax, series([f"BMWAG_ACAD_MEISTER_{y}" for y in range(2015, 2024)]), ORANGE, "s", "Master craftsmen (Meister)")
ax.set_xticks(range(2015, 2024)); ax.set_xlim(2014.6, 2023.4); ax.set_ylim(0, 78)
ax.set_ylabel("Average training hours\nper employee and year"); ax.legend(fontsize=7.5, loc="upper left")
fig.tight_layout()
fig.savefig(OUT / "fig_ch4_bmw_academy.png"); plt.close(fig)

# Figure: vocational trainees / apprentices, within-company panels (gaps stay gaps)
fig, axes = plt.subplots(1, 3, figsize=(6.3, 2.6))
for ax, prefix, ttl, col in [(axes[0], "VW_TRN_", "(a) Volkswagen Group: young people\nin vocational training (worldwide)", BLUE),
                             (axes[1], "BMW_APP_", "(b) BMW Group: apprentices and\nyoung-talent participants", BLUE),
                             (axes[2], "MB_TRN_", "(c) Daimler AG: apprentices\nand trainees (worldwide)", BLUE)]:
    s = series(kpi[kpi.kpi_id.str.startswith(prefix)].kpi_id)
    full = pd.Series(np.nan, index=range(s.year.min(), s.year.max() + 1))
    full.loc[s.year.values] = s.v.values
    ax.plot(full.index, full.values / 1000, color=col, lw=1.6, marker="o", ms=4)
    for x, y in full.dropna().items():
        ax.annotate(f"{y / 1000:.1f}", (x, y / 1000), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=6, color=INK)
    lo, hi = s.v.min() / 1000, s.v.max() / 1000
    ax.set_ylim(lo - (hi - lo) * 0.6, hi + (hi - lo) * 0.6)
    ax.set_xlim(2014.5, 2025.5); ax.set_xticks([2015, 2017, 2019, 2021, 2023, 2025]); ax.tick_params(labelsize=7)
    ax.set_title(ttl, fontsize=8, loc="left", color=INK)
axes[0].set_ylabel("Persons (thousands, year-end)")
fig.tight_layout(w_pad=0.8)
fig.savefig(OUT / "fig_ch4_trainees.png"); plt.close(fig)

# Figure: report-years in which named initiatives and terms are mentioned
pres = pd.read_csv(CMP / "initiative_presence_by_report_year.csv")
pres = pres[pres.mentioned]
rows = []
for co, col, short in [("Volkswagen Group", BLUE, "VW"), ("BMW Group", ORANGE, "BMW"),
                       ("Mercedes-Benz Group (Daimler AG until 2021)", AQUA, "MB")]:
    sub = pres[pres.company == co]
    for t in sub.groupby("initiative_or_term").report_year.min().sort_values().index:
        rows.append((short, t, col, sorted(sub[sub.initiative_or_term == t].report_year.astype(int))))
fig, ax = plt.subplots(figsize=(6.3, 0.165 * len(rows) + 0.6))
for i, (short, t, col, yrs) in enumerate(rows):
    y = len(rows) - i
    ax.plot([min(yrs), max(yrs)], [y, y], color=col, lw=0.8, alpha=0.5)
    ax.scatter(yrs, [y] * len(yrs), s=11, color=col, zorder=3)
    ax.text(2014.3, y, f"{short}: {t}", ha="right", va="center", fontsize=6.5, color=INK)
for x in (2017.5, 2020.5, 2023.5):
    ax.axvline(x, color=INK2, lw=0.6, ls=":")
ax.set_yticks([]); ax.set_xlim(2014.6, 2025.4); ax.set_xticks(range(2015, 2026)); ax.tick_params(labelsize=7)
ax.set_ylim(0.3, len(rows) + 0.7); ax.grid(axis="y", visible=False); ax.spines["left"].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "fig_ch4_timeline.png"); plt.close(fig)

print("ok", len(rows), "timeline rows")
