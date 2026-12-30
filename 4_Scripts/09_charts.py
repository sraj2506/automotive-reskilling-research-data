"""Charts generated ONLY from verified data. Each chart states its scope limits in a footnote.
Charts deliberately NOT produced (and why) are listed in 03_ANALYSIS/CHARTS/CHART_NOTES.md.
Palette: validated default categorical order (blue, orange, aqua) from the dataviz reference.
"""
import re
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "02_PROCESSED_DATA" / "CSV"
CMP = ROOT / "03_ANALYSIS" / "COMPARISON_TABLES"
OUT = ROOT / "03_ANALYSIS" / "CHARTS"
OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "figure.facecolor": SURF, "axes.facecolor": SURF,
                     "savefig.dpi": 200, "savefig.bbox": "tight"})
kpi = pd.read_csv(CSV / "kpi_register_verified.csv", dtype=str)
kpi = kpi[kpi.verification_status.str.startswith("VERIFIED")]


def note(fig, text, y=-0.02):
    fig.text(0.01, y, text, ha="left", va="top", fontsize=7, color=INK2, wrap=True)


# ---- Chart 1: training hours per employee, within-company series (separate panels, no cross-company comparison)
def series(ids):
    s = kpi[kpi.kpi_id.isin(ids)].copy()
    s["year"] = s.reporting_period.str[:4].astype(int); s["v"] = s.value.astype(float)
    return s.sort_values("year")


fig, axes = plt.subplots(1, 3, figsize=(14, 4.0), sharey=True)
ax = axes[0]
for ids, lab, col, mk in [
    (["VW_TH_EMP_2019", "VW_TH_EMP_2020", "VW_TH_EMP_2021"], "Excl. e-learning / web-based training (SR 2020-21)", BLUE, "o"),
    (["VW_TH_EMP_2022_R", "VW_TH_EMP_2023", "VW_TH_EMP_2024"], "Strategic KPI, active workforce (2022 restated)", ORANGE, "s"),
    (["VW_TH_EMP_2024_ESRS", "VW_TH_EMP_2025_ESRS"], "ESRS S1 metric (different coverage)", AQUA, "D")]:
    s = series(ids)
    ax.plot(s.year, s.v, color=col, lw=2, marker=mk, ms=6, mec=SURF, mew=1.5, label=lab)
    for x, y in zip(s.year, s.v):
        ax.annotate(f"{y:g}", (x, y), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7, color=INK)
ax.axhline(22.3, color=INK2, lw=1, ls="--"); ax.text(2015.1, 22.8, "Baseline 22.3 h (avg. 2015-19)", fontsize=7, color=INK2)
ax.axhline(30, color=INK2, lw=1, ls=":"); ax.text(2015.1, 30.5, "2030 target 30 h", fontsize=7, color=INK2)
ax.set_title("Volkswagen Group (global, group-wide)", loc="left", fontsize=10, color=INK)
ax.set_xlim(2014.6, 2025.6); ax.set_ylabel("Training hours per employee per year"); ax.legend(fontsize=7, frameon=False, loc="lower left")
ax = axes[1]
s = series([f"BMW_TH_EMP_{y}" for y in range(2020, 2026)])
ax.plot(s.year, s.v, color=BLUE, lw=2, marker="o", ms=6, mec=SURF, mew=1.5, label="Hours of training per employee (2020+)")
for x, y in zip(s.year, s.v):
    ax.annotate(f"{y:g}", (x, y), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7, color=INK)
s = series([f"BMWAG_ACAD_TARIFF_{y}" for y in range(2015, 2024)])
ax.plot(s.year, s.v, color=ORANGE, lw=2, marker="s", ms=6, mec=SURF, mew=1.5, label="BMW AG Academy, tariff employees (Germany)")
for x, y in zip(s.year, s.v):
    ax.annotate(f"{y:g}", (x, y), textcoords="offset points", xytext=(0, -12), ha="center", fontsize=7, color=INK)
ax.axvline(2019.5, color=INK2, lw=0.8, ls="--"); ax.text(2016.0, 28.3, "2015-19: reported in DAYS\n(4.1 -> 3.3 days/employee)", fontsize=6.5, color=INK2)
ax.set_title("BMW Group (global) + BMW AG Academy (Germany)", loc="left", fontsize=10, color=INK)
ax.set_xlim(2014.6, 2025.6); ax.legend(fontsize=7, frameon=False, loc="lower left")
ax = axes[2]
s = series([f"MB_QH_{y}" for y in range(2015, 2024)])
ax.plot(s.year, s.v, color=BLUE, lw=2, marker="o", ms=6, mec=SURF, mew=1.5, label="Qualification hours per employee (German entities)")
for x, y in zip(s.year, s.v):
    ax.annotate(f"{y:g}", (x, y), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7, color=INK)
