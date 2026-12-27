"""Tests for features.py, report.py and the new tabs. Numbers are worked out by hand in the comments."""
import io
import json
from pathlib import Path

import pytest

import calc
import features as F
import report

D = calc.load_data()
APP = str(Path(__file__).resolve().parents[1] / "app.py")
DE = {"country": "DE", "stationary": [{"fuel_id": "EU_NG", "amount": 1000, "unit": "GJ"}],
      "electricity": [{"region_id": "EU-DE", "kwh": 100000}], "refrigerants": [{"gas_id": "R-410A", "amount": 2, "unit": "kg"}]}


def test_efficiency_lever_10_percent_of_1000_gj_gas():
    # 1,000 GJ x 56.1 kg/GJ = 56.1 t (CO2 only for EU_NG); 10% saved = 5.61 t
    plan = F.plan_reductions(DE, "AR5", [{"name": "eff", "levers": {"efficiency_pct": 10}, "annual_cost_change": -2000}])
    r = plan["levers"][0]
    assert r["saved_t"] == pytest.approx(5.61)
    assert r["cost_per_tonne"] == pytest.approx(-2000 / 5.61)


def test_renewable_100_percent_removes_market_scope2():
    base = calc.calculate_inventory(DE, "AR5").summary
    plan = F.plan_reductions(DE, "AR5", [{"name": "ren", "levers": {"renewable_pct": 100}, "annual_cost_change": 0}])
    assert plan["levers"][0]["saved_t"] == pytest.approx(base["scope2_market_t"])
    assert plan["levers"][0]["cost_per_tonne"] is None


def test_renewable_lever_does_not_change_location_based():
    plan = F.plan_reductions(DE, "AR5", [{"name": "ren", "levers": {"renewable_pct": 100}}], basis="location")
    assert plan["levers"][0]["saved_t"] == pytest.approx(0.0)


def test_combined_levers_add_up_when_independent():
    plan = F.plan_reductions(DE, "AR5", [{"name": "a", "levers": {"efficiency_pct": 10}}, {"name": "b", "levers": {"renewable_pct": 50}}])
    assert plan["combined_saved_t"] == pytest.approx(sum(r["saved_t"] for r in plan["levers"]))


def test_electrify_moves_fuel_to_electricity():
    # move 50% of 1,000 GJ gas (28.05 t) to electricity at 100 kWh per GJ = 50,000 kWh on the same grid
    lv = {"electrify": {"section": "stationary", "index": 0, "share_pct": 50, "kwh_per_unit": 100, "region_id": "EU-DE"}}
    new = F.apply_levers(DE, lv)
    assert new["stationary"][0]["amount"] == pytest.approx(500)
    assert new["electricity"][-1]["kwh"] == pytest.approx(50000)
    assert DE["stationary"][0]["amount"] == 1000  # original untouched


def test_trend_and_target():
    rows = F.trend_table([{"year": 2020, "scope1_t": 100, "scope2_t": 100}, {"year": 2024, "scope1_t": 90, "scope2_t": 70}], 2020)
    assert rows[1]["vs_base_pct"] == pytest.approx(-20.0)
    path = F.target_path(2020, 200, 2030, 42)
    assert path[2030] == pytest.approx(116.0) and path[2025] == pytest.approx(158.0)
    ok = F.target_status([{"year": 2020, "scope1_t": 100, "scope2_t": 100}, {"year": 2024, "scope1_t": 90, "scope2_t": 70}], 2020, 2030, 42)
    assert ok["status"] == "on_track" and ok["allowed_t"] == pytest.approx(166.4)
    bad = F.target_status([{"year": 2020, "scope1_t": 100, "scope2_t": 100}, {"year": 2024, "scope1_t": 100, "scope2_t": 90}], 2020, 2030, 42)
    assert bad["status"] == "off_track" and bad["gap_t"] == pytest.approx(23.6)
    assert F.target_status([], 2020, 2030, 42)["status"] == "no_base"
    with pytest.raises(ValueError):
        F.target_path(2030, 100, 2020, 10)


def test_uncertainty_range_diesel_one_tonne():
    # CO2 3,186.3 kg, factor range -2.02% / +0.94% (IPCC Table 2.3: 72,600 to 74,800 around 74,100 kg/TJ)
    u = F.uncertainty_range({"stationary": [{"fuel_id": "IPCC_STAT_DIESEL_T", "amount": 1, "unit": "tonne"}]}, "AR5")
    assert u["covered_central_t"] == pytest.approx(3.196749)
    assert u["low_t"] == pytest.approx(3.196749 - 3.1863 * 0.0202, rel=1e-4)
    assert u["high_t"] == pytest.approx(3.196749 + 3.1863 * 0.0094, rel=1e-3)
    none = F.uncertainty_range(DE, "AR5")
    assert none["rows_with_range"] == 0


def test_refrigerant_mass_balance():
    assert F.refrigerant_leak_kg(2, 3, 1, 1.5, 0) == pytest.approx(2.5)
    with pytest.raises(calc.InputError):
        F.refrigerant_leak_kg(0, 1, 5, 0, 0)


