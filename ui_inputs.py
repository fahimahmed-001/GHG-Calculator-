"""Scope 1 and 2 data entry: pick a source tile, fill a short form, see the live result, keep lines as cards.
Lines live in st.session_state["ln_<src>"] as dicts keyed by the old table column names, so the engine code is unchanged."""
from __future__ import annotations

import html

import streamlit as st

COLS = {
    "stat": {"Label": "object", "Fuel": "object", "Amount": "float64", "Unit": "object"},
    "mob": {"Label": "object", "Fuel": "object", "Amount": "float64", "Unit": "object"},
    "veh": {"Label": "object", "Vehicle type": "object", "Model year": "float64", "Miles": "float64", "Own CH4 (g/mile)": "float64", "Own N2O (g/mile)": "float64"},
    "ref": {"Label": "object", "Gas": "object", "Amount": "float64", "Unit": "object"},
    "ele": {"Label": "object", "Grid region": "object", "kWh": "float64", "Certificate kWh (counted as 0)": "float64", "Supplier-specific kWh": "float64",
            "Supplier rate (kg CO2e/MWh)": "float64", "Residual mix rate (kg CO2e/MWh)": "float64", "Use residual mix for the rest": "bool"},
    "stm": {"Label": "object", "Heat source": "object", "Amount": "float64", "Unit": "object"},
}
SCOPE1 = [("stat", "local_fire_department", "Fuel burned", "Boilers, generators, furnaces"), ("mob", "local_shipping", "Vehicle fuel", "Company vehicles and aircraft"),
          ("veh", "route", "Vehicle miles", "CH4 and N2O from miles driven"), ("ref", "ac_unit", "Refrigerants", "Leaks of cooling gases, SF6, PFCs")]
SCOPE2 = [("ele", "bolt", "Electricity", "From the grid"), ("stm", "factory", "Steam and heat", "From a network")]

CSS = """<style>
[class*="st-key-srctiles"] button{min-height:78px;border-radius:14px;border:2px solid #cfe3d6 !important;background:#fff !important;color:#0b4a2d !important;font-weight:600;white-space:normal}
[class*="st-key-srctiles"] button *{color:#0b4a2d !important;font-size:1.02rem !important;white-space:normal !important}
[class*="st-key-srctiles"] button:hover{border-color:#1f9d55 !important;background:#f3faf5 !important}
.in-sel{background:#e6f6ec !important;border:2px solid #1f9d55 !important}
.in-form{background:#f3faf5;border:1px solid #d3e8da;border-radius:16px;padding:6px 14px 10px;margin:8px 0}
.in-h{font-weight:700;color:#0b4a2d;font-size:1.1rem;margin:8px 0 2px}
.in-res{background:#0b4a2d;color:#fff;border-radius:12px;padding:10px 14px;margin:6px 0;font-size:.95rem}
.in-res b{font-size:1.2rem}.in-res small{display:block;color:#cfe9d9;margin-top:2px}
.in-card{background:#fff;border:1px solid #d3e8da;border-radius:12px;padding:8px 12px;color:#0b4a2d;font-size:.92rem}
.in-card .t{float:right;font-weight:700;margin-left:10px}.in-card .s{color:#44574c;font-size:.82rem}
.in-card.err{border-color:#d97706;background:#fffbeb}
</style>"""


def seed(examples: bool, is_us: bool) -> dict:
    s = {k: [] for k in COLS}
    if examples and is_us:
        s["stat"] = [{"Label": "EXAMPLE boiler", "Fuel": "Natural gas", "Amount": 50000.0, "Unit": "scf"}]
        s["mob"] = [{"Label": "EXAMPLE fleet", "Fuel": "Diesel fuel (vehicles)", "Amount": 2000.0, "Unit": "gallon"}]
        s["ref"] = [{"Label": "EXAMPLE chiller top-up", "Gas": "R-410A (blend: 50% HFC-32 / 50% HFC-125)", "Amount": 3.0, "Unit": "kg"}]
        s["ele"] = [{"Label": "EXAMPLE head office", "Grid region": "eGRID ERCT - ERCOT All", "kWh": 1_200_000.0, "Use residual mix for the rest": False}]
    return s


