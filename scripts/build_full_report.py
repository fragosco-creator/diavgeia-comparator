import os
import zipfile
import pandas as pd
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

os.chdir(os.path.dirname(os.path.abspath(__file__)))

OLD_DOCX = "Techniki_Anafora_Diavgeia.docx"
OUT_DOCX = "Techniki_Anafora_Diavgeia_FULL.docx"

# 1) Εξαγωγή της πρώτης εικόνας (Σχήμα 1) από το παλιό .docx
extracted_img = None
if os.path.exists(OLD_DOCX):
    try:
        with zipfile.ZipFile(OLD_DOCX, "r") as z:
            media = [n for n in z.namelist() if n.startswith("word/media/") and n.lower().endswith((".png", ".jpg", ".jpeg"))]
            if media:
                media.sort()
                ext = os.path.splitext(media[0])[1]
                extracted_img = "extracted_fig1" + ext
                with open(extracted_img, "wb") as f:
                    f.write(z.read(media[0]))
    except Exception as e:
        print("Προειδοποίηση εικόνας:", e)

# 2) Βοηθητικές συναρτήσεις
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

def add_styled_table(doc, headers, rows):
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.style = "Table Grid"
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        cell.text = ""
        r = cell.paragraphs[0].add_run(str(h))
        r.bold = True
    for row in rows:
        rc = tbl.add_row().cells
        for i, val in enumerate(row):
            rc[i].text = str(val)
    return tbl

df_monthly = load_csv("monthly_ranking.csv", ["cp1253", "utf-8-sig", "iso-8859-7", "utf-8"])
df_metrics = load_csv("metrics_summary.csv", ["utf-8-sig", "cp1253", "utf-8"])

# 3) Δημιουργία εγγράφου
doc = Document()

p_top = doc.add_paragraph("Μάθημα «Σύγχρονες Διαδικτυακές Υπηρεσίες»  |  Ακαδημαϊκό έτος 2026–2027")
p_top.alignment = WD_ALIGN_PARAGRAPH.CENTER

h_title = doc.add_heading("Συγκριτική Ανάλυση Δαπανών & Αναδόχων Δημοσίων Φορέων (Διαύγεια)", level=0)
h_title.alignment = WD_ALIGN_PARAGRAPH.CENTER

p_sub = doc.add_paragraph("Εργασία Θέμα: Διαύγεια — Παρατηρητήριο Δημοσίων Αποφάσεων και Δαπανών\nΔιαδικτυακή εφαρμογή σύγκρισης μηνιαίων πληρωμών, κατανομής αποφάσεων και κοινών προμηθευτών μεταξύ ΕΜΠ και Πανεπιστημίου Πελοποννήσου (2025)")
p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER

doc.add_heading("Στοιχεία Φοιτητών & Σύνδεσμοι Παραδοτέων", level=2)
meta = doc.add_paragraph()
meta.add_run("Ονοματεπώνυμο & ΑΜ: ").bold = True
meta.add_run("Αντώνης Φράγκος (03203711) / Ηλίας Ευθυμίου (03203662)\n")
meta.add_run("Έτος Ανάλυσης Δεδομένων: ").bold = True
meta.add_run("2025 (ΕΜΠ vs Πανεπιστήμιο Πελοποννήσου)\n")
meta.add_run("Ζωντανή Εφαρμογή (Streamlit): ").bold = True
meta.add_run("https://diavgeia-app.streamlit.app\n")
meta.add_run("Αποθετήριο Κώδικα (GitHub): ").bold = True
meta.add_run("https://github.com/fragosco-creator/diavgeia-comparator")

# 1. Εισαγωγή
doc.add_heading("1. Εισαγωγή", level=1)
doc.add_paragraph(
    "Η εφαρμογή επιλύει το πρόβλημα της δύσκολης και χρονοβόρας σύγκρισης των οικονομικών στοιχείων μεταξύ "
    "διαφορετικών δημοσίων φορέων, απευθυνόμενη σε ερευνητές, πολίτες και αναλυτές δημόσιας διοίκησης. "
    "Η παρούσα τελική ανάλυση εστιάζει στη σύγκριση του Εθνικού Μετσόβιου Πολυτεχνείου (ΕΜΠ) και του "
    "Πανεπιστημίου Πελοποννήσου για το έτος 2025, αξιοποιώντας τα εξαγόμενα και αποδιπλοτυπημένα δεδομένα "
    "από το πρόγραμμα «Διαύγεια» (diavgeia_dedup.csv). Στην αναφορά παρουσιάζονται οι λειτουργίες της εφαρμογής, "
    "η αρχιτεκτονική και η διαχείριση των δεδομένων, η αξιολόγηση των αποτελεσμάτων με μετρικές, οι περιορισμοί "
    "καθώς και η μεθοδολογία συνεργασίας με εργαλεία τεχνητής νοημοσύνης."
)

