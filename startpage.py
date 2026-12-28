"""Start page: live total card, scope donut, big action buttons, sector picker and the 'at a glance' block.
One palette across the site: deep green ink, green accent, mint surfaces, and the three scope colours from scopeui."""
from __future__ import annotations

import html

import streamlit as st

import nav
import scopeui
import sector3

INK, GREEN, MINT, EDGE = "#0b4a2d", "#1f9d55", "#e6f6ec", "#d3e8da"

CSS = f"""<style>
.tc-card {{background:#fff; border:1px solid {EDGE}; border-radius:18px; padding:20px 24px; box-shadow:0 2px 8px rgba(20,80,50,.08);}}
.tc-total {{background:{INK}; color:#fff; border-radius:18px; padding:22px 26px; animation:pop .6s ease both; min-height:210px;}}
.tc-total .k {{font-size:.8rem; letter-spacing:.1em; opacity:.8;}}
.tc-total .v {{font-size:3.2rem; font-weight:700; line-height:1.1; margin:4px 0 0 0;}} .tc-total .v span {{font-size:1.2rem; font-weight:500; margin-left:6px;}}
.tc-total .s {{margin-top:10px; font-size:.95rem; opacity:.92;}}
.tc-total .p {{display:inline-block; margin:12px 8px 0 0; background:rgba(255,255,255,.16); border-radius:999px; padding:3px 12px; font-size:.82rem;}}
.tc-donut {{display:flex; align-items:center; gap:22px;}}
.tc-donut .lg div {{font-size:.95rem; line-height:2; color:{INK};}} .tc-donut .lg i {{display:inline-block; width:12px; height:12px; border-radius:3px; margin-right:8px;}}
.tc-h {{font-size:1.25rem; font-weight:700; color:{INK}; margin:6px 0 2px 0;}} .tc-sub {{color:#4a6b58; font-size:.92rem; margin:0 0 10px 0;}}
.tc-hero {{background:{MINT}; border:1px solid {EDGE}; border-radius:18px; padding:22px 26px; margin-bottom:12px;}}
.tc-hero p {{font-size:1.35rem; font-weight:600; color:{INK}; margin:0 0 14px 0; line-height:1.4;}}
.tc-nums {{display:flex; gap:12px; flex-wrap:wrap;}}
.tc-nums div {{flex:1; min-width:140px; background:#fff; border-radius:14px; padding:14px; text-align:center; border:1px solid {EDGE};}}
.tc-nums b {{display:block; font-size:2rem; color:{GREEN}; line-height:1.1;}} .tc-nums span {{font-size:.85rem; color:#4a6b58;}}
.tc-tiles {{display:flex; gap:12px; flex-wrap:wrap; margin:12px 0;}}
.tc-tiles div {{flex:1; min-width:180px; color:#fff; border-radius:16px; padding:16px 18px;}}
.tc-tiles b {{display:block; font-size:1.15rem;}} .tc-tiles span {{font-size:.9rem; opacity:.95;}}
.tc-two {{display:flex; gap:12px; flex-wrap:wrap;}}
.tc-two > div {{flex:1; min-width:260px; border-radius:16px; padding:16px 20px; border:1px solid {EDGE}; background:#fff;}}
.tc-two h4 {{margin:0 0 8px 0; color:{INK};}} .tc-two ul {{margin:0; padding-left:18px; color:#1c3a2a; line-height:1.8; font-size:.95rem;}}
.tc-two .no {{background:#fffbeb; border-color:#f3dc9a;}} .tc-two .no h4 {{color:#7c4a03;}} .tc-two .no p {{margin:0; color:#5b3a02; font-size:1rem; font-weight:600;}}
.tc-src {{display:flex; gap:8px; flex-wrap:wrap; margin:12px 0 4px 0;}}
.tc-src span {{background:#fff; border:1px solid {EDGE}; border-radius:10px; padding:7px 14px; font-weight:600; color:{INK}; font-size:.9rem;}}
.tc-method {{display:flex; gap:12px; flex-wrap:wrap; margin-top:14px;}}
.tc-method > div {{flex:1; min-width:260px; background:{INK}; color:#fff; border-radius:16px; padding:18px 22px;}}
.tc-method h4 {{margin:0 0 8px 0; font-size:1.15rem; font-weight:800; letter-spacing:.02em; color:#9be7b8;}}
.tc-method p {{margin:0; font-size:1.02rem; line-height:1.6;}}
.tc-note {{font-size:.85rem; color:#4a6b58; margin:6px 0 0 0;}}
div[class*="st-key-act_"] .stButton > button {{height:92px; border-radius:18px; font-size:1.1rem; font-weight:600; border:1.5px solid {EDGE}; background:#fff; color:{INK};}}
div[class*="st-key-act_"] .stButton > button:hover {{border-color:{GREEN}; background:#f3fbf6;}}
.st-key-act_ex .stButton > button {{background:{GREEN}; color:#fff; border-color:{GREEN};}} .st-key-act_ex .stButton > button:hover {{background:{INK}; color:#fff;}}
div[class*="st-key-sec_"] .stButton > button {{height:64px; border-radius:14px; background:{MINT}; border:1px solid {EDGE}; color:{INK}; font-weight:600;}}
div[class*="st-key-sec_"] .stButton > button:hover {{border-color:{GREEN}; background:#fff;}}
@media (max-width:700px) {{.tc-total .v {{font-size:2.4rem;}} .tc-hero p {{font-size:1.1rem;}}}}
</style>"""

