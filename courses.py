"""Micro-courses: ten short, interactive lessons (story, learn, try it, check, take-away).
Numbers come from the app's own sourced data files wherever possible. Where a made-up example is needed it is labelled EXAMPLE.
Progress lives in the session; a short progress code lets a learner restore it on a later visit (no account, no personal data)."""
from __future__ import annotations

import random
from pathlib import Path

import pandas as pd
import streamlit as st

import calc
import features
import nav

DATA = Path(__file__).parent / "data"
STAGES = ["Story", "Learn", "Try it", "Check", "Take-away"]
PASS_MARK = 2  # right answers needed out of 3

# --------------------------------------------------------------------------- progress code
def code_of(done: dict) -> str:
    bits = "".join("1" if done.get(c["id"]) else "0" for c in COURSES)
    return f"TC1-{bits}-{bits.count('1') % 10}"


def decode(code: str) -> dict | None:
    parts = (code or "").strip().upper().split("-")
    if len(parts) != 3 or parts[0] != "TC1":
        return None
    bits, chk = parts[1], parts[2]
    if len(bits) != len(COURSES) or set(bits) - {"0", "1"} or chk != str(bits.count("1") % 10):
        return None
    return {c["id"]: True for c, b in zip(COURSES, bits) if b == "1"}


def _done() -> dict:
    return st.session_state.setdefault("crs_done", {})


def _restore() -> None:
    got = decode(st.session_state.get("crs_code_in", ""))
    if got is None:
        st.session_state["crs_code_msg"] = "That code does not look right. Check it and try again."
    else:
        _done().update(got)
        st.session_state["crs_code_msg"] = f"Restored {len(got)} completed course(s)."


# --------------------------------------------------------------------------- small helpers
def _t(x: float) -> str:
    return f"{x:,.1f}"


def _shuffled(cid: str, i: int, opts: list[str]) -> list[str]:
    o = list(opts)
    random.Random(f"{cid}-{i}").shuffle(o)
    return o


def _q(cid: str, i: int, text: str, opts: list[str]):
    return st.radio(text, _shuffled(cid, i, opts), index=None, key=f"ck_{cid}_{i}")


# --------------------------------------------------------------------------- activities
def act_gases(D) -> None:
    st.markdown("**Pick a gas and an amount. See what it counts for in CO2e.**")
    ids = ["CO2", "CH4", "CH4_FOSSIL", "N2O", "HFC-134a", "SF6"]
    names = {r["gas_id"]: r["gas_name"] for r in pd.read_csv(DATA / "gwp_values.csv").to_dict("records")}
    gas = st.selectbox("Gas", ids, format_func=lambda g: names.get(g, g), key="c1_gas")
    kg = st.number_input("Kilograms released", min_value=0.0, value=100.0, step=10.0, key="c1_kg")
    a5, a6 = calc.gwp_value(D, gas, "AR5"), calc.gwp_value(D, gas, "AR6")
    c1, c2 = st.columns(2)
    c1.metric("AR5 (100-year GWP)", f"{a5:,.0f} x", help="Weight of 1 kg of this gas compared with 1 kg of CO2.")
    c1.metric("CO2e with AR5 (kg)", f"{kg * a5:,.0f}")
    c2.metric("AR6 (100-year GWP)", f"{a6:,.1f} x")
    c2.metric("CO2e with AR6 (kg)", f"{kg * a6:,.0f}")
    if a5 != a6:
        st.info("Same gas, same kilograms, different CO2e. The science was updated between reports, so the weights changed.")
    else:
        st.info("CO2 is the yardstick, so its weight is always 1.")
    st.caption("Source: GHG Protocol GWP values (Aug 2024), loaded from the app's data file.")


