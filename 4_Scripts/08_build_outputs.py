"""Assemble all research datasets, the comparison matrix, time series, quality assessment
and the Excel master workbook from the verified intermediate files.

Inputs : logs/download_log.csv, logs/extraction_log.csv, scripts/manifest_archive_pending.csv,
         02_PROCESSED_DATA/CSV/{extracted_evidence_dataset, kpi_register_verified,
         gov_kpi_register_verified, eurostat_observations, academic_literature_core}.csv
Outputs: see README / DATA_DICTIONARY.md
Every curated comparison statement carries `support` references (doc, page, quote).
Each quote is re-checked against the page text; failures are reported and flagged.
"""
import csv, json, re, shutil
from collections import defaultdict
from datetime import date
from pathlib import Path

import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "02_PROCESSED_DATA" / "CSV"
XL = ROOT / "02_PROCESSED_DATA" / "EXCEL"
TXT = ROOT / "02_PROCESSED_DATA" / "EXTRACTED_TEXT"
CMP = ROOT / "03_ANALYSIS" / "COMPARISON_TABLES"
DOC = ROOT / "04_DOCUMENTATION"
FIN = ROOT / "05_FINAL_DELIVERABLES"
for p in (XL, CMP, DOC, FIN):
    p.mkdir(parents=True, exist_ok=True)

dl = pd.read_csv(ROOT / "logs" / "download_log.csv", dtype=str).fillna("")
ext = pd.read_csv(ROOT / "logs" / "extraction_log.csv", dtype=str).fillna("")
ev = pd.read_csv(CSV / "extracted_evidence_dataset.csv", dtype=str).fillna("")
kpi = pd.read_csv(CSV / "kpi_register_verified.csv", dtype=str).fillna("")
gkpi = pd.read_csv(CSV / "gov_kpi_register_verified.csv", dtype=str).fillna("")
euro = pd.read_csv(CSV / "eurostat_observations.csv", dtype=str).fillna("")
aca = pd.read_csv(CSV / "academic_literature_core.csv", dtype=str).fillna("")
pending = pd.read_csv(ROOT / "scripts" / "manifest_archive_pending.csv", dtype=str).fillna("")
reg = {r.doc_id: r for r in dl.itertuples()}

CONTENT_DUP = {"VW_NFR_2019": "VW_SR_2019", "VW_NFR_2020": "VW_SR_2020", "VW_NFR_2021": "VW_SR_2021",
               "VW_SR_2021b": "VW_SR_2021", "VW_PEOPLE_A": "VW_SR_2022", "VW_PEOPLE_2023": "VW_SR_2023"}
PUB_DATES = {  # only where the date is printed in the file name/URL or on the title page
    "VW_AR_2023": "2024-03-13 (date prefix in official file name)", "VW_AR_2024": "2025-03-11 (date prefix in official file name)",
    "VW_AR_2025": "2026-03-10 (date prefix in official file name)", "VW_SR_2022": "2023-03-14 (date prefix in official file name)",
    "VW_SR_2023": "2024-03-13 (date prefix in official file name)", "VW_PRES_SWT": "2022-10-06 (title page)",
    "VW_PRES_CA100": "2024-11-22 (slide footer)", "VW_PRES_ESGPEOPLE": "2025-05-07 (title page)",
    "GOV_DESTATIS_PD25_N067": "2025-11-20 (press release header)", "GOV_DESTATIS_PD25_127": "2025-04-02 (press release header)",
    "GOV_NWS_2025": "2025-11-27 (file name)", "GOV_BMWK_ETA_ZIELBILD_2022": "2022-10-10 (file name)",
    "IND_VDA_PROGNOS_2024": "2024-10-29 (file name)", "IND_FHG_IKTS_BEAT_2025": "2025-03-28 (file name)",
}
AUTHORITY = {"VW": "Primary company report/publication", "BMW": "Primary company report/publication", "MB": "Primary company report/publication",
             "GOV": "Official government body / statistics office", "IND": "Research institute / industry association / international organisation",
             "ACA": "Academic journal article (open access)"}


def norm(s):
    s = s.replace("­", "")
    s = re.sub(r"(\w)-[ \t]*\n\s*([a-zäöüß])", r"\1\2", s)
    return re.sub(r"\s+", " ", s).strip()


_page_cache = {}


def page_text(doc, n):
    key = (doc, n)
    if key in _page_cache:
        return _page_cache[key]
    t = ""
    f = TXT / f"{doc}.jsonl"
    if f.exists():
        for line in open(f, encoding="utf-8"):
            p = json.loads(line)
            if p["pdf_page"] == n:
                t = norm(p["text"]); break
    lp = reg[doc].local_path if doc in reg else ""
    if lp.endswith(".pdf"):
        d = pymupdf.open(ROOT.parent / lp); t += " ||| " + norm(d[n - 1].get_text("text", sort=True)); d.close()
    _page_cache[key] = t
    return t


# ---------------------------------------------------------------- 1. SOURCE REGISTER
src_rows = []
for r in dl.itertuples():
    e = ext[ext.doc_id == r.doc_id]
    prefix = r.doc_id.split("_")[0]
    status = r.status
    if r.doc_id in CONTENT_DUP and status == "downloaded":
        status = "downloaded (content duplicate - excluded from extraction)"
    src_rows.append({
        "source_id": r.doc_id, "source_category": AUTHORITY.get(prefix, "Other"), "publisher_or_organisation": r.organisation,
        "document_title": r.title, "document_type": r.doc_type, "reporting_period": r.reporting_year,
        "publication_date": PUB_DATES.get(r.doc_id, "Not determined (not printed in file name/title page; see document)"),
        "download_date": r.download_date, "original_url": r.official_url, "landing_page": r.landing_page,
        "access_route": r.fetch_route, "fetched_from": r.fetched_from, "status": status, "status_note": r.note,
        "pages": r.pages, "bytes": r.bytes, "sha256": r.sha256, "local_file_path": r.local_path,
        "text_extraction_status": e.status.iloc[0] if len(e) else ("n/a (dataset file)" if r.local_path.endswith(".csv") else "not processed"),
        "content_duplicate_of": CONTENT_DUP.get(r.doc_id, ""),
    })
