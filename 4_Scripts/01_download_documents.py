"""Download public source documents listed in manifest_documents.csv.

Features: retry with backoff, Internet Archive fallback route (explicitly
flagged per document), SHA-256 duplicate detection, PDF integrity check
(magic bytes + PyMuPDF open + page count), logging, and a download log CSV.

Usage:  .venv/bin/python THESIS_RESEARCH_DATA/scripts/01_download_documents.py [manifest.csv]
Re-running skips files that already exist and pass the integrity check.
"""
import csv, hashlib, logging, sys, time, re
from datetime import datetime, timezone
from pathlib import Path

import requests
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "01_RAW_DOCUMENTS"
LOGDIR = ROOT / "logs"
LOGDIR.mkdir(exist_ok=True)
MANIFEST = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "scripts" / "manifest_documents.csv"
DLLOG = LOGDIR / "download_log.csv"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) academic-thesis-research-bot (FOM M.Sc. thesis; non-commercial)"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOGDIR / "download.log"), logging.StreamHandler()],
)
log = logging.getLogger("dl")
S = requests.Session()
S.headers.update({"User-Agent": UA, "Accept": "application/pdf,*/*"})


def wayback_url(url):
    """Resolve the closest Internet Archive capture of `url` (raw bytes via id_)."""
    for attempt in range(4):
        try:
            r = S.get("https://archive.org/wayback/available", params={"url": url}, timeout=60)
            snap = r.json().get("archived_snapshots", {}).get("closest")
            if snap and snap.get("available") and snap.get("status") == "200":
                return f"https://web.archive.org/web/{snap['timestamp']}id_/{url}"
            return None
        except Exception as e:  # noqa: BLE001
            log.warning("wayback lookup failed (%s), retry %d", e, attempt + 1)
            time.sleep(5 * (attempt + 1))
    return None


def fetch(url, dest, retries=4):
    for attempt in range(1, retries + 1):
        try:
            with S.get(url, stream=True, timeout=(30, 300), allow_redirects=True) as r:
                r.raise_for_status()
                tmp = dest.with_suffix(dest.suffix + ".part")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        f.write(chunk)
                tmp.rename(dest)
                return r.url, r.headers.get("content-type", "")
        except requests.HTTPError as e:
            code = e.response.status_code if e.response is not None else 0
            log.warning("attempt %d/%d failed for %s: %s", attempt, retries, url, e)
            if 400 <= code < 500 and code != 429:
                raise RuntimeError(f"HTTP {code} (access refused/not found; not retried): {url}")
            time.sleep(min(60, 5 * 2 ** attempt))
        except Exception as e:  # noqa: BLE001
            log.warning("attempt %d/%d failed for %s: %s", attempt, retries, url, e)
            time.sleep(min(60, 5 * 2 ** attempt))
    raise RuntimeError(f"all retries failed: {url}")


def check_pdf(path):
    with open(path, "rb") as f:
        head = f.read(1024)
    if b"%PDF" not in head:
        return False, 0, "not a PDF (magic bytes missing)"
    try:
        doc = pymupdf.open(path)
        n = doc.page_count
        doc.load_page(n - 1)  # touch last page to detect truncation
        doc.close()
        return True, n, "ok"
    except Exception as e:  # noqa: BLE001
        return False, 0, f"PyMuPDF failed: {e}"


def check_file(path, fmt):
    if fmt == "pdf":
        return check_pdf(path)
    size = path.stat().st_size
    if size < 200:
        return False, 0, f"file too small ({size} bytes)"
    head = open(path, "rb").read(2048).lower()
    if fmt == "html" and b"<html" not in head and b"<!doctype" not in head:
        return False, 0, "not HTML"
    return True, 0, "ok"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8")))
    prev = {}
    if DLLOG.exists():
        for r in csv.DictReader(open(DLLOG, encoding="utf-8")):
            prev[r["doc_id"]] = r
    seen_hash = {r["sha256"]: r["doc_id"] for r in prev.values() if r.get("sha256") and r["status"] == "downloaded"}
    out = dict(prev)
    for m in rows:
        did = m["doc_id"]
        fmt = (m.get("format") or "pdf").strip()
        dest = RAW / m["folder"] / f"{did}.{fmt}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        rec = {k: m.get(k, "") for k in ("doc_id", "organisation", "folder", "doc_type", "reporting_year", "title", "official_url", "fetch_route", "landing_page")}
        if dest.exists() and did in prev and prev[did]["status"] == "downloaded":
            ok, n, msg = check_file(dest, fmt)
            if ok:
                log.info("skip %s (already downloaded, %d pages)", did, n)
                continue
        fetch_url = m.get("fetch_url") or m["official_url"]
        if fetch_url == "WAYBACK":
            fetch_url = wayback_url(m["official_url"])
            if not fetch_url:
                rec.update(status="unavailable", note="no Internet Archive capture found; official host blocks scripted access",
                           download_date=datetime.now(timezone.utc).date().isoformat())
                out[did] = rec
                log.error("%s unavailable", did)
                continue
        try:
            final_url, ctype = fetch(fetch_url, dest)
        except Exception as e:  # noqa: BLE001
            rec.update(status="failed", note=str(e), download_date=datetime.now(timezone.utc).date().isoformat())
            out[did] = rec
            log.error("%s failed: %s", did, e)
            continue
        ok, n, msg = check_file(dest, fmt)
        h = sha256(dest)
        dup = seen_hash.get(h)
        status = "downloaded" if ok else "corrupt"
        note = msg
        if ok and dup and dup != did:
            status, note = "duplicate", f"identical SHA-256 to {dup}; file removed"
            dest.unlink()
        elif ok:
            seen_hash[h] = did
        rec.update(status=status, note=note, fetched_from=fetch_url, final_url=final_url, content_type=ctype,
                   pages=n, bytes=dest.stat().st_size if dest.exists() else 0, sha256=h,
                   local_path=str(dest.relative_to(ROOT.parent)) if dest.exists() else "",
                   download_date=datetime.now(timezone.utc).date().isoformat())
        out[did] = rec
        log.info("%s -> %s (%s pages, %s)", did, status, n, note)
        time.sleep(1.5)  # be polite
        # write incrementally
        write(out)
    write(out)


FIELDS = ["doc_id", "organisation", "folder", "doc_type", "reporting_year", "title", "official_url", "landing_page",
          "fetch_route", "fetched_from", "final_url", "content_type", "status", "note", "pages", "bytes", "sha256",
          "local_path", "download_date"]


def write(out):
    with open(DLLOG, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in out.values():
            w.writerow(r)


if __name__ == "__main__":
    main()
