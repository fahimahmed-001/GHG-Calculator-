# TraceCO2e: User Manual

**For anyone starting from zero. No science or maths background needed.**

---

## 1. What is this?

This tool counts how much **greenhouse gas** a school, shop, club or company puts into the air. It gives one number in **tonnes of CO2e**.

You type in things you can find on bills (fuel, electricity). The tool does the maths and shows its working, so you can always see where a number came from.

## 2. The big idea in one minute

**Greenhouse gases trap heat.** More of them in the air means a warmer planet.

There is more than one such gas. Carbon dioxide (CO2) is the most common. Methane (CH4) and refrigerant gases are also important, and they trap much more heat per kilogram.

**CO2e is like a currency converter.** It turns every gas into "the amount of CO2 that would warm the planet the same". Then you can add them up in one unit.

> Example: 1 kg of one refrigerant gas (HFC-134a) counts as 1,530 kg CO2e using the AR6 warming values.

**Emissions are sorted into scopes:**

| Scope | In plain words | Examples | In this tool? |
|---|---|---|---|
| **Scope 1** | What you burn or leak yourself | Gas boiler, company van, air-conditioning leak | Yes |
| **Scope 2** | What you buy | Electricity, steam, heat | Yes |
| **Scope 3** | Everything else | Things you buy, business flights, products you sell | No |

**The only formula you need:**

> **Emissions = amount you used × emission factor**

An **emission factor** says how much gas comes out for each unit used. For example, burning 1 gallon of gasoline releases 8.78 kg of CO2. The tool already has these factors, each with its source.

## 3. Open the calculator

**Option A: online.** Open the web link given to you by whoever set it up. Nothing to install.

**Option B: on your own computer.** Ask an adult if you are not sure. You need Python, a free program.

1. Install Python from python.org (Windows: tick **Add Python to PATH** during install).
2. Download the project from GitHub (green **Code** button, then **Download ZIP**) and unzip it.
3. Open a terminal in that folder (Windows: Start menu, type `cmd`. Mac: open **Terminal**).
4. Type these two lines, pressing Enter after each:

```
pip install -r requirements.txt
streamlit run app.py
```

5. A page opens in your browser. To stop the tool, go back to the terminal and press **Ctrl + C**.

## 4. A tour of the screen

**Left side (sidebar): your report settings.**

| Setting | What to do |
|---|---|
| Show beginner tips | Leave ticked. Blue boxes explain each step. |
| Organisation | Type a name (optional). |
| Reporting year | The year your bills cover. |
| Base year | The year you will compare against later (optional). |
| Consolidation approach | Leave on *Operational control* if unsure. |
| GWP values | Leave on *AR6*. These are the warming values for each gas. |
| Start with example data | Ticked = made-up practice numbers. Untick to start empty. |

**Tabs along the top:**

| Tab | What it is for |
|---|---|
| **Start here** | Welcome, progress checklist, glossary, and a small quiz. |
| **Quick calc** | Try one number and see the answer instantly with the working shown. |
| **Scope 1 inputs** | Type in fuel and refrigerant amounts. |
| **Scope 2 inputs** | Type in electricity, steam and heat. |
| **Results** | Your totals, charts, the working for each line, and the Excel download. |
| **What-if** | Sliders to test "what if we used less?" |
| **Standards** | Which official rulebooks each result supports. |
| **Data and sources** | Where every number comes from. |
| **About** | What the tool cannot do. |

### The extra tabs
- **Plan:** slide a lever (less fuel, renewable electricity, fewer leaks) and see tonnes saved. Type your own yearly cost to get cost per tonne.
- **Track and targets:** type emissions for several years, pick a base year and a target (for example 42% by 2030). The line says on or off track.
- **Sites and upload:** one row per activity, each site with its own country. Start from a sector template (the amounts are placeholders) or upload a CSV or Excel file and match your column names.
- **Compare and map:** the same electricity in different countries, plus a world map of grid factors.
- **Report:** download a Word report and a JSON audit trail. Offsets and certificates are shown on their own line and never subtracted.

## 5. Your first 10 minutes

**Step 1. Look at the example.** Keep *Start with example data* ticked. Open **Results**. You should see Scope 1 = **29.91** and Scope 2 = **400.97** tonnes CO2e. These numbers are made up. They are for practice.

**Step 2. Play with Quick calc.** Open **Quick calc**. Choose *Vehicle fuel*, keep *Motor gasoline*, type **100** gallons. The answer is **878 kg CO2e** (100 × 8.78). Click *Show me the math* to see every step.

**Step 3. Show the math on a real line.** In **Results**, scroll to *Show the math*. Pick any line. You will see: your amount, the factor, each gas turned into CO2e, and the total.

