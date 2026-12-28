"""Scope 3 'start here' section: story intro, 3-step wizard, value-chain category picker, method ladder.
Layout works on laptop and phone (CSS grids wrap; no sideways scrolling)."""
from __future__ import annotations

import html

import streamlit as st

import nav

CSS = """<style>
.s3i-story{background:linear-gradient(#e6f6ec,#f3faf5);border:1px solid #d3e8da;border-radius:16px;padding:14px 18px;margin:0 0 14px}
.s3i-story svg{width:100%;height:auto;max-height:120px;display:block}
.s3i-story p{margin:6px 0 0;color:#0b4a2d;font-size:1rem}
.s3i-steps{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:0 0 12px}
.s3i-step{border:1px solid #d3e8da;background:#fff;border-radius:14px;padding:10px 12px;color:#0b4a2d}
.s3i-step.on{border:2px solid #1f9d55;background:#e6f6ec}.s3i-step.done .n{background:#0b4a2d}
.s3i-step .n{display:inline-flex;width:26px;height:26px;border-radius:50%;background:#1f9d55;color:#fff;align-items:center;justify-content:center;font-weight:600;font-size:.85rem;margin-right:6px}
.s3i-step b{font-size:1rem}.s3i-step div{font-size:.82rem;color:#44574c;margin-top:2px}
.s3i-gd{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:6px 0 8px}.s3i-g{background:#fff;border:1px solid #d3e8da;border-radius:14px;padding:10px 12px;color:#0b4a2d;font-size:.9rem}.s3i-g .n{display:inline-flex;width:24px;height:24px;border-radius:50%;background:#1f9d55;color:#fff;align-items:center;justify-content:center;font-weight:600;font-size:.8rem;margin-right:6px}.s3i-g div{margin-top:4px;color:#44574c;font-size:.84rem}
.s3i-h{font-size:1.25rem;font-weight:700;color:#0b4a2d;margin:14px 0 4px}
.s3i-chain{display:grid;grid-template-columns:1fr auto 1fr;gap:10px;align-items:center;background:#f3faf5;border:1px solid #d3e8da;border-radius:14px;padding:12px}
.s3i-side b{display:block;font-size:.8rem;color:#44574c;margin-bottom:6px}
.s3i-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
.s3i-cat{background:#fff;border:1px solid #d3e8da;border-radius:10px;padding:6px 2px;text-align:center;font-size:.72rem;color:#0b4a2d;line-height:1.15}
.s3i-cat b{display:block;font-size:1rem}
.s3i-cat.rel{background:#1f9d55;color:#fff;border-color:#1f9d55}.s3i-cat.ex{border-style:dashed;color:#7a8a80;background:#f4f4f4}
.s3i-cat.sel{outline:3px solid #0b4a2d}
.s3i-you{background:#0b4a2d;color:#fff;border-radius:12px;padding:10px 12px;font-weight:700}
.s3i-leg{font-size:.78rem;color:#44574c;margin:6px 0}
.s3i-info{background:#fff;border:1px solid #d3e8da;border-radius:12px;padding:10px 14px;color:#0b4a2d;font-size:.92rem;margin-top:8px}
.s3i-lad{display:flex;flex-direction:column;gap:6px;margin:6px 0}
.s3i-rung{border-radius:10px;padding:9px 12px;color:#0b4a2d;font-size:.9rem;display:flex;justify-content:space-between;gap:10px}
.s3i-rung span:last-child{font-size:.78rem;white-space:nowrap}
@media (max-width:700px){
 .s3i-gd{grid-template-columns:1fr}.s3i-steps{grid-template-columns:1fr}.s3i-step{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.s3i-step div{margin:0}
 .s3i-chain{grid-template-columns:1fr}.s3i-you{text-align:center}.s3i-story p{font-size:.92rem}
 .s3i-rung{font-size:.84rem}.s3i-rung{width:100%!important}
}
</style>"""

