"""Scope 3 'start here' section: story intro, 3-step wizard, value-chain category picker, method ladder.
Layout works on laptop and phone (CSS grids wrap; no sideways scrolling)."""
from __future__ import annotations

import html

import streamlit as st

CSS = """<style>
.s3i-story{background:linear-gradient(#e6f6ec,#f3faf5);border:1px solid #d3e8da;border-radius:16px;padding:14px 18px;margin:0 0 14px}
.s3i-story svg{width:100%;height:auto;max-height:120px;display:block}
.s3i-story p{margin:6px 0 0;color:#0b4a2d;font-size:1rem}
.s3i-steps{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:0 0 12px}
.s3i-step{border:1px solid #d3e8da;background:#fff;border-radius:14px;padding:10px 12px;color:#0b4a2d}
.s3i-step.on{border:2px solid #1f9d55;background:#e6f6ec}.s3i-step.done .n{background:#0b4a2d}
.s3i-step .n{display:inline-flex;width:26px;height:26px;border-radius:50%;background:#1f9d55;color:#fff;align-items:center;justify-content:center;font-weight:600;font-size:.85rem;margin-right:6px}
.s3i-step b{font-size:1rem}.s3i-step div{font-size:.82rem;color:#44574c;margin-top:2px}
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
 .s3i-steps{grid-template-columns:1fr}.s3i-step{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.s3i-step div{margin:0}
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


def _steps_html(fw_ok: bool, sector_ok: bool, ticked: bool) -> str:
    items = [("Pick your framework", "What you report under", fw_ok), ("Pick your sector", "Get a starter list of categories", sector_ok),
             ("Screen and calculate", "Tick categories, then enter data", ticked)]
    cur = next((i for i, (_, _, d) in enumerate(items) if not d), 2)
    out = []
    for i, (t, s, d) in enumerate(items):
        cls = "done" if d else ("on" if i == cur else "")
        out.append(f'<div class="s3i-step {cls} {"on" if i == cur else ""}"><span class="n">{"&#10003;" if d else i + 1}</span><b>{t}</b><div>{s}</div></div>')
    return '<div class="s3i-steps">' + "".join(out) + "</div>"


def _chain_html(cats: dict, rel: set, excl: set, sel: int | None) -> str:
    def cell(c):
        cls = "ex" if c in excl else ("rel" if c in rel else "")
        if c == sel:
            cls += " sel"
        return f'<div class="s3i-cat {cls}" title="{html.escape(cats[c]["name"])}"><b>{c}</b>{html.escape(cats[c]["name"].split(" and ")[0][:14])}</div>'
    up = [c for c in cats if cats[c]["stream"] == "upstream"]
    dn = [c for c in cats if cats[c]["stream"] != "upstream"]
    return (CSS and '<div class="s3i-chain"><div class="s3i-side"><b>Upstream: before you</b><div class="s3i-grid">' + "".join(cell(c) for c in up) + '</div></div>'
            '<div class="s3i-you">You</div><div class="s3i-side"><b>Downstream: after you</b><div class="s3i-grid">' + "".join(cell(c) for c in dn) + '</div></div></div>'
            '<div class="s3i-leg">Green = ticked as relevant &middot; dashed = excluded &middot; white = not decided yet</div>')


def ladder_html() -> str:
    return '<div class="s3i-lad">' + "".join(
        f'<div class="s3i-rung" style="background:{bg};color:{fg};width:{w}"><span>{html.escape(n)}</span><span>{lab}</span></div>' for n, lab, bg, fg, w, _ in LADDER) + "</div>"


def render_head(s3) -> None:
    """Story intro, wizard header, step 1 (framework)."""
    import ui_scope3
    df = st.session_state.get("s3_screen_df")
    ticked = bool(df is not None and (df["Relevant"].any() or df["Exclude"].any()))
    st.markdown(CSS + STORY + _steps_html(True, bool(st.session_state.get("s3_sector")), ticked), unsafe_allow_html=True)
    st.markdown('<div class="s3i-h">Step 1. Pick your framework</div>', unsafe_allow_html=True)
    ui_scope3._framework_picker(s3)


def render_chain(s3) -> None:
    """Value-chain category picker with details (replaces the 15-row table)."""
    df = st.session_state.get("s3_screen_df")
    rel = set(df.loc[df["Relevant"], "Cat"]) if df is not None else set()
    excl = set(df.loc[df["Exclude"], "Cat"]) if df is not None else set()
    cats = s3.categories
    st.markdown('<div class="s3i-h">The 15 categories</div>', unsafe_allow_html=True)
    pick = st.pills("Tap a category to see what it covers", list(cats), format_func=lambda c: f"{c}. {cats[c]['name']}", selection_mode="single", key="s3_cat_pick")
    st.markdown(_chain_html(cats, rel, excl, pick), unsafe_allow_html=True)
    if pick:
        r = cats[pick]
        st.markdown(f'<div class="s3i-info"><b>{pick}. {html.escape(r["name"])}</b> ({html.escape(r["stream"])})<br>{html.escape(r["covers"])}<br>'
                    f'<b>Data you need:</b> {html.escape(r["data_to_collect"])}<br><b>Methods:</b> {html.escape(r["methods"])}</div>', unsafe_allow_html=True)


def render_methods() -> None:
    st.markdown('<div class="s3i-h">Four ways to calculate (best to roughest)</div>', unsafe_allow_html=True)
    st.markdown(ladder_html(), unsafe_allow_html=True)
    with st.expander("What each way means"):
        for n, _, _, _, _, txt in LADDER:
            st.markdown(f"**{n}**: {txt}")
        st.caption("Every line gets a data-quality score from 1 (best) to 5 (weakest). You can change it per line. This is a simple scale for this app, not the full five-indicator matrix.")
