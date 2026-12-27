"""Checks on the data files and the Excel export."""
import io

import pytest
from openpyxl import load_workbook

import calc
import export

D = calc.load_data()


def test_fuel_co2_per_unit_matches_heat_content_times_per_mmbtu():
    # EPA publishes both forms (rounded). They must agree within rounding: catches typing mistakes.
    checked = 0
    for f in D.fuels.values():
        if None in (f["heat_content_mmbtu_per_unit"], f["co2_kg_per_mmbtu"], f["co2_kg_per_unit"]):
            continue
        assert f["heat_content_mmbtu_per_unit"] * f["co2_kg_per_mmbtu"] == pytest.approx(f["co2_kg_per_unit"], abs=0.01), f["fuel_id"]
        checked += 1
    assert checked >= 9


def test_mobile_co2_matches_stationary_equivalent():
    pairs = {"MOB_GAS": "MOGAS", "MOB_DIESEL": "DFO2", "MOB_LPG": "LPG", "MOB_BIODIESEL": "BIODIESEL", "MOB_ETHANOL": "ETHANOL"}
    for mob, stat in pairs.items():
        assert D.fuels[mob]["co2_kg_per_unit"] == D.fuels[stat]["co2_kg_per_unit"], mob


def test_no_blank_core_factors():
    for f in D.fuels.values():
        assert f["co2_kg_per_unit"] is not None, f["fuel_id"]
    for g in D.gwp.values():
        assert g["gwp_ar5"] is not None and g["gwp_ar6"] is not None, g["gas_id"]
    for r in D.grid.values():
        assert (r["co2"] is not None) or (r["co2e_published"] is not None), r["region_id"]


def test_ar6_gwps_not_lower_than_expected_sanity():
    # N2O AR6 273, CH4 non-fossil 27.0 (GHG Protocol table)
    assert calc.gwp_value(D, "N2O", "AR6") == 273
    assert calc.gwp_value(D, "CH4", "AR6") == 27.0
    assert calc.gwp_value(D, "N2O", "AR5") == 265
    assert calc.gwp_value(D, "CH4", "AR5") == 28


def test_standards_map_has_verification_for_every_row():
    for row in D.standards:
        assert row["verification"].strip(), row["map_id"]
        assert row["plain_language"].strip(), row["map_id"]


def test_export_workbook_structure_and_formulas():
    inputs = {
        "stationary": [{"label": "Boiler", "fuel_id": "NG", "amount": 1000.0, "unit": "mmBtu"}],
        "electricity": [{"label": "HQ", "region_id": "US-CAMX", "kwh": 100000.0}],
    }
    inv = calc.calculate_inventory(inputs, "AR6")
    data = export.export_inventory_xlsx(inv, {"org": "X", "year": 2025, "base_year": "", "boundary": "Operational control"}, inputs)
    wb = load_workbook(io.BytesIO(data))
    assert wb.sheetnames == ["Summary", "Results", "Inputs", "Standards", "Sources", "Notes"]
    res = wb["Results"]
    assert res["N2"].value == "=H2+I2*Summary!$B$12+J2*Summary!$B$13+K2+L2"
    assert wb["Summary"]["B12"].value == 27.0 and wb["Summary"]["B13"].value == 273
    assert wb["Summary"]["B16"].value.startswith("=SUMIFS(")
    assert wb["Standards"].max_row > 5
