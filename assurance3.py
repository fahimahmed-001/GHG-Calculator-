"""Assurance pack: one workbook an assurance provider can follow from every total back to the factor, the source link and the input.
Numbers are written as values. A reconciliation sheet shows that the lines add up to the totals the app reports."""
from __future__ import annotations

import io
from datetime import datetime, timezone

import consist3
import features as F
import scope3 as S3

HEAD_FILL = "1F9D55"


def _sheet(wb, title, header, rows, widths=None):
    from openpyxl.styles import Alignment, Font, PatternFill
    ws = wb.create_sheet(title)
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = Font(name="Arial", bold=True, color="FFFFFF"), PatternFill("solid", fgColor=HEAD_FILL)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for r in rows:
        ws.append(list(r))
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.font = Font(name="Arial", size=10)
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for i, w in enumerate(widths or [], 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = w
    ws.freeze_panes = "A2"
    return ws


def build(inv, inputs: dict, meta: dict, s3inv, s3_inputs: dict, screening: dict, fw_ids: list, base_year: str, years_table=None, gwp_version: str = "AR6") -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font
    s3 = S3.load_s3()
    S = inv.summary
    wb = Workbook()
    ws = wb.active
    ws.title = "Read me"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    text = ["Assurance pack: greenhouse gas inventory", "",
            f"Created: {now}", f"Organisation: {meta.get('org') or '(not entered)'}", f"Reporting year: {meta.get('year') or '(not entered)'}",
            f"Country setting: {inputs.get('country') or '(not entered)'}", f"GWP set: {gwp_version} (100-year)", f"Base year: {base_year or '(not set)'}", "",
            "What this is: every number in the inventory with its factor, source table and web link, so a reviewer can trace it.",
            "What this is not: it is NOT assurance or verification. It is the evidence file you give to an assurance provider.",
            "Scopes are reported separately. Scope 3 is never added to Scope 1 or 2. Scope 2 is shown both ways (location and market).",
            "Sheets: Summary, Reconciliation, Scope 1-2 lines, Scope 3 lines, Screening, Factor register, Checks, Inputs, Data fingerprint, Years."]
    for t in text:
        ws.append([t])
    ws["A1"].font = Font(name="Arial", bold=True, size=14)
    ws.column_dimensions["A"].width = 130

    t3 = s3inv.summary["total_t"] if s3inv is not None else 0.0
    _sheet(wb, "Summary", ["Item", "tonnes CO2e", "Note"], [
        ["Scope 1 (gross)", S["scope1_t"], "Excludes biogenic CO2 and ozone-depleting substances"],
        ["Scope 2, location-based", S["scope2_location_t"], "Average grid factor"],
        ["Scope 2, market-based", S["scope2_market_t"], "Contracts, certificates, residual mix"],
        ["Scope 3", t3, "Reported separately; not added to Scope 1 or 2"],
        ["Biogenic CO2, Scope 1 and 2 (separate)", S["biogenic_co2_t"], "Not in any scope total"],
        ["Biogenic CO2, Scope 3 (separate)", s3inv.summary.get("biogenic_co2_t", 0.0) if s3inv is not None else 0.0, "Not in any scope total"],
        ["Ozone-depleting substances (separate)", S["ods_separate_t"], "Montreal Protocol gases"]], [44, 18, 70])

    # reconciliation: sum the lines again and compare with the reported totals
    sum1 = sum(l.co2e_t for l in inv.lines if l.basis == "scope1")
    sum2l = sum(l.co2e_t for l in inv.lines if l.basis == "scope2_location")
    sum2m = sum(l.co2e_t for l in inv.lines if l.basis == "scope2_market")
    sum3 = sum(l.co2e_t for l in (s3inv.lines if s3inv is not None else []))
    rec = [["Scope 1", S["scope1_t"], sum1], ["Scope 2, location-based", S["scope2_location_t"], sum2l], ["Scope 2, market-based", S["scope2_market_t"], sum2m], ["Scope 3", t3, sum3]]
    _sheet(wb, "Reconciliation", ["Total", "Reported by the app (t)", "Sum of the lines in this file (t)", "Difference (t)", "Result"],
           [[n, a, b, a - b, "Agrees" if abs(a - b) < 1e-6 else "CHECK"] for n, a, b in rec], [30, 24, 30, 18, 12])

    _sheet(wb, "Scope 1-2 lines", ["Basis", "Type", "Activity", "Label", "Amount", "Unit", "kg CO2", "kg CH4", "kg N2O", "kg F-gas CO2e", "kg other CO2e", "kg biogenic CO2", "kg CO2e", "Factor", "Source", "Source link", "Warnings"],
           [[l.basis, l.line_type, l.activity, l.label, l.amount, l.unit, l.co2_kg, l.ch4_kg, l.n2o_kg, l.fgas_co2e_kg, l.other_co2e_kg, l.biogenic_co2_kg, l.co2e_kg, l.factor_note, l.source, l.source_url, "; ".join(l.warnings)]
            for l in inv.lines], [14, 18, 30, 20, 12, 10, 10, 10, 10, 12, 12, 12, 12, 40, 40, 40, 40])
    lines3 = s3inv.lines if s3inv is not None else []
    _sheet(wb, "Scope 3 lines", ["Cat", "Category", "Method", "Label", "Activity", "Amount", "Unit", "kg CO2e", "Biogenic kg CO2", "Data quality (1 best)", "Factor id", "Factor", "Factor basis", "Region", "Source", "Source link", "Warnings"],
           [[l.category, l.category_name, l.method, l.label, l.activity, l.amount, l.unit, l.co2e_kg, l.biogenic_co2_kg, l.dq, l.factor_id, l.factor_note, l.factor_basis, l.region, l.source, l.source_url, "; ".join(l.warnings)]
            for l in lines3], [6, 28, 16, 20, 30, 12, 12, 12, 12, 10, 18, 40, 22, 8, 40, 40, 40])

    cov = s3inv.summary["coverage"] if s3inv is not None else {}
    _sheet(wb, "Screening", ["Cat", "Category", "Status", "Lines", "tonnes CO2e", "Reason if excluded"],
           [[c, s3.categories[c]["name"], cov.get(c, {}).get("status", "not screened"), cov.get(c, {}).get("lines", 0), cov.get(c, {}).get("t", 0.0),
             cov.get(c, {}).get("reason", "") if cov.get(c, {}).get("status") == "excluded" else ""] for c in s3.categories], [6, 40, 22, 8, 14, 60])

    used = {}
    for l in lines3:
        if l.factor_id:
            used.setdefault(l.factor_id, l)
    reg = []
    for fid, l in used.items():
        f = s3.factors.get(fid)
        reg.append([fid, l.category, l.activity, l.factor_note, l.source, f["source_table"] if f else "", l.source_url or (f["source_url"] if f else ""), l.region or "", l.factor_basis])
    for l in inv.lines:
        reg.append(["(Scope 1-2)", "", l.activity, l.factor_note, l.source, "", l.source_url, "", ""])
    _sheet(wb, "Factor register", ["Factor id", "Cat", "Name", "Factor", "Source", "Table", "Source link", "Region", "Basis"], reg, [18, 6, 40, 40, 40, 20, 40, 8, 24])

    checks = []
    n_stand = sum(1 for l in lines3 if "stand-in" in (l.factor_basis or ""))
    if n_stand:
        checks.append(["Stand-in factors", f"{n_stand} Scope 3 line(s) use an international-norm factor where no factor for the chosen country is loaded."])
    for p in S3.check_screening(screening or {}):
        checks.append(["Exclusion", p])
    weak = [l for l in lines3 if l.dq >= 4]
    if weak:
        checks.append(["Weak data", f"{len(weak)} line(s) score 4 or 5 on the data-quality scale."])
    td = sum(float(r.get("kwh") or 0) for r in (s3_inputs or {}).get("tdloss", []))
    for x in consist3.check(inv.lines, lines3, screening, td):
        checks.append(["Scope 1-2 vs Category 3", x["text"]])
    for l in inv.lines:
        for w in l.warnings:
            checks.append(["Scope 1-2 line warning", f"{l.activity}: {w}"])
    for sec, i, m in list(inv.errors) + (list(s3inv.errors) if s3inv is not None else []):
        checks.append(["Row not calculated", f"{sec} row {i}: {m}"])
    if s3inv is not None and fw_ids:
        for r in S3.framework_checklist(fw_ids, s3inv, screening, base_year, S["scope1_t"] + S["scope2_location_t"], s3):
            checks.append([f"Framework: {r['Framework']}", f"{r['Status']}: {r['Item']} ({r['Note']})"])
    if not checks:
        checks.append(["Checks", "Nothing flagged."])
    _sheet(wb, "Checks", ["Type", "Detail"], checks, [34, 130])

    import json
    audit = F.audit_log(inv, inputs, meta, s3inv, s3_inputs)
    _sheet(wb, "Inputs", ["Section", "Inputs as entered (JSON)"], [["Scope 1-2", json.dumps(inputs, default=str)], ["Scope 3", json.dumps(s3_inputs, default=str)]], [18, 140])
    fp = audit.get("data_files", {})
    _sheet(wb, "Data fingerprint", ["Data file", "SHA-256"], [[k, v] for k, v in (fp.items() if isinstance(fp, dict) else [])], [40, 80])
    yt = years_table
    rows = [] if yt is None or len(yt) == 0 else [[int(r["Year"]), float(r["Scope 3 (t)"]), str(r.get("Categories included") or "")] for r in yt.to_dict("records")]
    _sheet(wb, "Years", ["Year", "Scope 3 (t CO2e)", "Categories included"], rows, [10, 18, 40])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
