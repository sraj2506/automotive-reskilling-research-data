"""Theme-based evidence extraction from the page-level text of every processed document.

Method (documented in METHODOLOGY.md)
-------------------------------------
1. Each page is normalised (whitespace, soft hyphens) and split into sentence-like
   passages. Pages that are GRI/ESRS content indices or tables of contents are skipped.
2. A passage is assigned to a research theme when it matches the theme's English or
   German lexicon (THEMES below). Themes 13-15 additionally require a workforce
   co-term in the same passage so that generic risk text is not captured.
3. Passages are scored (theme-term hits + workforce co-terms + Germany/production
   mentions) and the best MAX_PER_DOC_THEME passages per document and theme are kept.
4. The passage text is stored VERBATIM as extracted from the PDF text layer (no
   paraphrase, no numbers derived). Qualitative passages never receive a numerical
   value: numerical observations come only from the verified KPI register
   (05_verify_kpi_register.py), which is appended with verification status.
5. Geographic and workforce scope are assigned by transparent keyword rules and are
   flagged as automated classifications.
Content-duplicate documents (identical text, different file) are excluded.
"""
import csv, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TXT = ROOT / "02_PROCESSED_DATA" / "EXTRACTED_TEXT"
CSV = ROOT / "02_PROCESSED_DATA" / "CSV"
MAX_PER_DOC_THEME = 6

# documents whose text is identical to / fully contained in another downloaded document
CONTENT_DUPLICATES = {
    "VW_NFR_2019": "VW_SR_2019", "VW_NFR_2020": "VW_SR_2020", "VW_NFR_2021": "VW_SR_2021",
    "VW_SR_2021b": "VW_SR_2021", "VW_PEOPLE_A": "VW_SR_2022", "VW_PEOPLE_2023": "VW_SR_2023",
}
# publication dates established from the documents' own title pages
YEAR_OVERRIDES = {"VW_PRES_SWT": "2022", "VW_PRES_CA100": "2024", "VW_PRES_ESGPEOPLE": "2025",
                  "VW_CHARTER_VT": "", "GOV_BMWK_TRANSFORMATIONSDIALOG": ""}