def act_boundary(D) -> None:
    st.markdown("**A plant emits 1,000 t CO2e a year (EXAMPLE). Change the facts. See how much each approach makes you report.**")
    own = st.slider("Your ownership share (%)", 0, 100, 40, key="c2_own")
    runs = st.toggle("You run the plant day to day (you set its operating policies)", value=True, key="c2_ops")
    fin = st.toggle("You also direct its financial policies", value=False, key="c2_fin")
    e = 1000.0
    rows = [("Equity share", e * own / 100), ("Operational control", e if runs else 0.0), ("Financial control", e if fin else 0.0)]
    cols = st.columns(3)
    for c, (n, v) in zip(cols, rows):
        c.metric(n, f"{v:,.0f} t")
    st.dataframe(pd.DataFrame(rows, columns=["Approach", "You report (t CO2e)"]), hide_index=True, width="stretch")
    st.caption("Pick one approach, write it down, and keep it the same every year. EXAMPLE numbers.")


SORT_ITEMS = [
    ("A gas boiler at your own factory", 1, "You burn the fuel on site."),
    ("Diesel in a delivery van you own", 1, "Company-owned vehicle."),
    ("Refrigerant that leaks from your air-conditioning", 1, "Leaks from equipment you operate."),
    ("Electricity you buy for the office", 2, "Bought electricity is Scope 2."),
    ("Steam or district heat you buy", 2, "Bought heat is Scope 2."),
    ("Staff flights to client meetings", 3, "Business travel, Category 6."),
    ("Staff driving their own cars to work", 3, "Employee commuting, Category 7."),
    ("Waste your sites send to landfill", 3, "Waste generated in operations, Category 5."),
    ("Steel and packaging bought from suppliers", 3, "Purchased goods, Category 1."),
    ("Customers using the appliances you sell", 3, "Use of sold products, Category 11."),
]


def act_sort(D) -> None:
    st.markdown("**Put each activity in a scope, then press Check.**")
    left, right = st.columns(2)
    for i, (text, _, _) in enumerate(SORT_ITEMS):
        (left if i % 2 == 0 else right).selectbox(text, ["Choose...", "Scope 1", "Scope 2", "Scope 3"], key=f"c3_item_{i}")
    if st.button("Check my answers", key="c3_go"):
        score, lines = 0, []
        for i, (text, ans, why) in enumerate(SORT_ITEMS):
            pick = st.session_state.get(f"c3_item_{i}", "Choose...")
            ok = pick == f"Scope {ans}"
            score += ok
            lines.append(f"{'✅' if ok else '❌'} {text}: Scope {ans}. {why}")
        st.session_state["c3_score"] = (score, lines)
    if "c3_score" in st.session_state:
        s, lines = st.session_state["c3_score"]
        (st.success if s == len(SORT_ITEMS) else st.info)(f"{s} of {len(SORT_ITEMS)} right.")
        for ln in lines:
            st.markdown(ln)


def act_factor(D) -> None:
    st.markdown("**Your diesel bill says 5,000 litres. Which unit do you pick?**")
    amount = st.number_input("Amount on the bill", min_value=0.0, value=5000.0, step=500.0, key="c4_amt")
    unit = st.radio("Unit you enter", ["litre", "gallon"], index=None, horizontal=True, key="c4_unit")
    if unit:
        line = calc.calc_fuel(D, "DFO2", amount, unit, "AR6")
        st.metric("Result (kg CO2e)", f"{line.co2e_kg:,.0f}")
        st.caption(f"Factor used: {line.factor_note}. Activity times factor gives the emissions.")
        if unit == "gallon":
            right = calc.calc_fuel(D, "DFO2", amount, "litre", "AR6").co2e_kg
            st.error(f"The bill is in litres. Entering gallons overstates the result by {line.co2e_kg / right:.1f} times ({line.co2e_kg - right:,.0f} kg too high).")
        else:
            st.success("Right unit. The app converts litres to the factor's unit for you, but you must choose the unit that is on the bill.")
    st.caption("Factor: US EPA GHG Emission Factors Hub 2025, distillate fuel oil No. 2. Bill amount is an EXAMPLE.")


