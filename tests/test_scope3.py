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
    for sid in ("s3_scr", "s3_trv", "s3_frt", "s3_wst", "s3_eng", "s3_buy", "s3_oth"):
        [b for b in at.button if b.key == f"sub_{sid}"][0].click().run()
        assert not at.exception, sid
    [b for b in at.button if b.key == "nav_s4"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_res"][0].click().run()
    assert not at.exception
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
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
    [b for b in at.button if b.key == "nav_s4"][0].click().run()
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
    [b for b in at.button if b.key == "nav_s4"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_res"][0].click().run()
    assert not at.exception


def test_bulk_upload_checks_rows_and_adds_good_ones():
    import bulk3
    fr = bulk3.read_upload(bulk3.make_template("US"), "t.xlsx")
    res = bulk3.process(fr, "AR6", "US")
    assert res.n_good == 4 and res.n_bad == 0
    csv = b"category,factor_id,factor_search,amount,unit\n7,,passenger car,100,mile\n7,,nope,1,mile\n9,EPA-T10-01-C7,,5,mile\n7,,,3,mile\n"
    r2 = bulk3.process(bulk3.read_upload(csv, "a.csv", "Activity"), "AR6", "US")
    assert r2.n_good == 1 and r2.n_bad == 3
    assert [x["Row"] for x in r2.report if x["Status"] == "Rejected"] == [3, 4, 5]
    ambiguous = bulk3.process(bulk3.read_upload(b"category,factor_search,amount,unit\n6,diesel car,10,km\n", "a.csv", "Activity"), "AR6", "")
    assert ambiguous.n_bad == 1 and "matches" in ambiguous.report[0]["Message"]
    merged = bulk3.merge({"physical": [], "spend": [], "user": [], "tdloss": []}, res)
    assert len(merged["spend"]) == 1 and merged["user"][0]["method"] == "supplier-specific"
    inv = S.calculate_scope3(merged, "AR6")
    assert not inv.errors and len(inv.lines) == 4
    with pytest.raises(calc.InputError):
        bulk3.read_upload(b"x", "a.pdf")


def test_bulk_upload_screen_renders():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_imp"][0].click().run()
    assert not at.exception


def test_improve_and_act_logic_and_screen():
    import actions3
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s4"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_res"][0].click().run()
    [b for b in at.button if b.key == "s3_ex_btn"][0].click().run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_act"][0].click().run()
    assert not at.exception
    inv = at.session_state["s3_inv_result"]
    w = actions3.weak_lines(inv.lines)
    assert w and w[0]["Priority"] >= w[-1]["Priority"]
    sc = actions3.uplift_scenario(inv.lines, 3)
    assert sc["after"] <= sc["now"]
    hot = actions3.hotspots(inv.lines, 10)
    assert hot[0]["t CO2e"] >= hot[-1]["t CO2e"] and hot[-1]["Running %"] <= 100.0001
    wi = actions3.what_if(hot, {1: 50.0}, inv.summary["total_t"])
    assert wi["saved_t"] == pytest.approx(hot[0]["t CO2e"] * 0.5)
    assert actions3.what_if(hot, {1: 500.0}, 100)["saved_t"] == pytest.approx(hot[0]["t CO2e"])   # capped at 100%


def test_supplier_requests_roundtrip():
    import io
    import supplier3
    from openpyxl import load_workbook
    sups = [{"Supplier": "Acme Glass", "Category": 1, "Product or service": "Bottles", "Our yearly quantity": 50000, "Unit": "kg"}]
    wb = load_workbook(io.BytesIO(supplier3.make_request_workbook(sups, "Test Co", "2026")))
    ws = wb["Replies"]
    assert ws["A2"].value == "Acme Glass" and ws["D2"].value == 50000
    ws["F2"], ws["G2"], ws["H2"], ws["K2"] = 0.9, "cradle-to-gate", "ISO 14067", "EPD 2025"
    ws.append(["NoSource Ltd", 1, "x", 10, "kg", 0.5, "cradle-to-gate"])
    ws.append(["NoNumber Ltd", 1, "x", 10, "kg", None, None, None, None, None, "doc"])
    buf = io.BytesIO(); wb.save(buf)
    res = supplier3.parse_replies(buf.getvalue(), "r.xlsx")
    assert res["n_good"] == 1 and res["n_bad"] == 2
    row = res["rows"][0]
    assert row["method"] == "supplier-specific" and row["dq"] == 2 and "EPD 2025" in row["source_note"]
    inv = S.calculate_scope3({"user": res["rows"]}, "AR6")
    assert inv.lines[0].co2e_kg == pytest.approx(50000 * 0.9)
    cov = supplier3.supplier_coverage(inv.lines)
    assert cov["share"] == pytest.approx(100.0)
    assert "Dear" in supplier3.request_email("Test Co", "Acme", "2026")


def test_supplier_screen_renders():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_sup"][0].click().run()
    assert not at.exception


def test_target_tracker_logic_and_screen():
    import target3
    t = target3.sbti_tests(100, 200, 700, {1: 500, 4: 100, 6: 100}, [1, 4])
    assert t["target_needed"] and t["coverage_ok"] and round(t["share_pct"]) == 70
    assert not target3.sbti_tests(900, 0, 100, {1: 100}, [1])["target_needed"]
    assert target3.recalc_flag(100, 6, 5, False)[0] and not target3.recalc_flag(100, 4, 5, False)[0]
    assert target3.recalc_flag(100, 0, 5, True)[0]
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s4"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_res"][0].click().run()
    [b for b in at.button if b.key == "s3_ex_btn"][0].click().run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_tgt"][0].click().run()
    assert not at.exception
    [b for b in at.button if b.key == "s3_tgt_save"][0].click().run()
    assert not at.exception
    assert len(at.session_state["s3_years"]) == 1


