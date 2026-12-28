"""Smoke tests for the Streamlit app (no browser needed)."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit.testing.v1")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def _app(example=True):
    at = AppTest.from_file(APP, default_timeout=60).run()
    if example:
        at.sidebar.toggle(key="ex_toggle").set_value(True).run()
    return at


def test_app_runs_with_example_data():
    at = _app()
    assert not at.exception
    assert not at.error
    totals = {m.label: m.value for m in at.metric}
    assert totals["Scope 1 (t CO2e)"] == "29.91"


def test_quick_calc_gasoline_100_gallons():
    at = _app()
    [r for r in at.radio if r.label == "What did you use?"][0].set_value("Vehicle fuel").run()
    results = [m.value for m in at.metric if m.label == "Result (kg CO2e)"]
    assert results == ["878.0"]  # 100 gal x 8.78 kg CO2 per gal (EPA Hub 2025)


def test_whatif_full_certificates_zero_market_based():
    at = _app()
    at.slider(key="wi_ren").set_value(100).run()
    assert not at.exception
    market = [m.value for m in at.metric if m.label == "Scope 2 market-based (t)"]
    assert market == ["0.0000"]


def test_no_example_data_shows_warning_not_error():
    at = _app(example=False)
    assert not at.exception
    assert any("Nothing here yet" in m.value for m in at.markdown)


def test_quick_calc_vehicle_miles():
    at = _app()
    [r for r in at.radio if r.label == "What did you use?"][0].set_value("Vehicle miles (CH4 and N2O)").run()
    assert not at.exception and not at.error
    results = [m.value for m in at.metric if m.label == "Result (kg CO2e)"]
    assert results == ["5.2"]  # 10,000 miles, passenger car 2020: 5.172 kg, shown to 1 decimal


def test_country_switch_to_canada_has_no_errors():
    at = _app()
    [s for s in at.sidebar.selectbox if s.label == "Country"][0].select("CA").run()
    assert not at.exception
    assert not at.sidebar.warning  # Canada now has fuels, vehicle fuels and grid regions
    radio = [r for r in at.radio if r.label == "What did you use?"][0]
    radio.set_value("Fuel in equipment").run()
    assert not at.exception and not at.error
    assert [m.value for m in at.metric if m.label == "Result (kg CO2e)"]  # natural gas 1000 m3 default gives a result
    [r for r in at.radio if r.label == "What did you use?"][0].set_value("Vehicle miles (CH4 and N2O)").run()
    assert not at.exception  # no Canadian vehicle table: shows a note instead of failing


def test_country_switch_to_germany_uses_eu_fuels_and_grid():
    at = _app()
    [s for s in at.sidebar.selectbox if s.label == "Country"][0].select("DE").run()
    assert not at.exception
    radio = lambda: [r for r in at.radio if r.label == "What did you use?"][0]
    radio().set_value("Fuel in equipment").run()
    assert not at.exception and not at.error
    radio().set_value("Electricity").run()
    assert not at.exception and not at.error
    res = [m.value for m in at.metric if m.label == "Result (kg CO2e)"]
    assert res == ["3,290.0"]  # default 10,000 kWh x 329 g/kWh


def test_country_switch_to_uk_works():
    at = _app()
    [s for s in at.sidebar.selectbox if s.label == "Country"][0].select("GB").run()
    assert not at.exception
    radio = lambda: [r for r in at.radio if r.label == "What did you use?"][0]
    radio().set_value("Fuel in equipment").run()
    assert not at.exception and not at.error
    radio().set_value("Electricity").run()
    assert not at.exception and not at.error
    assert [m.value for m in at.metric if m.label == "Result (kg CO2e)"] == ["1,309.6"]


def test_country_switch_to_australia_and_singapore():
    for code, expect in (("AU", "6,000.0"), ("SG", "4,020.0")):
        at = _app()
        [s for s in at.sidebar.selectbox if s.label == "Country"][0].select(code).run()
        assert not at.exception
        radio = lambda: [r for r in at.radio if r.label == "What did you use?"][0]
        radio().set_value("Electricity").run()
        assert not at.exception and not at.error
        res = [m.value for m in at.metric if m.label == "Result (kg CO2e)"]
        assert res == [expect]


def test_site_starts_blank_and_example_fills_all_scopes():
    at = _app(example=False)
    assert not at.exception and at.toggle(key="ex_toggle").value is False
    assert at.session_state["s3_physical"] == [] and at.session_state["s3_spend"] == []
    assert {m.label: m.value for m in at.metric}["Scope 1 (t CO2e)"] in ("0.00", "0", "0.0", "0.0000")
    at.sidebar.toggle(key="ex_toggle").set_value(True).run()
    assert not at.exception
    assert at.session_state["s3_physical"] and at.session_state["s3_spend"] and at.session_state["s3_screen_df"]["Relevant"].any()
    assert {m.label: m.value for m in at.metric}["Scope 1 (t CO2e)"] == "29.91"
    at.sidebar.toggle(key="ex_toggle").set_value(False).run()
    assert at.session_state["s3_physical"] == [] and not at.session_state["s3_screen_df"]["Relevant"].any()
