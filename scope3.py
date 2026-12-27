"""Scope 3 engine for the GHG calculator.

Same rules as calc.py: no emission factor is typed into this file. Every factor is
read from CSV files in data/, each row with its source, table and URL.
If a needed factor is missing, the calculation stops with MissingFactorError.

Methods (GHG Protocol Scope 3 method ladder):
  supplier-specific  the supplier gives you a footprint per unit (you supply the number and its source)
  average-data       physical activity x a published average factor (this file's CSV data)
  spend-based        money spent x a published supply-chain factor per dollar
  user-data          your own factor for categories without free default factors (Cats 8, 10-15)
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import calc
import units as U
from calc import InputError, MissingFactorError

DATA_DIR = calc.DATA_DIR
METHODS = ("supplier-specific", "average-data", "spend-based", "user-data")
# Simple data-quality scale, 1 (best) to 5 (weakest). Defaults by method; the user can override per line.
DQ_DEFAULT = {"supplier-specific": 2, "average-data": 3, "spend-based": 4, "user-data": 3}
DQ_LABEL = {1: "Very good", 2: "Good", 3: "Fair", 4: "Weak", 5: "Very weak"}
PRICE_BASIS_YEAR = 2024  # the USEEIO v1.4 factors are in 2024 USD


@dataclass
class S3Data:
    categories: dict          # int -> row
    factors: dict             # factor_id -> row
    spend: dict               # naics (str) -> row
    cpi: dict                 # year -> index
    loss: dict                # country code -> row
    data_dir: str = ""
    frameworks: dict = field(default_factory=dict)  # framework_id -> row


def _num(x):
    return calc._num(x)


@lru_cache(maxsize=4)
def _load(data_dir: str) -> S3Data:
    p = Path(data_dir)
    cats = {int(r["cat"]): r for r in calc._read(p / "scope3_categories.csv")}
    factors = {}
    for r in calc._read(p / "scope3_factors.csv"):
        for k in ("co2_kg", "ch4_g", "n2o_g", "co2e_kg"):
            r[k] = _num(r[k])
        factors[r["factor_id"]] = r
    spend = {}
    for r in calc._read(p / "scope3_spend_factors.csv"):
        for k in ("kg_co2e_per_usd_without_margins", "kg_co2e_per_usd_margins_only", "kg_co2e_per_usd_with_margins"):
            r[k] = _num(r[k])
        spend[str(r["naics_2017"]).strip()] = r
    cpi = {int(r["year"]): float(r["cpi_u_annual_average"]) for r in calc._read(p / "price_index.csv")}
    loss = {r["country_code"]: {**r, "loss_pct_of_output": _num(r["loss_pct_of_output"])}
            for r in calc._read(p / "grid_loss_rates.csv")}
    fws = {r["framework_id"]: r for r in calc._read(p / "scope3_frameworks.csv")}
    return S3Data(cats, factors, spend, cpi, loss, str(p), fws)


def load_s3(data_dir=None) -> S3Data:
    return _load(str(data_dir or DATA_DIR))


@dataclass
class S3Line:
    category: int
    category_name: str
    method: str
    label: str
    activity: str
    amount: float
    unit: str
    co2e_kg: float
    factor_id: str = ""
    factor_note: str = ""
    source: str = ""
    source_url: str = ""
    dq: int = 3
    co2_kg: float = 0.0
    ch4_kg: float = 0.0
    n2o_kg: float = 0.0
    other_co2e_kg: float = 0.0
    warnings: list = field(default_factory=list)
    region: str = ""
    biogenic_co2_kg: float = 0.0  # reported separately, never in the totals
    factor_basis: str = ""   # 'country-specific', 'international norm (stand-in)' or ''

    @property
    def co2e_t(self) -> float:
        return self.co2e_kg / 1000.0


@dataclass
class S3Inventory:
    lines: list
    errors: list
    summary: dict


def _cat_name(s3, cat):
    if cat not in s3.categories:
        raise InputError(f"Scope 3 category must be 1 to 15 (got {cat}).")
    return s3.categories[cat]["name"]


def _check_dq(dq, default):
    if dq in (None, "") or dq != dq:
        return default
    dq = int(dq)
    if not 1 <= dq <= 5:
        raise InputError("Data quality score must be 1 to 5.")
    return dq


def _convert(amount, unit, to_unit):
    try:
        return U.convert(amount, unit, to_unit)
    except Exception as e:  # unit graph raises UnitError
        raise InputError(f"Cannot convert '{unit}' to '{to_unit}'. Use {to_unit} or a unit that converts to it.") from e


def calc_factor_line(s3: S3Data, d: calc.Data, category: int, factor_id: str, amount: float, unit: str,
                     gwp_version: str, label: str = "", amount2=None, unit2=None, dq=None,
                     country: str | None = None, country_name: str = "") -> S3Line:
    """Average-data line: physical activity x a published factor.
    If a country is given, the line says whether the factor is for that country or an international-norm stand-in."""
    calc._check_amount(amount)
    if factor_id not in s3.factors:
        raise MissingFactorError(f"Unknown Scope 3 factor '{factor_id}'.")
    f = s3.factors[factor_id]
    if str(category) != str(f["category"]):
        raise InputError(f"Factor '{f['name']}' belongs to Category {f['category']}, not {category}.")
    fu, fu2 = f["unit"], f["unit2"]
    if fu2:
        calc._check_amount(amount2, "Second amount (distance)")
        act = _convert(amount, unit, fu) * _convert(amount2, unit2 or fu2, fu2)
        act_unit = f"{fu}-{fu2}"
        shown = f"{amount:g} {unit} x {amount2:g} {unit2 or fu2}"
    else:
        act = _convert(amount, unit, fu)
        act_unit = fu
        shown = f"{amount:g} {unit}"
    co2 = ch4 = n2o = other = 0.0
    warnings = []
    if f["co2e_kg"] is not None:
        other = act * f["co2e_kg"]
        total = other
        note = f"{f['co2e_kg']:g} kg CO2e per {act_unit}"
        warnings.append("Published as CO2e (no gas split); not recalculated for AR5/AR6.")
    elif f["co2_kg"] is not None and f["ch4_g"] is not None and f["n2o_g"] is not None:
        co2, ch4, n2o = act * f["co2_kg"], act * f["ch4_g"] / 1000.0, act * f["n2o_g"] / 1000.0
        total = calc._total(d, gwp_version, co2, ch4, n2o)
        note = f"{f['co2_kg']:g} kg CO2, {f['ch4_g']:g} g CH4, {f['n2o_g']:g} g N2O per {act_unit}"
    else:
        raise MissingFactorError(f"'{f['name']}' has no usable factor values.")
    if f["basis"].lower().startswith("tank-to-wheel"):
        warnings.append("Combustion only (no upstream fuel emissions).")
    fbasis = ""
    if country:
        if region_matches(f["region"], country, country_name):
            fbasis = "country-specific"
        else:
            fbasis = "international norm (stand-in)"
            warnings.append(f"Stand-in: this factor is for {f['region'] or 'an international average'}, not {country_name or country}. "
                            "It is an international norm used because no country factor is loaded for this item.")
    line = S3Line(int(category), _cat_name(s3, int(category)), "average-data", label, f["name"], act, act_unit, total,
                  factor_id=factor_id, factor_note=note + f" ({f['basis']})", source=f"{f['source']}, {f['source_table']}",
                  source_url=f["source_url"], dq=_check_dq(dq, DQ_DEFAULT["average-data"]), co2_kg=co2, ch4_kg=ch4,
                  n2o_kg=n2o, other_co2e_kg=other, warnings=warnings)
    line.region, line.factor_basis = f["region"], fbasis
    return line


def cpi_ratio(s3: S3Data, year: int) -> float:
    year = int(year)
    if year not in s3.cpi:
        raise MissingFactorError(
            f"No price index loaded for {year}. Enter the spend in {PRICE_BASIS_YEAR} US dollars, or add that year to data/price_index.csv.")
    return s3.cpi[PRICE_BASIS_YEAR] / s3.cpi[year]


def calc_spend_line(s3: S3Data, category: int, naics: str, amount: float, year: int, label: str = "",
                    currency: str = "USD", usd_per_unit: float | None = None, margins: bool = True, dq=None) -> S3Line:
    """Spend-based line: money spent x supply-chain factor per US dollar (2024 USD, purchaser price)."""
    calc._check_amount(amount, "Spend")
    if int(category) not in (1, 2):
        raise InputError("Spend-based lines are for Category 1 or 2 only in this app.")
    key = str(naics).strip()
    if key not in s3.spend:
        raise MissingFactorError(f"NAICS code '{naics}' is not in the supply-chain factor table.")
    f = s3.spend[key]
    cur = (currency or "USD").strip().upper()
    if cur == "USD":
        rate = 1.0
    else:
        if usd_per_unit is None or usd_per_unit != usd_per_unit or usd_per_unit <= 0:
            raise InputError(f"Enter how many US dollars one {cur} was worth in {year} (exchange rate).")
        rate = float(usd_per_unit)
    usd_then = amount * rate
    usd_2024 = usd_then * cpi_ratio(s3, year)
    fac = f["kg_co2e_per_usd_with_margins"] if margins else f["kg_co2e_per_usd_without_margins"]
    if fac is None:
        raise MissingFactorError(f"No spend factor for NAICS {naics}.")
    warns = ["Spend-based estimates are rough: a price change changes the result even if nothing physical changed."]
    if cur != "USD":
        warns.append(f"Converted from {cur} with the exchange rate you entered.")
    return S3Line(int(category), _cat_name(s3, int(category)), "spend-based", label, f"{f['title']} (NAICS {key})", usd_2024,
                  "USD (2024 prices)", usd_2024 * fac, factor_id=f"USEEIO-{key}",
                  factor_note=f"{fac:g} kg CO2e per 2024 USD ({'with' if margins else 'without'} margins); {amount:g} {cur} in {year} = {usd_2024:,.2f} USD in 2024 prices (US CPI-U)",
                  source=f"{f['source']}, {f['source_table']}", source_url=f["source_url"],
                  dq=_check_dq(dq, DQ_DEFAULT["spend-based"]), other_co2e_kg=usd_2024 * fac, warnings=warns)


def calc_user_line(s3: S3Data, category: int, amount: float, unit: str, kg_co2e_per_unit: float, source_note: str,
                   label: str = "", method: str = "user-data", dq=None, activity: str = "", biogenic_kg_per_unit=None) -> S3Line:
    """Your own factor. Used for supplier-specific data and for categories with no free default factors.
    A source note is required so the number can be traced."""
    calc._check_amount(amount)
    if kg_co2e_per_unit is None or kg_co2e_per_unit != kg_co2e_per_unit or kg_co2e_per_unit < 0:
        raise InputError("Enter your emission factor in kg CO2e per unit (zero or more).")
    if not (source_note or "").strip():
        raise InputError("Write where your factor comes from (supplier report, study, calculation). It is needed for the audit trail.")
    if method not in ("supplier-specific", "user-data"):
        raise InputError("Method must be supplier-specific or user-data.")
    co2e = amount * kg_co2e_per_unit
    bio = 0.0
    if biogenic_kg_per_unit not in (None, ""):
        bio = float(biogenic_kg_per_unit)
        if bio != bio or bio < 0:
            raise InputError("Biogenic CO2 per unit must be zero or more.")
        bio *= amount
    return S3Line(int(category), _cat_name(s3, int(category)), method, label, activity or "Your own factor", amount, unit or "unit", co2e, biogenic_co2_kg=bio,
                  factor_id="USER", factor_note=f"{kg_co2e_per_unit:g} kg CO2e per {unit or 'unit'} (entered by you)",
                  source=source_note.strip(), source_url="", dq=_check_dq(dq, DQ_DEFAULT[method]), other_co2e_kg=co2e,
                  warnings=["Factor entered by the user; not checked by the app."])


def calc_tdloss_line(s3: S3Data, d: calc.Data, country_code: str, region_id: str, kwh: float, gwp_version: str,
                     label: str = "", dq=None) -> S3Line:
    """Cat 3: electricity lost in transmission and distribution before it reaches you.
    Lost energy = kWh used x loss / (100 - loss), where loss is % of grid output. It is priced at the grid's average factor."""
    calc._check_amount(kwh, "kWh")
    cc = (country_code or "").strip().upper()
    if cc not in s3.loss or s3.loss[cc]["loss_pct_of_output"] is None:
        raise MissingFactorError(f"No grid loss rate for country '{country_code}'. Use a UK DESNZ T&D factor or enter your own.")
    L = s3.loss[cc]
    pct = L["loss_pct_of_output"]
    if not 0 <= pct < 100:
        raise InputError("Loss rate is outside 0 to 100.")
    lost = kwh * pct / (100.0 - pct)
    base = calc.calc_electricity_location(d, region_id, lost, gwp_version, label)
    return S3Line(3, _cat_name(s3, 3), "average-data", label, f"T&D losses, {L['country_name']} ({pct:g}% of output, {L['year']})", lost, "kWh lost",
                  base.co2e_kg, factor_id=f"WDI-LOSS-{cc}",
                  factor_note=f"{kwh:g} kWh used x {pct:g}/(100-{pct:g}) = {lost:,.1f} kWh lost; grid factor: {base.factor_note}",
                  source=f"{L['source']} ({L['year']}); grid factor: {base.source}", source_url=L["source_url"],
                  dq=_check_dq(dq, DQ_DEFAULT["average-data"]), co2_kg=base.co2_kg, ch4_kg=base.ch4_kg, n2o_kg=base.n2o_kg,
                  other_co2e_kg=base.other_co2e_kg, warnings=list(base.warnings))


