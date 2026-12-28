"""About page: what is covered now, improvement opportunities and limitations, next phases, developer."""
from __future__ import annotations

import base64
import pathlib

import streamlit as st

import calc

NEXT = [
    ("Phase A: more countries", "Add official country factor tables one at a time with the Country factors loader (grid, fuels, freight, waste, travel). Start with the countries you use most.",
     "Needs official factor files from each country."),
    ("Phase B: better data quality", "Grow supplier-specific data for the biggest purchases, add numeric uncertainty ranges when a free source publishes them, and add more checks between scopes.",
     "Uncertainty ranges depend on free published sources."),
    ("Phase C: sector depth", "Sector packs beyond category ticking: data centres, buildings, agriculture and food, transport and logistics, each with its own guidance and checks.",
     "Some sectors need methods outside the GHG Protocol core (for example land use)."),
    ("Phase D: reporting outputs", "Disclosure tables laid out for ESRS E1, ISSB IFRS S2, CDP and California SB 253, checked against the current text of each.",
     "Rules change often. Each output will carry a verification note."),
    ("Phase E: save and share", "Saved inventories, several users, comments and a change log, so a team can work on one inventory.",
     "Needs a database and sign-in."),
    ("Phase F: assurance workflow", "Reviewer view, locked versions and sign-off trail on top of the assurance pack.",
     "Builds on Phase E."),
    ("Phase G: product footprints and LCA", "Move the product footprint from a simple cradle-to-grave tool towards an ISO 14067 style calculation with better material data.",
     "Free material-level datasets are limited."),
    ("Phase H: water, waste and circular economy", "Connect the regulatory register's water, waste and circular-economy topics to calculators and disclosures.",
     "Planned after the emissions work is stable."),
]


def status_counts(D, s3) -> dict:
    cw = calc.countries_with_data(D)
    return {"countries": len(cw), "fuels": len(D.fuels), "grid": len(D.grid), "s3_factors": len(s3.factors), "standards": len(D.standards),
            "frameworks": len(s3.frameworks)}


def dev_card(creator: str, linkedin: str) -> None:
    """Developer card shared by the Start and About pages."""
    img = base64.b64encode((pathlib.Path(__file__).parent / "assets" / "developer.jpg").read_bytes()).decode()
    li = f'<a class="li" href="{linkedin}" target="_blank">Connect on LinkedIn</a>' if linkedin else ""
    st.markdown("### About the developer")
    st.markdown(f'''<div class="devcard"><img src="data:image/jpeg;base64,{img}" alt="{creator}"/>
<div><div class="k">DEVELOPED BY</div><div class="n">{creator}</div>
<div class="r">&#127891; MSc in Sustainability Studies (2027), Texas State University</div>
<div class="r">&#128187; BSc in Computer Science and Engineering, IUT, OIC.</div>
<div class="r">&#128188; 9+ years of experience in EHS, Sustainability, Supply Chain and Lean operations at multinational organizations.</div>
<div class="r">&#127942; Phi Kappa Phi and Alpha Chi Honor Societies; Graduate Merit Scholarship &amp; OIC Scholarship Recipient</div>
<div class="r"><b>Research Focus:</b> Sustainability Challenges with Data Center Development in USA.</div>
{li}</div></div>''', unsafe_allow_html=True)
    st.caption("Code on GitHub: github.com/fahimahmed-001/GHG-Calculator-")


