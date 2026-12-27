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
    assert cov["CA"]["grid"] == 14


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
