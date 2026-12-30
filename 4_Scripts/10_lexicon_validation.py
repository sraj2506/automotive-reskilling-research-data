"""Validation of the theme lexicon of 06_extract_evidence.py against manual (hand) coding.

Two modes
---------
  python 10_lexicon_validation.py sample   -> draws the samples and writes the coding workbook
  python 10_lexicon_validation.py score    -> reads the hand-coded workbook and computes precision and recall

Design
------
Population: all sentence-level passages of the company reports (VW, BMW, Mercedes-Benz) that pass the
same filters as 06_extract_evidence.py (no index or contents pages, 60-900 characters, no content duplicates).

* Precision sample: for every theme, 10 passages drawn at random from all passages that the lexicon
  (including the co-term rules) assigns to that theme -> 150 passage-theme pairs. The coder decides for each
  pair whether the passage really concerns the theme (1) or not (0).
  Precision = share of pairs coded 1.
* Recall sample: 150 passages drawn at random from all workforce-related passages (at least one workforce
  co-term, the context in which the themes occur). The lexicon labels are NOT shown. The coder marks every
  theme the passage concerns. Recall = share of hand-coded theme assignments that the lexicon also made.
  Recall is therefore estimated within workforce-related passages.

The random seed is fixed so that the same samples are drawn every time. The coding itself must be done by
the researcher; this script never fills in codes.
"""
import importlib.util, json, math, random, re, sys
from pathlib import Path
import pandas as pd
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE as ILLEGAL  # control characters from the PDF text layer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "03_ANALYSIS" / "LEXICON_VALIDATION"
WB = OUT / "lexicon_validation_coding.xlsx"
SEED, N_PREC, N_REC = 20261207, 10, 150

spec = importlib.util.spec_from_file_location("ev", Path(__file__).with_name("06_extract_evidence.py"))
ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
THEMES = list(ev.THEMES)
SHORT = {t: "T" + t[:2] for t in THEMES}


def lexicon_themes(ps):
    co = len(ev.WORKFORCE_CO.findall(ps))
    out = []
    for theme, rx in ev.THEMES.items():
        if not rx.search(ps):
            continue
        if theme in ev.NEED_CO and co == 0:
            continue
        if theme in ev.NEED_SKILL_CO and not ev.SKILL_CO.search(ps):
            continue
        out.append(theme)
    return out


def population():
    import csv
    reg = {r["doc_id"]: r for r in csv.DictReader(open(ROOT / "logs" / "download_log.csv", encoding="utf-8"))}
    rows = []
    for f in sorted(ev.TXT.glob("*.jsonl")):
        did = f.stem
        if not did.startswith(("VW_", "BMW_", "MB_")) or did in ev.CONTENT_DUPLICATES or did not in reg or reg[did]["status"] != "downloaded":
            continue
        for line in open(f, encoding="utf-8"):
            p = json.loads(line)
            txt = ev.norm(p["text"])
            if len(ev.INDEX_PAGE.findall(txt)) >= 4 or re.search(r"\b(table of )?contents\b", txt[:200], re.I) and len(txt) < 2500:
                continue
            for ps in ev.passages(txt):
                if len(ps) > 900:
                    continue
                rows.append({"doc_id": did, "pdf_page": p["pdf_page"], "passage": ILLEGAL.sub("", ps),
                             "workforce": bool(ev.WORKFORCE_CO.search(ps)), "lexicon": lexicon_themes(ps)})
    # drop exact repeats (running headers, repeated boilerplate)
    seen, uniq = set(), []
    for r in rows:
        if r["passage"] not in seen:
            seen.add(r["passage"]); uniq.append(r)
    return uniq