def test_country_factor_loader():
    import factorload3
    import pandas as pd
    df = pd.DataFrame([{"country": "CA", "category": 3, "name": "Diesel", "unit": "litre", "co2_kg": 2.7, "source": "Pub", "source_table": "T1", "source_url": "https://x.ca/a"},
                       {"country": "CA", "category": 3, "name": "NoUrl", "unit": "l", "co2e_kg": 1, "source": "Pub", "source_table": "T1", "source_url": "nope"}])
    res = factorload3.check_file(df.to_csv(index=False).encode(), "f.csv")
    assert res["n_good"] == 1 and res["n_bad"] == 1
    assert factorload3.check_file(factorload3.make_template(), "t.csv")["n_good"] == 0
    assert len(factorload3.loaded_table(S3.factors)) > 0
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_cf"][0].click().run()
    assert not at.exception


def test_industry_pack_ticks_relevant_categories():
    import sector3
    packs = sector3.load_packs()
    assert len(packs) >= 15 and all(p["url"].startswith("https://") and p["cats"] for p in packs)
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_scr"][0].click().run() if any(b.key == "sub_s3_scr" for b in at.button) else None
    names = list(dict.fromkeys(p["sector"] for p in packs))
    [b for b in at.button if b.key == f"sgs_{names.index('Steel')}"][0].click().run()
    [b for b in at.button if b.key == "s3_pack_apply"][0].click().run()
    df = at.session_state["s3_screen_df"]
    assert not at.exception
    assert set(df[df["Relevant"]]["Cat"]) == {1, 10, 11, 12} and not df["Exclude"].any()


def test_product_footprint_and_biogenic():
    import pcf3
    res = pcf3.compute({"units_made": 100,
                        "materials": [{"name": "steel", "naics": "331110", "spend": 1000, "year": 2023}, {"name": "x", "mass_kg": 5, "kg_co2e_per_kg": 2, "source": "EPD"}],
                        "making": [{"kwh": 500, "region_id": "US-ERCT"}],
                        "use": [{"kwh_lifetime_per_unit": 300, "region_id": "US-ERCT"}]})
    assert not res.errors and res.per_unit_total > 0
    pu = res.per_unit()
    assert pu["Use (Category 11)"] > 90 and all("average" in l.basis or l.basis == "your factor" for l in res.lines)
    rows = pcf3.category_rows(res, 1000, "note")
    inv = S.calculate_scope3({"user": rows})
    assert {l.category for l in inv.lines} == {11}
    bad = pcf3.compute({"units_made": 10, "materials": [{"name": "y", "mass_kg": 1, "kg_co2e_per_kg": 2}]})
    assert bad.errors and not bad.lines
    inv2 = S.calculate_scope3({"user": [{"category": 1, "amount": 100, "unit": "kg", "kg_co2e_per_unit": 2.0, "source_note": "x", "biogenic_kg_per_unit": 1.5}]})
    assert inv2.summary["biogenic_co2_t"] == pytest.approx(0.15) and inv2.summary["total_t"] == pytest.approx(0.2)
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [b for b in at.button if b.key == "sub_s3_pcf"][0].click().run()
    assert not at.exception