for r in pending.itertuples():  # BMW and VW SR 2016: archive route not executed
    if r.doc_id in set(dl.doc_id):
        continue
    src_rows.append({
        "source_id": r.doc_id, "source_category": AUTHORITY.get(r.doc_id.split("_")[0], "Other"), "publisher_or_organisation": r.organisation,
        "document_title": r.title, "document_type": r.doc_type, "reporting_period": r.reporting_year,
        "publication_date": "Not determined", "download_date": "", "original_url": r.official_url, "landing_page": r.landing_page,
        "access_route": "Not downloaded", "fetched_from": "",
        "status": "unavailable (not downloaded)",
        "status_note": ("Official URL identified on bmwgroup.com company-reports page. Not included in the researcher's manual browser download "
                        "(bmwgroup.com blocks scripted clients). Place the PDF at 01_RAW_DOCUMENTS/BMW/<source_id>.pdf, run 01b_register_manual_downloads.py and re-run the pipeline.")
        if r.doc_id.startswith("BMW") else
        "Original URL now returns HTTP 404 on volkswagenag.com; an Internet Archive capture exists (2021-10-27) but was not downloaded pending the researcher's decision.",
        "pages": "", "bytes": "", "sha256": "", "local_file_path": "", "text_extraction_status": "not processed", "content_duplicate_of": "",
    })
# sources searched for but not located
for sid, org, title, note in [
    ("VW_SR_2015", "Volkswagen Group", "Volkswagen Sustainability Report 2015", "Not located on volkswagen-group.com publication pages or sitemap; Internet Archive CDX lookup was unavailable ('Temporarily Offline') at search time."),
    ("MB_SR_2024", "Mercedes-Benz Group AG", "Separate sustainability report 2024", "Not published separately: from FY2024 the sustainability statement is part of the Annual Report (group.mercedes-benz.com sustainability-report page links to the Annual Report)."),
    ("MB_SR_2025", "Mercedes-Benz Group AG", "Separate sustainability report 2025", "As above - integrated in Annual Report 2025 (from p.106 per company web page)."),
    ("VW_SR_2024", "Volkswagen Group", "Separate sustainability report 2024", "From FY2024 the sustainability statement is part of the Annual Report (ESRS); no separate group sustainability report was found on the reporting pages."),
    ("VW_SR_2025", "Volkswagen Group", "Separate sustainability report 2025", "As above."),
    ("IND_FBB_WP_2024", "Forschungsinstitut Betriebliche Bildung (f-bb)", "Transformation der Automobilindustrie (Working Paper, 2024)", "URL found via web search returned HTTP 404 at download time."),
    ("IND_WEF_FOJ_2016", "World Economic Forum", "The Future of Jobs 2016", "URL returned HTTP 504 (gateway timeout) at verification time; not retried."),
]:
    src_rows.append({"source_id": sid, "source_category": AUTHORITY.get(sid.split("_")[0], "Other"), "publisher_or_organisation": org,
                     "document_title": title, "document_type": "", "reporting_period": "", "publication_date": "", "download_date": "",
                     "original_url": "", "landing_page": "", "access_route": "", "fetched_from": "", "status": "unavailable / not located",
                     "status_note": note, "pages": "", "bytes": "", "sha256": "", "local_file_path": "", "text_extraction_status": "",
                     "content_duplicate_of": ""})
source_register = pd.DataFrame(src_rows)

# ---------------------------------------------------------------- 2. ACADEMIC DATASET
FINDING_CUE = re.compile(r"\b(results?|findings?|show(s|ed)?|indicat(e|es|ed)|reveal(s|ed)?|suggest(s|ed)?|demonstrat(e|es|ed)|conclud(e|es|ed)|highlight(s|ed)?)\b", re.I)
THEME_RX = {
    "Digital skills/competencies": r"digital (skill|competenc)|competenc|skill requirement",
    "Skill gap": r"skills? gap|shortage|mismatch",
    "Reskilling/upskilling": r"re-?skill|up-?skill|retrain",
    "Training/learning": r"training|learning|education|qualification",
    "HRM/HRD": r"human resource|HRM|HRD|personnel",
    "Industry 4.0/smart manufacturing": r"industry 4\.0|industrie 4\.0|smart (manufactur|factor)",
    "Automotive": r"automotive|automobile|car industry|vehicle",
    "AI/robotics/automation": r"artificial intelligence|\bAI\b|robot|automation|cobot",
}
acad = []
dlmap = {r.doc_id: r for r in dl.itertuples() if r.doc_id.startswith("ACA_")}
for r in aca.itertuples():
    pid = "ACA_" + r.openalex_id.rsplit("/", 1)[-1]
    text = f"{r.title} {r.abstract}"
    sents = re.split(r"(?<=[.!?])\s+", r.abstract) if r.abstract else []
    findings = " ".join(s for s in sents if FINDING_CUE.search(s))[:1500]
    d = dlmap.get(pid)
    acad.append({
        "academic_id": pid, "authors": r.authors, "publication_year": r.publication_year, "title": r.title,
        "journal": r.journal, "publisher": r.publisher, "volume": r.volume, "issue": r.issue,
        "pages": f"{r.first_page}-{r.last_page}" if r.first_page and r.last_page else (r.first_page or ""),
        "doi": r.doi, "doi_url": r.doi_url, "openalex_id": r.openalex_id, "open_access": r.is_oa, "oa_status": r.oa_status,
        "oa_licence": r.oa_license, "url": r.oa_landing_url or r.doi_url, "cited_by_count_openalex": r.cited_by_count,
        "abstract": r.abstract if r.abstract else "Abstract not available in OpenAlex record",
        "findings_sentences_from_abstract": findings or ("" if r.abstract else "n/a"),
        "themes_detected": "; ".join(k for k, rx in THEME_RX.items() if re.search(rx, text, re.I)),
        "mentions_germany": r.mentions_germany, "mentions_automotive": r.mentions_automotive, "selection_tier": r.selection_tier,
        "matched_search_queries": r.matched_query,
        "full_text_downloaded": "yes" if d is not None and d.status == "downloaded" else
            ("attempted - " + d.note[:120] if d is not None else "not attempted (not priority tier or no legal OA PDF)"),
        "local_file_path": d.local_path if d is not None and d.status == "downloaded" else "",
        "peer_review_note": "Journal article per OpenAlex source type; peer-review status not individually verified - check journal policy before citing.",
        "metadata_source": "OpenAlex API (Crossref-derived); retrieved " + date.fromtimestamp((CSV / "academic_search_raw.csv").stat().st_mtime).isoformat(),
    })