_REGION_ALIASES = {"GB": {"gb", "uk", "united kingdom"}, "US": {"us", "usa", "united states"},
                   "AU": {"au", "australia"}}


def region_matches(factor_region: str, country_code: str, country_name: str = "") -> bool:
    """True if a factor's region label is the user's country (codes, names and common aliases)."""
    fr = (factor_region or "").strip().lower()
    if not fr or not country_code:
        return False
    cc = country_code.strip().upper()
    names = {cc.lower(), (country_name or "").strip().lower()} | _REGION_ALIASES.get(cc, set())
    return fr in names


def country_factor_ids(s3: S3Data, category: int, country_code: str, country_name: str = "") -> set:
    return {f["factor_id"] for f in factors_for(s3, category) if region_matches(f["region"], country_code, country_name)}


def _blank(v):
    return v is None or v == "" or (isinstance(v, float) and v != v)


def calculate_scope3(inputs: dict, gwp_version: str = "AR6", data_dir=None, screening: dict | None = None) -> S3Inventory:
    """inputs keys (each a list of dict rows; empty rows skipped):
      physical:  category, factor_id, amount, unit, amount2, unit2, label, dq
      spend:     category, naics, amount, year, currency, usd_per_unit, label, dq
      user:      category, amount, unit, kg_co2e_per_unit, source_note, label, method, dq, activity
      tdloss:    country_code, region_id, kwh, label, dq
    """
    s3, d = load_s3(data_dir), calc.load_data(data_dir)
    lines, errors = [], []

    def run(section, rows, fn):
        for i, r in enumerate(rows or [], 1):
            if all(_blank(v) for v in r.values()):
                continue
            try:
                lines.append(fn(r))
            except (InputError, MissingFactorError, KeyError, TypeError, ValueError) as e:
                errors.append((section, i, str(e)))

    run("physical", inputs.get("physical"), lambda r: calc_factor_line(
        s3, d, int(r["category"]), r["factor_id"], r["amount"], r["unit"], gwp_version, r.get("label", ""),
        None if _blank(r.get("amount2")) else r.get("amount2"), r.get("unit2"), r.get("dq"),
        r.get("country") or None, (d.countries.get(r.get("country") or "", {}) or {}).get("country_name", "")))
    run("spend", inputs.get("spend"), lambda r: calc_spend_line(
        s3, int(r["category"]), r["naics"], r["amount"], int(r["year"]), r.get("label", ""), r.get("currency") or "USD",
        None if _blank(r.get("usd_per_unit")) else r.get("usd_per_unit"), True, r.get("dq")))
    run("user", inputs.get("user"), lambda r: calc_user_line(
        s3, int(r["category"]), r["amount"], r.get("unit") or "", r.get("kg_co2e_per_unit"), r.get("source_note") or "",
        r.get("label", ""), r.get("method") or "user-data", r.get("dq"), r.get("activity") or "", r.get("biogenic_kg_per_unit")))
    run("tdloss", inputs.get("tdloss"), lambda r: calc_tdloss_line(
        s3, d, r["country_code"], r["region_id"], r["kwh"], gwp_version, r.get("label", ""), r.get("dq")))
    return S3Inventory(lines, errors, summarize_s3(lines, s3, screening))


