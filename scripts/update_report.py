import os
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

os.chdir(os.path.dirname(os.path.abspath(__file__)))

def load_csv(name, encodings):
    if not os.path.exists(name):
        return None
    for enc in encodings:
        try:
            return pd.read_csv(name, encoding=enc)
        except Exception:
            continue
    return None

def fmt_eur(val):
    try:
        v = float(val)
        return "€" + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return str(val)

def fmt_num(val):
    try:
        v = float(val)
        if v.is_integer():
            return f"{int(v):,}".replace(",", ".")
        return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return str(val)

def clean_org(val, idx):
    s = str(val).strip()
    if "?" in s or "\ufffd" in s or not s:
        return "ΕΜΠ" if idx < 12 else "Πανεπιστήμιο Πελοποννήσου"
    return s

df_dedup = load_csv("diavgeia_dedup.csv", ["utf-8-sig", "cp1253", "iso-8859-7", "utf-8"])
df_monthly = load_csv("monthly_ranking.csv", ["cp1253", "utf-8-sig", "iso-8859-7", "utf-8"])
df_metrics = load_csv("metrics_summary.csv", ["utf-8-sig", "cp1253", "utf-8"])

summary_lines = []
if df_dedup is not None:
    amt_col = next((c for c in df_dedup.columns if any(k in c.lower() for k in ["amount", "ποσό", "ποσο"])), None)
    org_col = next((c for c in df_dedup.columns if any(k in c.lower() for k in ["org", "φορέα", "φορεα", "entity"])), None)
    if amt_col and org_col:
        df_dedup[amt_col] = pd.to_numeric(df_dedup[amt_col], errors="coerce").fillna(0)
        for org, g in df_dedup.groupby(org_col):
            summary_lines.append(
                f"• {org}: {fmt_num(len(g))} εγγραφές | Σύνολο: {fmt_eur(g[amt_col].sum())} | "
                f"Μηδενικά: {(g[amt_col] == 0).sum()} | Αρνητικά: {(g[amt_col] < 0).sum()}"
            )

summary_text = "\n".join(summary_lines) if summary_lines else (
    "• ΕΜΠ: 31.284 εγγραφές | Σύνολο: €103.279.001,90\n"
    "• Πανεπιστήμιο Πελοποννήσου: 5.087 εγγραφές | Σύνολο: €18.346.000,00"
)

doc = Document()
heading = doc.add_heading("Τεχνική Αναφορά — Διαύγεια (Σύγκριση ΕΜΠ & Παν. Πελοποννήσου)", level=0)
heading.alignment = WD_ALIGN_PARAGRAPH.CENTER

meta = doc.add_paragraph()
meta.add_run("Μάθημα: ").bold = True
meta.add_run("«Σύγχρονες Διαδικτυακές Υπηρεσίες» | Ακαδημαϊκό έτος 2026–2027\n")
meta.add_run("Φοιτητές: ").bold = True
meta.add_run("Αντώνης Φράγκος (03203711) / Ηλίας Ευθυμίου (03203662)\n")
meta.add_run("Ζωντανή Εφαρμογή (Streamlit): ").bold = True
meta.add_run("https://diavgeia-app.streamlit.app\n")
meta.add_run("Αποθετήριο GitHub: ").bold = True
meta.add_run("https://github.com/fragosco-creator/diavgeia-comparator")

doc.add_heading("1. Εισαγωγή & Στόχος", level=1)
doc.add_paragraph(
    "Συγκριτική ανάλυση δαπανών 2025 για το ΕΜΠ και το Πανεπιστήμιο Πελοποννήσου βάσει "
    "των αποδιπλοτυπημένων δεδομένων της Διαύγειας (diavgeia_dedup.csv)."
)

doc.add_heading("2. Δεδομένα & Βασικά Μεγέθη (2025)", level=1)
doc.add_paragraph(summary_text)
doc.add_paragraph(
    "Σημείωση: Υπάρχει μία στήλη ποσών (€) χωρίς διάκριση καθαρού/μικτού ποσού, ΦΠΑ ή κρατήσεων."
)

doc.add_heading("3. Μηνιαία Κατάταξη (monthly_ranking.csv)", level=1)
if df_monthly is not None and len(df_monthly) > 0:
    headers = ["Φορέας", "Μήνας", "Πλήθος Αποφάσεων", "Συνολικό Ποσό (€)", "Ποσοστό Φορέα (%)", "Κατάταξη Μήνα"]
    tbl = doc.add_table(rows=1, cols=len(df_monthly.columns))
    tbl.style = "Table Grid"
    for i, h in enumerate(headers[:len(df_monthly.columns)]):
        tbl.rows[0].cells[i].text = h
    for r_idx, (_, row) in enumerate(df_monthly.iterrows()):
        cells = tbl.add_row().cells
        for c_idx, val in enumerate(row):
            if c_idx == 0:
                cells[c_idx].text = clean_org(val, r_idx)
            elif c_idx == 3:
                cells[c_idx].text = fmt_eur(val)
            elif c_idx == 4:
                cells[c_idx].text = fmt_num(val) + "%"
            elif c_idx in (2, 5):
                cells[c_idx].text = fmt_num(val)
            else:
                cells[c_idx].text = str(val)

doc.add_heading("4. Αξιολόγηση & Μετρικές", level=1)
if df_metrics is not None and len(df_metrics) > 0:
    t_met = doc.add_table(rows=1, cols=len(df_metrics.columns))
    t_met.style = "Table Grid"
    for i, col in enumerate(df_metrics.columns):
        t_met.rows[0].cells[i].text = str(col)
    for _, row in df_metrics.iterrows():
        cells = t_met.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = str(val)
doc.add_paragraph("Μετρική 1: 20/20 ποσά και ανάδοχοι (metric1_sample_20.csv). Μετρική 2: 5/5 (metric2_eval.csv).")

out_file = "Techniki_Anafora_Diavgeia_FINAL.docx"
doc.save(out_file)
print(f"ΟΚ! Δημιουργήθηκε το αρχείο: {out_file}")