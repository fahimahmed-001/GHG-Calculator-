"""Excel export: Summary, Inputs, Results, Standards, Sources, Notes.

The Results sheet keeps the raw gas amounts and calculates CO2e with formulas that point
at the GWP cells on the Summary sheet. A reviewer or verifier can follow every number.
"""
from __future__ import annotations

import io
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import calc

FONT = "Arial"
HEAD_FILL = PatternFill("solid", start_color="1F4E3D")
INPUT_FONT = Font(name=FONT, size=10, color="0000FF")
BASE = Font(name=FONT, size=10)
BOLD = Font(name=FONT, size=10, bold=True)
HEAD = Font(name=FONT, size=10, bold=True, color="FFFFFF")
TITLE = Font(name=FONT, size=14, bold=True)

RESULT_COLS = [
    ("Basis", 16), ("Line type", 18), ("Category", 28), ("Activity", 34), ("Label", 22),
    ("Amount", 14), ("Unit", 12), ("CO2 (kg)", 14), ("CH4 (kg)", 12), ("N2O (kg)", 12),
    ("F-gases (kg CO2e)", 16), ("CO2e with no gas split (kg)", 18), ("Biogenic CO2 (kg, not in totals)", 18),
    ("CO2e (kg)", 14), ("CO2e (t)", 12), ("Factor used", 60), ("Source", 55), ("Source URL", 55), ("Notes and warnings", 70),
]


def _header(ws, row, titles, widths=None):
    for i, t in enumerate(titles, start=1):
        c = ws.cell(row=row, column=i, value=t)
        c.font, c.fill = HEAD, HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
        if widths:
            ws.column_dimensions[get_column_letter(i)].width = widths[i - 1]


def _put(ws, row, col, value, font=BASE, fmt=None, wrap=False):
    c = ws.cell(row=row, column=col, value=value)
    c.font = font
    if fmt:
        c.number_format = fmt
    if wrap:
        c.alignment = Alignment(wrap_text=True, vertical="top")
    return c


