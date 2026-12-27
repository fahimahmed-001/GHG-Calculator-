import io

from PIL import Image
from streamlit.testing.v1 import AppTest

import polish
import theme


def _size(png):
    return Image.open(io.BytesIO(png)).size


def test_story_card_is_linkedin_size_png():
    png = polish.story_card_png("Test Co", 2026, "United States", "AR6", 24.0, 18.0, 9.0)
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and _size(png) == (1200, 630)


def test_story_card_edge_cases_do_not_crash():
    for s1, s2 in ((0, 0), (5, 0), (0, 5), (0.0004, 0.0003), (1e6, 2e6)):
        assert _size(polish.story_card_png("", 2026, "Canada", "AR5", s1, s2, 0)) == (1200, 630)


def test_unit_classes():
    assert polish.unit_class("kWh") == "en" and polish.unit_class("litre") == "vol"
    assert polish.unit_class("kg") == "mass" and polish.unit_class("mile") == "dist" and polish.unit_class("zzz") == "oth"


def test_table_escapes_html():
    h = polish.results_table_html([{"scope": "Scope 1", "activity": "<b>x</b>", "label": "", "amount": 1.0, "unit": "kg",
                                    "co2e_t": 1.0, "factor": "f", "source": "s"}])
    assert "<b>x</b>" not in h and "&lt;b&gt;" in h


def test_night_hero_differs_and_day_unchanged_colors():
    day, night = polish.hero_variant(theme.HERO, False), polish.hero_variant(theme.HERO, True)
    assert "#070d24" in night and "#070d24" not in day and "star" in night


def test_badges_not_earned_without_data():
    class Inv:
        lines = []
    assert not any(on for _, _, on in polish.badges(Inv(), False, False))


def test_mobile_menu_and_night_toggle_run():
    at = AppTest.from_file("../app.py", default_timeout=60).run()
    assert not at.exception
    sel = [s for s in at.selectbox if s.label == "Go to step"][0]
    sel.select("3. See results").run()
    assert not at.exception and at.session_state["nav_step"] == 2
    [t for t in at.toggle if t.label == "Night banner"][0].set_value(True).run()
    assert not at.exception
