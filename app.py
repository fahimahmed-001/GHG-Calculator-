"""Scope 1 and Scope 2 GHG calculator (Streamlit).

Run locally:   streamlit run app.py
All factors come from the CSV files in data/. See README.md and docs/USER_MANUAL.md.
"""
from __future__ import annotations

import copy
import math
from datetime import date

import pandas as pd
import streamlit as st

import calc
import export
import nav
import polish
import scope3 as S3mod
import ui_scope3
import scopeui
import features
import theme
import ui_extra

st.set_page_config(page_title="GHG Calculator: Scope 1 and 2", page_icon="🌍", layout="wide")
D = calc.load_data()

# ----------------------------------------------------------------- helpers
COVERAGE = calc.countries_with_data(D)
# Countries that can be picked: those with at least a grid factor or a fuel factor loaded.
AVAILABLE = [c for c in D.countries if D.countries[c]["region_group"] != "Default table"]  # every country is listed; the sidebar says what is not loaded
NONE_LOADED = "(none loaded for this country yet)"
FUEL_UNITS = ["gallon", "litre", "scf", "cubic metre", "mcf", "ccf", "short ton", "tonne", "kg", "mmBtu", "therm", "GJ", "kWh"]
STEAM_UNITS = ["mmBtu", "therm", "GJ", "kWh"]
MASS_UNITS = ["kg", "lb", "tonne"]

APPLIES_PLAIN = {
    "all": "Everything", "gwp": "Warming values (GWP)",
    "scope1_stationary": "Scope 1: fuel in equipment", "scope1_mobile": "Scope 1: vehicles",
    "scope1_fugitive": "Scope 1: refrigerant leaks", "scope2_location": "Scope 2: location-based",
    "scope2_market": "Scope 2: market-based", "scope2_steam": "Scope 2: steam and heat",
    "scope3": "Scope 3: value chain",
}
GASOLINE_KG_PER_GAL = D.fuels["MOB_GAS"]["co2_kg_per_unit"]  # US EPA value, from data/fuel_factors.csv, used only for the "gallons of gasoline" comparison


def clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return v


def rows_from(df: pd.DataFrame, mapping: dict, name_col: str, id_key: str, rename: dict) -> list[dict]:
    out = []
    for rec in df.to_dict("records"):
        row = {id_key: mapping.get(rec.get(name_col))}
        for src, dst in rename.items():
            row[dst] = clean(rec.get(src))
        out.append(row)
    return out


def frame(cols: dict, rows: list) -> pd.DataFrame:
    """Editor table with explicit column types, so empty tables still accept text and numbers."""
    data = {c: pd.Series([r[i] for r in rows], dtype=t) for i, (c, t) in enumerate(cols.items())}
    return pd.DataFrame(data)


def fmt_t(x: float) -> str:
    return f"{x:,.2f}" if abs(x) >= 1 else f"{x:,.4f}"


def plain_applies(text: str) -> str:
    return "; ".join(APPLIES_PLAIN.get(p.strip(), p.strip()) for p in text.split(";"))


def scope_label(basis: str) -> str:
    return {"scope1": "Scope 1", "scope2_location": "Scope 2 location-based",
            "scope2_market": "Scope 2 market-based",
            "ods_separate": "Reported separately (ozone-depleting)"}.get(basis, basis)


def gasoline_gallons(co2e_kg: float) -> float:
    return co2e_kg / GASOLINE_KG_PER_GAL


def math_table(line: calc.Line, version: str) -> pd.DataFrame:
    """Gas-by-gas working for one result line."""
    rows = []
    if line.co2_kg:
        rows.append(("CO2", line.co2_kg, 1.0))
    if line.ch4_kg:
        rows.append(("CH4 (methane)", line.ch4_kg, calc.gwp_value(D, "CH4", version)))
    if line.n2o_kg:
        rows.append(("N2O (nitrous oxide)", line.n2o_kg, calc.gwp_value(D, "N2O", version)))
    if line.fgas_co2e_kg:
        rows.append(("Refrigerant gas (already in CO2e)", line.fgas_co2e_kg, 1.0))
    if line.other_co2e_kg:
        rows.append(("CO2e (source gives no gas split)", line.other_co2e_kg, 1.0))
    df = pd.DataFrame(rows, columns=["Gas", "Amount (kg)", "Warming value (GWP)"])
    df["CO2e (kg)"] = df["Amount (kg)"] * df["Warming value (GWP)"]
    return df


def show_math(line: calc.Line, version: str) -> None:
    st.markdown(f"**Step 1. Your activity:** {line.amount:,.2f} {line.unit} of *{line.activity}*")
    st.markdown(f"**Step 2. The factor used:** {line.factor_note}")
    st.caption(f"Source: {line.source}")
    df = math_table(line, version)
    if len(df):
        st.markdown(f"**Step 3. Turn each gas into CO2e** (warming values: {version}, 100-year)")
        st.dataframe(df.round(4), hide_index=True, width="stretch")
    st.markdown(f"**Step 4. Add up:** {line.co2e_kg:,.2f} kg CO2e = **{line.co2e_t:,.4f} tonnes CO2e**")
    if line.biogenic_co2_kg:
        st.caption(f"Plus {line.biogenic_co2_kg:,.2f} kg of biogenic CO2, reported separately and not added to the total.")
    for w in line.warnings:
        st.warning(w)


GLOSSARY = {
    "Greenhouse gas": "A gas that traps heat in the air. The main ones here are carbon dioxide (CO2), methane (CH4) and nitrous oxide (N2O).",
    "CO2e (carbon dioxide equivalent)": "One common unit for all gases. A gas that warms the planet more than CO2 counts for more. 1 kg of CO2 is 1 kg CO2e.",
    "GWP (global warming potential)": "How much warming 1 kg of a gas causes compared with 1 kg of CO2, over 100 years. This is the 'warming value' in the calculator.",
    "AR5 and AR6": "Two editions of the climate science report that publish GWP values. AR6 is newer and is the default here.",
    "Scope 1": "Emissions from things your organisation burns or leaks itself: boilers, company vehicles, refrigerant leaks.",
    "Scope 2": "Emissions from the electricity, steam or heat you buy. The smoke comes out of someone else's power plant, but it is your demand.",
    "Scope 3": "All other emissions in your supply chain and from your products. Not in this calculator.",
    "Activity data": "The amounts you measured: litres on a fuel receipt, kWh on an electricity bill, kg of refrigerant added to a machine.",
    "Emission factor": "How much gas comes out per unit of activity, for example kg of CO2 per gallon of diesel.",
    "Location-based": "Scope 2 using the average emissions of the electricity grid where you use power.",
    "Market-based": "Scope 2 using what you bought: green certificates, a supplier's own rate, or the leftover grid mix.",
    "Grid region (eGRID)": "A US area with its own mix of power plants. EPA publishes one emission rate for each region.",
    "Certificate (REC)": "A document proving that 1 MWh of renewable power was generated. If you own it, that electricity counts as zero in market-based Scope 2.",
    "Residual mix": "The grid mix left over after everyone's certificates are taken out. Used for electricity that has no certificate.",
    "PFC (perfluorocarbon)": "A man-made gas with a very high warming value, used in some cooling and industrial processes. Counted in Scope 1 when it leaks.",
    "Ozone-depleting substance (ODS)": "Older refrigerants such as CFCs and HCFCs (for example R-22) that harm the ozone layer. They are controlled by the Montreal Protocol, so this tool shows them on their own line and does not add them to Scope 1.",
    "Biogenic CO2": "CO2 from burning plant-based fuels such as wood or biodiesel. It is reported on its own line and not added to the totals.",
    "Refrigerant leak (fugitive)": "Cooling gas that escapes from air conditioners or chillers. These gases warm the air thousands of times more than CO2.",
    "Consolidation approach": "The rule for which operations you count: ones you control (operational or financial) or your ownership share (equity).",
    "Base year": "The year you compare against later, to see if emissions went up or down.",
    "Tonne (t)": "A metric tonne: 1,000 kg. A 'short ton' is the US ton: about 907 kg.",
    "mmBtu": "One million British thermal units, a way to measure fuel energy. Natural gas bills often use it.",
    "kWh and MWh": "Units of electricity. 1 MWh = 1,000 kWh. A typical electricity bill is in kWh.",
    "Assurance (verification)": "A check by an independent person that your numbers are right. This tool does not do that.",
}