def export_inventory_xlsx(inv: calc.Inventory, meta: dict, inputs: dict, data_dir=None, scope3=None) -> bytes:
    d = calc.load_data(data_dir)
    wb = Workbook()

    # ---- Results (written first so Summary formulas can point at it) ----
    wr = wb.active
    wr.title = "Results"
    _header(wr, 1, [c[0] for c in RESULT_COLS], [c[1] for c in RESULT_COLS])
    for i, l in enumerate(inv.lines, start=2):
        vals = [l.basis, l.line_type, l.category, l.activity, l.label, l.amount, l.unit,
                l.co2_kg, l.ch4_kg, l.n2o_kg, l.fgas_co2e_kg, l.other_co2e_kg, l.biogenic_co2_kg]
        for j, v in enumerate(vals, start=1):
            _put(wr, i, j, v, fmt="#,##0.000" if 8 <= j <= 13 else ("#,##0.##" if j == 6 else None))
        _put(wr, i, 14, f"=H{i}+I{i}*Summary!$B$12+J{i}*Summary!$B$13+K{i}+L{i}", fmt="#,##0.00")
        _put(wr, i, 15, f"=N{i}/1000", fmt="#,##0.000")
        _put(wr, i, 16, l.factor_note, wrap=True)
        _put(wr, i, 17, l.source, wrap=True)
        _put(wr, i, 18, l.source_url)
        _put(wr, i, 19, " | ".join(l.warnings), wrap=True)
    wr.freeze_panes = "A2"
    wr.auto_filter.ref = f"A1:{get_column_letter(len(RESULT_COLS))}{max(2, len(inv.lines) + 1)}"

    # ---- Summary ----
    ws = wb.create_sheet("Summary", 0)
    ws.column_dimensions["A"].width = 52
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 70
    _put(ws, 1, 1, "GHG inventory: Scope 1 and Scope 2", TITLE)
    rows = [
        ("Organisation", meta.get("org") or "(not entered)"),
        ("Reporting year", meta.get("year") or "(not entered)"),
        ("GWP version (100-year)", inv.gwp_version),
        ("Consolidation approach", meta.get("boundary") or "(not entered)"),
        ("Base year", meta.get("base_year") or "(not entered)"),
        ("Date generated", date.today().isoformat()),
    ]
    for k, (a, b) in enumerate(rows, start=3):
        _put(ws, k, 1, a, BOLD)
        _put(ws, k, 2, b, INPUT_FONT)
    _put(ws, 10, 1, "GWP values used (from data/gwp_values.csv)", BOLD)
    _put(ws, 11, 1, "Gas", BOLD)
    _put(ws, 11, 2, "GWP", BOLD)
    _put(ws, 12, 1, "CH4 (combustion and other non-fossil)")
    _put(ws, 12, 2, calc.gwp_value(d, "CH4", inv.gwp_version), INPUT_FONT)
    _put(ws, 13, 1, "N2O")
    _put(ws, 13, 2, calc.gwp_value(d, "N2O", inv.gwp_version), INPUT_FONT)
    _put(ws, 12, 3, "Source: GHG Protocol GWP Values (Aug 2024). Results sheet formulas use these two cells.")
    _put(ws, 15, 1, "Totals", BOLD)
    _put(ws, 15, 2, "tonnes CO2e", BOLD)
    totals = [
        ("Scope 1", '=SUMIFS(Results!$O:$O,Results!$A:$A,"scope1")'),
        ("Scope 2 location-based", '=SUMIFS(Results!$O:$O,Results!$A:$A,"scope2_location")'),
        ("Scope 2 market-based", '=SUMIFS(Results!$O:$O,Results!$A:$A,"scope2_market")'),
        ("Biogenic CO2 (reported separately, not in totals)", '=SUMIFS(Results!$M:$M,Results!$A:$A,"<>scope2_market")/1000'),
        ("Ozone-depleting substances (reported separately, not in totals)", '=SUMIFS(Results!$O:$O,Results!$A:$A,"ods_separate")'),
    ]
    for k, (a, f) in enumerate(totals, start=16):
        _put(ws, k, 1, a)
        _put(ws, k, 2, f, BOLD, fmt="#,##0.000")
    _put(ws, 18, 3, "Scope 2 market-based uses supplier, certificate and residual mix data you entered. See notes on each line.")
    _put(ws, 21, 1, "Scope 1 by category", BOLD)
    cats1 = sorted({l.category for l in inv.lines if l.basis == "scope1"})
    r = 22
    for c in cats1:
        _put(ws, r, 1, c)
        _put(ws, r, 2, f'=SUMIFS(Results!$O:$O,Results!$A:$A,"scope1",Results!$C:$C,A{r})', fmt="#,##0.000")
        r += 1
    r += 1
    _put(ws, r, 1, "Scope 2 (location-based) by category", BOLD)
    r += 1
    for c in sorted({l.category for l in inv.lines if l.basis == "scope2_location"}):
        _put(ws, r, 1, c)
        _put(ws, r, 2, f'=SUMIFS(Results!$O:$O,Results!$A:$A,"scope2_location",Results!$C:$C,A{r})', fmt="#,##0.000")
        r += 1
    r += 1
    _put(ws, r, 1, "Lines with warnings", BOLD)
    _put(ws, r, 2, sum(1 for l in inv.lines if l.warnings))
    if inv.errors:
        r += 2
        _put(ws, r, 1, "Rows NOT calculated (fix and rerun)", BOLD)
        for sec, row, msg in inv.errors:
            r += 1
            _put(ws, r, 1, f"{sec}, row {row}")
            _put(ws, r, 2, msg, wrap=True)
    ws.sheet_view.showGridLines = False

    # ---- Inputs ----
    wi = wb.create_sheet("Inputs")
    _header(wi, 1, ["Section", "Row", "Label", "Item", "Amount", "Unit", "Certificate kWh", "Supplier kWh",
                    "Supplier rate (kg CO2e/MWh)", "Residual mix rate (kg CO2e/MWh)"],
            [14, 6, 26, 36, 14, 12, 16, 16, 24, 26])
    r = 2
    for section, rows_ in inputs.items():
        if not isinstance(rows_, (list, tuple)):
            continue  # settings such as "country" are not input rows
        for n, row in enumerate(rows_ or [], start=1):
            item = row.get("fuel_id") or row.get("gas_id") or row.get("region_id") or row.get("vehicle_id") or ("Purchased steam and heat" if section == "steam" else "")
            amount = row.get("amount")
            if amount is None:
                amount = row.get("kwh")
            if amount is None:
                amount = row.get("miles")
            if amount is None:
                continue
            vals = [section, n, row.get("label"), item, amount, row.get("unit") or ("kWh" if section == "electricity" else "miles" if section == "vehicles" else ""),
                    row.get("re_kwh"), row.get("supplier_kwh"), row.get("supplier_rate"), row.get("residual_rate")]
            for j, v in enumerate(vals, start=1):
                if isinstance(v, float) and v != v:
                    v = None
                _put(wi, r, j, v, INPUT_FONT if j >= 5 else BASE)
            r += 1
    wi.freeze_panes = "A2"

    # ---- Standards ----
    wsd = wb.create_sheet("Standards")
    types = {l.line_type for l in inv.lines}
    _header(wsd, 1, ["ID", "Applies to", "Standard", "Reference", "What it means in plain language", "Verification note"],
            [7, 30, 46, 46, 70, 60])
    for i, s in enumerate(calc.standards_for(d, types), start=2):
        for j, k in enumerate(["map_id", "applies_to", "standard", "reference", "plain_language", "verification"], start=1):
            _put(wsd, i, j, s[k], wrap=True)
    wsd.freeze_panes = "A2"

    # ---- Sources ----
    wso = wb.create_sheet("Sources")
    _header(wso, 1, ["Source", "URL"], [90, 90])
    for i, (src, url) in enumerate(calc.sources_used(inv.lines), start=2):
        _put(wso, i, 1, src, wrap=True)
        _put(wso, i, 2, url)

    # ---- Scope 3 ----
    if scope3 is not None and scope3.lines:
        import scope3 as _s3
        w3 = wb.create_sheet("Scope 3 lines")
        _header(w3, 1, ["Category", "Category name", "Method", "Activity", "Label", "Amount", "Unit", "CO2e (kg)", "CO2e (t)", "Data quality (1 best, 5 weakest)",
                        "Factor used", "Source", "Source URL", "Notes and warnings"], [9, 30, 18, 40, 22, 14, 16, 14, 12, 14, 60, 55, 55, 60])
        for i, l in enumerate(scope3.lines, start=2):
            for j, v in enumerate([l.category, l.category_name, l.method, l.activity, l.label, l.amount, l.unit, l.co2e_kg, None, l.dq, l.factor_note,
                                   l.source, l.source_url, " | ".join(l.warnings)], start=1):
                _put(w3, i, j, v, fmt="#,##0.00" if j in (6, 8) else None, wrap=j in (11, 12, 14))
            _put(w3, i, 9, f"=H{i}/1000", fmt="#,##0.000")
        w3.freeze_panes = "A2"
        wc = wb.create_sheet("Scope 3 coverage")
        _header(wc, 1, ["Category", "Name", "Status", "Lines", "CO2e (t)", "Relevance reasons", "Reason excluded"], [9, 40, 24, 8, 12, 40, 60])
        for i, (c, v) in enumerate(scope3.summary["coverage"].items(), start=2):
            for j, x in enumerate([c, _s3.load_s3().categories[c]["name"], v["status"], v["lines"], v["t"], ", ".join(v["criteria"]),
                                   v["reason"] if v["status"] == "excluded" else ""], start=1):
                _put(wc, i, j, x, fmt="#,##0.000" if j == 5 else None, wrap=j in (6, 7))
        n3 = len(scope3.summary["coverage"]) + 3
        _put(wc, n3, 1, "Scope 3 total (t CO2e)", BOLD)
        _put(wc, n3, 5, f"=SUM('Scope 3 lines'!I2:I{len(scope3.lines) + 1})", BOLD, fmt="#,##0.000")

    # ---- Notes ----
    wn = wb.create_sheet("Notes")
    wn.column_dimensions["A"].width = 120
    notes = [
        "Method: emissions = activity amount x emission factor. Each gas is converted to CO2e with the GWP values on the Summary sheet.",
        "Scope 2 is shown two ways (location-based and market-based) as the GHG Protocol Scope 2 Guidance asks.",
        "Biogenic CO2 (from biofuels or wood) is shown separately and is not in the totals. CH4 and N2O from those fuels are in Scope 1.",
        "Emission factors come from the files in the project's data folder. Each row names its source, table and URL.",
        "This workbook is a calculation record. It is not assured or verified and does not by itself show compliance with any rule.",
        "Scope 3 lines and coverage are on their own sheets when you have entered any. Scope 3 is not added to Scope 1 or 2.",
        "Not included in this version: process emissions and hourly or monthly grid factors.",
        "Check the factor year and the source before you publish a number. Factors are updated every year.",
    ]
    for i, t in enumerate(notes, start=1):
        _put(wn, i, 1, t, wrap=True)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
