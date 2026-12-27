"""Tests for the calculation engine.

Expected numbers were worked out by hand with plain arithmetic (see comments),
not by running the project code.
"""
import pytest

import calc
import units as U

D = calc.load_data()


# ---- Scope 1: fuels -------------------------------------------------------

def test_natural_gas_energy_basis_ar5():
    # 1000 mmBtu: CO2 53.06*1000 = 53060 kg; CH4 1.0 g*1000 = 1 kg (x28); N2O 0.10 g*1000 = 0.1 kg (x265)
    line = calc.calc_fuel(D, "NG", 1000, "mmBtu", "AR5")
    assert line.co2_kg == pytest.approx(53060)
    assert line.ch4_kg == pytest.approx(1.0)
    assert line.n2o_kg == pytest.approx(0.1)
    assert line.co2e_kg == pytest.approx(53114.5)


def test_natural_gas_energy_basis_ar6():
    # Same activity with AR6: 53060 + 1*27.0 + 0.1*273 = 53114.3
    assert calc.calc_fuel(D, "NG", 1000, "mmBtu", "AR6").co2e_kg == pytest.approx(53114.3)


def test_diesel_stationary_per_gallon_ar5():
    # 100 gal: CO2 10.21*100 = 1021 kg; CH4 3.0 g/mmBtu*0.138*100 = 41.4 g; N2O 0.60*0.138*100 = 8.28 g
    # CO2e = 1021 + 0.0414*28 + 0.00828*265 = 1024.3534
    line = calc.calc_fuel(D, "DFO2", 100, "gallon", "AR5")
    assert line.co2_kg == pytest.approx(1021)
    assert line.ch4_kg == pytest.approx(0.0414)
    assert line.n2o_kg == pytest.approx(0.00828)
    assert line.co2e_kg == pytest.approx(1024.3534)


def test_fuel_unit_conversion_litres():
    # 378.5411784 litres = exactly 100 US gallons
    a = calc.calc_fuel(D, "DFO2", 378.5411784, "litre", "AR5")
    b = calc.calc_fuel(D, "DFO2", 100, "gallon", "AR5")
    assert a.co2e_kg == pytest.approx(b.co2e_kg)


def test_mobile_gasoline_co2_only_with_warning():
    line = calc.calc_fuel(D, "MOB_GAS", 100, "gallon", "AR5")
    assert line.co2e_kg == pytest.approx(878.0)
    assert line.line_type == "scope1_mobile"
    assert any("vehicle miles" in w for w in line.warnings)


def test_coal_uses_published_per_ton_values():
    # 10 short tons bituminous: 2325*10 = 23250 kg CO2; 274*10 g CH4; 40*10 g N2O
    line = calc.calc_fuel(D, "COAL_BIT", 10, "short ton", "AR5")
    assert line.co2_kg == pytest.approx(23250)
    assert line.ch4_kg == pytest.approx(2.74)
    assert line.n2o_kg == pytest.approx(0.4)


def test_coal_rejects_energy_units():
    with pytest.raises(calc.MissingFactorError):
        calc.calc_fuel(D, "COAL_BIT", 10, "mmBtu", "AR5")


def test_biogenic_co2_is_reported_separately():
    # 100 gal biodiesel: CO2 9.45*100 = 945 kg goes to biogenic memo; CH4 0.01408 kg, N2O 0.001408 kg stay in Scope 1
    line = calc.calc_fuel(D, "BIODIESEL", 100, "gallon", "AR5")
    assert line.co2_kg == 0
    assert line.biogenic_co2_kg == pytest.approx(945)
    assert line.co2e_kg == pytest.approx(0.01408 * 28 + 0.001408 * 265)


def test_negative_amount_rejected():
    with pytest.raises(calc.InputError):
        calc.calc_fuel(D, "NG", -1, "mmBtu", "AR5")