T = lambda *xs: re.compile("|".join(xs), re.I)
THEMES = {
    "01 Digital transformation initiatives": T(r"digital transformation", r"digitali[sz]ation", r"digital strateg", r"Digitalisierung", r"digitale Transformation", r"software-defined", r"digital platform"),
    "02 Industry 4.0 adoption": T(r"industr(y|ie) 4\.0", r"smart factor", r"connected (production|factory)", r"digital (production|factory|twin)", r"MO360", r"Industrial Cloud", r"Factory 56", r"vernetzte Produktion"),
    "03 Artificial intelligence implementation": T(r"artificial intelligence", r"\bAI\b", r"machine learning", r"generative AI", r"GenAI", r"künstliche[nr]? Intelligenz", r"\bKI\b"),
    "04 Robotics and automation": T(r"robot", r"\bcobot", r"automation", r"automated (production|assembly|guided)", r"Automatisierung", r"Roboter"),
    "05 Digital skill requirements": T(r"digital (skills|competenc|literacy|know-how|expertise)", r"IT skills", r"software (skills|competenc|expertise|know-how)", r"data (skills|literacy|science)", r"future skills", r"skills of the future", r"digitale Kompetenz", r"Zukunftskompetenz", r"digitale[n]? Fähigkeiten"),
    "06 Identified workforce skill gaps": T(r"skills? gaps?", r"skills? shortage", r"shortage of (skilled|qualified|specialist)",
        # added 2026-12-07 after a recall check on the BMW reports: "a global scarcity of qualified technical workers" (SVR 2018, 2019) was missed
        r"scarcity of (skilled|qualified|specialist)", r"talent shortage", r"shortage of (talent|specialists|experts)", r"Mangel an Fachkr", r"skilled[- ]worker shortage", r"lack of (skilled|qualified)", r"Fachkräftemangel", r"Fachkräfteengp", r"Qualifikationslücke", r"skills? mismatch", r"Passungsprobl"),
    "07 Reskilling programmes": T(r"re-?skill", r"retrain", r"requalif", r"re-qualif", r"Umschulung", r"Umqualifizierung", r"new job profiles?", r"job rotation into"),
    "08 Upskilling programmes": T(r"up-?skill", r"further training", r"continuing (education|training)", r"advanced (training|professional development)", r"Weiterbildung", r"Qualifizierung", r"qualification (programme|program|offensive|initiative|measures)", r"professional development", r"Academy"),
    "09 Employee training hours": T(r"training hours", r"hours of training", r"qualification (hours|days)", r"training days", r"learning hours", r"Weiterbildungsstunden", r"Stunden (der |an )?Weiterbildung"),
    "10 Number of employees trained": T(r"participants", r"employees (were |have been )?(trained|qualified)", r"took part in (the )?(training|qualification|programme|program)", r"Teilnehmende", r"Teilnehmer", r"Beschäftigte (wurden )?(qualifiziert|weitergebildet)"),
    "11 Training expenditure": T(r"training (costs|expenditure|expenses|budget|investment)", r"invest\w* (in|into) (training|qualification|education|further training)", r"cost(s)? for (training|qualification|further education)", r"Weiterbildungsausgaben", r"Weiterbildungskosten", r"Kosten (für|der) (Aus|Weiter)bildung", r"education fund"),
    "12 Vocational training and apprenticeships": T(r"apprentice", r"vocational training", r"dual (study|studies|university)", r"vocational trainees", r"Berufsausbildung", r"Auszubildende", r"duale[sn]? Studi", r"Ausbildungsberuf"),
    "13 Workforce transformation strategies": T(r"workforce transformation", r"people strategy", r"strategic (HR|workforce|personnel) planning", r"transformation of (the |our )?workforce", r"job security", r"employment (guarantee|security)", r"Beschäftigungssicherung", r"Transformation der Belegschaft", r"socially responsible", r"just transition", r"future pact|pact for the future", r"Zukunftspakt"),
    "14 Training programme outcomes": T(r"target (was|has been) (not )?(met|achieved|reached)", r"not (been )?(met|achieved)", r"training (effectiveness|success|evaluation)", r"learning (outcomes|success)", r"successfully completed", r"certif(ied|icate)", r"Lernerfolg", r"Wirksamkeit"),
    "15 Implementation challenges": T(r"challeng", r"barrier", r"obstacle", r"difficult", r"bottleneck", r"Herausforderung", r"Hemmnis", r"Hürde", r"Engpass"),
}
WORKFORCE_CO = T(r"skill", r"train", r"qualif", r"employee", r"workforce", r"worker", r"staff", r"competenc", r"learning", r"HR\b", r"personnel", r"Beschäftigt", r"Weiterbildung", r"Qualifizierung", r"Fachkr", r"Mitarbeit", r"Arbeitskr")
NEED_CO = {"13 Workforce transformation strategies", "14 Training programme outcomes", "15 Implementation challenges",
           "01 Digital transformation initiatives", "02 Industry 4.0 adoption", "03 Artificial intelligence implementation", "04 Robotics and automation"}
SKILL_CO = T(r"skill", r"qualif", r"train", r"learning", r"competenc", r"Weiterbildung", r"Qualifizierung", r"Kompetenz", r"re-?skill", r"up-?skill", r"education")
NEED_SKILL_CO = {"14 Training programme outcomes", "15 Implementation challenges"}
GERMANY = T(r"\bGerman(y)?\b", r"Deutschland", r"deutsch", r"Volkswagen AG\b", r"Wolfsburg", r"Zwickau", r"Emden", r"Salzgitter", r"Kassel", r"Braunschweig", r"Hanover|Hannover", r"Ingolstadt", r"Neckarsulm", r"Sindelfingen", r"Untertürkheim", r"Rastatt", r"Bremen", r"Munich|München", r"Dingolfing", r"Regensburg", r"Leipzig", r"Mercedes-Benz AG\b")
GLOBAL = T(r"worldwide", r"global", r"Group-wide", r"across the Group", r"international", r"weltweit")
EUROPE = T(r"\bEurope", r"\bEU\b", r"European", r"Europa")
PRODUCTION = T(r"production", r"plant", r"manufactur", r"assembly", r"shop floor", r"factory", r"Produktion", r"Werk\b", r"Fertigung", r"Montage")
INDEX_PAGE = T(r"GRI \d{3}-\d", r"ESRS \d", r"\b40[1-5]-\d\b")
GERMAN_WORDS = re.compile(r"\b(und|der|die|das|für|mit|nicht|werden|eine|sind)\b", re.I)


def norm(s):
    s = s.replace("\u00ad", "")
    s = re.sub(r"(\w)-[ \t]*\n\s*([a-zäöüß])", r"\1\2", s)  # join words hyphenated at line breaks
    return re.sub(r"\s+", " ", s).strip()


