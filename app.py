import calendar
import json
from pathlib import Path
import time
import numpy as np
import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="Σύγκριση Δαπανών Διαύγειας (Β.2.2)", layout="wide"
)

HEADERS = {"Accept": "application/json", "User-Agent": "Mozilla/5.0"}
DATA_FILE = Path("diavgeia_data.csv.zip")
SUMMARY_FILE = Path("llm_summary.txt")
TYPES_CACHE_FILE = Path("types_map.json")

DEFAULT_TYPE_LABELS = {
    "Β.2.2": "Β.2.2 - Έγκριση δαπάνης και διάθεση πίστωσης"
}

ORG_NAMES = {
    "uop": "Πανεπιστήμιο Πελοποννήσου (uop)",
    "ntua": "Εθνικό Μετσόβιο Πολυτεχνείο (ntua)",
}


def round_to_100(series: pd.Series) -> pd.Series:
  """Στρογγυλοποιεί ποσοστά σε 1 δεκαδικό έτσι ώστε το άθροισμα να είναι ακριβώς 100.0%."""
  total = series.sum()
  if total <= 0:
    return pd.Series([0.0] * len(series), index=series.index)
  exact = (series / total) * 100.0
  scaled = np.floor(exact * 10.0) / 10.0
  diff_tenths = int(round((100.0 - scaled.sum()) * 10.0))
  remainders = (exact * 10.0) - np.floor(exact * 10.0)
  if diff_tenths > 0:
    top_idx = remainders.sort_values(ascending=False).index[:diff_tenths]
    scaled.loc[top_idx] = scaled.loc[top_idx] + 0.1
  return scaled.round(1)


@st.cache_data(show_spinner=False)
def load_types_map() -> dict:
  mapping = dict(DEFAULT_TYPE_LABELS)
  if TYPES_CACHE_FILE.exists():
    try:
      cached = json.loads(TYPES_CACHE_FILE.read_text(encoding="utf-8"))
      if isinstance(cached, dict):
        mapping.update({str(k): str(v) for k, v in cached.items()})
    except Exception:
      pass
  try:
    r = requests.get(
        "https://diavgeia.gov.gr/opendata/types.json", headers=HEADERS, timeout=15
    )
    r.raise_for_status()
    data = r.json()
    items = data.get("types", data) if isinstance(data, dict) else data
    if isinstance(items, list):
      for item in items:
        tid = item.get("uid") or item.get("id")
        label = item.get("label") or item.get("name")
        if tid and label:
          mapping[str(tid)] = f"{tid} - {label}"
    elif isinstance(items, dict):
      for tid, val in items.items():
        if isinstance(val, dict):
          lbl = val.get("label") or val.get("name") or tid
        else:
          lbl = val
        mapping[str(tid)] = f"{tid} - {lbl}"
  except Exception:
    pass
  return mapping


def parse_amount(val):
  if val is None or (isinstance(val, float) and np.isnan(val)):
    return np.nan
  if isinstance(val, (int, float)):
    return float(val)
  if isinstance(val, dict):
    for k in ("amount", "value"):
      if k in val and val[k] is not None:
        return parse_amount(val[k])
  if isinstance(val, str):
    cleaned = val.replace("€", "").replace(" ", "").replace(",", ".").strip()
    if cleaned == "":
      return np.nan
    try:
      return float(cleaned)
    except ValueError:
      return np.nan
  return np.nan