academic = pd.DataFrame(acad)

# ---------------------------------------------------------------- 3. GOVERNMENT & INDUSTRY DATASET
gov_rows = []
for r in euro.itertuples():
    gov_rows.append({"record_type": "Statistical observation (Eurostat API)", "institution": r.publisher, "source_id": r.dataset_code,
                     "title_or_indicator": r.indicator_label, "breakdown": r.breakdown, "reference_period": r.time_period,
                     "geographic_scope": r.geographic_scope, "value": r.value, "unit": r.unit, "research_theme": r.research_theme,
                     "evidence_or_quote": "", "page": "", "url": r.api_url, "local_file_path": "", "comparability_notes": r.comparability_notes,
                     "verification_status": "Retrieved directly from Eurostat API (no transformation)"})
for r in gkpi.itertuples():
    gov_rows.append({"record_type": "Reported figure (verified on page)", "institution": r.company, "source_id": r.doc_id,
                     "title_or_indicator": r.metric, "breakdown": r.workforce_scope, "reference_period": r.reporting_period,
                     "geographic_scope": r.geographic_scope, "value": r.value, "unit": r.unit,
                     "research_theme": ev[ev.kpi_id == r.kpi_id].research_theme.iloc[0] if (ev.kpi_id == r.kpi_id).any() else "",
                     "evidence_or_quote": r.anchor, "page": r.pdf_page, "url": r.official_url, "local_file_path": r.local_path,
                     "comparability_notes": r.definition_and_comparability_notes, "verification_status": r.verification_status})
for r in dl[dl.doc_id.str.match(r"^(GOV|IND)_")].itertuples():
    sub = ev[(ev.doc_id == r.doc_id) & (ev.kpi_id == "")]
    gov_rows.append({"record_type": "Document (qualitative evidence source)", "institution": r.organisation, "source_id": r.doc_id,
                     "title_or_indicator": r.title, "breakdown": r.doc_type, "reference_period": r.reporting_year,
                     "geographic_scope": "Germany" if r.doc_id.startswith(("GOV_IAB", "GOV_BIBB", "GOV_NWS", "GOV_BMWK", "GOV_DESTATIS", "GOV_BA", "IND_VDA", "IND_FHG", "IND_IW"))
                         else ("Europe" if "EUROSTAT" in r.doc_id else "Global"),
                     "value": len(sub), "unit": "evidence passages extracted", "research_theme": "; ".join(sorted(sub.research_theme.unique())),
                     "evidence_or_quote": "", "page": "", "url": r.official_url, "local_file_path": r.local_path,
                     "comparability_notes": "" if r.status == "downloaded" else r.note, "verification_status": r.status})
govind = pd.DataFrame(gov_rows)

# ---------------------------------------------------------------- 4. COMPARISON (long dataset)
COMPANIES = ["Volkswagen Group", "BMW Group", "Mercedes-Benz Group (Daimler AG until 2021)"]
PERIODS = ["Period 1 (2015-2017)", "Period 2 (2018-2020)", "Period 3 (2021-2023)", "Period 4 (2024-2025)"]
THEMES = sorted(t for t in ev.research_theme.unique() if t[:2].isdigit())
cev = ev[ev.source_category == "Company"]
docs_by_company_year = defaultdict(set)
for r in dl.itertuples():
    pre = r.doc_id.split("_")[0]
    if pre in ("VW", "MB", "BMW") and r.status == "downloaded" and r.doc_id not in CONTENT_DUP and r.reporting_year[:4].isdigit():
        docs_by_company_year[{"VW": COMPANIES[0], "BMW": COMPANIES[1], "MB": COMPANIES[2]}[pre]].add(r.reporting_year[:4])
long_rows = []
for co in COMPANIES:
    for th in THEMES:
        for per in PERIODS:
            sub = cev[(cev.company_or_institution == co) & (cev.research_theme == th) & (cev.analytical_period == per)]
            q = sub[sub.kpi_id != ""]
            yrs_avail = sorted(y for y in docs_by_company_year[co] if per[-10:-6] <= y <= per[-5:-1])
            long_rows.append({
                "company": co, "research_theme": th, "analytical_period": per,
                "report_years_with_processed_documents": ", ".join(yrs_avail) or "none",
                "qualitative_passages": int((sub.kpi_id == "").sum()), "verified_quantitative_observations": len(q),
                "report_years_with_evidence": ", ".join(sorted({y[:4] for y in sub.reporting_year if y[:4].isdigit()})) or "none",
                "germany_specific_passages": int((sub.geographic_scope.str.startswith("Germany")).sum()),
                "production_related_passages": int(sub.workforce_scope.str.startswith("Production").sum()),
                "example_evidence_ids": "; ".join(sub.sort_values("relevance_score", ascending=False).evidence_id.head(3)),
                "data_status": ("NO DOCUMENTS PROCESSED - see source register" if not yrs_avail else
                                ("evidence found" if len(sub) else "no matching evidence in processed documents (gap)")),
            })
