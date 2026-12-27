"""Streamlit screens for the extra features. All numbers come from features.py / calc.py."""
from __future__ import annotations

import json

import altair as alt
import pandas as pd
import streamlit as st

import calc
import features as F
import report


# ----------------------------------------------------------------------------- refrigerant helper (Scope 1 tab)
def refrigerant_helper(D, gwp, REFR):
    with st.expander("Refrigerant top-up helper: work out the leak from your records"):
        st.caption("Mass balance: leak = opening stock + bought - recovered or disposed - closing stock - charge put into new equipment. All in kg. Then type the result into the refrigerant table above.")
        if not REFR:
            st.info("No refrigerant data loaded.")
            return
        c1, c2, c3 = st.columns(3)
        gas = c1.selectbox("Gas", list(REFR), key="rh_gas")
        opening = c1.number_input("Opening stock (kg)", min_value=0.0, value=0.0, key="rh_open")
        bought = c2.number_input("Bought or topped up (kg)", min_value=0.0, value=0.0, key="rh_buy")
        rec = c2.number_input("Recovered or disposed (kg)", min_value=0.0, value=0.0, key="rh_rec")
        closing = c3.number_input("Closing stock (kg)", min_value=0.0, value=0.0, key="rh_close")
        new = c3.number_input("Charge put into new equipment (kg)", min_value=0.0, value=0.0, key="rh_new")
        try:
            leak = F.refrigerant_leak_kg(opening, bought, rec, closing, new)
            ln = calc.calc_refrigerant(D, REFR[gas], leak, "kg", gwp)
            st.metric("Estimated leak", f"{leak:,.2f} kg", f"{ln.co2e_t:,.3f} t CO2e ({gwp})")
            if ln.basis == "ods_separate":
                st.caption("This gas is an ozone-depleting substance, so it is reported separately.")
        except calc.InputError as e:
            st.warning(str(e))


