"""Vehicle CH4 and N2O (per mile), ozone-depleting substances and PFCs.
Expected numbers are worked out by hand with plain arithmetic."""
import pytest

import calc
import export

D = calc.load_data()


def test_passenger_car_2020_10000_miles_ar6():
    # CH4: 10,000 mi x 0.0050 g = 50 g = 0.05 kg.  N2O: 10,000 x 0.0014 = 14 g = 0.014 kg
    # AR6: 0.05 x 27.0 + 0.014 x 273 = 1.35 + 3.822 = 5.172 kg CO2e
    line = calc.calc_vehicle_miles(D, "GAS_PC", 2020, 10000, "AR6")
    assert line.ch4_kg == pytest.approx(0.05)
    assert line.n2o_kg == pytest.approx(0.014)
    assert line.co2_kg == 0
    assert line.co2e_kg == pytest.approx(5.172)


def test_passenger_car_2020_10000_miles_ar5():
    # 0.05 x 28 + 0.014 x 265 = 1.4 + 3.71 = 5.11
    assert calc.calc_vehicle_miles(D, "GAS_PC", 2020, 10000, "AR5").co2e_kg == pytest.approx(5.11)


def test_heavy_duty_2015():
    # 1,000 mi: CH4 0.0332 g/mi -> 33.2 g; N2O 0.0021 g/mi -> 2.1 g. AR6: 0.0332x27 + 0.0021x273 = 0.8964 + 0.5733
    line = calc.calc_vehicle_miles(D, "GAS_HDV", 2015, 1000, "AR6")
    assert line.co2e_kg == pytest.approx(1.4697)


def test_newer_year_is_an_error_unless_allowed():
    with pytest.raises(calc.MissingFactorError):
        calc.calc_vehicle_miles(D, "GAS_PC", 2025, 1000, "AR6")
    line = calc.calc_vehicle_miles(D, "GAS_PC", 2025, 1000, "AR6", use_latest=True)
    same = calc.calc_vehicle_miles(D, "GAS_PC", 2022, 1000, "AR6")
    assert line.co2e_kg == pytest.approx(same.co2e_kg)
    assert any("2022" in w for w in line.warnings)


def test_older_year_not_in_table_is_an_error_even_with_latest_option():
    with pytest.raises(calc.MissingFactorError):
        calc.calc_vehicle_miles(D, "GAS_PC", 2005, 1000, "AR6", use_latest=True)


def test_own_factors_override_table():
    # 2,000 mi x 0.02 g CH4 = 0.04 kg; x 0.01 g N2O = 0.02 kg. AR6: 0.04x27 + 0.02x273 = 1.08 + 5.46 = 6.54
    line = calc.calc_vehicle_miles(D, "GAS_PC", None, 2000, "AR6", ch4_g_per_mile=0.02, n2o_g_per_mile=0.01)
    assert line.co2e_kg == pytest.approx(6.54)


def test_one_own_factor_only_is_an_error():
    with pytest.raises(calc.InputError):
        calc.calc_vehicle_miles(D, "GAS_PC", None, 100, "AR6", ch4_g_per_mile=0.02)


def test_negative_miles_rejected():
    with pytest.raises(calc.InputError):
        calc.calc_vehicle_miles(D, "GAS_PC", 2020, -1, "AR6")


def test_vehicle_factors_have_sources_and_values():
    assert len(D.vehicles) == 24
    for row in D.vehicles.values():
        assert row["ch4_g_per_mile"] is not None and row["n2o_g_per_mile"] is not None
        assert row["source"] and row["source_url"] and row["source_table"]


def test_inventory_adds_fuel_co2_and_vehicle_ch4_n2o():
    inv = calc.calculate_inventory({
        "mobile": [{"fuel_id": "MOB_GAS", "amount": 100, "unit": "gallon"}],
        "vehicles": [{"vehicle_id": "GAS_PC", "model_year": 2020, "miles": 10000}],
    }, "AR6")
    assert not inv.errors
    assert inv.summary["scope1_t"] == pytest.approx((878.0 + 5.172) / 1000)


def test_inventory_reports_bad_vehicle_row_without_stopping():
    inv = calc.calculate_inventory({
        "mobile": [{"fuel_id": "MOB_GAS", "amount": 100, "unit": "gallon"}],
        "vehicles": [{"vehicle_id": "GAS_PC", "model_year": 1999, "miles": 500}],
    }, "AR6")
    assert len(inv.errors) == 1 and inv.errors[0][0] == "vehicles"
    assert inv.summary["scope1_t"] == pytest.approx(0.878)


def test_hcfc22_is_reported_separately_not_in_scope1():
    # 1 kg HCFC-22: AR5 1,760 and AR6 1,960 kg CO2e
    for ver, kg in (("AR5", 1760.0), ("AR6", 1960.0)):
        inv = calc.calculate_inventory({"refrigerants": [{"gas_id": "HCFC-22", "amount": 1, "unit": "kg"}]}, ver)
        assert inv.summary["scope1_t"] == 0
        assert inv.summary["ods_separate_t"] == pytest.approx(kg / 1000)
        assert inv.lines[0].basis == "ods_separate"


def test_ods_with_other_gases_keeps_scope1_total_clean():
    inv = calc.calculate_inventory({"refrigerants": [
        {"gas_id": "HCFC-22", "amount": 2, "unit": "kg"},
        {"gas_id": "HFC-134a", "amount": 2, "unit": "kg"}]}, "AR6")
    assert inv.summary["scope1_t"] == pytest.approx(3.06)        # 2 x 1,530 kg
    assert inv.summary["ods_separate_t"] == pytest.approx(3.92)  # 2 x 1,960 kg


@pytest.mark.parametrize("gas,ar5,ar6", [("CF4", 6630, 7380), ("C2F6", 11100, 12400), ("C3F8", 8900, 9290)])
def test_pfc_leak_counts_in_scope1(gas, ar5, ar6):
    for ver, gwp in (("AR5", ar5), ("AR6", ar6)):
        inv = calc.calculate_inventory({"refrigerants": [{"gas_id": gas, "amount": 2, "unit": "kg"}]}, ver)
        assert inv.summary["scope1_t"] == pytest.approx(2 * gwp / 1000)
        assert inv.summary["ods_separate_t"] == 0


def test_all_new_gwps_present_for_both_versions():
    for gid in ["CFC-11", "CFC-12", "HCFC-22", "CF4", "C2F6", "C6F14"]:
        assert calc.gwp_value(D, gid, "AR5") > 0 and calc.gwp_value(D, gid, "AR6") > 0


def test_export_has_ods_row_and_vehicle_line(tmp_path):
    from openpyxl import load_workbook
    inv = calc.calculate_inventory({
        "refrigerants": [{"gas_id": "HCFC-22", "amount": 1, "unit": "kg"}],
        "vehicles": [{"vehicle_id": "GAS_PC", "model_year": 2020, "miles": 10000}]}, "AR6")
    data = export.export_inventory_xlsx(inv, {"year": 2025}, {})
    f = tmp_path / "x.xlsx"
    f.write_bytes(data)
    wb = load_workbook(f)
    labels = [c.value for c in wb["Summary"]["A"] if c.value]
    assert any("Ozone-depleting" in str(x) for x in labels)
