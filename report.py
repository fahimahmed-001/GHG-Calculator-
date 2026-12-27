"""Word report pack: results, factors, sources, assumptions and the standards table."""
from __future__ import annotations

import io
from datetime import date

from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

import calc
import features as F


SCOPE_HEX = {1: "166534", 2: "0f766e", 3: "65a30d"}


def _tint(cell, hex_fill):
    """Fill a table cell with the scope colour and make its text white."""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)
    for p in cell.paragraphs:
        for r in p.runs:
            r.font.color.rgb = RGBColor(255, 255, 255)


def _table(doc, header, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Light Grid Accent 1"
    for i, h in enumerate(header):
        t.rows[0].cells[i].text = h
        for p in t.rows[0].cells[i].paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(9)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
            for p in cells[i].paragraphs:
                for r in p.runs:
                    r.font.size = Pt(8.5)
    return t


def build_report(inv: calc.Inventory, inputs: dict, meta: dict, country_name: str, country: str,
                 extras: dict | None = None) -> bytes:
    extras = extras or {}
    d = calc.load_data()
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10)
    doc.add_heading("Scope 1 and Scope 2 greenhouse gas report", 0)
    doc.add_paragraph(f"{meta.get('org') or 'Organisation not named'} | Reporting year {meta.get('year', '')} | Base year {meta.get('base_year', '')} | "
                      f"Country: {country_name} | Prepared {date.today().isoformat()}")
    doc.add_paragraph(f"Organisational boundary: {meta.get('boundary') or 'not stated'}. GWP values: {inv.gwp_version} (100-year). "
                      "This report is calculated, not assured or verified.")

    s = inv.summary
    doc.add_heading("1. Results", 1)
    _rt = _table(doc, ["Item", "tonnes CO2e", "Note"], [
        ["Gross Scope 1", f"{s['scope1_t']:,.2f}", "Excludes biogenic CO2 and ozone-depleting substances"],
        ["Scope 2, location-based", f"{s['scope2_location_t']:,.2f}", "Average grid factor"],
        ["Scope 2, market-based", f"{s['scope2_market_t']:,.2f}", "Contracts, certificates, residual mix"],
        ["Biogenic CO2 (separate)", f"{s['biogenic_co2_t']:,.2f}", "Not in any scope total"],
        ["Ozone-depleting substances (separate)", f"{s['ods_separate_t']:,.2f}", "Montreal Protocol gases"],
    ])
    _tint(_rt.rows[1].cells[0], SCOPE_HEX[1])
    _tint(_rt.rows[2].cells[0], SCOPE_HEX[2])
    _tint(_rt.rows[3].cells[0], SCOPE_HEX[2])
    if extras.get("offsets_t") or extras.get("recs_mwh"):
        doc.add_paragraph(f"Reported separately and not netted off: carbon credits retired {extras.get('offsets_t', 0):,.2f} tCO2e; "
                          f"energy attribute certificates {extras.get('recs_mwh', 0):,.2f} MWh.")

    doc.add_heading("2. Every calculation line", 1)
    _table(doc, ["Basis", "Activity", "Amount", "Factor used", "kg CO2e", "Source"],
           [[l.basis, f"{l.activity} {('(' + l.label + ')') if l.label else ''}", f"{l.amount:,.4g} {l.unit}", l.factor_note,
             f"{l.co2e_kg:,.1f}", l.source] for l in inv.lines])
    warns = sorted({w for l in inv.lines for w in l.warnings})
    if warns:
        doc.add_heading("Warnings on the factors", 2)
        for w in warns:
            doc.add_paragraph(w, style="List Bullet")
    if inv.errors:
        doc.add_heading("Rows not calculated", 2)
        for sec, row, msg in inv.errors:
            doc.add_paragraph(f"{sec}, row {row}: {msg}", style="List Bullet")

    doc.add_heading("3. Where the factors come from", 1)
    cs = calc.country_sources(d, country)
    _table(doc, ["For", "Source", "Table", "Link"], [[r["kind"], r["source"], r["table"], r["url"]] for r in cs] or [["-", "No factors loaded", "", ""]])
    for r in cs:
        if r["note"]:
            doc.add_paragraph(f"Note: {r['kind']}: {r['note']}.", style="List Bullet")

    doc.add_heading("4. Standards and assumptions", 1)
    used = {l.line_type for l in inv.lines}
    _table(doc, ["ID", "Standard", "Reference", "In plain language"],
           [[r["map_id"], r["standard"], r["reference"], r["plain_language"]] for r in calc.standards_for(d, used)])
    for a in ("Method: GHG Protocol Corporate Standard and Scope 2 Guidance (location-based and market-based).",
              f"Global warming potentials: {inv.gwp_version}, 100-year.",
              "No factor is estimated: a missing factor stops the calculation for that row.",
              "Deadlines, thresholds and legal duties are not stated here. Check the current rules for your country."):
        doc.add_paragraph(a, style="List Bullet")

    s3 = extras.get("scope3")
    if s3 is not None and s3.lines:
        sm = s3.summary
        _h3 = doc.add_heading("Scope 3: value chain emissions", 1)
        for _r in _h3.runs:
            _r.font.color.rgb = RGBColor.from_string(SCOPE_HEX[3])
        doc.add_paragraph(f"Scope 3 total: {sm['total_t']:,.2f} tonnes CO2e across {sm['coverage'] and sum(1 for v in sm['coverage'].values() if v['status'] == 'calculated')} of 15 categories. "
                          "Scope 3 is reported separately from Scope 1 and Scope 2 and is not added to them here. "
                          + (f"Emission-weighted data quality: {sm['dq_weighted']:.1f} (1 best, 5 weakest). " if sm["dq_weighted"] else ""))
        _table(doc, ["Category", "Status", "tonnes CO2e", "Reason if excluded"],
               [[f"{c}. {d3['name']}", sm["coverage"][c]["status"], f"{sm['by_category_t'][c]:,.2f}", sm["coverage"][c]["reason"] if sm["coverage"][c]["status"] == "excluded" else ""]
                for c, d3 in __import__("scope3").load_s3().categories.items()])
        doc.add_heading("Scope 3 calculation lines", 2)
        _table(doc, ["Cat", "Method", "Activity", "Amount", "Factor used", "kg CO2e", "Quality", "Source"],
               [[str(l.category), l.method, f"{l.activity} {('(' + l.label + ')') if l.label else ''}", f"{l.amount:,.4g} {l.unit}", l.factor_note,
                 f"{l.co2e_kg:,.1f}", str(l.dq), l.source] for l in s3.lines])
        for w in sorted({w for l in s3.lines for w in l.warnings}):
            doc.add_paragraph(w, style="List Bullet")
        fw_rows = extras.get("s3_checklist")
        if fw_rows:
            doc.add_heading("Reporting frameworks selected and checklist", 2)
            _table(doc, ["Framework", "Item", "Status", "Note"], [[r["Framework"], r["Item"], r["Status"], r["Note"]] for r in fw_rows])
        stand = sorted({l.region or "?" for l in s3.lines if l.factor_basis.startswith("international")})
        if stand:
            doc.add_paragraph("Stand-in factors: some lines use international-norm factors (regions: " + ", ".join(stand) + ") because no factor for the reporting country is loaded for that item.")
        fw_rows = extras.get("s3_checklist")
        if fw_rows:
            doc.add_heading("Reporting frameworks selected and checklist", 2)
            _table(doc, ["Framework", "Item", "Status", "Note"], [[r["Framework"], r["Item"], r["Status"], r["Note"]] for r in fw_rows])
        stand = sorted({l.region or "?" for l in s3.lines if l.factor_basis.startswith("international")})
        if stand:
            doc.add_paragraph("Stand-in factors: some lines use international-norm factors (regions: " + ", ".join(stand) + ") because no factor for the reporting country is loaded for that item.")
        doc.add_paragraph("Spend-based lines use US supply-chain factors and are rough. Travel and freight factors from the UK DESNZ set are UK-based. "
                          "No numeric uncertainty range is given because the free sources publish none for these factors.")
        for sec, row, msg in s3.errors:
            doc.add_paragraph(f"Scope 3 {sec}, row {row} not calculated: {msg}", style="List Bullet")

    n = 5
    if extras.get("plan"):
        p = extras["plan"]
        doc.add_heading(f"{n}. Reduction plan", 1)
        n += 1
        doc.add_paragraph(f"Baseline {p['baseline_t']:,.1f} tCO2e ({p['basis']}-based Scope 1+2). All levers together save "
                          f"{p['combined_saved_t']:,.1f} t ({p['combined_pct']:.1f}%), leaving {p['after_t']:,.1f} t.")
        _table(doc, ["Lever", "Saved t", "Saved %", "Annual cost change", "Cost per tonne"],
               [[r["name"], f"{r['saved_t']:,.2f}", f"{r['saved_pct']:.1f}", f"{r['annual_cost_change']:,.0f}",
                 "-" if r["cost_per_tonne"] is None else f"{r['cost_per_tonne']:,.0f}"] for r in p["levers"]])
        doc.add_paragraph("Costs are the figures you typed. Savings are calculated with this tool's factors.")
    if extras.get("target"):
        t = extras["target"]
        doc.add_heading(f"{n}. Target tracking", 1)
        n += 1
        doc.add_paragraph(t.get("message", ""))
    if extras.get("uncertainty"):
        u = extras["uncertainty"]
        doc.add_heading(f"{n}. Uncertainty range", 1)
        n += 1
        doc.add_paragraph(f"Fuel rows using IPCC defaults ({u['rows_with_range']} of {u['fuel_rows']}): central {u['covered_central_t']:,.2f} t, "
                          f"low {u['low_t']:,.2f} t, high {u['high_t']:,.2f} t. {u['note']}")

    doc.add_heading(f"{n}. Audit trail", 1)
    doc.add_paragraph("SHA-256 of each factor file used by this calculator, so a verifier can confirm the tables behind this report.")
    _table(doc, ["File", "Rows", "SHA-256"], [[r["file"], r["rows"], r["sha256"][:16] + "..."] for r in F.data_fingerprint()])
    doc.add_paragraph("The full hashes and every line are in the JSON audit log downloaded from the app.")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