def sample():
    pop = population()
    rnd = random.Random(SEED)
    prec = []
    for t in THEMES:
        cand = [r for r in pop if t in r["lexicon"]]
        for r in rnd.sample(cand, min(N_PREC, len(cand))):
            prec.append({"id": f"P{len(prec) + 1:03d}", "theme": t, "doc_id": r["doc_id"], "pdf_page": r["pdf_page"],
                         "passage": r["passage"], "relevant (1/0)": ""})
    wf = [r for r in pop if r["workforce"]]
    rec_rows = rnd.sample(wf, N_REC)
    rec = []
    for i, r in enumerate(rec_rows, 1):
        row = {"id": f"R{i:03d}", "doc_id": r["doc_id"], "pdf_page": r["pdf_page"], "passage": r["passage"]}
        row.update({SHORT[t]: "" for t in THEMES})
        rec.append(row)
    key = pd.DataFrame([{"id": f"R{i:03d}", **{SHORT[t]: int(t in r["lexicon"]) for t in THEMES}} for i, r in enumerate(rec_rows, 1)])
    OUT.mkdir(parents=True, exist_ok=True)
    instr = pd.DataFrame({"Instructions": [
        "This workbook validates the theme lexicon against hand coding. Code every row yourself; do not use the lexicon labels.",
        "Sheet 'precision': for each row, read the passage and enter 1 if it really concerns the stated theme, otherwise 0.",
        "A passage concerns a theme when its content (not just a word) is about that theme in a workforce context.",
        "Sheet 'recall': for each passage, enter 1 in every theme column (T01 to T15) that the passage concerns; leave the others empty.",
        "Theme codes: " + "; ".join(f"{SHORT[t]} = {t[3:]}" for t in THEMES),
        "If a passage is unreadable (layout fragments), enter 0 in precision, or leave all recall columns empty and write 'unreadable' in the note column.",
        f"Population: {len(pop)} unique passages from the company reports; {len(wf)} of them workforce-related. Seed {SEED}.",
        "When finished, save the file under the same name and run: python THESIS_RESEARCH_DATA/scripts/10_lexicon_validation.py score"]})
    with pd.ExcelWriter(WB) as xw:
        instr.to_excel(xw, sheet_name="instructions", index=False)
        pd.DataFrame(prec).to_excel(xw, sheet_name="precision", index=False)
        d = pd.DataFrame(rec); d["note"] = ""; d.to_excel(xw, sheet_name="recall", index=False)
    key.to_csv(OUT / "recall_lexicon_labels_DO_NOT_OPEN_BEFORE_CODING.csv", index=False)
    from openpyxl import load_workbook
    wb = load_workbook(WB)
    for ws, widths in [(wb["instructions"], {"A": 160}), (wb["precision"], {"B": 34, "E": 110, "F": 14}), (wb["recall"], {"D": 110})]:
        for col, w in widths.items():
            ws.column_dimensions[col].width = w
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = c.alignment.copy(wrap_text=True, vertical="top")
    wb.save(WB)
    print(f"population {len(pop)} passages ({len(wf)} workforce-related); precision sample {len(prec)}; recall sample {len(rec)} -> {WB}")


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def score():
    prec = pd.read_excel(WB, sheet_name="precision", dtype=str).fillna("")
    rec = pd.read_excel(WB, sheet_name="recall", dtype=str).fillna("")
    key = pd.read_csv(OUT / "recall_lexicon_labels_DO_NOT_OPEN_BEFORE_CODING.csv", dtype=str).set_index("id")
    col = "relevant (1/0)"
    if (prec[col].str.strip() == "").any():
        sys.exit(f"precision sheet incomplete: {(prec[col].str.strip() == '').sum()} rows not coded")
    rows = []
    for t in THEMES:
        p = prec[prec.theme == t]; k = int((p[col].str.strip() == "1").sum()); n = len(p)
        hand = rec[SHORT[t]].str.strip() == "1"; lex = rec["id"].map(key[SHORT[t]]).astype(int) == 1
        tp, fn = int((hand & lex).sum()), int((hand & ~lex).sum())
        lo, hi = wilson(k, n)
        rows.append({"theme": t, "precision_k": k, "precision_n": n, "precision": round(k / n, 3) if n else None,
                     "precision_95ci": f"{lo:.2f}-{hi:.2f}", "recall_tp": tp, "recall_hand_positives": tp + fn,
                     "recall": round(tp / (tp + fn), 3) if tp + fn else None})
    res = pd.DataFrame(rows)
    K, N = res.precision_k.sum(), res.precision_n.sum(); TP, HP = res.recall_tp.sum(), res.recall_hand_positives.sum()
    lo, hi = wilson(K, N); rlo, rhi = wilson(TP, HP)
    res.loc[len(res)] = {"theme": "ALL THEMES", "precision_k": K, "precision_n": N, "precision": round(K / N, 3),
                         "precision_95ci": f"{lo:.2f}-{hi:.2f}", "recall_tp": TP, "recall_hand_positives": HP,
                         "recall": round(TP / HP, 3) if HP else None}
    res.to_csv(OUT / "lexicon_validation_results.csv", index=False)
    print(res.to_string(index=False)); print(f"overall recall 95% CI {rlo:.2f}-{rhi:.2f}")


if __name__ == "__main__":
    {"sample": sample, "score": score}[sys.argv[1] if len(sys.argv) > 1 else "sample"]()
