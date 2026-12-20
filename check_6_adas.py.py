import csv
import json
import urllib.error
import urllib.parse
import urllib.request

ADAS = [
    ("uop", "9Π23469Β7Δ-ΨΝ0"),
    ("uop", "Λ42Ψ469Β7Δ-ΤΧΕ"),
    ("uop", "Ε4ΑΙ469Β7Δ-ΣΦ3"),
    ("ntua", "ΨΠΨΛ46ΨΖΣ4-8ΙΩ"),
    ("ntua", "6ΧΓΞ46ΨΖΣ4-995"),
    ("ntua", "68ΓΨ46ΨΖΣ4-ΦΥΠ"),
]

ENDPOINTS = [
    "https://diavgeia.gov.gr/luminapi/api/decisions/{ada}",
    "https://opendata.diavgeia.gov.gr/api/decisions/{ada}",
]


def fetch_decision(ada: str):
    quoted = urllib.parse.quote(ada, safe="")
    headers = {"Accept": "application/json", "User-Agent": "Mozilla/5.0"}
    last_err = ""
    for tpl in ENDPOINTS:
        url = tpl.format(ada=quoted)
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                return url, json.loads(resp.read().decode("utf-8")), ""
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            last_err = f"{url} -> {exc}"
    return None, None, last_err


def main():
    with open("diavgeia_data.csv", encoding="utf-8-sig") as f:
        local_rows = {
            r["ada"]: r
            for r in csv.DictReader(f)
            if r.get("ada") in {a for _, a in ADAS}
        }

    out_rows = []
    for org, ada in ADAS:
        _, data, err = fetch_decision(ada)
        local = local_rows.get(ada, {})
        if not data:
            print(f"[{org}] {ada} -> ERROR: {err}")
            out_rows.append([org, ada, local.get("amount", ""), "", "", err])
            continue

        extra = data.get("extraData") or {}
        print(f"[{org}] {ada} | type={data.get('decisionTypeId')} | csv_amount={local.get('amount')}")
        print("  extraData:", json.dumps(extra, ensure_ascii=False))
        out_rows.append([
            org,
            ada,
            local.get("amount", ""),
            data.get("decisionTypeId", ""),
            data.get("issueDate", ""),
            json.dumps(extra, ensure_ascii=False),
        ])

    with open("check_6_adas_result.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["org", "ada", "csv_amount", "decision_type_id", "issue_date", "extra_data_json"])
        w.writerows(out_rows)
    print("Saved check_6_adas_result.csv")


if __name__ == "__main__":
    main()