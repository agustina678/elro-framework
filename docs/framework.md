# Framework

The generic operators use arrays; dimensions, ordering, units and model-specific mappings must be supplied consistently by the application. Illustrations are conceptual.

![Integrated ELRO framework](assets/elro/framework.svg)

## Economy

![Economy–land interface](assets/elro/economy_land.svg)

**Purpose:** connect production and final demand using an input–output system. With transactions $Z$, output $x$ and final demand $Y$, $A_{ij}=Z_{ij}/x_j$, $L=(I-A)^{-1}$ and induced production is $LY$. Inputs: $Z$ (producer × producer), $x$ (producer), $Y$ (producer × consumer). Output: production and producer-to-consumer responsibility shares. See `elro/economy.py`.

## Land

![Spatial mapping](assets/elro/spatial_mapping.svg)

**Purpose:** locate nutrient releases in hydrological units. For intensity $e$, $D=e\odot x$; a producer-to-land matrix $W$ allocates $D$ while conserving mass. Inputs: emissions or intensity, output, and source-specific spatial weights. Output: nutrient load by land unit and source. LSU-to-city and city-to-LSU weights have different normalization directions. Direct and background sources are handled according to the case-study boundary. See `elro/land.py` and `analysis/2_land/`.

## River

![River network](assets/elro/river_network.svg)

**Purpose:** route source-labelled loads through a directed network. $M=P_{outlet,:}D$, with $P[receptor,source]$ accumulated along downstream paths and transmission applied upstream. Inputs: network edges, split fractions, transmission coefficients and source loads. Output: outlet loads. The PRB implementation uses monthly and species-specific matrices; selected outlet rows represent load before transmission at that receptor. See `elro/river.py`.

## Ocean

![River–ocean interface](assets/elro/river_ocean.svg)

**Purpose:** relate outlet loads to a coastal response $R=f(M)$. Inputs: outlet loads, discharge and species mapping; the application constructs baseline and reduction forcing. Output: model response fields or precomputed scenario results. The coastal model $f$ is external and is not distributed. See `elro/ocean.py` and `analysis/4_ocean/`.

## Attribution

![Attribution perspectives](assets/elro/attribution.svg)

**Purpose:** compare the nutrient chain (release location) and supply chain (associated final demand). For a source group $g$, $\Delta R_g=R(M)-R(M^{(-g)})$. Inputs: baseline and removal responses, source-labelled outlet loads and economic shares. Outputs: group response differences and, where applicable, load-weighted city–sector allocations. Regional experiments need not be additive; allocated city–sector responses are not independently simulated. See `elro/attribution.py` and `analysis/5_attribution/`.
