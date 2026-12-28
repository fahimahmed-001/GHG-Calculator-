"""One colour per scope, scope headers with live totals, value-chain strip, chips and the results-by-scope views."""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st

import nav

COL = {1: "#166534", 2: "#0f766e", 3: "#65a30d"}      # Scope 1 deep green, Scope 2 teal, Scope 3 lime
LIGHT = {1: "#dcfce7", 2: "#ccfbf1", 3: "#ecfccb"}
WHAT = {1: "Direct emissions from things you own or control: fuel burnt on site, company vehicles and leaked refrigerants.",
        2: "Indirect emissions from the electricity, steam, heat or cooling you buy.",
        3: "Everything else in your value chain: what you buy, travel, freight, waste and what happens to your products."}
NAME = {1: "Scope 1", 2: "Scope 2", 3: "Scope 3"}


def fmt(v: float) -> str:
    return f"{v:,.1f}" if abs(v) >= 100 else f"{v:,.2f}"


def totals(S: dict, s3_t: float) -> dict:
    return {1: S["scope1_t"], 2: S["scope2_location_t"], 3: s3_t}


def sidebar_html(S: dict, s3_t: float) -> str:
    t = totals(S, s3_t)
    rows = "".join(f'<div class="sr"><span class="dot" style="background:{COL[k]}"></span><span class="sn">{NAME[k]}</span><span class="sv">{fmt(v)}</span></div>' for k, v in t.items())
    mk = S.get("scope2_market_t")
    mrow = f'<div class="sr sub"><span class="sn">Scope 2, market-based</span><span class="sv">{fmt(mk)}</span></div>' if mk is not None else ""
    return (f'<div class="live"><div class="lk">Your footprint right now (t CO2e)</div>{rows}{mrow}'
            f'<div class="ls" style="display:block;margin-top:6px">Shown separately. The GHG Protocol does not add Scope 3 to Scopes 1 and 2.</div></div>')


def _top3(lines, key) -> list:
    agg = {}
    for l in lines:
        agg[key(l)] = agg.get(key(l), 0.0) + l.co2e_t
    return sorted(agg.items(), key=lambda kv: -kv[1])[:3]


def top_sources(inv, s3inv, s: int) -> list:
    if s == 1:
        return _top3([l for l in inv.lines if l.basis == "scope1"], lambda l: l.label or l.activity)
    if s == 2:
        return _top3([l for l in inv.lines if l.basis == "scope2_location"], lambda l: l.label or l.activity)
    return _top3(s3inv.lines, lambda l: f"Cat {l.category}: {l.label or l.activity}")


def strip_html(s3cats: dict, cov: dict) -> str:
    """Value-chain strip: a dot per category. Green = calculated, grey = not yet, crossed = excluded."""
    def dots(cs):
        out = []
        for c in cs:
            stt = cov.get(c, {}).get("status", "not screened")
            cls = "calc" if stt == "calculated" else ("excl" if stt == "excluded" else "todo")
            tip = html.escape(f"{c}. {s3cats[c]['name']}: {stt}")
            out.append(f'<span class="vc {cls}" title="{tip}">{c}</span>')
        return "".join(out)
    up = [c for c in s3cats if s3cats[c]["stream"] == "upstream"]
    dn = [c for c in s3cats if s3cats[c]["stream"] != "upstream"]
    return (f'<div class="vstrip"><div><b>Upstream</b> (before you){dots(up)}</div><div class="arrow">&rarr;</div><div class="me">You</div><div class="arrow">&rarr;</div>'
            f'<div><b>Downstream</b> (after you){dots(dn)}</div></div>'
            '<div class="vleg"><span class="vc calc">&nbsp;</span> calculated <span class="vc todo">&nbsp;</span> not yet <span class="vc excl">&nbsp;</span> excluded</div>')


def chips(step: int, S: dict, inv, s3inv, s3cats: dict, problems: list, fw_progress=None) -> list:
    """(label, target sub id) for the chips of one scope header."""
    out = []
    if step == 1:
        n1 = [l for l in inv.lines if l.basis == "scope1"]
        if not n1:
            out.append(("No Scope 1 numbers yet", "in1"))
        if any(l.warnings for l in n1):
            out.append((f"{sum(1 for l in n1 if l.warnings)} line(s) have a warning", "res_s1"))
    elif step == 2:
        n2 = [l for l in inv.lines if l.basis == "scope2_location"]
        if not n2:
            out.append(("No electricity or heat yet", "in2"))
        if n2 and S.get("scope2_market_t") is not None and abs(S["scope2_market_t"] - S["scope2_location_t"]) < 1e-9:
            out.append(("Market-based equals location-based: no contract data added", "in2"))
    elif step == 3:
        standin = sum(1 for l in s3inv.lines if "stand-in" in (l.factor_basis or ""))
        weak = sum(1 for l in s3inv.lines if l.dq >= 4)
        if standin:
            out.append((f"{standin} factor(s) are stand-ins", "s3_res"))
        if problems:
            out.append((f"{len(problems)} exclusion(s) need a reason", "s3_scr"))
        if weak:
            out.append((f"{weak} line(s) rest on weak data", "s3_act"))
        if not s3inv.lines:
            out.append(("No Scope 3 lines yet", "s3_scr"))
    return out


