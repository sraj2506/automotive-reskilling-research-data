"""For academic papers whose primary open-access PDF could not be downloaded (publisher
refused scripted access or returned an HTML page), look up ALL open-access locations
OpenAlex lists for the work (repositories such as PubMed Central, university repositories,
arXiv, Zenodo) and write a manifest of the alternative legal PDF URLs.

Output: scripts/manifest_academic_alt.csv (same columns as the other manifests).
Only locations flagged is_oa=True with a pdf_url are used. Publisher URLs that already
failed are skipped. No paywalled or unauthorised sources are used.
"""
import csv, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
log = list(csv.DictReader(open(ROOT / "logs" / "download_log.csv", encoding="utf-8")))
failed = {r["doc_id"]: r for r in log if r["doc_id"].startswith("ACA_") and r["status"] in ("failed", "corrupt")}
S = requests.Session(); S.headers["User-Agent"] = "academic-thesis-research (non-commercial)"
rows, report = [], []
for did, r in failed.items():
    wid = did.split("_", 1)[1]
    try:
        w = S.get(f"https://api.openalex.org/works/{wid}", timeout=60).json()
    except Exception as e:  # noqa: BLE001
        report.append((did, f"lookup failed: {e}")); continue
    cands = []
    for loc in w.get("locations", []):
        pdf = loc.get("pdf_url")
        if loc.get("is_oa") and pdf and pdf != r["official_url"]:
            src = (loc.get("source") or {}).get("display_name", "")
            cands.append((0 if (loc.get("source") or {}).get("type") == "repository" else 1, pdf, src, loc.get("license") or ""))
    cands.sort()
    if not cands:
        report.append((did, "no alternative OA PDF location")); continue
    _, pdf, src, lic = cands[0]
    rows.append({"doc_id": did, "organisation": r["organisation"], "folder": "ACADEMIC_PAPERS",
                 "doc_type": "Journal article (open access, alternative location)", "reporting_year": r["reporting_year"],
                 "title": r["title"], "official_url": pdf, "fetch_url": "",
                 "fetch_route": f"direct (alternative legal OA location per OpenAlex: {src}; licence: {lic or 'not stated'})",
                 "landing_page": r["landing_page"], "format": "pdf"})
    report.append((did, f"alternative: {src}"))
    time.sleep(0.5)
with open(ROOT / "scripts" / "manifest_academic_alt.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["doc_id", "organisation", "folder", "doc_type", "reporting_year", "title", "official_url",
                                      "fetch_url", "fetch_route", "landing_page", "format"])
    w.writeheader(); w.writerows(rows)
for d, m in report:
    print(d, "|", m)
print(f"alternatives found: {len(rows)} of {len(failed)}")