def sync(k: str, examples: bool, is_us: bool) -> None:
    """Example rows follow the example toggle and the country (they are US data). Rows the user added are kept."""
    key = f"{k}-{int(is_us)}"
    if st.session_state.get("_ln_k") != key:
        if st.session_state.get("_ln_k", "").split("-")[0] != k:       # toggle flipped: start clean, like the old tables
            for sec in COLS:
                st.session_state[f"ln_{sec}"] = []
        st.session_state["_ln_k"] = key
        for sec, rows_ in seed(examples, is_us).items():
            keep = [r for r in st.session_state.get(f"ln_{sec}", []) if not str(r.get("Label") or "").startswith("EXAMPLE")]
            st.session_state[f"ln_{sec}"] = rows_ + keep
    for sec in COLS:
        st.session_state.setdefault(f"ln_{sec}", [])


def rows(sec: str) -> list:
    return st.session_state.get(f"ln_{sec}", [])


AMT_KEY = {"stat": "f_stat_amt", "mob": "f_mob_amt", "ref": "f_ref_amt", "stm": "f_stm_amt", "veh": "f_veh_miles", "ele": "f_ele_kwh"}


def build_row(ctx: dict, sec: str) -> tuple:
    """Read the form widgets from session state (so a click always sees what is on screen)."""
    g = st.session_state.get
    lab = g(f"f_{sec}_label") or None
    amt = g(AMT_KEY[sec]) or 0.0
    if sec in ("stat", "mob"):
        fuels = ctx["STAT"] if sec == "stat" else ctx["MOB"]
        name = g(f"f_{sec}_fuel")
        return {"Label": lab, "Fuel": name, "Amount": amt, "Unit": g(f"f_{sec}_unit_{fuels.get(name)}")}, amt
    if sec == "ref":
        return {"Label": lab, "Gas": g("f_ref_gas"), "Amount": amt, "Unit": g("f_ref_unit")}, amt
    if sec == "veh":
        return {"Label": lab, "Vehicle type": g("f_veh_type"), "Model year": float(g("f_veh_year") or 2020), "Miles": amt,
                "Own CH4 (g/mile)": g("f_veh_ch4") or None, "Own N2O (g/mile)": g("f_veh_n2o") or None}, amt
    if sec == "ele":
        return {"Label": lab, "Grid region": g("f_ele_region"), "kWh": amt, "Certificate kWh (counted as 0)": g("f_ele_cert") or None,
                "Supplier-specific kWh": g("f_ele_sup") or None, "Supplier rate (kg CO2e/MWh)": g("f_ele_srate") or None,
                "Residual mix rate (kg CO2e/MWh)": g("f_ele_rrate") or None, "Use residual mix for the rest": bool(g("f_ele_res"))}, amt
    return {"Label": lab, "Heat source": g("f_stm_src") if ctx["HEAT"] else None, "Amount": amt, "Unit": g("f_stm_unit")}, amt


def _add_cb(ctx: dict, sec: str) -> None:
    row, amt = build_row(ctx, sec)
    if not amt:
        st.session_state["_in_msg"] = "Type an amount above zero first."
        return
    st.session_state["_in_msg"] = ""
    st.session_state[f"ln_{sec}"] = rows(sec) + [row]
    st.session_state[AMT_KEY[sec]] = 0.0
    st.session_state[f"f_{sec}_label"] = ""


def _del(sec: str, i: int) -> None:
    r = rows(sec)
    st.session_state[f"ln_{sec}"] = r[:i] + r[i + 1:]


def _pick(step: int, src: str) -> None:
    st.session_state[f"in_src_{step}"] = src


def _tiles(step: int, items: list) -> str:
    sel = st.session_state.get(f"in_src_{step}", items[0][0])
    css = (f".st-key-src{step}_{sel} button{{background:#0b4a2d !important;border:2px solid #0b4a2d !important}}"
           f".st-key-src{step}_{sel} button *{{color:#fff !important;font-weight:700 !important}}")
    st.markdown(CSS + f"<style>{css}</style>", unsafe_allow_html=True)
    with st.container(key=f"srctiles{step}"):
        cols = st.columns(len(items))
        for c, (sid, icon, label, _) in zip(cols, items):
            n = len(rows(sid))
            c.button(label + (f" ({n})" if n else ""), icon=f":material/{icon}:", key=f"src{step}_{sid}", on_click=_pick, args=(step, sid), use_container_width=True)
    return sel


