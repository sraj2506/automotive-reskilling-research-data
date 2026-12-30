"""Systematic academic literature search via the OpenAlex API (https://openalex.org).

All bibliographic metadata (authors, year, title, journal, DOI, pages, abstract,
open-access status) is taken verbatim from OpenAlex records, which are built
from Crossref/publisher metadata. Nothing is typed by hand.

Outputs:
  02_PROCESSED_DATA/CSV/academic_search_raw.csv     every hit for every query
  02_PROCESSED_DATA/CSV/academic_literature_screened.csv  hits passing the
      transparent title/abstract screening rule below
Open-access PDFs (only where OpenAlex lists a legal OA location with a PDF URL)
are then fetched by 01_download_documents.py via manifest_academic.csv.
"""
import csv, re, time, json
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "02_PROCESSED_DATA" / "CSV"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "academic-thesis-research (non-commercial)"

QUERIES = [
    "digital transformation German automotive industry",
    "Industry 4.0 employee competencies",
    "skill gap automotive manufacturing",
    "reskilling automotive industry",
    "upskilling German manufacturing",
    "digital skills workforce transformation manufacturing",
    "human resource development Industry 4.0",
    "smart manufacturing employee training",
    "Industry 4.0 qualification Germany workforce",
    "automotive industry electrification employment skills",
    "Germany automotive workforce transformation qualification",
    "Volkswagen BMW Daimler employees digitalization",
    "learning factory Germany Industry 4.0 training",
    "Industrie 4.0 Weiterbildung Beschäftigte",
    "German manufacturing digitalization skills employees",
]

# Screening rule (documented in METHODOLOGY.md): keep a record if title+abstract
# mention a CONTEXT term AND a WORKFORCE term.
CONTEXT = re.compile(r"automotive|automobile|car manufactur|vehicle|industry 4\.0|industrie 4\.0|industry 5\.0|smart manufactur|smart factor|manufactur|production", re.I)
WORKFORCE = re.compile(r"skill|competenc|qualif|training|reskill|upskill|workforce|employee|worker|learning|human resource|labou?r|vocational|education", re.I)


def abstract_from_index(inv):
    if not inv:
        return ""
    pos = {}
    for w, idxs in inv.items():
        for i in idxs:
            pos[i] = w
    return " ".join(pos[i] for i in sorted(pos))


def search(q, per_page=50):
    params = {
        "search": q,
        "filter": "from_publication_date:2015-01-01,to_publication_date:2025-12-31,type:article",
        "per-page": per_page,
        "sort": "relevance_score:desc",
    }
    for attempt in range(4):
        try:
            r = S.get("https://api.openalex.org/works", params=params, timeout=60)
            r.raise_for_status()
            return r.json()["results"]
        except Exception as e:  # noqa: BLE001
            print("retry", q, e)
            time.sleep(5 * (attempt + 1))
    return []


def row(w, q):
    src = (w.get("primary_location") or {}).get("source") or {}
    oa = w.get("best_oa_location") or {}
    bib = w.get("biblio") or {}
    return {
        "openalex_id": w["id"],
        "doi": (w.get("doi") or "").replace("https://doi.org/", ""),
        "doi_url": w.get("doi") or "",
        "title": (w.get("title") or "").strip(),
        "authors": "; ".join(a["author"]["display_name"] for a in w.get("authorships", [])),
        "publication_year": w.get("publication_year"),
        "publication_date": w.get("publication_date"),
        "journal": src.get("display_name", ""),
        "publisher": src.get("host_organization_name", ""),
        "source_type": src.get("type", ""),
        "volume": bib.get("volume") or "",
        "issue": bib.get("issue") or "",
        "first_page": bib.get("first_page") or "",
        "last_page": bib.get("last_page") or "",
        "cited_by_count": w.get("cited_by_count"),
        "is_oa": (w.get("open_access") or {}).get("is_oa"),
        "oa_status": (w.get("open_access") or {}).get("oa_status"),
        "oa_landing_url": oa.get("landing_page_url") or "",
        "oa_pdf_url": oa.get("pdf_url") or "",
        "oa_license": oa.get("license") or "",
        "language": w.get("language"),
        "abstract": abstract_from_index(w.get("abstract_inverted_index")),
        "matched_query": q,
    }


def main():
    raw, seen = [], {}
    for q in QUERIES:
        res = search(q)
        print(f"{q!r}: {len(res)} hits")
        for w in res:
            r = row(w, q)
            raw.append(r)
            if r["openalex_id"] in seen:
                seen[r["openalex_id"]]["matched_query"] += " | " + q
            else:
                seen[r["openalex_id"]] = dict(r)
        time.sleep(1)
    fields = list(raw[0].keys())
    with open(OUT / "academic_search_raw.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(raw)
    screened = []
    for r in seen.values():
        text = f"{r['title']} {r['abstract']}"
        r["screen_context"] = bool(CONTEXT.search(text))
        r["screen_workforce"] = bool(WORKFORCE.search(text))
        r["has_abstract"] = bool(r["abstract"])
        r["is_journal"] = r["source_type"] == "journal"
        r["screen_pass"] = r["screen_context"] and r["screen_workforce"] and r["is_journal"]
        if r["screen_pass"]:
            screened.append(r)
    screened.sort(key=lambda r: (-(r["cited_by_count"] or 0)))
    fields2 = fields + ["screen_context", "screen_workforce", "has_abstract", "is_journal", "screen_pass"]
    with open(OUT / "academic_literature_screened.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields2); w.writeheader(); w.writerows(screened)
    print(f"raw={len(raw)} unique={len(seen)} screened={len(screened)} oa_pdf={sum(1 for r in screened if r['oa_pdf_url'])}")


if __name__ == "__main__":
    main()
