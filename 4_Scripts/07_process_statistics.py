"""Build the government/industry statistical observations (Eurostat) with full labels.

Raw bulk SDMX-CSV extracts are kept in 01_RAW_DOCUMENTS/GOVERNMENT (downloaded by
01_download_documents.py). Here we query Eurostat's JSON-stat API for Germany and
EU27_2020 only, which returns human-readable labels for every code, and store the
raw JSON responses next to the CSVs for audit. No values are computed or imputed.

Output: 02_PROCESSED_DATA/CSV/eurostat_observations.csv
"""
import csv, itertools, json, time
from datetime import date
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "01_RAW_DOCUMENTS" / "GOVERNMENT"
OUT = ROOT / "02_PROCESSED_DATA" / "CSV" / "eurostat_observations.csv"
API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"

QUERIES = [
    # dataset, filters, theme, comparability note
    ("isoc_eb_ai", {"geo": ["DE", "EU27_2020"], "size_emp": ["GE10"], "unit": ["PC_ENT"],
                    "indic_is": ["E_AI_TANY", "E_AI_TGE2", "E_AI_TAR"]},
     "03 Artificial intelligence implementation",
     "All enterprises with 10+ employees (NACE C10-S951 excl. K); NOT manufacturing- or automotive-specific. Survey questions/AI definition revised over time; 2021 vs 2023+ only cautiously comparable."),
    ("trng_cvt_01s", {"geo": ["DE", "EU27_2020"], "size_emp": ["TOTAL", "GE250"], "unit": ["PC"],
                      "training": ["CO", "OF", "NO_CVT"]},
     "08 Upskilling programmes",
     "Continuing Vocational Training Survey (CVTS), 5-yearly; all sectors (not automotive-specific). 2020 wave affected by COVID-19."),
    ("isoc_sk_dskl_i21", {"geo": ["DE", "EU27_2020"], "ind_type": ["IND_TOTAL"], "unit": ["PC_IND"],
                          "indic_is": ["I_DSK2_BAB", "I_DSK2_AB"]},
     "05 Digital skill requirements",
     "Individuals aged 16-74, whole population (not workforce- or sector-specific). Digital Skills Indicator 2.0 from 2021; not comparable with pre-2021 DSI."),
]


def fetch(ds, filt):
    params = [("lang", "EN")] + [(k, v) for k, vs in filt.items() for v in vs]
    for attempt in range(4):
        try:
            r = requests.get(API + ds, params=params, timeout=120)
            r.raise_for_status()
            return r.json(), r.url
        except Exception as e:  # noqa: BLE001
            print("retry", ds, e); time.sleep(5 * (attempt + 1))
    raise RuntimeError(ds)


rows = []
for ds, filt, theme, note in QUERIES:
    js, url = fetch(ds, filt)
    (RAW / f"GOV_EUROSTAT_{ds.upper()}_DE_EU27_jsonstat.json").write_text(json.dumps(js, ensure_ascii=False, indent=1), encoding="utf-8")
    ids, sizes = js["id"], js["size"]
    dims = {d: js["dimension"][d]["category"] for d in ids}
    order = {d: sorted(dims[d]["index"], key=lambda k: dims[d]["index"][k]) for d in ids}
    for flat, combo in enumerate(itertools.product(*[order[d] for d in ids])):
        v = js["value"].get(str(flat))
        if v is None:
            continue
        lab = {d: dims[d]["label"][c] for d, c in zip(ids, combo)}
        code = dict(zip(ids, combo))
        rows.append({
            "dataset_code": ds, "dataset_label": js.get("label", ""), "publisher": "Eurostat",
            "geo_code": code["geo"], "geo_label": lab["geo"], "time_period": code["time"],
            "indicator_code": code.get("indic_is") or code.get("training", ""),
            "indicator_label": lab.get("indic_is") or lab.get("training", ""),
            "breakdown": "; ".join(f"{d}={lab[d]}" for d in ids if d not in ("geo", "time", "indic_is", "training", "freq")),
            "value": v, "unit": lab.get("unit", ""), "status_flag": (js.get("status") or {}).get(str(flat), ""),
            "research_theme": theme, "geographic_scope": "Germany" if code["geo"] == "DE" else "Europe (EU27_2020)",
            "comparability_notes": note, "api_url": url, "data_last_updated": js.get("updated", ""),
            "download_date": date.today().isoformat(),
        })
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(f"eurostat observations={len(rows)}")