def period(y):
    try:
        y = int(str(y)[:4])
    except ValueError:
        return "Undated"
    if 2015 <= y <= 2017: return "Period 1 (2015-2017)"
    if 2018 <= y <= 2020: return "Period 2 (2018-2020)"
    if 2021 <= y <= 2023: return "Period 3 (2021-2023)"
    if 2024 <= y <= 2025: return "Period 4 (2024-2025)"
    return "Outside 2015-2025"


def company_of(doc_id, org):
    if doc_id.startswith("VW_"): return "Volkswagen Group"
    if doc_id.startswith("BMW_"): return "BMW Group"
    if doc_id.startswith("MB_"): return "Mercedes-Benz Group (Daimler AG until 2021)"
    return org


def category(doc_id):
    return {"VW": "Company", "BMW": "Company", "MB": "Company", "GOV": "Government/official statistics",
            "IND": "Industry/research institute/international organisation", "ACA": "Academic"}.get(doc_id.split("_")[0], "Other")


def header_line(raw):
    for line in raw.splitlines():
        l = line.strip()
        if 6 <= len(l) <= 90 and re.search(r"[A-Za-zÄÖÜäöü]{4}", l) and not re.fullmatch(r"[\d\s.,%€|/-]+", l):
            return re.sub(r"\s{2,}", " | ", l)
    return ""


def passages(text):
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ„\"(•>])", text)
    for p in parts:
        p = p.strip(" •>")
        if len(p) < 60:
            continue
        yield p


