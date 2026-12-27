"""Custom navigation: chevron step bar (main steps) and icon tiles (inside each step).
Every page area is a keyed container; CSS hides the ones that are not active."""
from __future__ import annotations

import streamlit as st

STEPS = ["Start", "Add numbers", "See results", "Scope 3", "Do more"]
# step index -> list of (id, material icon, label)
SUBS = {
    1: [("quick", "bolt", "Quick try"), ("in1", "local_fire_department", "Fuel and leaks"), ("in2", "electric_bolt", "Electricity and heat")],
    2: [("res", "bar_chart", "My results"), ("whatif", "tune", "What-if")],
    3: [("s3_scr", "fact_check", "1. Screen"), ("s3_trv", "flight", "Travel and commuting"), ("s3_frt", "local_shipping", "Freight"),
        ("s3_wst", "recycling", "Waste"), ("s3_eng", "bolt", "Fuel and energy"), ("s3_buy", "shopping_cart", "Purchases"),
        ("s3_oth", "account_tree", "Other categories"), ("s3_res", "insights", "Scope 3 results")],
    4: [("plan", "savings", "Plan cuts"), ("track", "timeline", "Track years"), ("sites", "factory", "Many sites"),
        ("cmp", "public", "Compare countries"), ("rep", "description", "Report"), ("std", "verified", "Standards"),
        ("data", "database", "Data and sources"), ("learn", "school", "Learn"), ("about", "info", "About")],
}
HINTS = {1: "Add what you used. Start with Quick try if you just want to see how it works.",
         2: "Your totals, and sliders to test ideas.",
         3: "Everything outside your own sites: travel, freight, waste, purchases and more. Start with Screen.",
         4: "Extra tools. You do not need these to get your answer."}
ALL_PANELS = ["start"] + [i for lst in SUBS.values() for i, _, _ in lst]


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


def css(active: str, step: int) -> str:
    out = [f".st-key-p_{p} {{display:none;}}" for p in ALL_PANELS if p != active]
    out.append(f".st-key-nav_s{step} .stButton > button {{background:#1f9d55 !important; color:#fff !important; font-weight:600;}}")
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
        items = SUBS[step]
        with st.container(key="subtiles"):
            for row in range(0, len(items), 5):
                chunk = items[row:row + 5]
                cs = st.columns(5)
                for c, (sid, icon, label) in zip(cs, chunk):
                    c.button(label, icon=f":material/{icon}:", key=f"sub_{sid}", on_click=_go_sub, args=(step, sid), use_container_width=True)
    panels = {p: st.container(key=f"p_{p}") for p in ALL_PANELS}
    st.markdown(css(active_panel(), step), unsafe_allow_html=True)
    return panels