QUIZ = [
    ("A gas boiler in your school burns natural gas on site. Which scope is that?",
     ["Scope 1", "Scope 2", "Scope 3"], "Scope 1",
     "You burn the fuel yourself, so it is Scope 1."),
    ("Your building buys electricity from the grid. Which scope is that?",
     ["Scope 1", "Scope 2", "Scope 3"], "Scope 2",
     "Purchased electricity is Scope 2."),
    ("Why do we use CO2e?",
     ["It adds different gases together in one unit", "It measures how hot a building is", "It is the price of a carbon credit"],
     "It adds different gases together in one unit",
     "CO2e converts each gas into the amount of CO2 that would warm the planet the same."),
    ("Which of these is NOT calculated by this tool?",
     ["Fuel burned in a boiler", "Refrigerant leaks", "Emissions from products you buy from suppliers"],
     "Emissions from products you buy from suppliers",
     "Supplier emissions are Scope 3, which is not in this version."),
]

# ----------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Report settings")
    total_slot = st.empty()
    org = st.text_input("Organisation", placeholder="Type your name")
    _y = date.today().year - 1
    _ypick = st.pills("Reporting year", [str(_y - 2), str(_y - 1), str(_y), "Other"],
                      default=str(_y), key="year_pill")
    if _ypick == "Other":
        year = st.number_input("Year", 2000, 2100, _y, key="year_other")
    else:
        year = int(_ypick or _y)
    base_year = st.text_input("Base year (optional)", help="The year you compare future years against.", key="base_year_txt")
    boundary = st.pills("Consolidation approach", ["Operational control", "Financial control", "Equity share"], default="Operational control",
                        key="boundary_pill",
                        help="Sets which operations you count. Pick one and use it every year (GHG Protocol Corporate Standard, Ch. 3). If unsure, 'Operational control' is the most common.") or "Operational control"
    country = st.selectbox("Country", AVAILABLE, index=AVAILABLE.index("US"), key="country_sel",
                           format_func=lambda c: D.countries[c]["country_name"],
                           help="Sets which fuel, grid and vehicle factors you can pick. All countries are listed; some use generic IPCC defaults.")
    gwp_version = st.segmented_control("GWP values (100-year)", ["AR6", "AR5"], default="AR6", key="gwp_seg",
                                       help="GWP = how much warming a gas causes compared with CO2. GHG Protocol recommends the latest values (AR6). Some US programs still use AR5.") or "AR6"
    examples = st.toggle("Start with example data", value=True, key="ex_toggle", help="Switch off to clear the example rows. The example numbers are made up.")
    night = st.toggle("Night banner", value=False, key="night_banner", help="Switch the top banner to a night sky.")
    tips_on = st.toggle("Show beginner tips", value=True, help="Blue help boxes that explain each step in plain words.")


def factors_note(*kinds: str, extra: str = "") -> None:
    """Show, next to where data is entered, which published sources supply the factors for the chosen country."""
    rows = [r for r in calc.country_sources(D, country) if r["kind"].startswith(kinds)]
    parts = [f"[{r['source']}]({r['url']})" if r["url"] else r["source"] for r in rows]
    if extra:
        parts.append(extra)
    if parts:
        st.caption(f"Factors for {D.countries[country]['country_name']}: " + "; ".join(parts))


def _opts(m: dict) -> dict:
    return m if m else {NONE_LOADED: None}


# Country-filtered lookups (rebuilt on every run, after the country is chosen above)
# EU member states share one EU fuel table (EU ETS Regulation 2018/2066, Annex VI)
FUEL_COUNTRY = "EU" if D.countries[country]["region_group"] == "EU" else country
# A country with no national fuel table uses the generic IPCC 2006 Tier 1 defaults (country code "IPCC")
FUEL_TABLE = FUEL_COUNTRY if COVERAGE.get(FUEL_COUNTRY, {}).get("fuels") else "IPCC"
USES_IPCC = FUEL_TABLE == "IPCC"
STAT = {f["fuel_name"]: k for k, f in D.fuels.items() if f["combustion_type"] == "stationary" and f["country"] == FUEL_TABLE}
MOB = {f["fuel_name"]: k for k, f in D.fuels.items() if f["combustion_type"] == "mobile" and f["country"] == FUEL_TABLE}
REFR = {g["gas_name"]: k for k, g in D.gwp.items() if g["kind"] in ("refrigerant", "blend", "ods")}
VEH = {name: vid for vid, name in D.vehicle_types.items() if D.vehicle_country.get(vid) == country}
VEH_LATEST = max((y for (v, y) in D.vehicles if D.vehicle_country.get(v) == country), default=None)
REGION = {r["region_name"]: k for k, r in D.grid.items() if r["country"] == country}
_PC = FUEL_COUNTRY
HEAT = {f["name"]: fid for (fid, c), f in D.purchased.items() if c == _PC}
HAS_STEAM = bool(HEAT)
HAS_RESIDUAL = any(D.residual.get(r["country"], {}).get("status") == "PUBLISHED" for r in D.grid.values() if r["country"] == country)
CNAME = D.countries[country]["country_name"]
IS_US = country == "US"
if USES_IPCC:
    st.sidebar.info(f"No national fuel table for {D.countries[country]['country_name']}. Fuels use the generic IPCC 2006 Tier 1 defaults (per GJ or per tonne, not per litre).")
for _label, _m in (("fuels in equipment", STAT), ("vehicle fuels", MOB), ("grid regions", REGION)):
    if not _m:
        st.sidebar.warning(f"No {_label} are loaded for {CNAME} yet. Pick another country, or leave that table empty.")


def tip(text: str) -> None:
    if tips_on:
        st.info(text, icon="💡")


def _load_example() -> None:
    st.session_state["ex_toggle"] = True


def empty_state(title: str, text: str, key: str) -> None:
    st.markdown(polish.empty_state_html(title, text), unsafe_allow_html=True)
    st.button("Load example data", icon=":material/science:", key=key, on_click=_load_example)


CREATOR_NAME = "Fahim Ahmed"
CREATOR_BIO = "EHS and sustainability professional with about 9 years in ESG work; MSc Sustainability Studies student at Texas State University."
LINKEDIN_URL = "https://www.linkedin.com/in/fahimahmed01/"
st.markdown(theme.CSS, unsafe_allow_html=True)
st.markdown(scopeui.CSS, unsafe_allow_html=True)
st.markdown(polish.hero_variant(theme.HERO, bool(st.session_state.get("night_banner", False))), unsafe_allow_html=True)