# ----------------------------------------------------------------------------- Plan
def tab_plan(D, inputs, inv, gwp, REGION):
    st.subheader("Reduction planner")
    st.caption("Pick levers. Each is run on its own against your current inputs, then all together. Costs are numbers you type: positive = extra cost per year, negative = saving.")
    if not inv.lines:
        st.info("Enter some activity first (or tick the example data in the sidebar).")
        return
    basis = st.radio("Count Scope 2 as", ["market", "location"], horizontal=True, key="pl_basis",
                     format_func=lambda b: "Market-based" if b == "market" else "Location-based")
    levers = []
    c1, c2, c3 = st.columns(3)
    eff = c1.slider("Use less fuel (all fuel rows), %", 0, 50, 0, key="pl_eff")
    ce = c1.number_input("Annual cost change, efficiency", value=0.0, step=100.0, key="pl_ce")
    ren = c2.slider("Renewable electricity, % of kWh", 0, 100, 0, key="pl_ren",
                    help="Counts as certificates or a contract in the market-based result. It does not change the location-based result.")
    cr = c2.number_input("Annual cost change, renewables", value=0.0, step=100.0, key="pl_cr")
    rf = c3.slider("Fewer refrigerant leaks, %", 0, 100, 0, key="pl_rf")
    cf = c3.number_input("Annual cost change, leak repair", value=0.0, step=100.0, key="pl_cf")
    if eff:
        levers.append({"name": f"Use {eff}% less fuel", "levers": {"efficiency_pct": eff}, "annual_cost_change": ce})
    if ren:
        levers.append({"name": f"{ren}% renewable electricity", "levers": {"renewable_pct": ren}, "annual_cost_change": cr})
    if rf:
        levers.append({"name": f"{rf}% fewer refrigerant leaks", "levers": {"refrigerant_pct": rf}, "annual_cost_change": cf})

    fuel_rows = [(sec, i, r) for sec in ("stationary", "mobile") for i, r in enumerate(inputs.get(sec) or [])
                 if not calc._blank(r.get("amount")) and r.get("fuel_id") in D.fuels]
    with st.expander("Electrify a fuel (move part of a fuel row to electricity)"):
        if fuel_rows and REGION:
            opts = {f"{sec}: {D.fuels[r['fuel_id']]['fuel_name']} ({float(r['amount']):,.4g} {r.get('unit', '')})": (sec, i) for sec, i, r in fuel_rows}
            pick = st.selectbox("Fuel row", list(opts), key="pl_el_row")
            share = st.slider("Share moved to electricity, %", 0, 100, 0, key="pl_el_share")
            kpu = st.number_input("kWh of electricity needed per unit of that fuel (you supply this)", min_value=0.0, value=0.0, key="pl_el_kpu",
                                  help="Example: if the row is in GJ and a heat pump delivers the same heat from 0.08 MWh, enter the kWh for one GJ.")
            reg = st.selectbox("Grid region for the new electricity", list(REGION), key="pl_el_reg")
            cel = st.number_input("Annual cost change, electrification", value=0.0, step=100.0, key="pl_cel")
            if share and kpu:
                sec, idx = opts[pick]
                levers.append({"name": f"Electrify {share}% of {pick.split(' (')[0]}",
                               "levers": {"electrify": {"section": sec, "index": idx, "share_pct": share, "kwh_per_unit": kpu, "region_id": REGION[reg]}},
                               "annual_cost_change": cel})
        else:
            st.caption("Needs at least one fuel row with an amount and a grid region for this country.")
    if not levers:
        st.info("Move a slider to see the effect.")
        return
    plan = F.plan_reductions(inputs, gwp, levers, basis)
    st.session_state["plan_result"] = plan
    m1, m2, m3 = st.columns(3)
    m1.metric("Baseline Scope 1+2", f"{plan['baseline_t']:,.1f} t")
    m2.metric("After all levers", f"{plan['after_t']:,.1f} t", f"-{plan['combined_saved_t']:,.1f} t")
    m3.metric("Reduction", f"{plan['combined_pct']:.1f}%")
    df = pd.DataFrame(plan["levers"]).rename(columns={"name": "Lever", "saved_t": "Saved (t CO2e)", "saved_pct": "Saved (%)",
                                                        "annual_cost_change": "Annual cost change", "cost_per_tonne": "Cost per tonne saved"})
    st.dataframe(df, hide_index=True, width="stretch")
    st.bar_chart(df.set_index("Lever")["Saved (t CO2e)"])
    st.caption("Levers are run one at a time, so adding the rows can differ slightly from the combined total. Cost per tonne is blank when no cost is entered or nothing is saved.")