@st.cache_data(show_spinner="Φόρτωση δεδομένων Διαύγειας...")
def load_dataset(orgs=("uop", "ntua"), year=2025, dec_type="Β.2.2") -> pd.DataFrame:
  if DATA_FILE.exists():
    df = pd.read_csv(DATA_FILE, dtype={"ada": str, "afm": str, "org": str})
    df["afm"] = df["afm"].fillna("").astype(str).str.strip()
    df["sponsor_name"] = (
        df["sponsor_name"].fillna("Άγνωστος ανάδοχος").astype(str).str.strip()
    )
    df["decision_type"] = (
        df["decision_type"].fillna(dec_type).astype(str).str.strip()
    )
    df["amount"] = df["amount"].apply(parse_amount)
    df["issue_date"] = pd.to_datetime(df["issue_date"], errors="coerce")
    df["month"] = df["issue_date"].dt.month
    return df

  rows = []
  for org in orgs:
    for month in range(1, 13):
      last_day = calendar.monthrange(year, month)[1]
      page = 0
      month_adas = set()
      total_expected = 0
      while True:
        params = {
            "org": org,
            "type": dec_type,
            "from_issue_date": f"{year}-{month:02d}-01",
            "to_issue_date": f"{year}-{month:02d}-{last_day:02d}",
            "size": 500,
            "page": page,
        }
        r = requests.get(
            "https://diavgeia.gov.gr/opendata/search.json",
            params=params,
            headers=HEADERS,
            timeout=30,
        )
        r.raise_for_status()
        payload = r.json()
        total_expected = int(payload.get("info", {}).get("total", 0))
        decisions = payload.get("decisions", [])
        if not decisions:
          break
        new_count = 0
        for d in decisions:
          ada = str(d.get("ada") or "").strip()
          if not ada or ada in month_adas:
            continue
          month_adas.add(ada)
          new_count += 1
          issue_ts = d.get("issueDate")
          issue_date = (
              time.strftime("%Y-%m-%d", time.gmtime(issue_ts / 1000.0))
              if isinstance(issue_ts, (int, float))
              else str(issue_ts or "")[:10]
          )
          extra = d.get("extraFieldValues") or {}
          sponsors = extra.get("sponsor", [])
          if isinstance(sponsors, dict):
            sponsors = [sponsors]
          if not sponsors:
            rows.append({
                "org": org,
                "ada": ada,
                "issue_date": issue_date,
                "decision_type": str(d.get("decisionTypeId") or dec_type),
                "afm": "",
                "sponsor_name": "Χωρίς καταχωρημένο ανάδοχο",
                "amount": np.nan,
            })
          else:
            for sp in sponsors:
              s_info = (
                  sp.get("sponsorAFMName")
                  if isinstance(sp.get("sponsorAFMName"), dict)
                  else {}
              )
              exp = (
                  sp.get("expenseAmount")
                  if isinstance(sp.get("expenseAmount"), dict)
                  else {}
              )
              rows.append({
                  "org": org,
                  "ada": ada,
                  "issue_date": issue_date,
                  "decision_type": str(d.get("decisionTypeId") or dec_type),
                  "afm": str(s_info.get("afm") or "").strip(),
                  "sponsor_name": str(s_info.get("name") or "Άγνωστος ανάδοχος").strip(),
                  "amount": parse_amount(exp.get("amount")),
              })
        page += 1
        if len(month_adas) >= total_expected or new_count == 0:
          break
  df = pd.DataFrame(rows)
  df["amount"] = df["amount"].apply(parse_amount)
  df["issue_date"] = pd.to_datetime(df["issue_date"], errors="coerce")
  df["month"] = df["issue_date"].dt.month
  return df


def canonical_name_by_afm(df_org: pd.DataFrame) -> dict:
  """Επιστρέφει την πιο συχνή επωνυμία ανά ΑΦΜ."""
  valid = df_org[df_org["afm"] != ""]
  if valid.empty:
    return {}
  counts = (
      valid.groupby(["afm", "sponsor_name"])
      .size()
      .reset_index(name="n")
      .sort_values(["afm", "n"], ascending=[True, False])
  )
  return counts.drop_duplicates("afm").set_index("afm")["sponsor_name"].to_dict()


types_map = load_types_map()
df = load_dataset()

st.title("Συγκριτική Ανάλυση Πραγματικών Δαπανών Διαύγειας (2025)")
st.caption("Πηγή δεδομένων: API Διαύγειας (τύπος Β.2.2) — Ομαδοποίηση αναδόχων βάσει ΑΦΜ.")

orgs_available = sorted(df["org"].dropna().unique().tolist())
if len(orgs_available) < 2:
  st.error("Δεν βρέθηκαν επαρκή δεδομένα φορέων στο σύνολο δεδομένων.")
  st.stop()

col_f1, col_f2 = st.columns(2)
with col_f1:
  org_a = st.selectbox(
      "Πρώτος Φορέας",
      options=orgs_available,
      index=0,
      format_func=lambda x: ORG_NAMES.get(x, x),
  )
with col_f2:
  default_b_idx = 1 if len(orgs_available) > 1 else 0
  org_b = st.selectbox(
      "Δεύτερος Φορέας",
      options=orgs_available,
      index=default_b_idx,
      format_func=lambda x: ORG_NAMES.get(x, x),
  )

