"""Generate the appendix tables (LaTeX longtables) directly from the research data.
Output: THESIS_LATEX/chapters/appendix_tables/A_sources.tex, B_coding.tex, C_observations.tex, D_matrix.tex
Data (THESIS_RESEARCH_DATA): source_register.csv, 06_extract_evidence.py (theme lexicon),
kpi_register_verified.csv, gov_kpi_register_verified.csv, comparison_matrix_VW_BMW_MB.csv
"""
import re
from pathlib import Path
import pandas as pd

HERE = Path(__file__).parent
RD = HERE.parents[1] / "THESIS_RESEARCH_DATA"
CSV = RD / "02_PROCESSED_DATA" / "CSV"
OUT = HERE.parent / "chapters" / "appendix_tables"
OUT.mkdir(exist_ok=True)


# long words are hyphenated at syllable boundaries; only IDs may still break without a hyphen
HYPH = {w.replace("-", ""): w.replace("-", r"\-") for w in (
    "Abschluss-bericht Antriebs-strangs Arbeitsmarkt-situation Automobil-branche Automobil-industrie "
    "Automobil-wirtschaft Beschäftigungs-perspektiven Elektri-fizierung Fahrzeug-elektri-fizierung "
    "Fortsetzungs-papier Personen-kraft-wagen Trans-formations-dialog Umsetzungs-bericht Weiter-bildungs-bedarfe "
    "Weiter-bildungs-strategie Weiter-entwicklung Ausbildungs-beruf Automati-sierung Berufs-ausbildung "
    "Beschäftigungs-sicherung Digitali-sierung Heraus-forderung Qualifikations-lücke Umquali-fizierung "
    "Weiter-bildungs-ausgaben Weiter-bildungs-kosten Weiter-bildungs-stunden Zukunfts-kompetenz apprentice-ships ").split()}


