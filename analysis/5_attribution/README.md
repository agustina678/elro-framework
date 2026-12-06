# Attribution

The PRB case study links routed nutrient loads to final demand and allocates simulated regional ecological responses to cities and sectors.

## 1. Allocate final demand

`python allocate_final_demand.py`

Uses the River operator output and monthly EE-MRIO shares to generate nutrient-chain and supply-chain outlet loads.

**Outputs:** `nutrient_chain_outlet_loads.csv`, `supply_chain_outlet_loads.csv`.

Use these two tables as inputs to the Ocean operator's regional reduction scenarios.

## 2. Prepare outlet loads

`python prepare_outlet_loads.py`

Harmonizes city-sector TN and TP loads with the regional reduction forcing.

**Output:** `city_sector_outlet_loads.csv`.

## 3. Allocate ecological responses

`python allocate_ecological_response.py`

Allocates monthly regional model responses by city-sector TN/TP shares (primary N weight = 0.50; sensitivity = 0.25 and 0.75).

**Outputs:** Monthly and annual city-sector ecological attribution.

Regional responses are simulated; city-sector responses are load-weighted allocations, not separate model experiments.

## Inputs

- `../3_river/data/lsu_injection.csv` and `../3_river/output/outlet_loads.csv` (numeric `outlet`, source labels and 42-sector IDs).
- `data/mrio/{species}_m{month:02d}_long.csv` (orgn, nh3n, no3n, sedp, solp; `Producer_City`, `Producer_Sector`, `Consumer_City`, `Consumer_Sector`, `Value`; the original 16-sector MRIO resolution).
- PRB city, sector, and regional mappings are described in the Supplementary Information (SI) and are not included in this repository. To run this case-study script, prepare `data/producer_mapping.csv`, `data/sector_mapping.csv`, and `data/consumer_regions.csv` using those mappings and the column names required by `allocate_final_demand.py`.
- `../4_ocean/data/channel_fluxes.xlsx` (`FC_sd_mon`, same study year and baseline as the Ocean operator).
- `data/regional_ecological_responses.csv` (`Framework`, `Region`, `Month`, `Metric`, `BaselineBurden`, `NetBurden`, `PositiveBurden`, `NegativeBurden`). Supply only the selected endpoint and scenario records, with region labels matching the mappings.

Use `nutrient_chain` for the source-location perspective and `supply_chain` for the final-demand perspective in the `Framework` column. Historical `PHY` and `MRIO` response labels are accepted and converted to these names in the output.

The case-study source boundary excludes non-economic sources from final-demand allocation. Zero-sum EE-MRIO producer rows use the original same-sector or active-producer distribution. Forcing harmonization follows the component-level available-load rule; TN/TP allocation weights use non-negative city-sector totals. Run step 1 before the Ocean operator and step 3 after external simulations. Copy the two step-1 outputs into `4_ocean/data/` if using the current Ocean scripts.

**Dependencies:** NumPy, pandas, openpyxl.
