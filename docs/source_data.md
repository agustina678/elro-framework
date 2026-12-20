# Data & Code

[Zenodo](https://doi.org/10.5281/zenodo.24914486) archives the processed data, analysis scripts and executable tutorial for the study. The [GitHub repository](https://github.com/agustina678/elro-framework) hosts the maintained ELRO framework.

## Figure sources

Figure 1 presents the model architecture. The repository organises processed workbooks by analysis, covering [regional pathways](https://github.com/agustina678/elro-framework/tree/main/source_data/Figure_2), [sectoral attribution](https://github.com/agustina678/elro-framework/tree/main/source_data/Figure_3) and [coastal hotspots](https://github.com/agustina678/elro-framework/tree/main/source_data/Figure_4). The Results page reports the estimates from the study.

## Model inputs and software

The Pearl River application combines city-level economic accounts from [CEADs](https://www.ceads.net/data/input_output_tables/), watershed simulations from [SWAT+](https://swat.tamu.edu/software/plus/) and coastal simulations from [CMOMS](https://odmp.hkust.edu.hk/cmoms/). CMOMS builds on the [Regional Ocean Modeling System](https://www.myroms.org/) ([source code](https://github.com/myroms/roms)).

The [analysis scripts](https://github.com/agustina678/elro-framework/tree/main/analysis) use licensed multiregional input–output tables, spatial intersection weights, watershed outputs and ocean forcing templates. MATLAB computes the economic accounts and exports coastal responses. The forcing scripts write netCDF4 files for the regional ocean model. The [river model documentation](https://github.com/agustina678/elro-framework/tree/main/analysis/3_river) describes the routing conventions.

[Run the synthetic tutorial](tutorial.md) or [reproduce it locally](tutorial.md#reproduce).