df_a = df[df["org"] == org_a].copy()
df_b = df[df["org"] == org_b].copy()

# 1. Συνολικά μεγέθη & Μηνιαία σύγκριση
sum_a = df_a["amount"].sum(skipna=True)
sum_b = df_b["amount"].sum(skipna=True)
adas_a = df_a["ada"].nunique()
adas_b = df_b["ada"].nunique()

k1, k2, k3, k4 = st.columns(4)
k1.metric(f"Σύνολο Δαπανών ({org_a})", f"{sum_a:,.2f} €")
k2.metric(f"Σύνολο Δαπανών ({org_b})", f"{sum_b:,.2f} €")
k3.metric(f"Μοναδικές Αποφάσεις ({org_a})", f"{adas_a:,}")
k4.metric(f"Μοναδικές Αποφάσεις ({org_b})", f"{adas_b:,}")

st.subheader("1. Μηνιαία Σύγκριση Πληρωμών (€)")
months = list(range(1, 13))
month_labels = [calendar.month_abbr[m] for m in months]
m_a = df_a.groupby("month")["amount"].sum().reindex(months, fill_value=0.0)
m_b = df_b.groupby("month")["amount"].sum().reindex(months, fill_value=0.0)
df_monthly = pd.DataFrame({
    "Μήνας": month_labels,
    f"{org_a} (€)": m_a.values.round(2),
    f"{org_b} (€)": m_b.values.round(2),
    "Διαφορά (€)": (m_a.values - m_b.values).round(2),
})
st.bar_chart(df_monthly.set_index("Μήνας")[[f"{org_a} (€)", f"{org_b} (€)"]])
st.dataframe(df_monthly, use_container_width=True, hide_index=True)

# 2. Top 10 Ανάδοχοι ανά φορέα (βάσει ΑΦΜ) & Κοινοί Ανάδοχοι (βάσει ΑΦΜ)
st.subheader("2. Top 10 Ανάδοχοι ανά Φορέα & Κοινοί Ανάδοχοι (βάσει ΑΦΜ)")
names_a = canonical_name_by_afm(df_a)
names_b = canonical_name_by_afm(df_b)
all_names = {**names_b, **names_a}

top_a = (
    df_a[df_a["afm"] != ""]
    .groupby("afm", as_index=False)["amount"]
    .sum()
    .sort_values("amount", ascending=False)
    .head(10)
)
top_a["Ανάδοχος"] = top_a["afm"].map(lambda x: all_names.get(x, x))
top_a = top_a[["afm", "Ανάδοχος", "amount"]].rename(
    columns={"afm": "ΑΦΜ", "amount": f"Σύνολο {org_a} (€)"}
)

top_b = (
    df_b[df_b["afm"] != ""]
    .groupby("afm", as_index=False)["amount"]
    .sum()
    .sort_values("amount", ascending=False)
    .head(10)
)
top_b["Ανάδοχος"] = top_b["afm"].map(lambda x: all_names.get(x, x))
top_b = top_b[["afm", "Ανάδοχος", "amount"]].rename(
    columns={"afm": "ΑΦΜ", "amount": f"Σύνολο {org_b} (€)"}
)

c_top1, c_top2 = st.columns(2)
with c_top1:
  st.markdown(f"**Top 10 Ανάδοχοι — {org_a}**")
  st.dataframe(top_a, use_container_width=True, hide_index=True)
with c_top2:
  st.markdown(f"**Top 10 Ανάδοχοι — {org_b}**")
  st.dataframe(top_b, use_container_width=True, hide_index=True)

afms_a = set(df_a.loc[df_a["afm"] != "", "afm"].unique())
afms_b = set(df_b.loc[df_b["afm"] != "", "afm"].unique())
common_afms = sorted(list(afms_a.intersection(afms_b)))