def test_cat3_consistency_check():
    import consist3
    d = calc.load_data()
    fuel = calc.calc_fuel(d, "DFO2", 1000, "gallon", "AR6")
    s12 = [l for l in [fuel] if l] + [calc.calc_electricity_location(d, "US-ERCT", 10000, "AR6")]
    res = consist3.check(s12, [], {})
    assert any(x["level"] == "warn" and "Category 3" in x["text"] for x in res)
    assert not any(x["level"] == "warn" for x in consist3.check(s12, [], {3: {"excluded": True, "reason": "x"}}))
    inv = S.calculate_scope3({"tdloss": [{"country_code": "US", "region_id": "US-ERCT", "kwh": 30000}]}, "AR6")
    w = consist3.check(s12, inv.lines, {}, 30000)
    assert any("Grid losses" in x["text"] and "10,000" in x["text"] for x in w)
    assert not any("Grid losses" in x["text"] for x in consist3.check(s12, inv.lines, {}, 10000))


def test_scope_tabs_headers_and_results_views():
    import scopeui
    from streamlit.testing.v1 import AppTest
    html = scopeui.sidebar_html({"scope1_t": 1.0, "scope2_location_t": 2.0, "scope2_market_t": 1.5}, 3.0)
    assert "Scope 1" in html and "Scope 3" in html and "not add" in html
    strip = scopeui.strip_html(S3.categories, {1: {"status": "calculated"}, 13: {"status": "excluded"}})
    assert "vc calc" in strip and "vc excl" in strip and "Upstream" in strip and "Downstream" in strip
    at = AppTest.from_file(APP, default_timeout=120).run()
    for i in (1, 2, 3):
        [b for b in at.button if b.key == f"nav_s{i}"][0].click().run()
        assert not at.exception, i
        assert any("scopehead" in m.value for m in at.markdown), i
    [b for b in at.button if b.key == "nav_s4"][0].click().run()
    for sid in ("res_s1", "res_s2", "s3_res", "res"):
        [b for b in at.button if b.key == f"sub_{sid}"][0].click().run()
        assert not at.exception, sid
    assert [s for s in at.selectbox if s.label == "Go to step"][0].options[3] == "4. Scope 3"


def test_assurance_pack_reconciles_and_lists_sources():
    import io
    import assurance3
    from openpyxl import load_workbook
    d = calc.load_data()
    inputs = {"country": "US", "fuel": [], "electricity": []}
    inv = calc.calculate_inventory({"country": "US", "fuel": [{"fuel_id": "DFO2", "amount": 1000, "unit": "gallon", "label": "boiler"}],
                                    "electricity": [{"label": "site", "region_id": "US-ERCT", "kwh": 50000}]}, "AR6")
    s3inv = S.calculate_scope3(_example_inputs(), "AR6", screening={8: {"excluded": True, "reason": ""}})
    data = assurance3.build(inv, {"country": "US"}, {"org": "T", "year": 2026}, s3inv, _example_inputs(), {8: {"excluded": True, "reason": ""}}, ["GHGP", "SBTI"], "2024", None, "AR6")
    wb = load_workbook(io.BytesIO(data))
    assert {"Read me", "Summary", "Reconciliation", "Scope 1-2 lines", "Scope 3 lines", "Screening", "Factor register", "Checks", "Inputs", "Data fingerprint", "Years"} <= set(wb.sheetnames)
    rec = list(wb["Reconciliation"].iter_rows(min_row=2, values_only=True))
    assert all(r[4] == "Agrees" for r in rec), rec
    reg = [r for r in wb["Factor register"].iter_rows(min_row=2, values_only=True)]
    assert reg and all(r[6] for r in reg if r[0] != "(Scope 1-2)" or r[6] is not None)
    checks = " ".join(str(r[1]) for r in wb["Checks"].iter_rows(min_row=2, values_only=True))
    assert "reason" in checks.lower()


def test_about_learn_standards_pages_render():
    import nav
    from streamlit.testing.v1 import AppTest
    assert not any(sid == "data" for lst in nav.SUBS.values() for sid, _, _ in lst)
    at = AppTest.from_file(APP, default_timeout=120).run()
    [b for b in at.button if b.key == "nav_s5"][0].click().run()
    for sid in ("about", "std"):
        [b for b in at.button if b.key == f"sub_{sid}"][0].click().run()
        assert not at.exception, sid
    [b for b in at.button if b.key == "nav_s6"][0].click().run()
    for sid in ("learn", "crs"):
        [b for b in at.button if b.key == f"sub_{sid}"][0].click().run()
        assert not at.exception, sid
    txt = " ".join(m.value for m in at.markdown)
    assert "Improvement opportunities and limitations" in txt or any("Improvement opportunities and limitations" in h.value for h in at.markdown)
    assert "What this tool does not do" not in txt
    assert "[stLayoutWrapper]" not in nav.css("about", 5) and "stLayoutWrapper" in nav.css("about", 5)


