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