comparison_long = pd.DataFrame(long_rows)

# ---------------------------------------------------------------- 5. CURATED COMPARISON MATRIX
M = [  # dimension, VW reported facts, VW support, MB reported facts, MB support, comparability, interpretation
    ("Digital transformation initiatives",
     "VW describes workforce transformation as requiring 'the biggest skill & culture shift process in history' (ESG conference 2022). Sustainability reports 2018-2019 link digitalisation to shortages of skilled IT workers in Germany and Western Europe.",
     [("VW_PRES_SWT", 8, "biggest skill & culture shift process in history"), ("VW_SR_2018", 64, "shortages of skilled workers who we will need for IT and digitalization")],
     "Daimler named 'Digital transformation' as one of four strategic action areas for professional education (SR 2018). From 2022/23 Mercedes-Benz reports D.SHIFT, a part-time programme building digital skills for production employees at German sites.",
     [("MB_SR_2018", 100, "Digital transformation: We focus on digitalization in development, production"), ("MB_SR_2023", 133, "focuses on acquiring digital skills specifically for production employees at German locations")],
     "Qualitative only. Both frame digitalisation as a qualification issue; no common metric.",
     "INTERPRETATION: both groups moved from technology-centred to workforce-centred digital transformation narratives after ~2020."),
    ("Industry 4.0 implementation",
     "AR 2015-2017 repeat the statement that employees are prepared for advancing digitalisation and new technologies 'under Industry 4.0'. Mentions of the term become rarer after 2019 (see initiative_presence table).",
     [("VW_AR_2015", 199, "new technologies under Industry 4.0")],
     "AR 2015 cites an 'Industry 4.0' vision with robot-assisted series production at Untertürkheim. AR 2018-2019 present 'Factory 56' (Sindelfingen) as a digital production example.",
     [("MB_AR_2015", 23, "With our vision of Industry 4.0"), ("MB_AR_2019", 168, "Factory 56")],
     "Qualitative only; neither company reports an Industry 4.0 adoption metric in the processed documents.",
     "INTERPRETATION: 'Industry 4.0' is mainly a 2015-2019 reporting term in both groups; later reports talk more about digitalisation, AI and software."),
    ("Automation and robotics",
     "SR 2020 names intelligent robots working alongside specialist workers and predictive maintenance as AI application areas. A high-voltage and automation qualification programme had about 3,000 participants in 2021, but this was at Chattanooga (USA), NOT Germany.",
     [("VW_SR_2020", 26, "intelligent robots to work hand-in-hand with human specialist workers"), ("VW_SR_2021", 73, "around 3,000 participants")],
     "AR 2015 reports robot-assisted dual-clutch transmission production at Untertürkheim. SR 2021 reports training courses that qualify employees of all ages for digitalisation and automation (generation management, Mercedes-Benz AG).",
     [("MB_AR_2015", 23, "latest generation of robots"), ("MB_SR_2021", 206, "Against the background of digitalisation and automation")],
     "Not comparable: VW's only participation figure here is from a US site.",
     ""),
    ("AI-related competencies",
     "AR 2023: experts at the Data:Lab in Munich and Wolfsburg work on machine learning and AI solutions for production, logistics and quality. Generative AI first appears in AR 2023 (initiative_presence).",
     [("VW_AR_2023", 195, "Data:Lab in Munich and Wolfsburg")],
     "AR 2025: 'GenAI Learning Journey 2.0' ('AI'm ready'), a digital learning journey on AI and AI tools for all employees worldwide.",
     [("MB_AR_2025", 183, "GenAI Learning Journey 2.0")],
     "Qualitative only; no AI-skills metric from either company.",
     "INTERPRETATION: AI skills appear as broad workforce learning offers (MB GenAI Learning Journey; BMW generative-AI training) versus specialist lab capacity (VW) in the documents processed. This may reflect what each company chose to report rather than what it actually does."),
    ("Workforce skill gaps",
     "SR 2019-2020: VW needs many new employees with digital skills, and recruiting them is harder because of 'a significant IT skills shortage'. The 2025 ESG presentation names 'lay-offs and skill shortage simultaneously' as a concern for the German automotive industry.",
     [("VW_SR_2019", 49, "significant IT skills shortage"), ("VW_PRES_ESGPEOPLE", 8, "lay-offs and skill shortage simultaneously")],
     "SR 2022 treats the shortage of skilled workers as a risk managed by HR. SR 2019 describes quantitative workforce planning, for example shortages of specialists in future-relevant groups.",
     [("MB_SR_2022", 7, "shortage of skilled workers"), ("MB_SR_2019", 174, "shortage of specialists in a future-relevant focus group")],
     "Qualitative only. Neither company quantifies a skill gap in the processed documents.",
     "Context (official/industry data): IW 2023 survey, 81.9% of automotive firms see large or medium training needs in technical competences (see government dataset)."),
    ("Reskilling strategies",
     "Volkswagen AG (Germany, 10 sites), 2021-2023: more than 6,500 employees reskilled (investor slide, Nov 2024). The 2025 ESG presentation describes reskilling concepts that make it easier to move from direct to indirect roles.",
     [("VW_PRES_CA100", 15, "Reskilling >6.500 Employees"), ("VW_PRES_ESGPEOPLE", 21, "innovative reskilling concepts")],
     "D.SHIFT: retraining for production employees at German sites, leading to data-specialist roles. Pilot: 11 employees (Berlin); a further 22 production employees completed it at Stuttgart-Untertürkheim (SR 2023).",
     [("MB_AR_2023", 94, "D.SHIFT is a retraining programme"), ("MB_SR_2023", 133, "22 production employees have now completed their retraining")],
     "NOT comparable: VW figure is a cumulative lower bound for all reskilling at VW AG; the MB figure covers one named programme; BMW reports no reskilling headcount. Do not rank.",
     "INTERPRETATION: VW reports reskilling at scale in aggregate; MB reports a small, targeted production-to-data pathway. The reported numbers differ in scope by design."),
    ("Upskilling strategies",
     "The Volkswagen Group Academy is presented as the 'central driver for re- and upskilling at Volkswagen AG'. More than 28,000 VW AG employees were upskilled in 2021-2023. The Degreed learning platform is mentioned from 2022.",
     [("VW_PRES_ESGPEOPLE", 16, "central driver for re- and upskilling"), ("VW_PRES_CA100", 15, "Upskilling >28.000 Employees")],
     "Turn2Learn was launched worldwide in 2022. It combines external learning platforms, customised training and strategic learning paths, with specialised TechAcademies (e.g. Production & Supply Chain) under the same umbrella.",
     [("MB_AR_2023", 94, "launched the Turn2Learn initiative worldwide"), ("MB_SR_2023", 132, "TechAcademies")],
     "No common upskilling participation metric.",
     ""),
    ("Training investments",
     "VW Group training costs, excluding vocational training: €398.6m in 2022 (restated to €399.3m) and €487.7m in 2023. Volkswagen AG: €103.4m in 2023. Transformation qualification budget at VW AG: €200m (slide).",
     [("VW_SR_2023", 102, "487.7"), ("VW_PRES_CA100", 15, "Trafo-Budget 200 Mio. €")],
     "Germany scope (MBG AG, MB AG): training costs (incl. dual studies) €93m / €97m / €95m and further-education costs €62m / €69m / €81m for 2021 / 2022 / 2023. Planned: more than €1.3bn in Germany and more than €2bn worldwide by 2030 (Turn2Learn).",
     [("MB_SR_2023", 132, "95 97 93"), ("MB_SR_2023", 130, "more than €2 billion in worldwide employee training by 2030")],
     "NOT comparable: VW Group = global and excludes vocational training; BMW Group = global and includes vocational training; MB = selected German entities and includes dual studies. The definitions of 'training' and 'further education' differ. No ranking.",
     ""),
    ("Employee development (vocational training)",
     "Young people in vocational training, VW Group worldwide: 18,651 (2015) up to 19,490 (2016), down to 16,590 (2022) and 17,124 (2025). Complete 2015-2025 series in kpi_register.",
     [("VW_AR_2015", 186, "trained 18,651 young people"), ("VW_AR_2025", 105, "17,124 young people")],
     "Daimler trainees worldwide: 8,307 (2015), 7,960 (2016), 8,097 (2017), 8,061 (2018), 7,937 (2019). Around 1,900 young people per year started vocational training in Germany (2015-2017). No comparable worldwide series after 2019 (truck spin-off); SR 2023 gives 4,817 / 4,467 / 4,311 trainees for 2021-2023 on the new scope.",
     [("MB_AR_2015", 110, "8,307 apprentices and trainees worldwide"), ("MB_AR_2018", 219, "8,061 trainees")],
     "NOT comparable in levels: the group sizes differ, Daimler included trucks before the 2021 spin-off, and BMW changed its definition in 2021. Within-company trends only.",
     ""),
    ("Training outcomes",
     "Strategic KPI (VW Group, active workforce): 22.1 hours per employee in 2023 against a 24.0 target; 20.8 in 2024 against a 26.0 target. Neither target was met. VW suspended the KPI for 2025-2026. ESRS metric: 18.9 hours (2024) and 21.6 hours (2025).",
     [("VW_AR_2024", 171, "With an average of 20.8 (22.1) hours per employee"), ("VW_AR_2025", 152, "has been suspended for the reporting years 2025 and 2026")],
     "Qualification hours per employee (Germany entities): 24.5 (2015), 18.9 (2019), 11.9 (2020, COVID-19), 11.2 (2021), 16.0 (2022 and 2023). Target: enable more than 70% of employees to work successfully in the digital transformation by 2030 (AR 2024).",
     [("MB_SR_2019", 177, "Qualification hours per employee per year 24.5 21.0 21.0 22 18.9"), ("MB_AR_2024", 201, "Enable more than 70% of employees")],
     "NOT comparable across companies: VW is group-wide with changing bases (with/without e-learning, active workforce, ESRS); BMW is group-wide (days until 2019, hours from 2020, partly extrapolated); MB is German entities with a changing entity scope. Within-company series contain methodology breaks (see chart notes).",
     "INTERPRETATION: all three series show a COVID-19 dip in 2020 and a partial recovery to 2023. VW and BMW both report lower values again in 2024-2025, alongside cost/efficiency programmes (VW states this link explicitly; for BMW it is not stated)."),
    ("Challenges and barriers",
     "SR 2017: the transformation 'poses a challenge to existing production methods and workforce qualifications'. AR 2024 attributes lower training hours to the prioritised implementation of efficiency programmes.",
     [("VW_SR_2017", 26, "poses a challenge to existing production methods and workforce qualifications"), ("VW_AR_2024", 171, "prioritized implementation of efficiency programs")],
     "SR 2020 attributes lower qualification days/hours to COVID-19 (lockdown, short-time work). SR 2021 notes that growing use of self-directed learning formats is not fully captured by the metric.",
     [("MB_SR_2020", 142, "Decrease due to covid-19"), ("MB_SR_2021", 201, "increasingly using learning")],
     "Qualitative.",
     "Context: IW 2023 survey, time/staff constraints are named as a barrier by more than 80% of affected firms; costs by about 28% of automotive firms (see government dataset)."),
]