def act_scope2(D) -> None:
    st.markdown("**The same 1,000,000 kWh (EXAMPLE) in two grids. Add certificates and watch the two Scope 2 methods split.**")
    region = st.radio("Grid region", ["US-ERCT", "US-CAMX"], format_func=lambda r: {"US-ERCT": "Texas (ERCOT)", "US-CAMX": "California (CAMX)"}[r],
                      horizontal=True, key="c5_reg")
    share = st.slider("Share covered by qualifying certificates (%)", 0, 100, 0, step=10, key="c5_re")
    kwh = 1_000_000
    loc = calc.calc_electricity_location(D, region, kwh, "AR6")
    mkt = calc.calc_electricity_market(D, region, kwh, "AR6", re_kwh=kwh * share / 100)
    a, b = st.columns(2)
    a.metric("Location-based (t CO2e)", _t(loc.co2e_kg / 1000), help="Average emissions of the grid where the power is used. Certificates do not change it.")
    b.metric("Market-based (t CO2e)", _t(mkt.co2e_kg / 1000), help="Reflects your contracts and certificates.")
    st.caption(f"How the market-based line was counted: {mkt.factor_note}.")
    st.info("Report both. They are two ways of counting the same electricity, so never add them together.")
    st.caption("Grid factors: US EPA eGRID2023 subregion rates, loaded from the app's data file.")


S3_ITEMS = [
    ("Steel and packaging bought from suppliers", 1), ("A new production machine (a long-lived asset you buy)", 2),
    ("Waste your sites send to landfill", 5), ("Staff flights to client meetings", 6), ("Staff driving their own cars to work", 7),
    ("A building you lease, not already in your Scope 1 and 2", 8), ("Customers using the appliances you sell", 11),
    ("Franchisees running outlets under your brand", 14),
]


def act_s3match(D) -> None:
    st.markdown("**Match each situation to its Scope 3 category, then press Check.**")
    cats = pd.read_csv(DATA / "scope3_categories.csv")
    labels = ["Choose..."] + [f"{int(c)}. {n}" for c, n in zip(cats["cat"], cats["name"])]
    for i, (text, _) in enumerate(S3_ITEMS):
        st.selectbox(text, labels, key=f"c6_item_{i}")
    if st.button("Check my answers", key="c6_go"):
        res = []
        for i, (text, ans) in enumerate(S3_ITEMS):
            pick = st.session_state.get(f"c6_item_{i}", "Choose...")
            res.append((pick.startswith(f"{ans}. "), text, labels[ans]))
        st.session_state["c6_res"] = res
    if "c6_res" in st.session_state:
        res = st.session_state["c6_res"]
        st.info(f"{sum(r[0] for r in res)} of {len(res)} right.")
        for ok, text, ans in res:
            st.markdown(f"{'✅' if ok else '❌'} {text}: **{ans}**")


def act_ladder(D) -> None:
    import ui_s3intro
    st.markdown("**You spend $120,000 a year on freight (EXAMPLE). Which data do you actually have?**")
    have = st.radio("What you have", ["Only the invoice total in dollars", "Tonnes and kilometres for each shipment", "The carrier's own footprint per shipment"],
                    index=None, key="c7_have")
    pick = {"Only the invoice total in dollars": 2, "Tonnes and kilometres for each shipment": 1, "The carrier's own footprint per shipment": 0}.get(have)
    for i, (name, tag, bg, fg, width, text) in enumerate(ui_s3intro.LADDER[:3]):
        mark = " &nbsp;**← you are here**" if pick == i else ""
        st.markdown(f'<div style="background:{bg};color:{fg};width:{width};padding:8px 12px;border-radius:10px;margin:4px 0;">'
                    f'<b>{name}</b> · {tag}<br><span style="font-size:.85rem">{text}</span></div>{mark}', unsafe_allow_html=True)
    if have:
        st.success("Use the best rung you have data for, then move one rung up next year for your biggest items.")
    st.markdown("**Even a good factor has a range.** IPCC 95% limits for CO2 factors:")
    u = pd.read_csv(DATA / "uncertainty.csv").set_index("fuel_id")
    show = {"Natural gas": "IPCC_STAT_NG_GJ", "Diesel": "IPCC_STAT_DIESEL_GJ", "Residual fuel oil": "IPCC_STAT_RESID_GJ"}
    st.dataframe(pd.DataFrame([{"Fuel": n, "Lower": f"-{u.loc[i, 'co2_low_pct']}%", "Upper": f"+{u.loc[i, 'co2_high_pct']}%"} for n, i in show.items()]),
                 hide_index=True, width="stretch")
    st.caption("Source: 2006 IPCC Guidelines, Volume 2, Table 2.3, from the app's uncertainty data file.")