def summarize_s3(lines: list, s3: S3Data | None = None, screening: dict | None = None) -> dict:
    s3 = s3 or load_s3()
    by_cat = {c: 0.0 for c in s3.categories}
    by_method = {m: 0.0 for m in METHODS}
    for l in lines:
        by_cat[l.category] += l.co2e_t
        by_method[l.method] += l.co2e_t
    total = sum(by_cat.values())
    dq_w = (sum(l.dq * l.co2e_kg for l in lines) / sum(l.co2e_kg for l in lines)) if total > 0 else None
    return {"total_t": total, "by_category_t": by_cat, "by_method_t": by_method,
            "biogenic_co2_t": sum(l.biogenic_co2_kg for l in lines) / 1000.0,
            "dq_weighted": dq_w, "n_lines": len(lines), "coverage": coverage(by_cat, lines, screening, s3)}


def coverage(by_cat: dict, lines: list, screening: dict | None, s3: S3Data | None = None) -> dict:
    """Per category: calculated | excluded (with reason) | relevant but no data | not screened."""
    s3 = s3 or load_s3()
    screening = screening or {}
    out = {}
    for c in s3.categories:
        sc = screening.get(c) or {}
        n = sum(1 for l in lines if l.category == c)
        if n:
            status = "calculated"
        elif sc.get("excluded"):
            status = "excluded"
        elif sc.get("relevant"):
            status = "relevant, no data yet"
        else:
            status = "not screened"
        out[c] = {"status": status, "lines": n, "t": by_cat.get(c, 0.0), "reason": sc.get("reason", ""),
                  "criteria": [k for k in ("size", "influence", "risk", "stakeholders", "outsourcing") if sc.get(k)]}
    return out


