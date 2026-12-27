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
    assert len(eu) == 16 and all(f["source_url"] and f["source_table"] for f in eu)


# ---- EU gap items: road fuels in litres, AIB residual mix, heat defaults
def test_eu_petrol_100_litres():
    # CO2 69.3 t/TJ x 32 MJ/l = 2.2176 kg/l; CH4 25 kg/TJ, N2O 8.0 kg/TJ (IPCC catalyst)
    line = calc.calc_fuel(D, "EU_MOB_GAS", 100, "litre", "AR6")
    assert line.co2_kg == pytest.approx(221.76)
    assert line.ch4_kg == pytest.approx(100 * 32e-6 * 25)      # 0.08 kg
    assert line.n2o_kg == pytest.approx(100 * 32e-6 * 8.0)     # 0.0256 kg


def test_eu_diesel_100_litres():
    line = calc.calc_fuel(D, "EU_MOB_DIESEL", 100, "litre", "AR6")
    assert line.co2_kg == pytest.approx(266.76)
    assert line.ch4_kg == pytest.approx(100 * 36e-6 * 3.9)


def test_eu_road_fuel_rows_cite_sources():
    for i in ("EU_MOB_GAS", "EU_MOB_GAS_UNC", "EU_MOB_DIESEL"):
        f = D.fuels[i]
        assert f["unit"] == "litre" and f["source_url"] and "IPCC" in f["source"]


def test_aib_table_matches_report():
    assert D.residual["DE"]["co2_g_per_kwh"] == 701.47
    assert D.residual["FR"]["co2_g_per_kwh"] == 17.11
    assert D.residual["PL"]["co2_g_per_kwh"] == 726.96
    assert len([r for r in D.residual.values() if r["status"] == "PUBLISHED" and r.get("basis") == "co2"]) == 26
    for c in ("AT", "NL"):
        assert D.residual[c]["co2_g_per_kwh"] is None and D.residual[c]["status"] == "NOT_APPLICABLE"


def test_market_based_uses_aib_for_the_rest():
    # Germany: 10,000 kWh, 4,000 kWh certificates, rest 6,000 kWh x 701.47 kg/MWh = 4,208.82 kg
    line = calc.calc_electricity_market(D, "EU-DE", 10_000, "AR6", re_kwh=4_000, use_residual_mix=True)
    assert line.co2e_kg == pytest.approx(6 * 701.47)
    assert any("direct CO2 only" in w for w in line.warnings)


def test_typed_residual_rate_beats_aib():
    line = calc.calc_electricity_market(D, "EU-DE", 1_000, "AR6", residual_rate_kg_per_mwh=100, use_residual_mix=True)
    assert line.co2e_kg == pytest.approx(100.0)


def test_austria_falls_back_with_warning():
    line = calc.calc_electricity_market(D, "EU-AT", 1_000, "AR6", use_residual_mix=True)
    assert line.co2e_kg == pytest.approx(85.0)  # EEA location-based 85 g/kWh
    assert any("NA" in w for w in line.warnings)


def test_eu_heat_sources():
    # 10,000 kWh gas boiler heat at 310 g/kWh = 3,100 kg; gas CHP at 160 = 1,600 kg
    assert calc.calc_steam(D, 10_000, "kWh", "AR6", country="DE", factor_id="HEAT_EU_BOILER_GAS")[0].co2e_kg == pytest.approx(3100.0)
    assert calc.calc_steam(D, 10, "MWh", "AR6", country="FR", factor_id="HEAT_EU_CHP_GAS")[0].co2e_kg == pytest.approx(1600.0)


def test_eu_heat_needs_a_choice():
    with pytest.raises(calc.MissingFactorError):
        calc.calc_steam(D, 100, "kWh", "AR6", country="DE")


def test_us_steam_default_unchanged():
    assert calc.calc_steam(D, 1, "mmBtu", "AR6", country="US")[0].co2_kg == pytest.approx(66.33)


def test_inventory_and_export_with_eu_items(tmp_path):
    import export
    inputs = {"country": "DE",
              "mobile": [{"fuel_id": "EU_MOB_DIESEL", "amount": 100, "unit": "litre"}],
              "electricity": [{"region_id": "EU-DE", "kwh": 10_000, "re_kwh": 4_000, "use_residual_mix": True}],
              "steam": [{"factor_id": "HEAT_EU_BOILER_GAS", "amount": 10_000, "unit": "kWh"}]}
    inv = calc.calculate_inventory(inputs, "AR6")
    assert not inv.errors
    assert inv.summary["scope2_market_t"] == pytest.approx((6 * 701.47 + 3100) / 1000, rel=1e-6)
    data = export.export_inventory_xlsx(inv, {"org": "Test", "year": 2025}, inputs)
    assert len(data) > 1000