def _result(ctx: dict, sec: str, row: dict, amt) -> None:
    if not amt:
        st.caption("Type an amount above zero to see the result.")
        return
    t, note, errs = ctx["preview"](sec, row)
    if errs:
        for e in errs:
            st.warning(e)
        return
    st.markdown(f'<div class="in-res">Result for this entry: <b>{t:,.4f} t CO2e</b><small>{html.escape(note)}</small></div>', unsafe_allow_html=True)


def _summary(sec: str, r: dict) -> str:
    def n(v, d=2):
        try:
            return f"{float(v):,.{d}f}".rstrip("0").rstrip(".")
        except Exception:
            return str(v)
    if sec in ("stat", "mob"):
        return f"{n(r.get('Amount'))} {r.get('Unit')} of {r.get('Fuel')}"
    if sec == "ref":
        return f"{n(r.get('Amount'))} {r.get('Unit')} of {r.get('Gas')}"
    if sec == "veh":
        return f"{n(r.get('Miles'), 1)} miles, {r.get('Vehicle type')}, {n(r.get('Model year'), 0)}"
    if sec == "ele":
        extra = " (market-based details added)" if any(r.get(c) for c in ("Certificate kWh (counted as 0)", "Supplier-specific kWh", "Supplier rate (kg CO2e/MWh)", "Use residual mix for the rest")) else ""
        return f"{n(r.get('kWh'))} kWh in {r.get('Grid region')}{extra}"
    return f"{n(r.get('Amount'))} {r.get('Unit')} from {r.get('Heat source') or 'default heat source'}"


def cards(ctx: dict, sec: str, title: str) -> None:
    items = rows(sec)
    st.markdown(f'<div class="in-h">{title}: {len(items)} line{"s" if len(items) != 1 else ""}</div>', unsafe_allow_html=True)
    if not items:
        st.caption("Nothing added yet. Fill the form above and press Add line.")
        return
    for i, r in enumerate(items):
        t, note, errs = ctx["preview"](sec, r)
        a, b = st.columns([9, 1.3])
        name = html.escape(str(r.get("Label") or f"Line {i + 1}"))
        if errs:
            a.markdown(f'<div class="in-card err"><b>{name}</b><br><span class="s">{html.escape(_summary(sec, r))}. {html.escape(errs[0])}</span></div>', unsafe_allow_html=True)
        else:
            a.markdown(f'<div class="in-card"><span class="t">{t:,.3f} t CO2e</span><b>{name}</b><br><span class="s">{html.escape(_summary(sec, r))}</span></div>', unsafe_allow_html=True)
        b.button("Remove", icon=":material/delete:", key=f"del_{sec}_{i}", on_click=_del, args=(sec, i), use_container_width=True)


def _need(m: dict, what: str) -> bool:
    if not m:
        st.info(f"No {what} are loaded for {st.session_state.get('country_sel', 'this country')} yet. Pick another country in the sidebar, or another source above.")
        return False
    return True


def _label(sec: str) -> str:
    return st.text_input("Name (optional)", key=f"f_{sec}_label", placeholder="For example: Boiler room, Fleet vans")


def _fuel_form(ctx: dict, sec: str, fuels: dict, units: list, default_amt: float) -> None:
    if not _need(fuels, "fuels"):
        return
    a, b, c = st.columns(3)
    name = a.selectbox("Fuel", list(fuels), key=f"f_{sec}_fuel")
    native = ctx["D"].fuels[fuels[name]]["unit"]
    amt = b.number_input("Amount", min_value=0.0, value=0.0, step=default_amt, key=f"f_{sec}_amt", help="Use the amount and unit written on your fuel or gas bill.")
    unit = c.selectbox("Unit", units, index=units.index(native) if native in units else 0, key=f"f_{sec}_unit_{fuels[name]}")
    _label(sec)
    row, amt = build_row(ctx, sec)
    _result(ctx, sec, row, amt)
    st.button("Add line", icon=":material/add:", type="primary", key=f"add_{sec}", on_click=_add_cb, args=(ctx, sec))


