# Data & Code

The study archives processed data, analysis scripts and an executable tutorial on [Zenodo](https://doi.org/10.5281/zenodo.24914486). The [GitHub repository](https://github.com/agustina678/elro-framework) contains the maintained framework. The archive identifies the research version.

## Figure sources

Figure 1 describes the framework. The repository groups processed workbooks by [Figure 2](https://github.com/agustina678/elro-framework/tree/main/source_data/Figure_2), [Figure 3](https://github.com/agustina678/elro-framework/tree/main/source_data/Figure_3) and [Figure 4](https://github.com/agustina678/elro-framework/tree/main/source_data/Figure_4). Consult the workbook notes for panel coverage. Supplementary data and complete plotting scripts are outside this index.

## Model inputs and software

The city accounts draw on [CEADs](https://www.ceads.net/data/input_output_tables/). The manuscript availability statement links to [SWAT+](https://swat.tamu.edu/software/plus/). The coastal configuration uses [CMOMS](https://odmp.hkust.edu.hk/cmoms/), based on [ROMS](https://www.myroms.org/) ([source](https://github.com/myroms/roms)).

The [case scripts](https://github.com/agustina678/elro-framework/tree/main/analysis) require user-supplied licensed MRIO inputs, prepared spatial intersections, watershed outputs, forcing templates, configurations and an external ocean model. MATLAB handles EE-MRIO and ocean-response export. Forcing preparation uses netCDF4. Check the River README for base and revised routing conventions.

[Run the synthetic tutorial](tutorial.md) or [reproduce it locally](tutorial.md#reproduce).