# ---- Phase 4: United Kingdom (DESNZ 2026, published CO2e for CH4 and N2O)
def test_uk_natural_gas_kwh():
    # 10,000 kWh (gross CV): (0.18194 + 0.00037) x 10,000 = 1,823.1 kg
    line = calc.calc_fuel(D, "GB_STAT_NATURAL_GAS_KWH_GROSS_CV", 10_000, "kWh", "AR6")
    assert line.co2e_kg == pytest.approx(1823.1)
    assert line.co2_kg == pytest.approx(1819.4)


def test_uk_gas_published_co2e_ignores_gwp_version():
    a = calc.calc_fuel(D, "GB_STAT_NATURAL_GAS_M3", 1000, "m3", "AR5").co2e_kg
    b = calc.calc_fuel(D, "GB_STAT_NATURAL_GAS_M3", 1000, "m3", "AR6").co2e_kg
    assert a == b == pytest.approx(2022.31 + 4.02)


def test_uk_diesel_litres_mobile():
    # (2.55035 + 0.03319) x 100 = 258.354 kg
    assert calc.calc_fuel(D, "GB_MOB_DIESEL_AVERAGE_BIOFUEL_BLEND_LITRES", 100, "litre", "AR6").co2e_kg == pytest.approx(258.354)


def test_uk_grid_and_aib_residual():
    assert calc.calc_electricity_location(D, "GB-UK", 10_000, "AR6").co2e_kg == pytest.approx(1309.6)
    m = calc.calc_electricity_market(D, "GB-UK", 10_000, "AR6", use_residual_mix=True)
    assert m.co2e_kg == pytest.approx(10 * 280.64)


def test_uk_heat_needs_choice_then_works():
    with pytest.raises(calc.MissingFactorError):
        calc.calc_steam(D, 1000, "kWh", "AR6", country="GB")
    ln = calc.calc_steam(D, 1000, "kWh", "AR6", country="GB", factor_id="HEAT_GB_DISTRICT")[0]
    assert ln.co2e_kg == pytest.approx(175.29)


def test_uk_rows_cite_sources_and_scope1_total_includes_published_part():
    uk = [f for f in D.fuels.values() if f["country"] == "GB"]
    assert len(uk) == 100 and all(f["source_url"] and f["source_table"] for f in uk)
    inv = calc.calculate_inventory({"country": "GB", "stationary": [
        {"fuel_id": "GB_STAT_NATURAL_GAS_M3", "amount": 1000, "unit": "m3"}]}, "AR6")
    assert inv.summary["scope1_t"] == pytest.approx(2.02633)


# ---- Phase 5 Wave A: Australia and Singapore
def test_au_diesel_100_litres():
    # 38.6 GJ/kL x 70.20 kg CO2-e/GJ = 2709.72 kg/kL -> 100 L = 270.972 kg
    assert calc.calc_fuel(D, "AU_STAT_DIESEL", 100, "litre", "AR6").co2e_kg == pytest.approx(270.972)


def test_au_vehicle_petrol_and_gas():
    assert calc.calc_fuel(D, "AU_MOB_PETROL", 100, "litre", "AR6").co2e_kg == pytest.approx(34.2 * 67.62 / 10)
    # natural gas 100 GJ = 5,153 kg; 10,000 kWh = 36 GJ -> 1,855.08 kg
    assert calc.calc_fuel(D, "AU_STAT_NG_GJ", 100, "GJ", "AR6").co2e_kg == pytest.approx(5153.0)
    assert calc.calc_fuel(D, "AU_STAT_NG_GJ", 10_000, "kWh", "AR5").co2e_kg == pytest.approx(36 * 51.53, rel=1e-4)


def test_au_grid_and_residual():
    assert calc.calc_electricity_location(D, "AU-VIC", 10_000, "AR6").co2e_kg == pytest.approx(7400.0)
    m = calc.calc_electricity_market(D, "AU-NSW", 10_000, "AR6", re_kwh=2_000, use_residual_mix=True)
    assert m.co2e_kg == pytest.approx(8 * 790.0)
    assert not any("direct CO2 only" in w for w in m.warnings)
    assert "Australian national residual mix" in m.factor_note