_P = nav.render()
tab_start, tab_quick, tab_in1, tab_in2 = _P["start"], _P["quick"], _P["in1"], _P["in2"]
tab_res, tab_whatif = _P["res"], _P["whatif"]
tab_plan, tab_track, tab_sites, tab_cmp, tab_rep = _P["plan"], _P["track"], _P["sites"], _P["cmp"], _P["rep"]
tab_std, tab_data, tab_learn, tab_about = _P["std"], _P["data"], _P["learn"], _P["about"]

# ----------------------------------------------------------------- Scope 3
ui_scope3.init_state()


def _load_s3_example() -> None:
    ui_scope3.load_example()

_S3D = S3mod.load_s3()
S3INV = ui_scope3.inventory(gwp_version)
st.session_state["s3_inv_result"] = S3INV
with _P["s3_scr"]:
    ui_scope3.panel_screen(_S3D)
with _P["s3_trv"]:
    ui_scope3.panel_physical(_S3D, {6: "Business travel", 7: "Employee commuting"}, "s3_trv", "Travel and commuting (Categories 6 and 7)",
                             "Flights, hotel nights, trains, taxis, cars and commuting. Pick a factor, enter distance or nights, and add the line.",
                             "Distance-based method: distance times a published factor. UK DESNZ flight factors marked 'With RF' include the aviation radiative-forcing uplift; US EPA factors count tank-to-wheel combustion only.",
                             S3INV, gwp_version)
with _P["s3_frt"]:
    ui_scope3.panel_physical(_S3D, {4: "Upstream transport and distribution", 9: "Downstream transport and distribution"}, "s3_frt",
                             "Freight (Categories 4 and 9)",
                             "Goods moved by trucks, vans, trains, ships and planes. Enter the weight moved and the distance.",
                             "Category 4 is transport you pay for or that brings you goods; Category 9 is transport of sold products when you do not pay for it.",
                             S3INV, gwp_version)
with _P["s3_wst"]:
    ui_scope3.panel_physical(_S3D, {5: "Waste generated in operations", 12: "End-of-life of sold products"}, "s3_wst",
                             "Waste (Category 5, and Category 12 end-of-life)",
                             "Waste by material and by how it is treated: recycled, landfilled, combusted, composted or digested.",
                             "US EPA factors are CO2e with AR4 GWPs and leave out avoided emissions. UK DESNZ factors are published as CO2e too.",
                             S3INV, gwp_version)
with _P["s3_eng"]:
    ui_scope3.panel_energy(_S3D, D, S3INV, gwp_version)
with _P["s3_buy"]:
    ui_scope3.panel_purchases(_S3D, S3INV, gwp_version)
with _P["s3_oth"]:
    ui_scope3.panel_other(_S3D, D, S3INV, gwp_version)
with _P["s3_imp"]:
    ui_scope3.panel_import(_S3D, gwp_version)
with _P["s3_sup"]:
    ui_scope3.panel_suppliers(_S3D, S3INV, gwp_version, org, str(year))
with _P["s3_tgt"]:
    _tgt_slot = st.container()
with _P["s3_cf"]:
    ui_scope3.panel_countries(_S3D)
with _P["s3_pcf"]:
    ui_scope3.panel_product(_S3D, gwp_version)
with _P["s3_act"]:
    ui_scope3.panel_improve(_S3D, S3INV)

k = f"{int(examples)}"

# ----------------------------------------------------------------- Quick calc
with tab_quick:
    st.caption("One number, instant answer.")
    factors_note("Scope 1", "Scope 2", extra="GWPs: GHG Protocol GWP table (Aug 2024)")
    st.subheader("Quick calc: try one number")
    tip("Pick what you used, type the amount, and the answer updates straight away. Nothing here is saved to your report.")
    kind = st.radio("What did you use?", ["Fuel in equipment", "Vehicle fuel", "Vehicle miles (CH4 and N2O)", "Refrigerant leak", "Electricity"], horizontal=True)
    _need = {"Fuel in equipment": STAT, "Vehicle fuel": MOB, "Vehicle miles (CH4 and N2O)": VEH, "Electricity": REGION}
    if kind in _need and not _need[kind]:
        st.info(f"No factors for this are loaded for {CNAME} yet. Pick another country in the sidebar, or another option above.")
        kind = None
    qa, qb, qc = st.columns(3)
    q_in: dict = {}
    if kind == "Fuel in equipment":
        name = qa.selectbox("Fuel", list(STAT), key="q_stat")
        amt = qb.number_input("Amount", min_value=0.0, value=1000.0, step=100.0, key="q_stat_a")
        native = D.fuels[STAT[name]]["unit"]
        unit = qc.selectbox("Unit", FUEL_UNITS, index=FUEL_UNITS.index(native) if native in FUEL_UNITS else 0,
                            key=f"q_stat_u_{STAT[name]}")
        q_in = {"stationary": [{"fuel_id": STAT[name], "amount": amt, "unit": unit, "label": "Quick calc"}]}
    elif kind == "Vehicle fuel":
        name = qa.selectbox("Fuel", list(MOB), key="q_mob")
        amt = qb.number_input("Amount", min_value=0.0, value=100.0, step=10.0, key="q_mob_a")
        native = D.fuels[MOB[name]]["unit"]
        unit = qc.selectbox("Unit", FUEL_UNITS[:6], index=FUEL_UNITS[:6].index(native) if native in FUEL_UNITS[:6] else 0,
                            key=f"q_mob_u_{MOB[name]}")
        q_in = {"mobile": [{"fuel_id": MOB[name], "amount": amt, "unit": unit, "label": "Quick calc"}]}
    elif kind == "Vehicle miles (CH4 and N2O)":
        name = qa.selectbox("Vehicle type", list(VEH), key="q_veh")
        yr = qb.number_input("Model year", min_value=min(y for (v, y) in D.vehicles if v == VEH[name]), max_value=VEH_LATEST, value=min(2020, VEH_LATEST), step=1, key="q_veh_y")
        amt = qc.number_input("Miles driven", min_value=0.0, value=10000.0, step=1000.0, key="q_veh_a")
        q_in = {"vehicles": [{"vehicle_id": VEH[name], "model_year": yr, "miles": amt, "label": "Quick calc"}]}
    elif kind == "Refrigerant leak":
        name = qa.selectbox("Gas", list(REFR), key="q_ref")
        amt = qb.number_input("Amount leaked", min_value=0.0, value=1.0, step=0.5, key="q_ref_a")
        unit = qc.selectbox("Unit", MASS_UNITS, key="q_ref_u")
        q_in = {"refrigerants": [{"gas_id": REFR[name], "amount": amt, "unit": unit, "label": "Quick calc"}]}
    elif kind == "Electricity":
        name = qa.selectbox("Grid region", list(REGION), key="q_ele")
        amt = qb.number_input("Electricity (kWh)", min_value=0.0, value=10000.0, step=1000.0, key="q_ele_a")
        q_in = {"electricity": [{"region_id": REGION[name], "kwh": amt, "label": "Quick calc"}]}
    else:
        amt = None
    q_inv = calc.calculate_inventory(q_in, gwp_version)
    for section, row, msg in q_inv.errors:
        st.error(msg)
    qlines = [l for l in q_inv.lines if l.basis != "scope2_market"]
    if qlines and amt > 0:
        total_kg = sum(l.co2e_kg for l in qlines)
        m1, m2 = st.columns(2)
        m1.metric("Result (kg CO2e)", f"{total_kg:,.1f}")
        m2.metric("Result (tonnes CO2e)", fmt_t(total_kg / 1000))
        if IS_US:
            st.caption(f"That is about the CO2 from burning {gasoline_gallons(total_kg):,.1f} gallons of gasoline "
                       f"({GASOLINE_KG_PER_GAL} kg CO2 per gallon, EPA Hub 2025).")
        with st.expander("Show me the math", expanded=True):
            show_math(qlines[0], gwp_version)
    elif amt == 0:
        st.caption("Type an amount above zero to see a result.")

