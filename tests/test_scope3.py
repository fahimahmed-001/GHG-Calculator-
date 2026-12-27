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
    c25 = S.calc_spend_line(S3, 1, "111110", 10000, 2025)   # 2025 annual average (11 months) is loaded
    assert c25.co2e_kg == pytest.approx(10000 * fac * S3.cpi[2024] / S3.cpi[2025])
    with pytest.raises(calc.MissingFactorError):
        S.calc_spend_line(S3, 1, "111110", 100, 2026)       # 2026 is not loaded: must not guess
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


def test_purchases_screen_adds_spend_and_supplier_lines():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_buy"][0].click().run()
    [n for n in at.number_input if n.key == "s3_buy_amt"][0].set_value(5000).run()
    [b for b in at.button if b.key == "s3_buy_add"][0].click().run()
    assert not at.exception and len(at.session_state["s3_spend"]) == 1
    [n for n in at.number_input if n.key == "s3_sup_a"][0].set_value(10).run()
    [t for t in at.text_input if t.key == "s3_sup_src"][0].set_value("Supplier EPD 2026").run()
    [b for b in at.button if b.key == "s3_sup_add"][0].click().run()
    assert not at.exception and at.session_state["s3_user"][0]["method"] == "supplier-specific"


def test_other_categories_helper_and_unsourced_line_is_blocked():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_oth"][0].click().run()
    assert not at.exception
    [n for n in at.number_input if n.key == "s3_oth_hk"][0].set_value(2.0).run()
    [b for b in at.button if b.key == "s3_oth_hb"][0].click().run()
    assert at.session_state["s3_oth_fac"] > 0 and "grid factor" in at.session_state["s3_oth_src"]
    [n for n in at.number_input if n.key == "s3_oth_a"][0].set_value(100).run()
    add = [b for b in at.button if b.key == "s3_oth_add"][0]
    assert add.disabled is False
    add.click().run()
    assert not at.exception and at.session_state["s3_user"][0]["category"] == 8
    inv = S.calculate_scope3({"user": at.session_state["s3_user"]})
    assert len(inv.lines) == 1 and inv.lines[0].method == "user-data"


def _example_inputs():
    return {
        "physical": [{"category": 6, "factor_id": "EPA-T10-10-C6", "amount": 12000, "unit": "mile"},
                     {"category": 4, "factor_id": "EPA-T8-04-C4", "amount": 400, "unit": "short ton", "amount2": 600, "unit2": "mile"}],
        "spend": [{"category": 1, "naics": "331110", "amount": 250000, "year": 2023, "label": "steel"}],
        "tdloss": [{"country_code": "US", "region_id": "US-ERCT", "kwh": 800000}],
    }


def test_standards_rows_for_scope3_exist_with_checks():
    rows = [r for r in D.standards if "scope3" in r["applies_to"].split(";")]
    assert len(rows) >= 9
    for r in rows:
        assert r["standard"] and r["verification"], r["map_id"]
    sb = next(r for r in rows if "SB 253" in r["standard"])
    assert "Ninth Circuit" in sb["plain_language"] and "9 November 2026" in sb["plain_language"]


def test_word_excel_and_audit_include_scope3():
    import io
    import export
    import features as F
    import report
    from docx import Document
    from openpyxl import load_workbook
    s3inv = S.calculate_scope3(_example_inputs(), "AR6", screening={8: {"excluded": True, "reason": "No leased assets"}})
    assert not s3inv.errors and s3inv.summary["total_t"] > 0
    base = calc.calculate_inventory({"stationary": [{"label": "boiler", "fuel_id": "STAT_NG", "amount": 100, "unit": "mmBtu"}]} if "STAT_NG" in D.fuels else {}, "AR6")
    meta = {"org": "T", "year": 2025, "base_year": 2020, "boundary": "operational control"}
    doc = Document(io.BytesIO(report.build_report(base, {}, meta, "United States", "US", {"scope3": s3inv})))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Scope 3: value chain emissions" in text and "separately" in text
    assert any("No leased assets" in c.text for t in doc.tables for r in t.rows for c in r.cells)
    wb = load_workbook(io.BytesIO(export.export_inventory_xlsx(base, meta, {}, scope3=s3inv)))
    assert "Scope 3 lines" in wb.sheetnames and "Scope 3 coverage" in wb.sheetnames
    assert wb["Scope 3 lines"].max_row == len(s3inv.lines) + 1
    log = F.audit_log(base, {}, meta, s3inv, {"s3_physical": []})
    assert log["scope3"]["total_t"] == pytest.approx(s3inv.summary["total_t"]) and len(log["scope3"]["lines"]) == len(s3inv.lines)
    assert any(f["file"] == "scope3_factors.csv" for f in log["data_files"])


