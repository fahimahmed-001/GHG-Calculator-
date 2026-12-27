"""Streamlit screens for Scope 3. All numbers come from scope3.py and the CSV files in data/."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import calc
import scope3 as S3

UNIT_CHOICES = {
    "mile": ["km", "mile"], "km": ["km", "mile"],
    "tonne": ["tonne", "short ton", "kg", "lb"], "short ton": ["short ton", "tonne", "kg", "lb"],
    "kWh": ["kWh", "MWh", "GJ", "mmBtu", "therm"], "litre": ["litre", "gallon", "imperial gallon"],
    "night": ["night"], "GJ": ["GJ", "kWh", "mmBtu"], "cubic metre": ["cubic metre", "scf", "mcf", "ccf"],
}
DIST_UNITS = ["km", "mile"]
STATE_KEYS = {"physical": "s3_physical", "spend": "s3_spend", "user": "s3_user", "tdloss": "s3_tdloss"}


def init_state() -> None:
    for k in STATE_KEYS.values():
        st.session_state.setdefault(k, [])
    st.session_state.setdefault("s3_edit_n", 0)


def screening_from_state() -> dict:
    df = st.session_state.get("s3_screen_df")
    out = {}
    if df is None:
        return out
    for _, r in df.iterrows():
        out[int(r["Cat"])] = {"relevant": bool(r["Relevant"]), "size": bool(r["Size"]), "influence": bool(r["Influence"]),
                              "risk": bool(r["Risk"]), "stakeholders": bool(r["Stakeholders"]), "outsourcing": bool(r["Outsourced"]),
                              "excluded": bool(r["Exclude"]), "reason": str(r["Reason if excluded"] or "")}
    return out


def inventory(gwp_version: str):
    inputs = {name: st.session_state.get(key, []) for name, key in STATE_KEYS.items()}
    return S3.calculate_scope3(inputs, gwp_version, screening=screening_from_state())


def _rows_editor(name: str, cats: list, columns: dict, key: str, disabled: list):
    """Show the saved rows for these categories in an editable table; write edits back."""
    master = st.session_state[STATE_KEYS[name]]
    mine = [r for r in master if int(r.get("category", 0) or 0) in cats]
    others = [r for r in master if int(r.get("category", 0) or 0) not in cats]
    if not mine:
        return
    df = pd.DataFrame(mine)
    edited = st.data_editor(df, num_rows="dynamic", key=f"{key}_{st.session_state['s3_edit_n']}", width="stretch",
                            column_config=columns, disabled=disabled, hide_index=True)
    rows = [{k: (None if (isinstance(v, float) and v != v) else v) for k, v in r.items()} for r in edited.to_dict("records")]
    rows = [r for r in rows if r.get("factor_id") or r.get("naics") or r.get("kg_co2e_per_unit") not in (None, "") or r.get("country_code")]
    st.session_state[STATE_KEYS[name]] = others + rows


def _bump() -> None:
    st.session_state["s3_edit_n"] += 1


def _show_lines(inv, cats: list) -> None:
    lines = [l for l in inv.lines if l.category in cats]
    errs = [e for e in inv.errors]
    if lines:
        df = pd.DataFrame([{"Cat": l.category, "Label": l.label, "Activity": l.activity, "Method": l.method, "kg CO2e": round(l.co2e_kg, 1),
                            "t CO2e": round(l.co2e_t, 4), "Data quality": f"{l.dq} ({S3.DQ_LABEL[l.dq]})", "Factor used": l.factor_note,
                            "Source": l.source} for l in lines])
        st.dataframe(df, hide_index=True, width="stretch")
        st.metric("Total for this screen (t CO2e)", f"{sum(l.co2e_t for l in lines):,.3f}")
        notes = sorted({w for l in lines for w in l.warnings})
        for w in notes:
            st.caption(f"Note: {w}")
    for sec, i, msg in errs:
        st.warning(f"{sec} row {i}: {msg}")


# ------------------------------------------------------------------ Phase 0: screen
def panel_screen(s3: S3.S3Data) -> None:
    st.subheader("Scope 3: start here")
    st.write("Scope 3 is everything else in your value chain: what you buy, how people travel, what happens to your waste and products. "
             "There are 15 categories. You do not have to calculate all of them, but you must say which ones you left out and why.")
    with st.expander("The 15 categories in plain words", expanded=False):
        df = pd.DataFrame([{"Cat": c, "Name": r["name"], "Side": r["stream"], "What it covers": r["covers"], "Data you need": r["data_to_collect"],
                            "Methods": r["methods"]} for c, r in s3.categories.items()])
        st.dataframe(df, hide_index=True, width="stretch")
    with st.expander("Four ways to calculate (best to roughest)", expanded=False):
        st.markdown("1. **Supplier-specific**: the supplier gives you a footprint per unit (you type it in, with its source).\n"
                    "2. **Average-data**: your physical activity (km, tonnes, nights) times a published average factor.\n"
                    "3. **Spend-based**: money spent times a published factor per dollar. Quick but rough.\n"
                    "4. **Your own data**: for categories with no free default factors (Cats 8 and 10 to 15) you bring your own factor and its source.\n\n"
                    "Every line gets a data-quality score from 1 (best) to 5 (weakest). Defaults: supplier-specific 2, average-data 3, spend-based 4, your own data 3. You can change a score per line. "
                    "This is a simple scale for this app, not the full five-indicator matrix.")
    st.markdown("**Screen your 15 categories.** Tick *Relevant* for each category that matters, and the reasons (size, influence, risk, stakeholders, outsourced). "
                "If you leave one out, tick *Exclude* and write the reason.")
    base = pd.DataFrame([{"Cat": c, "Name": r["name"], "Relevant": False, "Size": False, "Influence": False, "Risk": False,
                          "Stakeholders": False, "Outsourced": False, "Exclude": False, "Reason if excluded": ""} for c, r in s3.categories.items()])
    if "s3_screen_df" not in st.session_state:
        st.session_state["s3_screen_df"] = base
    edited = st.data_editor(st.session_state["s3_screen_df"], hide_index=True, width="stretch", key="s3_screen_editor",
                            disabled=["Cat", "Name"], column_config={"Cat": st.column_config.NumberColumn(width="small"),
                                                                    "Reason if excluded": st.column_config.TextColumn(width="large")})
    st.session_state["s3_screen_df"] = edited
    for p in S3.check_screening(screening_from_state()):
        st.warning(p)
    st.caption("Criteria follow the GHG Protocol Scope 3 Standard, chapter 6 (size, influence, risk, stakeholders, outsourcing). "
               "Whether an exclusion is acceptable is a judgement for you and your assurance provider.")


# ------------------------------------------------------------------ Phase 1: physical activity
def _factor_form(s3: S3.S3Data, cats: dict, key: str, help_text: str, gwp_version: str) -> None:
    """cats: {category number: label}. Pick a factor, enter the activity, add it to the list."""
    c1, c2 = st.columns([1, 2])
    cat = c1.selectbox("Category", list(cats), format_func=lambda c: f"{c}. {cats[c]}", key=f"{key}_cat") if len(cats) > 1 else list(cats)[0]
    groups = sorted({f["group"] for f in S3.factors_for(s3, cat)})
    if not groups:
        st.info("No free default factors are loaded for this category yet.")
        return
    grp = c2.selectbox("Type of factor", groups, key=f"{key}_grp")
    text = st.text_input("Search (optional)", key=f"{key}_q", placeholder="for example: diesel, economy, landfill, rail")
    opts = [f for f in S3.factors_for(s3, cat, text) if f["group"] == grp][:400]
    if not opts:
        st.info("Nothing matches. Clear the search box.")
        return
    ids = [f["factor_id"] for f in opts]
    fid = st.selectbox("Factor", ids, format_func=lambda i: s3.factors[i]["name"], key=f"{key}_f")
    f = s3.factors[fid]
    basis = f["basis"]
    st.caption(f"Factor basis: {basis}. Source: {f['source']}, {f['source_table']}.")
    a, b, c, d = st.columns(4)
    two = bool(f["unit2"])
    uopts = UNIT_CHOICES.get(f["unit"], [f["unit"]])
    amount = a.number_input(("Weight moved" if two else "Amount"), min_value=0.0, value=0.0, step=1.0, key=f"{key}_a")
    unit = b.selectbox("Unit", uopts, key=f"{key}_u")
    amount2 = unit2 = None
    if two:
        amount2 = c.number_input("Distance", min_value=0.0, value=0.0, step=1.0, key=f"{key}_a2")
        unit2 = d.selectbox("Distance unit", DIST_UNITS, index=DIST_UNITS.index(f["unit2"]) if f["unit2"] in DIST_UNITS else 0, key=f"{key}_u2")
    label = st.text_input("Label (optional)", key=f"{key}_l", placeholder="for example: sales team flights Q1")
    st.caption(help_text)
    if st.button("Add this line", icon=":material/add:", key=f"{key}_add", disabled=(amount <= 0 or (two and not amount2))):
        row = {"category": int(cat), "factor_id": fid, "label": label, "amount": amount, "unit": unit,
               "amount2": amount2, "unit2": unit2, "dq": None}
        st.session_state[STATE_KEYS["physical"]].append(row)
        _bump()
        st.rerun()


PHYS_COLS = {"category": st.column_config.NumberColumn("Cat", width="small"), "factor_id": st.column_config.TextColumn("Factor ID"),
             "label": "Label", "amount": st.column_config.NumberColumn("Amount", min_value=0.0), "unit": "Unit",
             "amount2": st.column_config.NumberColumn("Distance", min_value=0.0), "unit2": "Distance unit",
             "dq": st.column_config.NumberColumn("Data quality (1 to 5)", min_value=1, max_value=5, step=1)}


def panel_physical(s3: S3.S3Data, cats: dict, key: str, title: str, intro: str, help_text: str, inv, gwp_version: str) -> None:
    st.subheader(title)
    st.write(intro)
    if 7 in cats:
        with st.expander("Commute helper: work out the yearly distance"):
            h1, h2, h3 = st.columns(3)
            n = h1.number_input("Employees using this mode", min_value=0, value=0, step=1, key=f"{key}_hn")
            km1 = h2.number_input("One-way distance (km)", min_value=0.0, value=0.0, step=1.0, key=f"{key}_hd")
            days = h3.number_input("Commuting days per year", min_value=0, value=0, step=1, key=f"{key}_hdays")
            st.write(f"Yearly passenger-distance: **{n * km1 * 2 * days:,.0f} km**. Use it as the amount below (pick the matching mode as the factor).")
    _factor_form(s3, cats, key, help_text, gwp_version)
    st.markdown("**Your lines** (you can change the amount or delete a row):")
    _rows_editor("physical", list(cats), PHYS_COLS, f"{key}_ed", disabled=["category", "factor_id"])
    if not [r for r in st.session_state[STATE_KEYS["physical"]] if int(r["category"]) in cats]:
        st.caption("No lines yet.")
    _show_lines(inv, list(cats))


def panel_energy(s3: S3.S3Data, D: calc.Data, inv, gwp_version: str) -> None:
    st.subheader("Fuel and energy not in Scope 1 or 2 (Category 3)")
    st.write("Two parts: (a) the upstream cost of the fuel you burn (digging, refining, shipping it), and (b) electricity lost in the wires before it reaches you.")
    st.markdown("**(a) Upstream fuel emissions.** Factors are UK DESNZ well-to-tank values. They fit UK supply chains; use them for other countries only as a rough stand-in.")
    _factor_form(s3, {3: "Fuel- and energy-related"}, "s3_eng", "Enter the same fuel quantity you used in Scope 1 or 2.", gwp_version)
    st.markdown("**(b) Electricity transmission and distribution losses.** Uses the national loss rate (World Bank, from IEA energy statistics) and the grid factor already in this app.")
    ccs = sorted({c for c in s3.loss if any(g["country"] == c for g in D.grid.values())}, key=lambda c: s3.loss[c]["country_name"])
    a, b, c = st.columns(3)
    cc = a.selectbox("Grid-loss country", ccs, index=ccs.index("US") if "US" in ccs else 0, format_func=lambda c: f"{s3.loss[c]['country_name']} ({s3.loss[c]['loss_pct_of_output']:g}% loss)", key="s3_td_cc")
    regs = {g["region_name"]: k for k, g in D.grid.items() if g["country"] == cc}
    rn = b.selectbox("Grid region", list(regs), key="s3_td_reg")
    kwh = c.number_input("Electricity you used (kWh)", min_value=0.0, value=0.0, step=1000.0, key="s3_td_kwh")
    if st.button("Add loss line", icon=":material/add:", key="s3_td_add", disabled=kwh <= 0):
        st.session_state[STATE_KEYS["tdloss"]].append({"country_code": cc, "region_id": regs[rn], "kwh": kwh, "label": f"T&D losses {s3.loss[cc]['country_name']}", "dq": None})
        _bump()
        st.rerun()
    td = st.session_state[STATE_KEYS["tdloss"]]
    if td:
        df = st.data_editor(pd.DataFrame(td), num_rows="dynamic", key=f"s3_td_ed_{st.session_state['s3_edit_n']}", width="stretch",
                            disabled=["country_code", "region_id"], hide_index=True)
        st.session_state[STATE_KEYS["tdloss"]] = [{k: (None if (isinstance(v, float) and v != v) else v) for k, v in r.items()}
                                                   for r in df.to_dict("records") if r.get("country_code")]
    _rows_editor("physical", [3], PHYS_COLS, "s3_eng_ed", disabled=["category", "factor_id"])
    _show_lines(inv, [3])
