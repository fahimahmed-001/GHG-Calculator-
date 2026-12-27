"""Streamlit screens for Scope 3. All numbers come from scope3.py and the CSV files in data/."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import calc
import scope3 as S3
import bulk3
import actions3
import supplier3
import target3
import factorload3
import sector3
import pcf3
import consist3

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
                            "t CO2e": round(l.co2e_t, 4), "Data quality": f"{l.dq} ({S3.DQ_LABEL[l.dq]})", "Factor basis": l.factor_basis or "n/a", "Factor used": l.factor_note,
                            "Source": l.source} for l in lines])
        st.dataframe(df, hide_index=True, width="stretch")
        st.metric("Total for this screen (t CO2e)", f"{sum(l.co2e_t for l in lines):,.3f}")
        notes = sorted({w for l in lines for w in l.warnings})
        for w in notes:
            st.caption(f"Note: {w}")
    for sec, i, msg in errs:
        st.warning(f"{sec} row {i}: {msg}")


# ------------------------------------------------------------------ Phase 0: screen
def selected_frameworks() -> list:
    return st.session_state.get("s3_fw") or ["GHGP"]


def _framework_picker(s3: S3.S3Data) -> None:
    st.markdown("**Which framework are you reporting under?** Pick one or more. The app shows what each expects for Scope 3 and checks your work against it on the results page.")
    fws = s3.frameworks
    sel = st.multiselect("Reporting frameworks", list(fws), default=selected_frameworks(), format_func=lambda i: fws[i]["name"], key="s3_fw_sel",
                         label_visibility="collapsed")
    st.session_state["s3_fw"] = sel or ["GHGP"]
    for i in st.session_state["s3_fw"]:
        r = fws[i]
        with st.expander(r["name"], expanded=len(st.session_state["s3_fw"]) == 1):
            st.write(r["scope3_expectation"])
            st.caption(f"Source: [{r['source']}]({r['source_url']}). Verification: {r['verification']}")
    st.caption("The app checks that your numbers meet the disclosure items; it does not decide whether you are legally required to report. Confirm that with your advisor.")


def panel_screen(s3: S3.S3Data) -> None:
    st.subheader("Scope 3: start here")
    st.write("Scope 3 is everything else in your value chain: what you buy, how people travel, what happens to your waste and products. "
             "There are 15 categories. You do not have to calculate all of them, but you must say which ones you left out and why.")
    _framework_picker(s3)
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
    packs = sector3.load_packs()
    pc1, pc2 = st.columns([3, 1])
    pick = pc1.selectbox("Industry starter pack (optional)", [p["label"] for p in packs], index=None, placeholder="Choose your sector", key="s3_pack_sel",
                         help="Ticks the categories CDP lists as relevant for the sector. You can change every tick afterwards.")
    if pc2.button("Apply pack", key="s3_pack_apply", disabled=pick is None, icon=":material/checklist:"):
        pk = next(p for p in packs if p["label"] == pick)
        df0 = st.session_state["s3_screen_df"].copy()
        df0["Relevant"] = df0["Cat"].isin(pk["cats"]) | df0["Relevant"]
        st.session_state["s3_screen_df"] = df0
        st.session_state["s3_screen_n"] = st.session_state.get("s3_screen_n", 0) + 1
        st.session_state["s3_pack_used"] = pk["label"]
    if pick:
        pk = next(p for p in packs if p["label"] == pick)
        st.caption(f"CDP lists categories {', '.join(str(c) for c in pk['cats'])} for this sector (CDP technical note, section {pk['section']}). "
                   "It was written for CDP's high-impact sectors from 2021 response data and is a starting point, not a rule. "
                   "Categories are only ticked, never excluded.")
    edited = st.data_editor(st.session_state["s3_screen_df"], hide_index=True, width="stretch", key=f"s3_screen_editor_{st.session_state.get('s3_screen_n', 0)}",
                            disabled=["Cat", "Name"], column_config={"Cat": st.column_config.NumberColumn(width="small"),
                                                                    "Reason if excluded": st.column_config.TextColumn(width="large")})
    st.session_state["s3_screen_df"] = edited
    for p in S3.check_screening(screening_from_state()):
        st.warning(p)
    st.caption("Criteria follow the GHG Protocol Scope 3 Standard (size, influence, risk, stakeholders, outsourcing). "
               "Whether an exclusion is acceptable is a judgement for you and your assurance provider.")


# ------------------------------------------------------------------ Phase 1: physical activity
def _country() -> tuple:
    """Sidebar country (code, name)."""
    cc = st.session_state.get("country_sel") or "US"
    try:
        name = calc.load_data().countries.get(cc, {}).get("country_name", cc)
    except Exception:
        name = cc
    return cc, name


def _factor_form(s3: S3.S3Data, cats: dict, key: str, help_text: str, gwp_version: str) -> None:
    """cats: {category number: label}. Pick a factor, enter the activity, add it to the list.
    Factors for your country come first; if none are loaded for this category, international norms are shown and labelled."""
    cc, cname = _country()
    c1, c2 = st.columns([1, 2])
    cat = c1.selectbox("Category", list(cats), format_func=lambda c: f"{c}. {cats[c]}", key=f"{key}_cat") if len(cats) > 1 else list(cats)[0]
    local = S3.country_factor_ids(s3, cat, cc, cname)
    allf = S3.factors_for(s3, cat)
    if not allf:
        st.info("No free default factors are loaded for this category yet.")
        return
    mode = "all"
    if local:
        mode = st.radio("Which factors?", ["Best for my country", "All factors"], horizontal=True, key=f"{key}_mode",
                        help=f"Country factors for {cname} are loaded for this category. 'All factors' also shows the international norms.")
        mode = "local" if mode.startswith("Best") else "all"
        if mode == "local":
            st.caption(f"Showing factors for {cname}. Switch to 'All factors' for international norms (UK DESNZ, US EPA) as stand-ins.")
    else:
        st.info(f"No {cname}-specific factors are loaded for this category. The international norm factors below are stand-ins and will be labelled as such.")
    pool = [f for f in allf if f["factor_id"] in local] if mode == "local" else allf
    groups = sorted({f["group"] for f in pool})
    grp = c2.selectbox("Type of factor", groups, key=f"{key}_grp")
    text = st.text_input("Search (optional)", key=f"{key}_q", placeholder="for example: diesel, economy, landfill, rail")
    opts = [f for f in S3.factors_for(s3, cat, text) if f["group"] == grp and f in pool][:400]
    if not opts:
        st.info("Nothing matches. Clear the search box.")
        return
    ids = [f["factor_id"] for f in opts]
    fid = st.selectbox("Factor", ids, format_func=lambda i: s3.factors[i]["name"] + (f"  [{s3.factors[i]['region']}]" if s3.factors[i]["region"] else ""), key=f"{key}_f")
    f = s3.factors[fid]
    basis = f["basis"]
    tag = "Country-specific factor" if f["factor_id"] in local else "International norm (stand-in)"
    st.caption(f"{tag}. Factor basis: {basis}. Source: {f['source']}, {f['source_table']}.")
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
               "amount2": amount2, "unit2": unit2, "dq": None, "country": cc}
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
    _rows_editor("physical", list(cats), PHYS_COLS, f"{key}_ed", disabled=["category", "factor_id", "country"])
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
    _rows_editor("physical", [3], PHYS_COLS, "s3_eng_ed", disabled=["category", "factor_id", "country"])
    _show_lines(inv, [3])


# ------------------------------------------------------------------ Phase 2: purchases (Cats 1 and 2)
SPEND_COLS = {"category": st.column_config.NumberColumn("Cat", width="small"), "naics": st.column_config.TextColumn("NAICS code"),
              "label": "Label", "amount": st.column_config.NumberColumn("Spend", min_value=0.0),
              "year": st.column_config.NumberColumn("Year of purchase", step=1, format="%d"), "currency": "Currency",
              "usd_per_unit": st.column_config.NumberColumn("USD per 1 unit of currency", min_value=0.0),
              "dq": st.column_config.NumberColumn("Data quality (1 to 5)", min_value=1, max_value=5, step=1)}
USER_COLS = {"category": st.column_config.NumberColumn("Cat", width="small"), "label": "Label", "activity": "What it is",
             "amount": st.column_config.NumberColumn("Amount", min_value=0.0), "unit": "Unit",
             "kg_co2e_per_unit": st.column_config.NumberColumn("kg CO2e per unit", min_value=0.0, format="%.6g"),
             "biogenic_kg_per_unit": st.column_config.NumberColumn("Biogenic CO2 per unit (kg)", min_value=0.0, format="%.6g"),
             "source_note": st.column_config.TextColumn("Where the factor comes from", width="large"),
             "method": st.column_config.SelectboxColumn("Method", options=["supplier-specific", "user-data"]),
             "dq": st.column_config.NumberColumn("Data quality (1 to 5)", min_value=1, max_value=5, step=1)}


def _user_form(key: str, cats: dict, default_method: str, intro: str) -> None:
    c1, c2 = st.columns([1, 2])
    cat = c1.selectbox("Category", list(cats), format_func=lambda c: f"{c}. {cats[c]}", key=f"{key}_cat") if len(cats) > 1 else list(cats)[0]
    act = c2.text_input("What is it?", key=f"{key}_act", placeholder="for example: steel from Supplier X, or: 2026 sold laptops, use phase")
    a, b, c = st.columns(3)
    amount = a.number_input("Amount", min_value=0.0, value=0.0, step=1.0, key=f"{key}_a")
    unit = b.text_input("Unit", key=f"{key}_u", placeholder="kg, unit, kWh, m2, tCO2e ...")
    fac = c.number_input("kg CO2e per unit", min_value=0.0, value=0.0, step=0.1, format="%.6g", key=f"{key}_fac")
    src = st.text_input("Where does your factor come from? (required)", key=f"{key}_src", placeholder="supplier report, EPD, LCA study, your own calculation")
    bio = st.number_input("Biogenic CO2 per unit, kg (optional)", min_value=0.0, value=0.0, step=0.1, format="%.6g", key=f"{key}_bio",
                          help="CO2 from burning or rotting plant material (wood, biofuel). It is reported separately and is not added to your total. Leave 0 if unknown.")
    method = default_method
    if default_method == "supplier-specific":
        method = "supplier-specific"
    st.caption(intro)
    if st.button("Add this line", icon=":material/add:", key=f"{key}_add", disabled=(amount <= 0 or not src.strip())):
        st.session_state[STATE_KEYS["user"]].append({"category": int(cat), "label": act, "activity": act, "amount": amount, "unit": unit,
                                                     "kg_co2e_per_unit": fac, "source_note": src.strip(), "method": method, "dq": None,
                                                     "biogenic_kg_per_unit": bio or None})
        _bump()
        st.rerun()


def panel_purchases(s3: S3.S3Data, inv, gwp_version: str) -> None:
    st.subheader("Purchases and capital goods (Categories 1 and 2)")
    st.write("What you bought: goods, services and equipment. The quick way is spend-based: money spent times a factor per dollar for that kind of industry. "
             "If a supplier gives you a footprint per unit, use that instead; it is better.")
    tab_a, tab_b = st.tabs(["I know what I spent", "I have supplier data"])
    with tab_a:
        c1, c2 = st.columns([1, 2])
        cat = c1.selectbox("Category", [1, 2], format_func=lambda c: f"{c}. {s3.categories[c]['name']}", key="s3_buy_cat")
        text = c2.text_input("Search the industry list", key="s3_buy_q", placeholder="for example: steel, software, paper, trucking, hotels")
        hits = S3.spend_search(s3, text, 60)
        if not hits:
            st.info("Nothing matches. Try another word.")
        else:
            code = st.selectbox("Industry (US NAICS 2017)", [h["naics_2017"] for h in hits],
                                format_func=lambda k: f"{k}  {s3.spend[str(k)]['title']}  ({s3.spend[str(k)]['kg_co2e_per_usd_with_margins']:g} kg CO2e per USD)", key="s3_buy_naics")
            a, b, c, d = st.columns(4)
            amount = a.number_input("Amount spent", min_value=0.0, value=0.0, step=1000.0, key="s3_buy_amt")
            year = b.selectbox("Year you paid", sorted(s3.cpi, reverse=True), key="s3_buy_year")
            cur = c.text_input("Currency", value="USD", max_chars=3, key="s3_buy_cur")
            rate = d.number_input("USD per 1 unit of currency", min_value=0.0, value=1.0, step=0.01, key="s3_buy_rate", disabled=cur.strip().upper() in ("USD", ""))
            lab = st.text_input("Label (optional)", key="s3_buy_lab")
            st.caption("The factor is per 2024 US dollar. Your spend is moved to 2024 prices with the US consumer price index (BLS), so use the exchange rate of the year you paid. "
                       "Each year uses the US CPI-U annual average. 2025 is an 11-month average because BLS did not collect October 2025. For a year after the last loaded year, enter the spend in 2024 dollars.")
            if st.button("Add this line", icon=":material/add:", key="s3_buy_add", disabled=amount <= 0):
                st.session_state[STATE_KEYS["spend"]].append({"category": int(cat), "naics": str(code), "label": lab, "amount": amount, "year": int(year),
                                                              "currency": cur.strip().upper() or "USD", "usd_per_unit": None if cur.strip().upper() in ("USD", "") else rate, "dq": None})
                _bump()
                st.rerun()
        _rows_editor("spend", [1, 2], SPEND_COLS, "s3_buy_ed", disabled=["category", "naics"])
    with tab_b:
        _user_form("s3_sup", {1: s3.categories[1]["name"], 2: s3.categories[2]["name"]}, "supplier-specific",
                   "Supplier-specific data scores better (2) than spend-based (4). Keep the supplier's report so an auditor can see it.")
        _rows_editor("user", [1, 2], USER_COLS, "s3_sup_ed", disabled=["category"])
    _show_lines(inv, [1, 2])


# ------------------------------------------------------------------ Phase 3: other categories (8, 10 to 15)
OTHER_CATS = (8, 10, 11, 12, 13, 14, 15)
GUIDE = {
    8: ("Energy used in assets you lease from others and that are not in your Scope 1 or 2.",
        "Leased floor area or asset energy use x your factor (kg CO2e per kWh, per m2, or per hour).",
        "Landlord utility bills, floor area, hours of use."),
    10: ("Your customers process your intermediate products further.",
         "Tonnes sold x processing energy per tonne x grid or fuel factor.",
         "Quantity sold by product, customer processing energy or emissions per unit."),
    11: ("Customers use your products. Direct use-phase (fuel or gas burned, leaks) is required if relevant; indirect (electricity-using products) is optional.",
         "Units sold x lifetime uses x energy or fuel per use x factor of that energy.",
         "Units sold, product lifetime, energy per use, where the product is used."),
    12: ("What happens to your products and packaging when they are thrown away. For standard materials use the Waste screen (Category 12 factors are there). Use this form for anything else.",
         "Mass sold by material x share going to each treatment route x waste factor.",
         "Mass of products and packaging sold, treatment route shares."),
    13: ("Assets you own and lease to others, and that are not in your Scope 1 or 2.",
         "Tenant energy use or floor area x your factor.",
         "Tenant energy data, floor area, lease terms."),
    14: ("Operations of franchises that are not already in your Scope 1 or 2.",
         "Franchise energy and fuel use x factors, or franchise count x average per franchise.",
         "Franchisee utility data, number of franchises."),
    15: ("Emissions of companies and projects you invest in or lend to. Mostly for banks, funds and large investors.",
         "Investee emissions x your share of ownership or financing. For a ready-made total use amount = tonnes CO2e and factor = 1000.",
         "Investee Scope 1 and 2 (and 3) emissions, your share of equity or debt."),
}


def _fill_helper_cb(rid: str, kwh_key: str, D: calc.Data, gwp: str, key: str) -> None:
    kwh = float(st.session_state.get(kwh_key, 0) or 0)
    one = calc.calc_electricity_location(D, rid, 1.0, gwp)
    st.session_state[f"{key}_fac"] = round(one.co2e_kg * kwh, 6)
    st.session_state[f"{key}_src"] = f"{kwh:g} kWh per unit x grid factor for {one.activity}: {one.source}"


def panel_other(s3: S3.S3Data, D: calc.Data, inv, gwp_version: str) -> None:
    st.subheader("Other categories (8, 10 to 15)")
    st.write("These categories have no free default factors that fit everyone, so the app asks for your own factor and its source and does the rest. "
             "A blank or unsourced factor is refused. If a category does not apply to you, say so in **Screen** and write the reason.")
    cat = st.selectbox("Category", list(OTHER_CATS), format_func=lambda c: f"{c}. {s3.categories[c]['name']}", key="s3_oth_catpick")
    what, formula, data = GUIDE[cat]
    st.markdown(f"**What it is:** {what}\n\n**Formula:** {formula}\n\n**Data to collect:** {data}")
    with st.expander("Helper: turn electricity use per unit into a factor using this app's grid data"):
        ccs = sorted({g["country"] for g in D.grid.values()})
        names = {c: D.countries[c]["country_name"] for c in ccs if c in D.countries}
        cc = st.selectbox("Country", list(names), format_func=lambda c: names[c], key="s3_oth_hc") if False else st.selectbox(
            "Use-location country", list(names), format_func=lambda c: names[c], index=list(names).index("US") if "US" in names else 0, key="s3_oth_hc")
        regs = {g["region_name"]: k for k, g in D.grid.items() if g["country"] == cc}
        rn = st.selectbox("Grid region", list(regs), key="s3_oth_hr")
        st.number_input("kWh used per unit", min_value=0.0, value=0.0, step=0.1, key="s3_oth_hk")
        st.button("Put this in the factor box", key="s3_oth_hb", on_click=_fill_helper_cb, args=(regs[rn], "s3_oth_hk", D, gwp_version, "s3_oth"))
    _user_form("s3_oth", {cat: s3.categories[cat]["name"]}, "user-data", "These lines get a default data-quality score of 3. Change it in the table if your data is better or worse.")
    _rows_editor("user", list(OTHER_CATS), USER_COLS, "s3_oth_ed", disabled=["category"])
    _show_lines(inv, list(OTHER_CATS))


# ------------------------------------------------------------------ Phase 4: results
def load_example() -> None:
    """Example activity so a reviewer can see every screen. Activity numbers are invented; factors are the real loaded ones."""
    s3 = S3.load_s3()

    def fid(cat, group_part, name_part):
        for f in s3.factors.values():
            if str(f["category"]) == str(cat) and group_part in f["group"] and name_part.lower() in f["name"].lower():
                return f["factor_id"]
        raise KeyError((cat, name_part))

    steel = next((k for k, r in s3.spend.items() if "iron and steel mills" in r["title"].lower()), None) or next(iter(s3.spend))
    office = next((k for k, r in s3.spend.items() if "software" in r["title"].lower()), next(iter(s3.spend)))
    st.session_state[STATE_KEYS["physical"]] = [
        {"category": 6, "factor_id": "EPA-T10-10-C6", "label": "Short flights", "amount": 12000.0, "unit": "mile", "amount2": None, "unit2": None, "dq": None},
        {"category": 6, "factor_id": "EPA-T10-11-C6", "label": "Medium flights", "amount": 40000.0, "unit": "mile", "amount2": None, "unit2": None, "dq": None},
        {"category": 6, "factor_id": fid(6, "Hotel", "UK"), "label": "Hotel nights (UK)", "amount": 120.0, "unit": "night", "amount2": None, "unit2": None, "dq": None},
        {"category": 7, "factor_id": "EPA-T10-09-C7", "label": "Bus commuters", "amount": 90000.0, "unit": "mile", "amount2": None, "unit2": None, "dq": None},
        {"category": 4, "factor_id": "EPA-T8-04-C4", "label": "Inbound goods by truck", "amount": 400.0, "unit": "short ton", "amount2": 600.0, "unit2": "mile", "dq": None},
        {"category": 5, "factor_id": fid(5, "EPA WARM", "Mixed MSW - Landfilled"), "label": "General waste", "amount": 35.0, "unit": "short ton", "amount2": None, "unit2": None, "dq": None},
        {"category": 5, "factor_id": fid(5, "EPA WARM", "Mixed Paper (general) - Recycled"), "label": "Paper", "amount": 12.0, "unit": "short ton", "amount2": None, "unit2": None, "dq": None},
    ]
    st.session_state[STATE_KEYS["spend"]] = [
        {"category": 1, "naics": steel, "label": "Steel purchases", "amount": 250000.0, "year": 2023, "currency": "USD", "usd_per_unit": None, "dq": None},
        {"category": 1, "naics": office, "label": "Software", "amount": 60000.0, "year": 2024, "currency": "USD", "usd_per_unit": None, "dq": None},
    ]
    st.session_state[STATE_KEYS["user"]] = []
    st.session_state[STATE_KEYS["tdloss"]] = [{"country_code": "US", "region_id": "US-ERCT", "kwh": 800000.0, "label": "T&D losses", "dq": None}]
    st.session_state["s3_edit_n"] += 1
    base = pd.DataFrame([{"Cat": c, "Name": r["name"], "Relevant": c in (1, 3, 4, 5, 6, 7), "Size": c in (1, 4), "Influence": False,
                          "Risk": False, "Stakeholders": c in (6, 7), "Outsourced": c == 4, "Exclude": c in (13, 15),
                          "Reason if excluded": "We own no leased-out assets" if c == 13 else ("We make no investments" if c == 15 else "")}
                         for c, r in s3.categories.items()])
    st.session_state["s3_screen_df"] = base
    st.session_state["s3_screen_n"] = st.session_state.get("s3_screen_n", 0) + 1


def _scope_table(S: dict, s3_t: float) -> pd.DataFrame:
    return pd.DataFrame([
        {"Scope": "Scope 1", "t CO2e": S["scope1_t"]},
        {"Scope": "Scope 2, location-based", "t CO2e": S["scope2_location_t"]},
        {"Scope": "Scope 2, market-based", "t CO2e": S["scope2_market_t"]},
        {"Scope": "Scope 3", "t CO2e": s3_t}])


def panel_results(s3: S3.S3Data, D: calc.Data, inv, S: dict, gwp_version: str, country: str, load_cb, s12_lines=None) -> None:
    import altair as alt
    import polish
    st.subheader("Scope 3 results")
    sm = inv.summary
    if not inv.lines:
        st.markdown(polish.empty_state_html("No Scope 3 numbers yet", "Add lines on the Scope 3 screens, or load example activity to see how this page works."), unsafe_allow_html=True)
        st.button("Load example Scope 3 activity", icon=":material/science:", key="s3_ex_btn", on_click=load_cb)
        for sec, i, msg in inv.errors:
            st.warning(f"{sec} row {i}: {msg}")
        return
    cov = sm["coverage"]
    done = sum(1 for c in cov.values() if c["status"] == "calculated")
    up = sum(sm["by_category_t"][c] for c in s3.categories if s3.categories[c]["stream"] == "upstream")
    down = sm["total_t"] - up
    a, b, c, d = st.columns(4)
    a.metric("Scope 3 total (t CO2e)", f"{sm['total_t']:,.1f}")
    b.metric("Upstream / downstream (t)", f"{up:,.0f} / {down:,.0f}")
    c.metric("Categories calculated", f"{done} of 15")
    d.metric("Average data quality", f"{sm['dq_weighted']:.1f} of 5" if sm["dq_weighted"] else "n/a", help="1 is best, 5 is weakest. Weighted by emissions.")
    cc = consist3.check(s12_lines or [], inv.lines, screening_from_state(),
                        sum(float(r.get("kwh") or 0) for r in st.session_state.get(STATE_KEYS["tdloss"], [])))
    if any(x["level"] == "warn" for x in cc) or len(cc) > 1:
        with st.expander("Check: Scope 1 and 2 energy against Category 3", expanded=any(x["level"] == "warn" for x in cc)):
            for x in cc:
                (st.warning if x["level"] == "warn" else st.caption)(x["text"])
    if sm.get("biogenic_co2_t"):
        st.info(f"Biogenic CO2 reported separately: {sm['biogenic_co2_t']:,.2f} t. It is not in the totals above (GRI 305 asks for it to be shown on its own).")
    st.markdown("**All scopes together** (reported separately, as the GHG Protocol asks)")
    sc = _scope_table(S, sm["total_t"])
    st.dataframe(sc.assign(**{"t CO2e": sc["t CO2e"].map(lambda v: f"{v:,.2f}")}), hide_index=True, width="stretch")

    st.markdown("**Where it comes from**")
    rows = [(f"{c}. {s3.categories[c]['name']}", t) for c, t in sorted(sm["by_category_t"].items(), key=lambda kv: -kv[1]) if t > 0]
    st.markdown(polish.sankey_svg(rows), unsafe_allow_html=True)
    cdf = pd.DataFrame([{"Category": f"{c}. {s3.categories[c]['name']}", "t CO2e": t, "Side": s3.categories[c]["stream"].title()}
                        for c, t in sm["by_category_t"].items() if t > 0])
    ch = alt.Chart(cdf).mark_bar().encode(x=alt.X("t CO2e:Q"), y=alt.Y("Category:N", sort="-x", title=None),
                                          color=alt.Color("Side:N", scale=alt.Scale(domain=["Upstream", "Downstream"], range=["#1f9d55", "#0b4a2d"])),
                                          tooltip=["Category", alt.Tooltip("t CO2e:Q", format=",.2f"), "Side"]).properties(height=max(120, 34 * len(cdf)))
    st.altair_chart(ch, width="stretch")

    st.markdown("**Biggest lines (hotspots)**")
    top = sorted(inv.lines, key=lambda l: -l.co2e_kg)[:10]
    st.dataframe(pd.DataFrame([{"Cat": l.category, "Line": l.label or l.activity, "Method": l.method, "t CO2e": round(l.co2e_t, 3),
                                "Share": f"{l.co2e_kg / (sm['total_t'] * 1000):.0%}" if sm["total_t"] else "", "Data quality": l.dq} for l in top]),
                 hide_index=True, width="stretch")

    st.markdown("**How good is the data?**")
    q1, q2 = st.columns(2)
    mdf = pd.DataFrame([{"Method": m, "t CO2e": t} for m, t in sm["by_method_t"].items() if t > 0])
    q1.altair_chart(alt.Chart(mdf).mark_bar(color="#1f9d55").encode(x="t CO2e:Q", y=alt.Y("Method:N", sort="-x", title=None),
                                                                      tooltip=["Method", alt.Tooltip("t CO2e:Q", format=",.2f")]).properties(height=120), width="stretch")
    dq_t = {k: 0.0 for k in range(1, 6)}
    for l in inv.lines:
        dq_t[l.dq] += l.co2e_t
    ddf = pd.DataFrame([{"Score": f"{k} {S3.DQ_LABEL[k]}", "t CO2e": v} for k, v in dq_t.items() if v > 0])
    q2.altair_chart(alt.Chart(ddf).mark_bar(color="#0b4a2d").encode(x="t CO2e:Q", y=alt.Y("Score:N", sort=None, title=None),
                                                                      tooltip=["Score", alt.Tooltip("t CO2e:Q", format=",.2f")]).properties(height=140), width="stretch")
    weak = (dq_t[4] + dq_t[5]) / sm["total_t"] if sm["total_t"] else 0
    st.caption(f"{weak:.0%} of this Scope 3 total rests on weak data (score 4 or 5). The free sources used here give no published numeric uncertainty range for these factors, "
               "so none is shown. Improve the biggest weak lines first, with supplier data or physical quantities.")

    st.markdown("**Coverage: what you did, left out, or still owe**")
    cdf2 = pd.DataFrame([{"Cat": c, "Category": s3.categories[c]["name"], "Status": v["status"], "t CO2e": round(v["t"], 3), "Lines": v["lines"],
                          "Why relevant": ", ".join(v["criteria"]), "Reason excluded": v["reason"] if v["status"] == "excluded" else ""} for c, v in cov.items()])
    st.dataframe(cdf2, hide_index=True, width="stretch")
    for p in S3.check_screening(screening_from_state()):
        st.warning(p)
    todo = [c for c, v in cov.items() if v["status"] in ("relevant, no data yet", "not screened")]
    if todo:
        st.caption("Still to decide: categories " + ", ".join(str(c) for c in todo) + ". Calculate them or exclude them with a reason.")
    for sec, i, msg in inv.errors:
        st.warning(f"{sec} row {i}: {msg}")

    st.markdown("**Framework checklist**")
    fw_rows = S3.framework_checklist(selected_frameworks(), inv, screening_from_state(), st.session_state.get("base_year_txt", ""),
                                     (S.get("scope1_t", 0) or 0) + (S.get("scope2_location_t", 0) or 0), s3)
    st.dataframe(pd.DataFrame(fw_rows), hide_index=True, width="stretch")
    st.caption("Chosen on the Screen page. Done / To do reflect what is in the app now; they do not prove compliance or assurance.")

    st.markdown("**Standards behind this page**")
    rows = [r for r in D.standards if "scope3" in r["applies_to"].split(";")]
    st.dataframe(pd.DataFrame([{"ID": r["map_id"], "Standard": r["standard"], "Reference": r["reference"], "In plain language": r["plain_language"],
                                "How it was checked": r["verification"]} for r in rows]), hide_index=True, width="stretch")
    st.download_button("Download Scope 3 lines (CSV)", scope3_lines_df(inv).to_csv(index=False), "scope3_lines.csv", "text/csv", key="s3_dl_csv")
    st.caption("The Word report, Excel record and audit trail on the Report screen include Scope 3 too.")


def scope3_lines_df(inv) -> pd.DataFrame:
    return pd.DataFrame([{"category": l.category, "category_name": l.category_name, "method": l.method, "label": l.label, "activity": l.activity,
                          "amount": l.amount, "unit": l.unit, "co2e_kg": l.co2e_kg, "co2e_t": l.co2e_t, "data_quality": l.dq,
                          "factor_id": l.factor_id, "factor_basis": l.factor_basis, "factor_region": l.region, "factor": l.factor_note, "source": l.source, "source_url": l.source_url,
                          "warnings": " | ".join(l.warnings)} for l in inv.lines])


# ------------------------------------------------------------------ Bulk upload
def panel_import(s3: S3.S3Data, gwp_version: str) -> None:
    st.subheader("Bulk upload")
    st.write("Bring your purchases, travel, freight and waste in from a spreadsheet. Every row is checked with the same engine as the screens. "
             "A row that cannot be matched to one factor is rejected with the reason, and nothing is guessed.")
    cc, cname = _country()
    c1, c2 = st.columns(2)
    c1.download_button("Download the Excel template", bulk3.make_template(cc), "scope3_upload_template.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", icon=":material/download:", key="s3_tpl_dl",
                       help="Has instructions, example rows, a factor list, a NAICS list and the grid regions.")
    c2.caption(f"Factors for {cname} are matched first when your words fit more than one factor.")
    up = st.file_uploader("Upload your file (.xlsx or .csv)", type=["xlsx", "xlsm", "csv"], key="s3_up_file")
    kind = None
    if up is not None and up.name.lower().endswith(".csv"):
        kind = st.selectbox("What is in this CSV?", list(bulk3.SECTIONS), key="s3_up_kind", help="; ".join(f"{k}: {v[:60]}..." for k, v in bulk3.HELP.items()))
        st.caption(bulk3.HELP[kind])
    if up is None:
        with st.expander("What goes on each sheet"):
            for k, v in bulk3.HELP.items():
                st.markdown(f"**{k}**: {v}")
        return
    try:
        frames = bulk3.read_upload(up.getvalue(), up.name, kind)
    except Exception as e:  # unreadable file: say so plainly
        st.error(f"Could not read the file: {e}")
        return
    res = bulk3.process(frames, gwp_version, cc)
    a, b, c = st.columns(3)
    a.metric("Rows ready to add", res.n_good)
    b.metric("Rows rejected", res.n_bad)
    tot = sum(r["t CO2e"] or 0 for r in res.report if r["Status"].startswith("OK"))
    c.metric("Preview total (t CO2e)", f"{tot:,.2f}")
    rep = pd.DataFrame(res.report)
    if not rep.empty:
        rep = rep.sort_values("Status", key=lambda s_: s_.map(lambda v: 0 if v == "Rejected" else 1), kind="stable")
        st.dataframe(rep, hide_index=True, width="stretch")
        st.download_button("Download the check report (CSV)", rep.to_csv(index=False), "scope3_upload_check.csv", "text/csv", key="s3_rep_dl")
    mode = st.radio("How to add", ["Add to my existing rows", "Replace the rows of the sections in this file"], key="s3_up_mode", horizontal=True)
    if st.button(f"Add {res.n_good} good rows", icon=":material/playlist_add:", key="s3_up_add", disabled=res.n_good == 0):
        cur = {k: list(st.session_state.get(v, [])) for k, v in STATE_KEYS.items()}
        new = bulk3.merge(cur, res, replace=mode.startswith("Replace"))
        for k, v in new.items():
            st.session_state[STATE_KEYS[k]] = v
        _bump()
        st.success(f"Added {res.n_good} rows. Rejected rows were not added. See Scope 3 results.")
        st.rerun()


# ------------------------------------------------------------------ Improve and act
def panel_improve(s3: S3.S3Data, inv) -> None:
    st.subheader("Improve and act")
    if not inv.lines:
        import polish
        st.markdown(polish.empty_state_html("Nothing to improve yet", "Add Scope 3 lines first, or load the example on the Scope 3 results page."), unsafe_allow_html=True)
        return
    total = inv.summary["total_t"]
    st.markdown("#### 1. Which weak lines to improve first")
    st.caption("Priority = tonnes x how far the data-quality score is above 2. Big and weak comes first.")
    weak = actions3.weak_lines(inv.lines, total)
    if not weak:
        st.success("Every line is already at data quality 2 or better.")
    else:
        wdf = pd.DataFrame(weak)
        st.dataframe(wdf.assign(**{"t CO2e": wdf["t CO2e"].round(3), "Share %": wdf["Share %"].round(1), "Priority": wdf["Priority"].round(2)}).head(15),
                     hide_index=True, width="stretch")
        n = st.slider("If I improve the first N lines to quality 2", 0, min(len(weak), 15), min(3, len(weak)), key="s3_up_n")
        sc = actions3.uplift_scenario(inv.lines, n)
        a, b, c = st.columns(3)
        a.metric("Data quality now", f"{sc['now']:.2f}")
        b.metric("After improving", f"{sc['after']:.2f}", delta=f"{sc['after'] - sc['now']:.2f}", delta_color="inverse")
        c.metric("Lines upgraded", sc["upgraded"])
        st.caption("1 is best, 5 is weakest, weighted by emissions. This shows the effect on the score only; the tonnes will change once you replace the data.")

    st.markdown("#### 2. Hotspots: where the tonnes are")
    hot = actions3.hotspots(inv.lines, 10)
    hdf = pd.DataFrame(hot)
    st.dataframe(hdf.assign(**{"t CO2e": hdf["t CO2e"].round(3), "Share %": hdf["Share %"].round(1), "Running %": hdf["Running %"].round(1)}),
                 hide_index=True, width="stretch")
    st.caption(f"The top {len(hot)} lines make {hot[-1]['Running %']:.0f}% of Scope 3.")

    st.markdown("#### 3. What if I cut them?")
    st.caption("Type how much you think you can cut on each hotspot. The savings are your numbers times the line tonnes; the app does not suggest a percentage.")
    base = pd.DataFrame({"Rank": [r["Rank"] for r in hot], "Line": [r["Line"] for r in hot], "t CO2e": [round(r["t CO2e"], 3) for r in hot], "Cut by %": [0.0] * len(hot)})
    ed = st.data_editor(base, hide_index=True, width="stretch", key="s3_whatif_ed", disabled=["Rank", "Line", "t CO2e"],
                        column_config={"Cut by %": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, step=5.0)})
    wi = actions3.what_if(hot, {int(r.Rank): float(r["Cut by %"] or 0) for _, r in ed.iterrows()}, total)
    a, b, c = st.columns(3)
    a.metric("Scope 3 now (t)", f"{total:,.1f}")
    b.metric("Saved (t)", f"{wi['saved_t']:,.1f}")
    c.metric("After (t)", f"{wi['after_t']:,.1f}", delta=f"-{wi['saved_pct']:.1f}%", delta_color="inverse")

    st.markdown("#### 4. Ideas for your biggest categories")
    cats = sorted(((c, t) for c, t in inv.summary["by_category_t"].items() if t > 0), key=lambda x: -x[1])[:5]
    for c, t in cats:
        st.markdown(f"**{c}. {s3.categories[c]['name']}** ({t:,.1f} t): {actions3.CAT_IDEAS.get(c, '')}")
    st.caption("These are general ideas, not measured savings.")

    st.markdown("#### 5. Cheaper options in the same factor family")
    cc, cname = _country()
    rows = []
    for l in sorted(inv.lines, key=lambda x: -x.co2e_t)[:10]:
        for alt in actions3.alternatives(l, s3, cc, cname):
            rows.append({"Line": l.label or l.activity, "Now (t)": round(l.co2e_t, 3), **{k: (round(v, 3) if isinstance(v, float) else v) for k, v in alt.items()}})
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("Same source, same unit, same kind of item, lower factor. Check it is realistic for your case before you act on it.")
    else:
        st.caption("No lower factor in the same family was found for your top lines (spend-based and your own factors have no family).")


# ------------------------------------------------------------------ Supplier requests
def panel_suppliers(s3: S3.S3Data, inv, gwp_version: str, org: str = "", year: str = "") -> None:
    st.subheader("Supplier data requests")
    st.write("Spend-based numbers are rough. Ask your biggest suppliers for their own product footprint, then bring the replies back here. "
             "A reply needs a number and a source; nothing is estimated for the supplier.")
    cov = supplier3.supplier_coverage(inv.lines)
    a, b = st.columns(2)
    a.metric("Categories 1 and 2 on supplier data", f"{cov['share']:.0f}%", help="Share of the tonnes in Categories 1 and 2 that come from supplier-specific lines.")
    b.metric("Supplier-specific tonnes", f"{cov['supplier_t']:,.1f} of {cov['total_t']:,.1f}")

    st.markdown("#### 1. Who to ask")
    if "s3_sup_table" not in st.session_state:
        st.session_state["s3_sup_table"] = pd.DataFrame([{"Supplier": "", "Category": 1, "Product or service": "", "Our yearly quantity": None, "Unit": "", "Status": "Not sent"}])
    if st.button("Suggest from my biggest spend-based lines", icon=":material/auto_awesome:", key="s3_sup_suggest"):
        sug = supplier3.request_rows_from_lines(inv.lines)
        if sug:
            st.session_state["s3_sup_table"] = pd.DataFrame(sug)
            st.session_state["s3_sup_ed_n"] = st.session_state.get("s3_sup_ed_n", 0) + 1
        else:
            st.info("No spend-based Category 1 or 2 lines yet. Add purchases first, or type the suppliers below.")
    ed = st.data_editor(st.session_state["s3_sup_table"], num_rows="dynamic", hide_index=True, width="stretch",
                        key=f"s3_sup_ed_{st.session_state.get('s3_sup_ed_n', 0)}",
                        column_config={"Category": st.column_config.SelectboxColumn(options=[1, 2, 4, 5, 9, 12]),
                                       "Our yearly quantity": st.column_config.NumberColumn(min_value=0.0),
                                       "Status": st.column_config.SelectboxColumn(options=["Not sent", "Sent", "Replied", "Imported"])})
    st.session_state["s3_sup_table"] = ed
    sups = [r for r in ed.to_dict("records") if r.get("Supplier")]
    st.caption("Fill the yearly quantity and its unit (for example 50000 kg) so the supplier's per-unit footprint can be applied to your quantity.")

    st.markdown("#### 2. Send the request")
    c1, c2 = st.columns(2)
    c1.download_button("Download the request workbook", supplier3.make_request_workbook(sups, org, year), "supplier_footprint_request.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", icon=":material/download:", key="s3_sup_dl", disabled=not sups)
    with c2.expander("Email text to copy"):
        st.code(supplier3.request_email(org, sups[0]["Supplier"] if sups else "[supplier]", year), language=None)

    st.markdown("#### 3. Bring the replies back")
    up = st.file_uploader("Upload the completed workbook (.xlsx) or CSV", type=["xlsx", "xlsm", "csv"], key="s3_sup_up")
    if up is None:
        st.caption(f"Data quality for a reply is set by evidence. {supplier3.DQ_RULE} You can change it per line later.")
        return
    try:
        res = supplier3.parse_replies(up.getvalue(), up.name, gwp_version)
    except Exception as e:
        st.error(f"Could not read the file: {e}")
        return
    x, y = st.columns(2)
    x.metric("Replies ready", res["n_good"])
    y.metric("Replies rejected", res["n_bad"])
    st.dataframe(pd.DataFrame(res["report"]), hide_index=True, width="stretch")
    spend_labels = {str(r.get("label", "")).strip().lower(): r for r in st.session_state.get(STATE_KEYS["spend"], [])}
    overlap = [r["label"] for r in res["rows"] if r["label"].strip().lower() in spend_labels]
    drop = False
    if overlap:
        drop = st.checkbox(f"Remove the spend-based lines with the same name ({', '.join(overlap[:5])}) so they are not counted twice", value=True, key="s3_sup_drop")
    if st.button(f"Add {res['n_good']} supplier-specific lines", icon=":material/playlist_add:", key="s3_sup_add", disabled=res["n_good"] == 0):
        st.session_state[STATE_KEYS["user"]] = list(st.session_state.get(STATE_KEYS["user"], [])) + res["rows"]
        if drop:
            names = {n.strip().lower() for n in overlap}
            st.session_state[STATE_KEYS["spend"]] = [r for r in st.session_state.get(STATE_KEYS["spend"], []) if str(r.get("label", "")).strip().lower() not in names]
        _bump()
        st.success("Added. See Scope 3 results.")
        st.rerun()


# ------------------------------------------------------------------ Target tracker
def _greedy_boundary(by_cat: dict, pct: float = target3.SBTI_COVERAGE) -> list:
    tot = sum(by_cat.values())
    out, run = [], 0.0
    for c, t in sorted(by_cat.items(), key=lambda kv: -kv[1]):
        if t <= 0:
            continue
        out.append(c)
        run += t
        if tot and 100 * run / tot >= pct:
            break
    return sorted(out)


def _cats_text(txt) -> list:
    return sorted({int(x) for x in str(txt or "").replace(";", ",").split(",") if x.strip().isdigit() and 1 <= int(x) <= 15})


def panel_target(s3: S3.S3Data, inv, S: dict, year: int, base_year_text: str) -> None:
    import altair as alt
    st.subheader("Scope 3 target tracker")
    sm = inv.summary
    if not inv.lines:
        st.info("Add Scope 3 lines first. The tracker uses your totals.")
        return
    by = sm["by_category_t"]
    s1 = S.get("scope1_t", 0) or 0
    basis = st.radio("Scope 2 basis for the share test", ["Market-based", "Location-based"], horizontal=True, key="s3_tgt_basis")
    s2 = S.get("scope2_market_t" if basis.startswith("Market") else "scope2_location_t", 0) or 0

    st.markdown("#### 1. SBTi tests")
    calc_cats = [c for c, t in by.items() if t > 0]
    default_b = [c for c in st.session_state.get("s3_tgt_b", _greedy_boundary(by)) if c in calc_cats] or _greedy_boundary(by)
    bnd = st.multiselect("Categories inside my target", calc_cats, default=default_b, format_func=lambda c: f"{c}. {s3.categories[c]['name']}", key="s3_tgt_b")
    unc = [c for c, v in sm["coverage"].items() if str(v.get("status","")).startswith(("relevant","not screened"))]
    tests = target3.sbti_tests(s1, s2, sm["total_t"], by, bnd, unc)
    a, b, c = st.columns(3)
    a.metric("Scope 3 share of total", f"{tests['share_pct']:.0f}%" if tests["share_pct"] is not None else "n/a", help=f"Test: {target3.SBTI_SHARE_TEST:.0f}% or more means a Scope 3 target is needed.")
    b.metric("Scope 3 target needed?", "Yes" if tests["target_needed"] else "No")
    c.metric("Coverage of my categories", f"{tests['coverage_pct']:.0f}%" if tests["coverage_pct"] is not None else "n/a", help=f"Test: {target3.SBTI_COVERAGE:.0f}% or more.")
    for n in tests["notes"]:
        st.caption(n)
    st.caption("40% and 67% are from the SBTi near-term criteria (Corporate Net-Zero Standard V1, C4 and C6). V2 is in consultation and may change them. "
               "This is a self-check, not an SBTi validation.")

    st.markdown("#### 2. Your years")
    if "s3_years" not in st.session_state:
        st.session_state["s3_years"] = pd.DataFrame({"Year": pd.Series(dtype="int"), "Scope 3 (t)": pd.Series(dtype="float"), "Categories included": pd.Series(dtype="str")})
    if st.button(f"Save this year's numbers ({year})", icon=":material/save:", key="s3_tgt_save",
                 help="Adds or replaces the row for the year chosen in the sidebar, using the current Scope 3 totals."):
        df = st.session_state["s3_years"]
        df = df[df["Year"] != int(year)]
        new = pd.DataFrame([{"Year": int(year), "Scope 3 (t)": round(sm["total_t"], 3), "Categories included": ",".join(str(c) for c in calc_cats)}])
        st.session_state["s3_years"] = pd.concat([df, new], ignore_index=True).sort_values("Year").reset_index(drop=True)
        st.session_state["s3_yrs_n"] = st.session_state.get("s3_yrs_n", 0) + 1
    ed = st.data_editor(st.session_state["s3_years"], num_rows="dynamic", hide_index=True, width="stretch", key=f"s3_yrs_ed_{st.session_state.get('s3_yrs_n', 0)}",
                        column_config={"Year": st.column_config.NumberColumn(format="%d", step=1), "Scope 3 (t)": st.column_config.NumberColumn(min_value=0.0)})
    ed = ed.dropna(subset=["Year", "Scope 3 (t)"]) if len(ed) else ed
    st.session_state["s3_years"] = ed
    if ed.empty:
        st.caption("Type past years, or press Save to store the current year. Use the same method each year.")
        return
    years = sorted(int(y) for y in ed["Year"])
    by_ = int(base_year_text) if str(base_year_text).strip().isdigit() and int(base_year_text) in years else years[0]
    base_year = st.selectbox("Base year", years, index=years.index(by_), key="s3_tgt_base")
    brow = ed[ed["Year"] == base_year].iloc[0]
    base_t = float(brow["Scope 3 (t)"])
    base_cats = _cats_text(brow.get("Categories included"))

    st.markdown("#### 3. Compared with the base year")
    lfl = target3.like_for_like(by, base_cats) if base_cats else None
    a, b, c = st.columns(3)
    a.metric("Base year (t)", f"{base_t:,.1f}")
    a2 = (lfl["like_for_like_t"] if lfl else sm["total_t"])
    b.metric("This year, same categories (t)", f"{a2:,.1f}", delta=f"{100 * (a2 - base_t) / base_t:+.1f}%" if base_t else None, delta_color="inverse")
    c.metric("This year, all categories (t)", f"{sm['total_t']:,.1f}")
    thr = st.number_input("Recalculation threshold (%) set by your own policy", 0.0, 100.0, 5.0, 0.5, key="s3_tgt_thr",
                          help="The GHG Protocol asks you to set a significance threshold and apply it. 5% is only a starting value.")
    trig = st.checkbox("A method, factor set or boundary changed since the base year", key="s3_tgt_trig")
    if lfl:
        need, why = target3.recalc_flag(base_t, lfl["new_categories_t"], thr, trig)
        (st.warning if need else st.success)(("Recalculate the base year. " if need else "") + why)
        if lfl["new_cats"]:
            st.caption("Categories not in the base year: " + ", ".join(str(c) for c in lfl["new_cats"]) + ". Compare like with like until you recalculate.")
    else:
        st.caption("List the categories included in the base-year row (for example 1,4,6) to see a like-for-like comparison.")

    st.markdown("#### 4. Your target path")
    t1, t2 = st.columns(2)
    cut = t1.number_input("Cut by (%) from the base year", 0.0, 100.0, 0.0, 1.0, key="s3_tgt_cut", help="Your own target. The app does not suggest one.")
    ty = t2.number_input("Target year", int(base_year) + 1, 2100, max(int(base_year) + 5, 2030), key="s3_tgt_year")
    if cut > 0:
        yrs = list(range(int(base_year), int(ty) + 1))
        path = pd.DataFrame(target3.linear_path(int(base_year), base_t, int(ty), cut, yrs))
        act = ed.rename(columns={"Year": "year", "Scope 3 (t)": "actual_t"})[["year", "actual_t"]]
        base = alt.Chart(path).mark_line(strokeDash=[6, 4], color="#4d7c0f").encode(x=alt.X("year:O", title="Year"), y=alt.Y("path_t:Q", title="t CO2e"))
        pts = alt.Chart(act).mark_line(point=True, color="#0b4a2d").encode(x="year:O", y="actual_t:Q")
        st.altair_chart(base + pts, width="stretch")
        st.caption("Dashed: straight line to your target. Solid: your recorded years.")
        now = path[path["year"] == int(year)]
        if len(now):
            p = float(now.iloc[0]["path_t"])
            cur = a2
            st.metric(f"On the path for {year}? (same categories)", "On track" if cur <= p else "Behind", delta=f"{cur - p:+,.1f} t vs path", delta_color="inverse")


# ------------------------------------------------------------------ Country factor loader
def panel_countries(s3: S3.S3Data) -> None:
    st.subheader("Country factors")
    st.write("This is what the app already holds, by country and category. For another country, bring the official factor table: "
             "the app checks it and gives you rows in its own format. Nothing is guessed.")
    tbl = factorload3.loaded_table(s3.factors)
    if len(tbl):
        c1, c2 = st.columns(2)
        c1.metric("Regions with factors", tbl["Region"].nunique())
        c2.metric("Factors loaded", int(tbl["Factors"].sum()))
        st.dataframe(tbl, hide_index=True, width="stretch")
    st.markdown("#### Add a country")
    st.download_button("Download the template", factorload3.make_template(), "country_factor_template.csv", "text/csv", icon=":material/download:", key="s3_cf_tpl")
    up = st.file_uploader("Upload the filled file (.csv or .xlsx)", type=["csv", "xlsx", "xlsm"], key="s3_cf_up")
    if up is None:
        st.caption("Every row needs a name, unit, a number, and the source, table and web link it came from.")
        return
    try:
        res = factorload3.check_file(up.getvalue(), up.name)
    except Exception as e:
        st.error(f"Could not read the file: {e}")
        return
    a, b = st.columns(2)
    a.metric("Rows ready", res["n_good"])
    b.metric("Rows rejected", res["n_bad"])
    st.dataframe(pd.DataFrame(res["report"]), hide_index=True, width="stretch")
    if res["n_good"]:
        st.download_button(f"Download {res['n_good']} checked rows in the app's format", factorload3.to_csv(res["rows"]), "checked_country_factors.csv", "text/csv",
                           icon=":material/download:", key="s3_cf_dl")
        st.caption("Append these rows to data/scope3_factors.csv in the project and push. Then the country appears under 'Best for my country'. "
                   "Ask Claude to do it and it will also check the units.")


# ------------------------------------------------------------------ Product footprint
def _fopts(s3, cat, unit):
    return {f"{f['name']} [{f['factor_id']}]": f["factor_id"] for f in s3.factors.values() if str(f["category"]) == str(cat) and f["unit"] == unit and f["region"] in ("GB", "UK", "US")}


def _clean(df, req):
    return [r for r in df.to_dict("records") if any(r.get(k) not in (None, "") and r.get(k) == r.get(k) for k in req)]


def panel_product(s3: S3.S3Data, gwp_version: str) -> None:
    st.subheader("Product footprint")
    st.write("Work out kg CO2e for ONE unit of a product, then put the use and end-of-life stages into Categories 11 and 12. "
             "Numbers from default factors are labelled **average, not product-specific**. Replace them with supplier data where you can.")
    d = calc.load_data()
    regions = {v["region_name"]: k for k, v in d.grid.items()}
    n = st.number_input("How many units do these numbers cover?", min_value=0.0, value=0.0, step=1.0, key="pcf_n", help="For example: the batch or the year's production.")
    st.markdown("**1. Materials** (bill of materials)")
    st.caption("Either type kg CO2e per kg with its source, or give a NAICS code, the money spent and the year (USEEIO, free).")
    mat = st.data_editor(pd.DataFrame({"name": pd.Series(dtype=str), "mass_kg": pd.Series(dtype=float), "kg_co2e_per_kg": pd.Series(dtype=float), "source": pd.Series(dtype=str),
                                       "naics": pd.Series(dtype=str), "spend": pd.Series(dtype=float), "year": pd.Series(dtype=float)}),
                         num_rows="dynamic", hide_index=True, width="stretch", key="pcf_mat")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**2. Making the product**")
        kwh = st.number_input("Factory electricity (kWh for the units above)", min_value=0.0, value=0.0, key="pcf_kwh")
        reg = st.selectbox("Factory grid region", list(regions), index=None, placeholder="Choose", key="pcf_reg")
    with c2:
        st.markdown("**5. Use (Category 11)**")
        life = st.number_input("Lifetime electricity per unit (kWh)", min_value=0.0, value=0.0, key="pcf_life", help="Yearly use times years of life. You supply both.")
        ureg = st.selectbox("Grid region where it is used", list(regions), index=None, placeholder="Choose", key="pcf_ureg")
    st.markdown("**3. Inbound freight**")
    fo = _fopts(s3, 4, "tonne")
    fr = st.data_editor(pd.DataFrame({"factor": pd.Series(dtype=str), "tonnes": pd.Series(dtype=float), "km": pd.Series(dtype=float)}), num_rows="dynamic", hide_index=True,
                        width="stretch", key="pcf_fr", column_config={"factor": st.column_config.SelectboxColumn("Freight factor", options=list(fo), width="large")})
    st.markdown("**4. Packaging and waste**")
    wo = _fopts(s3, 5, "tonne")
    ws = st.data_editor(pd.DataFrame({"what": pd.Series(dtype=str), "factor": pd.Series(dtype=str), "tonnes": pd.Series(dtype=float)}), num_rows="dynamic", hide_index=True,
                        width="stretch", key="pcf_ws", column_config={"factor": st.column_config.SelectboxColumn("Waste factor", options=list(wo), width="large")})
    st.markdown("**6. End of life (Category 12)**")
    eo = _fopts(s3, 12, "tonne")
    ee = st.data_editor(pd.DataFrame({"factor": pd.Series(dtype=str), "kg_per_unit": pd.Series(dtype=float)}), num_rows="dynamic", hide_index=True,
                        width="stretch", key="pcf_eol", column_config={"factor": st.column_config.SelectboxColumn("End-of-life factor", options=list(eo), width="large")})
    if n <= 0:
        st.info("Enter how many units the numbers cover to see the result.")
        return
    inp = {"units_made": n, "materials": _clean(mat, ["name", "mass_kg", "naics"]),
           "making": [{"kwh": kwh, "region_id": regions[reg]}] if kwh > 0 and reg else [],
           "freight": [{"factor_id": fo[r["factor"]], "amount": r["tonnes"], "unit": "tonne", "amount2": r["km"], "unit2": "km"} for r in _clean(fr, ["factor"]) if r.get("factor") in fo],
           "waste": [{"factor_id": wo[r["factor"]], "amount": r["tonnes"], "unit": "tonne", "what": r.get("what")} for r in _clean(ws, ["factor"]) if r.get("factor") in wo],
           "use": [{"kwh_lifetime_per_unit": life, "region_id": regions[ureg]}] if life > 0 and ureg else [],
           "eol": [{"factor_id": eo[r["factor"]], "mass_kg_per_unit": r["kg_per_unit"]} for r in _clean(ee, ["factor"]) if r.get("factor") in eo]}
    res = pcf3.compute(inp, gwp_version)
    for sec, i, msg in res.errors:
        st.warning(f"{sec}, row {i}: {msg}")
    if not res.lines:
        st.info("Add at least one stage.")
        return
    st.metric("kg CO2e per unit", f"{res.per_unit_total:,.3f}")
    pu = res.per_unit()
    st.dataframe(pd.DataFrame([{"Stage": k, "kg CO2e per unit": round(v, 4)} for k, v in pu.items()]), hide_index=True, width="stretch")
    st.dataframe(pd.DataFrame([{"Stage": l.stage, "Item": l.what, "kg CO2e (all units)": round(l.kg_co2e, 3), "Basis": l.basis, "Source": l.source} for l in res.lines]),
                 hide_index=True, width="stretch")
    st.caption("Stages 1 to 4 are cradle-to-gate. A full product footprint (ISO 14067) needs more than this simple tool. Use it for hotspots and for Categories 11 and 12.")
    sold = st.number_input("Units sold this year", min_value=0.0, value=0.0, step=1.0, key="pcf_sold")
    if st.button("Add use and end of life to Scope 3 (Categories 11 and 12)", icon=":material/playlist_add:", key="pcf_add", disabled=sold <= 0):
        rows = pcf3.category_rows(res, sold, "Product footprint calculator in this app: per-unit stage footprint (default grid and waste factors, average not product-specific)")
        if rows:
            st.session_state[STATE_KEYS["user"]] = list(st.session_state.get(STATE_KEYS["user"], [])) + rows
            _bump()
            st.success(f"Added {len(rows)} line(s). See Scope 3 results.")
            st.rerun()
        else:
            st.info("There is no use or end-of-life stage to add.")