def main():
    reg = {r["doc_id"]: r for r in csv.DictReader(open(ROOT / "logs" / "download_log.csv", encoding="utf-8"))}
    out, stats = [], {}
    for f in sorted(TXT.glob("*.jsonl")):
        did = f.stem
        if did in CONTENT_DUPLICATES or did not in reg or reg[did]["status"] != "downloaded":
            continue
        meta = reg[did]
        year = YEAR_OVERRIDES.get(did, meta.get("reporting_year", ""))
        pages = [json.loads(l) for l in open(f, encoding="utf-8")]
        alltext = " ".join(p["text"] for p in pages[:30])
        lang = "de" if len(GERMAN_WORDS.findall(alltext)) > 0.03 * max(1, len(alltext.split())) else "en"
        cands = {t: [] for t in THEMES}
        for p in pages:
            txt = norm(p["text"])
            if len(INDEX_PAGE.findall(txt)) >= 4 or re.search(r"\b(table of )?contents\b", txt[:200], re.I) and len(txt) < 2500:
                continue
            head = header_line(p["text"])
            for ps in passages(txt):
                if len(ps) > 900:
                    continue  # very long runs are usually merged table/column text
                co = len(WORKFORCE_CO.findall(ps))
                for theme, rx in THEMES.items():
                    hits = rx.findall(ps)
                    if not hits:
                        continue
                    if theme in NEED_CO and co == 0:
                        continue
                    if theme in NEED_SKILL_CO and not SKILL_CO.search(ps):
                        continue
                    g, prod = bool(GERMANY.search(ps)), bool(PRODUCTION.search(ps))
                    score = len(hits) * 2 + min(co, 4) + (2 if g else 0) + (1 if prod else 0)
                    terms = sorted({m.group(0).lower() for m in rx.finditer(ps)})
                    cands[theme].append((score, p["pdf_page"], p["printed_page"], head, ps, g, prod, terms))
        for theme, cs in cands.items():
            cs.sort(key=lambda c: -c[0])
            seen = set()
            kept = 0
            for score, pg, label, head, ps, g, prod, terms in cs:
                key = ps[:120]
                if key in seen:
                    continue
                seen.add(key)
                geo = "Germany" if g else ("Global" if GLOBAL.search(ps) else ("Europe" if EUROPE.search(ps) else
                      ("Germany" if did.startswith(("GOV_", "IND_IAB", "IND_VDA", "IND_FHG", "IND_IW")) and lang == "de" else "Not stated in passage")))
                if did.startswith("GOV_EUROSTAT") and geo == "Not stated in passage":
                    geo = "Europe"
                wf = "Production/Manufacturing (mentioned)" if prod else ("Group-wide" if GLOBAL.search(ps) and category(did) == "Company" else "Unknown/not specified")
                notes = []
                if category(did) == "Company" and geo != "Germany":
                    notes.append("Company statement not specific to Germany unless stated; do not treat as German-plant evidence.")
                if re.search(r"\b\w+- \w", ps) or len(re.findall(r"\b[A-Z]{1,2}\b", ps)) > 6:
                    notes.append("Possible multi-column/sidebar interleaving in PDF text layer; check wording on the page.")
                if reg[did]["fetch_route"].startswith("internet_archive"):
                    notes.append("Document obtained from Internet Archive copy of the official URL.")
                out.append({
                    "evidence_id": "", "source_category": category(did),
                    "company_or_institution": company_of(did, meta["organisation"]),
                    "reporting_year": year, "analytical_period": period(year),
                    "doc_id": did, "publication_title": meta["title"], "document_type": meta["doc_type"],
                    "research_theme": theme, "evidence_text": ps,
                    "evidence_form": "Verbatim passage from PDF/HTML text layer (automated retrieval)",
                    "numerical_value": "", "unit": "",
                    "pdf_page": pg, "printed_page": label, "section_heading_proxy": head,
                    "original_url": meta["official_url"], "local_file_path": meta["local_path"],
                    "geographic_scope": geo, "workforce_scope": wf, "language": lang,
                    "matched_terms": "; ".join(terms), "relevance_score": score,
                    "data_quality_notes": " ".join(notes),
                    "verification_status": "Automated verbatim extraction; not individually reviewed",
                })
                kept += 1
                if kept >= (3 if did.startswith("ACA_") else MAX_PER_DOC_THEME):
                    break
        stats[did] = sum(1 for r in out if r["doc_id"] == did)

    # append verified quantitative KPI observations
    def theme_of(m):
        rules = [(r"re-?skill|retrain", "07 Reskilling programmes"), (r"upskill", "08 Upskilling programmes"),
                 (r"hour", "09 Employee training hours"), (r"cost|budget|investment", "11 Training expenditure"),
                 (r"trainee|apprentic|vocational", "12 Vocational training and apprenticeships"),
                 (r"participants|activit|courses|number", "10 Number of employees trained"),
                 (r"digital transformation", "05 Digital skill requirements"),
                 (r"training needs|further-training needs|barrier", "06 Identified workforce skill gaps"),
                 (r"employ|Beschäft|headcount", "Context: employment change")]
        for rx, th in rules:
            if re.search(rx, m, re.I):
                return th
        return "Context: workforce size"
    kpis = list(csv.DictReader(open(CSV / "kpi_register_verified.csv", encoding="utf-8"))) + \
        list(csv.DictReader(open(CSV / "gov_kpi_register_verified.csv", encoding="utf-8")))
    for k in kpis:
        if not k["verification_status"].startswith("VERIFIED"):
            continue
        meta = reg[k["doc_id"]]
        out.append({
            "evidence_id": "", "source_category": category(k["doc_id"]), "company_or_institution": company_of(k["doc_id"], k["company"]),
            "reporting_year": k["reporting_period"], "analytical_period": period(k["reporting_period"]),
            "doc_id": k["doc_id"], "publication_title": meta["title"], "document_type": meta["doc_type"],
            "research_theme": theme_of(k["metric"]), "evidence_text": f'{k["metric"]}: "{k["anchor"]}"',
            "evidence_form": "Reported numerical value (manually located; anchor verified on page by script)",
            "numerical_value": k["value"], "unit": k["unit"], "pdf_page": k["pdf_page"], "printed_page": k["printed_page_label"],
            "section_heading_proxy": "", "original_url": meta["official_url"], "local_file_path": meta["local_path"],
            "geographic_scope": k["geographic_scope"], "workforce_scope": k["workforce_scope"], "language": "en",
            "matched_terms": "", "relevance_score": "", "data_quality_notes": k["definition_and_comparability_notes"],
            "verification_status": k["verification_status"], "kpi_id": k["kpi_id"], "reporting_entity": k["company"],
        })
    import hashlib
    seen_ids = set()
    for r in out:  # stable ID: hash of document, page, theme and text (survives re-runs)
        h = hashlib.sha1(f'{r["doc_id"]}|{r["pdf_page"]}|{r["research_theme"]}|{r["evidence_text"]}|{r.get("kpi_id","")}|{r["reporting_year"]}'.encode()).hexdigest()[:8].upper()
        r["evidence_id"] = f"EV-{h}"
        assert r["evidence_id"] not in seen_ids
        seen_ids.add(r["evidence_id"])
    fields = list(out[-1].keys())
    with open(CSV / "extracted_evidence_dataset.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore"); w.writeheader()
        for r in out:
            w.writerow({k: r.get(k, "") for k in fields})
    print(f"evidence records={len(out)} (qualitative={len(out)-sum(1 for r in out if r.get('kpi_id'))}, quantitative={sum(1 for r in out if r.get('kpi_id'))}) from {len(stats)} documents")


if __name__ == "__main__":
    main()