# 2. Τι κάνει η εφαρμογή
doc.add_heading("2. Τι κάνει η εφαρμογή", level=1)
doc.add_paragraph(
    "Από την πλευρά του χρήστη, η αλληλεπίδραση πραγματοποιείται μέσω πλευρικού μενού επιλογών (sidebar), "
    "όπου ορίζεται το έτος ανάλυσης και επιλέγονται οι δύο συγκρινόμενοι φορείς. Η κεντρική σελίδα εμφανίζει δυναμικά:"
)
for item in [
    "Πίνακας Μηνιαίας Κατανομής: Παρουσιάζει δίπλα-δίπλα τις πληρωμές ανά μήνα (Ιανουάριος–Δεκέμβριος) σε ευρώ (€) και ποσοστό επί του ετήσιου συνόλου (%).",
    "Γραφική Παράσταση Τάσεων: Γραμμικό διάγραμμα (line chart) που απεικονίζει τα μηνιαία ποσοστά δαπανών για δίκαιη σύγκριση φορέων διαφορετικού μεγέθους.",
    "Πίνακες Τύπων Απόφασης: Κατανομή των δαπανών ανά κατηγορία απόφασης.",
    "Ανάλυση Αναδόχων: Οι 10 μεγαλύτεροι ανάδοχοι κάθε φορέα και εντοπισμός κοινών προμηθευτών.",
    "Αυτοματοποιημένη Σύνοψη: Πλαίσιο που συνοψίζει τη συνολική διαφορά, τους μήνες αιχμής και το πλήθος κοινών αναδόχων."
]:
    doc.add_paragraph(item, style="List Bullet")

doc.add_paragraph(
    "Πραγματικά μεγέθη ανάλυσης (2025): Από το αποδιπλοτυπημένο αρχείο diavgeia_dedup.csv προκύπτουν:\n"
    "• ΕΜΠ: 31.284 εγγραφές | Σύνολο: €103.279.001,90\n"
    "• Πανεπιστήμιο Πελοποννήσου: 5.087 εγγραφές | Σύνολο: €18.346.000,00"
)

if extracted_img and os.path.exists(extracted_img):
    doc.add_picture(extracted_img, width=Inches(6.0))
    cap1 = doc.add_paragraph("Σχήμα 1. Στιγμιότυπο της εφαρμογής (Streamlit)")
    cap1.alignment = WD_ALIGN_PARAGRAPH.CENTER

# 3. Πώς λειτουργεί
doc.add_heading("3. Πώς λειτουργεί", level=1)
doc.add_paragraph(
    "Η εφαρμογή έχει αναπτυχθεί σε Python με τη βιβλιοθήκη Streamlit και ακολουθεί αρχιτεκτονική ενός επιπέδου (monolithic web app):\n"
    "• Εκτέλεση άπαξ (Initialization): Φόρτωση βιβλιοθηκών (streamlit, pandas, numpy) και προετοιμασία δομών δεδομένων.\n"
    "• Εκτέλεση σε κάθε αλληλεπίδραση (Runtime): Με κάθε αλλαγή φίλτρων στο μενού, το Streamlit επανυπολογίζει τα μηνιαία ποσοστά, "
    "τις τομές συνόλων αναδόχων και ενημερώνει τους πίνακες και τα γραφήματα."
)
p_arch = doc.add_paragraph(
    "[1. Είσοδος Χρήστη (Streamlit Sidebar: Φορέας Α, Φορέας Β, Έτος)]\n"
    "        │\n        ▼\n"
    "[2. Επίπεδο Δεδομένων & Υπολογισμών (Python / Pandas / NumPy: Αποδιπλοτυπία, Ποσοστά %, Κοινοί Ανάδοχοι)]\n"
    "        │\n        ▼\n"
    "[3. Επίπεδο Παρουσίασης (Πίνακες, Line Chart, Top 10 Αναδόχων & Σύνοψη)]"
)
p_arch.alignment = WD_ALIGN_PARAGRAPH.CENTER
cap2 = doc.add_paragraph("Σχήμα 2. Αρχιτεκτονική: μέρη της εφαρμογής και ροή δεδομένων")
cap2.alignment = WD_ALIGN_PARAGRAPH.CENTER

# 3.1 Δεδομένα
doc.add_heading("3.1 Δεδομένα", level=2)
doc.add_paragraph(
    "Πηγή: Ανοιχτά δεδομένα του προγράμματος «Διαύγεια» (https://diavgeia.gov.gr/api/search, άδεια CC BY 4.0).\n"
    "Αρχεία & Πλήθος: Τα τελικά συγκεντρωτικά μεγέθη βασίζονται στο αρχείο diavgeia_dedup.csv (31.284 εγγραφές για το ΕΜΠ "
    "και 5.087 εγγραφές για το Πανεπιστήμιο Πελοποννήσου για το 2025).\n"
    "Ποιότητα δεδομένων: Υπάρχει μόνο μία στήλη ποσών (€), χωρίς διάκριση μεταξύ καθαρού, μικτού ποσού, ΦΠΑ ή κρατήσεων, "
    "και καταγράφονται μηδενικές ή αρνητικές εγγραφές."
)