# ----------------------------------------------------------------------------- Track
def tab_track(inv, base_year, year, basis_default="market"):
    st.subheader("Track years and targets")
    st.caption("Enter emissions for several years, choose a base year, and see the change. Then set a target and check if you are on the path.")
    basis = st.radio("Scope 2 basis", ["market", "location"], horizontal=True, key="tr_basis",
                     format_func=lambda b: "Market-based" if b == "market" else "Location-based")
    try:
        by = int(base_year)
    except Exception:
        by = int(year) - 3
    start = pd.DataFrame({"year": [by, by + 1, by + 2, by + 3], "scope1_t": [None] * 4, "scope2_t": [None] * 4})
    use_cur = st.checkbox(f"Fill {int(year)} from my current inventory", value=bool(inv.lines), key="tr_cur")
    df = st.data_editor(start, num_rows="dynamic", hide_index=True, key="tr_df", width="stretch",
                        column_config={"year": st.column_config.NumberColumn("Year", format="%d"),
                                       "scope1_t": st.column_config.NumberColumn("Scope 1 (t CO2e)"),
                                       "scope2_t": st.column_config.NumberColumn("Scope 2 (t CO2e)")})
    recs = [r for r in df.to_dict("records") if r.get("year") is not None and not pd.isna(r.get("year"))]
    recs = [{k: (None if pd.isna(v) else v) for k, v in r.items()} for r in recs]
    if use_cur and inv.lines:
        cur = {"year": int(year), "scope1_t": inv.summary["scope1_t"],
               "scope2_t": inv.summary["scope2_market_t" if basis == "market" else "scope2_location_t"]}
        recs = [r for r in recs if int(r["year"]) != int(year)] + [cur]
    rows = F.trend_table([r for r in recs if r.get("scope1_t") is not None or r.get("scope2_t") is not None], by)
    c1, c2, c3 = st.columns(3)
    pct = c1.number_input("Target reduction, %", 0.0, 100.0, 42.0, step=1.0, key="tr_pct",
                          help="42% by 2030 is only an example. Use the figure in your own commitment.")
    ty = c2.number_input("Target year", min_value=by + 1, max_value=2100, value=max(2030, by + 1), key="tr_year")
    c3.caption(f"Base year {by}. A straight line from the base year to the target year.")
    stat = F.target_status(rows, by, int(ty), pct)
    st.session_state["target_result"] = stat
    if stat["status"] == "on_track":
        st.success(stat["message"])
    elif stat["status"] == "off_track":
        st.error(stat["message"])
    else:
        st.info(stat["message"])
    if rows:
        tdf = pd.DataFrame(rows)[["year", "scope1_t", "scope2_t", "total_t", "vs_base_pct", "vs_prev_pct"]]
        st.dataframe(tdf.rename(columns={"year": "Year", "scope1_t": "Scope 1 (t)", "scope2_t": "Scope 2 (t)", "total_t": "Total (t)",
                                         "vs_base_pct": "Change vs base (%)", "vs_prev_pct": "Change vs previous year (%)"}),
                     hide_index=True, width="stretch")
        path = stat.get("path") or {}
        act = pd.DataFrame({"Year": [int(r["year"]) for r in rows], "Value": [r["total_t"] for r in rows], "Series": "Actual"})
        tgt = pd.DataFrame({"Year": list(path), "Value": list(path.values()), "Series": "Target path"})
        ch = alt.Chart(pd.concat([act, tgt])).mark_line(point=True).encode(
            x=alt.X("Year:O"), y=alt.Y("Value:Q", title="t CO2e (Scope 1+2)"), color="Series:N").properties(height=300)
        st.altair_chart(ch, width="stretch")