SECTORS = [("Real estate and offices", ":material/apartment:", "Real estate (Building owners)"),
           ("Logistics and transport", ":material/local_shipping:", "Transport services"),
           ("Manufacturing (capital goods)", ":material/precision_manufacturing:", "Capital goods"),
           ("Food, beverage and tobacco", ":material/restaurant:", "Food, beverage and tobacco"),
           ("Construction", ":material/construction:", "Construction (Construction contractors)"),
           ("Chemicals", ":material/science:", "Chemicals")]


def donut_svg(vals: dict) -> str:
    tot = sum(max(v, 0) for v in vals.values())
    r = "15.9155"
    if tot <= 0:
        return f'<svg width="150" height="150" viewBox="0 0 42 42" role="img" aria-label="Empty chart"><circle cx="21" cy="21" r="{r}" fill="none" stroke="{EDGE}" stroke-width="6"/></svg>'
    off, segs = 25.0, []
    for k in (1, 2, 3):
        p = max(vals[k], 0) / tot * 100
        segs.append(f'<circle cx="21" cy="21" r="{r}" fill="none" stroke="{scopeui.COL[k]}" stroke-width="6" stroke-dasharray="{p:.2f} {100 - p:.2f}" stroke-dashoffset="{off:.2f}"/>')
        off -= p
    lab = ", ".join(f"Scope {k} {max(vals[k], 0) / tot * 100:.0f} percent" for k in (1, 2, 3))
    return f'<svg width="150" height="150" viewBox="0 0 42 42" role="img" aria-label="Donut chart: {lab}">{"".join(segs)}</svg>'


def total_card(s12: float, s3: float, cars: float, has_data: bool) -> str:
    v = f"{s12:,.1f}" if has_data else "0"
    eq = f"About {cars:,.0f} cars driven for a year (US EPA average)" if cars > 0 else "Load the example or add data to see your total"
    return (f'<div class="tc-total"><div class="k">YOUR FOOTPRINT SO FAR</div><div class="v">{v}<span>t CO2e</span></div>'
            f'<div class="s">Scope 1 + Scope 2, location-based</div><span class="p">{html.escape(eq)}</span>'
            f'<span class="p">Scope 3: {s3:,.1f} t, shown separately</span></div>')


def donut_card(vals: dict) -> str:
    tot = sum(max(v, 0) for v in vals.values())
    lg = "".join(f'<div><i style="background:{scopeui.COL[k]}"></i>Scope {k}: {max(vals[k], 0) / tot * 100:.0f}%</div>' for k in (1, 2, 3)) if tot > 0 else \
        '<div>No data yet</div>'
    return f'<div class="tc-card tc-donut"><div>{donut_svg(vals)}</div><div class="lg"><div class="tc-h" style="margin:0">Share of all three scopes</div>{lg}</div></div>'


def _pick_sector(label: str, s3) -> None:
    import pandas as pd
    pk = next(p for p in sector3.load_packs() if p["label"] == label)
    if "s3_screen_df" not in st.session_state:
        st.session_state["s3_screen_df"] = pd.DataFrame([{"Cat": c, "Name": r["name"], "Relevant": False, "Size": False, "Influence": False, "Risk": False,
                                                          "Stakeholders": False, "Outsourced": False, "Exclude": False, "Reason if excluded": ""} for c, r in s3.categories.items()])
    df0 = st.session_state["s3_screen_df"].copy()
    df0["Relevant"] = df0["Cat"].isin(pk["cats"]) | df0["Relevant"]
    st.session_state["s3_screen_df"] = df0
    st.session_state["s3_screen_n"] = st.session_state.get("s3_screen_n", 0) + 1
    st.session_state["s3_pack_used"] = pk["label"]
    nav._go_sub(3, "s3_scr")


def _go_example() -> None:
    st.session_state["ex_toggle"] = True
    nav._go_step(4)


def _go_own() -> None:
    st.session_state["ex_toggle"] = False
    nav._go_step(1)


def _go_learn() -> None:
    nav._go_sub(5, "learn")