BMW_M = {
    "Digital transformation initiatives": ("In 2023 BMW ran the 'Digital Boost' training campaign to build digital skills across the company (GR 2023). The 2022 report announced it as the company's 'largest-ever training programme', accompanying the 'Digital Process & Impact' initiative.",
        [("BMW_GR_2023", 115, "Digital Boost"), ("BMW_GR_2022", 24, "largest-ever training programme")]),
    "Industry 4.0 implementation": ("SVR 2016: digitalisation 'calls for new skills in fields including artificial intelligence', Big Data analytics and Industry 4.0. GR 2024: the BMW iFACTORY production concept uses data science, AI and virtual planning.",
        [("BMW_SVR_2016", 91, "calls for new skills in fields including artificial intelligence"), ("BMW_GR_2024", 60, "BMW iFACTORY")]),
    "Automation and robotics": ("AR 2018: three new apprenticeship profiles were introduced at the German plant locations, including electronics for automation technology. AR 2017: workforce training in areas such as electric mobility, hydrogen, fuel cells, lightweight construction and robotics.",
        [("BMW_AR_2018", 63, "electronics for automation technology"), ("BMW_AR_2017", 68, "lightweight construction and robotics")]),
    "AI-related competencies": ("GR 2024: in-depth training on employees' digital skills, focused mainly on generative AI. SVR 2019: AI listed among the future areas for qualification.",
        [("BMW_GR_2024", 169, "generative artificial intelligence"), ("BMW_SVR_2019", 116, "artificial intelligence")]),
    "Workforce skill gaps": ("GR 2024: BMW's skills approach 'ensures the availability of the necessary skills' despite the shortage of skilled labour. SVR 2016: digitalisation requires new skills.",
        [("BMW_GR_2024", 166, "despite the shortage of skilled labour")]),
    "Reskilling strategies": ("The BMW Group Academy supports employees' up-skilling and re-skilling with tailored courses (SVR 2019). From 2024 the Board of Management reviews qualification and retraining measures several times a year as part of the transformation ('Just Transition'). No reskilling headcount is reported in the processed documents.",
        [("BMW_SVR_2019", 115, "up-skilling and re-skilling"), ("BMW_GR_2024", 108, "retraining measures")]),
    "Upskilling strategies": ("Training participations rose from 770,000 (2020) to about 1.4 million (2023); these are participations, not distinct employees. The 'Digital Boost' campaign ran in 2023. GR 2025 describes a facility where all employees can explore emerging technologies (digitalisation, AI, electric drivetrains, automation, robotics).",
        [("BMW_GR_2023", 115, "at around 1.4 million"), ("BMW_GR_2025", 92, "explore and master emerging technologies")]),
    "Training investments": ("Expenditure on training and further education, BMW Group (includes vocational training): €352m (2015), €370m (2019), €279m (2020, COVID-19), €388.6m (2021), €416.0m (2022), €469m (2023), €415m (2024), €377m (2025).",
        [("BMW_SVR_2015", 68, "€ 352 million"), ("BMW_GR_2023", 115, "€ 469 million")]),
    "Employee development (vocational training)": ("Apprentices at 31 December: 4,700 (2015) up to 4,964 (2018) and 4,801 (2019). The series continues with 4,672 (2020), 4,517 (2021), 4,690 (2022, BMW Brilliance included for the first time) and 5,007 (2023). BMW AG offers apprentices permanent employment at its plants after training (GR 2023). About 1,200 trainees were recruited in Germany in 2020.",
        [("BMW_AR_2019", 41, "4,964 4,801"), ("BMW_GR_2023", 116, "permanent employment at the BMW plants")]),
    "Training outcomes": ("Days of further training per employee: 4.1 (2015) falling to 3.3 (2019). Hours per employee: 16.0 (2020), 23.7 (2023), 17.7 (2025). BMW AG Academy (Germany), tariff employees: 18.2 h (2015), 7.1 h (2020), 20.7 h (2023); Meister: 68.9 h (2023). Effectiveness is assessed with final tests and participant evaluations (GR 2024).",
        [("BMW_GR_2025", 175, "average of 17.7 hours per employee"), ("BMW_GR_2024", 169, "final tests")]),
    "Challenges and barriers": ("GR 2025: challenges for the employment structure are addressed 'through targeted skills development and restructuring'. The Munich main plant is being converted, including combustion-engine production, to 100% electric mobility by 2027. GR 2020: COVID-19 moved training to virtual formats and reduced spending.",
        [("BMW_GR_2025", 47, "skills development and restructuring"), ("BMW_GR_2020", 110, "coronavirus pandemic")]),
}
check_rows, mat_rows = [], []


