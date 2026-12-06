# River operator

The river operator propagates source-labelled nutrient loads through a directed acyclic river network to selected outlets.

## 1. Build propagation matrices

`python build_propagation_matrix.py`

Inputs in `data/`:
- `river_topology.xlsx`: `id`, `out_1_obj_id` through `out_3_obj_id`, and corresponding `out_1_frac` through `out_3_frac`. Use the final calibrated routing fractions, including the eastern-outlet split. Excluded terminal links retain their original fractions; remaining links are not renormalized.
- `channel_monthly.xlsx`: one analysis year, `mon`, `unit`, and `<species>_in`, `<species>_out` for orgn, nh3, no3, sedp, solp. Use the full-scenario channel fluxes. Headers must be standardized beforehand.

For each month and species, effective transmission is `clip(out/in, 0, 1)` for positive inflow and zero otherwise. This is a bounded attribution coefficient, not a full species mass balance; storage release and inter-species transformations are not explicitly represented. Missing fluxes are rejected rather than converted to zero.

Initialize P to the identity. In topological order, add `P[u, :] * sigma[u] * fraction(u,v)` to `P[v, :]`. Rows are receptors, columns are original sources. All paths are accumulated. The convention preserves the original code: receptor-local transmission is not applied to its own row, so the result is load at the receptor before its own transmission, not necessarily channel outflow.

Outputs in `output/`: `river_Pmatrix.npz` (keys `m01_orgn`, etc.) and `river_Pmatrix_mapping.csv`.

## 2. Route to outlets

`python route_to_outlets.py`

Input `data/lsu_injection.csv`: `mon`, `lsu_unit`, `city_gb`, `city_name`, `source`, `sector_42_id`, `orgn_kg`, `nh3n_kg`, `no3n_kg`, `sedp_kg`, `solp_kg`. Loads are kg/month. IDs must match the matrix mapping. Use a null sector ID for non-economic deposition. The Land operator must supply fertilizer and deposition at their original LSUs, and ECM loads using source-specific city-to-LSU weights; retain excluded loads separately without silently redistributing them. Keep the original economic attribution boundary. No sector aggregation is performed here.

The output is `outlet_loads.csv`, with month, species, original source labels, outlet and value_kg. Outlet rows of P multiply the LSU-by-source-label matrix D. Outlet totals are not automatically a conservation partition if selected receptors overlap along a downstream path.

## Scope and reproducibility

The PRB node exclusions and eight outlet IDs are preserved as explicit configuration. The two supplied original scripts used different propagation files (base versus revised); the final calibrated topology or revision procedure was not supplied. These scripts do not reconstruct that missing calibration. To reproduce the manuscript, provide the final calibrated topology or a verified revised matrix with its matching node mapping, and the prepared Land output. Do not assume the base topology produces the revised results. Requires numpy, pandas and openpyxl. No private paths or raw data are included.