def test_start_page_buttons_and_sector_picker():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    txt = " ".join(m.value for m in at.markdown)
    assert "200+" in txt and "It is not assured, verified or legal advice." in txt and "CO2 + CH4 + N2O" not in txt
    assert not any((b.key or "").startswith("sec_") for b in at.button)
    at2 = AppTest.from_file(APP, default_timeout=120).run()
    [b for b in at2.button if b.key == "act_own"][0].click().run()
    assert at2.session_state["nav_step"] == 1 and not at2.exception
    [b for b in at2.button if b.key == "nav_s0"][0].click().run()
    [b for b in at2.button if b.key == "act_ex"][0].click().run()
    assert at2.session_state["nav_step"] == 4 and not at2.exception


def test_progress_bar_on_every_page_and_start_cleanup():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    txt = " ".join(m.value for m in at.markdown)
    assert "Your data progress" in txt and "collected" in txt
    assert "### Your progress" not in txt and "Where the numbers come from" not in txt
    assert "Method" in txt and "Standards and frameworks mapped" in txt
    [b for b in at.button if b.key == "nav_s2"][0].click().run()
    assert "Your data progress" in " ".join(m.value for m in at.markdown)
    at.sidebar.toggle(key="ex_toggle").set_value(False).run()
    assert "0% collected" in " ".join(m.value for m in at.markdown)


def test_scope3_start_section_category_picker_and_ladder():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    assert not at.exception
    html_all = " ".join(m.value for m in at.markdown)
    assert "Step 1. Answer a few questions" in html_all and "Step 2. Pick your reporting framework" in html_all and "How it works: 4 simple steps" in html_all and "Step 3. Screen your 15 categories" in html_all
    assert "s3i-story" in html_all and "The 15 categories" in html_all
    [b for b in at.button if b.key == "cat_5"][0].click().run()
    assert not at.exception
    txt = " ".join(m.value for m in at.markdown)
    assert "Data you need" in txt and "s3i-lad" in txt


def test_scope1_and_2_source_tiles_add_and_remove_lines():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s1"][0].click().run()
    assert not at.exception
    [n for n in at.number_input if n.key == "f_stat_amt"][0].set_value(1000.0).run()
    assert any("Result for this entry" in m.value for m in at.markdown)           # live result before adding
    [b for b in at.button if b.key == "add_stat"][0].click().run()
    assert not at.exception and len(at.session_state["ln_stat"]) == 1
    assert any("in-card" in m.value for m in at.markdown)
    [b for b in at.button if b.key == "src1_ref"][0].click().run()
    assert [n for n in at.number_input if n.key == "f_ref_amt"]
    [b for b in at.button if b.key == "nav_s2"][0].click().run()
    [n for n in at.number_input if n.key == "f_ele_kwh"][0].set_value(50000.0).run()
    [b for b in at.button if b.key == "add_ele"][0].click().run()
    assert not at.exception and len(at.session_state["ln_ele"]) == 1
    [b for b in at.button if b.key == "del_ele_0"][0].click().run()
    assert len(at.session_state["ln_ele"]) == 0


def test_quick_questions_tick_categories_and_open_pages():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=90).run()
    [b for b in at.button if b.key == "nav_s3"][0].click().run()
    [r for r in at.radio if r.key == "q_travel"][0].set_value("Yes").run()
    [r for r in at.radio if r.key == "q_waste"][0].set_value("Yes").run()
    [r for r in at.radio if r.key == "q_sell"][0].set_value("No").run()
    [c for c in at.checkbox if c.key == "q_mark_no"][0].check().run()
    [b for b in at.button if b.key == "s3_q_apply"][0].click().run()
    assert not at.exception
    df = at.session_state["s3_screen_df"].set_index("Cat")
    assert df.loc[6, "Relevant"] and df.loc[5, "Relevant"] and not df.loc[1, "Relevant"]
    assert df.loc[10, "Exclude"] and "Does not apply" in df.loc[10, "Reason if excluded"] and not df.loc[1, "Exclude"]
    [b for b in at.button if b.key == "qg_s3_trv"][0].click().run()
    assert not at.exception