# ----------------------------------------------------------------------------- Sites and upload
def tab_sites(D, gwp, country):
    st.subheader("Many sites and bulk upload")
    st.caption("One row per activity. Each site has its own country, so a company with plants in several countries is added up correctly. "
               "Fuels use that country's own table, or the generic IPCC defaults.")
    if "sites_df" not in st.session_state:
        st.session_state["sites_df"] = pd.DataFrame(columns=F.COLUMNS)
    c1, c2, c3 = st.columns(3)
    sector = c1.selectbox("Start from a sector template", list(F.TEMPLATES), key="si_sector")
    site = c2.text_input("Site name", "Site 1", key="si_site")
    ccode = c3.selectbox("Country", [c for c in D.countries if D.countries[c]["region_group"] != "Default table"], index=list(D.countries).index(country) if country in D.countries else 0,
                         format_func=lambda c: D.countries[c]["country_name"], key="si_country")
    if st.button("Add this template (amounts are placeholders, overwrite them)", key="si_add"):
        new = pd.DataFrame(F.template_records(sector, site, ccode), columns=F.COLUMNS)
        st.session_state["sites_df"] = pd.concat([st.session_state["sites_df"], new], ignore_index=True)
    with st.expander("Upload a CSV or Excel file"):
        st.caption("Columns needed: " + ", ".join(F.COLUMNS) + ". Your column names can differ: map them below.")
        st.download_button("Download a blank CSV template", pd.DataFrame(columns=F.COLUMNS).to_csv(index=False), "sites_template.csv", "text/csv")
        up = st.file_uploader("File", type=["csv", "xlsx"], key="si_up")
        if up is not None:
            try:
                raw = pd.read_csv(up) if up.name.lower().endswith(".csv") else pd.read_excel(up)
            except Exception as e:
                st.error(f"Could not read the file: {e}")
                raw = None
            if raw is not None and not raw.empty:
                st.dataframe(raw.head(5), hide_index=True, width="stretch")
                lower = {str(c).strip().lower(): c for c in raw.columns}
                mapping = {}
                cols = st.columns(3)
                for i, col in enumerate(F.COLUMNS):
                    opts = ["(none)"] + list(raw.columns)
                    pre = lower.get(col)
                    mapping[col] = cols[i % 3].selectbox(col, opts, index=opts.index(pre) if pre in opts else 0, key=f"si_map_{col}")
                if st.button("Use this file", key="si_use"):
                    out = pd.DataFrame({c: (raw[m] if m != "(none)" else None) for c, m in mapping.items()})
                    st.session_state["sites_df"] = pd.concat([st.session_state["sites_df"], out], ignore_index=True)
                    st.rerun()
    df = st.data_editor(st.session_state["sites_df"], num_rows="dynamic", width="stretch", key="si_editor", hide_index=True)
    if st.button("Clear all rows", key="si_clear"):
        st.session_state["sites_df"] = pd.DataFrame(columns=F.COLUMNS)
        st.rerun()
    recs = [{k: (None if pd.isna(v) else v) for k, v in r.items()} for r in df.to_dict("records")]
    if not recs:
        st.info("Add a template or upload a file to start.")
        return
    sites, problems = F.rows_to_sites(recs, D)
    for n, msg in problems:
        st.warning(f"Row {n}: {msg}")
    if not sites:
        return
    res = F.calc_sites(sites, gwp)
    for s, sec, row, msg in res["errors"]:
        st.warning(f"{s}, {sec} row {row}: {msg}")
    t = res["total"]
    m = st.columns(4)
    m[0].metric("Scope 1", f"{t['scope1_t']:,.1f} t")
    m[1].metric("Scope 2 location", f"{t['scope2_location_t']:,.1f} t")
    m[2].metric("Scope 2 market", f"{t['scope2_market_t']:,.1f} t")
    m[3].metric("Biogenic CO2 (separate)", f"{t['biogenic_co2_t']:,.1f} t")
    pdf = pd.DataFrame(res["per_site"])
    st.dataframe(pdf.rename(columns={"site": "Site", "country": "Country", "scope1_t": "Scope 1 (t)", "scope2_location_t": "Scope 2 location (t)",
                                     "scope2_market_t": "Scope 2 market (t)", "biogenic_co2_t": "Biogenic CO2 (t)", "lines": "Lines"}),
                 hide_index=True, width="stretch")
    st.bar_chart(pdf.set_index("site")[["scope1_t", "scope2_market_t"]])
    st.download_button("Download per-site results (CSV)", pdf.to_csv(index=False), "per_site_results.csv", "text/csv")


