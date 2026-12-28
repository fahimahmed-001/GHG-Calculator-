"""Sector guide for Scope 3 screening: pick a sector (and activity), read what CDP lists for it, then tick those categories."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import nav
import sector3

# where each category is entered in the app
WHERE = {1: ("s3_buy", "Purchases"), 2: ("s3_buy", "Purchases"), 3: ("s3_eng", "Fuel and energy"), 4: ("s3_frt", "Freight"), 5: ("s3_wst", "Waste"),
         6: ("s3_trv", "Travel and commuting"), 7: ("s3_trv", "Travel and commuting"), 8: ("s3_oth", "Other categories"), 9: ("s3_frt", "Freight"),
         10: ("s3_oth", "Other categories"), 11: ("s3_oth", "Other categories"), 12: ("s3_wst", "Waste"), 13: ("s3_oth", "Other categories"),
         14: ("s3_oth", "Other categories"), 15: ("s3_oth", "Other categories")}


def _apply(label: str, s3) -> None:
    pk = next(p for p in sector3.load_packs() if p["label"] == label)
    if "s3_screen_df" not in st.session_state:
        st.session_state["s3_screen_df"] = pd.DataFrame([{"Cat": c, "Name": r["name"], "Relevant": False, "Size": False, "Influence": False, "Risk": False,
                                                          "Stakeholders": False, "Outsourced": False, "Exclude": False, "Reason if excluded": ""} for c, r in s3.categories.items()])
    df0 = st.session_state["s3_screen_df"].copy()
    df0["Relevant"] = df0["Cat"].isin(pk["cats"]) | df0["Relevant"]
    st.session_state["s3_screen_df"] = df0
    st.session_state["s3_screen_n"] = st.session_state.get("s3_screen_n", 0) + 1
    st.session_state["s3_pack_used"] = pk["label"]
    st.session_state["s3_pack_done"] = pk["label"]


ICON = {"Agricultural commodities": "agriculture", "Capital goods": "precision_manufacturing", "Cement": "foundation", "Chemicals": "science",
        "Coal": "local_fire_department", "Construction": "construction", "Electric utilities": "bolt", "Financial services": "account_balance",
        "Food, beverage and tobacco": "restaurant", "Metals and mining": "terrain", "Oil and gas": "oil_barrel", "Paper and forestry": "forest",
        "Real estate": "apartment", "Steel": "factory", "Transport OEMs": "directions_car", "Transport services": "local_shipping"}

CSS = """<style>
.sg-h {font-size:1.6rem; font-weight:800; color:#0b4a2d; margin:6px 0 2px 0;} .sg-s {color:#4a6b58; font-size:1rem; margin:0 0 12px 0;}
.st-key-sgrid [data-testid="stHorizontalBlock"] {gap:10px !important; margin-bottom:10px;}
div[class*="st-key-sgs_"] .stButton > button {height:104px; border-radius:18px; background:#e6f6ec; border:1.5px solid #d3e8da; color:#0b4a2d; font-weight:700; font-size:.95rem; line-height:1.2; padding:8px 6px;}
div[class*="st-key-sgs_"] .stButton > button > div, div[class*="st-key-sgs_"] .stButton > button div[data-testid="stMarkdownContainer"] {flex-direction:column; gap:6px; align-items:center; text-align:center;}
div[class*="st-key-sgs_"] .stButton > button span[data-testid="stIconMaterial"] {font-size:34px; width:34px; height:34px;}
div[class*="st-key-sgs_"] .stButton > button:hover {border-color:#1f9d55; background:#fff;}
div[class*="st-key-sgs_"] .stButton > button[data-testid="stBaseButton-primary"] {background:#1f9d55; border-color:#1f9d55; color:#fff;}
@media (max-width:760px) {.st-key-sgrid [data-testid="stHorizontalBlock"] {flex-wrap:wrap !important; gap:8px !important;}
  .st-key-sgrid [data-testid="stColumn"] {flex:1 1 30% !important; min-width:30% !important; width:auto !important;}
  div[class*="st-key-sgs_"] .stButton > button {height:92px; font-size:.8rem;} .sg-h {font-size:1.3rem;}}
</style>"""


def _choose(sector: str) -> None:
    st.session_state["s3_sector"] = sector
    st.session_state.pop("s3_activity", None)
    st.session_state.pop("s3_pack_done", None)


def render(s3) -> None:
    packs = sector3.load_packs()
    sectors = list(dict.fromkeys(p["sector"] for p in packs))
    st.markdown(CSS + '<div class="sg-h">Start from your sector</div><div class="sg-s">Tap your sector. You will see which Scope 3 categories CDP lists for it, where to enter each one, and you can tick them in one click.</div>', unsafe_allow_html=True)
    sector = st.session_state.get("s3_sector")
    with st.container(key="sgrid"):
        for r in range(0, len(sectors), 4):
            cols = st.columns(4)
            for c, name in zip(cols, sectors[r:r + 4]):
                k = sectors.index(name)
                c.button(name, icon=f":material/{ICON.get(name, 'category')}:", key=f"sgs_{k}", on_click=_choose, args=(name,),
                         type="primary" if name == sector else "secondary", use_container_width=True)
    if not sector:
        return
    opts = [p for p in packs if p["sector"] == sector]
    if len(opts) > 1:
        acts = [p["label"].split("(", 1)[1].rstrip(")") for p in opts]
        st.caption("This sector has several activities. Pick yours.")
        act = st.pills("Activity", acts, selection_mode="single", key="s3_activity", label_visibility="collapsed")
        if not act:
            return
        pk = opts[acts.index(act)]
    else:
        pk = opts[0]
    st.markdown(f"**{pk['label']}**: CDP lists **{len(pk['cats'])} categor{'ies' if len(pk['cats']) != 1 else 'y'}** as relevant ({', '.join(str(c) for c in pk['cats'])}).")
    rows = [{"Cat": c, "Name": s3.categories[c]["name"], "Data you need": s3.categories[c]["data_to_collect"], "Ways to calculate": s3.categories[c]["methods"],
             "Enter it in": WHERE[c][1]} for c in pk["cats"]]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    pages = list(dict.fromkeys(WHERE[c] for c in pk["cats"]))
    cols = st.columns(max(len(pages), 1))
    for col, (sid, name) in zip(cols, pages):
        col.button(f"Open {name}", key=f"sg_go_{sid}", on_click=nav._go_sub, args=(3, sid), use_container_width=True, icon=":material/arrow_forward:")
    st.button("Tick these categories in my screening", key="s3_pack_apply", on_click=_apply, args=(pk["label"], s3), icon=":material/checklist:", type="primary")
    if st.session_state.get("s3_pack_done") == pk["label"]:
        st.success("Ticked in the screening table below. Categories are only ticked, never excluded, and you can change every tick.")
    others = [c for c in s3.categories if c not in pk["cats"]]
    st.caption(f"The other {len(others)} categories are not on CDP's list for this sector. Screen them too, and write a reason for any you exclude.")
    sec = f" (CDP technical note, section {pk['section']})" if pk["section"] else ""
    st.caption(f"Source: [{pk['source']}]({pk['url']}){sec}. It was written for CDP's high-impact sectors from 2021 response data. {pk['verification']}")
