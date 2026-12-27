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
    edited = st.data_editor(st.session_state["s3_screen_df"], hide_index=True, width="stretch", key="s3_screen_editor",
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
    method = default_method
    if default_method == "supplier-specific":
        method = "supplier-specific"
    st.caption(intro)
    if st.button("Add this line", icon=":material/add:", key=f"{key}_add", disabled=(amount <= 0 or not src.strip())):
        st.session_state[STATE_KEYS["user"]].append({"category": int(cat), "label": act, "activity": act, "amount": amount, "unit": unit,
                                                     "kg_co2e_per_unit": fac, "source_note": src.strip(), "method": method, "dq": None})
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
    st.session_state.pop("s3_screen_editor", None)


def _scope_table(S: dict, s3_t: float) -> pd.DataFrame:
    return pd.DataFrame([
        {"Scope": "Scope 1", "t CO2e": S["scope1_t"]},
        {"Scope": "Scope 2, location-based", "t CO2e": S["scope2_location_t"]},
        {"Scope": "Scope 2, market-based", "t CO2e": S["scope2_market_t"]},
        {"Scope": "Scope 3", "t CO2e": s3_t}])


def panel_results(s3: S3.S3Data, D: calc.Data, inv, S: dict, gwp_version: str, country: str, load_cb) -> None:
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
