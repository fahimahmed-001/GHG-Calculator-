"""Bulk upload for Scope 3: read an Excel or CSV file, check every row with the same engine the screens use,
and return the good rows plus a plain-language message for every bad row. Nothing is guessed:
a row that cannot be matched to one factor is rejected with the reason."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

import pandas as pd

import calc
import scope3 as S

SECTIONS = {
    "Activity": ["category", "factor_id", "factor_search", "amount", "unit", "amount2", "unit2", "label"],
    "Spend": ["category", "naics", "naics_search", "amount", "currency", "usd_per_unit", "year", "label"],
    "Own factor": ["category", "label", "activity", "amount", "unit", "kg_co2e_per_unit", "source_note", "method", "dq"],
    "Grid losses": ["country_code", "region_id", "kwh", "label"],
}
STATE_SECTION = {"Activity": "physical", "Spend": "spend", "Own factor": "user", "Grid losses": "tdloss"}
EXAMPLES = {
    "Activity": [{"category": 7, "factor_id": "EPA-T10-01-C7", "factor_search": "", "amount": 12000, "unit": "mile", "label": "Staff commuting by car"}],
    "Spend": [{"category": 1, "naics": "331110", "naics_search": "", "amount": 250000, "currency": "USD", "year": 2025, "label": "Steel purchases"}],
    "Own factor": [{"category": 1, "label": "Supplier A bottles", "activity": "Glass bottles", "amount": 50000, "unit": "kg",
                    "kg_co2e_per_unit": 0.85, "source_note": "Supplier A product footprint report 2026", "method": "supplier-specific", "dq": 2}],
    "Grid losses": [{"country_code": "US", "region_id": "US-ERCT", "kwh": 800000, "label": "T&D losses"}],
}
HELP = {
    "Activity": "Travel, freight, waste, fuel and energy (Categories 3, 4, 5, 6, 7, 9, 12). Give factor_id, or words in factor_search that match exactly one factor. "
                "Amount2/unit2 are for two-part units such as tonne and km. Use the Factor list sheet to find IDs.",
    "Spend": "Money spent on purchased goods and capital goods (Categories 1 and 2). Give naics, or words in naics_search that match exactly one industry. "
             "Currency other than USD needs usd_per_unit (US dollars per one unit of that currency in that year). Years 2016 to 2025 are supported.",
    "Own factor": "Your own or your supplier's factor in kg CO2e per unit (Categories 1, 2, 8, 10 to 15). source_note is required. "
                  "method is supplier-specific or user-data. dq is 1 (best) to 5 (weakest), optional.",
    "Grid losses": "Electricity lost in the grid before it reaches you (Category 3). Give country_code, region_id and kWh used.",
}


@dataclass
class UploadResult:
    rows: dict = field(default_factory=lambda: {"physical": [], "spend": [], "user": [], "tdloss": []})
    report: list = field(default_factory=list)   # dicts: Sheet, Row, Status, Message, t CO2e, Preview

    @property
    def n_good(self) -> int:
        return sum(len(v) for v in self.rows.values())

    @property
    def n_bad(self) -> int:
        return sum(1 for r in self.report if r["Status"] == "Rejected")


def _clean(v):
    if v is None:
        return None
    if isinstance(v, float) and v != v:
        return None
    if isinstance(v, str):
        v = v.strip()
        return v if v != "" else None
    if hasattr(v, "item"):
        v = v.item()
    return v


def _norm_cols(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_") for c in df.columns]
    return df


def _tokens(text: str) -> list:
    return [t for t in re.split(r"[^a-z0-9]+", (text or "").lower()) if t]


def resolve_factor(s3: S.S3Data, category: int, factor_id, search, country: str = "", country_name: str = "") -> str:
    if factor_id:
        fid = str(factor_id).strip()
        if fid not in s3.factors:
            raise calc.MissingFactorError(f"Factor ID '{fid}' does not exist. Use the Factor list sheet.")
        return fid
    toks = _tokens(search)
    if not toks:
        raise calc.InputError("Give factor_id or some words in factor_search.")
    pool = S.factors_for(s3, category)
    hits = [f for f in pool if all(t in (f["name"] + " " + f["group"]).lower() for t in toks)]
    if len(hits) > 1 and country:
        local = [f for f in hits if S.region_matches(f["region"], country, country_name)]
        if local:
            hits = local
    if not hits:
        raise calc.MissingFactorError(f"No Category {category} factor matches '{search}'. Try fewer or different words.")
    if len(hits) > 1:
        ex = "; ".join(f"{f['factor_id']} ({f['name'][:40]})" for f in hits[:3])
        raise calc.InputError(f"'{search}' matches {len(hits)} factors. Add words or use factor_id. For example: {ex}")
    return hits[0]["factor_id"]


def resolve_naics(s3: S.S3Data, code, search) -> str:
    if code:
        c = str(code).strip().split(".")[0]
        if c not in s3.spend:
            raise calc.MissingFactorError(f"NAICS code '{code}' is not in the factor table. Use the NAICS list sheet.")
        return c
    toks = _tokens(search)
    if not toks:
        raise calc.InputError("Give naics or some words in naics_search.")
    hits = [r for r in s3.spend.values() if all(t in r["title"].lower() for t in toks)]
    if not hits:
        raise calc.MissingFactorError(f"No industry matches '{search}'.")
    if len(hits) > 1:
        ex = "; ".join(f"{r['naics_2017']} ({r['title'][:40]})" for r in hits[:3])
        raise calc.InputError(f"'{search}' matches {len(hits)} industries. Add words or use naics. For example: {ex}")
    return str(hits[0]["naics_2017"])


def _num(v, name):
    if v is None:
        raise calc.InputError(f"{name} is empty.")
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        raise calc.InputError(f"{name} must be a number, not '{v}'.")


def _process_row(section: str, r: dict, s3, d, gwp, country, cname):
    """Return (state row, S3Line)."""
    if section == "Activity":
        cat = int(_num(r.get("category"), "category"))
        fid = resolve_factor(s3, cat, r.get("factor_id"), r.get("factor_search"), country, cname)
        f = s3.factors[fid]
        unit = r.get("unit") or f["unit"]
        a2 = None if r.get("amount2") is None else _num(r.get("amount2"), "amount2")
        row = {"category": cat, "factor_id": fid, "label": r.get("label") or "", "amount": _num(r.get("amount"), "amount"), "unit": unit,
               "amount2": a2, "unit2": r.get("unit2") or (f["unit2"] or None), "dq": None if r.get("dq") is None else int(_num(r["dq"], "dq")),
               "country": country}
        return row, S.calc_factor_line(s3, d, cat, fid, row["amount"], unit, gwp, row["label"], a2, row["unit2"], row["dq"], country, cname)
    if section == "Spend":
        cat = int(_num(r.get("category"), "category"))
        naics = resolve_naics(s3, r.get("naics"), r.get("naics_search"))
        cur = (r.get("currency") or "USD").upper()
        rate = None if r.get("usd_per_unit") is None else _num(r.get("usd_per_unit"), "usd_per_unit")
        year = int(_num(r.get("year"), "year"))
        row = {"category": cat, "naics": naics, "label": r.get("label") or "", "amount": _num(r.get("amount"), "amount"), "year": year,
               "currency": cur, "usd_per_unit": rate, "dq": None}
        return row, S.calc_spend_line(s3, cat, naics, row["amount"], year, row["label"], cur, rate, True, None)
    if section == "Own factor":
        cat = int(_num(r.get("category"), "category"))
        method = (r.get("method") or "user-data").strip().lower()
        dq = None if r.get("dq") is None else int(_num(r["dq"], "dq"))
        row = {"category": cat, "label": r.get("label") or "", "activity": r.get("activity") or r.get("label") or "", "amount": _num(r.get("amount"), "amount"),
               "unit": r.get("unit") or "unit", "kg_co2e_per_unit": _num(r.get("kg_co2e_per_unit"), "kg_co2e_per_unit"),
               "source_note": r.get("source_note") or "", "method": method, "dq": dq}
        return row, S.calc_user_line(s3, cat, row["amount"], row["unit"], row["kg_co2e_per_unit"], row["source_note"], row["label"], method, dq, row["activity"])
    if section == "Grid losses":
        row = {"country_code": str(r.get("country_code") or "").upper(), "region_id": r.get("region_id"), "kwh": _num(r.get("kwh"), "kwh"),
               "label": r.get("label") or "T&D losses", "dq": None}
        if not row["region_id"]:
            raise calc.InputError("region_id is empty. Use the Grid regions sheet.")
        return row, S.calc_tdloss_line(s3, d, row["country_code"], row["region_id"], row["kwh"], gwp, row["label"], None)
    raise calc.InputError(f"Unknown sheet '{section}'.")


def read_upload(data: bytes, filename: str, csv_kind: str | None = None) -> dict:
    """Return {section: DataFrame}. Excel: sheets named Activity, Spend, Own factor, Grid losses. CSV: one kind chosen by the user."""
    name = (filename or "").lower()
    out = {}
    if name.endswith((".xlsx", ".xlsm", ".xls")):
        xl = pd.read_excel(io.BytesIO(data), sheet_name=None, dtype=object)
        for sh, df in xl.items():
            key = next((k for k in SECTIONS if k.lower() == sh.strip().lower()), None)
            if key:
                out[key] = _norm_cols(df)
        if not out:
            raise calc.InputError("No sheet named Activity, Spend, Own factor or Grid losses was found. Use the template.")
    elif name.endswith((".csv", ".txt")):
        if csv_kind not in SECTIONS:
            raise calc.InputError("Choose what the CSV file contains.")
        out[csv_kind] = _norm_cols(pd.read_csv(io.BytesIO(data), dtype=object))
    else:
        raise calc.InputError("Upload an .xlsx or .csv file.")
    return out


def process(frames: dict, gwp: str = "AR6", country: str = "", data_dir=None) -> UploadResult:
    s3, d = S.load_s3(data_dir), calc.load_data(data_dir)
    cname = (d.countries.get(country, {}) or {}).get("country_name", "") if country else ""
    res = UploadResult()
    for section, df in frames.items():
        cols = SECTIONS[section]
        missing = [c for c in cols[:3] if c not in df.columns and section != "Activity"]
        if section == "Activity" and not ({"category", "amount"} <= set(df.columns)):
            res.report.append({"Sheet": section, "Row": "", "Status": "Rejected", "Message": "Columns category and amount are needed.", "t CO2e": None, "Preview": ""})
            continue
        if missing and section != "Activity":
            res.report.append({"Sheet": section, "Row": "", "Status": "Rejected", "Message": "Missing columns: " + ", ".join(missing), "t CO2e": None, "Preview": ""})
            continue
        for i, rec in enumerate(df.to_dict("records"), start=2):   # row 1 is the header in Excel
            r = {k: _clean(v) for k, v in rec.items()}
            if all(v is None for v in r.values()):
                continue
            try:
                row, line = _process_row(section, r, s3, d, gwp, country, cname)
                res.rows[STATE_SECTION[section]].append(row)
                warn = " | ".join(w for w in line.warnings if w.startswith("Stand-in"))
                res.report.append({"Sheet": section, "Row": i, "Status": "OK" if not warn else "OK (stand-in factor)",
                                   "Message": warn, "t CO2e": round(line.co2e_t, 4), "Preview": f"{line.activity} [{line.method}]"})
            except (calc.InputError, calc.MissingFactorError, KeyError, TypeError, ValueError) as e:
                res.report.append({"Sheet": section, "Row": i, "Status": "Rejected", "Message": str(e), "t CO2e": None, "Preview": ""})
    return res


def merge(state: dict, res: UploadResult, replace: bool = False) -> dict:
    """Return new state lists with the good rows added (or replacing the sections that were uploaded)."""
    out = {k: list(v) for k, v in state.items()}
    for k, rows in res.rows.items():
        if rows:
            out[k] = (rows if replace else out.get(k, []) + rows)
    return out


def make_template(country: str = "", data_dir=None) -> bytes:
    """Excel template with instructions, example rows, a factor list and a NAICS list."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    s3, d = S.load_s3(data_dir), calc.load_data(data_dir)
    wb = Workbook()
    ws = wb.active
    ws.title = "Instructions"
    lines = ["Scope 3 bulk upload template", "",
             "1. Fill the sheets you need (Activity, Spend, Own factor, Grid losses). Delete the example rows first.",
             "2. Keep the column names in row 1. Leave a cell empty if you do not have the value.",
             "3. Upload the file on the Bulk upload page. Each row is checked. Rows with problems are listed with the reason and are not added.",
             "4. No factor is guessed. A row that matches no factor, or more than one, is rejected so you can fix it.", ""]
    lines += [f"{k}: {v}" for k, v in HELP.items()]
    for i, t in enumerate(lines, 1):
        ws.cell(i, 1, t)
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 130
    head = PatternFill("solid", fgColor="1F9D55")
    for sec, cols in SECTIONS.items():
        w = wb.create_sheet(sec)
        for j, c in enumerate(cols, 1):
            cell = w.cell(1, j, c)
            cell.font, cell.fill = Font(bold=True, color="FFFFFF"), head
            w.column_dimensions[cell.column_letter].width = max(14, len(c) + 4)
        for r_i, ex in enumerate(EXAMPLES[sec], 2):
            for j, c in enumerate(cols, 1):
                if ex.get(c) not in (None, ""):
                    w.cell(r_i, j, ex[c])
        w.freeze_panes = "A2"
    fl = wb.create_sheet("Factor list")
    fl.append(["category", "factor_id", "name", "group", "unit", "unit2", "region", "source"])
    for f in sorted(s3.factors.values(), key=lambda x: (int(x["category"]), x["region"] != "", x["factor_id"])):
        fl.append([int(f["category"]), f["factor_id"], f["name"], f["group"], f["unit"], f["unit2"], f["region"], f["source"][:60]])
    nl = wb.create_sheet("NAICS list")
    nl.append(["naics", "title"])
    for r in s3.spend.values():
        nl.append([str(r["naics_2017"]), r["title"]])
    gl = wb.create_sheet("Grid regions")
    gl.append(["country_code", "region_id", "region_name"])
    for k, g in d.grid.items():
        gl.append([g["country"], k, g["region_name"]])
    for w in (fl, nl, gl):
        for c in w[1]:
            c.font = Font(bold=True)
        w.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