**Step 4. Try the What-if.** Open **What-if**. Drag *Use less fuel in equipment* to 40%. Watch Scope 1 drop. Press **Reset sliders** to go back.

**Step 5. Start your own data.** Untick *Start with example data*. Go to **Scope 1 inputs** and **Scope 2 inputs** and type in your own amounts (see section 6).

**Step 6. Save your work.** In **Results**, click **Download Excel record**. The file holds your inputs, the factors used, the results and the standards. Keep it. The app does not save anything for you when you close the page.

## 6. Where do I find the numbers?

| You need | Look here | Unit on the bill |
|---|---|---|
| Natural gas used | Gas bill | scf, ccf, mcf, therm or cubic metre |
| Diesel or petrol for vehicles | Fuel receipts or fleet card report | gallons or litres |
| Fuel for a generator or boiler | Delivery notes | gallons or litres |
| Electricity | Electricity bill | **kWh** (not kW, which is power) |
| Refrigerant leaks | Air-conditioning service report: "refrigerant added" | kg or lb |
| Steam or heat | Heat or steam bill | mmBtu, therm, GJ or kWh |

**Tips for typing data**

- Add a row with the **+** at the bottom of a table. Delete a row by selecting it and pressing **Delete**.
- Pick the **same unit as the bill**. The tool converts for you.
- One fuel per row. Give each row a **Label** so you remember what it is.
- Add up a whole year of bills. If you have 12 monthly bills, add them first, or enter 12 rows.

## 7. Reading your results

- **Scope 1**: from fuel you burned and gas that leaked.
- **Scope 2 location-based**: electricity bought, using the *average* emissions of your local power grid.
- **Scope 2 market-based**: the same electricity, but counting any green certificates or special supplier deals you have. With none of those, it equals the location-based number.
- **Both Scope 2 numbers are shown on purpose.** Official reporting guidance asks for both.
- **t** means tonnes. 1 tonne = 1,000 kg.
- **Biogenic CO2** (from plant-based fuels such as wood) is shown on its own line and is not added to the totals.
- The **gasoline comparison** under the chart is only there to give a feel for the size of the number.

## 8. Practice problems (with answers)

Use **Quick calc**. Keep AR6 selected.

1. A van burned **400 gallons** of gasoline. How many tonnes of CO2e? *(Vehicle fuel, Motor gasoline (vehicles), 400 gallon.)*
   **Answer: 3.512 tonnes.** (400 × 8.78 = 3,512 kg.)
2. An old fridge lost **2 kg of HFC-134a**. How many tonnes?
   **Answer: 3.06 tonnes.** (2 × 1,530 = 3,060 kg.)
3. A building in Texas (eGRID ERCT - ERCOT All) used **5,000 kWh**. How many tonnes?
   **Answer: about 1.67 tonnes.**
4. Switch the sidebar to **AR5** and redo question 2. What changes?
   **Answer:** the answer is smaller (HFC-134a is 1,300 in AR5, so 2.6 tonnes). Newer science, different warming value.
5. In **What-if**, what happens to *Scope 2 market-based* when you set certificates to 100%?
   **Answer:** it drops to zero, because certified renewable electricity counts as zero. The location-based number does not change.
6. A passenger car (model year 2020) drove **10,000 miles**. How much CH4 and N2O does that add? *(Vehicle miles (CH4 and N2O), Gasoline passenger cars, 2020, 10,000 miles.)*
   **Answer: about 5.2 kg CO2e.** (0.05 kg CH4 × 27.0 + 0.014 kg N2O × 273.) It is small, because the CO2 from the fuel is counted separately.
7. A shop lost **1 kg of R-22** (an ozone-depleting gas). Does Scope 1 change?
   **Answer:** no. It shows on its own line (1.96 tonnes CO2e with AR6) and stays out of the Scope 1 total.

## 9. If something goes wrong

| You see | What it means | Fix |
|---|---|---|
| Red message "Cannot convert 'gallon' to 'scf'" | The unit does not fit the fuel (gas is a gas, not a liquid) | Pick a unit that fits, for example scf for natural gas |
| "No lines calculated yet" | The tables are empty or amounts are blank | Add an amount in the input tabs |
| A row gives no result | The row has a blank fuel, unit or amount | Fill every column in that row |
| Everything vanished after refreshing the page | The app does not store your data | Download the Excel record before closing |
| Numbers look too big or too small | Wrong unit (gallons vs litres, kWh vs MWh) | Check the unit on the bill |
| Tool does not start on your computer | Python or the install step is missing | Repeat section 3, step 1 and 4 |

## 10. Limits: please read

