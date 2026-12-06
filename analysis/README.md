# analysis/ — Pearl River Basin (PRB) case workflow

This folder is the case-study companion to the reusable `elro/` operators.  It
contains a simplified case-study workflow associated with the PRB results; it
does **not** contain licensed EE-MRIO tables, SWAT output, ROMS inputs, or the
ocean-model executable. Those inputs must be obtained separately. Each module
README describes its local paths and inputs; the legacy Land scripts use the
`ELRO_PRB_DATA_ROOT` environment variable.

Throughout this workflow, **nutrient chain** denotes the source-location
perspective and **supply chain** denotes the final-demand perspective. EE-MRIO
names the economic model; it is not a label for the attribution perspective.

| Folder | Operator | Case-study role | Main output |
|---|---|---|---|
| `1_economy/` | economy–land | monthly EE-MRIO footprint | city × sector responsibility |
| `2_land/` | land–river | source inventory and two directional spatial mappings | LSU injections |
| `3_river/` | land–river | five-species propagation matrix and outlet routing | outlet loads |
| `4_ocean/` | river–ocean | eight-outlet forcing and response preparation | response experiments |
| `5_attribution/` | attribution | nutrient-chain and supply-chain attribution | city × sector contributions |

The simplified scripts have not yet been verified end-to-end against the final
manuscript outputs. The runnable public example is `../tutorial/elro_tutorial.ipynb`. The
released numerical data for paper figures are intentionally separate in
`../source_data/`.

## Reproducibility boundary

The public repository provides the algorithms and processed figure data, but does not
claim to redistribute restricted inputs or to rerun ROMS.  Validation and
uncertainty sensitivity branches are retained privately rather than presented
as the public main workflow.