def test_results_screen_with_example_data_and_sankey():
    import polish
    svg = polish.sankey_svg([("a <b>", 3.0), ("c", 1.0), ("zero", 0.0)])
    assert svg.startswith("<svg") and "&lt;b&gt;" in svg and "zero" not in svg
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=120).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_res"][0].click().run()
    [b for b in at.button if b.key == "s3_ex_btn"][0].click().run()
    assert not at.exception
    assert any("Scope 3 total" in m.label for m in at.metric)
    inv = at.session_state["s3_inv_result"]
    assert inv.lines and not inv.errors, inv.errors
    cov = inv.summary["coverage"]
    assert cov[13]["status"] == "excluded" and cov[6]["status"] == "calculated"


def test_country_factors_and_basis():
    au = [f for f in S3.factors.values() if f["region"] == "AU"]
    assert len(au) == 58 and all(f["source_url"] and f["source_table"] for f in au)
    diesel = next(f for f in au if "Diesel oil" in f["name"] and f["category"] == "3" and f["unit"] == "litre")
    d = calc.load_data()
    l = S.calc_factor_line(S3, d, 3, diesel["factor_id"], 1000, "litre", "AR6", country="AU", country_name="Australia")
    assert l.factor_basis == "country-specific" and l.co2e_kg == pytest.approx(1000 * diesel["co2e_kg"])
    gb = next(f for f in S3.factors.values() if f["region"] == "GB" and f["category"] == "3")
    s = S.calc_factor_line(S3, d, 3, gb["factor_id"], 10, gb["unit"], "AR6", country="AU", country_name="Australia")
    assert s.factor_basis.startswith("international") and any("Stand-in" in w for w in s.warnings)
    assert S.region_matches("United States", "US") and S.region_matches("Brazil", "BR", "Brazil") and not S.region_matches("GB", "US")


def test_framework_checklist():
    assert set(S3.frameworks) >= {"GHGP", "IFRS_S2", "ESRS", "GRI", "CDP", "SBTI", "SB253", "OTHER"}
    assert all(f["source_url"] and f["verification"] for f in S3.frameworks.values())
    inv = S.calculate_scope3({}, "AR6")
    rows = S.framework_checklist(["GHGP", "SBTI"], inv, {}, "", 100.0)
    assert any(r["Status"] == "To do" for r in rows)
    scr = {c: {"relevant": True, "excluded": False, "reason": ""} for c in range(1, 16)}
    inv2 = S.calculate_scope3({"physical": [{"category": 6, "factor_id": next(f["factor_id"] for f in S3.factors.values() if f["category"] == "6"), "amount": 10, "unit": "km"}]}, "AR6", screening=scr)
    rows2 = S.framework_checklist(["GHGP"], inv2, scr, "2024", 100.0)
    assert next(r for r in rows2 if r["Item"].startswith("All 15"))["Status"] == "Done"
    assert next(r for r in rows2 if r["Item"].startswith("A base year"))["Status"] == "Done"


def test_framework_picker_and_australia_country_first():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [s for s in at.selectbox if s.key == "country_sel"][0].select("AU").run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    ms = [m for m in at.multiselect if m.key == "s3_fw_sel"][0]
    ms.set_value(["IFRS_S2", "GRI"]).run()
    assert not at.exception and at.session_state["s3_fw"] == ["IFRS_S2", "GRI"]
    [b for b in at.button if b.key == "sub_s3_eng"][0].click().run()
    assert not at.exception
    r = [x for x in at.radio if x.key == "s3_eng_mode"]
    assert r and r[0].value == "Best for my country"          # Australian factors exist for Cat 3
    [n for n in at.number_input if n.key == "s3_eng_a"][0].set_value(500).run()
    [b for b in at.button if b.key == "s3_eng_add"][0].click().run()
    assert not at.exception
    row = at.session_state["s3_physical"][0]
    assert row["country"] == "AU" and S3.factors[row["factor_id"]]["region"] == "AU"
    [b for b in at.button if b.key == "sub_s3_res"][0].click().run()
    assert not at.exception