for x, t, yy in [(2020.5, "Scope change\n(Daimler Truck spin-off)", 28.3), (2021.5, "Scope change\n(+MB IP, MB Mobility)", 24.3)]:
    ax.axvline(x, color=INK2, lw=0.8, ls="--"); ax.text(x + 0.08, yy, t, fontsize=6.5, color=INK2)
ax.set_title("Daimler AG / Mercedes-Benz Group (Germany only)", loc="left", fontsize=10, color=INK)
ax.set_xlim(2014.6, 2025.6); ax.set_ylim(0, 32); ax.legend(fontsize=7, frameon=False, loc="lower left")
fig.suptitle("Training hours per employee: within-company series (NOT comparable across companies)", x=0.01, ha="left", fontsize=11, color=INK)
note(fig, "Sources: VW SR 2020 p.92, SR 2021 p.77, SR 2023 p.102, AR 2022 p.201, AR 2024 pp.171/385, AR 2025 p.363; Daimler/MB SR 2019 p.177, SR 2020 p.142, SR 2021 p.201, "
          "SR 2022 p.171, SR 2023 p.132; BMW GR 2021 p.82, GR 2022 p.115, GR 2023 p.115, GR 2024 p.169, GR 2025 p.175, SVR 2017 p.169, SVR 2019 p.119, GR 2020 p.354, "
          "GR 2022 p.320, GR 2023 p.316. VW and BMW are group-wide (worldwide); MB covers German entities only; BMW AG Academy line covers one employee category in Germany. "
          "VW 2025 strategic KPI suspended; MB 2024-25 not located. Values verified against page text (kpi_register_verified.csv).")
fig.savefig(OUT / "01_training_hours_per_employee_within_company.png"); plt.close(fig)

# ---- Chart 2: initiative timeline (mentions in annual + sustainability reports)
pres = pd.read_csv(CMP / "initiative_presence_by_report_year.csv")
pres = pres[pres.mentioned]
fig, ax = plt.subplots(figsize=(10, 6.6))
rows = []
for co, col in [("Volkswagen Group", BLUE), ("BMW Group", ORANGE), ("Mercedes-Benz Group (Daimler AG until 2021)", AQUA)]:
    sub = pres[pres.company == co]
    order = sub.groupby("initiative_or_term").report_year.min().sort_values().index.tolist()
    for t in order:
        rows.append((co, t, col, sorted(sub[sub.initiative_or_term == t].report_year.astype(int))))
for i, (co, t, col, yrs) in enumerate(rows):
    y = len(rows) - i
    ax.plot([min(yrs), max(yrs)], [y, y], color=col, lw=1, alpha=0.5)
    ax.scatter(yrs, [y] * len(yrs), s=46, color=col, edgecolor=SURF, linewidth=1.5, zorder=3)
    ax.text(2014.4, y, f"{'VW' if co.startswith('Volks') else 'BMW' if co.startswith('BMW') else 'MB'} · {t}", ha="right", va="center", fontsize=8, color=INK)
ax.set_yticks([]); ax.set_xlim(2014.6, 2025.5); ax.set_xticks(range(2015, 2026))
for x in (2017.5, 2020.5, 2023.5):
    ax.axvline(x, color=INK2, lw=0.6, ls=":")
for x, lab in [(2016, "Period 1"), (2019, "Period 2"), (2022, "Period 3"), (2024.5, "Period 4")]:
    ax.text(x, len(rows) + 0.9, lab, ha="center", fontsize=7, color=INK2)
ax.set_ylim(0.3, len(rows) + 1.5); ax.grid(axis="y", visible=False)
ax.set_title("Reskilling/upskilling initiatives and digital terms: report-years in which each is mentioned", loc="left", fontsize=11, color=INK, pad=14)
note(fig, "Dots = the term appears at least once in that year's annual or sustainability report (text search, case-insensitive). A mention is not a launch date or an "
          "implementation measure. Document coverage differs by year (e.g. VW SR 2015-2016 and MB SR 2024-2025 not available/integrated). "
          "Data: 03_ANALYSIS/COMPARISON_TABLES/initiative_presence_by_report_year.csv.")
fig.savefig(OUT / "02_initiative_timeline_mentions.png"); plt.close(fig)