def test_sg_grid():
    assert calc.calc_electricity_location(D, "SG-GRID", 10_000, "AR6").co2e_kg == pytest.approx(4020.0)
    assert D.residual.get("SG") is None


def test_au_rows_have_sources():
    au = [f for f in D.fuels.values() if f["country"] == "AU"]
    assert len(au) == 19 and all(f["source_url"] and f["source_table"] for f in au)


def test_au_2026_gas_split_is_kept():
    # natural gas 1,000 m3: CO2 = 39.3 GJ x 51.4 = 2,020.02 kg; CH4+N2O CO2-e = 39.3 x 0.13 = 5.109 kg
    ln = calc.calc_fuel(D, "AU_STAT_NG_M3", 1000, "m3", "AR6")
    assert ln.co2_kg == pytest.approx(2020.02) and ln.other_co2e_kg == pytest.approx(5.109)


def test_au_coal_tonnes():
    # bituminous coal 10 t: 270 GJ x (90 + 0.04 + 0.2) = 24,364.8 kg
    assert calc.calc_fuel(D, "AU_STAT_COAL_BITUMINOUS", 10, "tonne", "AR6").co2e_kg == pytest.approx(24364.8)


def test_worldwide_layer_is_loaded_and_labelled():
    ww = [g for g in D.grid.values() if g["region_id"].startswith("WW-")]
    assert len(ww) >= 170
    # no worldwide row overrides a country that has its own national source
    assert not any(g["country"] in {"US", "CA", "GB", "AU", "SG", "DE", "FR"} for g in ww)
    for g in ww:
        assert g["source"].startswith("Ember") and g["source_url"] and g["source_table"]
        assert "Lifecycle" in g["notes"] and g["co2e_published"] is not None
    assert len(D.countries) >= 200


def test_india_grid_10000_kwh():
    # Ember 2025 India 665.7 g/kWh -> 6,657 kg CO2e
    line = calc.calc_electricity_location(D, "WW-IN", 10000, "AR5")
    assert line.co2e_kg == pytest.approx(6657.0)
    assert any("CO2e only" in w for w in line.warnings)


def test_ipcc_default_diesel_per_tonne_ar5():
    # 1 tonne gas/diesel oil: CO2 74,100 kg/TJ x 43.0 GJ/t = 3,186.3 kg; CH4 3 kg/TJ -> 129 g x 28; N2O 0.6 kg/TJ -> 25.8 g x 265
    line = calc.calc_fuel(D, "IPCC_STAT_DIESEL_T", 1, "tonne", "AR5")
    assert line.co2e_kg == pytest.approx(3186.3 + 0.129 * 28 + 0.0258 * 265)


def test_ipcc_natural_gas_per_gj():
    line = calc.calc_fuel(D, "IPCC_STAT_NG_GJ", 100, "GJ", "AR5")
    assert line.co2e_kg == pytest.approx(5610 + 0.1 * 28 + 0.01 * 265)


def test_ipcc_rows_are_sourced_and_hidden_from_country_list():
    rows = [f for f in D.fuels.values() if f["country"] == "IPCC"]
    assert len(rows) == 34 and all(r["source_url"] and r["source_table"] for r in rows)
    assert not any(r["unit"] == "litre" for r in rows)


def test_india_app_uses_ipcc_fuels():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=60).run()
    sel = [s for s in at.selectbox if s.label == "Country"][0]
    assert "IPCC" not in sel.options
    sel.select("IN").run()
    assert not at.exception


def test_every_iso_country_is_listed():
    import pycountry
    assert {c.alpha_2 for c in pycountry.countries} <= set(D.countries)


def test_country_sources_for_loaded_and_empty_countries():
    de = {r["kind"] for r in calc.country_sources(D, "DE")}
    assert {"Scope 2 grid electricity (location-based)", "Scope 2 residual mix (market-based)", "Scope 1 fuels", "Scope 2 steam and heat"} <= de
    in_ = calc.country_sources(D, "IN")
    assert any("IPCC" in r["kind"] for r in in_) and any(r["note"].startswith("Lifecycle") for r in in_)
    assert not [r for r in calc.country_sources(D, "MC") if "grid" in r["kind"]]


def test_every_country_page_loads():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app = str(Path(__file__).resolve().parents[1] / "app.py")
    for code in ("MC", "IN", "DE", "AU"):
        at = AppTest.from_file(app, default_timeout=60).run()
        [s for s in at.selectbox if s.label == "Country"][0].select(code).run()
        assert not at.exception, code
