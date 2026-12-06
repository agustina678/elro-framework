# 2. Land–river

This module constructs 2018 nutrient injections on land units (LSUs).

1. `lsu_city_weights/build_lsu_city_lulc2020_source_weights.py` creates
   **LSU → city** weights from city–LSU intersections and source-specific LULC.
2. `lsu_sources_to_city/lsu01`–`lsu05` separates SWAT scenarios, converts
   area-normalised yields to mass, joins the LSU mapping, and merges point
   sources.

The two mapping directions must not be conflated: the LULC weights allocate an
LSU load among intersecting cities; the later attribution step applies supply-chain
responsibility to loads at their physical producer locations. Set `ELRO_PRB_DATA_ROOT` before
running these scripts.
