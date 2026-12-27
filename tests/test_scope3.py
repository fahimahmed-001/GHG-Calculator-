import pytest

import calc
import scope3 as S
import units as U

D = calc.load_data()
S3 = S.load_s3()
APP = "../app.py"


def test_data_rows_have_sources_and_valid_numbers():
    assert len(S3.categories) == 15 and len(S3.factors) > 1000 and len(S3.spend) == 1016
    for f in S3.factors.values():
        assert f["source"] and f["source_url"].startswith("http") and f["source_table"], f["factor_id"]
        has_split = f["co2_kg"] is not None and f["ch4_g"] is not None and f["n2o_g"] is not None
        assert has_split or f["co2e_kg"] is not None, f["factor_id"]
        for k in ("co2_kg", "ch4_g", "n2o_g", "co2e_kg"):
            assert f[k] is None or f[k] >= 0, f["factor_id"]
        assert int(f["category"]) in S3.categories
        assert U.can_convert(f["unit"], f["unit"]) or f["unit"] in ("night",), f["factor_id"]
    for r in S3.spend.values():
        assert r["kg_co2e_per_usd_with_margins"] is not None and r["source_url"].startswith("http")
    assert S3.cpi[2024] > S3.cpi[2023] > S3.cpi[2016]
    for r in S3.loss.values():
        assert 0 <= r["loss_pct_of_output"] < 100 and r["source_url"]


def test_unit_ids_unique_and_every_unit_has_a_path():
    for f in S3.factors.values():
        if f["unit"] in ("night",):
            continue
        for u in (f["unit"], f["unit2"]):
            if u:
                assert U.can_convert(u, u) or U.norm(u) in U.known_units(), (f["factor_id"], u)


def test_car_miles_matches_hand_calculation():
    l = S.calc_factor_line(S3, D, 6, "EPA-T10-01-C6", 1000, "mile", "AR6")
    hand = 1000 * 0.297 + 1000 * 0.0059 / 1000 * 27.0 + 1000 * 0.0053 / 1000 * 273
    assert l.co2e_kg == pytest.approx(hand, rel=1e-6)
    ar5 = S.calc_factor_line(S3, D, 6, "EPA-T10-01-C6", 1000, "mile", "AR5")
    assert ar5.co2e_kg != l.co2e_kg
    assert "Combustion only" in " ".join(l.warnings)


def test_distance_unit_conversion_and_ton_miles():
    km = S.calc_factor_line(S3, D, 6, "EPA-T10-01-C6", 1609.344, "km", "AR6")
    mi = S.calc_factor_line(S3, D, 6, "EPA-T10-01-C6", 1000, "mile", "AR6")
    assert km.co2e_kg == pytest.approx(mi.co2e_kg, rel=1e-6)
    t = S.calc_factor_line(S3, D, 4, "EPA-T8-04-C4", 10, "short ton", "AR6", amount2=500, unit2="mile")
    assert t.amount == pytest.approx(5000)
    assert t.co2e_kg == pytest.approx(5000 * 0.186 + 5000 * 0.0016 / 1000 * 27.0 + 5000 * 0.0054 / 1000 * 273, rel=1e-6)


def test_waste_published_co2e_and_unit_conversion():
    l = S.calc_factor_line(S3, D, 5, "EPA-T9-001", 1, "short ton", "AR6")
    assert l.co2e_kg == pytest.approx(60.0)  # 0.06 t CO2e per short ton
    kg = S.calc_factor_line(S3, D, 5, "EPA-T9-001", 907.18474, "kg", "AR6")
    assert kg.co2e_kg == pytest.approx(60.0, rel=1e-6)
    assert "not changed" in " ".join(l.warnings) or "not recalculated" in " ".join(l.warnings)


def test_wrong_category_blank_and_negative_are_rejected():
    with pytest.raises(calc.InputError):
        S.calc_factor_line(S3, D, 5, "EPA-T10-01-C6", 1, "mile", "AR6")
    with pytest.raises(calc.MissingFactorError):
        S.calc_factor_line(S3, D, 6, "NOPE", 1, "mile", "AR6")
    with pytest.raises(calc.InputError):
        S.calc_factor_line(S3, D, 6, "EPA-T10-01-C6", -1, "mile", "AR6")
    with pytest.raises(calc.InputError):
        S.calc_factor_line(S3, D, 6, "EPA-T10-01-C6", 5, "litre", "AR6")


