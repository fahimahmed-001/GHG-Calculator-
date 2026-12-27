"""Country factor file loader: check an official factor table and turn it into rows in the app's own factor format.
Nothing is guessed. A row needs a name, unit, a number, a source, a table and a URL, or it is rejected."""
from __future__ import annotations

import io
import re

import pandas as pd

import calc

FIELDS = ["country", "category", "group", "name", "unit", "per", "co2e_kg", "co2_kg", "ch4_g", "n2o_g", "basis", "source", "source_table", "source_url", "notes"]
REQUIRED = ["country", "category", "name", "unit", "source", "source_table", "source_url"]
CAT_OK = {str(i) for i in range(1, 16)}


def make_template() -> bytes:
    import csv
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(FIELDS)
    w.writerow(["AU", 3, "Fuel upstream (EXAMPLE, delete this row)", "Diesel oil", "litre", "", 0.0, "", "", "", "Example only: replace with the official number",
                "Name of the official publication, year", "Table or sheet name", "https://example.org/the-real-link", ""])
    return buf.getvalue().encode("utf-8")


def check_file(data: bytes, filename: str, existing_ids: set | None = None) -> dict:
    """Return {'rows': [dict in factor-file format], 'report': [...], 'n_good','n_bad'}."""
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xlsm")):
        df = pd.read_excel(io.BytesIO(data), sheet_name=0, dtype=object)
    elif name.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(data), dtype=object)
    else:
        raise calc.InputError("Upload a .csv or .xlsx file.")
    df.columns = [re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_") for c in df.columns]
    miss = [c for c in REQUIRED if c not in df.columns]
    if miss or not ({"co2e_kg", "co2_kg"} & set(df.columns)):
        raise calc.InputError("Missing columns: " + ", ".join(miss + ([] if {"co2e_kg", "co2_kg"} & set(df.columns) else ["co2e_kg (or co2_kg with ch4_g and n2o_g)"])))
    rows, report, seen = [], [], set()
    for i, rec in enumerate(df.to_dict("records"), start=2):
        r = {k: (None if (v is None or (isinstance(v, float) and v != v) or (isinstance(v, str) and not v.strip())) else v) for k, v in rec.items()}
        if all(r.get(k) is None for k in REQUIRED):
            continue
        try:
            for k in REQUIRED:
                if r.get(k) is None:
                    raise calc.InputError(f"{k} is empty.")
            if str(r["name"]).upper().find("EXAMPLE") >= 0 or "example.org" in str(r["source_url"]):
                raise calc.InputError("This looks like the template example row. Replace it with a real factor.")
            if not str(r["source_url"]).startswith(("http://", "https://")):
                raise calc.InputError("source_url must be a web link.")
            cat = str(int(float(str(r["category"]))))
            if cat not in CAT_OK:
                raise calc.InputError("category must be 1 to 15.")
            country = str(r["country"]).strip().upper()
            if not re.fullmatch(r"[A-Z]{2}", country):
                raise calc.InputError("country must be a two-letter code such as AU or CA.")

            def num(k):
                v = r.get(k)
                return None if v is None else float(str(v).replace(",", ""))
            e, c, m, n = num("co2e_kg"), num("co2_kg"), num("ch4_g"), num("n2o_g")
            if e is None and c is None:
                raise calc.InputError("Give co2e_kg, or co2_kg (with ch4_g and n2o_g if the source splits gases).")
            if any(v is not None and v < 0 for v in (e, c, m, n)):
                raise calc.InputError("Factors cannot be negative.")
            key = (country, cat, str(r["name"]).strip().lower(), str(r["unit"]).strip().lower())
            if key in seen:
                raise calc.InputError("Duplicate of an earlier row in this file.")
            seen.add(key)
            idx = len(rows) + 1
            fid = f"USR-{country}-{cat}-{idx:03d}"
            out = {"factor_id": fid, "category": cat, "group": r.get("group") or f"{country} factors", "name": str(r["name"]).strip(), "unit": str(r["unit"]).strip(),
                   "unit2": "", "per": r.get("per") or "", "co2_kg": "" if c is None else c, "ch4_g": "" if m is None else m, "n2o_g": "" if n is None else n,
                   "co2e_kg": "" if e is None else e, "basis": r.get("basis") or "", "region": country,
                   "gwp_note": "Gas split; GWP applied by the app" if e is None else "Published as CO2e", "source": r["source"], "source_table": r["source_table"],
                   "source_url": r["source_url"], "notes": r.get("notes") or ""}
            rows.append(out)
            report.append({"Row": i, "Factor": out["name"], "Country": country, "Category": cat, "Status": "OK", "Message": ""})
        except (calc.InputError, ValueError, TypeError) as ex:
            report.append({"Row": i, "Factor": str(r.get("name") or ""), "Country": str(r.get("country") or ""), "Category": str(r.get("category") or ""), "Status": "Rejected", "Message": str(ex)})
    return {"rows": rows, "report": report, "n_good": len(rows), "n_bad": sum(1 for x in report if x["Status"] == "Rejected")}


def loaded_table(factors: dict) -> pd.DataFrame:
    """What is loaded: factors per region and category, with the sources."""
    recs = []
    for f in factors.values():
        recs.append({"Region": f.get("region") or "n/a", "Category": f.get("category"), "source": f.get("source") or ""})
    df = pd.DataFrame(recs)
    if df.empty:
        return df
    g = df.groupby(["Region", "Category"]).agg(Factors=("source", "size"), Sources=("source", lambda s: "; ".join(sorted(set(x[:70] for x in s))[:2]))).reset_index()
    g["Category"] = g["Category"].astype(int)
    return g.sort_values(["Region", "Category"]).reset_index(drop=True)


def to_csv(rows: list) -> bytes:
    cols = ["factor_id", "category", "group", "name", "unit", "unit2", "per", "co2_kg", "ch4_g", "n2o_g", "co2e_kg", "basis", "region", "gwp_note", "source", "source_table", "source_url", "notes"]
    return pd.DataFrame(rows, columns=cols).to_csv(index=False).encode("utf-8")
