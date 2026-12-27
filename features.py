"""Extra features built on top of calc.py. No factor lives here: every number comes from data/*.csv
or from what the user types. Pure functions, no Streamlit, so they can be tested."""
from __future__ import annotations

import copy
import csv
import hashlib
from datetime import datetime, timezone

import calc

DATA = calc.DATA_DIR


def _read(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------------ small helpers
def fuel_table_for(d: calc.Data, country: str) -> str:
    """Country whose fuel rows apply: its own table, the EU table, or the generic IPCC defaults."""
    fc = calc.fuel_country(d, country)
    return fc if any(f["country"] == fc for f in d.fuels.values()) else "IPCC"


def basis_total_t(summary: dict, basis: str = "market") -> float:
    """Scope 1 + Scope 2 in tonnes CO2e. basis is 'market' or 'location'."""
    return summary["scope1_t"] + summary["scope2_market_t" if basis == "market" else "scope2_location_t"]


def reference_value(key: str) -> dict:
    for r in _read("reference_values.csv"):
        if r["key"] == key:
            return r
    raise KeyError(key)


# ------------------------------------------------------------------ 1. reduction planner
def apply_levers(inputs: dict, levers: dict) -> dict:
    """Return a copy of inputs with the chosen levers applied.
    levers: efficiency_pct, renewable_pct, refrigerant_pct, electrify (dict: section, index, share_pct, kwh_per_unit, region_id)."""
    new = copy.deepcopy(inputs)
    eff = float(levers.get("efficiency_pct") or 0)
    if eff:
        for sec in ("stationary", "mobile"):
            for r in new.get(sec) or []:
                if not calc._blank(r.get("amount")):
                    r["amount"] = float(r["amount"]) * (1 - eff / 100)
    ref = float(levers.get("refrigerant_pct") or 0)
    if ref:
        for r in new.get("refrigerants") or []:
            if not calc._blank(r.get("amount")):
                r["amount"] = float(r["amount"]) * (1 - ref / 100)
    el = levers.get("electrify")
    if el and float(el.get("share_pct") or 0):
        rows = new.get(el["section"]) or []
        if 0 <= el["index"] < len(rows) and not calc._blank(rows[el["index"]].get("amount")):
            moved = float(rows[el["index"]]["amount"]) * float(el["share_pct"]) / 100
            rows[el["index"]]["amount"] = float(rows[el["index"]]["amount"]) - moved
            new.setdefault("electricity", []).append({
                "label": "Electrified load (planner)", "region_id": el["region_id"],
                "kwh": moved * float(el["kwh_per_unit"]), "re_kwh": 0.0})
    ren = float(levers.get("renewable_pct") or 0)
    if ren:
        for r in new.get("electricity") or []:
            kwh = r.get("kwh")
            if not calc._blank(kwh):
                r["re_kwh"] = max(float(r.get("re_kwh") or 0), float(kwh) * ren / 100)
    return new


def plan_reductions(inputs: dict, gwp: str, levers: list[dict], basis: str = "market") -> dict:
    """levers: [{name, levers:{...}, annual_cost_change}]. Each lever is run alone against the baseline, and all together."""
    base = calc.calculate_inventory(inputs, gwp)
    base_t = basis_total_t(base.summary, basis)
    rows = []
    for lv in levers:
        sc = calc.calculate_inventory(apply_levers(inputs, lv["levers"]), gwp)
        saved = base_t - basis_total_t(sc.summary, basis)
        cost = float(lv.get("annual_cost_change") or 0)
        rows.append({"name": lv["name"], "saved_t": saved, "saved_pct": saved / base_t * 100 if base_t else 0.0,
                     "annual_cost_change": cost,
                     "cost_per_tonne": (cost / saved) if saved > 1e-9 and cost else None})
    merged: dict = {}
    for lv in levers:
        for k, v in lv["levers"].items():
            if k == "electrify":
                merged.setdefault("_multi", []).append(v)
            elif k in ("efficiency_pct", "renewable_pct", "refrigerant_pct"):
                merged[k] = 100 - (100 - float(merged.get(k, 0))) * (100 - float(v or 0)) / 100
    combo_inputs = apply_levers(inputs, {k: v for k, v in merged.items() if k != "_multi"})
    for el in merged.get("_multi", []):
        combo_inputs = apply_levers(combo_inputs, {"electrify": el})
    com = calc.calculate_inventory(combo_inputs, gwp)
    saved_all = base_t - basis_total_t(com.summary, basis)
    return {"baseline_t": base_t, "levers": rows, "combined_saved_t": saved_all,
            "combined_pct": saved_all / base_t * 100 if base_t else 0.0, "after_t": base_t - saved_all, "basis": basis}


# ------------------------------------------------------------------ 2 and 3. tracking and targets
def trend_table(records: list[dict], base_year: int) -> list[dict]:
    """records: [{year, scope1_t, scope2_t}]. Adds total, % vs base year and % vs previous year."""
    rows = sorted((dict(r) for r in records if r.get("year") not in (None, "")), key=lambda r: int(r["year"]))
    base = next((r for r in rows if int(r["year"]) == int(base_year)), None)
    base_total = (float(base.get("scope1_t") or 0) + float(base.get("scope2_t") or 0)) if base else None
    prev = None
    for r in rows:
        r["total_t"] = float(r.get("scope1_t") or 0) + float(r.get("scope2_t") or 0)
        r["vs_base_pct"] = ((r["total_t"] - base_total) / base_total * 100) if base_total else None
        r["vs_prev_pct"] = ((r["total_t"] - prev) / prev * 100) if prev else None
        prev = r["total_t"]
    return rows


def target_path(base_year: int, base_total_t: float, target_year: int, reduction_pct: float) -> dict[int, float]:
    """Straight-line path from the base year to the target year (allowed emissions per year)."""
    if target_year <= base_year:
        raise ValueError("Target year must be after the base year.")
    end = base_total_t * (1 - reduction_pct / 100)
    n = target_year - base_year
    return {base_year + i: base_total_t + (end - base_total_t) * i / n for i in range(n + 1)}


def target_status(records: list[dict], base_year: int, target_year: int, reduction_pct: float) -> dict:
    rows = trend_table(records, base_year)
    base = next((r for r in rows if int(r["year"]) == int(base_year)), None)
    if not base or not base["total_t"]:
        return {"status": "no_base", "message": "Add a row for the base year with emissions above zero."}
    path = target_path(int(base_year), base["total_t"], int(target_year), float(reduction_pct))
    latest = [r for r in rows if int(r["year"]) > int(base_year)]
    if not latest:
        return {"status": "no_data", "message": "Add at least one year after the base year.", "path": path}
    last = latest[-1]
    y = int(last["year"])
    allowed = path.get(y)
    if allowed is None:
        return {"status": "outside", "message": f"{y} is after the target year.", "path": path}
    gap = last["total_t"] - allowed
    return {"status": "on_track" if gap <= 0 else "off_track", "year": y, "actual_t": last["total_t"], "allowed_t": allowed,
            "gap_t": gap, "path": path,
            "message": (f"{y}: {last['total_t']:,.1f} t against a path of {allowed:,.1f} t. "
                        + ("On track." if gap <= 0 else f"Off track by {gap:,.1f} t."))}


# ------------------------------------------------------------------ 4. uncertainty
def uncertainty_range(inputs: dict, gwp: str) -> dict:
    """Low and high Scope 1 fuel emissions from the IPCC CO2-factor ranges in data/uncertainty.csv.
    Only fuel rows with a published range are included; everything else has no range and is reported as such."""
    d = calc.load_data()
    unc = {r["fuel_id"]: r for r in _read("uncertainty.csv")}
    central = low = high = 0.0
    covered = 0.0
    all_s1 = 0.0
    n_cov = n_all = 0
    for sec in ("stationary", "mobile"):
        for r in inputs.get(sec) or []:
            if calc._blank(r.get("amount")):
                continue
            try:
                ln = calc.calc_fuel(d, r["fuel_id"], r["amount"], r["unit"], gwp, r.get("label") or "")
            except (calc.InputError, calc.MissingFactorError, KeyError, Exception):
                continue
            n_all += 1
            all_s1 += ln.co2e_kg
            u = unc.get(r["fuel_id"])
            if u:
                n_cov += 1
                covered += ln.co2e_kg
                lo, hi = float(u["co2_low_pct"]) / 100, float(u["co2_high_pct"]) / 100
                co2 = ln.co2_kg + ln.biogenic_co2_kg
                central += ln.co2e_kg
                low += ln.co2e_kg - co2 * lo
                high += ln.co2e_kg + co2 * hi
    return {"covered_central_t": central / 1000, "low_t": low / 1000, "high_t": high / 1000,
            "fuel_rows": n_all, "rows_with_range": n_cov,
            "share_of_fuel_emissions_covered": (covered / all_s1) if all_s1 else 0.0,
            "note": "Only the CO2 emission-factor range of rows using IPCC defaults. Ranges are added together (fully correlated), so the true range is narrower."}


# ------------------------------------------------------------------ 5. refrigerant mass balance
def refrigerant_leak_kg(opening_stock_kg=0.0, purchased_kg=0.0, recovered_kg=0.0, closing_stock_kg=0.0, installed_new_kg=0.0) -> float:
    """Mass balance: emissions = opening stock + purchases - recovered or disposed - closing stock - charge put into new equipment."""
    leak = float(opening_stock_kg) + float(purchased_kg) - float(recovered_kg) - float(closing_stock_kg) - float(installed_new_kg)
    if leak < -1e-9:
        raise calc.InputError("The balance is negative: more gas left the books than came in. Check the numbers.")
    return max(leak, 0.0)


# ------------------------------------------------------------------ 6. grid comparison and map
def region_g_per_kwh(d: calc.Data, region_id: str, gwp: str) -> float:
    return calc.calc_electricity_location(d, region_id, 1000, gwp).co2e_kg  # kg per 1,000 kWh = g per kWh


def headline_region(d: calc.Data, country: str):
    """The one grid row that stands for a whole country: a national-average row, or the only row. None if unclear."""
    rows = [(k, r) for k, r in d.grid.items() if r["country"] == country]
    if len(rows) == 1:
        return rows[0][0]
    for k, r in rows:
        if "national average" in r["region_name"].lower() or k in ("US-AVG", "CA-CAN"):
            return k
    return None


def compare_regions(d: calc.Data, region_ids: list[str], kwh: float, gwp: str) -> list[dict]:
    world = float(reference_value("WORLD_GRID_2025")["value"])
    out = []
    for rid in region_ids:
        g = region_g_per_kwh(d, rid, gwp)
        r = d.grid[rid]
        out.append({"region_id": rid, "region": r["region_name"], "country": r["country"], "year": r["year"],
                    "g_per_kwh": g, "t_co2e": g * kwh / 1e6, "vs_world_pct": (g - world) / world * 100,
                    "source": r["source"], "note": "Lifecycle basis" if str(r.get("notes", "")).startswith("Lifecycle") else ""})
    return out


def map_table(d: calc.Data, gwp: str) -> list[dict]:
    out = []
    for c, info in d.countries.items():
        if info["region_group"] in ("Default table", "EU aggregate"):
            continue
        rid = headline_region(d, c)
        if rid:
            out.append({"country_code": c, "country": info["country_name"], "region_id": rid, "g_per_kwh": region_g_per_kwh(d, rid, gwp),
                        "year": d.grid[rid]["year"], "source": d.grid[rid]["source"]})
    return out


# ------------------------------------------------------------------ 7. equivalents
def equivalents(t_co2e: float) -> list[dict]:
    keys = [("EQ_VEHICLE_T_PER_YEAR", "gasoline passenger cars driven for a year (US average)"),
            ("EQ_HOME_ELEC_T_PER_YEAR", "US homes' electricity use for a year"),
            ("EQ_TREE_SEEDLING_T", "urban tree seedlings grown for 10 years"),
            ("EQ_GASOLINE_T_PER_GAL", "gallons of gasoline burned")]
    out = []
    for k, label in keys:
        r = reference_value(k)
        out.append({"label": label, "value": t_co2e / float(r["value"]), "source": r["source"], "url": r["source_url"], "note": r["notes"]})
    return out


# ------------------------------------------------------------------ 8. bulk upload and multi-site
COLUMNS = ["site", "country", "type", "item", "amount", "unit", "label", "re_kwh", "use_residual_mix"]
TYPES = ("stationary", "mobile", "refrigerant", "electricity", "steam")


def _norm(s) -> str:
    return " ".join(str(s or "").strip().lower().split())


def _find(rows: dict, key: str, name_field: str):
    k = _norm(key)
    for rid, r in rows.items():
        if _norm(rid) == k or _norm(r.get(name_field)) == k:
            return rid
    return None


def rows_to_sites(records: list[dict], d: calc.Data | None = None) -> tuple[dict, list[tuple]]:
    """Turn long-format rows into {site: {'country', 'inputs'}} plus a list of (row number, message) problems.
    Item can be an id or the name shown in the app. A bad row is reported and skipped, never guessed."""
    d = d or calc.load_data()
    sites: dict = {}
    problems: list = []
    for n, rec in enumerate(records, start=1):
        if all(_norm(v) == "" for v in rec.values()):
            continue
        site = str(rec.get("site") or "Site 1").strip() or "Site 1"
        country = str(rec.get("country") or "").strip().upper()
        typ = _norm(rec.get("type"))
        if country not in d.countries:
            problems.append((n, f"Unknown country code '{rec.get('country')}'. Use the 2-letter code, for example DE or IN."))
            continue
        if typ not in TYPES:
            problems.append((n, f"Type must be one of {', '.join(TYPES)}."))
            continue
        s = sites.setdefault(site, {"country": country, "inputs": {"country": country}})
        if s["country"] != country:
            problems.append((n, f"Site '{site}' already uses country {s['country']}. Use a different site name for {country}."))
            continue
        inp = s["inputs"]
        item, label = rec.get("item"), str(rec.get("label") or "")
        amount, unit = rec.get("amount"), str(rec.get("unit") or "").strip()
        try:
            if typ in ("stationary", "mobile"):
                tab = fuel_table_for(d, country)
                pool = {k: f for k, f in d.fuels.items() if f["country"] == tab and f["combustion_type"] == typ}
                fid = _find(pool, str(item), "fuel_name")
                if not fid:
                    problems.append((n, f"Fuel '{item}' not found for {country} ({typ}). Use the fuel name or id shown in the app."))
                    continue
                inp.setdefault(typ, []).append({"label": label, "fuel_id": fid, "amount": amount, "unit": unit or pool[fid]["unit"]})
            elif typ == "refrigerant":
                pool = {k: g for k, g in d.gwp.items() if g["kind"] in ("refrigerant", "blend", "ods")}
                gid = _find(pool, str(item), "gas_name")
                if not gid:
                    problems.append((n, f"Refrigerant '{item}' not found."))
                    continue
                inp.setdefault("refrigerants", []).append({"label": label, "gas_id": gid, "amount": amount, "unit": unit or "kg"})
            elif typ == "electricity":
                pool = {k: r for k, r in d.grid.items() if r["country"] == country}
                rid = _find(pool, str(item), "region_name") if _norm(item) else headline_region(d, country)
                if not rid:
                    problems.append((n, f"Grid region '{item}' not found for {country}, or the country has several regions: name one."))
                    continue
                inp.setdefault("electricity", []).append({
                    "label": label, "region_id": rid, "kwh": amount,
                    "re_kwh": rec.get("re_kwh") if not calc._blank(rec.get("re_kwh")) else 0.0,
                    "use_residual_mix": str(rec.get("use_residual_mix")).strip().lower() in ("1", "true", "yes", "y")})
            elif typ == "steam":
                inp.setdefault("steam", []).append({"label": label, "amount": amount, "unit": unit or "GJ",
                                                    "factor_id": str(item).strip() if _norm(item) else None})
        except Exception as exc:  # a malformed row must never stop the others
            problems.append((n, str(exc)))
    sites = {k: v for k, v in sites.items() if len(v["inputs"]) > 1}  # drop sites where every row failed
    return sites, problems


def calc_sites(sites: dict, gwp: str) -> dict:
    """Run every site with its own country and add them up."""
    per, total = [], {"scope1_t": 0.0, "scope2_location_t": 0.0, "scope2_market_t": 0.0, "biogenic_co2_t": 0.0}
    errors = []
    for name, s in sites.items():
        inv = calc.calculate_inventory(s["inputs"], gwp)
        sm = inv.summary
        per.append({"site": name, "country": s["country"], "scope1_t": sm["scope1_t"], "scope2_location_t": sm["scope2_location_t"],
                    "scope2_market_t": sm["scope2_market_t"], "biogenic_co2_t": sm["biogenic_co2_t"], "lines": len(inv.lines)})
        for k in total:
            total[k] += sm[k]
        errors += [(name,) + e for e in inv.errors]
    return {"per_site": per, "total": total, "errors": errors}


# Illustrative sector templates: the ROWS are typical for the sector; the AMOUNTS are placeholders to overwrite.
TEMPLATES = {
    "Office": [("electricity", "", 120000, "kWh", "Office electricity"), ("stationary", "Natural gas", 800, "GJ", "Heating"),
               ("refrigerant", "R-410A", 1, "kg", "Air-conditioning top-up"), ("mobile", "Gas/diesel oil", 20, "GJ", "Pool vehicles")],
    "Factory": [("electricity", "", 2000000, "kWh", "Plant electricity"), ("stationary", "Natural gas", 20000, "GJ", "Process heat and boilers"),
                ("stationary", "Gas/diesel oil", 500, "GJ", "Back-up generators"), ("refrigerant", "R-410A", 5, "kg", "Cooling"),
                ("mobile", "Gas/diesel oil", 300, "GJ", "Forklifts and site vehicles")],
    "Warehouse": [("electricity", "", 400000, "kWh", "Lighting and racking"), ("stationary", "Natural gas", 3000, "GJ", "Space heating"),
                  ("mobile", "Gas/diesel oil", 800, "GJ", "Delivery fleet"), ("refrigerant", "R-410A", 3, "kg", "Cold store")],
    "Farm": [("electricity", "", 60000, "kWh", "Pumps and sheds"), ("mobile", "Gas/diesel oil", 600, "GJ", "Tractors and machinery"),
             ("stationary", "Liquefied petroleum gas (LPG)", 150, "GJ", "Heating and drying"), ("refrigerant", "R-410A", 1, "kg", "Cooling")],
    "School": [("electricity", "", 250000, "kWh", "Buildings"), ("stationary", "Natural gas", 2500, "GJ", "Heating"),
               ("mobile", "Gas/diesel oil", 60, "GJ", "School buses"), ("refrigerant", "R-410A", 1, "kg", "Air-conditioning")],
}


def template_records(sector: str, site: str, country: str) -> list[dict]:
    """Long-format rows for one sector. Fuel names are matched to the country's table when loaded (IPCC names differ slightly),
    so rows whose fuel is missing for that country are dropped here rather than failing later."""
    d = calc.load_data()
    tab = fuel_table_for(d, country)
    out = []
    for typ, item, amount, unit, label in TEMPLATES[sector]:
        if typ in ("stationary", "mobile"):
            pool = {k: f for k, f in d.fuels.items() if f["country"] == tab and f["combustion_type"] == typ}
            want = _norm(item)
            hit = next((f for f in pool.values() if want in _norm(f["fuel_name"]) and f["unit"] in ("GJ", unit)), None)
            if not hit:
                continue
            item, unit = hit["fuel_name"], hit["unit"]
            amount = amount if unit == "GJ" else amount / 1000
        out.append({"site": site, "country": country, "type": typ, "item": item, "amount": amount, "unit": unit,
                    "label": label, "re_kwh": 0, "use_residual_mix": False})
    return out


# ------------------------------------------------------------------ 9. offsets, biogenic and disclosure data sheet
def disclosure_sheet(summary: dict, gwp: str, meta: dict, offsets_t: float = 0.0, recs_mwh: float = 0.0) -> list[dict]:
    """Data points for a GHG Protocol / ESRS E1 style emissions table. Biogenic CO2, offsets and certificates are separate lines
    and are never netted off the gross figures."""
    return [
        {"item": "Gross Scope 1 GHG emissions (tCO2e)", "value": summary["scope1_t"], "note": "Excludes biogenic CO2 and ozone-depleting substances"},
        {"item": "Gross Scope 2, location-based (tCO2e)", "value": summary["scope2_location_t"], "note": "Average grid factor"},
        {"item": "Gross Scope 2, market-based (tCO2e)", "value": summary["scope2_market_t"], "note": "Contracts, certificates and residual mix"},
        {"item": "Biogenic CO2 from biomass combustion (tCO2), reported separately", "value": summary["biogenic_co2_t"], "note": "Not in any scope total"},
        {"item": "Ozone-depleting substances (tCO2e), reported separately", "value": summary["ods_separate_t"], "note": "Montreal Protocol gases"},
        {"item": "Carbon credits / offsets retired (tCO2e), reported separately", "value": float(offsets_t), "note": "Entered by you; never subtracted from gross emissions"},
        {"item": "Energy attribute certificates (MWh), reported separately", "value": float(recs_mwh), "note": "Entered by you; already reflected only through the market-based Scope 2 inputs"},
        {"item": "GWP values used", "value": gwp, "note": "100-year"},
        {"item": "Reporting year / base year", "value": f"{meta.get('year', '')} / {meta.get('base_year', '')}", "note": "From the sidebar"},
        {"item": "Organisational boundary / consolidation approach", "value": meta.get("boundary", ""), "note": "From the sidebar"},
    ]


# ------------------------------------------------------------------ 10. audit trail
def data_fingerprint() -> list[dict]:
    """SHA-256 of every data file, so a verifier can prove which factor tables produced a result."""
    out = []
    for p in sorted(DATA.glob("*.csv")):
        out.append({"file": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "rows": max(sum(1 for _ in open(p, encoding="utf-8")) - 1, 0)})
    return out


def audit_log(inv: calc.Inventory, inputs: dict, meta: dict, scope3=None, scope3_inputs=None) -> dict:
    out = {
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "gwp_version": inv.gwp_version, "meta": meta, "country": inputs.get("country"),
        "data_files": data_fingerprint(),
        "lines": [{"basis": l.basis, "type": l.line_type, "activity": l.activity, "label": l.label, "amount": l.amount, "unit": l.unit,
                   "co2e_kg": l.co2e_kg, "co2_kg": l.co2_kg, "ch4_kg": l.ch4_kg, "n2o_kg": l.n2o_kg, "fgas_co2e_kg": l.fgas_co2e_kg,
                   "other_co2e_kg": l.other_co2e_kg, "biogenic_co2_kg": l.biogenic_co2_kg,
                   "factor": l.factor_note, "source": l.source, "source_url": l.source_url, "warnings": l.warnings} for l in inv.lines],
        "errors": [{"section": s, "row": r, "message": m} for s, r, m in inv.errors],
        "inputs": inputs,
    }
    if scope3 is not None and scope3.lines:
        out["scope3"] = {
            "total_t": scope3.summary["total_t"], "coverage": {str(k): v for k, v in scope3.summary["coverage"].items()},
            "lines": [{"category": l.category, "method": l.method, "activity": l.activity, "label": l.label, "amount": l.amount, "unit": l.unit,
                       "co2e_kg": l.co2e_kg, "data_quality": l.dq, "factor_id": l.factor_id, "factor": l.factor_note, "source": l.source,
                       "source_url": l.source_url, "warnings": l.warnings} for l in scope3.lines],
            "errors": [{"section": s, "row": r, "message": m} for s, r, m in scope3.errors], "inputs": scope3_inputs}
    return out