def resolve(supports):
    out = []
    for doc, pg, quote in supports:
        ok = norm(quote) in page_text(doc, pg)
        ids = ev[(ev.doc_id == doc) & (ev.pdf_page == str(pg)) & ev.evidence_text.str.contains(re.escape(quote[:40]), regex=True)].evidence_id.tolist()
        check_rows.append({"doc_id": doc, "pdf_page": pg, "quote": quote, "quote_found_on_page": ok, "matching_evidence_ids": "; ".join(ids)})
        out.append(f"{doc} p.{pg} \"{quote}\"" + (f" [{ids[0]}]" if ids else "") + ("" if ok else " [QUOTE NOT VERIFIED]"))
    return " | ".join(out)


for dim, vw, vws, mb, mbs, comp, interp in M:
    mat_rows.append({"comparison_dimension": dim,
                     "Volkswagen Group - reported evidence": vw, "Volkswagen Group - sources (doc, page, quote)": resolve(vws),
                     "BMW Group - reported evidence": BMW_M[dim][0], "BMW Group - sources (doc, page, quote)": resolve(BMW_M[dim][1]),
                     "Mercedes-Benz Group - reported evidence": mb, "Mercedes-Benz Group - sources (doc, page, quote)": resolve(mbs),
                     "quantitative_comparability": comp, "analytical_interpretation (author's, not reported fact)": interp})
matrix = pd.DataFrame(mat_rows)
quote_check = pd.DataFrame(check_rows)
print("comparison quotes verified:", int(quote_check.quote_found_on_page.sum()), "/", len(quote_check))

# ---------------------------------------------------------------- 6. TIME SERIES
kpi_ts = kpi[kpi.verification_status.str.startswith("VERIFIED")][["company", "metric", "reporting_period", "value", "unit", "geographic_scope", "workforce_scope",
                                                                   "doc_id", "pdf_page", "definition_and_comparability_notes", "kpi_id"]].copy()