STORY = ('<div class="s3i-story"><svg viewBox="0 0 640 110" role="img" aria-label="Your suppliers, then you, then your customers">'
         '<g fill="none" stroke="#1f9d55" stroke-width="2.5"><rect x="60" y="48" width="64" height="36" rx="4" fill="#e6f6ec"/><path d="M70 48V32h12v16M98 48V26h12v22"/>'
         '<rect x="284" y="40" width="72" height="44" rx="6" fill="#1f9d55"/><path d="M300 40v-8h40v8" stroke="#0b4a2d"/>'
         '<rect x="516" y="52" width="72" height="32" rx="4" fill="#e6f6ec"/><path d="M516 52l36-20 36 20"/>'
         '<path d="M150 66h110M380 66h110" stroke-dasharray="6 5"/></g>'
         '<g font-size="14" fill="#0b4a2d" text-anchor="middle" font-family="sans-serif"><text x="92" y="104">Suppliers</text><text x="320" y="104" font-weight="700">You</text><text x="552" y="104">Customers</text></g></svg>'
         '<p><b>Scope 3 is everything in your value chain that is not your own site</b>: what you buy, how people travel, what happens to your waste and products. '
         'For most companies it is the largest part of the footprint. There are 15 categories. You need not calculate all of them, but you must say which you left out and why.</p></div>')

LADDER = [("1. Supplier-specific", "Best", "#1f9d55", "#fff", "100%", "The supplier gives you a footprint per unit. You type it in with its source. Data quality 2."),
          ("2. Average-data", "Good", "#7ccb98", "#0b4a2d", "88%", "Your physical activity (km, tonnes, nights) times a published average factor. Data quality 3."),
          ("3. Spend-based", "Rough", "#c6e8d1", "#0b4a2d", "76%", "Money spent times a published factor per dollar. Quick but rough. Data quality 4."),
          ("4. Your own data", "Custom", "#e6f6ec", "#0b4a2d", "64%", "For Cats 8 and 10 to 15 there are no free default factors. You bring your own factor and its source. Data quality 3.")]


def _steps_html(q_ok: bool, data_ok: bool, res_ok: bool = False) -> str:
    items = [("Answer a few questions", "About one minute", q_ok), ("Enter your data", "Open the pages the app suggests", data_ok),
             ("Read your result", "5. Results, then Scope 3", res_ok)]
    cur = next((i for i, (_, _, d) in enumerate(items) if not d), 2)
    out = []
    for i, (t, sub, d) in enumerate(items):
        cls = "done" if d else ("on" if i == cur else "")
        out.append(f'<div class="s3i-step {cls}"><span class="n">{"&#10003;" if d else i + 1}</span><b>{t}</b><div>{sub}</div></div>')
    return '<div class="s3i-steps">' + "".join(out) + "</div>"


GUIDE = [("1", "Answer the questions", "Ten yes or no questions. The app ticks the categories that apply to you."),
         ("2", "Add your data", "Open each suggested page. Pick the item, type the amount and unit, press Add. If you only know the money spent, use the spend option."),
         ("3", "Check what is left", "Green dots at the top mean done, grey means not yet. If you skip a category, write a short reason in the screening table."),
         ("4", "Read your result", "Go to 5. Results, then Scope 3, for your total, the biggest sources and the gaps.")]
GATHER = [("Purchases", "Yearly spend by supplier or by type of goods (from your accounts)."), ("Travel", "A list of flights and hotel nights, or the travel spend."),
          ("Commuting", "Number of staff, roughly how they travel and how far."), ("Freight", "Tonnes and kilometres, or the freight invoices."),
          ("Waste", "Tonnes of waste by type (from waste bills)."), ("Fuel and energy", "Your Scope 1 and 2 numbers. The app adds the upstream part."),
          ("Leases, sold products, investments", "Asset list, units sold, list of companies you invest in.")]