st.markdown(f"**Κοινοί Ανάδοχοι (βάσει ΑΦΜ): {len(common_afms)}**")
if common_afms:
  grp_a = df_a[df_a["afm"].isin(common_afms)].groupby("afm")["amount"].sum()
  grp_b = df_b[df_b["afm"].isin(common_afms)].groupby("afm")["amount"].sum()
  common_rows = []
  for afm in common_afms:
    val_a = float(grp_a.get(afm, 0.0) or 0.0)
    val_b = float(grp_b.get(afm, 0.0) or 0.0)
    common_rows.append({
        "ΑΦΜ": afm,
        "Ανάδοχος": all_names.get(afm, afm),
        f"{org_a} (€)": round(val_a, 2),
        f"{org_b} (€)": round(val_b, 2),
        "Σύνολο (€)": round(val_a + val_b, 2),
    })
  df_common = pd.DataFrame(common_rows).sort_values("Σύνολο (€)", ascending=False)
  st.dataframe(df_common, use_container_width=True, hide_index=True)
else:
  st.info("Δεν εντοπίστηκαν κοινοί ανάδοχοι με το ίδιο ΑΦΜ.")

# 3. Κατανομή Τύπων Αποφάσεων (άθροισμα ποσοστών = 100.0% ανά φορέα)
st.subheader("3. Κατανομή Τύπων Αποφάσεων (Ποσοστά ανά Φορέα — Άθροισμα 100%)")

def build_type_table(df_org: pd.DataFrame, org_code: str) -> pd.DataFrame:
  counts = df_org.groupby("decision_type")["ada"].nunique()
  if counts.empty:
    return pd.DataFrame(columns=["Τύπος Απόφασης", "Πλήθος", "Ποσοστό (%)"])
  pcts = round_to_100(counts)
  out = pd.DataFrame({
      "Τύπος Απόφασης": [
          types_map.get(k, f"{k} - Επίσημος τύπος Διαύγειας") for k in counts.index
      ],
      "Πλήθος": counts.values,
      "Ποσοστό (%)": pcts.values,
  }).sort_values("Πλήθος", ascending=False)
  total_row = pd.DataFrame({
      "Τύπος Απόφασης": ["ΣΥΝΟΛΟ"],
      "Πλήθος": [int(counts.sum())],
      "Ποσοστό (%)": [round(float(pcts.sum()), 1)],
  })
  return pd.concat([out, total_row], ignore_index=True)

ct1, ct2 = st.columns(2)
with ct1:
  st.markdown(f"**{org_a}**")
  st.dataframe(build_type_table(df_a, org_a), use_container_width=True, hide_index=True)
with ct2:
  st.markdown(f"**{org_b}**")
  st.dataframe(build_type_table(df_b, org_b), use_container_width=True, hide_index=True)

# 4. Σύνοψη Διαφορών από Αρχείο LLM
st.subheader("4. Σύνοψη Διαφορών (Αποθηκευμένη Σύνοψη LLM)")
if SUMMARY_FILE.exists():
  summary_text = SUMMARY_FILE.read_text(encoding="utf-8").strip()
  st.markdown(summary_text)
else:
  st.warning(
      "Δεν βρέθηκε το αρχείο `llm_summary.txt` στο αποθετήριο. Ανεβάστε το"
      " `llm_summary.txt` ώστε να εμφανίζεται η προ-υπολογισμένη σύνοψη LLM."
  )
# 5. Σύνοψη Διαφορών με Template (από τους υπολογισμένους αριθμούς)
st.subheader("5. Σύνοψη Διαφορών (Template)")
leader_org = org_a if sum_a >= sum_b else org_b
diff_amount = abs(sum_a - sum_b)
template_sentences = [
    f"Το έτος 2025, ο φορέας {org_a} κατέγραψε συνολικές δαπάνες {sum_a:,.2f} € σε {adas_a:,} αποφάσεις Β.2.2, ενώ ο φορέας {org_b} κατέγραψε {sum_b:,.2f} € σε {adas_b:,} αποφάσεις.",
    f"Ο φορέας {leader_org} παρουσιάζει υψηλότερη συνολική δαπάνη κατά {diff_amount:,.2f} € σε σύγκριση με τον δεύτερο φορέα.",
    f"Με βάση την αντιστοίχιση ΑΦΜ, εντοπίστηκαν συνολικά {len(common_afms)} κοινοί ανάδοχοι που πληρώθηκαν και από τους δύο φορείς.",
    f"Για κάθε φορέα ξεχωριστά, τα ποσοστά κατανομής ανά τύπο απόφασης αθροίζουν ακριβώς σε 100,0%."
]
for sent in template_sentences:
  st.markdown(f"- {sent}")