def _msg() -> None:
    if st.session_state.get("_in_msg"):
        st.warning(st.session_state["_in_msg"])


def panel_scope1(ctx: dict) -> None:
    st.markdown('<div class="in-h" style="font-size:1.25rem">What did you burn or release?</div>', unsafe_allow_html=True)
    st.caption("Tap a source, fill the short form, press Add line. Your lines appear below as cards.")
    sel = _tiles(1, SCOPE1)
    info = next(x for x in SCOPE1 if x[0] == sel)
    ctx["tip"]({"stat": "Find the amount on your fuel or gas bill. Use the unit written on the bill. Natural gas and fuel oils also accept mmBtu, therm or GJ.",
                "mob": "This gives CO2 from the fuel burned. CH4 and N2O come from the miles driven: use the Vehicle miles tile.",
                "veh": "Road vehicles also release small amounts of methane (CH4) and nitrous oxide (N2O). EPA publishes these per mile, by vehicle type and model year. Do not enter the fuel again here.",
                "ref": "Refrigerant is the cooling gas in air conditioners and chillers. Enter how much was added back during the year (the technician's service report shows it). That amount is assumed to be what leaked."}[sel])
    st.markdown(f'<div class="in-form"><div class="in-h">{info[2]}: {info[3]}</div></div>', unsafe_allow_html=True)
    D = ctx["D"]
    if sel == "stat":
        _fuel_form(ctx, "stat", ctx["STAT"], ctx["FUEL_UNITS"], 100.0)
    elif sel == "mob":
        _fuel_form(ctx, "mob", ctx["MOB"], ctx["FUEL_UNITS"][:6], 10.0)
    elif sel == "veh":
        VEH = ctx["VEH"]
        if VEH:
            st.caption(f"Table values are for gasoline vehicles, model years 2015 to {ctx['VEH_LATEST']} (EPA Hub 2025, Table 3). For diesel, older or other vehicles, type your own CH4 and N2O factors (g per mile) under Own factors.")
        else:
            st.caption(f"No vehicle CH4 and N2O table is loaded for {ctx['CNAME']} yet. Type your own factors (g per mile) under Own factors.")
        a, b, c = st.columns(3)
        name = a.selectbox("Vehicle type", list(VEH) or ["Own factors only"], key="f_veh_type")
        yr = b.number_input("Model year", min_value=1950, max_value=2100, value=min(2020, ctx["VEH_LATEST"] or 2020), step=1, key="f_veh_year")
        miles = c.number_input("Miles driven", min_value=0.0, value=0.0, step=1000.0, key="f_veh_miles")
        with st.expander("Own factors (optional, fill both)"):
            o1, o2 = st.columns(2)
            ch4 = o1.number_input("Own CH4 (g/mile)", min_value=0.0, value=0.0, format="%.4f", key="f_veh_ch4")
            n2o = o2.number_input("Own N2O (g/mile)", min_value=0.0, value=0.0, format="%.4f", key="f_veh_n2o")
        ul = st.checkbox("Use the latest table year for newer vehicles", value=True, key="in_use_latest",
                         help="The EPA table stops at the latest year it lists. Untick to get an error for newer model years instead.")
        _label("veh")
        row, amt = build_row(ctx, "veh")
        _result(ctx, "veh", row, amt)
        st.button("Add line", icon=":material/add:", type="primary", key="add_veh", on_click=_add_cb, args=(ctx, "veh"))
    else:
        REFR = ctx["REFR"]
        a, b, c = st.columns(3)
        name = a.selectbox("Gas", list(REFR), key="f_ref_gas")
        amt = b.number_input("Amount added back", min_value=0.0, value=0.0, step=0.5, key="f_ref_amt")
        unit = c.selectbox("Unit", ctx["MASS_UNITS"], key="f_ref_unit")
        st.caption("Mass balance method. Ozone-depleting gases (CFCs and HCFCs such as R-22) can be entered too: they show on their own line and are not added to Scope 1.")
        _label("ref")
        row, amt = build_row(ctx, "ref")
        _result(ctx, "ref", row, amt)
        st.button("Add line", icon=":material/add:", type="primary", key="add_ref", on_click=_add_cb, args=(ctx, "ref"))
    _msg()
    cards(ctx, sel, info[2])