QUESTIONS = [("buy", "Do you buy goods or services (supplies, materials, IT, services)?", [1]),
             ("capex", "Do you buy equipment, vehicles or buildings?", [2]),
             ("energy", "Do you burn fuel or buy electricity or heat?", [3]),
             ("freight", "Do you pay for transport or delivery of goods?", [4, 9]),
             ("waste", "Do you send waste away?", [5]),
             ("travel", "Do staff travel for work (flights, hotels, taxis)?", [6]),
             ("commute", "Do staff commute to work?", [7]),
             ("lease", "Do you lease assets from others, or to others?", [8, 13]),
             ("sell", "Do you sell products that customers use or throw away?", [10, 11, 12]),
             ("fran", "Do you run franchises or invest in other companies?", [14, 15])]


def _apply_q(s3) -> None:
    import pandas as pd
    if "s3_screen_df" not in st.session_state:
        st.session_state["s3_screen_df"] = pd.DataFrame([{"Cat": c, "Name": r["name"], "Relevant": False, "Size": False, "Influence": False, "Risk": False,
                                                          "Stakeholders": False, "Outsourced": False, "Exclude": False, "Reason if excluded": ""} for c, r in s3.categories.items()])
    yes, no = set(), set()
    for key, _, cats in QUESTIONS:
        a = st.session_state.get(f"q_{key}")
        (yes if a == "Yes" else no if a == "No" else set()).update(cats)
    df = st.session_state["s3_screen_df"].copy()
    df["Relevant"] = df["Relevant"] | df["Cat"].isin(yes)
    if st.session_state.get("q_mark_no"):
        m = df["Cat"].isin(no - yes) & ~df["Relevant"] & ~df["Exclude"]
        df.loc[m, "Exclude"] = True
        df.loc[m, "Reason if excluded"] = "Does not apply to us (answered No in the quick questions)."
    st.session_state["s3_screen_df"] = df
    st.session_state["s3_screen_n"] = st.session_state.get("s3_screen_n", 0) + 1
    st.session_state["s3_q_cats"] = sorted(yes)


def render_guide() -> None:
    st.markdown('<div class="s3i-h">How it works: 4 simple steps</div><div class="s3i-gd">' + "".join(
        f'<div class="s3i-g"><span class="n">{n}</span><b>{t}</b><div>{html.escape(x)}</div></div>' for n, t, x in GUIDE) + "</div>", unsafe_allow_html=True)
    with st.expander("What to gather before you start"):
        for t, x in GATHER:
            st.markdown(f"**{t}:** {x}")
        st.markdown("**Good habits.** Use the same year as your Scope 1 and 2. Estimates are fine: say they are estimates. "
                    "Know the amount (km, tonnes, nights)? Use it, it is more accurate than spend. "
                    "Fuel you burn yourself is already in Scope 1, so do not enter it again here.")


def render_questions(s3) -> None:
    import ui_sector
    st.markdown('<div class="s3i-h">Step 1. Answer a few questions</div><div class="s3i-leg">Answer what you can. The app ticks the matching categories. You can change every tick afterwards.</div>', unsafe_allow_html=True)
    cols = st.columns(2)
    for i, (key, text, _) in enumerate(QUESTIONS):
        with cols[i % 2]:
            st.radio(text, ["Yes", "No", "Not sure"], index=None, horizontal=True, key=f"q_{key}")
    st.checkbox("Also mark my No answers as excluded, with the reason 'Does not apply to us'", key="q_mark_no",
                help="Leaving a category out is your judgement. Untick if you want to decide each one yourself.")
    st.button("Tick categories from my answers", icon=":material/checklist:", type="primary", key="s3_q_apply", on_click=_apply_q, args=(s3,))
    got = st.session_state.get("s3_q_cats")
    if got is not None:
        if got:
            st.success(f"Ticked {len(got)} categories in the screening table below. Now open the pages where you enter the data:")
            pages = list(dict.fromkeys(ui_sector.WHERE[c] for c in got))
            cc = st.columns(min(len(pages), 4) or 1)
            for i, (sid, name) in enumerate(pages):
                cc[i % len(cc)].button(f"Open {name}", key=f"qg_{sid}", on_click=nav._go_sub, args=(3, sid), use_container_width=True, icon=":material/arrow_forward:")
        else:
            st.info("No Yes answers yet, so nothing was ticked. Answer at least one question, or pick your sector below.")