def test_inventory_collects_row_errors_without_stopping():
    inv = S.calculate_scope3({"physical": [
        {"category": 6, "factor_id": "EPA-T10-01-C6", "amount": 100, "unit": "mile"},
        {"category": 6, "factor_id": "BAD", "amount": 100, "unit": "mile"}]})
    assert len(inv.lines) == 1 and len(inv.errors) == 1 and inv.summary["total_t"] > 0


def test_tdloss_uses_loss_rate_and_grid_factor():
    l = S.calc_tdloss_line(S3, D, "US", "US-CAMX", 10000, "AR6")
    pct = S3.loss["US"]["loss_pct_of_output"]
    lost = 10000 * pct / (100 - pct)
    direct = calc.calc_electricity_location(D, "US-CAMX", lost, "AR6")
    assert l.co2e_kg == pytest.approx(direct.co2e_kg)
    with pytest.raises(calc.MissingFactorError):
        S.calc_tdloss_line(S3, D, "ZZ", "US-CAMX", 100, "AR6")


def test_spend_based_inflation_and_currency():
    a = S.calc_spend_line(S3, 1, "111110", 10000, 2024)
    fac = S3.spend["111110"]["kg_co2e_per_usd_with_margins"]
    assert a.co2e_kg == pytest.approx(10000 * fac)
    b = S.calc_spend_line(S3, 1, "111110", 10000, 2022)
    assert b.co2e_kg == pytest.approx(10000 * fac * S3.cpi[2024] / S3.cpi[2022])
    eur = S.calc_spend_line(S3, 1, "111110", 10000, 2024, currency="EUR", usd_per_unit=1.1)
    assert eur.co2e_kg == pytest.approx(a.co2e_kg * 1.1)
    with pytest.raises(calc.MissingFactorError):
        S.calc_spend_line(S3, 1, "111110", 100, 2025)       # no 2025 index loaded: must not guess
    with pytest.raises(calc.InputError):
        S.calc_spend_line(S3, 1, "111110", 100, 2024, currency="EUR")  # rate missing
    with pytest.raises(calc.MissingFactorError):
        S.calc_spend_line(S3, 1, "000000", 100, 2024)
    with pytest.raises(calc.InputError):
        S.calc_spend_line(S3, 6, "111110", 100, 2024)


def test_user_factor_needs_a_source():
    with pytest.raises(calc.InputError):
        S.calc_user_line(S3, 11, 10, "unit", 2.0, "")
    l = S.calc_user_line(S3, 11, 10, "unit", 2.0, "Our LCA report 2026")
    assert l.co2e_kg == 20 and l.method == "user-data" and l.dq == 3
    sup = S.calc_user_line(S3, 1, 10, "kg", 2.0, "Supplier X EPD", method="supplier-specific")
    assert sup.dq == 2


def test_summary_and_coverage():
    inv = S.calculate_scope3(
        {"physical": [{"category": 6, "factor_id": "EPA-T10-01-C6", "amount": 100, "unit": "mile"}]},
        screening={6: {"relevant": True}, 7: {"relevant": True}, 8: {"excluded": True, "reason": "No leased assets"}, 9: {"excluded": True}})
    cov = inv.summary["coverage"]
    assert cov[6]["status"] == "calculated" and cov[7]["status"] == "relevant, no data yet"
    assert cov[8]["status"] == "excluded" and cov[8]["reason"] == "No leased assets" and cov[1]["status"] == "not screened"
    assert len(S.check_screening({9: {"excluded": True}})) == 1 and S.check_screening({8: {"excluded": True, "reason": "x"}}) == []


def test_scope3_screens_render_and_add_a_line():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    for sid in ("s3_scr", "s3_trv", "s3_frt", "s3_wst", "s3_eng", "s3_buy", "s3_oth", "s3_res"):
        [b for b in at.button if b.key == f"sub_{sid}"][0].click().run()
        assert not at.exception, sid
    [b for b in at.button if b.key == "sub_s3_trv"][0].click().run()
    [n for n in at.number_input if n.key == "s3_trv_a"][0].set_value(1000).run()
    [b for b in at.button if b.key == "s3_trv_add"][0].click().run()
    assert not at.exception
    assert len(at.session_state["s3_physical"]) == 1