def test_unknown_unit_rejected():
    with pytest.raises(U.UnitError):
        calc.calc_fuel(D, "NG", 1, "bananas", "AR5")


# ---- Scope 1: refrigerants ------------------------------------------------

def test_refrigerant_blend_ar5_uses_epa_value():
    assert calc.calc_refrigerant(D, "R-410A", 10, "kg", "AR5").co2e_kg == pytest.approx(19240)


def test_refrigerant_single_gas_ar6():
    assert calc.calc_refrigerant(D, "HFC-134a", 2, "kg", "AR6").co2e_kg == pytest.approx(3060)


def test_refrigerant_pounds_converted():
    kg = 10 * 0.45359237
    assert calc.calc_refrigerant(D, "HFC-32", 10, "lb", "AR5").co2e_kg == pytest.approx(kg * 677)


def test_blend_gwps_match_components():
    # EPA's published AR5 blend values should agree with the blend mix x component GWPs within rounding.
    comp = {"HFC-32": 677, "HFC-125": 3170, "HFC-134a": 1300, "HFC-143a": 4800}
    assert calc.gwp_value(D, "R-410A", "AR5") == pytest.approx(0.5 * comp["HFC-32"] + 0.5 * comp["HFC-125"], abs=1)
    assert calc.gwp_value(D, "R-404A", "AR5") == pytest.approx(0.44 * 3170 + 0.04 * 1300 + 0.52 * 4800, abs=1)
    assert calc.gwp_value(D, "R-407C", "AR5") == pytest.approx(0.23 * 677 + 0.25 * 3170 + 0.52 * 1300, abs=1)
    # AR6 blends are calculated, so they should match exactly.
    assert calc.gwp_value(D, "R-410A", "AR6") == pytest.approx(0.5 * 771 + 0.5 * 3740)


def test_non_refrigerant_gas_rejected():
    with pytest.raises(calc.MissingFactorError):
        calc.calc_refrigerant(D, "CH4", 1, "kg", "AR5")


# ---- Scope 2 --------------------------------------------------------------

def test_electricity_location_ercot_ar5():
    # 1,000,000 kWh = 1000 MWh. CO2 = 1000*733.862 lb*0.45359237 = 332874.2 kg
    line = calc.calc_electricity_location(D, "US-ERCT", 1_000_000, "AR5")
    assert line.co2_kg == pytest.approx(332874.2038, rel=1e-6)
    assert line.ch4_kg == pytest.approx(19.50447, rel=1e-5)
    assert line.n2o_kg == pytest.approx(2.72155, rel=1e-5)
    assert line.co2e_kg == pytest.approx(334141.54, rel=1e-6)


def test_egrid_recomputed_co2e_close_to_published_for_all_us_regions():
    # With AR5 (eGRID's own basis) our CO2e should be within 0.1% of EPA's published CO2e.
    for rid, r in D.grid.items():
        if not rid.startswith("US-"):
            continue
        line = calc.calc_electricity_location(D, rid, 1000, "AR5")  # 1 MWh
        published_kg = r["co2e_published"] * 0.45359237
        assert line.co2e_kg == pytest.approx(published_kg, rel=1e-3), rid


def test_electricity_canada_co2e_only():
    # Alberta 420 g/kWh x 500,000 kWh = 210,000 kg
    line = calc.calc_electricity_location(D, "CA-AB", 500_000, "AR5")
    assert line.co2e_kg == pytest.approx(210_000)
    assert line.other_co2e_kg == pytest.approx(210_000)
    assert line.co2_kg == 0


def test_canada_ar6_warning():
    line = calc.calc_electricity_location(D, "CA-ON", 1000, "AR6")
    assert any("not recalculated" in w for w in line.warnings)