def act_baseyear(D) -> None:
    st.markdown("**Base year: 1,000 t CO2e (EXAMPLE). This year the factor changes. Did the plant change at all? Slide and see.**")
    f = st.slider("Change in the emission factor (%)", -20, 20, -6, key="c8_f")
    cut = st.slider("Real cut at the plant this year (%)", 0, 20, 0, key="c8_cut")
    thr = st.slider("Your recalculation threshold (%, your own policy)", 1, 10, 5, key="c8_thr")
    base = 1000.0
    this = base * (1 - cut / 100) * (1 + f / 100)
    restated = base * (1 + f / 100)
    a, b = st.columns(2)
    a.metric("Reported change vs old base year", f"{(this - base) / base * 100:+.1f}%")
    b.metric("Like-for-like change (base restated)", f"{(this - restated) / restated * 100:+.1f}%")
    if abs(f) >= thr:
        st.warning(f"The factor change ({f:+d}%) is at or above your {thr}% threshold. Restate the base year with the new factor, so years compare like with like.")
    else:
        st.info(f"The factor change ({f:+d}%) is below your {thr}% threshold. Your policy says no restatement, but note it.")
    if cut == 0 and f != 0:
        st.error("Reported emissions moved, and nothing changed at the plant.")
    st.caption("The GHG Protocol leaves the threshold to you. Write it in your base-year policy. EXAMPLE numbers.")


TYPES = ["A measurement standard (how to count)", "A disclosure system (answer and publish)", "Target validation (checks your goals)", "A law (mandatory reporting)"]
FW_ITEMS = [("GHG Protocol Corporate Standard", 0), ("CDP", 1), ("Science Based Targets initiative (SBTi)", 2), ("California SB 253", 3)]


def act_frameworks(D) -> None:
    st.markdown("**What kind of thing is each one? Match, then press Check.**")
    for i, (n, _) in enumerate(FW_ITEMS):
        st.selectbox(n, ["Choose..."] + TYPES, key=f"c9_item_{i}")
    if st.button("Check my answers", key="c9_go"):
        st.session_state["c9_res"] = [(st.session_state.get(f"c9_item_{i}") == TYPES[a], n, TYPES[a]) for i, (n, a) in enumerate(FW_ITEMS)]
    if "c9_res" in st.session_state:
        for ok, n, a in st.session_state["c9_res"]:
            st.markdown(f"{'✅' if ok else '❌'} {n}: **{a}**")
    st.caption("Rules, scope and dates change. Always confirm on the official source. The Standards and data page lists sources.")


MEASURES = [("LED lighting and controls", 50, 20), ("Fix refrigerant leaks", 40, 15), ("Replace gas boiler with a heat pump", 120, 150),
            ("Switch half the fleet to electric", 80, 120), ("Buy qualifying renewable electricity", 100, 30)]


def act_targets(D) -> None:
    st.markdown("**Base year 2024: 1,000 t CO2e (EXAMPLE). Target: 30% lower by 2030. Pick measures within your budget.**")
    budget = st.slider("Budget ($ thousand, EXAMPLE)", 0, 400, 200, step=10, key="c10_bud")
    chosen = [m for m in MEASURES if st.checkbox(f"{m[0]}: saves {m[1]} t, costs ${m[2]}k", key=f"c10_{m[0]}")]
    cost, saved = sum(m[2] for m in chosen), sum(m[1] for m in chosen)
    path = features.target_path(2024, 1000.0, 2030, 30.0)
    plan = {y: 1000.0 - saved * (y - 2024) / 6 for y in path}
    df = pd.DataFrame({"Target path": path, "Your plan": plan})
    st.line_chart(df, height=240)
    a, b = st.columns(2)
    a.metric("Cost / budget", f"${cost}k / ${budget}k")
    b.metric("Cut by 2030", f"{saved / 10:.0f}% (need 30%)")
    if cost > budget:
        st.error("Over budget. Drop a measure.")
    elif saved >= 300:
        st.success("Target met within budget.")
    else:
        st.info("Not there yet. Add measures within your budget.")
    st.caption("All savings and costs are EXAMPLE numbers, not benchmarks. Certificates and credits are reported separately, not netted off.")


