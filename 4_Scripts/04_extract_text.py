"""Extract page-level text from every downloaded document.

Output per document: 02_PROCESSED_DATA/EXTRACTED_TEXT/<doc_id>.jsonl
  one JSON object per page: {"doc_id", "pdf_page" (1-based physical page),
  "printed_page" (page label printed in the PDF if the PDF defines labels), "text"}
HTML pages are stored as a single "page" (pdf_page = 1) with tags stripped.
CSV dataset extracts are not text-extracted (they are processed in 06_*.py).
Writes logs/extraction_log.csv with per-document status.
"""
import csv, json, logging
from pathlib import Path
import pymupdf
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "01_RAW_DOCUMENTS"
OUT = ROOT / "02_PROCESSED_DATA" / "EXTRACTED_TEXT"
OUT.mkdir(parents=True, exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                    handlers=[logging.FileHandler(ROOT / "logs" / "extract.log"), logging.StreamHandler()])

rows = []
for f in sorted(RAW.rglob("*")):
    if f.suffix not in (".pdf", ".html") or f.name.endswith(".part") or "_duplicate_downloads" in f.parts:
        continue
    did = f.stem
    dest = OUT / f"{did}.jsonl"
    try:
        n_chars = 0
        with open(dest, "w", encoding="utf-8") as out:
            if f.suffix == ".pdf":
                doc = pymupdf.open(f)
                for i, page in enumerate(doc):
                    txt = page.get_text("text")  # content-stream order keeps multi-column text in reading order
                    label = page.get_label() if hasattr(page, "get_label") else ""
                    n_chars += len(txt)
                    out.write(json.dumps({"doc_id": did, "pdf_page": i + 1, "printed_page": label or "", "text": txt}, ensure_ascii=False) + "\n")
                pages = doc.page_count
                doc.close()
            else:
                soup = BeautifulSoup(f.read_text(encoding="utf-8", errors="replace"), "html.parser")
                for t in soup(["script", "style", "nav", "header", "footer"]):
                    t.decompose()
                main = soup.find("main") or soup.body or soup
                txt = "\n".join(l.strip() for l in main.get_text("\n").splitlines() if l.strip())
                n_chars = len(txt)
                out.write(json.dumps({"doc_id": did, "pdf_page": 1, "printed_page": "", "text": txt}, ensure_ascii=False) + "\n")
                pages = 1
        status = "ok" if n_chars > 500 else "low_text (possibly scanned/image-only)"
        rows.append({"doc_id": did, "file": str(f.relative_to(ROOT.parent)), "pages": pages, "chars": n_chars, "status": status})
        logging.info("%s: %s pages, %s chars, %s", did, pages, n_chars, status)
    except Exception as e:  # noqa: BLE001
        rows.append({"doc_id": did, "file": str(f.relative_to(ROOT.parent)), "pages": 0, "chars": 0, "status": f"error: {e}"})
        logging.error("%s failed: %s", did, e)

with open(ROOT / "logs" / "extraction_log.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["doc_id", "file", "pages", "chars", "status"]); w.writeheader(); w.writerows(rows)
print(f"processed={len(rows)} ok={sum(r['status']=='ok' for r in rows)}")
