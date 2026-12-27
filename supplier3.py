"""Scope 3 supplier data requests: build the questionnaire, read the replies, turn good replies into supplier-specific lines.
A reply without a number or without a source is rejected. Nothing is filled in for the supplier."""
from __future__ import annotations

import io
import re

import pandas as pd

import calc
import scope3 as S

REPLY_COLS = ["supplier", "category", "product", "our_quantity", "unit", "kg_co2e_per_unit", "boundary", "standard_used",
              "verified_by", "reporting_year", "source_document", "contact", "notes"]
BOUNDARIES = ["cradle-to-gate", "cradle-to-grave", "gate-to-gate", "other (explain in notes)"]
# App default data-quality score for a supplier reply (our simplified 1 to 5 scale, you can change it per line):
# independently verified = 1, a named footprint standard = 2, otherwise 3.
DQ_RULE = "Verified by a third party: 1. Names a footprint standard (for example ISO 14067 or the GHG Protocol Product Standard): 2. Otherwise: 3."


def request_rows_from_lines(lines: list, n: int = 10) -> list:
    """Suggest suppliers to ask: your biggest Category 1 and 2 spend-based lines (the roughest numbers, usually the largest)."""
    cand = [l for l in lines if l.category in (1, 2) and l.method == "spend-based"]
    out = []
    for l in sorted(cand, key=lambda x: -x.co2e_t)[:n]:
        out.append({"Supplier": l.label or l.activity, "Category": l.category, "Product or service": l.activity,
                    "Our yearly quantity": None, "Unit": "", "Status": "Not sent"})
    return out


def make_request_workbook(suppliers: list, org: str = "", year: str = "") -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook()
    ws = wb.active
    ws.title = "Read me"
    text = [f"Carbon footprint data request{(' from ' + org) if org else ''}", "",
            "Please fill the 'Replies' sheet: one row per product or service we buy from you.",
            "kg_co2e_per_unit is the greenhouse-gas footprint of one unit of the product, in kg CO2e per the unit shown.",
            "boundary says what the number covers (cradle-to-gate is the usual).",
            "Please name the standard used (for example ISO 14067 or the GHG Protocol Product Standard) and who verified it, if anyone.",
            "source_document: the report, EPD or calculation the number comes from. Without a source we cannot use the number.",
            "Do not guess. If you do not have a figure, leave kg_co2e_per_unit empty.", "",
            f"Reporting year: {year or '(add)'}."]
    for i, t in enumerate(text, 1):
        ws.cell(i, 1, t)
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 120
    w = wb.create_sheet("Replies")
    fill = PatternFill("solid", fgColor="1F9D55")
    for j, c in enumerate(REPLY_COLS, 1):
        cell = w.cell(1, j, c)
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), fill
        w.column_dimensions[cell.column_letter].width = max(16, len(c) + 4)
    r = 2
    for sp in suppliers:
        name = sp.get("Supplier")
        if not name:
            continue
        w.cell(r, 1, name)
        w.cell(r, 2, sp.get("Category") or 1)
        w.cell(r, 3, sp.get("Product or service") or "")
        if sp.get("Our yearly quantity"):
            w.cell(r, 4, sp["Our yearly quantity"])
        w.cell(r, 5, sp.get("Unit") or "")
        r += 1
    w.freeze_panes = "A2"
    g = wb.create_sheet("Boundary guide")
    g.append(["boundary", "meaning"])
    g.append(["cradle-to-gate", "From raw materials up to the factory gate (the usual choice for purchased goods)."])
    g.append(["cradle-to-grave", "Also includes use and disposal."])
    g.append(["gate-to-gate", "Only the supplier's own processes."])
    g.append(["other (explain in notes)", "Anything else. Please explain."])
    g.column_dimensions["A"].width = 26
    g.column_dimensions["B"].width = 90
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def request_email(org: str, supplier: str, year: str, contact: str = "") -> str:
    return (f"Subject: Request for product carbon footprint data ({year or 'current year'})\n\n"
            f"Dear {contact or supplier + ' team'},\n\n"
            f"{org or 'We'} measure the greenhouse-gas emissions of our value chain (GHG Protocol Scope 3). "
            f"We would like your product-level footprint for the items we buy from you.\n\n"
            "Please fill the attached sheet 'Replies': the footprint in kg CO2e per unit, what it covers, the standard used, "
            "who verified it (if anyone) and the source document. If you do not have a figure, please leave it empty rather than estimate.\n\n"
            "Thank you for your help.\n\nKind regards,\n" + (org or "[your name]") + "\n")


