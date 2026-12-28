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


def render(s3) -> None:
    packs = sector3.load_packs()
    sectors = list(dict.fromkeys(p["sector"] for p in packs))
    st.markdown("#### Start from your sector")
    st.caption("Pick your sector to see which Scope 3 categories CDP lists for it, where to enter each one, and tick them in one click. A starting point only.")
    sector = st.pills("Sector", sectors, selection_mode="single", key="s3_sector", label_visibility="collapsed")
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