# ---- Chart 3: evidence coverage matrix (strategy matrix) - share of available report-years with >=1 evidence record
cmpd = pd.read_csv(CSV / "company_comparison_dataset.csv", dtype=str)
ev = pd.read_csv(CSV / "extracted_evidence_dataset.csv", dtype=str).fillna("")
ev = ev[ev.source_category == "Company"]
themes = sorted(t for t in ev.research_theme.unique() if t[:2].isdigit())
cos = ["Volkswagen Group", "BMW Group", "Mercedes-Benz Group (Daimler AG until 2021)"]
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
mat = np.full((len(themes), 3), np.nan)
avail = {c: set() for c in cos}
for r in cmpd.itertuples():
    if r.report_years_with_processed_documents != "none":
        avail[r.company] |= set(r.report_years_with_processed_documents.split(", "))
for j, c in enumerate(cos):
    if not avail[c]:
        continue
    for i, t in enumerate(themes):
        yrs = {y[:4] for y in ev[(ev.company_or_institution == c) & (ev.research_theme == t)].reporting_year if y[:4] in avail[c]}
        mat[i, j] = len(yrs) / len(avail[c])
cmap = LinearSegmentedColormap.from_list("seq", ["#e9f1fb", "#9cc3ef", BLUE, "#123f78"])
fig, ax = plt.subplots(figsize=(7.6, 6.2))
im = ax.imshow(np.nan_to_num(mat, nan=-1), cmap=cmap, vmin=0, vmax=1, aspect="auto")
for i in range(len(themes)):
    for j in range(3):
        if np.isnan(mat[i, j]):
            ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor="#efeeea", edgecolor=SURF, hatch="///", lw=0))
            ax.text(j, i, "no data", ha="center", va="center", fontsize=7, color=INK2)
        else:
            v = mat[i, j]
            ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=8, color="white" if v > 0.55 else INK)
ax.set_xticks(range(3)); ax.set_xticklabels(["Volkswagen", "BMW", "Mercedes-Benz"], fontsize=9)
ax.set_yticks(range(len(themes))); ax.set_yticklabels(themes, fontsize=8); ax.grid(False)
ax.set_xticks(np.arange(-.5, 3, 1), minor=True); ax.set_yticks(np.arange(-.5, len(themes), 1), minor=True)
ax.grid(which="minor", color=SURF, lw=2); ax.tick_params(which="minor", length=0)
cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02); cb.set_label("Share of report-years with evidence", fontsize=8); cb.outline.set_visible(False)
ax.set_title("Evidence coverage by theme (strategy matrix)", loc="left", fontsize=11, color=INK)
note(fig, "Cell = share of report-years (with processed company documents) in which at least one evidence record for the theme was found. It measures how often a theme is "
          f"REPORTED, not how strongly it is implemented. Report-years: VW {len(avail[cos[0]])}, BMW {len(avail[cos[1]])}, MB {len(avail[cos[2]])}.", y=0.0)
fig.savefig(OUT / "03_strategy_evidence_coverage_matrix.png"); plt.close(fig)

# ---- Chart 4: distribution of skill-gap related themes in external (non-company) sources
allev = pd.read_csv(CSV / "extracted_evidence_dataset.csv", dtype=str).fillna("")
allev = allev[(allev.source_category != "Company") & (allev.kpi_id == "")]
sel = ["05 Digital skill requirements", "06 Identified workforce skill gaps", "07 Reskilling programmes", "08 Upskilling programmes",
       "12 Vocational training and apprenticeships", "15 Implementation challenges"]
cats = [("Government/official statistics", BLUE), ("Industry/research institute/international organisation", ORANGE), ("Academic", AQUA)]
docs_n = {c: allev[allev.source_category == c].doc_id.nunique() for c, _ in cats}
fig, ax = plt.subplots(figsize=(9, 4.2))
h = 0.26
for k, (c, col) in enumerate(cats):
    vals = [int(((allev.source_category == c) & (allev.research_theme == t)).sum()) for t in sel]
    ys = np.arange(len(sel)) + (k - 1) * h
    ax.barh(ys, vals, height=h - 0.03, color=col, label=f"{c.split('/')[0]} ({docs_n[c]} docs)")
    for y, v in zip(ys, vals):
        ax.text(v + 1, y, str(v), va="center", fontsize=7, color=INK)