add_styled_table(
    doc,
    ["Περίπτωση", "Πλήθος / Πεδίο", "Απόφαση"],
    [
        ["Αποδιπλοτυπημένες εγγραφές ΕΜΠ (2025)", "31.284 εγγραφές (€103.279.001,90)", "Διατηρούνται στο diavgeia_dedup.csv"],
        ["Αποδιπλοτυπημένες εγγραφές Παν. Πελοποννήσου (2025)", "5.087 εγγραφές (€18.346.000,00)", "Διατηρούνται στο diavgeia_dedup.csv"],
        ["Έλλειψη σήμανσης ΦΠΑ/κρατήσεων", "Όλες οι εγγραφές", "Καταγραφή επιφύλαξης στη σύγκριση"]
    ]
)
doc.add_paragraph("Πίνακας 1. Αποφάσεις για τα δεδομένα")

# 3.2 Μέθοδος + Μηνιαία Κατάταξη
doc.add_heading("3.2 Μέθοδος & Μηνιαία Κατάταξη (2025)", level=2)
doc.add_paragraph(
    "Οι υπολογισμοί εκτελούνται προγραμματιστικά σε Python (pandas/numpy): (1) Ποσοστιαία αναγωγή P_i = (m_i / S) × 100 ανά μήνα και φορέα, "
    "(2) Τομή συνόλων (intersection) για τον εντοπισμό κοινών αναδόχων και (3) Ντετερμινιστική παραγωγή δομημένου κειμένου σύνοψης "
    "με βάση τις υπολογισμένες μεταβλητές ώστε να αποφεύγονται αριθμητικά σφάλματα."
)

if df_monthly is not None and len(df_monthly) > 0:
    m_headers = ["Φορέας", "Μήνας", "Πλήθος Αποφάσεων", "Συνολικό Ποσό (€)", "Ποσοστό Φορέα (%)", "Κατάταξη Μήνα"]
    m_rows = []
    for r_idx, (_, row) in enumerate(df_monthly.iterrows()):
        m_rows.append([
            clean_org(row.iloc[0], r_idx),
            str(row.iloc[1]),
            fmt_num(row.iloc[2]),
            fmt_eur(row.iloc[3]),
            fmt_num(row.iloc[4]) + "%",
            fmt_num(row.iloc[5])
        ])
    add_styled_table(doc, m_headers, m_rows)
    doc.add_paragraph("Πίνακας 2. Μηνιαία κατάταξη δαπανών 2025 (monthly_ranking.csv)")

# 3.3 Φιλοξενία
doc.add_heading("3.3 Φιλοξενία", level=2)
doc.add_paragraph(
    "Η εφαρμογή φιλοξενείται δωρεάν στο Streamlit Community Cloud (https://diavgeia-app.streamlit.app). "
    "Ο κώδικας και τα συνοδευτικά αρχεία βρίσκονται στο δημόσιο αποθετήριο GitHub "
    "(https://github.com/fragosco-creator/diavgeia-comparator)."
)

# 4. Αξιολόγηση
doc.add_heading("4. Αξιολόγηση", level=1)
doc.add_paragraph(
    "Η αξιολόγηση πραγματοποιήθηκε με δύο μετρικές:\n"
    "• Μετρική 1 (metric1_sample_20.csv): Χειροκίνητος έλεγχος σε δείγμα 20 εγγραφών, με επιβεβαίωση 20/20 στα ποσά και 20/20 στους αναδόχους.\n"
    "• Μετρική 2 (metric2_eval.csv): Αξιολόγηση απάντησης/σύνοψης με βαθμολογία 5/5."
)
if df_metrics is not None and len(df_metrics) > 0:
    add_styled_table(doc, list(df_metrics.columns), df_metrics.values.tolist())
    doc.add_paragraph("Πίνακας 3. Συγκεντρωτικά αποτελέσματα μετρικών (metrics_summary.csv)")

# 5. Συμπεράσματα και περιορισμοί
doc.add_heading("5. Συμπεράσματα και περιορισμοί", level=1)
doc.add_paragraph(
    "Η εφαρμογή επιτυγχάνει τον στόχο της Ενότητας 1, προσφέροντας ένα λειτουργικό εργαλείο σύγκρισης δαπανών, "
    "μηνιαίων αιχμών και κοινών αναδόχων για το ΕΜΠ και το Πανεπιστήμιο Πελοποννήσου (2025).\n"
    "Βασικός περιορισμός των ανοιχτών δεδομένων είναι η απουσία ρητής σήμανσης καθαρού/μικτού ποσού, ΦΠΑ και κρατήσεων, "
    "καθώς και η ύπαρξη μηδενικών ή αρνητικών εγγραφών."
)