def render(D, s3, creator: str, linkedin: str) -> None:
    c = status_counts(D, s3)
    st.subheader("About this calculator")
    st.write("A free, open calculator for Scope 1, Scope 2 and Scope 3 greenhouse gas emissions. Every number shows its factor, its source and the standards it supports. "
             "It is a working tool and an evidence file builder. It is not assured, verified or legal advice.")

    st.markdown("### What it covers today")
    a, b, d, e = st.columns(4)
    a.metric("Countries with grid factors", c["countries"])
    b.metric("Fuel factor rows", c["fuels"])
    d.metric("Scope 3 factors", f"{c['s3_factors']:,}")
    e.metric("Standards mapped", c["standards"])
    st.markdown("""
- **Scope 1:** fuels, vehicles, refrigerants and other gases, with AR5 or AR6 warming values.
- **Scope 2:** location-based and market-based electricity, plus steam and heat, with certificates and supplier rates.
- **Scope 3:** all 15 categories screened. Calculated with average-data factors (US EPA, UK DESNZ, Australia NGA), spend-based factors (USEEIO), supplier data and your own data. Bulk upload, supplier requests, a target tracker, a product footprint tool and an industry starter pack are included.
- **Reporting frameworks:** GHG Protocol, IFRS S2, ESRS, GRI, CDP, SBTi and California SB 253, with a checklist for each.
- **Outputs:** Word report, Excel export, audit trail and an assurance pack.
""")

    st.markdown("### Improvement opportunities and limitations")
    o1, o2 = st.columns(2)
    with o1:
        st.markdown("**Improvement opportunities**")
        st.markdown("""
- Country-specific Scope 3 factors exist for the US, UK, Australia and hotel stays. Other countries use labelled stand-ins until their official tables are loaded.
- Many countries have grid electricity only. Fuel, freight and waste factors for them are the next gap.
- Numeric uncertainty ranges are not shown for Scope 3, because the free sources publish none.
- Industry packs tick categories only. They do not yet change the guidance or checks by sector.
- Inputs live in your browser session. Saving, sharing and multi-user work are not built yet.
- The mobile layout has not been tested on many real phones.
""")
    with o2:
        st.markdown("**Limitations to know**")
        st.markdown("""
- **Not assured or verified.** Results are only as good as your activity data. Keep bills and meter records.
- **Process and waste-water emissions** are not included. **PFCs from industrial processes** (aluminium smelting, chip making) are not included. Only PFC leaks entered as a mass are.
- **Ozone-depleting refrigerants** (CFCs, HCFCs such as R-22) are shown on their own line and are not added to Scope 1.
- **Vehicle CH4 and N2O** by distance use table factors for gasoline vehicles, model years 2015 to 2022. Diesel and alternative-fuel vehicles need your own factors.
- **Spend-based Scope 3** uses US supply-chain factors moved to 2024 dollars. It is a rough first answer, and the app flags it as such.
- **Biogenic CO2 and land use:** biogenic CO2 is reported separately. Agricultural land and removals are outside this tool.
- **Countries:** Canada has grid and fuels. The EU has grid (EEA 2023), fuels and an AIB residual mix. Australia uses NGA 2026. The UK uses DESNZ 2026. Singapore and about 170 other countries have grid electricity only (Ember for most, which includes upstream and construction emissions). Per-kilometre EU vehicle factors are not loaded.
- **Natural gas:** factors assume US standard cubic feet. Converting from cubic metres does not adjust for gas reference temperature.
- **Equivalents and what-if** are simple illustrations, not forecasts.
- **Standards and laws change.** The Standards page says what was verified. Check the source before you file.
""")
    st.caption("Factors checked against the published sources on 27 December 2026. EPA Hub 2025 is the latest version EPA lists. eGRID2023 is the latest data year on the EPA summary page.")

    st.markdown("### How it was built")
    st.write("TraceCO2e is a data-driven Python app. Every number comes from a published factor stored in a plain file, so the code does the maths and the data carries the evidence.")
    st.markdown("""
| Layer | What was used | What it does here |
|---|---|---|
| **Language and app** | Python 3 and Streamlit | The calculation engine and every page, tab and button |
| **Data** | About 18 CSV files, read with pandas | Emission factors, warming values, standards map and country data, each row with its source, table and link |
| **Calculation** | Plain Python modules, one per scope and feature | Scope 1, 2 and 3 engines, bulk upload, supplier requests, target tracker, product footprint and consistency checks |
| **Reports and files** | openpyxl, python-docx, Pillow | Excel exports and assurance pack, Word reports, shareable picture cards |
| **Charts and visuals** | Streamlit and Altair charts, inline SVG, custom HTML and CSS | The animated banner, scope colours, donut chart, progress bar and mobile menu |
| **Quality checks** | pytest and Streamlit AppTest (180+ automated tests) | Checks calculations, units, data files and page behaviour on every change |
| **Automation** | Git, GitHub and GitHub Actions | Version history and an automatic test run on every push |
| **Hosting** | Streamlit Community Cloud | Free public hosting that redeploys from GitHub |
| **Development approach** | AI-assisted coding with Anthropic's Claude, directed and reviewed by the developer | Faster building, while factors are entered only from published sources and then tested |
""")
    st.markdown("### Improvement plan: next phases")
    st.caption("A plan, not a promise. Order and scope may change with feedback.")
    for title, what, dep in NEXT:
        with st.expander(title):
            st.write(what)
            st.caption(f"Depends on: {dep}")

    dev_card(creator, linkedin)