def header(step: int, S: dict, inv, s3inv, s3cats: dict, problems: list, gwp_version: str, fw_names: list, fw_progress) -> None:
    """Draws the coloured scope header into the current container."""
    k = step
    t = totals(S, s3inv.summary["total_t"])[k]
    badges = [f"GHG Protocol", f"{gwp_version} GWPs"] if k in (1, 2) else [n for n in fw_names]
    prog = ""
    if k == 3 and fw_progress:
        prog = f' <span class="fwp">{fw_progress[0]} of {fw_progress[1]} checks done</span>'
    bh = "".join(f'<span class="fwb">{html.escape(b)}</span>' for b in badges)
    st.markdown(f'<div class="scopehead" style="background:linear-gradient(90deg,{COL[k]},{COL[k]}cc);">'
                f'<div class="sh-l"><div class="sh-t">{NAME[k]}</div><div class="sh-w">{WHAT[k]}</div><div class="sh-b">{bh}{prog}</div></div>'
                f'<div class="sh-r"><div class="sh-n">{fmt(t)}</div><div class="sh-u">t CO2e, live</div></div></div>', unsafe_allow_html=True)
    if k == 3:
        st.markdown(strip_html(s3cats, s3inv.summary["coverage"]), unsafe_allow_html=True)
    cs = chips(k, S, inv, s3inv, s3cats, problems)
    if cs:
        cols = st.columns(min(len(cs), 4))
        for i, (label, target) in enumerate(cs):
            step_for = nav.step_of(target)
            cols[i % len(cols)].button(label, key=f"chip_{k}_{i}", on_click=nav._go_sub, args=(step_for, target), icon=":material/arrow_forward:")


def results_scope(k: int, S: dict, inv, s3inv) -> None:
    """Results for one scope: total, top 3 sources, and the scope colour."""
    import altair as alt
    t = totals(S, s3inv.summary["total_t"])[k]
    st.markdown(f'<div class="scopehead" style="background:linear-gradient(90deg,{COL[k]},{COL[k]}cc);"><div class="sh-l"><div class="sh-t">{NAME[k]} results</div>'
                f'<div class="sh-w">{WHAT[k]}</div></div><div class="sh-r"><div class="sh-n">{fmt(t)}</div><div class="sh-u">t CO2e</div></div></div>', unsafe_allow_html=True)
    if k == 2:
        a, b = st.columns(2)
        a.metric("Location-based (t CO2e)", fmt(S["scope2_location_t"]))
        b.metric("Market-based (t CO2e)", fmt(S["scope2_market_t"]) if S.get("scope2_market_t") is not None else "n/a")
    top = top_sources(inv, s3inv, k)
    if not top:
        st.info("No numbers for this scope yet.")
        return
    df = pd.DataFrame([{"Source": n, "t CO2e": v} for n, v in top])
    st.markdown("**Top sources**")
    ch = alt.Chart(df).mark_bar(color=COL[k]).encode(y=alt.Y("Source:N", sort="-x", title=None), x=alt.X("t CO2e:Q"), tooltip=["Source", "t CO2e"]).properties(height=34 * len(df) + 30)
    st.altair_chart(ch, width="stretch")