def per(y):
    m = re.match(r"(\d{4})", y)
    if not m: return "Multi-year / undated"
    y = int(m.group(1))
    return next((p for p in PERIODS if int(p[-10:-6]) <= y <= int(p[-5:-1])), "Outside 2015-2025")  # "Period n (YYYY-YYYY)"


kpi_ts["analytical_period"] = kpi_ts.reporting_period.map(per)
kpi_ts = kpi_ts.sort_values(["company", "metric", "reporting_period"])
ev_year = (ev[ev.source_category == "Company"].assign(year=lambda d: d.reporting_year.str[:4])
           .groupby(["company_or_institution", "year", "analytical_period", "research_theme"]).size().rename("evidence_records").reset_index())

# initiative presence by report-year (main annual & sustainability reports only)
INITIATIVES = {"Volkswagen Group": ["Volkswagen Group Academy", "Pact for the Future", "Faculty 73", "Group People Strategy", "strategic HR planning",
                                    "Degreed", "Charter on Vocational Training", "generative AI"],
               "BMW Group": ["BMW Group Academy", "Industry 4.0", "Today for Tomorrow", "iFACTORY", "Just Transition", "Digital Boost", "generative AI"],
               "Mercedes-Benz Group (Daimler AG until 2021)": ["DigitalLife", "Corporate Academy", "Factory 56", "Digital Readiness", "qualification offensive",
                                                                "Tech Academy", "Turn2Learn", "D.SHIFT", "GenAI"]}
pres = []
for co, terms in INITIATIVES.items():
    pre = "VW" if co.startswith("Volks") else "BMW" if co.startswith("BMW") else "MB"
    for f in sorted(TXT.glob(f"{pre}_*_20*.jsonl")):
        did = f.stem
        if did in CONTENT_DUP or not re.match(rf"{pre}_(AR|SR|GR|SVR)_\d{{4}}$", did):
            continue
        y = did[-4:]
        t = norm(" ".join(json.loads(l)["text"] for l in open(f, encoding="utf-8")))
        for term in terms:
            # "generative AI", "generative artificial intelligence" and "GenAI" are the same term
            pat = r"generative (?:AI\b|artificial intel)|\bGen ?AI\b" if term in ("generative AI", "GenAI") else re.escape(term)
            n = len(re.findall(pat, t, re.I))
            pres.append({"company": co, "initiative_or_term": term, "report_year": y, "doc_id": did, "mentions": n})
presence = pd.DataFrame(pres)
presence = presence.groupby(["company", "initiative_or_term", "report_year"]).agg(mentions=("mentions", "sum"), documents=("doc_id", lambda s: ", ".join(s))).reset_index()
presence["mentioned"] = presence.mentions > 0

# ---------------------------------------------------------------- 7. DATA QUALITY ASSESSMENT
dq = []
for r in source_register.itertuples():
    pre = r.source_id.split("_")[0]
    obtained = r.status.startswith("downloaded")
    auth = {"VW": "High (primary company source)", "MB": "High (primary company source)", "BMW": "High (primary company source)",
            "GOV": "High (official source)", "IND": "Medium-High (research institute / association; check commissioning party)",
            "ACA": "Medium-High (journal article; peer review not individually verified)"}.get(pre, "Unknown")
    if "PRES" in r.source_id:
        auth = "Medium (company investor presentation; slide-level figures, limited definitions)"
    if "VDA" in r.source_id:
        auth = "Medium (study commissioned by industry association; projection)"
    geo = ("Germany-specific" if pre == "GOV" and "EUROSTAT" not in r.source_id else
           "EU/DE comparative" if "EUROSTAT" in r.source_id else
           "Mixed: group-wide (global) with some Germany-specific passages" if pre in ("VW", "MB", "BMW") else
           "Germany-specific" if r.source_id.startswith(("IND_VDA", "IND_FHG", "IND_IW")) else "Global / not Germany-specific")
    ev_n = int((ev.doc_id == r.source_id).sum())
    overall = ("Not usable (not obtained)" if not obtained else "Excluded (content duplicate)" if r.content_duplicate_of else
               "High" if auth.startswith("High") and r.text_extraction_status in ("ok", "n/a (dataset file)") else "Medium")
    dq.append({"assessment_level": "Source", "item_id": r.source_id, "item": r.document_title, "authority": auth,
               "access_and_integrity": ("Downloaded; PDF integrity check passed" if obtained and r.local_file_path.endswith(".pdf") else
                                        "Downloaded" if obtained else r.status),
               "text_extraction": r.text_extraction_status, "geographic_specificity": geo,
               "workforce_specificity": "Mostly group-wide/entity-wide; production-specific statements are exceptions (see workforce_scope per record)" if pre in ("VW", "MB") else
                                        "Industry-level" if pre in ("GOV", "IND") else "Varies by study",
               "evidence_records": ev_n, "known_issues": r.status_note if not obtained else
                   ("Republication of " + r.content_duplicate_of if r.content_duplicate_of else ""), "overall_rating": overall})