# --------------------------------------------------------------------------- the courses
def _c(i, title, mins, icon, blurb, hook, lesson, act, checks, take, link, sources):
    return dict(id=f"c{i}", n=i, title=title, mins=mins, icon=icon, blurb=blurb, hook=hook, lesson=lesson, act=act, checks=checks, take=take, link=link, sources=sources)


GHGP = ("GHG Protocol Corporate Standard", "https://ghgprotocol.org/corporate-standard")
S2G = ("GHG Protocol Scope 2 Guidance", "https://ghgprotocol.org/scope-2-guidance")
S3G = ("GHG Protocol Scope 3 Standard", "https://ghgprotocol.org/standards/scope-3-standard")
GWPS = ("GHG Protocol GWP values (Aug 2024)", "https://ghgprotocol.org/sites/default/files/2024-08/Global-Warming-Potential-Values%20%28August%202024%29.pdf")
EPAHUB = ("US EPA GHG Emission Factors Hub 2025", "https://www.epa.gov/system/files/documents/2025-01/ghg-emission-factors-hub-2025.pdf")

COURSES = [
    _c(1, "Carbon accounting basics", 6, "science", "Gases, CO2e and GWP.",
       "Two analysts count the same factory. One gets 10% less. Same fuel, same year. What changed?",
       ["Each greenhouse gas warms differently. CO2e restates every gas as the amount of CO2 with the same warming.",
        "GWP is the weight used for that. Methane is about 27 to 30 times CO2 over 100 years in AR6.",
        "AR5 and AR6 are two editions of the science. Pick one, say which, and keep it the same each year."],
       act_gases,
       [("What does CO2e mean?", ["All gases expressed as the CO2 with the same warming effect", "Only the CO2 from energy", "CO2 per employee"], 0,
         "CO2e converts every gas into one common unit."),
        ("Why can one inventory give different totals under AR5 and AR6?", ["The fuel burnt is different", "The two reports use different GWP values for some gases", "AR6 only counts Scope 1"], 1,
         "Only the GWP weights change, not the activity."),
        ("1 kg of methane over 100 years warms the planet ... 1 kg of CO2.", ["about the same as", "much more than", "less than"], 1,
         "AR6 gives about 27 to 30 times.")],
       "Always state the GWP edition you used.", (1, "in1", "Scope 1 page"), [GWPS, GHGP]),
    _c(2, "Setting your boundary", 6, "crop_free", "Which sites and entities count.",
       "You own 40% of a plant you run every day. Do its emissions go in your inventory?",
       ["Pick an organisational boundary: equity share, financial control or operational control.",
        "Equity share counts your ownership share. Control approaches count 100% of operations you control, and none of the rest.",
        "Write the choice down and use it every year. Changing it is a change you must explain."],
       act_boundary,
       [("Which approach counts emissions in proportion to ownership?", ["Operational control", "Equity share", "Financial control"], 1, "Equity share follows ownership."),
        ("What must you do after choosing an approach?", ["Use it every year and write it down", "Switch yearly to the lowest total", "Mix approaches site by site"], 0, "Consistency makes years comparable."),
        ("Under operational control you count 100% of a site when you ...", ["only own the land", "have the authority to introduce and carry out its operating policies", "buy its output"], 1,
         "That is the test for operational control.")],
       "Choose one approach, document it, keep it.", (0, None, "Start page"), [GHGP]),
    _c(3, "Scope 1, 2 and 3", 5, "category", "Sort real activities into scopes.",
       "A single office has a boiler, a power bill, staff flights and a bin. Which scope is each?",
       ["Scope 1: fuel you burn and gases you leak, from sources you own or control.",
        "Scope 2: electricity, steam, heat or cooling you buy.",
        "Scope 3: everything else in your value chain, in 15 categories."],
       act_sort,
       [("Which of these is Scope 2?", ["Staff flights", "Electricity bought for the office", "Fuel in your own van"], 1, "Bought electricity is Scope 2."),
        ("Fuel burnt in a boiler you own is ...", ["Scope 1", "Scope 2", "Scope 3"], 0, "You burn it on site."),
        ("Customers using the product you sell is ...", ["Scope 1", "Scope 2", "Scope 3"], 2, "It is a downstream Scope 3 category.")],
       "The scopes show where emissions come from. The app shows them side by side.", (1, "in1", "Scope 1 page"), [GHGP, S3G]),
    _c(4, "Activity data x emission factor", 6, "calculate", "The core formula, and the unit trap.",
       "A bill says 5,000 litres. A new analyst types 5,000 gallons. How wrong is the result?",
       ["Emissions = activity data x emission factor.",
        "Activity data is what you did (litres, kWh, miles). The factor is the emissions per unit of that activity.",
        "Check units first. Unit mix-ups are among the most common errors."],
       act_factor,
       [("Emissions equal ...", ["Emission factor + activity data", "Activity data x emission factor", "Spend / headcount"], 1, "Multiply, matching units."),
        ("The bill shows litres. You enter the same number as gallons. The result is ...", ["about 3.8 times too high", "about right", "too low"], 0, "A US gallon is about 3.785 litres."),
        ("One site is ten times its neighbour. Look first at ...", ["the units and data entry", "the GWP edition", "deleting the site"], 0, "Typing and unit errors are the usual cause.")],
       "Match units, keep the bill, and read the factor source.", (1, "quick", "Quick try"), [EPAHUB, GHGP]),
    _c(5, "Scope 2: location vs market", 7, "electric_bolt", "Two answers for the same power.",
       "Two firms use the same electricity. One reports less after buying certificates. Is that fair?",
       ["Location-based uses the average emissions of the grid where you use power.",
        "Market-based reflects your contracts and certificates, and the residual mix for the rest where available.",
        "Report both. They are two ways of counting the same electricity, so never add them."],
       act_scope2,
       [("Location-based Scope 2 uses ...", ["your contract choices", "the average emissions of the local grid", "the fuel you burn"], 1, "It reflects the grid itself."),
        ("Market-based Scope 2 reflects ...", ["your contracts and certificates", "only the grid average", "only your fuel"], 0, "It shows your purchasing choices."),
        ("Can you add the two totals together?", ["No, they are two ways of counting the same electricity", "Yes, always", "Only when equal"], 0, "Adding them counts the electricity twice.")],
       "Always show both methods side by side.", (2, "in2", "Scope 2 page"), [S2G]),
    _c(6, "Screening Scope 3", 7, "fact_check", "Which of the 15 categories is which.",
       "A company has to sort its whole value chain into 15 boxes. Where does each part go?",
       ["There are 15 categories: 8 upstream and 7 downstream of your own operations.",
        "Screen all 15. Record why each excluded one is excluded.",
        "Start with the big, easy ones, then improve data quality over time."],
       act_s3match,
       [("How many Scope 3 categories are there?", ["8", "15", "12"], 1, "Fifteen categories."),
        ("If you exclude a category you should ...", ["record the reason", "hide it", "assign it to Scope 2"], 0, "The standard asks you to explain exclusions."),
        ("A carrier you hire ships your goods to customers. The GHG Protocol puts third-party transport you pay for in ...", ["Category 4: upstream transportation and distribution", "Category 9", "Category 6"], 0,
         "Category 4 includes outbound transport you pay for. Category 9 covers transport you do not pay for.")],
       "Screen all 15, document your reasons.", (3, "s3_scr", "Scope 3 Screen"), [S3G]),
    _c(7, "Data quality and the method ladder", 6, "stacked_bar_chart", "Better data, better numbers.",
       "You can calculate freight emissions from dollars, from tonne-kilometres, or from the carrier's own figures. Which?",
       ["Supplier-specific data is usually best, then activity data with an average factor, then spend-based.",
        "Spend-based is quick and rough. Use it to find hotspots, then improve those lines.",
        "Every factor has a range. State the quality of your data."],
       act_ladder,
       [("Which method is usually the most accurate?", ["Spend-based", "Average-data", "Supplier-specific data"], 2, "It reflects the actual product or service."),
        ("Spend-based is best used ...", ["as a starting point to find hotspots", "as the final answer for every line", "never"], 0, "Then replace the big lines with better data."),
        ("A factor range of about -3% to +4% (natural gas CO2, IPCC) tells you ...", ["the factor is exact", "even good factors carry uncertainty", "ignore the range"], 1, "Uncertainty is normal, so disclose it.")],
       "Climb one rung a year for your biggest lines.", (3, "s3_buy", "Purchases page"), [S3G, ("2006 IPCC Guidelines, Vol. 2, Table 2.3", "https://www.ipcc-nggip.iges.or.jp/public/2006gl/")]),
    _c(8, "Base year and recalculation", 7, "history", "Emissions fell, but nothing changed at the plant.",
       "Reported emissions fall 6% and the plant did nothing. How?",
       ["The base year is the year you compare against. It needs a written recalculation policy.",
        "Factor updates, method changes, errors, acquisitions and disposals can change comparisons.",
        "Past a significance threshold you set, restate the base year with the new factor so years compare like with like."],
       act_baseyear,
       [("Emissions fall 6% only because a factor was updated. This is ...", ["a real cut", "a change in data or method, not a real cut", "a Scope 3 effect"], 1, "The plant did nothing."),
        ("To compare years fairly after a factor update you ...", ["leave the base year alone", "recalculate the base year with the same new factor", "delete the older years"], 1, "Like-for-like comparison."),
        ("Who sets the significance threshold for recalculation?", ["You, in your written base-year policy", "The factor publisher", "The auditor alone"], 0, "The GHG Protocol asks you to choose and disclose it.")],
       "Write the base-year policy before the factors change.", (5, "track", "Track years page"), [GHGP]),
    _c(9, "Frameworks and standards", 5, "verified", "Which rulebook does which job.",
       "A customer, an investor and a regulator each ask for your emissions. Do you do three inventories?",
       ["Standards tell you how to measure. Frameworks and laws tell you what to disclose, and by when.",
        "The GHG Protocol is the base method used by most of them.",
        "Rules and dates change. Confirm on the official source before you rely on them."],
       act_frameworks,
       [("Which one is a method for measuring emissions?", ["GHG Protocol Corporate Standard", "California SB 253", "CDP"], 0, "It defines how to count."),
        ("Which one validates science-based targets?", ["SBTi", "GHG Protocol", "eGRID"], 0, "SBTi checks targets."),
        ("About rules and deadlines ...", ["they never change", "they change, so check the official source", "they are the same everywhere"], 1, "Always verify before relying on them.")],
       "One careful inventory feeds many disclosures.", (5, "std", "Standards and data page"), [("CDP", "https://www.cdp.net"), ("Science Based Targets initiative", "https://sciencebasedtargets.org"), GHGP]),
    _c(10, "Targets and reduction plans", 7, "flag", "From a footprint to a plan.",
       "Your board wants 30% lower by 2030 on a limited budget. Where do you begin?",
       ["Measure first, find the biggest sources, then pick measures.",
        "A straight-line path cuts the same amount each year from the base year to the target year.",
        "Report certificates and credits separately. Do not subtract them from your totals."],
       act_targets,
       [("A straight-line path means ...", ["equal cuts each year from base year to target year", "cuts only in the last year", "no cuts"], 0, "Same step every year."),
        ("What comes first in a reduction plan?", ["find the biggest sources", "buy credits", "set the target date only"], 0, "Hotspots first."),
        ("Should carbon credits be subtracted from your Scope 1, 2 and 3 totals?", ["No, report them separately", "Yes, always", "Only for Scope 3"], 0, "The totals should show real emissions.")],
       "Hotspots first. Real cuts first. Credits separate.", (5, "plan", "Plan cuts page"), [GHGP, ("SBTi", "https://sciencebasedtargets.org")]),
]
BY_ID = {c["id"]: c for c in COURSES}