# ----------------------------------------------------------------------------- Compare and map
def tab_compare(D, gwp, country):
    st.subheader("Compare grids")
    st.caption("The same electricity use in different places. Factors are location-based averages from the loaded data. Countries on the worldwide layer use a lifecycle basis, so compare those with care against national operational factors.")
    names = {c: r["country_name"] for c, r in D.countries.items() if r["region_group"] not in ("Default table", "EU aggregate")}
    have = [c for c in names if any(g["country"] == c for g in D.grid.values())]
    default = [c for c in (country, "DE", "IN") if c in have][:3]
    pick = st.multiselect("Countries", have, default=default, format_func=lambda c: names[c], key="cp_c")
    kwh = st.number_input("Electricity (kWh)", min_value=0.0, value=100000.0, step=10000.0, key="cp_kwh")
    ids = []
    for c in pick:
        opts = {g["region_name"]: k for k, g in D.grid.items() if g["country"] == c}
        if len(opts) == 1:
            ids.append(next(iter(opts.values())))
        else:
            head = F.headline_region(D, c)
            labels = list(opts)
            idx = labels.index(D.grid[head]["region_name"]) if head else 0
            ids.append(opts[st.selectbox(f"{names[c]}: grid region", labels, index=idx, key=f"cp_r_{c}")])
    if ids:
        rows = F.compare_regions(D, ids, kwh, gwp)
        df = pd.DataFrame(rows)
        world = float(F.reference_value("WORLD_GRID_2025")["value"])
        st.dataframe(df[["region", "year", "g_per_kwh", "t_co2e", "vs_world_pct", "source", "note"]].rename(columns={
            "region": "Grid", "year": "Data year", "g_per_kwh": "g CO2e per kWh", "t_co2e": "t CO2e for your kWh",
            "vs_world_pct": "vs world average (%)", "source": "Source", "note": "Note"}), hide_index=True, width="stretch")
        chart = pd.concat([df[["region", "g_per_kwh"]].rename(columns={"region": "Grid"}),
                           pd.DataFrame({"Grid": ["World average (Ember 2025)"], "g_per_kwh": [world]})])
        st.bar_chart(chart.set_index("Grid")["g_per_kwh"])
        st.caption("World average: Ember Yearly Electricity Data 2025, lifecycle basis, CC BY 4.0.")
    st.markdown("**World map of grid factors**")
    st.caption("One value per country: the national average row where there is one, or the only row. Countries with several regions and no national row are left blank.")
    try:
        import pycountry
        mt = pd.DataFrame(F.map_table(D, gwp))
        ids_num = {}
        for c in mt["country_code"]:
            pc = pycountry.countries.get(alpha_2=c)
            if pc:
                ids_num[c] = int(pc.numeric)
        mt["id"] = mt["country_code"].map(ids_num)
        mt = mt.dropna(subset=["id"])
        mt["id"] = mt["id"].astype(int)
        world_topo = alt.topo_feature("https://cdn.jsdelivr.net/npm/vega-datasets@2/data/world-110m.json", "countries")
        base = alt.Chart(world_topo).mark_geoshape(fill="#e8eee8", stroke="white").project("equirectangular").properties(height=380)
        fg = alt.Chart(world_topo).mark_geoshape(stroke="white").encode(
            color=alt.Color("g_per_kwh:Q", title="g CO2e/kWh", scale=alt.Scale(scheme="redyellowgreen", reverse=True)),
            tooltip=["country:N", alt.Tooltip("g_per_kwh:Q", format=".0f"), "year:N", "source:N"],
        ).transform_lookup(lookup="id", from_=alt.LookupData(mt, "id", ["country", "g_per_kwh", "year", "source"])).project("equirectangular")
        st.altair_chart(base + fg, width="stretch")
    except Exception as e:  # the map needs the browser to fetch a shape file; never break the page for it
        st.info(f"The map could not be drawn here ({type(e).__name__}: {e}). The table below still works.")
    st.dataframe(pd.DataFrame(F.map_table(D, gwp)).rename(columns={"country_code": "Code", "country": "Country", "region_id": "Grid row", "g_per_kwh": "g CO2e per kWh",
                                                                   "year": "Data year", "source": "Source"}).sort_values("g CO2e per kWh"),
                 hide_index=True, width="stretch")