ax.set_yticks(np.arange(len(sel))); ax.set_yticklabels(sel, fontsize=8); ax.invert_yaxis(); ax.grid(axis="y", visible=False)
ax.set_xlabel("Evidence passages retrieved"); ax.legend(fontsize=7, frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0))
ax.set_title("Skill-gap related themes in government, industry and academic sources", loc="left", fontsize=11, color=INK)
note(fig, "Counts of retrieved passages (max. 6 per document and theme; 3 for academic papers). They show where each theme is discussed in the corpus, NOT how prevalent "
          "a skill gap is. Corpus composition (number and length of documents) drives the counts.")
fig.savefig(OUT / "04_skill_gap_theme_distribution_external_sources.png"); plt.close(fig)

# ---- Chart 5: Eurostat Germany vs EU27 (AI use by enterprises; digital skills of individuals)
eu = pd.read_csv(CSV / "eurostat_observations.csv")
fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
for ax, code, ttl in [(axes[0], "E_AI_TANY", "Enterprises (10+ employees) using at least one AI technology"),
                      (axes[1], "I_DSK2_BAB", "Individuals (16-74) with basic or above basic digital skills")]:
    s = eu[eu.indicator_code == code]
    for g, col, lab in [("DE", BLUE, "Germany"), ("EU27_2020", ORANGE, "EU27")]:
        q = s[s.geo_code == g].sort_values("time_period")
        ax.plot(q.time_period, q.value, color=col, lw=2, marker="o", ms=6, mec=SURF, mew=1.5, label=lab)
        other = s[s.geo_code != g].set_index("time_period").value
        for x, y in zip(q.time_period, q.value):
            above = y >= other.get(x, y)
            ax.annotate(f"{y:.1f}", (x, y), textcoords="offset points", xytext=(0, 8 if above else -13), ha="center", fontsize=7, color=INK)
    ax.set_title(ttl, loc="left", fontsize=9, color=INK); ax.set_ylabel("% ")
    lo, hi = s.value.min(), s.value.max(); ax.set_ylim(lo - (hi - lo) * 0.15, hi + (hi - lo) * 0.15); ax.set_xticks(sorted(s.time_period.unique()))
    ax.legend(fontsize=7, frameon=False)
fig.suptitle("Germany vs EU27: AI adoption and digital skills (context indicators)", x=0.01, ha="left", fontsize=11, color=INK)
note(fig, "Source: Eurostat isoc_eb_ai (all NACE activities excl. financial; not manufacturing-specific) and isoc_sk_dskl_i21 (whole population, not workforce). "
          "Years shown are those published. Retrieved via Eurostat API; see eurostat_observations.csv.")
fig.savefig(OUT / "05_eurostat_DE_vs_EU_ai_digital_skills.png"); plt.close(fig)

(OUT / "CHART_NOTES.md").write_text("""# Chart notes

| # | File | Data | Status |
|---|------|------|--------|
| 1 | 01_training_hours_per_employee_within_company.png | Verified KPI register | Produced as **within-company** series only (three panels). VW and BMW (group-wide, global) and Mercedes-Benz (German entities) use different definitions, populations and scopes, so the two panels must not be compared with each other. Methodology breaks are marked. |
| 2 | (employee training participation) | – | **Not produced.** Participation counts are not comparable: VW reports 'qualification activities'/'courses'/'Number' (2017-2021, unit changes), VW AG reports cumulative lower-bound programme counts, Mercedes-Benz reports programme-level counts (D.SHIFT), and BMW reports training *participations* (one employee can be counted several times) for 2020-2023 only. No comparable participation series exists. |
| 3/4 | 02_initiative_timeline_mentions.png | Text search of annual & sustainability reports | Shows the report-years in which named initiatives/terms are **mentioned**. A mention is not a launch date. |
| 5 | 03_strategy_evidence_coverage_matrix.png | Evidence dataset | Coverage of themes across report-years (reporting intensity, not implementation). BMW is shown as 'no data'. |
| 6 | 04_skill_gap_theme_distribution_external_sources.png | Evidence dataset (non-company sources) | Passage counts. Shows where themes are discussed, not how prevalent skill gaps are. |
| + | 05_eurostat_DE_vs_EU_ai_digital_skills.png | Eurostat API | Comparable (same survey/definition for DE and EU27 in each year). Context only: not automotive-specific. |

No chart ranks the companies. A cross-company training-expenditure chart was not produced because scopes and definitions differ (VW Group global excl. vocational training; BMW Group global incl. vocational training; MB German entities incl. dual studies).
""", encoding="utf-8")
print("charts written:", sorted(p.name for p in OUT.glob("*.png")))
