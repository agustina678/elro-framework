# -*- coding: utf-8 -*-
"""Build annual hydrological propagation matrices from SWAT yearly outputs.

This script creates a year-by-year P-matrix set for the 2018-2021
uncertainty design. It keeps the original V2 interface unchanged:

    R = P @ F

The topology, node order and branch split proportions are inherited from the
saved 2018 V2 matrix. Annual SWAT+ channel nitrogen inflow/outflow changes the
node-level total transmission for each year. A node-specific calibration
factor makes the 2018 annual SWAT-derived matrix reproduce the original V2 P.
"""

from __future__ import annotations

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
SWAT_YEARLY_FILE = PROJECT_ROOT / "M3 EE-MRIO" / "SWAT" / "Output" / "Total" / "channel_sd_yr.txt"

OUT_ROOT = U2_ROOT / "annual_hydrology_P_by_year"
SNAPSHOT_DIR = OUT_ROOT / "00_inputs_snapshot"
MATRIX_DIR = OUT_ROOT / "01_annual_matrices"
SUMMARY_DIR = OUT_ROOT / "02_summary_tables"

YEARS = (2018, 2019, 2020, 2021)
N_SPECIES = ("orgn", "no3", "nh3", "no2")


def load_base_module():
    spec = importlib.util.spec_from_file_location("u2_base_annual_by_year", BASE_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def ensure_output_dirs() -> None:
    for directory in (SNAPSHOT_DIR, MATRIX_DIR, SUMMARY_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_swat_channel(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=r"\s+", skiprows=[0, 2], engine="python")
    for side in ("in", "out"):
        cols = [f"{species}_{side}" for species in N_SPECIES]
        missing = [col for col in cols if col not in df.columns]
        if missing:
            raise KeyError(f"Missing SWAT nitrogen columns in {path}: {missing}")
        df[f"N_{side}"] = df[cols].sum(axis=1)
    df["eta_raw"] = np.where(df["N_in"] > 0, df["N_out"] / df["N_in"], np.nan)
    return df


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


def build_year_coefficients(
    edges: pd.DataFrame,
    branch_share: pd.Series,
    original_node_eta: pd.Series,
    eta_by_node: pd.Series,
) -> pd.DataFrame:
    coeffs = edges.copy()
    coeffs["branch_share"] = branch_share.to_numpy()
    coeffs["node_year_eta"] = coeffs["from_node"].map(eta_by_node)
    coeffs["node_year_eta"] = coeffs["node_year_eta"].fillna(
        coeffs["from_node"].map(original_node_eta)
    )
    coeffs["scenario_coeff"] = coeffs["branch_share"] * coeffs["node_year_eta"]
    coeffs["scenario_coeff"] = coeffs["scenario_coeff"].clip(lower=0.0)

    node_sum = coeffs.groupby("from_node")["scenario_coeff"].transform("sum")
    cap_scale = np.where(node_sum > 1.0, 1.0 / node_sum, 1.0)
    coeffs["scenario_coeff"] *= cap_scale
    coeffs["node_coeff_sum"] = coeffs.groupby("from_node")["scenario_coeff"].transform("sum")
    coeffs["was_mass_capped"] = node_sum > 1.0 + 1e-12
    return coeffs


def terminal_total(matrix: np.ndarray, source: np.ndarray, terminal_indices: list[int]) -> float:
    routed = matrix @ source
    return float(routed[terminal_indices, :].sum())


def regional_share_rows(
    base,
    matrix: np.ndarray,
    source: np.ndarray,
    cities: list[str],
    terminal_indices: list[int],
    year: int,
    perspective: str,
    baseline_total: float,
) -> dict:
    terminal_by_city = (matrix @ source)[terminal_indices, :].sum(axis=0)
    total = float(terminal_by_city.sum())
    region_totals = {region: 0.0 for region in ("Upstream", "Midstream", "GBA_Core", "Outside_PRB")}
    for city, value in zip(cities, terminal_by_city):
        region_totals[base.city_region(city)] += float(value)
    row = {
        "year": year,
        "perspective": perspective,
        "terminal_delivery_tN": total,
        "terminal_delivery_GgN": total / 1000.0,
        "change_pct_vs_original_2018_P": (total / baseline_total - 1.0) * 100.0 if baseline_total else np.nan,
    }
    for region, value in region_totals.items():
        row[f"{region}_tN"] = value
        row[f"{region}_pct"] = value / total * 100.0 if total else np.nan
    return row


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

    original_coeffs = edges.copy()
    original_coeffs["scenario_coeff"] = original_coeffs["base_coeff"]
    rebuilt_original = base.build_p_matrix(nodes, node_to_idx, original_coeffs)
    original_rebuild_max_abs_diff = float(np.max(np.abs(rebuilt_original - original_p)))

    yearly = read_swat_channel(SWAT_YEARLY_FILE)
    yearly = yearly[yearly["yr"].isin(YEARS)].copy()
    expected_rows = len(YEARS) * 477
    if len(yearly) != expected_rows:
        raise ValueError(f"Expected {expected_rows:,} yearly rows, found {len(yearly):,}.")

    annual_swat_eta_2018 = yearly.loc[yearly["yr"] == 2018].set_index("gis_id")["eta_raw"].clip(0.0, 1.0)
    calibration = (
        original_node_eta / annual_swat_eta_2018.reindex(original_node_eta.index)
    ).replace([np.inf, -np.inf], np.nan)
    calibration = calibration.fillna(1.0)

    physical_f, physical_cities = base.build_phy_f_matrix(df_topo, nodes, node_to_idx)
    mrio_f, mrio_cities = base.build_mrio_f_matrix(df_topo, nodes, node_to_idx)
    terminal_indices = [node_to_idx[node] for node in base.TERMINAL_OUTLETS]
    baseline_totals = {
        "Physical_Source": terminal_total(original_p, physical_f, terminal_indices),
        "MRIO_Consumption": terminal_total(original_p, mrio_f, terminal_indices),
    }

    manifest_rows = []
    qc_rows = []
    node_rows = []
    edge_rows = []
    delivery_rows = []
    regional_rows = []

    for year in YEARS:
        group = yearly[yearly["yr"] == year].copy()
        group["calibration_factor"] = group["gis_id"].map(calibration).fillna(1.0)
        group["eta_adjusted_uncapped"] = group["eta_raw"] * group["calibration_factor"]
        group["eta_adjusted"] = group["eta_adjusted_uncapped"].clip(0.0, 1.0)
        group["was_eta_capped"] = group["eta_adjusted_uncapped"] > 1.0

        eta_by_node = group.set_index("gis_id")["eta_adjusted"]
        coeffs = build_year_coefficients(edges, branch_share, original_node_eta, eta_by_node)
        max_node_coeff_sum = float(coeffs.groupby("from_node")["scenario_coeff"].sum().max())
        if max_node_coeff_sum > 1.0 + 1e-12:
            raise ValueError(f"Mass-conservation failure for {year}.")

        matrix = base.build_p_matrix(nodes, node_to_idx, coeffs)
        matrix_path = MATRIX_DIR / f"P_{year}_annual_flux_calibrated.npy"
        np.save(matrix_path, matrix)

        max_abs_diff = float(np.max(np.abs(matrix - original_p)))
        manifest_rows.append(
            {
                "year": year,
                "aggregation": "annual SWAT channel nitrogen flux",
                "assumption": "annual node transmission from channel_sd_yr; original branch split proportions retained",
                "matrix_file": str(matrix_path.relative_to(OUT_ROOT)),
                "max_abs_diff_vs_original_2018_P": max_abs_diff,
                "frobenius_diff_vs_original_2018_P": float(np.linalg.norm(matrix - original_p)),
                "mean_eta_adjusted": float(group["eta_adjusted"].mean()),
                "median_eta_adjusted": float(group["eta_adjusted"].median()),
                "eta_cap_count": int(group["was_eta_capped"].sum()),
                "max_node_coeff_sum": max_node_coeff_sum,
            }
        )

        qc = matrix_qc(matrix)
        qc.update({"year": year, "matrix_file": str(matrix_path.relative_to(OUT_ROOT))})
        qc_rows.append(qc)

        node_export = group[
            [
                "yr",
                "gis_id",
                "N_in",
                "N_out",
                "eta_raw",
                "calibration_factor",
                "eta_adjusted_uncapped",
                "eta_adjusted",
                "was_eta_capped",
                "flo_in",
                "flo_out",
                "water_temp",
            ]
        ].copy()
        node_rows.append(node_export)

        compact = coeffs[
            [
                "from_node",
                "to_node",
                "branch_in",
                "branch_out",
                "base_coeff",
                "branch_share",
                "node_year_eta",
                "scenario_coeff",
                "node_coeff_sum",
                "was_mass_capped",
            ]
        ].copy()
        compact.insert(0, "year", year)
        edge_rows.append(compact)

        for perspective, source, cities in [
            ("Physical_Source", physical_f, physical_cities),
            ("MRIO_Consumption", mrio_f, mrio_cities),
        ]:
            total = terminal_total(matrix, source, terminal_indices)
            delivery_rows.append(
                {
                    "year": year,
                    "perspective": perspective,
                    "terminal_delivery_tN": total,
                    "terminal_delivery_GgN": total / 1000.0,
                    "change_pct_vs_original_2018_P": (
                        total / baseline_totals[perspective] - 1.0
                    )
                    * 100.0,
                }
            )
            regional_rows.append(
                regional_share_rows(
                    base,
                    matrix,
                    source,
                    cities,
                    terminal_indices,
                    year,
                    perspective,
                    baseline_totals[perspective],
                )
            )

    original_mapping.to_csv(OUT_ROOT / "P_matrix_mapping.csv", index=False)
    pd.DataFrame(manifest_rows).to_csv(SUMMARY_DIR / "annual_matrix_manifest.csv", index=False)
    pd.DataFrame(qc_rows).to_csv(SUMMARY_DIR / "matrix_quality_control.csv", index=False)
    pd.concat(node_rows, ignore_index=True).to_csv(SUMMARY_DIR / "annual_node_transmission.csv", index=False)
    pd.concat(edge_rows, ignore_index=True).to_csv(SUMMARY_DIR / "annual_edge_coefficients.csv", index=False)
    pd.DataFrame(delivery_rows).to_csv(SUMMARY_DIR / "terminal_delivery_by_annual_P.csv", index=False)
    pd.DataFrame(regional_rows).to_csv(SUMMARY_DIR / "terminal_regional_share_by_annual_P.csv", index=False)
    calibration.rename("calibration_factor").to_csv(SUMMARY_DIR / "annual_2018_calibration.csv")

    (SNAPSHOT_DIR / "input_files.json").write_text(
        json.dumps(
            {
                "original_p_file": str(ORIGINAL_P_FILE),
                "original_p_sha256": sha256_file(ORIGINAL_P_FILE),
                "original_mapping_file": str(ORIGINAL_MAPPING_FILE),
                "swat_yearly_file": str(SWAT_YEARLY_FILE),
                "swat_yearly_sha256": sha256_file(SWAT_YEARLY_FILE),
                "topology_file": str(base.TOPO_FILE),
                "years": list(YEARS),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    validation = {
        "matrix_shape": list(original_p.shape),
        "node_order_matches_original_mapping": True,
        "original_rebuild_max_abs_diff": original_rebuild_max_abs_diff,
        "annual_2018_flux_calibrated_max_abs_diff": manifest_rows[0]["max_abs_diff_vs_original_2018_P"],
        "annual_matrix_count": len(YEARS),
        "years": list(YEARS),
        "terminal_outlets": base.TERMINAL_OUTLETS,
        "all_generated_matrices_finite": bool(pd.DataFrame(qc_rows)["finite"].all()),
        "physical_baseline_terminal_delivery_tN": baseline_totals["Physical_Source"],
        "mrio_baseline_terminal_delivery_tN": baseline_totals["MRIO_Consumption"],
    }
    (SUMMARY_DIR / "validation_summary.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    readme = """# Annual hydrological P matrices by year

This folder contains annual SWAT-derived hydrological propagation matrices for
2018-2021. These matrices keep the same shape, node order, orientation and
dtype as the original V2 `P_matrix_2018_split_v5.npy`, so downstream
calculations can still use `R = P @ F`.

## Construction

For each year, node-level transmission is calculated from SWAT+ annual channel
nitrogen fluxes:

`eta_raw = (orgn_out + no3_out + nh3_out + no2_out) / (orgn_in + no3_in + nh3_in + no2_in)`

The original V2 branch split proportions are retained. A node-specific
calibration factor derived from 2018 annual SWAT fluxes reproduces the original
2018 V2 matrix, and the same factor is then applied to 2019-2021. Values above
one are capped at the no-amplification boundary.

## Main outputs

- `01_annual_matrices/P_YYYY_annual_flux_calibrated.npy`
- `02_summary_tables/annual_matrix_manifest.csv`
- `02_summary_tables/annual_node_transmission.csv`
- `02_summary_tables/annual_edge_coefficients.csv`
- `02_summary_tables/terminal_delivery_by_annual_P.csv`
- `02_summary_tables/terminal_regional_share_by_annual_P.csv`

The terminal-delivery tables are interface checks using the existing V2
physical and MRIO source matrices. They do not replace the later annual
inventory/MRIO source reconstruction.
"""
    (OUT_ROOT / "README.md").write_text(readme, encoding="utf-8")

    print("Annual hydrological P matrices completed.")
    print(f"Output root: {OUT_ROOT}")
    print(pd.DataFrame(manifest_rows).to_string(index=False))
    print(pd.DataFrame(delivery_rows).to_string(index=False))


if __name__ == "__main__":
    main()