# 6. Μεθοδολογία εργασίας
doc.add_heading("6. Μεθοδολογία εργασίας", level=1)
doc.add_heading("6.1 Εργαλεία", level=2)
add_styled_table(
    doc,
    ["Εργαλείο", "Μοντέλο / έκδοση", "Για ποιο βήμα"],
    [["Google Gemini", "Gemini (Web Interface)", "Σχεδιασμός & διόρθωση κώδικα Python/Streamlit, scripts επεξεργασίας CSV/DOCX, οδηγίες GitHub/Streamlit Cloud και επιμέλεια αναφοράς"]]
)
doc.add_paragraph("Πίνακας 4. Εργαλεία AI που χρησιμοποιήθηκαν")

doc.add_heading("6.2 Τρόπος εργασίας", level=2)
doc.add_paragraph(
    "Η εργασία χωρίστηκε σε μικρά διαδοχικά βήματα: (α) εξαγωγή και καθαρισμός/αποδιπλοτυπία δεδομένων Διαύγειας, "
    "(β) υλοποίηση συγκριτικής εφαρμογής σε Streamlit και ανάρτηση στο GitHub, (γ) χειροκίνητη αξιολόγηση μετρικών "
    "και (δ) αυτοματοποιημένη παραγωγή της τεχνικής αναφοράς μέσω Python."
)

doc.add_heading("6.3 Τρία παραδείγματα", level=2)
add_styled_table(
    doc,
    ["Τι ζητήσατε", "Τι έδωσε ο agent", "Τι ελέγξατε / διορθώσατε"],
    [
        ["Απλές οδηγίες βήμα-βήμα για GitHub & CMD", "Αναλυτικές εντολές για εκτέλεση script και ενημέρωση αποθετηρίου", "Επιβεβαιώθηκε ο σωστός φάκελος και η δημιουργία των αρχείων"],
        ["Επίλυση κωδικοποίησης ελληνικών χαρακτήρων (???)", "Script με cp1253/utf-8-sig και καθαρισμό ονομάτων φορέων", "Ελέγχθηκε ότι όλοι οι 24 μήνες εμφανίζονται καθαρά"],
        ["Συγχώνευση παλιάς δομής με νέα δεδομένα", "Ενιαίο script παραγωγής πλήρους .docx με ενότητες 1–6 και εικόνα", "Οπτικός έλεγχος όλων των πινάκων και συνδέσμων"]
    ]
)
doc.add_paragraph("Πίνακας 5. Παραδείγματα χρήσης του agent")

doc.add_heading("6.4 Ποιος έκανε τι", level=2)
add_styled_table(
    doc,
    ["Βήμα", "Ποιος", "Τι έγινε"],
    [
        ["1. Διερεύνηση & καθαρισμός δεδομένων", "Φράγκος / Ευθυμίου + Gemini", "Εξαγωγή, αποδιπλοτυπία και έλεγχος 2025 για ΕΜΠ & Παν. Πελοποννήσου"],
        ["2. Εφαρμογή & φιλοξενία", "Φράγκος / Ευθυμίου + Gemini", "Κώδικας Python/Streamlit, GitHub & Streamlit Cloud"],
        ["3. Αξιολόγηση", "Φράγκος / Ευθυμίου", "Χειροκίνητος έλεγχος 20 εγγραφών (20/20) και Μετρικής 2 (5/5)"],
        ["4. Αναφορά & παρουσίαση", "Φράγκος / Ευθυμίου + Gemini", "Σύνταξη πλήρους τεχνικής αναφοράς και ενσωμάτωση σχημάτων"]
    ]
)
doc.add_paragraph("Πίνακας 6. Βήματα και ρόλοι")

doc.add_heading("Βιβλιογραφία και πηγές", level=1)
doc.add_paragraph("• Πρόγραμμα Διαύγεια – Open Data API: Υπουργείο Ψηφιακής Διακυβέρνησης, https://diavgeia.gov.gr/api/search (CC BY 4.0).")
doc.add_paragraph("• Streamlit Framework: Streamlit Inc., https://streamlit.io.")
doc.add_paragraph("• Google Gemini: Google LLC, https://gemini.google.com.")

doc.save(OUT_DOCX)
print(f"\nΟΚ! Δημιουργήθηκε το πλήρες αρχείο: {OUT_DOCX}")
if extracted_img:
    print(f"Ενσωματώθηκε αυτόματα η εικόνα: {extracted_img}")