def all_scopes(S: dict, inv, s3inv) -> None:
    """Three scope totals side by side, never added together, with each scope's top three sources."""
    import altair as alt
    t = totals(S, s3inv.summary["total_t"])
    st.caption("Shown side by side. They are never added together (GHG Protocol).")
    cols = st.columns(3)
    for k, c in zip((1, 2, 3), cols):
        with c:
            st.markdown(f'<div class="scopecard" style="border-top:6px solid {COL[k]};background:{LIGHT[k]}"><div class="sc-t">{NAME[k]}</div><div class="sc-n">{fmt(t[k])}</div><div class="sc-u">t CO2e</div></div>', unsafe_allow_html=True)
            for n, v in top_sources(inv, s3inv, k):
                st.caption(f"{n[:38]}: {fmt(v)} t")
    rows = [{"Scope": "Scope 1", "Part": "Scope 1", "t CO2e": t[1]}, {"Scope": "Scope 2", "Part": "Location-based", "t CO2e": S["scope2_location_t"]}]
    if S.get("scope2_market_t") is not None:
        rows.append({"Scope": "Scope 2", "Part": "Market-based", "t CO2e": S["scope2_market_t"]})
    rows.append({"Scope": "Scope 3", "Part": "Scope 3", "t CO2e": t[3]})
    df = pd.DataFrame(rows)
    colour = alt.Scale(domain=["Scope 1", "Location-based", "Market-based", "Scope 3"], range=[COL[1], COL[2], "#5eead4", COL[3]])
    ch = alt.Chart(df).mark_bar().encode(y=alt.Y("Scope:N", sort=["Scope 1", "Scope 2", "Scope 3"], title=None), x=alt.X("t CO2e:Q"),
                                          color=alt.Color("Part:N", scale=colour, legend=alt.Legend(title="Part")), yOffset="Part:N", tooltip=["Part", "t CO2e"]).properties(height=190)
    st.altair_chart(ch, width="stretch")
    st.caption("Scope 2 appears twice because location-based and market-based are two ways of counting the same electricity. Report both; do not add them.")


CSS = """<style>
.scopehead {display:flex; justify-content:space-between; align-items:center; gap:18px; border-radius:14px; padding:16px 22px; color:#fff; margin:6px 0 10px;}
.scopehead .sh-t {font-size:1.35rem; font-weight:700;} .scopehead .sh-w {font-size:.92rem; opacity:.95; margin-top:2px; max-width:640px;}
.scopehead .sh-b {margin-top:8px;} .fwb, .fwp {display:inline-block; font-size:.74rem; background:rgba(255,255,255,.22); border-radius:999px; padding:2px 10px; margin-right:6px;}
.scopehead .sh-r {text-align:right; min-width:120px;} .sh-n {font-size:2rem; font-weight:700; line-height:1.05;} .sh-u {font-size:.78rem; opacity:.9;}
.vstrip {display:flex; flex-wrap:wrap; align-items:center; gap:10px; background:#f7fbf4; border:1px solid #dce9d2; border-radius:12px; padding:10px 14px; font-size:.85rem;}
.vstrip .me {background:#65a30d; color:#fff; border-radius:999px; padding:3px 14px; font-weight:600;} .vstrip .arrow {color:#65a30d; font-weight:700;}
.vc {display:inline-block; min-width:24px; height:24px; line-height:24px; text-align:center; border-radius:50%; font-size:.75rem; margin-left:5px; vertical-align:middle;}
.vc.calc {background:#65a30d; color:#fff;} .vc.todo {background:#d4dad6; color:#4b5a52;} .vc.excl {background:#fff; color:#8a9b92; border:1px dashed #8a9b92; text-decoration:line-through;}
.vleg {font-size:.74rem; color:#5e7a6a; margin:4px 0 8px;} .vleg .vc {min-width:14px; height:14px; line-height:14px; margin:0 3px 0 10px;}
div[class*="st-key-chip_"] .stButton > button {border-radius:999px; font-size:.78rem; padding:2px 12px; min-height:30px; background:#fff7e6; border:1px solid #f0c36b; color:#6b4a07;}
.scopecard {border-radius:12px; padding:12px 16px; margin-bottom:6px;} .sc-t {font-weight:600;} .sc-n {font-size:1.8rem; font-weight:700;} .sc-u {font-size:.78rem; color:#4b5a52;}
.live .sr {display:flex; align-items:center; gap:8px; padding:2px 0; font-size:.9rem;} .live .sr .sn {flex:1;} .live .sr .sv {font-weight:700; font-variant-numeric:tabular-nums;}
.live .sr .dot {width:10px; height:10px; border-radius:50%; display:inline-block;} .live .sr.sub {font-size:.78rem; opacity:.85; padding-left:18px;}
@media (max-width: 760px) {
  .scopehead {flex-direction:column; align-items:flex-start;} .scopehead .sh-r {text-align:left;}
  .st-key-nav_desktop {display:block !important;}
  .st-key-nav_desktop [data-testid="stHorizontalBlock"] {flex-wrap:wrap !important; gap:6px !important;}
  .st-key-nav_desktop [data-testid="stColumn"] {flex:0 0 calc(33.33% - 6px) !important; min-width:calc(33.33% - 6px) !important; width:auto !important;}
  div[class*="st-key-nav_s"] .stButton > button {height:44px; font-size:.82rem; padding:0 6px; clip-path:none; border-radius:10px;}
  .st-key-nav_mobile_box {display:none !important;}
}
</style>"""