- This tool is **not checked by an independent auditor**. Do not present the numbers as official without a proper review.
- Results are only as good as the **bills and records** you type in.
- Scope 1 and Scope 2 are the core. **Scope 3 is partial**: travel, freight, waste, fuel upstream, purchases by spend, and your own factors for the rest. Open the **Scope 3** step, start with **1. Screen**, and read the notes on each screen. Spend-based results are rough.
- Vehicle methane (CH4) and nitrous oxide (N2O) are worked out from **miles driven**, not gallons. Enter the fuel in the vehicle fuel table (for the CO2) and the miles in the **Vehicle miles** table (for CH4 and N2O). Table factors cover gasoline vehicles, model years 2015 to 2022. For diesel or other vehicles, type your own factors.
- Old refrigerants that harm the ozone layer (CFCs and HCFCs such as R-22) can be entered. They are shown on their own line and are **not** added to Scope 1.
- Leaks of PFC gases count in Scope 1. PFCs made by industrial processes are not included.
- Process emissions and other sources are not included.
- Canada: electricity and fuels (natural gas by province, propane, fuel oils, diesel, gasoline). Canadian vehicle CH4 and N2O per km and a steam default are not loaded yet.
- The **Standards** tab says what has been checked from the source and what you should check yourself.
- When you practise, use the example data or your own school or home bills. Do not share other people's private records.
- If your numbers will be used for a real report, ask a teacher, supervisor or sustainability professional to review them first.

## 11. Short glossary

| Word | Meaning |
|---|---|
| Greenhouse gas | A gas that traps heat in the air |
| CO2e | One unit that adds all gases together |
| GWP | How much more warming a gas causes than CO2 |
| AR5 / AR6 | Two editions of the climate science report that lists GWP values |
| Emission factor | Gas released per unit of fuel or electricity |
| Activity data | What you measured: litres, kWh, kg |
| Grid | The power network that supplies electricity |
| Certificate (REC) | Proof that renewable power was generated |
| Residual mix | Grid mix left after certificates are taken out |
| Biogenic | From plants, such as wood |
| Base year | The year you compare against |
| Assurance | An independent check of your numbers |

The **Start here** tab has the full searchable glossary and a four-question quiz.

## 12. Where to go next

- Read the **Standards** tab to see how this connects to GHG Protocol, GRI, IFRS S2 and ESRS.
- Open **Data and sources** to see every factor and its link.
- Step 7, Learn, has the basics and ten short hands-on micro-courses (gases and CO2e, boundaries, the three scopes, unit traps, Scope 2 two ways, Scope 3 screening, data quality, base-year recalculation, frameworks, targets). Each takes about 5 to 7 minutes. Copy the progress code to pick up where you left off, because the app has no accounts.
- Want to learn more? The GHG Protocol website (ghgprotocol.org) has free guides, and EPA's Emission Factors Hub (epa.gov) is the source for the US factors used here.


## Scope 3: choose your framework and your country

On the **Screen** page, pick the framework(s) you report under (GHG Protocol, IFRS S2, ESRS, GRI, CDP, SBTi, California SB 253, or other). The app shows what each expects and, on **Scope 3 results**, a checklist of what is done and what is still to do. The checklist is not a legal opinion.

Factor lists start with factors for the country in the sidebar. If none are loaded for that category, you see international norm factors (UK or US) and each such line is labelled "stand-in". Categories 8 and 10 to 15 stay optional: add your own factor and its source only if you have data.


## Scope 3 tools in plain words

- **Bulk upload**: fill the template (Excel), upload it, and see which rows were accepted. Rejected rows say why.
- **Supplier requests**: download a sheet to send to suppliers, then upload their answers. A reply needs a number and a source.
- **Target tracker**: shows the two SBTi self-checks (40% and 67%) and compares this year with your base year. It does not set a target for you.
- **Country factors**: bring an official factor table. The app checks it. Nothing is guessed.
- **Product footprint**: kg CO2e for one unit of a product. Default numbers are labelled "average, not product-specific".
- **Assurance pack** (Do more, Report): an Excel evidence file that lets a reviewer follow each total back to its source. It is not assurance.

## Scope 3 in 4 simple steps

1. **Answer the questions.** On Scope 3, "1. Screen", answer the ten yes or no questions and press "Tick categories from my answers".
2. **Add your data.** Open each suggested page. Pick the item, type the amount and unit, press Add. If you only know the money spent, use the spend option.
3. **Check what is left.** Green dots at the top mean done, grey means not yet. If you skip a category, write a short reason in the screening table.
4. **Read your result.** Go to 5. Results, then Scope 3.

What to gather first: yearly spend by supplier, flights and hotel nights, staff numbers and commute, freight tonnes and kilometres, waste tonnes by type, your Scope 1 and 2 numbers, and any leased assets, units sold or investments. Use the same year as Scope 1 and 2. Estimates are fine. Fuel you burn yourself is already Scope 1, so do not enter it again.