def check_screening(screening: dict) -> list:
    """Problems a reviewer would raise: an exclusion needs a reason (GHG Protocol requires disclosure)."""
    probs = []
    for c, sc in (screening or {}).items():
        if sc.get("excluded") and not (sc.get("reason") or "").strip():
            probs.append(f"Category {c} is excluded but has no reason. Write one; exclusions must be disclosed.")
    return probs


def factors_for(s3: S3Data, category: int, text: str = "") -> list:
    t = (text or "").lower().strip()
    return [f for f in s3.factors.values() if str(f["category"]) == str(category) and (not t or t in f["name"].lower() or t in f["group"].lower())]


def spend_search(s3: S3Data, text: str, limit: int = 50) -> list:
    t = (text or "").lower().strip()
    out = [r for r in s3.spend.values() if not t or t in r["title"].lower() or t in str(r["naics_2017"])]
    return out[:limit]


# ------------------------------------------------------------------ reporting frameworks
def frameworks(s3: S3Data | None = None) -> dict:
    return (s3 or load_s3()).frameworks


CHECK_TEXT = {
    "screened": "All 15 categories screened (included or excluded)",
    "exclusions_explained": "Every exclusion has a written reason",
    "total": "A gross Scope 3 total is calculated",
    "categories_listed": "The categories included are listed",
    "methods": "The method used is shown for every line",
    "gases": "Gases: shown where the factor gives a gas split",
    "base_year": "A base year is stated (sidebar)",
    "share_of_total": "Scope 3 as a share of total Scope 1+2+3 (SBTi 40% test)",
}