def test_market_based_mix():
    # 1,000,000 kWh: 600,000 certificates (0) + 200,000 supplier at 300 kg/MWh (60,000 kg)
    # + 200,000 residual at 500 kg/MWh (100,000 kg) = 160,000 kg
    line = calc.calc_electricity_market(
        D, "US-ERCT", 1_000_000, "AR5", re_kwh=600_000, supplier_kwh=200_000,
        supplier_rate_kg_per_mwh=300, residual_rate_kg_per_mwh=500)
    assert line.co2e_kg == pytest.approx(160_000)


def test_market_based_falls_back_to_location_with_warning():
    loc = calc.calc_electricity_location(D, "US-ERCT", 1000, "AR5")
    mkt = calc.calc_electricity_market(D, "US-ERCT", 1000, "AR5")
    assert mkt.co2e_kg == pytest.approx(loc.co2e_kg)
    assert any("residual mix" in w for w in mkt.warnings)


def test_market_based_rejects_overallocation():
    with pytest.raises(calc.InputError):
        calc.calc_electricity_market(D, "US-ERCT", 1000, "AR5", re_kwh=800, supplier_kwh=300, supplier_rate_kg_per_mwh=1)


def test_market_based_needs_supplier_rate():
    with pytest.raises(calc.InputError):
        calc.calc_electricity_market(D, "US-ERCT", 1000, "AR5", supplier_kwh=100)


def test_steam_location_and_market_lines():
    # 100 mmBtu: CO2 6633 kg; CH4 0.125 kg x28 = 3.5; N2O 0.0125 kg x265 = 3.3125 -> 6639.8125
    lines = calc.calc_steam(D, 100, "mmBtu", "AR5")
    assert [l.basis for l in lines] == ["scope2_location", "scope2_market"]
    assert lines[0].co2e_kg == pytest.approx(6639.8125)


# ---- Inventory ------------------------------------------------------------

def test_inventory_totals_and_error_handling():
    inv = calc.calculate_inventory({
        "stationary": [
            {"label": "Boiler", "fuel_id": "NG", "amount": 1000, "unit": "mmBtu"},
            {"label": "Spare", "fuel_id": "NG", "amount": None, "unit": "mmBtu"},   # empty row is skipped
            {"label": "Bad", "fuel_id": "NG", "amount": 5, "unit": "bananas"},      # unit error is reported
        ],
        "refrigerants": [{"label": "Chiller", "gas_id": "R-410A", "amount": 10, "unit": "kg"}],
        "electricity": [{"label": "HQ", "region_id": "US-ERCT", "kwh": 1_000_000}],
    }, "AR5")
    assert inv.summary["scope1_t"] == pytest.approx((53114.5 + 19240) / 1000)
    assert inv.summary["scope2_location_t"] == pytest.approx(334.14154, rel=1e-6)
    assert len(inv.errors) == 1 and inv.errors[0][0] == "stationary"


def test_gwp_version_changes_result():
    a = calc.calculate_inventory({"stationary": [{"fuel_id": "DFO2", "amount": 1e6, "unit": "gallon"}]}, "AR5")
    b = calc.calculate_inventory({"stationary": [{"fuel_id": "DFO2", "amount": 1e6, "unit": "gallon"}]}, "AR6")
    assert a.summary["scope1_t"] != b.summary["scope1_t"]


def test_invalid_gwp_version():
    with pytest.raises(calc.InputError):
        calc.gwp_value(D, "CH4", "AR4")


def test_every_factor_has_a_source():
    for f in D.fuels.values():
        assert f["source"] and f["source_url"].startswith("http"), f["fuel_id"]
    for r in D.grid.values():
        assert r["source"] and r["source_url"].startswith("http"), r["region_id"]
    for g in D.gwp.values():
        assert g["source"] and g["source_url"].startswith("http"), g["gas_id"]


def test_standards_map_lookup():
    rows = calc.standards_for(D, ["scope2_location"])
    ids = {r["map_id"] for r in rows}
    assert "M02" in ids and "M08" in ids and "M01" in ids
    assert "M07" not in ids  # stationary-only reference
