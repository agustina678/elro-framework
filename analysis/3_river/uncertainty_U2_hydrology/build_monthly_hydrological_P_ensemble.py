# -*- coding: utf-8 -*-
"""Build monthly and hydrological-scenario propagation matrices.

The original annual matrix is preserved as the interface baseline. Monthly
SWAT+ nitrogen inflow/outflow is used to vary node-level total transmission,
while the original annual branch split proportions are retained. This is
necessary because the monthly SWAT channel file contains one record per
channel, whereas the V2 topology contains an artificial four-way split at the
terminal hub.

Outputs are written to:
    M7 uncertainty/U2_Hydrological propagation matrix/
    monthly_hydrology_P_ensemble/

The generated matrices have the same shape, node order, orientation and dtype
as P_matrix_2018_split_v5.npy, so existing calculations can continue to use:
    R = P @ F
"""

from __future__ import annotations

import calendar
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


import os
PROJECT_ROOT = Path(os.environ.get("ELRO_PRB_DATA_ROOT", Path(__file__).resolve().parent))
U2_ROOT = PROJECT_ROOT / "M7 uncertainty" / "U2_Hydrological propagation matrix"
BASE_SCRIPT = U2_ROOT / "00_scripts" / "run_hydrological_P_sensitivity.py"
M5_V2 = PROJECT_ROOT / "M5 efficiency" / "lsu+city_outcome" / "V2"

ORIGINAL_P_FILE = M5_V2 / "P_matrix_2018_split_v5.npy"
ORIGINAL_MAPPING_FILE = M5_V2 / "P_matrix_2018_split_v5_mapping.csv"
SWAT_MONTHLY_FILE = PROJECT_ROOT / "M3 EE-MRIO" / "SWAT" / "Output" / "Total" / "channel_sd_mon.txt"
SWAT_YEARLY_FILE = PROJECT_ROOT / "M3 EE-MRIO" / "SWAT" / "Output" / "Total" / "channel_sd_yr.txt"

OUT_ROOT = U2_ROOT / "monthly_hydrology_P_ensemble"
MONTHLY_DIR = OUT_ROOT / "01_monthly_matrices"
HYDROCLASS_DIR = OUT_ROOT / "02_hydroclass_matrices"
ANNUAL_DIR = OUT_ROOT / "03_annual_matrices"
BOOTSTRAP_DIR = OUT_ROOT / "04_bootstrap_recipes"
SUMMARY_DIR = OUT_ROOT / "05_summary_tables"

N_SPECIES = ("orgn", "no3", "nh3", "no2")
HYDRO_INDEX_NODE = 1
BOOTSTRAP_DRAWS = 2000
RANDOM_SEED = 20260818