def parse_replies(data: bytes, filename: str, gwp: str = "AR6", data_dir=None) -> dict:
    """Return {'rows': [state rows for 'user'], 'report': [dicts], 'n_good', 'n_bad'}."""
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xlsm")):
        xl = pd.read_excel(io.BytesIO(data), sheet_name=None, dtype=object)
        key = next((k for k in xl if k.strip().lower() == "replies"), None)
        if key is None:
            raise calc.InputError("No sheet named 'Replies' was found.")
        df = xl[key]
    elif name.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(data), dtype=object)
    else:
        raise calc.InputError("Upload an .xlsx or .csv file.")
    df.columns = [re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_") for c in df.columns]
    s3 = S.load_s3(data_dir)
    rows, report = [], []
    for i, rec in enumerate(df.to_dict("records"), start=2):
        r = {k: (None if (v is None or (isinstance(v, float) and v != v) or (isinstance(v, str) and not v.strip())) else v) for k, v in rec.items()}
        if r.get("supplier") is None and r.get("kg_co2e_per_unit") is None:
            continue
        sup = str(r.get("supplier") or "").strip()
        try:
            if not sup:
                raise calc.InputError("supplier is empty.")
            if r.get("kg_co2e_per_unit") is None:
                raise calc.InputError("No footprint given (kg_co2e_per_unit is empty). Nothing is estimated for you.")
            factor = float(str(r["kg_co2e_per_unit"]).replace(",", ""))
            qty = r.get("our_quantity")
            if qty is None:
                raise calc.InputError("our_quantity is empty: fill in how much you buy per year (the request sheet had it).")
            qty = float(str(qty).replace(",", ""))
            src = (str(r.get("source_document") or "")).strip()
            if not src:
                raise calc.InputError("source_document is empty. A number without a source cannot be used.")
            cat = int(float(str(r.get("category") or 1)))
            if cat not in (1, 2, 4, 5, 9, 12):
                raise calc.InputError("category should be 1 or 2 for purchased goods, or 4, 5, 9, 12 for services.")
            boundary = str(r.get("boundary") or "not stated")
            std = str(r.get("standard_used") or "").strip()
            ver = str(r.get("verified_by") or "").strip()
            dq = 1 if ver else (2 if std else 3)
            note = f"Supplier {sup}: {src}; boundary {boundary}; standard {std or 'not stated'}; verified by {ver or 'no one stated'}; year {r.get('reporting_year') or 'not stated'}"
            row = {"category": cat, "label": sup, "activity": str(r.get("product") or sup), "amount": qty, "unit": str(r.get("unit") or "unit"),
                   "kg_co2e_per_unit": factor, "source_note": note, "method": "supplier-specific", "dq": dq}
            line = S.calc_user_line(s3, cat, qty, row["unit"], factor, note, sup, "supplier-specific", dq, row["activity"])
            rows.append(row)
            w = []
            if boundary.lower().startswith("gate-to-gate"):
                w.append("Gate-to-gate leaves out upstream emissions: the number may be low.")
            report.append({"Row": i, "Supplier": sup, "Status": "OK", "Message": " ".join(w), "t CO2e": round(line.co2e_t, 4), "Data quality": dq})
        except (calc.InputError, ValueError, TypeError) as e:
            report.append({"Row": i, "Supplier": sup, "Status": "Rejected", "Message": str(e), "t CO2e": None, "Data quality": None})
    return {"rows": rows, "report": report, "n_good": len(rows), "n_bad": sum(1 for x in report if x["Status"] == "Rejected")}


def supplier_coverage(lines: list) -> dict:
    """Share of Category 1 and 2 emissions that rests on supplier-specific data."""
    c12 = [l for l in lines if l.category in (1, 2)]
    tot = sum(l.co2e_t for l in c12)
    sup = sum(l.co2e_t for l in c12 if l.method == "supplier-specific")
    return {"total_t": tot, "supplier_t": sup, "share": (100 * sup / tot) if tot else 0.0}
