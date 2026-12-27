# Roadmap: more countries

Rule for every phase: a factor goes in only if it has a published source, table and year. A blank factor raises an error. Nothing is estimated.

| Phase | Scope | Status |
|---|---|---|
| 1 | Canada: fuel factors (ECCC) done; vehicle CH4/N2O not in the ECCC source supplied | Fuels done |
| 2 | Country selector and country-aware data tables | Done |
| 3 | EU: all 27 member states Done: grid (EEA), stationary fuels (EU ETS Annex VI), road fuels in litres (with IPCC CH4 and N2O), AIB 2025 residual mix, generic district heat defaults (EN 15316-4-5). Not done: per-km EU vehicle factors (no verified source found), country-specific heat factors, ESRS E1-6 mapping | Mostly done |
| 4 | United Kingdom: DESNZ 2026 fuels (100 rows), grid, heat and steam; AIB residual mix. Not loaded: UK distance-based vehicle factors, Scope 3, grid transmission losses | Done |
| 5A | Australia: grid by state, national residual mix, 19 fuel rows (NGA Factors 2026 workbook). Singapore: grid only (EMA 2024). Singapore fuels not loaded | Done (partly) |
| 5B | Brazil, Chile, Saudi Arabia, UAE: grid from Ember (lifecycle). National sources and fuels not loaded: no readable official source found yet | Done (grid + IPCC fuels) |
| 5C | India, Pakistan, Bangladesh: grid from Ember (lifecycle). India CEA v22.0 (FY2025-26) could not be read, so no national value is loaded. Fuels not loaded | Done (grid + IPCC fuels) |
| 5D | Worldwide grid layer: 177 countries from Ember Yearly Electricity Data (latest year, lifecycle basis). Fuels and heat to follow | Done (grid + IPCC fuels) |
| 5E | Every ISO country listed in the app (249) plus the EU. Each country page shows which published source supplies each factor. 41 small territories and microstates have no grid or fuel data loaded | Done |
| 6 | Planner, year tracking and targets, uncertainty range, multi-site, bulk upload, sector templates, refrigerant helper, country compare and map, Word report, audit trail, disclosure data sheet | Done |
| (old) 6 | Brazil and Chile (national inventories and grid operators) | Planned |
| 7 | Saudi Arabia and UAE | Planned |
| 8 | India, Pakistan and Bangladesh (CEA grid factors; national data where it exists) | Planned |

Each phase adds rows to `data/*.csv` with a `country` code, tests with hand-calculated numbers, and a standards mapping for that country.
