"""Select the core academic literature set and build the OA-PDF download manifest.

Selection (documented in METHODOLOGY.md):
  core  = screened OpenAlex record whose TITLE contains a context term
          (automotive / Industry 4.0 / smart manufacturing / manufacturing) AND a
          workforce term (skill, competence, qualification, training, reskilling,
          upskilling, learning, workforce, employee, worker, human, labour, job,
          employment, education)
  priority = core AND (title/abstract mentions Germany/German OR automotive)
             OR core AND among the 25 most-cited core records
Only legally open-access PDFs (OpenAlex best_oa_location.pdf_url) of priority
records are downloaded. Others are kept as metadata-only records.
"""
import csv, re
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "02_PROCESSED_DATA" / "CSV"
d = pd.read_csv(CSV / "academic_literature_screened.csv")
t = d.title.fillna("")
txt = (d.title.fillna("") + " " + d.abstract.fillna(""))
core = t.str.contains(r"automotive|automobile|car |industry 4\.0|industrie 4\.0|smart manufactur|smart factor|manufactur", case=False, regex=True) & \
       t.str.contains(r"skill|competenc|qualif|training|reskill|upskill|learning|workforce|employee|worker|human|labou?r|job|employment|education", case=False, regex=True)
d = d[core].copy()
d["mentions_germany"] = txt[core].str.contains(r"German|Germany|Deutschland", case=False, regex=True)
d["mentions_automotive"] = txt[core].str.contains(r"automotive|automobile|car manufactur|vehicle manufactur|car industry", case=False, regex=True)
d = d.sort_values("cited_by_count", ascending=False)
top = set(d.head(25).openalex_id)
d["priority"] = d.mentions_germany | d.mentions_automotive | d.openalex_id.isin(top)
d["selection_tier"] = d.priority.map({True: "priority", False: "core"})
d.to_csv(CSV / "academic_literature_core.csv", index=False)

rows = []
for _, r in d[d.priority & d.oa_pdf_url.notna()].iterrows():
    pid = "ACA_" + r.openalex_id.rsplit("/", 1)[-1]
    rows.append({
        "doc_id": pid, "organisation": r.journal, "folder": "ACADEMIC_PAPERS", "doc_type": "Journal article (open access)",
        "reporting_year": int(r.publication_year), "title": r.title, "official_url": r.oa_pdf_url, "fetch_url": "",
        "fetch_route": "direct (legal OA location per OpenAlex; licence: %s)" % (r.oa_license if isinstance(r.oa_license, str) else "not stated"),
        "landing_page": r.doi_url if isinstance(r.doi_url, str) else r.oa_landing_url, "format": "pdf"})
with open(ROOT / "scripts" / "manifest_academic.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(f"core={len(d)} priority={int(d.priority.sum())} germany={int(d.mentions_germany.sum())} automotive={int(d.mentions_automotive.sum())} oa_pdf_to_fetch={len(rows)}")