def test_multi_site_adds_up_and_uses_each_countrys_factors():
    recs = [{"site": "A", "country": "DE", "type": "electricity", "item": "", "amount": 10000, "unit": "kWh"},
            {"site": "B", "country": "IN", "type": "electricity", "item": "", "amount": 10000, "unit": "kWh"},
            {"site": "B", "country": "IN", "type": "stationary", "item": "Gas/diesel oil (per tonne) - IPCC default", "amount": 1, "unit": "tonne"}]
    sites, problems = F.rows_to_sites(recs, D)
    assert problems == [] and set(sites) == {"A", "B"}
    res = F.calc_sites(sites, "AR5")
    assert res["total"]["scope2_location_t"] == pytest.approx(10000 * 0.3290 / 1000 + 6.657, rel=0.02)
    assert res["total"]["scope1_t"] == pytest.approx(3.196749)
    assert sum(p["scope1_t"] for p in res["per_site"]) == pytest.approx(res["total"]["scope1_t"])


def test_upload_problems_are_reported_not_guessed():
    recs = [{"site": "X", "country": "ZZ", "type": "electricity", "amount": 1},
            {"site": "X", "country": "DE", "type": "stationary", "item": "Unobtainium", "amount": 1},
            {"site": "X", "country": "DE", "type": "flying", "item": "", "amount": 1},
            {"site": "Y", "country": "DE", "type": "electricity", "item": "", "amount": 100}]
    sites, problems = F.rows_to_sites(recs, D)
    assert [p[0] for p in problems] == [1, 2, 3]
    assert list(sites) == ["Y"]
    again, p2 = F.rows_to_sites([{"site": "Y", "country": "DE", "type": "electricity", "amount": 1}, {"site": "Y", "country": "FR", "type": "electricity", "amount": 1}], D)
    assert len(p2) == 1 and "already uses" in p2[0][1]


def test_sector_templates_run_for_several_countries():
    for sector in F.TEMPLATES:
        for c in ("US", "DE", "IN", "AU", "GB"):
            recs = F.template_records(sector, f"{sector}-{c}", c)
            sites, problems = F.rows_to_sites(recs, D)
            assert not problems, (sector, c, problems)
            res = F.calc_sites(sites, "AR6")
            assert not res["errors"], (sector, c, res["errors"])
            assert res["total"]["scope2_location_t"] > 0


def test_disclosure_keeps_biogenic_offsets_separate():
    s = calc.calculate_inventory({"country": "US", "stationary": [{"fuel_id": "WOOD", "amount": 1, "unit": "short ton"}] if "WOOD" in D.fuels else []}, "AR6").summary
    sheet = {r["item"]: r["value"] for r in F.disclosure_sheet(s, "AR6", {"year": 2025, "base_year": 2020, "boundary": "x"}, offsets_t=50, recs_mwh=10)}
    assert sheet["Carbon credits / offsets retired (tCO2e), reported separately"] == 50
    assert sheet["Gross Scope 1 GHG emissions (tCO2e)"] == pytest.approx(s["scope1_t"])  # offsets are not subtracted


def test_compare_map_and_equivalents():
    rows = F.compare_regions(D, ["EU-DE", "WW-IN"], 100000, "AR5")
    assert rows[1]["g_per_kwh"] == pytest.approx(665.7) and rows[1]["t_co2e"] == pytest.approx(66.57)
    assert rows[1]["vs_world_pct"] == pytest.approx((665.7 - 458.957) / 458.957 * 100)
    m = {r["country_code"]: r for r in F.map_table(D, "AR5")}
    assert "US" in m and "IN" in m and "DE" in m and m["US"]["region_id"] == "US-AVG"
    assert F.equivalents(4.29)[0]["value"] == pytest.approx(1.0)


def test_audit_log_has_a_hash_for_every_data_file():
    inv = calc.calculate_inventory(DE, "AR5")
    log = json.loads(json.dumps(F.audit_log(inv, DE, {"org": "t"}), default=str))
    files = {r["file"] for r in log["data_files"]}
    assert {"fuel_factors.csv", "grid_electricity_factors.csv", "uncertainty.csv"} <= files
    assert all(len(r["sha256"]) == 64 for r in log["data_files"])
    assert len(log["lines"]) == len(inv.lines)


def test_word_report_builds_and_contains_results():
    from docx import Document
    inv = calc.calculate_inventory(DE, "AR5")
    plan = F.plan_reductions(DE, "AR5", [{"name": "eff", "levers": {"efficiency_pct": 10}, "annual_cost_change": 100}])
    blob = report.build_report(inv, DE, {"org": "Test Co", "year": 2025, "base_year": "2020", "boundary": "Operational control"}, "Germany", "DE",
                               {"plan": plan, "offsets_t": 5})
    assert blob[:2] == b"PK"
    text = "\n".join(p.text for p in Document(io.BytesIO(blob)).paragraphs)
    assert "Test Co" in text and "Reduction plan" in text and "not netted off" in text


def test_new_tabs_render_without_errors():
    from streamlit.testing.v1 import AppTest
    for code in ("US", "DE", "IN", "MC"):
        at = AppTest.from_file(APP, default_timeout=90).run()
        [s for s in at.selectbox if s.label == "Country"][0].select(code).run()
        assert not at.exception, code
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert not at.exception
    for i in (1, 2, 3, 4, 5, 0):
        [b for b in at.button if b.key == f"nav_s{i}"][0].click().run()
        assert not at.exception, i
        import nav
        for sid, _, _ in (nav.SUBS.get(i, []) if len(nav.SUBS.get(i, [])) > 1 else []):
            [b for b in at.button if b.key == f"sub_{sid}"][0].click().run()
            assert not at.exception, sid
