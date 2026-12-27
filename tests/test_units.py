import pytest

import units as U


def test_gallon_to_litre_exact():
    assert U.convert(1, "gallon", "litre") == pytest.approx(3.785411784)


def test_reverse_conversion_automatic():
    assert U.convert(3.785411784, "litre", "gallon") == pytest.approx(1.0)


def test_chained_conversion_m3_to_scf():
    # 1000 m3 / 0.028316846592 = 35314.667 scf (worked by hand)
    assert U.convert(1000, "cubic metre", "scf") == pytest.approx(35314.66672, rel=1e-8)


def test_aliases_and_case():
    assert U.convert(100, "Liters", "Gallon") == pytest.approx(26.41720523581484)
    assert U.convert(1, "m3", "cubic metre") == 1.0


def test_energy_units():
    assert U.convert(10, "therm", "mmBtu") == pytest.approx(1.0)
    assert U.convert(1, "GJ", "mmBtu") == pytest.approx(0.947817)
    assert U.convert(1000, "kWh", "MWh") == pytest.approx(1.0)


def test_mass_units():
    assert U.convert(1, "short ton", "kg") == pytest.approx(907.18474)
    assert U.convert(1, "tonne", "short ton") == pytest.approx(1000 / 907.18474)
    assert U.convert(1, "lb", "kg") == pytest.approx(0.45359237)


def test_same_unit_is_identity():
    assert U.convert(5, "kg", "KG") == 5


def test_unknown_unit():
    with pytest.raises(U.UnitError):
        U.convert(1, "bananas", "kg")


def test_no_path():
    with pytest.raises(U.UnitError):
        U.convert(1, "gallon", "kg")  # volume to mass needs a density: not allowed