def render_framework(s3) -> None:
    import ui_scope3
    st.markdown('<div class="s3i-h">Step 2. Pick your reporting framework (optional)</div>', unsafe_allow_html=True)
    ui_scope3._framework_picker(s3)


def rungs_for(r: dict) -> tuple:
    """Which of the 4 ways apply to a category (from its methods in the CSV) and which one is the default."""
    have = set()
    for t in str(r["methods"]).split(";"):
        t = t.strip()
        if "supplier" in t:
            have.add(0)
        elif t in ("average-data", "fuel-based", "distance-based", "waste-type-specific"):
            have.add(1)
        elif t == "spend-based":
            have.add(2)
        elif t:
            have.add(3)
    d = {"spend-based": 2, "average-data": 1, "user-data": 3}.get(str(r["default_method"]), 1)
    if d == 3:
        have.add(3)
    return have, d


def ladder_html(have=None, default=None) -> str:
    out = []
    for i, (n, lab, bg, fg, w, _) in enumerate(LADDER):
        if have is not None and i not in have:
            bg, fg = "#f1f1f1", "#9aa59e"
            lab = "not used here"
        elif have is not None and i == default:
            lab = "default"
        out.append(f'<div class="s3i-rung" style="background:{bg};color:{fg};width:{w}"><span>{html.escape(n)}</span><span>{lab}</span></div>')
    return '<div class="s3i-lad">' + "".join(out) + "</div>"


def _pick(c: int) -> None:
    st.session_state["s3_cat_sel"] = None if st.session_state.get("s3_cat_sel") == c else c


def _chain_css(rel: set, excl: set, sel) -> str:
    base = ("<style>"
            ".st-key-s3chain{background:#fff;border:1px solid #d3e8da;border-radius:18px;padding:14px}"
            ".st-key-s3up{background:#eef8f1;border-radius:14px;padding:10px}"
            ".st-key-s3dn{background:#e8f3f2;border-radius:14px;padding:10px}"
            ".st-key-s3chain button{min-height:78px;height:auto;padding:10px 12px;border-radius:12px;background:#fff;color:#0b4a2d;"
            "border:1.5px solid #cfe3d6;justify-content:center;text-align:center}"
            ".st-key-s3chain button p,.st-key-s3chain button div{white-space:normal !important;overflow:visible !important;text-overflow:clip !important;"
            "text-align:center !important;justify-content:center;width:100%;word-break:normal !important;overflow-wrap:normal !important;hyphens:none !important;font-size:.98rem !important;line-height:1.25 !important;margin:0;font-weight:500}"
            ".st-key-s3chain button:hover{border-color:#1f9d55;background:#f7fcf9}"
            ".st-key-s3you{display:flex;align-items:center;justify-content:center;width:100%}"
            ".s3i-youp{background:#0b4a2d;color:#fff;border-radius:999px;padding:14px 26px;font-weight:700;font-size:1.15rem;white-space:nowrap;word-break:keep-all;text-align:center}"
            ".s3i-sidehead{font-weight:700;color:#0b4a2d;font-size:1.05rem;margin:0 0 6px}"
            ".s3i-lg{display:flex;flex-wrap:wrap;gap:8px;margin:2px 0 10px;font-size:.85rem;color:#0b4a2d}"
            ".s3i-lg span{border-radius:999px;padding:3px 12px;border:1.5px solid #cfe3d6;background:#fff}"
            ".s3i-lg .r{background:#d9f2e3;border-color:#1f9d55}.s3i-lg .x{border-style:dashed;color:#6b7a71;background:#f4f4f4}"
            "@media (max-width:700px){.st-key-s3chain button{min-height:60px}.st-key-s3you{min-height:56px}.st-key-s3chain{padding:8px}}"
            "</style>")
    css = []
    for c in rel:
        css.append(f".st-key-cat_{c} button{{background:#d9f2e3 !important;border-color:#1f9d55 !important}}")
    for c in excl:
        css.append(f".st-key-cat_{c} button{{border-style:dashed !important;color:#6b7a71 !important;background:#f4f4f4 !important}}")
    if sel:
        css.append(f".st-key-cat_{sel} button{{outline:3px solid #0b4a2d !important;outline-offset:2px}}")
    return base + "<style>" + "".join(css) + "</style>"


