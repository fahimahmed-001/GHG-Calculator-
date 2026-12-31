# TraceCO2e

**Free carbon accounting, tracing and reporting tool for Scope 1, 2 and 3.** 200+ countries · 1,800+ emission factors · 40+ standards mapped

**[Open the live calculator](https://calculate-ghg.streamlit.app/)** · [User manual](docs/USER_MANUAL.md)


A free, open-source calculator for greenhouse gas (GHG) emissions from **fuel burned (Scope 1)**, **refrigerant leaks (Scope 1)** and **purchased electricity, steam and heat (Scope 2)**.

Every result shows the **emission factor, its source and the standards** it supports. Every factor lives in a plain CSV file with a link to where it came from, so anyone can check it.

> **Status:** Version 0.1. Scope 1 and Scope 2 only. Not assured or verified. Read [What it does not do](#what-it-does-not-do) before you rely on a number.

## What you can do with it

**New to this? Start with the [User Manual](docs/USER_MANUAL.md)** (written for beginners, with practice problems).

- Enter fuel, vehicle fuel, refrigerant, electricity and steam amounts in simple tables.
- Pick AR5 or AR6 global warming potential (GWP) values.
- Get Scope 1, Scope 2 location-based and Scope 2 market-based results in tonnes CO2e, by gas and by category.
- Use US grid regions (eGRID) or Canadian provinces for electricity.
- Download an Excel record (inputs, factors used, results, standards, sources) that an auditor can follow.
- Try one number in **Quick calc**, test ideas with **What-if** sliders, and open **Show the math** on any result line.
- Learn as you go: step 7 has the basics (tips, glossary, quiz) and ten interactive micro-courses with a progress code to pick up later.
- See a plain-language **disclosure check** against GRI 305, IFRS S2 and ESRS E1-6.

**New tabs:** **Plan** (reduction levers with tonnes saved and cost per tonne), **Track and targets** (several years, base year, on/off-track line),
**Sites and upload** (many sites in different countries, CSV or Excel upload, sector templates), **Compare and map** (same kWh in different grids, world map),
**Report** (Word report pack, disclosure data sheet, uncertainty range, equivalents, JSON audit trail). Also a refrigerant top-up helper on the Scope 1 tab.

Not built, because no verified source was available: hourly or monthly grid factors, transmission and distribution losses, process-emission factors,
country-specific heat factors outside the EU, UK and US, CDP and ISSB table layouts.

## How it works

```
data/*.csv  ->  calc.py  ->  app.py (screen)  ->  export.py (Excel)
 factors,        maths         Streamlit
 GWPs, units,
 standards
```

1. **Emissions = activity amount x emission factor**, calculated gas by gas (CO2, CH4, N2O).
2. Each gas is converted to CO2e with the GWP version you choose.
3. No factor is typed into the code. If a factor is blank, the calculator refuses to calculate that line.
4. Units are converted with `data/unit_conversions.csv` (each conversion has a source).

## Standards connected

| Where it appears | Standard |
|---|---|
| Method for Scope 1 and 2 | GHG Protocol Corporate Standard (2004) |
| Location-based and market-based Scope 2 | GHG Protocol Scope 2 Guidance (2015) |
| GWP values | GHG Protocol GWP table (August 2024), from IPCC AR5 and AR6 |
| US fuel and steam factors | EPA GHG Emission Factors Hub 2025, based on 40 CFR Part 98 |
| US electricity factors | EPA eGRID2023 |
| Canadian electricity factors | Environment and Climate Change Canada, National Inventory Report 2025, Annex 13 |
| Reporting frameworks | GRI 305, IFRS S2, ESRS E1, ISO 14064-1, California SB 253, CSDS 2, CDP, SBTi |

The full list, with plain-language meanings and a **verification note** for each line, is in [`data/standards_map.csv`](data/standards_map.csv) and on the Standards tab. Where a clause number has not been checked against the source, the file says so.

## Run it on your computer

You need Python 3.10 or newer.

```bash
git clone https://github.com/fahimahmed-001/GHG-Calculator-.git
cd GHG-Calculator-
pip install -r requirements.txt
streamlit run app.py
```

Run the tests:

```bash
pip install -r requirements-dev.txt
pytest
```

## Publish it on GitHub and the web

GitHub Pages cannot run Python, so use **Streamlit Community Cloud** (free) to host the app and GitHub to hold the code.

1. Create a new public repository on GitHub named `ghg-calculator`.
2. Upload these files (or run `git init`, `git add .`, `git commit`, `git remote add origin ...`, `git push`).
3. Go to <https://share.streamlit.io>, sign in with GitHub, choose **Create app**, pick the repository, branch `main` and file `app.py`, then deploy.
4. Copy the app link into this README and into your GitHub profile. This project's live app: <https://calculate-ghg.streamlit.app/>.
5. In the repository **Settings > Pages / About**, add topics such as `ghg-protocol`, `scope-1`, `scope-2`, `emissions`, `sustainability`, `streamlit`.

The tests also run on every push through `.github/workflows/tests.yml`.

## Update the factors each year

Factors change every year. To update:

1. Download the new EPA Hub, eGRID or NIR release.
2. Edit the matching CSV in `data/` (keep the `source`, `source_table` and `source_url` columns up to date).
3. Run `pytest`. The tests check that every row has a source and that US grid CO2e values match EPA's published numbers within 0.1%.
4. Update the date in the About tab of `app.py`.

Data files:

| File | Content |
|---|---|
| `fuel_factors.csv` | Fuels: heat content, CO2, CH4, N2O (EPA Hub Tables 1 and 2) |
| `purchased_energy_factors.csv` | Purchased steam and heat (EPA Hub Table 7) |
| `grid_electricity_factors.csv` | US eGRID subregions and Canadian provinces |
| `gwp_values.csv` | GWP values for AR5 and AR6, refrigerants and blends |
| `unit_conversions.csv` | Unit conversions with sources |
| `standards_map.csv` | Standards, references, plain meanings, verification notes |
| `scope3_factors.csv` | Scope 3 average-data factors (EPA Hub, UK DESNZ) |
| `scope3_spend_factors.csv` | USEEIO v1.4 spend-based factors per 2024 US dollar |
| `scope3_categories.csv` | The 15 Scope 3 categories in plain words |
| `scope3_sector_relevance.csv` | Which Scope 3 categories CDP lists as relevant per sector (starter packs on the Screen page; a starting point only) |
| `scope3_frameworks.csv` | What each reporting framework (GHG Protocol, IFRS S2, ESRS, GRI, CDP, SBTi, California SB 253) expects for Scope 3, with source and how far it was verified |
| `price_index.csv` | US CPI-U annual averages (BLS) to move spend to 2024 dollars |
| `grid_loss_rates.csv` | Electricity transmission and distribution losses by country (World Bank) |

## What it does not do

- **Scope 3 is partial and free-data only.** Categories 3, 4, 5, 6, 7, 9 and 12 use published average factors (US EPA Hub 2025 Tables 8 to 10, UK DESNZ 2026, World Bank grid-loss rates). Categories 1 and 2 use US supply-chain spend factors (USEEIO v1.4, 2024 dollars). Categories 8, 10, 11, 13, 14 and 15 need your own factor and its source. Factors for your country come first (US, UK, Australia and hotel stays by country are loaded). Where none is loaded, UK or US international-norm factors are used and every such line is labelled "stand-in". No paid database (such as ecoinvent) is used. Spend is moved to 2024 dollars with the US CPI-U annual average for each year 2016 to 2025 (2025 is an 11-month average because BLS did not collect October 2025); later years are refused. No numeric Scope 3 uncertainty range is shown because the free sources publish none.
- **Vehicle CH4 and N2O** are calculated from miles driven (EPA Hub 2025, Table 3). The table covers gasoline vehicles, model years 2015 to 2022. Diesel and alternative-fuel vehicles need your own factors (Hub Table 4 is not loaded). Check a few values against the EPA PDF before you rely on them.
- **Ozone-depleting refrigerants** (CFCs and HCFCs such as R-22) can be entered. They are shown on their own line and are not added to Scope 1. **PFC leaks** entered as a mass count in Scope 1. PFCs from industrial processes are not included.
- **Process emissions** and waste-water emissions are not included.
- **Canada:** grid electricity only. The Canadian values are generation intensity in CO2e, marked preliminary in the source, and are not recalculated when you change the GWP version. Canadian fuel factors come from the ECCC Emission Factors and Reference Values document (2025 tables).
- **R-410A, R-404A and R-407C under AR6** are calculated by this project from the standard blend mix because the GHG Protocol table does not list blends. AR5 blend values are EPA's own. Check your supplier's data sheet.
- **Market-based Scope 2** counts certificates as zero only because you tell it to. You must check them against the Scope 2 Quality Criteria. If you give no residual mix rate, the location-based factor is used for the rest and the line is flagged.
- **Natural gas:** converting from cubic metres to standard cubic feet is a pure volume conversion and does not adjust for gas reference temperature.
- The standards table is a guide, not legal advice. Deadlines and thresholds change: confirm them in the official text.

## Roadmap

1. More country-specific Scope 3 factors (add them with the Country factors loader once you have the official table)
2. Vehicle CH4 and N2O by distance
3. Consumption-based Canadian grid factors
4. UK and EU factors
5. Base-year recalculation and year-on-year comparison

## Sources

- US EPA, [GHG Emission Factors Hub](https://www.epa.gov/climateleadership/ghg-emission-factors-hub) (2025 version, January 2025)
- US EPA, [eGRID](https://www.epa.gov/egrid/summary-data) (eGRID2023, Revision 2, June 2025)
- Environment and Climate Change Canada, [National Inventory Report 1990-2023](https://unfccc.int/sites/default/files/resource/2025NIR%20-%20Part%203.pdf) (2025 edition), Part 3, Annex 13
- GHG Protocol, [Global Warming Potential Values](https://ghgprotocol.org/sites/default/files/2024-08/Global-Warming-Potential-Values%20%28August%202024%29.pdf) (August 2024)
- GHG Protocol, Corporate Accounting and Reporting Standard (revised edition) and Scope 2 Guidance (2015)

The emission factors are published facts from these sources. Check each source's own terms before you redistribute their documents.

## Disclaimer

This tool is a calculation aid. It has not been assured, verified or reviewed by a regulator, and it does not by itself show that you meet any reporting rule. Keep your bills, meter readings and records. You are responsible for the numbers you publish.

## Licence

MIT. See [LICENSE](LICENSE).


## Scope 3 tools (added)

Layout: Start, Scope 1, Scope 2, Scope 3, Results, Do more. Each scope has its own colour, a live total, a framework badge and chips that jump to the fix.
Scope 3 pages: Screen (with industry starter packs), Bulk upload (Excel/CSV with row-by-row checks), Supplier requests (export a questionnaire, import replies as supplier-specific lines),
Target tracker (SBTi 40% and 67% self-checks, base-year like-for-like and recalculation flag), Country factors (checks an official factor table), Product footprint (bill of materials, making, freight, packaging, use, end of life, per unit; adds Categories 11 and 12),
Improve and act (hotspots and what-if). Biogenic CO2 is reported separately. Report tab: Word report, audit trail (JSON) and an Excel assurance pack (evidence file, not assurance).