# ----------------------------------------------------------------- Scope 1 inputs
with tab_in1:
    st.caption("Boilers, vehicles and refrigerants.")
    factors_note("Scope 1", extra="refrigerant and gas GWPs: GHG Protocol GWP table (Aug 2024), IPCC AR5/AR6")
    st.subheader("Fuel burned in equipment (boilers, generators, furnaces)")
    tip("Find the amount on your fuel or gas bill. Use the unit written on the bill. Add a row with the + at the bottom of the table. "
        "Click a cell to change it. Select a row and press Delete to remove it.")
    st.caption("Enter each fuel on its own row. Natural gas and fuel oils also accept mmBtu, therm or GJ.")
    df_stat = frame({"Label": "object", "Fuel": "object", "Amount": "float64", "Unit": "object"},
                    [["EXAMPLE boiler", "Natural gas", 50000.0, "scf"]] if examples and IS_US else [])
    stat = st.data_editor(df_stat, num_rows="dynamic", key=f"stat{k}", width="stretch", column_config={
        "Label": st.column_config.TextColumn(width="medium", help="Any name that helps you recognise the row."),
        "Fuel": st.column_config.SelectboxColumn(options=list(_opts(STAT)), required=True, width="large"),
        "Amount": st.column_config.NumberColumn(min_value=0.0, format="%.4f", width="medium"),
        "Unit": st.column_config.SelectboxColumn(options=FUEL_UNITS, required=True, width="small")})

    st.subheader("Fuel burned in company vehicles and aircraft")
    st.caption("This table gives CO2, which comes from the fuel burned. CH4 and N2O come from the miles driven: use the vehicle miles table below.")
    df_mob = frame({"Label": "object", "Fuel": "object", "Amount": "float64", "Unit": "object"},
                   [["EXAMPLE fleet", "Diesel fuel (vehicles)", 2000.0, "gallon"]] if examples and IS_US else [])
    mob = st.data_editor(df_mob, num_rows="dynamic", key=f"mob{k}", width="stretch", column_config={
        "Label": st.column_config.TextColumn(width="medium"),
        "Fuel": st.column_config.SelectboxColumn(options=list(_opts(MOB)), required=True, width="large"),
        "Amount": st.column_config.NumberColumn(min_value=0.0, format="%.4f", width="medium"),
        "Unit": st.column_config.SelectboxColumn(options=FUEL_UNITS[:6], required=True, width="small")})

    st.subheader("Vehicle miles: CH4 and N2O")
    tip("Road vehicles also release small amounts of methane (CH4) and nitrous oxide (N2O). EPA publishes these per mile, by vehicle type and model year. "
        "Enter the miles driven. Do not enter the fuel here again: CO2 already comes from the fuel table above.")
    if VEH:
        st.caption(f"Table values are for gasoline vehicles, model years 2015 to {VEH_LATEST} (EPA Hub 2025, Table 3). "
                   "For diesel, older or other vehicles, type your own CH4 and N2O factors (g per mile) in the last two columns.")
    else:
        st.caption(f"No vehicle CH4 and N2O table is loaded for {CNAME} yet. Type your own factors (g per mile) in the last two columns.")
    use_latest = st.checkbox(f"Use the latest table year for newer vehicles", value=True,
                             help="The EPA table stops at the latest year it lists. Untick to get an error for newer model years instead.")
    df_veh = frame({"Label": "object", "Vehicle type": "object", "Model year": "float64", "Miles": "float64",
                    "Own CH4 (g/mile)": "float64", "Own N2O (g/mile)": "float64"}, [])
    veh = st.data_editor(df_veh, num_rows="dynamic", key=f"veh{k}", width="stretch", column_config={
        "Label": st.column_config.TextColumn(width="medium"),
        "Vehicle type": st.column_config.SelectboxColumn(options=list(_opts(VEH)), required=True, width="large"),
        "Model year": st.column_config.NumberColumn(min_value=1950, max_value=2100, step=1, format="%d", width="small"),
        "Miles": st.column_config.NumberColumn(min_value=0.0, format="%.1f", width="medium"),
        "Own CH4 (g/mile)": st.column_config.NumberColumn(min_value=0.0, format="%.4f", width="small",
                                                          help="Optional. Fill both own columns to override the table."),
        "Own N2O (g/mile)": st.column_config.NumberColumn(min_value=0.0, format="%.4f", width="small")})

    st.subheader("Refrigerant, SF6 and PFC leaks")
    tip("Refrigerant is the cooling gas in air conditioners and chillers. Enter how much was added back to the machine during the year "
        "(the technician's service report shows this). That amount is assumed to be what leaked out.")
    st.caption("Mass balance method. PFCs are in the list. Ozone-depleting gases (CFCs and HCFCs such as R-22) can be entered too: "
               "they are shown on their own line and are not added to Scope 1.")
    df_ref = frame({"Label": "object", "Gas": "object", "Amount": "float64", "Unit": "object"},
                   [["EXAMPLE chiller top-up", "R-410A (blend: 50% HFC-32 / 50% HFC-125)", 3.0, "kg"]] if examples and IS_US else [])
    ref = st.data_editor(df_ref, num_rows="dynamic", key=f"ref{k}", width="stretch", column_config={
        "Label": st.column_config.TextColumn(width="medium"),
        "Gas": st.column_config.SelectboxColumn(options=list(REFR), required=True, width="large"),
        "Amount": st.column_config.NumberColumn(min_value=0.0, format="%.4f", width="medium"),
        "Unit": st.column_config.SelectboxColumn(options=MASS_UNITS, required=True, width="small")})

