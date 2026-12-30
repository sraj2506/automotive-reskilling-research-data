"""Verify the manually curated KPI register against the extracted page text.

For every row of kpi_register_manual.csv the script checks that
  (1) the `anchor` string occurs verbatim on the cited PDF page, and
  (2) the numeric `value` occurs inside the anchor (allowing thousands
      separators), i.e. the number really is the one printed in the source.
Rows failing either test are marked FAILED and excluded from analysis.
Output: 02_PROCESSED_DATA/CSV/kpi_register_verified.csv
"""
import csv, json, re
import pymupdf
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TXT = ROOT / "02_PROCESSED_DATA" / "EXTRACTED_TEXT"
reg = {r["doc_id"]: r for r in csv.DictReader(open(ROOT / "logs" / "download_log.csv", encoding="utf-8"))}


def norm(s):
    return re.sub(r"\s+", " ", s.replace("­", "")).strip()


def page_text(doc, n):
    """Return the page text in two reading orders (content-stream order as stored in
    EXTRACTED_TEXT, and PyMuPDF's position-sorted order, which keeps table rows
    together) joined by a separator, plus the printed page label."""
    txt, label = "", ""
    for line in open(TXT / f"{doc}.jsonl", encoding="utf-8"):
        p = json.loads(line)
        if p["pdf_page"] == n:
            txt, label = norm(p["text"]), p["printed_page"]
            break
    pdf = reg.get(doc, {}).get("local_path", "")
    if pdf.endswith(".pdf"):
        d = pymupdf.open(ROOT.parent / pdf)
        txt += " ||| " + norm(d[n - 1].get_text("text", sort=True))
        d.close()
    return txt, label


def value_variants(v):
    v = v.strip()
    out = {v}
    try:
        f = float(v)
        if f.is_integer():
            i = int(f)
            i = abs(i)  # sign is added by the register for direction; source prints magnitude
            out |= {f"{i:,}", str(i), f"{i:,}".replace(",", "."), f"{i:,}".replace(",", " ")}
        else:
            f = abs(f)
            out |= {f"{f:,.1f}", f"{f}", f"{f}".replace(".", ",")}
    except ValueError:
        pass
    return out


def verify(src_name, out_name):
  rows = []
  for r in csv.DictReader(open(ROOT / "scripts" / src_name, encoding="utf-8")):
      txt, label = page_text(r["doc_id"], int(r["pdf_page"]))
      anchor = norm(r["anchor"])
      a_ok = anchor in txt
      v_ok = any(v in anchor for v in value_variants(r["value"]))
      src = reg.get(r["doc_id"], {})
      r.update({
          "printed_page_label": label,
          "anchor_found_on_page": a_ok,
          "value_in_anchor": v_ok,
          "verification_status": "VERIFIED (anchor+value on page)" if a_ok and v_ok else "FAILED",
          "publication_title": src.get("title", ""),
          "document_type": src.get("doc_type", ""),
          "official_url": src.get("official_url", ""),
          "local_path": src.get("local_path", ""),
          "download_date": src.get("download_date", ""),
      })
      rows.append(r)

  out = ROOT / "02_PROCESSED_DATA" / "CSV" / out_name
  with open(out, "w", newline="", encoding="utf-8") as f:
      w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
  bad = [r["kpi_id"] for r in rows if r["verification_status"] == "FAILED"]
  print(f"{src_name}: kpis={len(rows)} verified={len(rows)-len(bad)} failed={bad}")


verify("kpi_register_manual.csv", "kpi_register_verified.csv")
verify("gov_kpi_register_manual.csv", "gov_kpi_register_verified.csv")