# --------------------------------------------------------------------------- course view
def _close() -> None:
    st.session_state["crs_open"] = None


def _open(cid: str) -> None:
    st.session_state["crs_open"] = cid
    st.session_state["crs_stage"] = 0


def _step(d: int) -> None:
    st.session_state["crs_stage"] = max(0, min(len(STAGES) - 1, st.session_state.get("crs_stage", 0) + d))


def _grade(c: dict) -> None:
    right = 0
    out = []
    for i, (q, opts, ans, why) in enumerate(c["checks"]):
        pick = st.session_state.get(f"ck_{c['id']}_{i}")
        ok = pick == opts[ans]
        right += ok
        out.append((ok, q, opts[ans], why))
    st.session_state[f"crs_res_{c['id']}"] = (right, out)
    if right >= PASS_MARK:
        _done()[c["id"]] = True


def _course(c: dict, D) -> None:
    stage = st.session_state.get("crs_stage", 0)
    st.button("← All courses", key="crs_close", on_click=_close)
    st.markdown(f"### {c['n']}. {c['title']}")
    st.progress((stage + 1) / len(STAGES), text=f"Step {stage + 1} of {len(STAGES)}: {STAGES[stage]}  ·  about {c['mins']} minutes")
    if stage == 0:
        st.markdown(f"> **{c['hook']}**")
        st.caption("Read the story, then press Next.")
    elif stage == 1:
        for b in c["lesson"]:
            st.markdown(f"- {b}")
    elif stage == 2:
        c["act"](D)
    elif stage == 3:
        st.markdown(f"Answer all three. {PASS_MARK} right marks the course complete.")
        for i, (q, opts, _, _) in enumerate(c["checks"]):
            _q(c["id"], i, q, opts)
        st.button("Check answers", key=f"crs_grade_{c['id']}", on_click=_grade, args=(c,))
        res = st.session_state.get(f"crs_res_{c['id']}")
        if res:
            right, out = res
            (st.success if right >= PASS_MARK else st.warning)(f"{right} of 3 right." + (" Course complete." if right >= PASS_MARK else " Review the Learn step and try again."))
            for ok, q, a, why in out:
                st.markdown(f"{'✅' if ok else '❌'} {q} **{a}.** {why}")
    else:
        st.success(c["take"])
        if _done().get(c["id"]):
            st.markdown("✅ Completed.")
        else:
            st.warning("Pass the check (step 4) to mark this course complete.")
        step, sid, label = c["link"]
        if sid:
            st.button(f"Try it in the app: {label}", key="crs_goapp", on_click=nav._go_sub, args=(step, sid))
        else:
            st.button(f"Try it in the app: {label}", key="crs_goapp", on_click=nav._go_step, args=(step,))
        st.markdown("**Sources:** " + "; ".join(f"[{n}]({u})" for n, u in c["sources"]))
    a, b = st.columns(2)
    a.button("Back", key="crs_back", on_click=_step, args=(-1,), disabled=stage == 0)
    b.button("Next", key="crs_next", on_click=_step, args=(1,), disabled=stage == len(STAGES) - 1)


