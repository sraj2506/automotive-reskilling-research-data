"""Register documents that the researcher downloaded manually in a web browser from the
official URL (used for BMW Group, whose website blocks scripted clients).

For every row of manifest_archive_pending.csv whose file exists at
01_RAW_DOCUMENTS/<folder>/<doc_id>.pdf, the file is integrity-checked (same checks as
01_download_documents.py), hashed, and appended to logs/download_log.csv with
fetch_route = "manual browser download by researcher from official URL".
Rows without a file are left as 'unavailable' in the source register.
"""
import csv, hashlib, sys
from datetime import date, datetime
from pathlib import Path
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent))
LOG = ROOT / "logs" / "download_log.csv"
rows = list(csv.DictReader(open(LOG, encoding="utf-8")))
fields = list(rows[0].keys())
have = {r["doc_id"] for r in rows if r["status"] == "downloaded"}
added = []
manifests = ["manifest_archive_pending.csv", "manifest_gov_industry.csv"]  # gov: sources refused to scripts (e.g. OECD 403)
for m in (row for name in manifests for row in csv.DictReader(open(ROOT / "scripts" / name, encoding="utf-8"))):
    f = ROOT / "01_RAW_DOCUMENTS" / m["folder"] / f"{m['doc_id']}.pdf"
    if m["doc_id"] in have or not f.exists():
        continue
    rows = [r for r in rows if r["doc_id"] != m["doc_id"]]  # replace an earlier 'failed' record
    try:
        d = pymupdf.open(f); n = d.page_count; d.load_page(n - 1); d.close(); status, note = "downloaded", "ok"
    except Exception as e:  # noqa: BLE001
        n, status, note = 0, "corrupt", f"PyMuPDF failed: {e}"
    rows.append({
        "doc_id": m["doc_id"], "organisation": m["organisation"], "folder": m["folder"], "doc_type": m["doc_type"].replace(" (HTML full report)", " (PDF)"),
        "reporting_year": m["reporting_year"], "title": m["title"].replace(" (HTML full report)", ""), "official_url": m["official_url"], "landing_page": m["landing_page"],
        "fetch_route": "manual browser download by researcher from official URL", "fetched_from": m["official_url"],
        "final_url": m["official_url"], "content_type": "application/pdf", "status": status,
        "note": note + "; file saved by researcher, renamed to doc_id; file modification date "
                + datetime.fromtimestamp(f.stat().st_mtime).date().isoformat(),
        "pages": n, "bytes": f.stat().st_size, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
        "local_path": str(f.relative_to(ROOT.parent)), "download_date": datetime.fromtimestamp(f.stat().st_mtime).date().isoformat(),
    })
    added.append(m["doc_id"])
with open(LOG, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=fields); w.writeheader(); w.writerows(rows)
print(f"registered {len(added)}: {added}")