# ----------------------------------------------------------------------------- Report
def tab_report(D, inputs, inv, gwp, meta, country, cname):
    st.subheader("Report pack and audit trail")
    if not inv.lines:
        st.info("Enter some activity first (or tick the example data in the sidebar).")
        return
    c1, c2 = st.columns(2)
    offsets = c1.number_input("Carbon credits / offsets retired (t CO2e), reported separately", min_value=0.0, value=0.0, key="rp_off",
                              help="Shown on its own line. Never subtracted from Scope 1 or 2.")
    recs = c2.number_input("Energy attribute certificates (MWh), reported separately", min_value=0.0, value=0.0, key="rp_rec")
    sheet = F.disclosure_sheet(inv.summary, gwp, meta, offsets, recs)
    st.markdown("**Disclosure data sheet**")
    st.caption("A neutral table of the numbers that GHG Protocol-style reports and ESRS E1 emissions disclosures ask for: gross Scope 1, Scope 2 both ways, biogenic CO2 on its own line. "
               "Paragraph numbers in ESRS are being renumbered in the simplification work, so check the current text before filing. CDP and ISSB layouts are not built here.")
    sdf = pd.DataFrame(sheet).rename(columns={"item": "Item", "value": "Value", "note": "Note"})
    sdf["Value"] = sdf["Value"].map(lambda v: f"{v:,.2f}" if isinstance(v, float) else str(v))
    st.dataframe(sdf, hide_index=True, width="stretch")
    st.download_button("Download disclosure data sheet (CSV)", sdf.to_csv(index=False), "disclosure_data_sheet.csv", "text/csv")

    st.markdown("**In everyday terms**")
    eq = F.equivalents(max(inv.summary["scope1_t"] + inv.summary["scope2_market_t"], 0.0))
    cols = st.columns(len(eq))
    for c, e in zip(cols, eq):
        c.metric(e["label"], f"{e['value']:,.0f}")
    st.caption("Scope 1 + market-based Scope 2, converted with US EPA equivalency values (US averages, for explanation only). "
               + "; ".join(f"{e['label'].split(' (')[0]}: {e['note']}" for e in eq[:1]))

    unc = F.uncertainty_range(inputs, gwp)
    st.markdown("**Uncertainty range**")
    if unc["rows_with_range"]:
        st.write(f"{unc['rows_with_range']} of {unc['fuel_rows']} fuel rows use IPCC defaults with a published range ({unc['share_of_fuel_emissions_covered']:.0%} of fuel emissions): "
                 f"central {unc['covered_central_t']:,.2f} t, **low {unc['low_t']:,.2f} t, high {unc['high_t']:,.2f} t**.")
        st.caption(unc["note"])
    else:
        st.caption("No row has a published range. Ranges exist only for fuels that use the generic IPCC defaults (Table 2.3 and 3.2.1 CO2 limits). National factors carry no range here.")

    extras = {"offsets_t": offsets, "recs_mwh": recs, "plan": st.session_state.get("plan_result"),
              "target": st.session_state.get("target_result"), "uncertainty": unc if unc["rows_with_range"] else None,
              "scope3": st.session_state.get("s3_inv_result")}
    _s3r = extras["scope3"]
    if _s3r is not None and _s3r.lines:
        import scope3 as _S3
        from ui_scope3 import screening_from_state as _scr
        extras["s3_checklist"] = _S3.framework_checklist(st.session_state.get("s3_fw") or ["GHGP"], _s3r, _scr(), st.session_state.get("base_year_txt", ""),
                                                         (inv.summary["scope1_t"] or 0) + (inv.summary["scope2_location_t"] or 0))
    d1, d2 = st.columns(2)
    d1.download_button("Download Word report", report.build_report(inv, inputs, meta, cname, country, extras),
                       f"GHG_report_{meta.get('year', '')}.docx",
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    d2.download_button("Download audit trail (JSON)", json.dumps(F.audit_log(inv, inputs, meta, st.session_state.get("s3_inv_result"), {k: st.session_state.get(k) for k in ("s3_physical", "s3_spend", "s3_user", "s3_tdloss", "s3_fw")}), indent=2, default=str),
                       "ghg_audit_trail.json", "application/json")
    st.caption("The audit trail lists every line, factor, source link and warning, the exact inputs, and a SHA-256 hash of every factor file.")
    import assurance3
    from ui_scope3 import screening_from_state as _scr2
    _keys = {"physical": "s3_physical", "spend": "s3_spend", "user": "s3_user", "tdloss": "s3_tdloss"}
    st.download_button("Download assurance pack (Excel)", assurance3.build(inv, inputs, meta, st.session_state.get("s3_inv_result"),
                       {k: st.session_state.get(v, []) for k, v in _keys.items()}, _scr2(), st.session_state.get("s3_fw") or ["GHGP"],
                       st.session_state.get("base_year_txt", ""), st.session_state.get("s3_years"), gwp),
                       f"assurance_pack_{meta.get('year', '')}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", icon=":material/verified:", key="assure_dl")
    st.caption("The evidence file for an assurance provider: totals reconciled to the lines, every factor with its source link, screening, checks and the exact inputs. It is not assurance itself.")