# --------------------------------------------------------------------------- page
def render(D) -> None:
    st.subheader("Micro-courses")
    open_id = st.session_state.get("crs_open")
    if open_id in BY_ID:
        _course(BY_ID[open_id], D)
        return
    done = _done()
    n = sum(1 for c in COURSES if done.get(c["id"]))
    st.write("Ten short, hands-on lessons. About 5 to 7 minutes each: a story, a few key points, something to try, a three-question check.")
    st.progress(n / len(COURSES), text=f"{n} of {len(COURSES)} courses complete")
    with st.expander("Save or restore your progress"):
        st.write("There are no accounts. Copy this code and paste it back next time.")
        st.code(code_of(done), language=None)
        st.text_input("Paste a progress code", key="crs_code_in")
        st.button("Restore", key="crs_restore", on_click=_restore)
        if st.session_state.get("crs_code_msg"):
            st.caption(st.session_state["crs_code_msg"])
    for row in range(0, len(COURSES), 2):
        cols = st.columns(2)
        for col, c in zip(cols, COURSES[row:row + 2]):
            with col.container(border=True):
                st.markdown(f"**{c['n']}. {c['title']}** {'✅' if done.get(c['id']) else ''}")
                st.caption(f"{c['blurb']} · {c['mins']} min")
                col.button("Review" if done.get(c["id"]) else "Start", key=f"crs_open_{c['id']}", on_click=_open, args=(c["id"],), use_container_width=True)