def panel_scope2(ctx: dict) -> None:
    st.markdown('<div class="in-h" style="font-size:1.25rem">What power or heat did you buy?</div>', unsafe_allow_html=True)
    st.caption("Tap a source, fill the short form, press Add line.")
    sel = _tiles(2, SCOPE2)
    info = next(x for x in SCOPE2 if x[0] == sel)
    st.markdown(f'<div class="in-form"><div class="in-h">{info[2]}: {info[3]}</div></div>', unsafe_allow_html=True)
    if sel == "ele":
        REGION = ctx["REGION"]
        if not _need(REGION, "grid regions"):
            return
        ctx["tip"]("Use the kWh on your electricity bill and pick the grid region where the building is. That is enough for the location-based number. "
                   "The market-based box below is optional.")
        a, b = st.columns([2, 1])
        name = a.selectbox("Grid region", list(REGION), key="f_ele_region")
        kwh = b.number_input("Electricity used (kWh)", min_value=0.0, value=0.0, step=1000.0, key="f_ele_kwh")
        with st.expander("Market-based details (optional)"):
            st.caption("Location-based uses the average grid factor for the region. For market-based, fill: kWh covered by qualifying certificates or contracts (counted as zero), "
                       "kWh with a supplier-specific rate, and a residual mix rate for the rest.")
            c1, c2 = st.columns(2)
            cert = c1.number_input("Certificate kWh (counted as 0)", min_value=0.0, value=0.0, key="f_ele_cert")
            sup = c2.number_input("Supplier-specific kWh", min_value=0.0, value=0.0, key="f_ele_sup")
            c3, c4 = st.columns(2)
            srate = c3.number_input("Supplier rate (kg CO2e/MWh)", min_value=0.0, value=0.0, key="f_ele_srate")
            rrate = c4.number_input("Residual mix rate (kg CO2e/MWh)", min_value=0.0, value=0.0, key="f_ele_rrate")
            ures = False
            if ctx["HAS_RESIDUAL"]:
                ures = st.checkbox("Fill the rest of my kWh with the published residual mix", key="f_ele_res",
                                   help="AIB 2025 in Europe (direct CO2 only, can be lower than CO2e); the national NGA value in Australia. A rate typed above wins.")
        _label("ele")
        row, amt = build_row(ctx, "ele")
        _result(ctx, "ele", row, amt)
        st.button("Add line", icon=":material/add:", type="primary", key="add_ele", on_click=_add_cb, args=(ctx, "ele"))
    else:
        HEAT = ctx["HEAT"]
        if ctx["HAS_STEAM"] and ctx["IS_US"]:
            st.caption("Uses the EPA default for steam and heat (natural gas boiler at 80% efficiency). Use your supplier's factor if you have one.")
        elif ctx["HAS_STEAM"]:
            st.caption("Pick the type of heat plant behind your network. These are generic European defaults (EN 15316-4-5, CO2 only). Your heat supplier's own factor is better.")
        else:
            st.caption(f"No default steam or heat factor is loaded for {ctx['CNAME']} yet, so lines here will show an error.")
        a, b, c = st.columns(3)
        name = a.selectbox("Heat source", list(HEAT) or ["None loaded"], key="f_stm_src")
        amt = b.number_input("Amount", min_value=0.0, value=0.0, step=100.0, key="f_stm_amt")
        unit = c.selectbox("Unit", ctx["STEAM_UNITS"], key="f_stm_unit")
        _label("stm")
        row, amt = build_row(ctx, "stm")
        _result(ctx, "stm", row, amt)
        st.button("Add line", icon=":material/add:", type="primary", key="add_stm", on_click=_add_cb, args=(ctx, "stm"))
    _msg()
    cards(ctx, sel, info[2])