def glance_html() -> str:
    t = scopeui
    tiles = "".join(f'<div style="background:{t.COL[k]}"><b>Scope {k}</b><span>{d}</span></div>'
                    for k, d in ((1, "What you burn"), (2, "What you buy"), (3, "Your value chain")))
    nums = "".join(f"<div><b>{a}</b><span>{b}</span></div>" for a, b in (("200+", "countries"), ("1,800+", "emission factors"), ("40+", "standards mapped")))
    does = "".join(f"<li>{x}</li>" for x in (
        "Calculates Scope 1, 2 and 3, with grid data for 200+ countries",
        "Shows the factor, source and standard behind every line",
        "Bulk upload, supplier requests, target tracking and product footprints",
        "Exports Word, Excel, audit trail and assurance-pack files",
        "Free and open source, with no paid database"))
    return (f'<div class="tc-hero"><p>Measure, trace and report your greenhouse gas emissions. Free, and built for students, professionals and academics.</p>'
            f'<div class="tc-nums">{nums}</div></div><div class="tc-tiles">{tiles}</div>'
            f'<div class="tc-two"><div><h4>What it does</h4><ul>{does}</ul></div>'
            f'<div class="no"><h4>What it does not do</h4><p>It is not assured, verified or legal advice.</p></div></div>'
            f'<div class="tc-method"><div><h4>Method</h4><p><b>GHG Protocol</b> Corporate Standard, Scope 2 Guidance and Scope 3 Standard, with <b>IPCC AR5 or AR6</b> warming values.</p></div>'
            f'<div><h4>Standards and frameworks mapped</h4><p>Each one has a checklist in the app: <b>IFRS S2</b> · <b>ESRS</b> · <b>GRI</b> · <b>CDP</b> · <b>SBTi</b> · <b>California SB 253</b></p></div></div>')


def render(S: dict, s3_total: float, has_data: bool, cars: float, s3) -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    vals = {1: S["scope1_t"], 2: S["scope2_location_t"], 3: s3_total}
    a, b = st.columns([3, 2])
    a.markdown(total_card(max(S["scope1_t"] + S["scope2_location_t"], 0.0), s3_total, cars, has_data), unsafe_allow_html=True)
    b.markdown(donut_card(vals), unsafe_allow_html=True)
    st.markdown('<div class="tc-h" style="margin-top:18px">What would you like to do?</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    c1.button("Try the example", icon=":material/play_circle:", key="act_ex", use_container_width=True, on_click=_go_example)
    c2.button("Use my own numbers", icon=":material/edit:", key="act_own", use_container_width=True, on_click=_go_own)
    c3.button("Learn the basics", icon=":material/school:", key="act_learn", use_container_width=True, on_click=_go_learn)
    st.markdown('<div class="tc-h" style="margin-top:18px">Start from your sector</div><p class="tc-sub">One click ticks the Scope 3 categories CDP lists for that sector and opens the screening page. It is a starting point; you can change every tick.</p>', unsafe_allow_html=True)
    cols = st.columns(3)
    for i, (name, icon, label) in enumerate(SECTORS):
        cols[i % 3].button(name, icon=icon, key=f"sec_{i}", use_container_width=True, on_click=_pick_sector, args=(label, s3))
    st.markdown('<div class="tc-h" style="margin-top:18px">About this tool at a glance</div>', unsafe_allow_html=True)
    st.markdown(glance_html(), unsafe_allow_html=True)


def progress_html(items: list, example: bool) -> str:
    """items: (label, detail, done, colour). A slim bar for the whole page, one block per data step."""
    done = sum(1 for _, _, d, _ in items if d)
    pct = round(done / len(items) * 100)
    segs = "".join(
        f'<div class="pgseg"><div class="pgb" style="background:{c if d else "#dfe9e3"}"></div>'
        f'<div class="pgl"><b style="color:{c if d else "#7a8f83"}">{"&#10003; " if d else ""}{html.escape(lab)}</b><span>{html.escape(det)}</span></div></div>'
        for lab, det, d, c in items)
    tag = " (example data)" if example else ""
    return (f'<style>.pg{{background:#fff;border:1px solid {EDGE};border-radius:14px;padding:10px 16px 8px;margin:0 0 10px 0;}}'
            f'.pgh{{display:flex;justify-content:space-between;font-size:.85rem;color:{INK};margin-bottom:6px;}}.pgh b{{font-weight:700;}}'
            f'.pgr{{display:flex;gap:8px;}}.pgseg{{flex:1;min-width:0;}}.pgb{{height:8px;border-radius:4px;transition:background .4s;}}'
            f'.pgl{{margin-top:4px;line-height:1.25;}}.pgl b{{display:block;font-size:.8rem;}}.pgl span{{font-size:.72rem;color:#5e7a6a;}}'
            f'@media (max-width:700px){{.pgl span{{display:none;}}}}</style>'
            f'<div class="pg"><div class="pgh"><b>Your data progress{tag}</b><b>{pct}% collected</b></div><div class="pgr">{segs}</div></div>')
