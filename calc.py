"""Calculation engine for the Scope 1 and Scope 2 GHG calculator.

Rules this file follows:
  * No emission factor, GWP value or unit conversion is typed into the code.
    Everything is read from the CSV files in data/, each row with its source.
  * If a needed factor is blank, the calculation stops with MissingFactorError.
  * Emissions = activity amount x emission factor, then each gas is converted to
    CO2e with the chosen GWP version (AR5 or AR6, 100-year).
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import units as U

DATA_DIR = Path(__file__).parent / "data"
ENERGY_UNITS = {"mmbtu", "therm", "gj"}  # energy units accepted for fuels with per-mmBtu factors
GWP_VERSIONS = ("AR5", "AR6")


class MissingFactorError(ValueError):
    """A needed emission factor or GWP value is blank in the data files."""


class InputError(ValueError):
    """The user's input is not valid (for example a negative amount)."""


# --------------------------------------------------------------------------- data

def _num(text):
    text = (text or "").strip()
    return float(text) if text != "" else None


def _read(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@dataclass
class Data:
    gwp: dict
    fuels: dict
    grid: dict
    purchased: dict
    standards: list
    data_dir: str
    vehicles: dict = field(default_factory=dict)        # (vehicle_id, model_year) -> row
    vehicle_types: dict = field(default_factory=dict)   # vehicle_id -> vehicle_type name
    countries: dict = field(default_factory=dict)       # country_code -> {country_name, region_group}
    vehicle_country: dict = field(default_factory=dict) # vehicle_id -> country_code
    residual: dict = field(default_factory=dict)        # country_code -> residual mix row (AIB)


@lru_cache(maxsize=4)
def _load(data_dir: str) -> Data:
    p = Path(data_dir)
    gwp = {r["gas_id"]: {**r, "gwp_ar5": _num(r["gwp_ar5"]), "gwp_ar6": _num(r["gwp_ar6"])}
           for r in _read(p / "gwp_values.csv")}
    num_fuel = ["heat_content_mmbtu_per_unit", "co2_kg_per_mmbtu", "ch4_g_per_mmbtu",
                "n2o_g_per_mmbtu", "co2_kg_per_unit", "ch4_g_per_unit", "n2o_g_per_unit", "co2e_other_kg_per_unit"]
    fuels = {}
    for r in _read(p / "fuel_factors.csv"):
        for k in num_fuel:
            r[k] = _num(r.get(k, ""))
        r["biogenic"] = r["biogenic"].strip().upper() == "TRUE"
        fuels[r["fuel_id"]] = r
    grid = {}
    for r in _read(p / "grid_electricity_factors.csv"):
        for k in ["co2", "ch4", "n2o", "co2e_published"]:
            r[k] = _num(r[k])
        grid[r["region_id"]] = r
    purchased = {}
    for r in _read(p / "purchased_energy_factors.csv"):
        for k in ["co2_kg_per_unit", "ch4_g_per_unit", "n2o_g_per_unit", "co2e_other_kg_per_unit"]:
            r[k] = _num(r.get(k, ""))
        purchased[(r["factor_id"], r.get("country") or "US")] = r
    standards = _read(p / "standards_map.csv")
    vehicles, vehicle_types, vehicle_country = {}, {}, {}
    veh_file = p / "vehicle_ch4_n2o_factors.csv"
    if veh_file.exists():
        for r in _read(veh_file):
            r["model_year"] = int(r["model_year"])
            r["ch4_g_per_mile"] = _num(r["ch4_g_per_mile"])
            r["n2o_g_per_mile"] = _num(r["n2o_g_per_mile"])
            vehicles[(r["vehicle_id"], r["model_year"])] = r
            vehicle_types[r["vehicle_id"]] = r["vehicle_type"]
            vehicle_country[r["vehicle_id"]] = r.get("country") or "US"
    countries = {}
    cfile = p / "countries.csv"
    if cfile.exists():
        countries = {r["country_code"]: r for r in _read(cfile)}
    residual = {}
    rfile = p / "residual_mix_factors.csv"
    if rfile.exists():
        for r in _read(rfile):
            r["co2_g_per_kwh"] = _num(r["co2_g_per_kwh"])
            residual[r["country"]] = r
    return Data(gwp, fuels, grid, purchased, standards, str(p), vehicles, vehicle_types, countries, vehicle_country, residual)


def load_data(data_dir=None) -> Data:
    return _load(str(data_dir or DATA_DIR))


def gwp_value(d: Data, gas_id: str, version: str) -> float:
    version = version.upper()
    if version not in GWP_VERSIONS:
        raise InputError(f"GWP version must be one of {GWP_VERSIONS}.")
    if gas_id not in d.gwp:
        raise MissingFactorError(f"No GWP value for '{gas_id}'.")
    value = d.gwp[gas_id]["gwp_ar5" if version == "AR5" else "gwp_ar6"]
    if value is None:
        raise MissingFactorError(f"GWP ({version}) for '{gas_id}' is blank in gwp_values.csv.")
    return value


# --------------------------------------------------------------------------- results

@dataclass
class Line:
    basis: str          # scope1 | scope2_location | scope2_market
    line_type: str      # scope1_stationary | scope1_mobile | scope1_fugitive | scope2_location | scope2_market | scope2_steam
    category: str
    activity: str
    label: str
    amount: float
    unit: str
    co2_kg: float = 0.0
    ch4_kg: float = 0.0
    n2o_kg: float = 0.0
    fgas_co2e_kg: float = 0.0     # refrigerants, SF6, NF3 (already in CO2e)
    other_co2e_kg: float = 0.0    # CO2e where no gas-by-gas split is available
    biogenic_co2_kg: float = 0.0  # reported separately, not in the scope total
    co2e_kg: float = 0.0
    factor_note: str = ""
    source: str = ""
    source_url: str = ""
    warnings: list = field(default_factory=list)

    @property
    def co2e_t(self) -> float:
        return self.co2e_kg / 1000.0


def _check_amount(amount, name="Amount"):
    if amount is None or amount != amount:
        raise InputError(f"{name} is empty.")
    if amount < 0:
        raise InputError(f"{name} cannot be negative.")


def _total(d, v, co2, ch4, n2o):
    return (co2 + ch4 * gwp_value(d, "CH4", v) + n2o * gwp_value(d, "N2O", v))


# --------------------------------------------------------------------------- Scope 1

def calc_fuel(d: Data, fuel_id: str, amount: float, unit: str, gwp_version: str, label: str = "") -> Line:
    """Scope 1 fuel burned in equipment (stationary) or vehicles (mobile)."""
    _check_amount(amount)
    if fuel_id not in d.fuels:
        raise MissingFactorError(f"Unknown fuel '{fuel_id}'.")
    f = d.fuels[fuel_id]
    warnings: list[str] = []
    u = U.norm(unit)
    other_pub = 0.0

    native_energy = U.norm(f["unit"]) in (ENERGY_UNITS | {"kwh", "mwh"})
    if u in ENERGY_UNITS and not native_energy:
        need = [f["co2_kg_per_mmbtu"], f["ch4_g_per_mmbtu"], f["n2o_g_per_mmbtu"]]
        if any(x is None for x in need):
            raise MissingFactorError(f"{f['fuel_name']} has no per-mmBtu factors: enter it in {f['unit']}.")
        mmbtu = U.convert(amount, unit, "mmbtu")
        co2 = mmbtu * f["co2_kg_per_mmbtu"]
        ch4_g = mmbtu * f["ch4_g_per_mmbtu"]
        n2o_g = mmbtu * f["n2o_g_per_mmbtu"]
        note = (f"{f['co2_kg_per_mmbtu']} kg CO2/mmBtu; {f['ch4_g_per_mmbtu']} g CH4/mmBtu; "
                f"{f['n2o_g_per_mmbtu']} g N2O/mmBtu")
    else:
        qty = U.convert(amount, unit, f["unit"])
        if f["co2_kg_per_unit"] is None:
            raise MissingFactorError(f"CO2 factor for {f['fuel_name']} is blank.")
        co2 = qty * f["co2_kg_per_unit"]
        ch4_pu, n2o_pu = f["ch4_g_per_unit"], f["n2o_g_per_unit"]
        if f.get("co2e_other_kg_per_unit") is not None:
            other_pub = qty * f["co2e_other_kg_per_unit"]
            ch4_pu = n2o_pu = 0.0
            warnings.append("Published as CO2e (the source's own GWPs, no gas split): this does not change with the GWP version." if not f["co2_kg_per_unit"] else
                            "CH4 and N2O are included as published CO2e (the source's own GWPs) and do not change with the GWP version.")
        heat = f["heat_content_mmbtu_per_unit"]
        if ch4_pu is None and heat is not None and f["ch4_g_per_mmbtu"] is not None:
            ch4_pu = heat * f["ch4_g_per_mmbtu"]
        if n2o_pu is None and heat is not None and f["n2o_g_per_mmbtu"] is not None:
            n2o_pu = heat * f["n2o_g_per_mmbtu"]
        if ch4_pu is None or n2o_pu is None:
            warnings.append("CO2 only here: no CH4 and N2O factor is loaded for this fuel. For road vehicles with a vehicle miles table, add the miles; otherwise enter your own factors.")
            ch4_pu = ch4_pu or 0.0
            n2o_pu = n2o_pu or 0.0
        ch4_g, n2o_g = qty * ch4_pu, qty * n2o_pu
        note = f"{f['co2_kg_per_unit']} kg CO2/{f['unit']}; {ch4_pu:.4g} g CH4/{f['unit']}; {n2o_pu:.4g} g N2O/{f['unit']}"

    ch4_kg, n2o_kg = ch4_g / 1000.0, n2o_g / 1000.0
    biogenic = 0.0
    if f["biogenic"]:
        biogenic, co2 = co2, 0.0
        warnings.append("Biogenic fuel: CO2 is reported separately and is not in the Scope 1 total.")
    stationary = f["combustion_type"] == "stationary"
    return Line(
        basis="scope1",
        line_type="scope1_stationary" if stationary else "scope1_mobile",
        category="Stationary combustion" if stationary else "Mobile combustion",
        activity=f["fuel_name"], label=label, amount=amount, unit=unit,
        co2_kg=co2, ch4_kg=ch4_kg, n2o_kg=n2o_kg, biogenic_co2_kg=biogenic, other_co2e_kg=other_pub,
        co2e_kg=_total(d, gwp_version, co2, ch4_kg, n2o_kg) + other_pub,
        factor_note=note, source=f"{f['source']}, {f['source_table']}", source_url=f["source_url"],
        warnings=warnings,
    )


def calc_refrigerant(d: Data, gas_id: str, amount: float, unit: str, gwp_version: str, label: str = "") -> Line:
    """Scope 1 fugitive emissions: refrigerant (or SF6/NF3) leaked to the air."""
    _check_amount(amount)
    if gas_id not in d.gwp or d.gwp[gas_id]["kind"] not in ("refrigerant", "blend", "ods"):
        raise MissingFactorError(f"'{gas_id}' is not a refrigerant in gwp_values.csv.")
    g = d.gwp[gas_id]
    kg = U.convert(amount, unit, "kg")
    gwp = gwp_value(d, gas_id, gwp_version)
    warnings = []
    if g["status"] == "MIXED" and gwp_version.upper() == "AR6":
        warnings.append("AR6 value for this blend is calculated by this project from the standard blend mix. Check your supplier's data sheet.")
    if g["kind"] == "ods":
        warnings.append("Ozone-depleting substance (Montreal Protocol): reported separately and not added to the Scope 1 total.")
        return Line(
            basis="ods_separate", line_type="scope1_fugitive", category="Ozone-depleting substances (reported separately)",
            activity=g["gas_name"], label=label, amount=amount, unit=unit,
            fgas_co2e_kg=kg * gwp, co2e_kg=kg * gwp,
            factor_note=f"GWP {gwp:g} ({gwp_version.upper()}, 100-year) x kg leaked",
            source=g["source"], source_url=g["source_url"], warnings=warnings,
        )
    return Line(
        basis="scope1", line_type="scope1_fugitive", category="Fugitive emissions (refrigerants)",
        activity=g["gas_name"], label=label, amount=amount, unit=unit,
        fgas_co2e_kg=kg * gwp, co2e_kg=kg * gwp,
        factor_note=f"GWP {gwp:g} ({gwp_version.upper()}, 100-year) x kg leaked",
        source=g["source"], source_url=g["source_url"], warnings=warnings,
    )


def vehicle_years(d: Data, vehicle_id: str) -> list[int]:
    return sorted(y for (vid, y) in d.vehicles if vid == vehicle_id)


def calc_vehicle_miles(d: Data, vehicle_id, model_year, miles, gwp_version: str, label: str = "",
                       use_latest: bool = False, ch4_g_per_mile=None, n2o_g_per_mile=None) -> Line:
    """Scope 1 CH4 and N2O from road vehicles, from miles driven.

    CO2 is NOT calculated here: it comes from the fuel burned (see calc_fuel), so
    enter the fuel in the vehicle fuel table as well. Factors are g per vehicle-mile.
    You can type your own factors instead of using the table.
    """
    _check_amount(miles, "Miles")
    custom = [ch4_g_per_mile, n2o_g_per_mile]
    if any(x is not None for x in custom):
        if any(x is None for x in custom):
            raise InputError("Enter both CH4 and N2O factors (g per mile), or leave both blank.")
        if min(custom) < 0:
            raise InputError("Factors cannot be negative.")
        ch4_pm, n2o_pm = float(ch4_g_per_mile), float(n2o_g_per_mile)
        name = d.vehicle_types.get(vehicle_id, "Vehicle")
        source, url, warnings = "Factors entered by the user", "", ["Factors entered by the user: check the source."]
        tag = "your factors"
    else:
        if vehicle_id not in d.vehicle_types:
            raise MissingFactorError(f"Unknown vehicle type '{vehicle_id}'.")
        if model_year is None or model_year != model_year:
            raise InputError("Enter the model year, or enter your own factors.")
        year = int(model_year)
        years = vehicle_years(d, vehicle_id)
        warnings = []
        used_year = year
        if (vehicle_id, year) not in d.vehicles:
            if use_latest and year > years[-1]:
                used_year = years[-1]
                warnings.append(f"Model year {year} is newer than the table. The {used_year} factors were used.")
            else:
                raise MissingFactorError(
                    f"No CH4 and N2O factor for {d.vehicle_types[vehicle_id]}, model year {year}. "
                    f"The table covers {years[0]} to {years[-1]}. Tick 'use the latest table year for newer vehicles', "
                    f"add the row to data/vehicle_ch4_n2o_factors.csv, or enter your own factors.")
        row = d.vehicles[(vehicle_id, used_year)]
        if row["ch4_g_per_mile"] is None or row["n2o_g_per_mile"] is None:
            raise MissingFactorError(f"Factor is blank for {row['vehicle_type']} {used_year}.")
        ch4_pm, n2o_pm = row["ch4_g_per_mile"], row["n2o_g_per_mile"]
        name = row["vehicle_type"]
        source, url = f"{row['source']}, {row['source_table']}", row["source_url"]
        tag = f"model year {used_year}"
    ch4_kg, n2o_kg = miles * ch4_pm / 1000.0, miles * n2o_pm / 1000.0
    return Line(
        basis="scope1", line_type="scope1_mobile", category="Mobile combustion",
        activity=f"{name}: CH4 and N2O ({tag})", label=label, amount=miles, unit="miles",
        ch4_kg=ch4_kg, n2o_kg=n2o_kg, co2e_kg=_total(d, gwp_version, 0.0, ch4_kg, n2o_kg),
        factor_note=f"{ch4_pm:g} g CH4/mile; {n2o_pm:g} g N2O/mile. CO2 comes from the fuel entered in the vehicle fuel table.",
        source=source, source_url=url, warnings=warnings,
    )


# --------------------------------------------------------------------------- Scope 2

def calc_electricity_location(d: Data, region_id: str, kwh: float, gwp_version: str, label: str = "") -> Line:
    """Scope 2 location-based: average grid emission factor for the region."""
    _check_amount(kwh, "kWh")
    if region_id not in d.grid:
        raise MissingFactorError(f"Unknown grid region '{region_id}'.")
    r = d.grid[region_id]
    warnings = []
    mwh = U.convert(kwh, "kWh", "MWh")
    if r["native_unit"] == "lb/MWh" and r["co2"] is not None:
        lb_kg = U.factor("lb", "kg")
        co2, ch4, n2o = mwh * r["co2"] * lb_kg, mwh * r["ch4"] * lb_kg, mwh * r["n2o"] * lb_kg
        line = Line(
            basis="scope2_location", line_type="scope2_location", category="Purchased electricity",
            activity=r["region_name"], label=label, amount=kwh, unit="kWh",
            co2_kg=co2, ch4_kg=ch4, n2o_kg=n2o, co2e_kg=_total(d, gwp_version, co2, ch4, n2o),
            factor_note=f"{r['co2']} lb CO2/MWh; {r['ch4']} lb CH4/MWh; {r['n2o']} lb N2O/MWh (data year {r['year']})",
        )
    elif r["co2e_published"] is not None and r["native_unit"] == "g/kWh":
        co2e = kwh * r["co2e_published"] / 1000.0
        if gwp_version.upper() == "AR6":
            warnings.append("This region's value is published as CO2e and is not recalculated for AR6.")
        warnings.append("Gas-by-gas split is not available for this region (CO2e only).")
        if r["status"] != "PUBLISHED":
            warnings.append(f"Source status: {r['status']}.")
        line = Line(
            basis="scope2_location", line_type="scope2_location", category="Purchased electricity",
            activity=r["region_name"], label=label, amount=kwh, unit="kWh",
            other_co2e_kg=co2e, co2e_kg=co2e,
            factor_note=f"{r['co2e_published']} g CO2e/kWh generation intensity (data year {r['year']})",
        )
    else:
        raise MissingFactorError(f"No usable factor for {r['region_name']}.")
    line.source = f"{r['source']}, {r['source_table']}"
    line.source_url = r["source_url"]
    line.warnings = warnings
    return line


def calc_electricity_market(d: Data, region_id: str, kwh: float, gwp_version: str, label: str = "",
                            re_kwh: float = 0.0, supplier_kwh: float = 0.0,
                            supplier_rate_kg_per_mwh: float | None = None,
                            residual_rate_kg_per_mwh: float | None = None,
                            use_residual_mix: bool = False) -> Line:
    """Scope 2 market-based, from what the organisation bought.

    * re_kwh: kWh covered by certificates or contracts that meet the Scope 2 Quality Criteria (counted as zero).
    * supplier_kwh at supplier_rate_kg_per_mwh: kWh with a supplier-specific rate.
    * Everything else uses the residual mix rate if given, otherwise the location-based factor (disclosed).
    """
    _check_amount(kwh, "kWh")
    re_kwh = re_kwh or 0.0
    supplier_kwh = supplier_kwh or 0.0
    _check_amount(re_kwh, "Certificate kWh")
    _check_amount(supplier_kwh, "Supplier-specific kWh")
    if re_kwh + supplier_kwh > kwh + 1e-9:
        raise InputError("Certificate kWh plus supplier-specific kWh is more than total kWh.")
    if supplier_kwh > 0 and supplier_rate_kg_per_mwh is None:
        raise InputError("Enter the supplier-specific rate (kg CO2e per MWh).")
    warnings = []
    co2e = 0.0
    parts = []
    if re_kwh > 0:
        warnings.append("Certificate kWh are counted as zero. Check they meet the Scope 2 Quality Criteria.")
        parts.append(f"{re_kwh:g} kWh certificates at 0")
    if supplier_kwh > 0:
        co2e += U.convert(supplier_kwh, "kWh", "MWh") * supplier_rate_kg_per_mwh
        parts.append(f"{supplier_kwh:g} kWh at {supplier_rate_kg_per_mwh:g} kg/MWh (supplier)")
    rest = kwh - re_kwh - supplier_kwh
    used_aib = False
    res_name = "residual mix"
    if rest > 1e-9 and residual_rate_kg_per_mwh is None and use_residual_mix:
        ctry = d.grid[region_id]["country"]
        rm = d.residual.get(ctry)
        if rm is None:
            warnings.append("No residual mix is loaded for this country, so the location-based factor is used.")
        elif rm["status"] != "PUBLISHED" or rm["co2_g_per_kwh"] is None:
            warnings.append("AIB publishes no usable residual mix for this country (listed NA), so the location-based factor is used. "
                            "Enter a rate from your supplier or regulator.")
        else:
            residual_rate_kg_per_mwh = rm["co2_g_per_kwh"]  # g/kWh equals kg/MWh
            if rm.get("basis", "co2") == "co2":
                warnings.append(f"AIB residual mix {rm['year']} counts direct CO2 only (no CH4, N2O or losses), so it may understate CO2e.")
            used_aib = True
            res_name = rm.get("short_name") or "residual mix"
    if rest > 1e-9:
        if residual_rate_kg_per_mwh is not None:
            co2e += U.convert(rest, "kWh", "MWh") * residual_rate_kg_per_mwh
            parts.append(f"{rest:g} kWh at {residual_rate_kg_per_mwh:g} kg/MWh (" + (res_name if used_aib else "residual mix") + ")")
        else:
            loc = calc_electricity_location(d, region_id, rest, gwp_version)
            co2e += loc.co2e_kg
            warnings.append("No residual mix rate entered: the location-based grid factor is used for the remaining kWh. Disclose this in your report.")
            parts.append(f"{rest:g} kWh at location-based grid factor")
    r = d.grid[region_id]
    return Line(
        basis="scope2_market", line_type="scope2_market", category="Purchased electricity",
        activity=r["region_name"], label=label, amount=kwh, unit="kWh",
        other_co2e_kg=co2e, co2e_kg=co2e, factor_note="; ".join(parts),
        source="User-entered supplier or residual mix data; grid fallback: " + r["source"],
        source_url=r["source_url"], warnings=warnings,
    )


def calc_steam(d: Data, amount: float, unit: str, gwp_version: str, label: str = "", country: str = "US",
               factor_id: str | None = None) -> list[Line]:
    """Purchased steam or heat. Returns a location-based and a market-based line (same default factor)."""
    _check_amount(amount)
    fid = factor_id or "STEAM_HEAT"
    pc = fuel_country(d, country)
    key = (fid, pc)
    if key not in d.purchased:
        if factor_id is None and any(c == pc for (_, c) in d.purchased):
            raise MissingFactorError(f"Choose a heat source for {country}: several defaults are loaded and none is a single default.")
        raise MissingFactorError(f"No default steam or heat factor is loaded for {country}. "
                                 "Enter your supplier's factor, or add a row to data/purchased_energy_factors.csv.")
    f = d.purchased[key]
    mmbtu = U.convert(amount, unit, f["unit"])  # converted to the factor's own unit (mmBtu or kWh)
    other_pub = mmbtu * f["co2e_other_kg_per_unit"] if f.get("co2e_other_kg_per_unit") is not None else 0.0
    co2 = mmbtu * f["co2_kg_per_unit"]
    ch4_kg = mmbtu * (f["ch4_g_per_unit"] or 0.0) / 1000.0
    n2o_kg = mmbtu * (f["n2o_g_per_unit"] or 0.0) / 1000.0
    co2e = _total(d, gwp_version, co2, ch4_kg, n2o_kg) + other_pub
    out = []
    for basis, ltype in (("scope2_location", "scope2_steam"), ("scope2_market", "scope2_steam")):
        w = [("Default EPA factor (natural gas boiler, 80% efficiency). " if country == "US" else "Default factor, not specific to your network. ")
             + "Use your supplier's factor if you have one."]
        if basis == "scope2_market":
            w.append("No supplier-specific factor entered: the default is used for the market-based result too.")
        out.append(Line(
            basis=basis, line_type=ltype, category="Purchased steam and heat", activity=f["name"],
            label=label, amount=amount, unit=unit, co2_kg=co2, ch4_kg=ch4_kg, n2o_kg=n2o_kg, other_co2e_kg=other_pub, co2e_kg=co2e,
            factor_note=(f"{f['co2_kg_per_unit']} kg CO2/{f['unit']} + {f['co2e_other_kg_per_unit']} kg CO2e (CH4, N2O, as published)/{f['unit']}"
                         if other_pub or f.get("co2e_other_kg_per_unit") is not None else
                         f"{f['co2_kg_per_unit']} kg CO2/{f['unit']}; {f['ch4_g_per_unit'] or 0} g CH4/{f['unit']}; {f['n2o_g_per_unit'] or 0} g N2O/{f['unit']}"),
            source=f"{f['source']}, {f['source_table']}", source_url=f["source_url"], warnings=w))
    return out


# --------------------------------------------------------------------------- inventory

@dataclass
class Inventory:
    lines: list
    errors: list           # (section, row number, message)
    gwp_version: str
    summary: dict


def summarize(lines: list[Line]) -> dict:
    def t(x):
        return x / 1000.0
    s1 = [l for l in lines if l.basis == "scope1"]
    s2l = [l for l in lines if l.basis == "scope2_location"]
    s2m = [l for l in lines if l.basis == "scope2_market"]
    ods = [l for l in lines if l.basis == "ods_separate"]
    by_cat: dict[str, float] = {}
    for l in s1 + s2l:
        by_cat[l.category] = by_cat.get(l.category, 0.0) + t(l.co2e_kg)

    return {
        "scope1_t": t(sum(l.co2e_kg for l in s1)),
        "scope2_location_t": t(sum(l.co2e_kg for l in s2l)),
        "scope2_market_t": t(sum(l.co2e_kg for l in s2m)),
        "biogenic_co2_t": t(sum(l.biogenic_co2_kg for l in lines if l.basis != "scope2_market")),
        "ods_separate_t": t(sum(l.co2e_kg for l in ods)),
        "by_category_t": by_cat,
        "scope1_gases_kg": {
            "CO2": sum(l.co2_kg for l in s1), "CH4": sum(l.ch4_kg for l in s1),
            "N2O": sum(l.n2o_kg for l in s1), "F-gases (CO2e)": sum(l.fgas_co2e_kg for l in s1),
            "No gas split (CO2e)": sum(l.other_co2e_kg for l in s1),
        },
        "scope2_location_gases_kg": {
            "CO2": sum(l.co2_kg for l in s2l), "CH4": sum(l.ch4_kg for l in s2l),
            "N2O": sum(l.n2o_kg for l in s2l), "No gas split (CO2e)": sum(l.other_co2e_kg for l in s2l),
        },
    }


def _blank(v):
    return v is None or (isinstance(v, float) and v != v) or v == ""


def calculate_inventory(inputs: dict, gwp_version: str = "AR6", data_dir=None) -> Inventory:
    """Turn the input tables into result lines.

    inputs keys (each a list of dict rows; empty rows are skipped):
      stationary:   label, fuel_id, amount, unit
      mobile:       label, fuel_id, amount, unit
      refrigerants: label, gas_id, amount, unit
      vehicles:     label, vehicle_id, model_year, miles, ch4_g_per_mile, n2o_g_per_mile, use_latest
      electricity:  label, region_id, kwh, re_kwh, supplier_kwh, supplier_rate, residual_rate
      steam:        label, amount, unit
    """
    d = load_data(data_dir)
    lines: list[Line] = []
    errors: list[tuple] = []

    def run(section, rows, fn):
        for i, row in enumerate(rows or [], start=1):
            # A row with no amount at all is an empty spare row, not an error.
            if _blank(row.get("amount")) and _blank(row.get("kwh")) and _blank(row.get("miles")):
                continue
            try:
                res = fn(row)
                lines.extend(res if isinstance(res, list) else [res])
            except (InputError, MissingFactorError, U.UnitError, KeyError) as exc:
                errors.append((section, i, str(exc)))

    for section in ("stationary", "mobile"):
        run(section, inputs.get(section), lambda r: calc_fuel(
            d, r.get("fuel_id"), r.get("amount"), r.get("unit"), gwp_version, r.get("label") or ""))
    run("refrigerants", inputs.get("refrigerants"), lambda r: calc_refrigerant(
        d, r.get("gas_id"), r.get("amount"), r.get("unit") or "kg", gwp_version, r.get("label") or ""))

    run("vehicles", inputs.get("vehicles"), lambda r: calc_vehicle_miles(
        d, r.get("vehicle_id"), r.get("model_year"), r.get("miles"), gwp_version, r.get("label") or "",
        use_latest=bool(r.get("use_latest")),
        ch4_g_per_mile=None if _blank(r.get("ch4_g_per_mile")) else r.get("ch4_g_per_mile"),
        n2o_g_per_mile=None if _blank(r.get("n2o_g_per_mile")) else r.get("n2o_g_per_mile")))

    def elec(r):
        kwh = r.get("kwh")
        out = [calc_electricity_location(d, r.get("region_id"), kwh, gwp_version, r.get("label") or "")]
        out.append(calc_electricity_market(
            d, r.get("region_id"), kwh, gwp_version, r.get("label") or "",
            re_kwh=0.0 if _blank(r.get("re_kwh")) else r.get("re_kwh"),
            supplier_kwh=0.0 if _blank(r.get("supplier_kwh")) else r.get("supplier_kwh"),
            supplier_rate_kg_per_mwh=None if _blank(r.get("supplier_rate")) else r.get("supplier_rate"),
            residual_rate_kg_per_mwh=None if _blank(r.get("residual_rate")) else r.get("residual_rate"),
            use_residual_mix=bool(r.get("use_residual_mix"))))
        return out
    run("electricity", inputs.get("electricity"), elec)
    run("steam", inputs.get("steam"), lambda r: calc_steam(
        d, r.get("amount"), r.get("unit") or "mmBtu", gwp_version, r.get("label") or "",
        country=inputs.get("country") or "US", factor_id=r.get("factor_id")))
    return Inventory(lines=lines, errors=errors, gwp_version=gwp_version.upper(), summary=summarize(lines))


# --------------------------------------------------------------------------- standards

def standards_for(d: Data, line_types) -> list[dict]:
    """Rows of the standards map that apply to the given line types (plus 'all' and 'gwp')."""
    wanted = set(line_types) | {"all", "gwp"}
    out = []
    for row in d.standards:
        applies = set(x.strip() for x in row["applies_to"].split(";"))
        if applies & wanted:
            out.append(row)
    return out


def sources_used(lines: list[Line]) -> list[tuple]:
    seen, out = set(), []
    for l in lines:
        key = (l.source, l.source_url)
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


def fuel_country(d: Data, country: str) -> str:
    """Country whose fuel and heat tables apply. EU member states share the 'EU' tables."""
    if country in d.countries and d.countries[country]["region_group"] == "EU":
        return "EU"
    return country


def countries_with_data(d: Data) -> dict:
    """country_code -> which tables have rows: {'grid': n, 'fuels': n, 'vehicles': n, 'steam': n}."""
    out: dict = {}
    def bump(code, key):
        out.setdefault(code, {"grid": 0, "fuels": 0, "vehicles": 0, "steam": 0})[key] += 1
    for r in d.grid.values():
        bump(r["country"], "grid")
    for r in d.fuels.values():
        bump(r["country"], "fuels")
    for r in d.vehicles.values():
        bump(r["country"], "vehicles")
    for (_, code) in d.purchased:
        bump(code, "steam")
    return out


def country_sources(d: Data, country: str) -> list[dict]:
    """What data this calculator uses for one country, read straight from the loaded rows.
    Nothing here is a legal requirement: it only says which published source supplies each kind of factor."""
    out, seen = [], set()
    def add(kind, source, table, url, note=""):
        key = (kind, source, table)
        if key not in seen:
            seen.add(key)
            out.append({"kind": kind, "source": source, "table": table, "url": url, "note": note})
    for r in d.grid.values():
        if r["country"] == country:
            add("Scope 2 grid electricity (location-based)", r["source"], r["source_table"], r["source_url"],
                "Lifecycle basis, not a strict operational factor" if str(r.get("notes", "")).startswith("Lifecycle") else "")
    rm = d.residual.get(country)
    if rm and rm.get("status") == "PUBLISHED":
        add("Scope 2 residual mix (market-based)", rm["source"], rm["source_table"], rm["source_url"])
    fc = fuel_country(d, country)
    table = fc if any(f["country"] == fc for f in d.fuels.values()) else "IPCC"
    for f in d.fuels.values():
        if f["country"] == table:
            add("Scope 1 fuels" + (" (generic IPCC defaults)" if table == "IPCC" else ""), f["source"], f["source_table"], f["source_url"])
    for (_, code), p in d.purchased.items():
        if code == fc:
            add("Scope 2 steam and heat", p["source"], p["source_table"], p["source_url"])
    return out
