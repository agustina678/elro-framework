# Ocean Operator

The ocean operator converts riverine nutrient loads into coastal boundary forcing and constructs source-specific nutrient reduction experiments.

## 1. Build river forcing

`python build_river_forcing.py`

Maps outlet loads to ocean forcing points and harmonizes nutrient species and units.

**Output:** `output/baseline.nc`

## 2. Build reduction scenarios

`python build_reduction_scenarios.py`

Generates nutrient-chain, supply-chain and all-attributable reduction scenarios.

**Output:** Scenario NetCDF forcing files in `output/`.

## Requirements

- `data/channel_fluxes.xlsx`: monthly channel loads, sheet `FC_sd_mon`.
- `data/reference_forcing.nc` and `data/forcing_template.nc`: reference and model-ready forcing.
- `data/nutrient_chain_outlet_loads.csv` and `data/supply_chain_outlet_loads.csv`: month, outlet, region, species, value_kg (attributable loads only; species: no3, nh3, orgn, sedp, solp).

Scenario filenames use `nutrient_chain_` and `supply_chain_` prefixes. The nutrient chain identifies where loads are released; the supply chain identifies the final demand associated with those loads.

The PRB configuration maps eight outlets to 13 forcing positions. Regional scenarios reduce 99.9% of the selected attributable N/P loads, bounded by available channel loads. Nutrient-chain and supply-chain experiments are separate. The simulation year is configurable. External ocean model simulations are required to obtain ecological responses.

**Dependencies:** NumPy, pandas, openpyxl, netCDF4.