def render_chain(s3) -> None:
    """One big box: upstream | You | downstream. Tap a category to see what it covers and which ways to calculate it apply."""
    df = st.session_state.get("s3_screen_df")
    rel = set(df.loc[df["Relevant"], "Cat"]) if df is not None else set()
    excl = set(df.loc[df["Exclude"], "Cat"]) if df is not None else set()
    cats = s3.categories
    sel = st.session_state.get("s3_cat_sel")
    st.markdown('<div class="s3i-h">The 15 categories</div><div class="s3i-leg">Tap a category to see what it covers and how to calculate it.</div>'
                '<div class="s3i-lg"><span class="r">&#10003; Relevant</span><span class="x">&#10005; Excluded</span><span>Not decided yet</span></div>' + _chain_css(rel, excl, sel), unsafe_allow_html=True)
    up = [c for c in cats if cats[c]["stream"] == "upstream"]
    dn = [c for c in cats if cats[c]["stream"] != "upstream"]

    def side(col, items, title, keyname):
        with col:
            with st.container(key=keyname):
                st.markdown(f'<div class="s3i-sidehead">{title}</div>', unsafe_allow_html=True)
                cc = st.columns(2)
                for i, c in enumerate(items):
                    mark = "\u2713 " if c in rel else ("\u2715 " if c in excl else "")
                    cc[i % 2].button(f"{mark}{c}. {cats[c]['name']}", key=f"cat_{c}", on_click=_pick, args=(c,), use_container_width=True)
    with st.container(key="s3chain"):
        l, m, r = st.columns([9, 2.4, 9], vertical_alignment="center")
        side(l, up, "Upstream: before you", "s3up")
        with m:
            with st.container(key="s3you"):
                st.markdown('<div class="s3i-youp">You</div>', unsafe_allow_html=True)
        side(r, dn, "Downstream: after you", "s3dn")
    if sel:
        r = cats[sel]
        have, d = rungs_for(r)
        st.markdown(f'<div class="s3i-info"><b>{sel}. {html.escape(r["name"])}</b> ({html.escape(r["stream"])})<br>{html.escape(r["covers"])}<br>'
                    f'<b>Data you need:</b> {html.escape(r["data_to_collect"])}<br><b>Ways to calculate it</b> (best to roughest). The app starts with the one marked default; you can change it per line.</div>'
                    + ladder_html(have, d), unsafe_allow_html=True)
    else:
        with st.expander("Four ways to calculate any category (best to roughest)"):
            st.markdown(ladder_html(), unsafe_allow_html=True)
            for n, _, _, _, _, txt in LADDER:
                st.markdown(f"**{n}**: {txt}")
            st.caption("Which ways apply depends on the category: tap one above to see. Every line gets a data-quality score from 1 (best) to 5 (weakest). "
                       "This is a simple scale for this app, not the full five-indicator matrix.")


def render_head(s3) -> None:
    """Story intro, 3-step header, quick guide and questions."""
    ss = st.session_state
    st.markdown(CSS + STORY, unsafe_allow_html=True)
    render_guide()
    render_questions(s3)