# ----------------------------------------------------------------- Scope 2 inputs
with tab_in2:
    st.caption("Power, steam and heat you buy.")
    factors_note("Scope 2")
    st.subheader("Purchased electricity")
    tip("Use the kWh on your electricity bill and pick the grid region where the building is. The first three columns are enough. "
        "The last four columns are optional and only change the market-based number.")
    st.caption("Location-based uses the average grid factor for the region. For market-based, fill the optional columns: "
               "kWh covered by qualifying certificates or contracts (counted as zero), kWh with a supplier-specific rate, and a residual mix rate for the rest.")
    df_el = frame({"Label": "object", "Grid region": "object", "kWh": "float64",
                   "Certificate kWh (counted as 0)": "float64", "Supplier-specific kWh": "float64",
                   "Supplier rate (kg CO2e/MWh)": "float64", "Residual mix rate (kg CO2e/MWh)": "float64",
                   "Use residual mix for the rest": "bool"},
                  [["EXAMPLE head office", "eGRID ERCT - ERCOT All", 1_200_000.0, None, None, None, None, False]] if examples and IS_US else [])
    ele = st.data_editor(df_el, num_rows="dynamic", key=f"ele{k}", width="stretch", column_config={
        "Label": st.column_config.TextColumn(width="medium"),
        "Grid region": st.column_config.SelectboxColumn(options=list(_opts(REGION)), required=True, width="large"),
        "kWh": st.column_config.NumberColumn(min_value=0.0, format="%.2f", width="medium"),
        "Certificate kWh (counted as 0)": st.column_config.NumberColumn(min_value=0.0, format="%.2f", width="medium"),
        "Supplier-specific kWh": st.column_config.NumberColumn(min_value=0.0, format="%.2f", width="medium"),
        "Supplier rate (kg CO2e/MWh)": st.column_config.NumberColumn(min_value=0.0, width="medium"),
        "Residual mix rate (kg CO2e/MWh)": st.column_config.NumberColumn(min_value=0.0, width="medium"),
        "Use residual mix for the rest": st.column_config.CheckboxColumn(width="medium")})
    if HAS_RESIDUAL:
        st.caption("Tick the last box to fill the rest of your kWh with the published residual mix for this country "
                   "(AIB 2025 in Europe, which counts direct CO2 only and can be lower than CO2e; the national NGA value in Australia). "
                   "A rate you type in the residual mix column wins over the published value.")

    st.subheader("Purchased steam or heat from a network")
    if HAS_STEAM and IS_US:
        st.caption("Uses the EPA default for steam and heat (natural gas boiler at 80% efficiency). Use your supplier's factor if you have one.")
    elif HAS_STEAM:
        st.caption("Pick the type of heat plant behind your network. These are generic European defaults (EN 15316-4-5, CO2 only). "
                   "Your heat supplier's own factor is better if you have one.")
    else:
        st.caption(f"No default steam or heat factor is loaded for {CNAME} yet, so rows here will show an error.")
    df_st = frame({"Label": "object", "Heat source": "object", "Amount": "float64", "Unit": "object"}, [])
    stm = st.data_editor(df_st, num_rows="dynamic", key=f"stm{k}", width="stretch", column_config={
        "Label": st.column_config.TextColumn(width="medium"),
        "Heat source": st.column_config.SelectboxColumn(options=list(_opts(HEAT)), required=False, width="large"),
        "Amount": st.column_config.NumberColumn(min_value=0.0, format="%.4f", width="medium"),
        "Unit": st.column_config.SelectboxColumn(options=STEAM_UNITS, required=True, width="small")})

# ----------------------------------------------------------------- calculate
inputs = {
    "country": country,
    "stationary": rows_from(stat, STAT, "Fuel", "fuel_id", {"Label": "label", "Amount": "amount", "Unit": "unit"}),
    "mobile": rows_from(mob, MOB, "Fuel", "fuel_id", {"Label": "label", "Amount": "amount", "Unit": "unit"}),
    "refrigerants": rows_from(ref, REFR, "Gas", "gas_id", {"Label": "label", "Amount": "amount", "Unit": "unit"}),
    "vehicles": [dict(r, use_latest=use_latest) for r in rows_from(veh, VEH, "Vehicle type", "vehicle_id", {
        "Label": "label", "Model year": "model_year", "Miles": "miles",
        "Own CH4 (g/mile)": "ch4_g_per_mile", "Own N2O (g/mile)": "n2o_g_per_mile"})],
    "electricity": rows_from(ele, REGION, "Grid region", "region_id", {
        "Label": "label", "kWh": "kwh", "Certificate kWh (counted as 0)": "re_kwh",
        "Supplier-specific kWh": "supplier_kwh", "Supplier rate (kg CO2e/MWh)": "supplier_rate",
        "Residual mix rate (kg CO2e/MWh)": "residual_rate", "Use residual mix for the rest": "use_residual_mix"}),
    "steam": [{"label": clean(r.get("Label")), "amount": clean(r.get("Amount")), "unit": clean(r.get("Unit")),
               "factor_id": HEAT.get(r.get("Heat source")) if r.get("Heat source") else None}
              for r in stm.to_dict("records")],
}
inv = calc.calculate_inventory(inputs, gwp_version)
S = inv.summary
with _P["s3_res"]:
    ui_scope3.panel_results(_S3D, D, S3INV, S, gwp_version, country, _load_s3_example, inv.lines)
with _tgt_slot:
    ui_scope3.panel_target(_S3D, S3INV, S, int(year), base_year)
total_slot.markdown(scopeui.sidebar_html(S, S3INV.summary["total_t"]), unsafe_allow_html=True)
_step = st.session_state.get("nav_step", 0)
if _step in (1, 2, 3):
    _fwn = [_S3D.frameworks[i]["name"] for i in ui_scope3.selected_frameworks() if i in _S3D.frameworks]
    _rows = S3mod.framework_checklist(ui_scope3.selected_frameworks(), S3INV, ui_scope3.screening_from_state(), base_year, S["scope1_t"] + S["scope2_location_t"], _S3D)
    _chk = [r for r in _rows if r["Status"] in ("Done", "To do")]
    with _P["_head"]:
        scopeui.header(_step, S, inv, S3INV, _S3D.categories, S3mod.check_screening(ui_scope3.screening_from_state()), gwp_version, _fwn,
                       (sum(1 for r in _chk if r["Status"] == "Done"), len(_chk)))
with _P["res_s1"]:
    scopeui.results_scope(1, S, inv, S3INV)
with _P["res_s2"]:
    scopeui.results_scope(2, S, inv, S3INV)

