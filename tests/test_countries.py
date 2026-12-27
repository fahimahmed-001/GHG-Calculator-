"""Country structure: every data row has a country, the country list is complete,
and the app works for a country that has only some tables loaded."""
import pytest

import calc

D = calc.load_data()


def test_every_data_row_has_a_known_country():
    known = set(D.countries)
    assert all(f["country"] in known for f in D.fuels.values())
    assert all(g["country"] in known for g in D.grid.values())
    assert all(c in known for c in D.vehicle_country.values())
    assert all(code in known for (_, code) in D.purchased)


def test_target_country_list_is_complete():
    must = {"US", "CA", "GB", "AU", "BD", "IN", "PK", "BR", "CL", "SA", "AE", "SG"}
    assert must <= set(D.countries)
    eu = [c for c, r in D.countries.items() if r["region_group"] == "EU"]
    assert len(eu) == 27


def test_coverage_counts():
    cov = calc.countries_with_data(D)
    assert cov["US"]["grid"] == 28 and cov["US"]["fuels"] == 24 and cov["US"]["steam"] == 1
    assert cov["CA"]["grid"] == 14 and cov["DE"]["grid"] == 1


def test_steam_default_is_country_specific():
    assert calc.calc_steam(D, 100, "mmBtu", "AR5", country="US")
    with pytest.raises(calc.MissingFactorError):
        calc.calc_steam(D, 100, "mmBtu", "AR5", country="CA")


def test_inventory_country_setting_is_used_for_steam():
    inv = calc.calculate_inventory({"country": "CA", "steam": [{"amount": 10, "unit": "mmBtu"}]}, "AR6")
    assert inv.errors and "CA" in inv.errors[0][2]


def test_canada_natural_gas_ontario_1000_m3_ar6():
    # CO2 1,921 g/m3 -> 1,921 kg. CH4 0.037 g/m3 -> 0.037 kg x 27.0 = 0.999. N2O 0.035 g/m3 -> 0.035 kg x 273 = 9.555.
    line = calc.calc_fuel(D, "CA_NG_ON", 1000, "cubic metre", "AR6")
    assert line.co2e_kg == pytest.approx(1921 + 0.999 + 9.555)


def test_canada_gasoline_100_litres_ar6():
    # 100 L: CO2 2,307 g/L = 230.7 kg. CH4 0.100 g/L = 0.01 kg x 27.0 = 0.27. N2O 0.02 g/L = 0.002 kg x 273 = 0.546.
    assert calc.calc_fuel(D, "CA_MOB_GAS", 100, "litre", "AR6").co2e_kg == pytest.approx(230.7 + 0.27 + 0.546)


def test_canada_propane_residential_ar5():
    # 100 L: 151.5 kg CO2; CH4 0.027 g/L -> 0.0027 kg x 28; N2O 0.108 g/L -> 0.0108 kg x 265
    assert calc.calc_fuel(D, "CA_PROPANE_RES", 100, "litre", "AR5").co2e_kg == pytest.approx(151.5 + 0.0027 * 28 + 0.0108 * 265)


def test_canada_diesel_vehicle_is_co2_only_with_warning():
    line = calc.calc_fuel(D, "CA_MOB_DIESEL", 100, "litre", "AR6")
    assert line.co2e_kg == pytest.approx(268.1) and line.warnings


def test_canada_fuels_have_sources_and_are_per_litre_or_m3():
    ca = [f for f in D.fuels.values() if f["country"] == "CA"]
    assert len(ca) == 27
    assert all(f["source"] and f["source_url"] and f["source_table"] for f in ca)
    assert all(f["unit"] in ("litre", "cubic metre") for f in ca)


EEA_2023 = {"EE": 690, "PL": 614, "CY": 585, "CZ": 440, "MT": 342, "DE": 329, "BG": 281, "NL": 263, "IE": 260, "GR": 258,
            "RO": 234, "IT": 225, "SI": 176, "ES": 158, "HU": 154, "BE": 145, "HR": 134, "LT": 124, "PT": 119, "DK": 94,
            "AT": 85, "SK": 84, "LV": 67, "LU": 56, "FR": 50, "FI": 40, "SE": 8}


def test_all_27_eu_states_have_a_grid_factor():
    eu = {c for c, r in D.countries.items() if r["region_group"] == "EU" and c != "EU"}
    assert eu == set(EEA_2023)
    for code, v in EEA_2023.items():
        row = D.grid[f"EU-{code}"]
        assert row["co2e_published"] == v and row["year"] == "2023" and row["status"] == "PUBLISHED"
        assert row["source"] and row["source_url"]


def test_germany_10000_kwh():
    # 10,000 kWh x 329 g/kWh = 3,290,000 g = 3,290 kg
    line = calc.calc_electricity_location(D, "EU-DE", 10000, "AR6")
    assert line.co2e_kg == pytest.approx(3290.0)


def test_france_vs_poland_ordering():
    fr = calc.calc_electricity_location(D, "EU-FR", 1000, "AR6").co2e_kg
    pl = calc.calc_electricity_location(D, "EU-PL", 1000, "AR6").co2e_kg
    assert fr == pytest.approx(50.0) and pl == pytest.approx(614.0)


def test_eu_natural_gas_1000_gj():
    # 56.1 t CO2/TJ = 56.1 kg CO2/GJ, so 1,000 GJ = 56,100 kg
    line = calc.calc_fuel(D, "EU_NG", 1000, "GJ", "AR6")
    assert line.co2e_kg == pytest.approx(56100.0)
    assert line.warnings  # CO2 only: no CH4 or N2O factor in the source


def test_eu_natural_gas_in_kwh():
    # 10,000 kWh = 36 GJ; 36 x 56.1 = 2,019.6 kg
    assert calc.calc_fuel(D, "EU_NG", 10000, "kWh", "AR6").co2e_kg == pytest.approx(2019.6, rel=1e-4)


def test_eu_anthracite_10_tonnes():
    # 98.3 t CO2/TJ x 26.7 TJ/Gg = 2,624.61 kg CO2 per tonne; 10 t = 26,246.1 kg
    assert calc.calc_fuel(D, "EU_COAL_ANTH", 10, "tonne", "AR6").co2e_kg == pytest.approx(26246.1)


def test_eu_diesel_100_gj():
    assert calc.calc_fuel(D, "EU_DIESEL", 100, "GJ", "AR6").co2e_kg == pytest.approx(7410.0)


def test_us_fuel_in_energy_units_still_works():
    # US natural gas: 53.06 kg CO2/mmBtu; 10 mmBtu (CH4 1.0 g, N2O 0.10 g per mmBtu) -> CO2 dominates
    line = calc.calc_fuel(D, "NG", 10, "mmBtu", "AR6")
    assert line.co2_kg == pytest.approx(530.6)


def test_eu_fuel_rows_have_sources():
    eu = [f for f in D.fuels.values() if f["country"] == "EU"]
    assert len(eu) == 13 and all(f["source_url"] and f["source_table"] for f in eu)
