"""Custom navigation: chevron step bar (main steps) and icon tiles (inside each step).
Every page area is a keyed container; CSS hides the ones that are not active."""
from __future__ import annotations

import streamlit as st

STEPS = ["Start", "Scope 1", "Scope 2", "Scope 3", "Results", "Do more", "Learn"]
# step index -> list of (id, material icon, label)
SUBS = {
    1: [("in1", "local_fire_department", "Fuel and leaks"), ("quick", "bolt", "Quick try")],
    2: [("in2", "electric_bolt", "Electricity and heat")],
    3: [("s3_scr", "fact_check", "1. Screen"), ("s3_trv", "flight", "Travel and commuting"), ("s3_frt", "local_shipping", "Freight"),
        ("s3_wst", "recycling", "Waste"), ("s3_eng", "bolt", "Fuel and energy"), ("s3_buy", "shopping_cart", "Purchases"),
        ("s3_oth", "account_tree", "Other categories"), ("s3_imp", "upload_file", "Bulk upload"), ("s3_sup", "mail", "Supplier requests"),
        ("s3_tgt", "flag", "Target tracker"), ("s3_cf", "public", "Country factors"), ("s3_pcf", "inventory_2", "Product footprint"),
        ("s3_act", "trending_down", "Improve and act")],
    4: [("res", "bar_chart", "All scopes"), ("res_s1", "local_fire_department", "Scope 1"), ("res_s2", "electric_bolt", "Scope 2"),
        ("s3_res", "insights", "Scope 3"), ("whatif", "tune", "What-if")],
    5: [("plan", "savings", "Plan cuts"), ("track", "timeline", "Track years"), ("sites", "factory", "Many sites"),
        ("cmp", "public", "Compare countries"), ("rep", "description", "Report"), ("std", "verified", "Standards and data"),
        ("about", "info", "About")],
    6: [("learn", "school", "Basics"), ("crs", "menu_book", "Micro-courses")],
}
HINTS = {1: "Fuel burnt on site, company vehicles and leaks. Start with Quick try if you just want to see how it works.",
         2: "Electricity, steam, heat or cooling you buy.",
         3: "Everything outside your own sites: travel, freight, waste, purchases and more. Start with Screen.",
         4: "Your totals, one scope at a time. Scopes are shown side by side and never added together.",
         5: "Extra tools. You do not need these to get your answer.",
         6: "Learn the basics, then try ten short hands-on micro-courses."}
SCOPE_COL = {1: "#166534", 2: "#0f766e", 3: "#65a30d"}
ALL_PANELS = ["start"] + [i for lst in SUBS.values() for i, _, _ in lst]


def step_of(sub_id: str) -> int:
    for st_i, lst in SUBS.items():
        if any(i == sub_id for i, _, _ in lst):
            return st_i
    return 0


def _go_step(i: int) -> None:
    st.session_state["nav_step"] = i


def _go_sub(step: int, sid: str) -> None:
    st.session_state["nav_step"] = step
    st.session_state[f"nav_sub_{step}"] = sid


def _go_mobile() -> None:
    labels = [f"{i + 1}. {n}" for i, n in enumerate(STEPS)]
    st.session_state["nav_step"] = labels.index(st.session_state["nav_mobile"])


def active_panel() -> str:
    step = st.session_state.get("nav_step", 0)
    if step == 0:
        return "start"
    return st.session_state.get(f"nav_sub_{step}", SUBS[step][0][0])


def tiles_inline() -> bool:
    """On the Scope 3 Screen page the sub-page tiles are drawn inside the page, after the sector picker."""
    return st.session_state.get("nav_step", 0) == 3 and active_panel() == "s3_scr"


def render_tiles(step: int) -> None:
    items = SUBS[step]
    items = items if len(items) > 1 else []
    with st.container(key="subtiles"):
        for row in range(0, len(items), 5):
            chunk = items[row:row + 5]
            cs = st.columns(5)
            for c, (sid, icon, label) in zip(cs, chunk):
                c.button(label, icon=f":material/{icon}:", key=f"sub_{sid}", on_click=_go_sub, args=(step, sid), use_container_width=True)


def css(active: str, step: int) -> str:
    # hide the keyed panel AND its wrapper: an empty wrapper still adds a flex gap, which showed as a huge blank space
    out = [f".st-key-p_{p} {{display:none;}} [data-testid=\"stLayoutWrapper\"]:has(> .st-key-p_{p}) {{display:none;}}" for p in ALL_PANELS if p != active]
    if step not in (1, 2, 3):
        out.append('[data-testid="stLayoutWrapper"]:has(> .st-key-scope_head) {display:none;}')
    out.append(f".st-key-nav_s{step} .stButton > button {{background:{SCOPE_COL.get(step, '#1f9d55')} !important; color:#fff !important; font-weight:600;}}")
    for i in range(step):
        out.append(f".st-key-nav_s{i} .stButton > button {{background:#e6f6ec !important; color:#0b4a2d !important;}}")
    if step in SUBS:
        out.append(f".st-key-sub_{active} .stButton > button {{background:#e6f6ec !important; border-color:#1f9d55 !important; color:#0b4a2d !important;}}"
                   f".st-key-sub_{active} .stButton > button span[data-testid='stIconMaterial'] {{background:#1f9d55 !important; color:#fff !important;}}")
    return "<style>" + "\n".join(out) + "</style>"


def render() -> dict:
    """Draw both navigation bars and return {panel id: container}."""
    step = st.session_state.get("nav_step", 0)
    labels = [f"{i + 1}. {n}" for i, n in enumerate(STEPS)]
    with st.container(key="nav_desktop"):
        cols = st.columns(len(STEPS), gap=None)
        for i, (c, name) in enumerate(zip(cols, STEPS)):
            c.button(f"{i + 1}. {name}", key=f"nav_s{i}", on_click=_go_step, args=(i,), use_container_width=True)
    with st.container(key="nav_mobile_box"):
        st.session_state["nav_mobile"] = labels[step]
        st.selectbox("Go to step", labels, key="nav_mobile", on_change=_go_mobile, label_visibility="collapsed")
    if step in SUBS:
        st.caption(HINTS[step])
        if not tiles_inline():
            render_tiles(step)
    head = st.container(key="scope_head")
    panels = {p: st.container(key=f"p_{p}") for p in ALL_PANELS}
    panels["_head"] = head
    st.markdown(css(active_panel(), step), unsafe_allow_html=True)
    return panels