# ----------------------------------------------------------------- start here
with tab_start:
    n1 = sum(1 for l in inv.lines if l.basis == "scope1")
    n2 = sum(1 for l in inv.lines if l.basis == "scope2_location")
    st.markdown("""<div class="flow"><div class="fh">How every number is made</div><div class="fr">
<div class="fb"><b>Activity</b><span>litres of fuel, kWh of power</span></div><div class="fo">&times;</div>
<div class="fb"><b>Emission factor</b><span>kg of each gas per unit</span></div><div class="fo">=</div>
<div class="fb"><b>Mass of each gas</b><span>CO2, CH4, N2O</span></div><div class="fo">&times;</div>
<div class="fb"><b>GWP</b><span>warming power vs CO2</span></div><div class="fo">=</div>
<div class="fb fin"><b>CO2e</b><span>one total, in tonnes</span></div></div>
<div class="ff">CO2e = (CO2 &times; GWP of CO2) + (CH4 &times; GWP of CH4) + (N2O &times; GWP of N2O)</div></div>""", unsafe_allow_html=True)
    st.markdown("## What would you like to do?")
    st.caption("Pick one big button. You can change your mind any time.")

    def _use_example():
        st.session_state["ex_flag"] = True

    b1, b2, b3 = st.columns(3)
    b1.button("Try the example", icon=":material/play_circle:", use_container_width=True, key="go_ex",
              help="Tick the box 'Start with example data' in the sidebar, then open step 3.")
    b2.button("Use my own numbers", icon=":material/edit:", use_container_width=True, key="go_own",
              help="Untick 'Start with example data' in the sidebar, then open step 2.")
    b3.button("Learn the basics", icon=":material/school:", use_container_width=True, key="go_learn",
              help="Open step 4, then the Learn tab.")
    if st.session_state.get("go_ex"):
        st.info("Tick **Start with example data** in the left sidebar, then click **3. See results** at the top.")
    if st.session_state.get("go_own"):
        st.info("Untick **Start with example data** in the sidebar, then click **2. Add your numbers** at the top.")
    if st.session_state.get("go_learn"):
        st.info("Click **4. Do more** at the top, then the **Learn** tab for words and a short quiz.")

    st.markdown("### Your progress")
    done = sum([bool(n1), bool(n2), bool(inv.lines)])
    st.progress(done / 3, text=f"{done} of 3 steps done")
    st.markdown(f"{'✅' if n1 else '⬜'} Add fuel or leaks ({n1})   {'✅' if n2 else '⬜'} Add electricity or heat ({n2})   {'✅' if inv.lines else '⬜'} See results")

    st.markdown("### Your footprint so far")
    tot = max(S["scope1_t"] + S["scope2_market_t"], 0.0)
    m1, m2, m3 = st.columns(3)
    m1.metric("Scope 1 (what you burn)", f"{fmt_t(S['scope1_t'])} t")
    m2.metric("Scope 2 (what you buy)", f"{fmt_t(S['scope2_location_t'])} t")
    cars = tot / float(features.reference_value("EQ_VEHICLE_T_PER_YEAR")["value"]) if tot else 0
    m3.metric("Like cars driven for a year", f"{cars:,.0f}")
    if not inv.lines:
        empty_state("Nothing here yet", "Add your first fuel or bill, or load the example to see how it works.", "es_start")
    else:
        st.success("Nice. Open **3. See results** for the full answer.")
    st.caption("Car comparison uses a US average from the EPA. It is just to help you picture the size.")

    st.markdown("### Your badges")
    _tr = st.session_state.get("target_result") or {}
    _bd = polish.badges(inv, _tr.get("status") in ("on_track", "off_track"), len(st.session_state.get("sites_df", [])) > 0)
    st.markdown(polish.badges_html(_bd), unsafe_allow_html=True)

    st.markdown("### The 3 big ideas")
    c1, c2, c3 = st.columns(3)
    c1.markdown("**Scope 1**\n\nWhat you burn or leak: boilers, generators, company cars, refrigerant.")
    c2.markdown("**Scope 2**\n\nWhat you buy: electricity, steam and heat.")
    c3.markdown("**Scope 3**\n\nEverything else. Not in this tool yet.")

    st.markdown("### About the developer")
    import base64, pathlib
    _img = base64.b64encode((pathlib.Path(__file__).parent / "assets" / "developer.jpg").read_bytes()).decode()
    _li = (f'<a class="li" href="{LINKEDIN_URL}" target="_blank">Connect on LinkedIn</a>' if LINKEDIN_URL else "")
    st.markdown(f'''<div class="devcard"><img src="data:image/jpeg;base64,{_img}" alt="Fahim Ahmed"/>
<div><div class="k">DEVELOPED BY</div><div class="n">{CREATOR_NAME}</div>
<div class="r">&#127891; MSc student in Sustainability Studies, Texas State University</div>
<div class="r">&#128187; BSc in Computer Science and Engineering</div>
<div class="r">&#128188; 9+ years in EHS, sustainability, supply chain and lean operations across multinational organizations</div>
{_li}</div></div>''', unsafe_allow_html=True)
    st.caption("Code on GitHub: github.com/fahimahmed-001/GHG-Calculator-")

with tab_learn:
    st.subheader("Learn")
    st.markdown("#### Glossary")
    q = st.text_input("Search a word", placeholder="for example: scope, GWP, REC", key="gloss_q")
    shown = {t: d for t, d in GLOSSARY.items() if q.lower() in (t + " " + d).lower()}
    if not shown:
        st.caption("No match. Try another word.")
    for term, desc in shown.items():
        with st.expander(term):
            st.write(desc)

    st.markdown("#### Test yourself")
    answers = []
    for i, (qq, opts, right, why) in enumerate(QUIZ):
        answers.append(st.radio(f"{i + 1}. {qq}", opts, index=None, key=f"quiz{i}"))
    if st.button("Check my answers"):
        if any(a is None for a in answers):
            st.warning("Answer all four questions first.")
        else:
            score = sum(a == q_[2] for a, q_ in zip(answers, QUIZ))
            (st.success if score == len(QUIZ) else st.info)(f"You got {score} out of {len(QUIZ)}.")
            for i, (a, q_) in enumerate(zip(answers, QUIZ)):
                st.markdown(f"{'✅' if a == q_[2] else '❌'} **{i + 1}.** {q_[3]}")
    st.caption("A full step-by-step guide is in docs/USER_MANUAL.md in the project.")