def framework_checklist(fw_ids: list, inv: "S3Inventory", screening: dict | None, base_year: str = "", s12_t: float = 0.0,
                        s3: S3Data | None = None) -> list:
    """Rows: framework, item, status (Done / To do / Info), note. Computed from the data, no rule is invented."""
    s3 = s3 or load_s3()
    cov = inv.summary["coverage"]
    n_unscreened = sum(1 for c in cov.values() if c["status"] == "not screened")
    probs = check_screening(screening or {})
    calc_cats = [c for c, v in cov.items() if v["status"] == "calculated"]
    total = inv.summary["total_t"]
    gas_lines = sum(1 for l in inv.lines if l.co2_kg or l.ch4_kg or l.n2o_kg)
    state = {
        "screened": (n_unscreened == 0, f"{15 - n_unscreened} of 15 screened"),
        "exclusions_explained": (not probs, "; ".join(probs) if probs else "OK"),
        "total": (total > 0, f"{total:,.2f} t CO2e" if total > 0 else "No lines yet"),
        "categories_listed": (bool(calc_cats), "Categories " + ", ".join(map(str, calc_cats)) if calc_cats else "None calculated yet"),
        "methods": (bool(inv.lines), "Every line carries its method" if inv.lines else "No lines yet"),
        "gases": (bool(inv.lines), f"{gas_lines} of {len(inv.lines)} lines have a gas split; the rest are published as CO2e only" if inv.lines else "No lines yet"),
        "base_year": (bool((base_year or "").strip()), base_year.strip() or "Not set"),
    }
    rows = []
    for fid in fw_ids:
        fw = s3.frameworks.get(fid)
        if not fw:
            continue
        for item in fw["checklist"].split("|"):
            if item == "share_of_total":
                tot = s12_t + total
                share = 100 * total / tot if tot > 0 else None
                rows.append({"Framework": fw["name"], "Item": CHECK_TEXT[item], "Status": "Info",
                             "Note": (f"{share:.0f}% (40% or more means a Scope 3 target is needed)" if share is not None else "No data yet")})
                continue
            ok, note = state[item]
            rows.append({"Framework": fw["name"], "Item": CHECK_TEXT[item], "Status": "Done" if ok else "To do", "Note": note})
    return rows