DATASET_ISSUES = [
    ("VW training hours per employee", "Definition changes 2019-2025: excl. e-learning (2019-20), excl./incl. web-based training (2021), active workforce basis from 2022, Time-Asset withdrawal-phase adjustment from 2023 (2022 restated 19.9->20.1), separate ESRS metric from 2024 (different employee/company coverage), strategic KPI suspended 2025-26.", "Series has breaks; plot by definition; no cross-company comparison."),
    ("VW training costs", "2022 value restated in SR 2023 (398.6 -> 399.3 EUR m); excludes vocational training costs.", "Use latest restated values and cite both."),
    ("MB qualification hours per employee", "Scope = German entities only; entity scope changed 2021 (Daimler Truck spin-off) and 2022 (MB IP, MB Mobility added); SR 2021/2022 footnote: growing use of self-directed learning formats not fully captured.", "Within-company trend only; Germany scope."),
    ("MB training cost row in SR 2019", "Unit printed as 'in EUR bn' (values 126-129) - inconsistent with EUR million used in other years; likely typesetting error.", "Recorded as printed and flagged; excluded from charts."),
    ("MB training costs 2015-2016 vs 2021-2023", "Different line items ('Costs for training and advanced professional development' vs 'Costs for training incl. dual university studies' / 'Costs for further education') and different entity scopes.", "Not a continuous series."),
    ("Trainee counts", "VW = group-wide year-end count (worldwide); MB = Daimler group incl. trucks until 2018 in located figures; post-2018 consistent worldwide MB series not located in processed text.", "No cross-company level comparison."),
    ("Programme figures from investor presentations", "VW AG re/upskilling counts are cumulative lower bounds ('>'), 2021-2023, without definitions.", "Use as indicative; cite slide."),
    ("BMW Group", "17 of 17 reports obtained by manual browser download from official URLs. Training metric changed from days (2015-2019) to hours (2020+); expenditure includes vocational training; participation counts are participations, not persons.", "Within-company trends only; definition break 2019/2020."),
    ("Automated qualitative passages", "Retrieved by lexicon; ~ a minority may be off-topic or contain residual PDF layout artefacts; not individually reviewed.", "Use evidence_id to open the page before quoting in the thesis."),
    ("Eurostat AI and digital-skills indicators", "All enterprises (10+ employees) / all individuals 16-74 - not automotive- or manufacturing-specific; questionnaire revisions over time.", "Context only."),
]
for item, issue, handling in DATASET_ISSUES:
    dq.append({"assessment_level": "Dataset/series", "item_id": "", "item": item, "authority": "", "access_and_integrity": "", "text_extraction": "",
               "geographic_specificity": "", "workforce_specificity": "", "evidence_records": "", "known_issues": issue, "overall_rating": "Handling: " + handling})
dqa = pd.DataFrame(dq)

# ---------------------------------------------------------------- 8. WRITE CSVs
company_comparison = comparison_long
outputs = {
    "source_register.csv": source_register, "academic_literature_dataset.csv": academic,
    "government_industry_dataset.csv": govind, "company_comparison_dataset.csv": company_comparison,
    "data_quality_assessment.csv": dqa, "extracted_evidence_dataset.csv": ev,
}
for name, df in outputs.items():
    df.to_csv(CSV / name, index=False, encoding="utf-8-sig")
matrix.to_csv(CMP / "comparison_matrix_VW_BMW_MB.csv", index=False, encoding="utf-8-sig")
quote_check.to_csv(CMP / "comparison_matrix_quote_verification.csv", index=False, encoding="utf-8-sig")
kpi_ts.to_csv(CMP / "time_series_verified_kpis.csv", index=False, encoding="utf-8-sig")
ev_year.to_csv(CMP / "time_series_evidence_by_year_theme.csv", index=False, encoding="utf-8-sig")
presence.to_csv(CMP / "initiative_presence_by_report_year.csv", index=False, encoding="utf-8-sig")
source_register.to_csv(DOC / "SOURCE_REGISTER.csv", index=False, encoding="utf-8-sig")
for name in ("company_comparison_dataset.csv", "extracted_evidence_dataset.csv"):
    shutil.copy(CSV / name, FIN / name)

# ---------------------------------------------------------------- 9. EXCEL MASTER
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ev_cols = ["evidence_id", "reporting_year", "analytical_period", "research_theme", "evidence_text", "numerical_value", "unit",
           "publication_title", "document_type", "pdf_page", "printed_page", "section_heading_proxy", "geographic_scope", "workforce_scope",
           "data_quality_notes", "verification_status", "original_url", "local_file_path", "doc_id", "kpi_id", "reporting_entity"]


def company_sheet(co):
    s = ev[ev.company_or_institution == co].copy()
    s["_q"] = (s.kpi_id == "").astype(int)
    return s.sort_values(["_q", "research_theme", "reporting_year"])[ev_cols]


sheets = [
    ("Volkswagen", company_sheet(COMPANIES[0])), ("BMW", company_sheet(COMPANIES[1])), ("Mercedes-Benz", company_sheet(COMPANIES[2])),
    ("Government and Industry Data", govind), ("Academic Literature", academic),
    ("Comparative Analysis", matrix), ("Source Register", source_register), ("Data Quality Assessment", dqa),
    ("KPI Time Series", kpi_ts), ("Comparison by Period", comparison_long), ("Initiative Presence", presence),
]
xl_path = XL / "research_data_master.xlsx"
with pd.ExcelWriter(xl_path, engine="openpyxl") as xw:
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    for name, df in sheets:
        df = df.map(lambda v: ILLEGAL_CHARACTERS_RE.sub("", v) if isinstance(v, str) else v)
        df.to_excel(xw, sheet_name=name[:31], index=False)
        ws = xw.sheets[name[:31]]
        ws.freeze_panes = "A2"
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="2A5D8F")
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for i, col in enumerate(df.columns, 1):
            width = min(60, max(10, int(df[col].astype(str).str.len().clip(upper=400).quantile(0.9) if len(df) else 10) // 2 + 4, len(str(col)) + 2))
            if any(k in str(col) for k in ("evidence_text", "reported evidence", "abstract", "sources", "explanation", "status_note", "known_issues", "interpretation")):
                width = 80
            ws.column_dimensions[get_column_letter(i)].width = width
        wrap = Alignment(wrap_text=True, vertical="top")
        for row in ws.iter_rows(min_row=2, max_row=min(ws.max_row, 3000)):
            for c in row:
                c.alignment = wrap
        ws.auto_filter.ref = ws.dimensions
shutil.copy(xl_path, FIN / "research_data_master.xlsx")
print({k: len(v) for k, v in outputs.items()}, "matrix rows", len(matrix))