# ----------------------------------------------------------------- results
with tab_res:
    scopeui.all_scopes(S, inv, S3INV)
    c1, c2, c3 = st.columns(3)
    c1.metric("Scope 1 (t CO2e)", fmt_t(S["scope1_t"]), help="Fuel you burn and gases that leak.")
    c2.metric("Scope 2 location-based (t CO2e)", fmt_t(S["scope2_location_t"]), help="Electricity and heat bought, using the average grid.")
    c3.metric("Scope 2 market-based (t CO2e)", fmt_t(S["scope2_market_t"]), help="Same energy, but using your certificates and supplier rates.")
    if S["biogenic_co2_t"] > 0:
        st.info(f"Biogenic CO2 reported separately, not in the totals: {fmt_t(S['biogenic_co2_t'])} t.")
    if S["ods_separate_t"] > 0:
        st.info(f"Ozone-depleting substances, reported separately and not in the totals: {fmt_t(S['ods_separate_t'])} t CO2e.")
    st.caption(f"GWP values: {inv.gwp_version} (100-year). Scope 2 is shown both ways, as the GHG Protocol Scope 2 Guidance requires.")

    for section, row, msg in inv.errors:
        st.error(f"{section}, row {row}: {msg}")
    if not inv.lines:
        empty_state("No results yet", "Add amounts in step 2, or load the example data to see how results look.", "es_res")
    else:
        sid = {t: ", ".join(s["map_id"] for s in calc.standards_for(D, [t])) for t in {l.line_type for l in inv.lines}}
        all_bases = ["Scope 1", "Scope 2 location-based", "Scope 2 market-based"]
        if any(l.basis == "ods_separate" for l in inv.lines):
            all_bases.append(scope_label("ods_separate"))
        pick = st.multiselect("Show these scopes", all_bases, default=all_bases)
        shown_lines = [l for l in inv.lines if scope_label(l.basis) in pick]
        table = pd.DataFrame([{
            "Scope": scope_label(l.basis), "Activity": l.activity, "Label": l.label,
            "CO2e (t)": round(l.co2e_t, 4), "Amount": l.amount, "Unit": l.unit,
            "Factor used": l.factor_note, "Source": l.source,
            "Standards (see Standards tab)": sid[l.line_type], "Notes": " | ".join(l.warnings),
        } for l in shown_lines])
        st.markdown(polish.results_table_html([{
            "scope": scope_label(l.basis), "activity": l.activity, "label": l.label, "amount": l.amount, "unit": l.unit,
            "co2e_t": l.co2e_t, "factor": l.factor_note, "source": l.source} for l in shown_lines]), unsafe_allow_html=True)
        with st.expander("Full detail table (sortable, with standards and notes)"):
            st.dataframe(table, width="stretch", hide_index=True, column_config={
                "CO2e (t)": st.column_config.NumberColumn(format="%.4f", width="small"),
                "Amount": st.column_config.NumberColumn(format="%.2f", width="small"),
                "Factor used": st.column_config.TextColumn(width="large"),
                "Source": st.column_config.TextColumn(width="large")})

        left, right = st.columns(2)
        with left:
            group = st.radio("Group the chart by", ["Category", "Activity", "Scope"], horizontal=True)
            if group == "Category":
                data = S["by_category_t"]
            elif group == "Activity":
                data = {}
                for l in inv.lines:
                    if l.basis != "scope2_market":
                        data[l.activity] = data.get(l.activity, 0.0) + l.co2e_t
            else:
                data = {"Scope 1": S["scope1_t"], "Scope 2 location-based": S["scope2_location_t"],
                        "Scope 2 market-based": S["scope2_market_t"]}
            st.caption("Tonnes CO2e. Category and Activity charts use Scope 1 and Scope 2 location-based.")
            st.bar_chart(pd.Series(data, name="t CO2e"), horizontal=True, color="#1f9d55")
        with right:
            st.markdown("**By gas (kg)**")
            g1, g2 = S["scope1_gases_kg"], S["scope2_location_gases_kg"]
            st.dataframe(pd.DataFrame({"Scope 1": pd.Series(g1), "Scope 2 location-based": pd.Series(g2)}).fillna(0).round(3),
                         width="stretch")
            total_kg = (S["scope1_t"] + S["scope2_location_t"]) * 1000
            st.caption(f"Scope 1 + Scope 2 location-based is about the CO2 from burning {gasoline_gallons(total_kg):,.0f} gallons of gasoline "
                       f"({GASOLINE_KG_PER_GAL} kg CO2 per gallon, EPA Hub 2025).")

        st.subheader("Show the math")
        tip("Pick any line to see exactly how its number was made: amount, factor, each gas, and the total.")
        names = [f"{i + 1}. {scope_label(l.basis)}: {l.activity}" + (f" ({l.label})" if l.label else "") for i, l in enumerate(inv.lines)]
        choice = st.selectbox("Choose a result line", names)
        show_math(inv.lines[names.index(choice)], inv.gwp_version)

        meta = {"org": org, "year": int(year), "base_year": base_year, "boundary": boundary}
        xlsx = export.export_inventory_xlsx(inv, meta, inputs, scope3=S3INV)
        st.download_button("Download Excel record (inputs, factors, results, standards)", xlsx,
                           file_name=f"GHG_inventory_{int(year)}.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        st.subheader("Share your result")
        st.caption("A picture you can post. It shows Scope 1 plus Scope 2 location-based, and says it is an estimate, not assured.")
        _cn = st.text_input("Name on the card", key="card_name", placeholder=org or "Your name or organisation")
        _ref = float(features.reference_value("EQ_VEHICLE_T_PER_YEAR")["value"])
        _sc_tot = S["scope1_t"] + S["scope2_location_t"]
        _png = polish.story_card_png(_cn or org, int(year), CNAME, gwp_version, S["scope1_t"], S["scope2_location_t"],
                                     _sc_tot / _ref if _ref else 0.0)
        st.image(_png, width=520)
        st.download_button("Download card (PNG)", _png, file_name=f"footprint_card_{int(year)}.png", mime="image/png", key="dl_card")

        st.subheader("Disclosure check")
        st.caption("What this tool gives you for the common Scope 1 and 2 disclosures, and what you still need to add. This is a prompt, not a compliance opinion.")
        have_s2_both = S["scope2_location_t"] > 0 or S["scope2_market_t"] > 0
        checks = [
            ("Gross Scope 1 in tonnes CO2e (GRI 305-1, IFRS S2 29(a), ESRS E1-6)", "Done" if S["scope1_t"] > 0 else "No Scope 1 entered"),
            ("Scope 2 location-based and market-based (GRI 305-2, Scope 2 Guidance)", "Done" if have_s2_both else "No Scope 2 entered"),
            ("GWP source and version stated (GHG Protocol GWP table)", f"Done: {inv.gwp_version}"),
            ("Biogenic CO2 shown separately (GHG Protocol)", "Done"),
            ("Consolidation approach stated", f"Done: {boundary}"),
            ("Base year stated", "Done" if base_year.strip() else "Add a base year in the sidebar"),
            ("Emission factors and sources listed", "Done (Excel export, Sources sheet)"),
            ("Gases included: CO2, CH4, N2O, HFCs, PFCs, SF6, NF3", "Done. Vehicle CH4 and N2O need miles driven. Ozone-depleting gases are shown separately"),
            ("Assurance or verification", "Not part of this tool (see ISO 14064-3 and ISAE 3410)"),
        ]
        st.dataframe(pd.DataFrame(checks, columns=["Item", "Status"]), width="stretch", hide_index=True)

# ----------------------------------------------------------------- what-if
with tab_whatif:
    st.subheader("What-if: how much could you cut?")
    tip("Drag the sliders to test ideas. Nothing here changes your inputs or your report. Press Reset to go back to zero.")
    WI = {"wi_stat": "Use less fuel in equipment (%)", "wi_mob": "Use less vehicle fuel and drive fewer miles (%)",
          "wi_ref": "Leak less refrigerant (%)", "wi_ele": "Use less electricity (%)",
          "wi_ren": "Share of electricity covered by green certificates (%)"}

    def _reset():
        for key in WI:
            st.session_state[key] = 0

    if not inv.lines:
        st.warning("Enter some data first (or tick 'Start with example data') and come back.")
    else:
        sl1, sl2 = st.columns(2)
        cut_stat = sl1.slider(WI["wi_stat"], 0, 100, 0, key="wi_stat")
        cut_mob = sl1.slider(WI["wi_mob"], 0, 100, 0, key="wi_mob")
        cut_ref = sl1.slider(WI["wi_ref"], 0, 100, 0, key="wi_ref")
        cut_ele = sl2.slider(WI["wi_ele"], 0, 100, 0, key="wi_ele")
        ren = sl2.slider(WI["wi_ren"], 0, 100, 0, key="wi_ren",
                         help="Only changes the market-based number. Certificates count as zero in market-based Scope 2.")
        sl2.button("Reset sliders", on_click=_reset)

        w = copy.deepcopy(inputs)
        for sec, pct in (("stationary", cut_stat), ("mobile", cut_mob), ("refrigerants", cut_ref)):
            for r in w[sec]:
                if r.get("amount") is not None:
                    r["amount"] = r["amount"] * (1 - pct / 100)
        for r in w["vehicles"]:
            if r.get("miles") is not None:
                r["miles"] = r["miles"] * (1 - cut_mob / 100)
        for r in w["electricity"]:
            if r.get("kwh") is not None:
                r["kwh"] = r["kwh"] * (1 - cut_ele / 100)
                old = (r.get("re_kwh") or 0.0) * (1 - cut_ele / 100)
                r["re_kwh"] = min(r["kwh"], max(old, r["kwh"] * ren / 100)) or None
        w_inv = calc.calculate_inventory(w, gwp_version)
        W = w_inv.summary
        m1, m2, m3 = st.columns(3)
        m1.metric("Scope 1 (t CO2e)", fmt_t(W["scope1_t"]), delta=f"{W['scope1_t'] - S['scope1_t']:,.2f}", delta_color="inverse")
        m2.metric("Scope 2 location-based (t)", fmt_t(W["scope2_location_t"]),
                  delta=f"{W['scope2_location_t'] - S['scope2_location_t']:,.2f}", delta_color="inverse")
        m3.metric("Scope 2 market-based (t)", fmt_t(W["scope2_market_t"]),
                  delta=f"{W['scope2_market_t'] - S['scope2_market_t']:,.2f}", delta_color="inverse")
        cmp_df = pd.DataFrame({
            "Today": [S["scope1_t"], S["scope2_location_t"], S["scope2_market_t"]],
            "What-if": [W["scope1_t"], W["scope2_location_t"], W["scope2_market_t"]],
        }, index=["Scope 1", "Scope 2 location", "Scope 2 market"])
        st.bar_chart(cmp_df, horizontal=True, stack=False, color=["#0b4f6c", "#6fd08c"])
        base = S["scope1_t"] + S["scope2_location_t"]
        new = W["scope1_t"] + W["scope2_location_t"]
        saved = base - new
        if base > 0:
            st.success(f"Scope 1 + Scope 2 location-based: {fmt_t(base)} t becomes {fmt_t(new)} t. "
                       f"That is {fmt_t(saved)} t less ({saved / base:.1%}).")
        st.caption("This is a simple test: it scales your amounts up or down. It does not cost the changes or predict real results.")

# ----------------------------------------------------------------- standards
with tab_std:
    st.subheader("Standards connected to this calculator")
    tip("A standard is a rulebook for how to measure and report emissions. Each row below says which part of this calculator it covers.")
    st.caption("Standards rows checked against current sources on 27 Dec 2026. Rules keep changing, so open the source before you file.")
    st.caption("Each result line shows the IDs that apply to it. The Verification column says what has been confirmed from the source and what you should check yourself.")
    used = {l.line_type for l in inv.lines}
    only_used = st.checkbox("Show only standards that apply to my results", value=bool(used))
    rows = calc.standards_for(D, used) if (only_used and used) else D.standards
    sdf = pd.DataFrame(rows)
    sdf["applies_to"] = sdf["applies_to"].map(plain_applies)
    sdf = sdf[["map_id", "standard", "applies_to", "plain_language", "reference", "verification"]]
    st.dataframe(sdf.rename(columns={
        "map_id": "ID", "applies_to": "Applies to", "standard": "Standard", "reference": "Reference",
        "plain_language": "In plain language", "verification": "Verification"}),
        width="stretch", hide_index=True)
    st.caption("Deadlines, thresholds and status of laws change often. Use your Regulation Register for current rules.")
    st.markdown(f"**Data used for {CNAME}**")
    st.caption("Method for every country: GHG Protocol Corporate Standard and Scope 2 Guidance (location-based and market-based), with your chosen AR5 or AR6 warming values. This list says which published source supplies each factor. It does not say what a national law requires.")
    _cs = calc.country_sources(D, country)
    if _cs:
        st.dataframe(pd.DataFrame(_cs).rename(columns={"kind": "For", "source": "Source", "table": "Table", "url": "URL", "note": "Note"}),
                     width="stretch", hide_index=True, column_config={"URL": st.column_config.LinkColumn()})
    else:
        st.info(f"No factors are loaded for {CNAME}. Pick another country or enter your own factors outside the app.")

# ----------------------------------------------------------------- data and sources
with tab_data:
    st.subheader("Where every number comes from")
    st.markdown("All factors are in the `data/` folder as CSV files. Each row has a source, table and URL. To update a factor, edit the CSV and run the tests.")
    srcs = pd.DataFrame(sorted({(f["source"], f["source_table"], f["source_url"]) for f in D.fuels.values()}
                               | {(r["source"], r["source_table"], r["source_url"]) for r in D.grid.values()}
                               | {(p["source"], p["source_table"], p["source_url"]) for p in D.purchased.values()}
                               | {(g["source"].split(". ")[0], "GWP table", g["source_url"]) for g in D.gwp.values()}),
                        columns=["Source", "Table", "URL"])
    st.dataframe(srcs, width="stretch", hide_index=True,
                 column_config={"URL": st.column_config.LinkColumn()})
    st.markdown("**Unit conversions**")
    st.dataframe(pd.read_csv(calc.DATA_DIR / "unit_conversions.csv"), width="stretch", hide_index=True)
    st.markdown("**GWP values**")
    st.dataframe(pd.read_csv(calc.DATA_DIR / "gwp_values.csv")[["gas_id", "gas_name", "gwp_ar5", "gwp_ar6", "status", "source"]],
                 width="stretch", hide_index=True)

# ----------------------------------------------------------------- about
with tab_about:
    st.subheader("What this tool does not do")
    st.info("Every result shows the factor, its source and the standards it supports. Results are not assured or verified.")
    st.markdown("""
- **No Scope 3.** Scope 1 and Scope 2 only.
- **Vehicle CH4 and N2O** need the miles driven. Table factors cover gasoline vehicles, model years 2015 to 2022. Diesel and alternative-fuel vehicles need your own factors (EPA Hub Table 4).
- **Ozone-depleting refrigerants** (CFCs, HCFCs such as R-22) are shown on their own line and are not added to Scope 1.
- **PFCs from industrial processes** (for example aluminium smelting or chip making) are not included. Only PFC leaks entered as a mass are.
- **Process emissions and waste-water emissions** are not included.
- **Canada:** grid electricity and fuels (natural gas by province, propane, fuel oils, diesel, gasoline). Vehicle CH4 and N2O and a steam default are not loaded yet.
- **EU (all 27 states):** grid electricity (EEA 2023), stationary fuels and road fuels in litres (CO2 from EU ETS Annex VI; CH4 and N2O from IPCC 2006 defaults), AIB residual mix 2025 for market-based Scope 2 (direct CO2 only; none for Austria and the Netherlands), and generic district heat defaults by plant type (EN 15316-4-5). Per-kilometre EU vehicle factors are not loaded.
- **Australia:** NGA Factors 2026: state and national grid factors, the national residual mix (0.79), and 19 fuel rows (natural gas, CNG, diesel, petrol, LPG, kerosene, heating and fuel oil, four coals, vehicle diesel, petrol and LPG, heavy-duty diesel by Euro class). CO2 is separate; CH4 and N2O are DCCEEW's own CO2-e and ignore the AR5/AR6 switch.
- **Singapore:** grid electricity only (EMA 2024, CO2 only). No Singapore fuel table is loaded yet.
- **All other countries (about 170, incl. India, Pakistan, Bangladesh, Brazil, Chile, Saudi Arabia, UAE):** grid electricity only, from Ember (latest year, CC BY 4.0). Ember uses IPCC lifecycle factors, so these numbers include upstream and construction emissions and are higher than a stack-only factor for clean grids. They are not national Scope 2 factors. Fuels use the generic IPCC 2006 Tier 1 defaults (per GJ or per tonne). Heat is not loaded.
- **United Kingdom:** DESNZ 2026 factors: 100 fuel rows (litres, tonnes, cubic metres or kWh), UK grid electricity, UK heat and steam, plus the AIB residual mix. CH4 and N2O are the published CO2e values, so they ignore the AR5/AR6 switch. Scope 3 and UK vehicle-distance factors are not loaded.
- **Not assured.** The numbers are only as good as your activity data. Keep bills and meter records.
- **Natural gas:** the factors assume US standard cubic feet. Converting from cubic metres uses a pure volume conversion and does not adjust for gas reference temperature.
- **What-if and equivalents** are simple illustrations, not forecasts.
    """)
    st.caption("Factors checked against the published sources on 27 December 2026. EPA Hub 2025 is the latest version EPA lists. eGRID2023 is the latest data year on the EPA summary page.")


# ----------------------------------------------------------------- extra features (see ui_extra.py)
_meta = {"org": org, "year": int(year), "base_year": base_year, "boundary": boundary}
with tab_in1:
    ui_extra.refrigerant_helper(D, gwp_version, REFR)
with tab_plan:
    ui_extra.tab_plan(D, inputs, inv, gwp_version, REGION)
with tab_track:
    ui_extra.tab_track(inv, base_year, year)
with tab_sites:
    ui_extra.tab_sites(D, gwp_version, country)
with tab_cmp:
    ui_extra.tab_compare(D, gwp_version, country)
with tab_rep:
    ui_extra.tab_report(D, inputs, inv, gwp_version, _meta, country, CNAME)
