# PRB–PRE case study

The Pearl River Basin–Estuary application connects city–sector EE-MRIO, a nutrient inventory, five-species monthly river routing, coastal forcing and ecological attribution. Case-study scripts are in `analysis/`, with a README in each module.

The flow is: land inventory and EE-MRIO → LSU injections and river routing → nutrient-chain and supply-chain outlet loads → baseline and reduction forcing → external coastal model → regional responses → load-weighted city–sector attribution. The reduction experiments use 99.9% removal of selected attributable N and P loads in the case scripts.

Licensed MRIO data, SWAT outputs, forcing templates, model configurations and the external ocean model are not included. The public scripts require user-supplied inputs and do not independently reproduce the complete model simulation. The River README identifies the distinction between the base and revised routing matrices. City, sector and regional mappings are documented in the Supplementary Information.

The Land geospatial preparation uses GeoPandas and GDAL; Ocean forcing preparation uses netCDF4. The environmental file includes these case-study dependencies. MATLAB is required for the EE-MRIO and ocean-response export scripts.
