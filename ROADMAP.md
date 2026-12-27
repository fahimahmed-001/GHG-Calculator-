# Roadmap: more countries

Rule for every phase: a factor goes in only if it has a published source, table and year. A blank factor raises an error. Nothing is estimated.

| Phase | Scope | Status |
|---|---|---|
| 1 | Canada: fuel factors (ECCC) done; vehicle CH4/N2O not in the ECCC source supplied | Fuels done |
| 2 | Country selector and country-aware data tables | Done |
| 3 | EU: all 27 member states (grid electricity from the EEA and stationary fuels from EU ETS Annex VI: done; road fuels, residual mixes and EU vehicle factors: next). Fuels (EU ETS Reg. 2018/2066 defaults), grid (one consistent source), residual mixes for market-based, ESRS E1-6 mapping | Planned |
| 4 | United Kingdom (DESNZ conversion factors, grid, units) | Planned |
| 5 | Australia and Singapore (NGA Factors; EMA grid factor) | Planned |
| 6 | Brazil and Chile (national inventories and grid operators) | Planned |
| 7 | Saudi Arabia and UAE | Planned |
| 8 | India, Pakistan and Bangladesh (CEA grid factors; national data where it exists) | Planned |

Each phase adds rows to `data/*.csv` with a `country` code, tests with hand-calculated numbers, and a standards mapping for that country.