def esc(s):
    s = str(s)
    for a, b in [("≈", "approx. "), ("→", "to"), ("‐", "-"), ("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("…", "...")]:
        s = s.replace(a, b)
    s = s.replace("\\", r"\textbackslash{}")
    for a, b in [("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"), ("_", "\x00"), ("{", r"\{"), ("}", r"\}"),
                 ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}")]:
        s = s.replace(a, b)
    s = s.replace("\\textbackslash\\{\\}", r"\textbackslash{}")
    s = s.replace("€", r"\euro{}")
    s = s.replace("\x00", r"\_\allowbreak{}")
    s = re.sub(r"[^\W\d_]+", lambda m: HYPH.get(m.group(0), m.group(0)), s)
    s = re.sub(r"[A-Za-z]{15,}", lambda m: r"\allowbreak{}".join(m.group(0)[i:i + 10] for i in range(0, len(m.group(0)), 10)), s)
    s = re.sub(r'"([^"]*)"', r"``\1''", s)
    return s


def longtable(cols, head, rows, size=r"\footnotesize"):
    # full grid: vertical rules between all columns, a horizontal rule after every row;
    # the widest column is narrowed by the outer padding and the rules so the table keeps text width
    cw = re.findall(r"L\{([\d.]+)cm\}", cols); w = max(range(len(cw)), key=lambda n: float(cw[n]))
    delta = (2 * 3 + (len(cw) + 1) * 0.4) / 28.4527
    cw[w] = "%.2f" % (float(cw[w]) - delta)
    spec = "|" + "|".join("L{%scm}" % c for c in cw) + "|"
    L = [r"{" + size, r"\setlength{\tabcolsep}{3pt}", r"\begin{longtable}{" + spec + "}", r"\hline",
         " & ".join(rf"\textbf{{{h}}}" for h in head) + r" \\", r"\hline", r"\endhead",
         r"\multicolumn{%d}{r}{\textit{continued on next page}} \\" % len(head), r"\endfoot", r"\endlastfoot"]
    for i, r in enumerate(rows):  # partial rule when the next row continues the same group (empty first cell)
        grouped = i + 1 < len(rows) and not str(rows[i + 1][0]).strip()
        L += [" & ".join(r) + r" \\", r"\cline{2-%d}" % len(head) if grouped else r"\hline"]
    L += [r"\end{longtable}", "}"]
    return "\n".join(L) + "\n"


# A: source register (documents analysed: company, government, industry; academic summarised)
s = pd.read_csv(CSV / "source_register.csv", dtype=str).fillna("")
s = s[s.status == "downloaded"]
cat = {"Primary company report/publication": "Company", "Official government body / statistics office": "Government",
       "Research institute / industry association / international organisation": "Institute"}
rows = []
for c in cat:
    for r in s[s.source_category == c].sort_values("source_id").itertuples():
        route = "manual browser download" if r.access_route.startswith("manual") else ("API" if "api" in r.access_route.lower() else "scripted download")
        rows.append([esc(r.source_id), esc(cat[c]), esc(r.document_title.split(" (publication id")[0]), esc(r.reporting_period if r.reporting_period not in ("", "nan") else "n/a"), route])
n_acad = (s.source_category.str.startswith("Academic")).sum()
A = longtable(r"L{3.0cm}L{1.7cm}L{5.6cm}L{1.6cm}L{2.2cm}", ["ID", "Type", "Document", "Period", "Access route"], rows)
A += (rf"\noindent{{\footnotesize Note: {len(rows)} company, government and institute documents are listed. In addition, 177 academic records, "
      rf"{n_acad} of them with open-access full text, were used as context (research data folder, \texttt{{SOURCE\_REGISTER.csv}}). "
      r"Six content duplicates of Volkswagen reports and two incomplete downloads are registered but were not analysed.}" + "\n")
(OUT / "A_sources.tex").write_text(A, encoding="utf-8")

# B: coding scheme from the lexicon in 06_extract_evidence.py
src = (RD / "scripts" / "06_extract_evidence.py").read_text(encoding="utf-8")
src = re.sub(r"\n\s+#[^\n]*", "", src)              # drop comment lines inside the lexicon
src = re.sub(r",\s*\n\s+r\"", ", r\"", src)         # join entries that span several lines
rows = []
for name, body in re.findall(r'^\s*"(\d\d [^"]+)": T\((.*)\),\s*$', src, re.M):
    pats = re.findall(r'r"([^"]+)"', body)
    clean = []
    for p in pats:
        q = p.replace(r"\b", "").replace(r"\.", ".").replace(r"\w*", "*").replace("-?", "-").replace("?", "").replace("(s)", "s")
        q = re.sub(r"\[([a-zA-Z])[a-zA-Z]*\]", r"\1", q)
        clean.append(q)
    rows.append([esc(name), esc("; ".join(clean))])
B = longtable(r"L{4.0cm}L{10.6cm}", ["Theme", "Search terms (English and German; simplified notation; | means ``or'')"], rows)
B += (r"\noindent{\footnotesize Note: themes 01--04 and 13--15 are assigned only when a workforce-related term occurs in the same passage; "
      r"themes 14 and 15 additionally require a skills or training term. Tables of contents and GRI/ESRS index pages are excluded.}" + "\n")
(OUT / "B_coding.tex").write_text(B, encoding="utf-8")

# C: verified quantitative observations
k = pd.concat([pd.read_csv(CSV / "kpi_register_verified.csv", dtype=str), pd.read_csv(CSV / "gov_kpi_register_verified.csv", dtype=str)]).fillna("")
k = k[k.verification_status.str.startswith("VERIFIED")]
rows = []
for r in k.itertuples():
    v = float(r.value)
    val = f"{v:,.0f}" if abs(v) >= 1000 else f"{v:g}"
    rows.append([esc(r.kpi_id), esc(r.metric), esc(r.reporting_period), esc(val), esc(r.unit), esc(f"{r.doc_id}, p. {r.pdf_page}")])
C = longtable(r"L{3.0cm}L{4.0cm}L{1.5cm}L{1.1cm}L{1.8cm}L{2.0cm}", ["ID", "Metric", "Period", "Value", "Unit", "Document, PDF page"], rows, size=r"\scriptsize")
C += (rf"\noindent{{\footnotesize Note: {len(rows)} observations; each value and a verbatim anchor passage were confirmed on the stated PDF page by "
      r"script (\texttt{05\_verify\_kpi\_register.py}). Scope and definition notes for every observation are kept in the research data folder.}" + "\n")
(OUT / "C_observations.tex").write_text(C, encoding="utf-8")

# D: comparison matrix with source quotes
m = pd.read_csv(RD / "03_ANALYSIS" / "COMPARISON_TABLES" / "comparison_matrix_VW_BMW_MB.csv", dtype=str).fillna("")
rows = []
for r in m.itertuples(index=False):
    for co, i in [("Volkswagen", 2), ("BMW", 4), ("Mercedes-Benz", 6)]:
        q = re.sub(r"\s*\[EV-[0-9A-F]+\]", "", r[i]).replace(" | ", "; ")
        rows.append([esc(r[0]) if co == "Volkswagen" else "", co, esc(q)])
D = longtable(r"L{3.0cm}L{1.9cm}L{9.5cm}", ["Dimension", "Company", "Document, PDF page and verbatim quote"], rows)
D += (r"\noindent{\footnotesize Note: all 62 quotes were found verbatim on the stated PDF pages by script (\texttt{08\_build\_outputs.py}).}" + "\n")
(OUT / "D_matrix.tex").write_text(D, encoding="utf-8")
print("A", len(s[s.source_category.isin(cat)]), "B", B.count(r"\\") - 2, "C", len(k), "D", len(m))
