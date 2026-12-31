"""Micro-courses: content integrity, progress code, and every course opens and runs its activity in the real app."""
import pytest
from streamlit.testing.v1 import AppTest

import courses as C

APP = "../app.py"


def test_ten_courses_with_complete_content():
    assert len(C.COURSES) == 10 and len({c["id"] for c in C.COURSES}) == 10
    import nav
    valid = {sid for lst in nav.SUBS.values() for sid, _, _ in lst}
    for c in C.COURSES:
        assert c["hook"] and len(c["lesson"]) == 3 and callable(c["act"]) and c["sources"], c["id"]
        assert len(c["checks"]) == 3, c["id"]
        for q, opts, ans, why in c["checks"]:
            assert len(opts) == 3 and 0 <= ans < 3 and len(set(opts)) == 3 and why, (c["id"], q)
        step, sid, _ = c["link"]
        assert step in range(len(nav.STEPS)) and (sid is None or sid in valid), c["id"]
        for _, url in c["sources"]:
            assert url.startswith("https://")


def test_progress_code_round_trip_and_rejects_bad_codes():
    done = {"c1": True, "c4": True, "c10": True}
    code = C.code_of(done)
    assert code == "TC1-1001000001-3"
    assert C.decode(code) == done
    for bad in ("", "TC1-1001000001-4", "TC1-100100000-3", "XX1-1001000001-3", "TC1-10010000a1-3", "nonsense"):
        assert C.decode(bad) is None


def _open_course(at, n, stage_clicks):
    [b for b in at.button if b.key == "nav_s6"][0].click().run()
    [b for b in at.button if b.key == "sub_crs"][0].click().run()
    [b for b in at.button if b.key == f"crs_open_c{n}"][0].click().run()
    for _ in range(stage_clicks):
        [b for b in at.button if b.key == "crs_next"][0].click().run()
    assert not at.exception, n


@pytest.mark.parametrize("n", range(1, 11))
def test_every_course_opens_and_its_activity_renders(n):
    at = AppTest.from_file(APP, default_timeout=120).run()
    _open_course(at, n, 2)  # stage 3: Try it
    assert not at.exception, n


def _pass_course(at, n):
    c = C.BY_ID[f"c{n}"]
    _open_course(at, n, 3)  # stage 4: Check
    for i, (q, opts, ans, _) in enumerate(c["checks"]):
        [r for r in at.radio if r.key == f"ck_{c['id']}_{i}"][0].set_value(opts[ans])
    at.run()
    [b for b in at.button if b.key == f"crs_grade_{c['id']}"][0].click().run()
    assert not at.exception


def test_passing_the_check_marks_complete_and_wrong_answers_do_not():
    at = AppTest.from_file(APP, default_timeout=120).run()
    _open_course(at, 3, 3)
    for i in range(3):  # all wrong
        c = C.BY_ID["c3"]
        q, opts, ans, _ = c["checks"][i]
        wrong = next(o for j, o in enumerate(opts) if j != ans)
        [r for r in at.radio if r.key == f"ck_c3_{i}"][0].set_value(wrong)
    at.run()
    [b for b in at.button if b.key == "crs_grade_c3"][0].click().run()
    assert not at.session_state["crs_done"].get("c3")
    for i in range(3):
        q, opts, ans, _ = C.BY_ID["c3"]["checks"][i]
        [r for r in at.radio if r.key == f"ck_c3_{i}"][0].set_value(opts[ans])
    at.run()
    [b for b in at.button if b.key == "crs_grade_c3"][0].click().run()
    assert at.session_state["crs_done"]["c3"] is True


def test_restore_progress_code_in_app():
    at = AppTest.from_file(APP, default_timeout=120).run()
    [b for b in at.button if b.key == "nav_s6"][0].click().run()
    [b for b in at.button if b.key == "sub_crs"][0].click().run()
    [t for t in at.text_input if t.key == "crs_code_in"][0].set_value("TC1-1100000000-2").run()
    [b for b in at.button if b.key == "crs_restore"][0].click().run()
    assert at.session_state["crs_done"] == {"c1": True, "c2": True}
    assert not at.exception


def test_gwp_activity_matches_data_file():
    import calc
    D = calc.load_data()
    assert calc.gwp_value(D, "CH4", "AR5") == 28 and calc.gwp_value(D, "CH4", "AR6") == 27.0