def load_base_module():
    spec = importlib.util.spec_from_file_location("u2_base_monthly", BASE_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def read_swat_channel(path: Path) -> pd.DataFrame:
    """Read a SWAT+ channel file and calculate total routed nitrogen."""
    df = pd.read_csv(path, sep=r"\s+", skiprows=[0, 2], engine="python")
    for side in ("in", "out"):
        cols = [f"{species}_{side}" for species in N_SPECIES]
        missing = [col for col in cols if col not in df.columns]
        if missing:
            raise KeyError(f"Missing SWAT nitrogen columns in {path}: {missing}")
        df[f"N_{side}"] = df[cols].sum(axis=1)
    df["eta_raw"] = np.where(df["N_in"] > 0, df["N_out"] / df["N_in"], np.nan)
    return df


def ensure_output_dirs() -> None:
    for directory in (MONTHLY_DIR, HYDROCLASS_DIR, ANNUAL_DIR, BOOTSTRAP_DIR, SUMMARY_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def matrix_qc(matrix: np.ndarray) -> dict:
    diagonal = np.diag(matrix)
    return {
        "shape_rows": int(matrix.shape[0]),
        "shape_cols": int(matrix.shape[1]),
        "finite": bool(np.isfinite(matrix).all()),
        "min_value": float(np.min(matrix)),
        "max_value": float(np.max(matrix)),
        "max_abs_diag_minus_one": float(np.max(np.abs(diagonal - 1.0))),
        "nonzero_count": int(np.count_nonzero(matrix)),
        "density": float(np.count_nonzero(matrix) / matrix.size),
    }


def build_month_coefficients(
    edges: pd.DataFrame,
    branch_share: pd.Series,
    eta_by_node: pd.Series,
) -> pd.DataFrame:
    coeffs = edges.copy()
    coeffs["branch_share"] = branch_share.to_numpy()
    coeffs["node_month_eta"] = coeffs["from_node"].map(eta_by_node)
    coeffs["node_month_eta"] = coeffs["node_month_eta"].fillna(
        coeffs.groupby("from_node")["base_coeff"].transform("sum")
    )
    coeffs["scenario_coeff"] = coeffs["branch_share"] * coeffs["node_month_eta"]
    coeffs["scenario_coeff"] = coeffs["scenario_coeff"].clip(lower=0.0)

    node_sum = coeffs.groupby("from_node")["scenario_coeff"].transform("sum")
    cap_scale = np.where(node_sum > 1.0, 1.0 / node_sum, 1.0)
    coeffs["scenario_coeff"] *= cap_scale
    coeffs["node_coeff_sum"] = coeffs.groupby("from_node")["scenario_coeff"].transform("sum")
    return coeffs


def weighted_matrix_mean(matrices: list[np.ndarray], weights: list[float]) -> np.ndarray:
    weight_array = np.asarray(weights, dtype=float)
    weight_array /= weight_array.sum()
    result = np.zeros_like(matrices[0], dtype=np.float64)
    for matrix, weight in zip(matrices, weight_array):
        result += matrix * weight
    return result


def main() -> None:
    ensure_output_dirs()
    base = load_base_module()

    df_topo, nodes, node_to_idx, _ = base.load_topology()
    edges = base.build_edges(df_topo, nodes)

    original_mapping = pd.read_csv(ORIGINAL_MAPPING_FILE)
    mapped_nodes = original_mapping.sort_values("Matrix_Index")["Node_ID"].astype(int).tolist()
    if mapped_nodes != nodes:
        raise ValueError("Generated node order does not match the original V2 mapping.")

    original_p = np.load(ORIGINAL_P_FILE)
    if original_p.shape != (len(nodes), len(nodes)):
        raise ValueError("Original P shape does not match the topology node count.")

    original_node_eta = edges.groupby("from_node")["base_coeff"].sum().clip(0.0, 1.0)
    branch_share = edges["base_coeff"] / edges["from_node"].map(original_node_eta)
    branch_share = branch_share.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    # Exact reconstruction check of the original matrix and interface.
    original_coeffs = edges.copy()
    original_coeffs["scenario_coeff"] = original_coeffs["base_coeff"]
    rebuilt_original = base.build_p_matrix(nodes, node_to_idx, original_coeffs)
    original_rebuild_max_abs_diff = float(np.max(np.abs(rebuilt_original - original_p)))

    monthly = read_swat_channel(SWAT_MONTHLY_FILE)
    yearly = read_swat_channel(SWAT_YEARLY_FILE)
    monthly = monthly[monthly["yr"].between(2018, 2022)].copy()
    yearly_2018 = yearly[yearly["yr"] == 2018].copy()

    if len(monthly) != 5 * 12 * 477:
        raise ValueError(f"Expected 28,620 monthly rows, found {len(monthly):,}.")

    # Calibrate monthly raw SWAT transmission to the exact original annual
    # transmission. This adjustment is practically 1 for all regular nodes;
    # it primarily reconciles the artificial four-way hub split.
    annual_swat_eta = yearly_2018.set_index("gis_id")["eta_raw"].clip(0.0, 1.0)
    calibration = (original_node_eta / annual_swat_eta.reindex(original_node_eta.index)).replace(
        [np.inf, -np.inf], np.nan
    )
    calibration = calibration.fillna(1.0)

    monthly["calibration_factor"] = monthly["gis_id"].map(calibration).fillna(1.0)
    monthly["eta_adjusted_uncapped"] = monthly["eta_raw"] * monthly["calibration_factor"]
    monthly["eta_adjusted"] = monthly["eta_adjusted_uncapped"].clip(0.0, 1.0)
    monthly["was_eta_capped"] = monthly["eta_adjusted_uncapped"] > 1.0

    hub_flow = monthly.loc[monthly["gis_id"] == HYDRO_INDEX_NODE, ["yr", "mon", "flo_out"]].copy()
    hub_flow = hub_flow.rename(columns={"flo_out": "hydrology_index_flow_m3s"})
    q25, q75 = hub_flow["hydrology_index_flow_m3s"].quantile([0.25, 0.75]).tolist()

    def classify_hydrology(flow: float) -> str:
        if flow <= q25:
            return "dry"
        if flow >= q75:
            return "wet"
        return "normal"

    hub_flow["hydrology_class"] = hub_flow["hydrology_index_flow_m3s"].apply(classify_hydrology)
    month_class = {
        (int(row.yr), int(row.mon)): str(row.hydrology_class)
        for row in hub_flow.itertuples(index=False)
    }
    month_flow = {
        (int(row.yr), int(row.mon)): float(row.hydrology_index_flow_m3s)
        for row in hub_flow.itertuples(index=False)
    }

    monthly_matrices: dict[tuple[int, int], np.ndarray] = {}
    monthly_rows = []
    matrix_qc_rows = []
    coefficient_rows = []

    for (year, month), group in monthly.groupby(["yr", "mon"], sort=True):
        year = int(year)
        month = int(month)
        eta_by_node = group.set_index("gis_id")["eta_adjusted"]
        coeffs = build_month_coefficients(edges, branch_share, eta_by_node)

        max_node_coeff_sum = float(coeffs.groupby("from_node")["scenario_coeff"].sum().max())
        if max_node_coeff_sum > 1.0 + 1e-12:
            raise ValueError(f"Mass-conservation failure for {year}-{month:02d}.")

        matrix = base.build_p_matrix(nodes, node_to_idx, coeffs)
        matrix_path = MONTHLY_DIR / f"P_{year}_{month:02d}.npy"
        np.save(matrix_path, matrix)
        monthly_matrices[(year, month)] = matrix

        days = calendar.monthrange(year, month)[1]
        hydro_class = month_class[(year, month)]
        monthly_rows.append(
            {
                "year": year,
                "month": month,
                "days_in_month": days,
                "hydrology_index_node": HYDRO_INDEX_NODE,
                "hydrology_index_flow_m3s": month_flow[(year, month)],
                "hydrology_class": hydro_class,
                "mean_eta_adjusted": float(group["eta_adjusted"].mean()),
                "median_eta_adjusted": float(group["eta_adjusted"].median()),
                "min_eta_adjusted": float(group["eta_adjusted"].min()),
                "eta_cap_count": int(group["was_eta_capped"].sum()),
                "max_node_coeff_sum": max_node_coeff_sum,
                "matrix_file": str(matrix_path.relative_to(OUT_ROOT)),
            }
        )
        qc = matrix_qc(matrix)
        qc.update({"matrix_id": f"monthly_{year}_{month:02d}", "matrix_file": str(matrix_path.relative_to(OUT_ROOT))})
        matrix_qc_rows.append(qc)

        compact = coeffs[["from_node", "to_node", "branch_share", "scenario_coeff"]].copy()
        compact.insert(0, "month", month)
        compact.insert(0, "year", year)
        coefficient_rows.append(compact)

    monthly_df = pd.DataFrame(monthly_rows).sort_values(["year", "month"])

    # Hydrological-class expected operators. These are day-weighted ensemble
    # means, intended for direct use with an annual F under a uniform daily
    # source-rate assumption.
    hydroclass_rows = []
    for hydro_class in ("dry", "normal", "wet"):
        selected = monthly_df[monthly_df["hydrology_class"] == hydro_class]
        matrices = [monthly_matrices[(int(row.year), int(row.month))] for row in selected.itertuples(index=False)]
        weights = selected["days_in_month"].astype(float).tolist()
        class_matrix = weighted_matrix_mean(matrices, weights)
        class_path = HYDROCLASS_DIR / f"P_{hydro_class}_dayweighted_mean.npy"
        np.save(class_path, class_matrix)
        hydroclass_rows.append(
            {
                "hydrology_class": hydro_class,
                "month_count": int(len(selected)),
                "flow_min_m3s": float(selected["hydrology_index_flow_m3s"].min()),
                "flow_median_m3s": float(selected["hydrology_index_flow_m3s"].median()),
                "flow_max_m3s": float(selected["hydrology_index_flow_m3s"].max()),
                "matrix_file": str(class_path.relative_to(OUT_ROOT)),
            }
        )
        qc = matrix_qc(class_matrix)
        qc.update({"matrix_id": f"hydroclass_{hydro_class}", "matrix_file": str(class_path.relative_to(OUT_ROOT))})
        matrix_qc_rows.append(qc)

    # Calendar-year expected operators from monthly matrices.
    annual_rows = []
    annual_matrices = {}
    for year in range(2018, 2023):
        selected = monthly_df[monthly_df["year"] == year]
        matrices = [monthly_matrices[(year, int(month))] for month in selected["month"]]
        weights = selected["days_in_month"].astype(float).tolist()
        annual_matrix = weighted_matrix_mean(matrices, weights)
        annual_path = ANNUAL_DIR / f"P_{year}_monthly_dayweighted_mean.npy"
        np.save(annual_path, annual_matrix)
        annual_matrices[year] = annual_matrix
        annual_rows.append(
            {
                "year": year,
                "aggregation": "day-weighted mean of 12 monthly P matrices",
                "assumption": "uniform daily source rate when applied to an annual F",
                "matrix_file": str(annual_path.relative_to(OUT_ROOT)),
                "max_abs_diff_vs_original_2018_P": float(np.max(np.abs(annual_matrix - original_p))),
                "frobenius_diff_vs_original_2018_P": float(np.linalg.norm(annual_matrix - original_p)),
            }
        )
        qc = matrix_qc(annual_matrix)
        qc.update({"matrix_id": f"annual_{year}", "matrix_file": str(annual_path.relative_to(OUT_ROOT))})
        matrix_qc_rows.append(qc)

    five_year_matrix = weighted_matrix_mean(
        [annual_matrices[year] for year in range(2018, 2023)],
        [366 if calendar.isleap(year) else 365 for year in range(2018, 2023)],
    )
    five_year_path = ANNUAL_DIR / "P_2018_2022_dayweighted_mean.npy"
    np.save(five_year_path, five_year_matrix)
    qc = matrix_qc(five_year_matrix)
    qc.update({"matrix_id": "annual_2018_2022_mean", "matrix_file": str(five_year_path.relative_to(OUT_ROOT))})
    matrix_qc_rows.append(qc)

    # An exact baseline-compatible matrix built from 2018 annual SWAT fluxes
    # after calibration. This should reproduce the original saved V2 P.
    eta_2018_calibrated = (annual_swat_eta * calibration).clip(0.0, 1.0)
    coeffs_2018 = build_month_coefficients(edges, branch_share, eta_2018_calibrated)
    p_2018_flux_calibrated = base.build_p_matrix(nodes, node_to_idx, coeffs_2018)
    p_2018_flux_path = ANNUAL_DIR / "P_2018_annual_flux_calibrated.npy"
    np.save(p_2018_flux_path, p_2018_flux_calibrated)
    annual_flux_max_abs_diff = float(np.max(np.abs(p_2018_flux_calibrated - original_p)))
    qc = matrix_qc(p_2018_flux_calibrated)
    qc.update({"matrix_id": "annual_2018_flux_calibrated", "matrix_file": str(p_2018_flux_path.relative_to(OUT_ROOT))})
    matrix_qc_rows.append(qc)

    # Reproducible bootstrap recipes. They preserve the calendar month but
    # sample the hydrological year within each month. Users can reconstruct an
    # annual P as the day-weighted mean of the selected monthly matrices.
    rng = np.random.default_rng(RANDOM_SEED)
    years = np.arange(2018, 2023)
    recipe_rows = []
    for draw in range(1, BOOTSTRAP_DRAWS + 1):
        selected_years = rng.choice(years, size=12, replace=True)
        row = {"draw": draw}
        for month, selected_year in enumerate(selected_years, start=1):
            row[f"month_{month:02d}_year"] = int(selected_year)
        recipe_rows.append(row)
    bootstrap_df = pd.DataFrame(recipe_rows)

    whole_year_df = pd.DataFrame(
        {
            "draw": np.arange(1, BOOTSTRAP_DRAWS + 1),
            "selected_hydrological_year": rng.choice(years, size=BOOTSTRAP_DRAWS, replace=True),
        }
    )

    # Write auditable tables and snapshots without altering any source file.
    original_mapping.to_csv(OUT_ROOT / "P_matrix_mapping.csv", index=False)
    monthly_df.to_csv(SUMMARY_DIR / "monthly_matrix_manifest.csv", index=False)
    pd.DataFrame(hydroclass_rows).to_csv(SUMMARY_DIR / "hydroclass_matrix_manifest.csv", index=False)
    pd.DataFrame(annual_rows).to_csv(SUMMARY_DIR / "annual_matrix_manifest.csv", index=False)
    pd.DataFrame(matrix_qc_rows).to_csv(SUMMARY_DIR / "matrix_quality_control.csv", index=False)
    pd.concat(coefficient_rows, ignore_index=True).to_csv(
        SUMMARY_DIR / "monthly_edge_coefficients.csv", index=False
    )
    monthly[[
        "yr", "mon", "gis_id", "N_in", "N_out", "eta_raw", "calibration_factor",
        "eta_adjusted_uncapped", "eta_adjusted", "was_eta_capped", "flo_out", "water_temp"
    ]].to_csv(SUMMARY_DIR / "monthly_node_transmission.csv", index=False)
    calibration.rename("calibration_factor").to_csv(SUMMARY_DIR / "annual_to_monthly_calibration.csv")
    bootstrap_df.to_csv(BOOTSTRAP_DIR / "month_stratified_bootstrap_selections.csv", index=False)
    whole_year_df.to_csv(BOOTSTRAP_DIR / "whole_year_bootstrap_selections.csv", index=False)

    validation = {
        "original_p_file": str(ORIGINAL_P_FILE),
        "original_p_sha256": sha256_file(ORIGINAL_P_FILE),
        "matrix_shape": list(original_p.shape),
        "node_order_matches_original_mapping": True,
        "original_rebuild_max_abs_diff": original_rebuild_max_abs_diff,
        "annual_2018_flux_calibrated_max_abs_diff": annual_flux_max_abs_diff,
        "monthly_matrix_count": len(monthly_matrices),
        "hydroclass_matrix_count": 3,
        "calendar_annual_matrix_count": 5,
        "bootstrap_recipe_draws": BOOTSTRAP_DRAWS,
        "random_seed": RANDOM_SEED,
        "hydrology_index_node": HYDRO_INDEX_NODE,
        "dry_threshold_m3s_q25": q25,
        "wet_threshold_m3s_q75": q75,
        "monthly_eta_raw_gt_one_count": int((monthly["eta_raw"] > 1.0).sum()),
        "monthly_eta_adjusted_capped_count": int(monthly["was_eta_capped"].sum()),
    }
    (SUMMARY_DIR / "validation_summary.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    readme = f"""# Monthly hydrological P-matrix ensemble

## Direct-use interface

Every `.npy` matrix in this folder uses the same `(478, 478)` shape, node order,
orientation and `float64` dtype as the original `P_matrix_2018_split_v5.npy`.
Existing calculations remain:

```python
P = np.load(matrix_file)
R = P @ F
```

Use `P_matrix_mapping.csv` to confirm row/column node order.

## Recommended matrix choices

- Baseline reproduction: `03_annual_matrices/P_2018_annual_flux_calibrated.npy`
- Individual hydrological months: `01_monthly_matrices/P_YYYY_MM.npy`
- Dry/normal/wet expected operators: `02_hydroclass_matrices/P_*_dayweighted_mean.npy`
- Calendar-year expected operators: `03_annual_matrices/P_YYYY_monthly_dayweighted_mean.npy`
- Five-year expected operator: `03_annual_matrices/P_2018_2022_dayweighted_mean.npy`

## Construction

Monthly node transmission is calculated from SWAT+ channel nitrogen fluxes:

`eta_raw = (orgn_out + no3_out + nh3_out + no2_out) / (orgn_in + no3_in + nh3_in + no2_in)`

Values above one are capped at the no-amplification boundary. A node-specific
calibration factor aligns the monthly definition with the original 2018 annual
matrix. Original branch split proportions are retained, including the artificial
four-way split at node 1.

Hydrological state is classified using monthly `flo_out` at node 1:

- dry: flow <= {q25:.6g} m3/s (25th percentile)
- normal: between the 25th and 75th percentiles
- wet: flow >= {q75:.6g} m3/s (75th percentile)

## Annual-F assumption

Day-weighted mean matrices may be multiplied by an annual source matrix `F`
only under the stated assumption that the source rate is uniform within the
year. If monthly source profiles become available, the preferred calculation is:

`R_annual = sum(P_month @ F_month for month in 1..12)`

## Bootstrap recipes

`04_bootstrap_recipes/month_stratified_bootstrap_selections.csv` contains
reproducible calendar-month-stratified selections. Reconstruct each annual
operator by loading the selected 12 monthly matrices and taking their
day-weighted mean. These draws are model realizations, not independent observed
replicates and should not be reported as sample size.

## Validation

- Original reconstruction max absolute difference: {original_rebuild_max_abs_diff:.6g}
- Calibrated 2018 annual-flux P max absolute difference: {annual_flux_max_abs_diff:.6g}
- Monthly matrices generated: {len(monthly_matrices)}
- Bootstrap recipes generated: {BOOTSTRAP_DRAWS}
"""
    (OUT_ROOT / "README.md").write_text(readme, encoding="utf-8")

    print("Monthly hydrological P ensemble completed.")
    print(f"Output root: {OUT_ROOT}")
    print(f"Monthly matrices: {len(monthly_matrices)}")
    print(f"Original rebuild max abs diff: {original_rebuild_max_abs_diff:.6g}")
    print(f"Calibrated annual-2018 max abs diff: {annual_flux_max_abs_diff:.6g}")


if __name__ == "__main__":
    main()
