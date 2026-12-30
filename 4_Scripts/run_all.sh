#!/usr/bin/env bash
# Reproduce the full pipeline. Run from the project root ("German automotive"):
#   bash THESIS_RESEARCH_DATA/scripts/run_all.sh
# Requires: python3 -m venv .venv && .venv/bin/pip install -r THESIS_RESEARCH_DATA/scripts/requirements.txt
set -euo pipefail
PY=".venv/bin/python -I"
S=THESIS_RESEARCH_DATA/scripts
$PY $S/01_download_documents.py $S/manifest_direct.csv          # VW + Mercedes-Benz official reports
$PY $S/01_download_documents.py $S/manifest_gov_industry.csv    # government, statistics, industry, international
$PY $S/02_academic_search.py                                    # OpenAlex literature search (results change over time)
$PY $S/03_select_academic.py                                    # core set + OA manifest
$PY $S/01_download_documents.py $S/manifest_academic.csv        # legal open-access PDFs
# BMW: reports are downloaded manually in a browser (bmwgroup.com blocks scripts) and saved as
# 01_RAW_DOCUMENTS/BMW/<doc_id>.pdf (ids in manifest_archive_pending.csv); this step registers them.
$PY $S/01b_register_manual_downloads.py
$PY $S/04_extract_text.py
$PY $S/05_verify_kpi_register.py
$PY $S/06_extract_evidence.py
$PY $S/07_process_statistics.py
$PY $S/08_build_outputs.py
$PY $S/09_charts.py
