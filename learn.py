"""Learn page: operational how-to, industry knowledge and standards knowledge. Qualitative; numbers come from the app's own sourced data files."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import sector3

STEPS = [
    ("1. Set the boundary", "Decide which sites, vehicles and legal entities are in. The GHG Protocol allows three consolidation approaches: operational control, financial control or equity share. Pick one, write it down, and keep it the same every year."),
    ("2. Pick the year and the base year", "Choose a 12-month reporting period. The base year is the year you compare later years against. Choose one with good data, and write down your policy for when you will recalculate it."),
    ("3. Collect activity data", "Fuel: purchase records or delivery notes (litres, kg, m3, kWh). Electricity and heat: utility bills or meter reads (kWh). Refrigerants: service records of gas added. Company vehicles: fuel cards or odometer miles. Keep the file you used, because an auditor will ask."),
    ("4. Match each item to a factor", "Use a factor for your country and year where one exists. The app shows the source, table and link for each factor. Where only a stand-in is available, the app labels it."),
    ("5. Calculate and check", "Activity times factor gives the emissions. Compare with last year, with similar sites, and with your own sense of scale. A site that is ten times its neighbour deserves a second look."),
    ("6. Screen Scope 3", "Go through all 15 categories and decide which are relevant. Record the reason for every exclusion. Start with the categories that are large and easy (purchases, travel, freight, waste), and improve data quality over time."),
    ("7. Report and keep the evidence", "Report Scope 1, Scope 2 (both ways) and Scope 3 separately. Keep the activity data, the factor sources and the calculation file. The assurance pack in the Report tab collects this for a reviewer."),
    ("8. Improve next year", "Replace spend-based lines with supplier data for the biggest items, fill gaps, and write down what changed so the base year can be restated if needed."),
]

MISTAKES = [
    "Mixing units (gallons against litres, MWh against kWh). The app converts for you, but check the unit you picked.",
    "Adding Scope 2 location-based and market-based together. They are two ways of counting the same electricity.",
    "Counting the same thing twice, for example fuel in Scope 1 and again in Category 3, or a supplier's data and the spend-based line for the same purchase.",
    "Using a factor from the wrong country or year without saying so.",
    "Leaving out a Scope 3 category without writing the reason.",
    "Changing the method between years and comparing the results as if nothing changed.",
    "Netting off carbon credits or certificates against the total. Report them separately.",
]

INDUSTRY = {
    "Manufacturing": {"s1": "Boilers, furnaces, process heat, on-site generators, company vehicles, refrigerant leaks. Process emissions (for example from chemical reactions) may also fall here and need their own method.",
                      "s2": "Grid electricity for machines, compressed air, lighting and cooling. Often the largest Scope 2 item.",
                      "s3": "Purchased materials (Category 1) and use of sold products (Category 11) are usually the largest. Also inbound and outbound freight, waste, and business travel.",
                      "tip": "Use the Product footprint page to see per-unit hotspots, and ask your biggest material suppliers for their own footprints."},
    "Offices and services": {"s1": "Gas heating, company cars, refrigerant in air conditioning.",
                             "s2": "Electricity for offices and IT. Steam or district heat or cooling where the building supplies it.",
                             "s3": "Purchased goods and services (Category 1), business travel, employee commuting, and waste. Cloud and IT services sit in Category 1.",
                             "tip": "Spend-based factors (USEEIO) give a quick first answer for purchases. Travel and commuting are easy to improve with real distances."},
    "Food, beverage and agriculture": {"s1": "Diesel in farm machinery, boilers, refrigerant leaks in cold storage. Land-use and livestock emissions need sector-specific methods that this app does not include.",
                                       "s2": "Electricity for cold chain, processing and packaging lines.",
                                       "s3": "Purchased agricultural inputs and raw materials (Category 1) dominate for most processors. Transport and distribution, packaging waste and downstream cooking or refrigeration may also matter.",
                                       "tip": "Agricultural land and removals are outside this tool. Treat Category 1 raw-material numbers as rough unless suppliers give data."},
    "Construction and real estate": {"s1": "Site generators, plant and vehicles, refrigerants in buildings you control.",
                                     "s2": "Electricity and heat for buildings you operate.",
                                     "s3": "Purchased materials and subcontractors (Category 1 and 2), the use phase of buildings you sell (Category 11), and tenant energy where you lease out space (Category 13).",
                                     "tip": "Categories 11 and 13 need your own factors and sources. The app labels them user-supplied."},
    "Transport and logistics": {"s1": "Fuel in your own vehicles, ships, aircraft and depots.",
                                "s2": "Electricity for depots, warehouses and electric vehicle charging.",
                                "s3": "Fuel-and-energy-related upstream (Category 3), subcontracted transport (Category 4), purchased vehicles (Category 2).",
                                "tip": "Convert fuel to emissions in Scope 1 first. Do not put the same fuel in Category 3, which is only the upstream part."},
    "Energy and utilities": {"s1": "Combustion at power plants and boilers, fugitive methane, SF6 in switchgear.",
                             "s2": "Electricity used by your own operations.",
                             "s3": "Use of sold products (Category 11), fuel purchased for resale and investments (Category 15) can be very large and need specialist methods.",
                             "tip": "SF6 leaks go on the Fuel and leaks page. Large Category 11 and 15 numbers need your own data."},
    "Data centres and IT": {"s1": "Backup generators, refrigerants in cooling.",
                            "s2": "Grid electricity is the dominant item. Report location-based and market-based.",
                            "s3": "Purchased equipment (Category 2), upstream energy (Category 3), and water and waste.",
                            "tip": "Market-based Scope 2 depends on contracts and certificates. Use the Electricity page's market-based inputs and keep the documents."},
}

STD_NOTES = {
    "GHG Protocol Corporate Standard": "The base rulebook: scopes, boundaries, base years, and what to report. Almost every other framework builds on it.",
    "GHG Protocol Scope 2 Guidance": "Requires reporting Scope 2 both ways (location-based and market-based) and sets quality criteria for contracts and certificates.",
    "GHG Protocol Scope 3 Standard": "Defines the 15 categories and asks you to report which you included, which you excluded and why.",
}


def render(D, s3, frameworks_df: pd.DataFrame | None, glossary: dict, quiz: list) -> None:
    st.subheader("Learn")
    t1, t2, t3, t4 = st.tabs(["How to do it", "By industry", "By standard", "Words and quiz"])
    with t1:
        st.markdown("#### A footprint in eight steps")
        for title, body in STEPS:
            with st.expander(title):
                st.write(body)
        st.markdown("#### Common mistakes")
        for m in MISTAKES:
            st.markdown(f"- {m}")
        st.markdown("#### Records to keep for an auditor")
        st.markdown("- The activity data file (bills, fuel logs, meter reads) for each line\n- The factor, its source and link (the app shows these on every line)\n"
                    "- Your boundary and base-year policy\n- The reason for every excluded Scope 3 category\n- The assurance pack and audit trail from the Report tab")
    with t2:
        st.markdown("#### What matters most in your industry")
        pick = st.selectbox("Industry", list(INDUSTRY), key="learn_ind")
        d = INDUSTRY[pick]
        a, b, c = st.columns(3)
        a.markdown(f"**Scope 1**\n\n{d['s1']}")
        b.markdown(f"**Scope 2**\n\n{d['s2']}")
        c.markdown(f"**Scope 3**\n\n{d['s3']}")
        st.info(d["tip"])
        st.caption("This text is a plain-language guide, not a rule. Every business is different.")
        st.markdown("#### Scope 3 categories CDP lists as relevant, by sector")
        packs = sector3.load_packs()
        st.dataframe(pd.DataFrame([{"Sector": p["label"], "Categories": ", ".join(str(c) for c in p["cats"])} for p in packs]), hide_index=True, width="stretch")
        st.caption("Source: CDP Technical Note, Relevance of Scope 3 Categories by Sector. You can apply a pack on the Scope 3 Screen page.")
    with t3:
        st.markdown("#### Which rulebook for which job")
        st.write("Standards tell you how to measure. Frameworks and laws tell you what to disclose and by when. This app follows the GHG Protocol for the method, and shows what each framework expects.")
        for k, v in STD_NOTES.items():
            st.markdown(f"- **{k}.** {v}")
        if frameworks_df is not None and len(frameworks_df):
            st.markdown("#### What each framework expects for Scope 3")
            st.dataframe(frameworks_df, hide_index=True, width="stretch")
        st.markdown("#### Reading the Standards page")
        st.write("The Standards page lists every standard that touches a calculation line, what it covers in plain language, and a Verification note that says what was checked against the source and what you must check yourself. Deadlines and thresholds change often, so open the source before you file.")
    with t4:
        st.markdown("#### Glossary")
        q = st.text_input("Search a word", placeholder="for example: scope, GWP, REC", key="gloss_q")
        shown = {t: d for t, d in glossary.items() if q.lower() in (t + " " + d).lower()}
        if not shown:
            st.caption("No match. Try another word.")
        for term, desc in shown.items():
            with st.expander(term):
                st.write(desc)
        st.markdown("#### Test yourself")
        answers = [st.radio(f"{i + 1}. {qq}", opts, index=None, key=f"quiz{i}") for i, (qq, opts, right, why) in enumerate(quiz)]
        if st.button("Check my answers"):
            if any(a is None for a in answers):
                st.warning("Answer all the questions first.")
            else:
                score = sum(a == q_[2] for a, q_ in zip(answers, quiz))
                (st.success if score == len(quiz) else st.info)(f"You got {score} out of {len(quiz)}.")
                for i, (a, q_) in enumerate(zip(answers, quiz)):
                    st.markdown(f"{'✅' if a == q_[2] else '❌'} **{i + 1}.** {q_[3]}")
    st.caption("A full step-by-step guide is in docs/USER_MANUAL.md in the project.")
