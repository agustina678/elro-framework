# -*- coding: utf-8 -*-
"""Validate generated monthly P matrices against the original F interfaces."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


import os
PROJECT_ROOT = Path(os.environ.get("ELRO_PRB_DATA_ROOT", Path(__file__).resolve().parent))
U2_ROOT = PROJECT_ROOT / "M7 uncertainty" / "U2_Hydrological propagation matrix"
BUILDER_SCRIPT = U2_ROOT / "00_scripts" / "build_monthly_hydrological_P_ensemble.py"
OUT_ROOT = U2_ROOT / "monthly_hydrology_P_ensemble"
SUMMARY_DIR = OUT_ROOT / "05_summary_tables"


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def terminal_total(matrix: np.ndarray, source: np.ndarray, terminal_indices: list[int]) -> float:
    routed = matrix @ source
    return float(routed[terminal_indices, :].sum())


def main() -> None:
    builder = load_module(BUILDER_SCRIPT, "monthly_p_builder_validation")
    base = builder.load_base_module()
    df_topo, nodes, node_to_idx, _ = base.load_topology()

    original_p = np.load(builder.ORIGINAL_P_FILE)
    calibrated_p = np.load(OUT_ROOT / "03_annual_matrices" / "P_2018_annual_flux_calibrated.npy")
    terminal_indices = [node_to_idx[node] for node in base.TERMINAL_OUTLETS]

    physical_f, physical_cities = base.build_phy_f_matrix(df_topo, nodes, node_to_idx)
    mrio_f, _ = base.build_mrio_f_matrix(df_topo, nodes, node_to_idx)
    sources = {"physical_N_chain": physical_f, "MRIO_supply_chain": mrio_f}

    interface_rows = []
    delivery_rows = []
    monthly_manifest = pd.read_csv(SUMMARY_DIR / "monthly_matrix_manifest.csv")

    for source_name, source in sources.items():
        original_result = original_p @ source
        calibrated_result = calibrated_p @ source
        baseline_total = float(original_result[terminal_indices, :].sum())
        interface_rows.append(
            {
                "source_interface": source_name,
                "F_rows": int(source.shape[0]),
                "F_columns": int(source.shape[1]),
                "baseline_terminal_delivery_tN": baseline_total,
                "calibrated_R_max_abs_diff": float(np.max(np.abs(calibrated_result - original_result))),
                "calibrated_terminal_change_pct": (
                    terminal_total(calibrated_p, source, terminal_indices) / baseline_total - 1.0
                )
                * 100.0,
            }
        )

        for row in monthly_manifest.itertuples(index=False):
            matrix = np.load(OUT_ROOT / row.matrix_file)
            total = terminal_total(matrix, source, terminal_indices)
            delivery_rows.append(
                {
                    "source_interface": source_name,
                    "matrix_group": "monthly",
                    "matrix_id": f"{int(row.year)}-{int(row.month):02d}",
                    "hydrology_class": row.hydrology_class,
                    "terminal_delivery_tN": total,
                    "change_pct_vs_original_2018_P": (total / baseline_total - 1.0) * 100.0,
                }
            )

        for hydro_class in ("dry", "normal", "wet"):
            relative_path = Path("02_hydroclass_matrices") / f"P_{hydro_class}_dayweighted_mean.npy"
            matrix = np.load(OUT_ROOT / relative_path)
            total = terminal_total(matrix, source, terminal_indices)
            delivery_rows.append(
                {
                    "source_interface": source_name,
                    "matrix_group": "hydrology_class",
                    "matrix_id": hydro_class,
                    "hydrology_class": hydro_class,
                    "terminal_delivery_tN": total,
                    "change_pct_vs_original_2018_P": (total / baseline_total - 1.0) * 100.0,
                }
            )

        for year in range(2018, 2023):
            relative_path = Path("03_annual_matrices") / f"P_{year}_monthly_dayweighted_mean.npy"
            matrix = np.load(OUT_ROOT / relative_path)
            total = terminal_total(matrix, source, terminal_indices)
            delivery_rows.append(
                {
                    "source_interface": source_name,
                    "matrix_group": "calendar_year",
                    "matrix_id": str(year),
                    "hydrology_class": "",
                    "terminal_delivery_tN": total,
                    "change_pct_vs_original_2018_P": (total / baseline_total - 1.0) * 100.0,
                }
            )

    # Regional-share sensitivity at the terminal outlets for the physical
    # nitrogen-chain interface. This directly supports manuscript statements
    # about the upstream contribution at the river mouth.
    regional_rows = []
    physical_baseline_total = terminal_total(original_p, physical_f, terminal_indices)
    matrix_records = [("baseline", "original_2018_P", "", original_p)]
    for row in monthly_manifest.itertuples(index=False):
        matrix_records.append(
            (
                "monthly",
                f"{int(row.year)}-{int(row.month):02d}",
                row.hydrology_class,
                np.load(OUT_ROOT / row.matrix_file),
            )
        )
    for hydro_class in ("dry", "normal", "wet"):
        matrix_records.append(
            (
                "hydrology_class",
                hydro_class,
                hydro_class,
                np.load(OUT_ROOT / "02_hydroclass_matrices" / f"P_{hydro_class}_dayweighted_mean.npy"),
            )
        )
    for year in range(2018, 2023):
        matrix_records.append(
            (
                "calendar_year",
                str(year),
                "",
                np.load(OUT_ROOT / "03_annual_matrices" / f"P_{year}_monthly_dayweighted_mean.npy"),
            )
        )

    for matrix_group, matrix_id, hydro_class, matrix in matrix_records:
        terminal_by_city = (matrix @ physical_f)[terminal_indices, :].sum(axis=0)
        region_totals = {region: 0.0 for region in ("Upstream", "Midstream", "GBA_Core", "Outside_PRB")}
        for city, value in zip(physical_cities, terminal_by_city):
            region_totals[base.city_region(city)] += float(value)
        total = float(terminal_by_city.sum())
        row = {
            "matrix_group": matrix_group,
            "matrix_id": matrix_id,
            "hydrology_class": hydro_class,
            "terminal_delivery_tN": total,
            "terminal_change_pct_vs_original_2018_P": (total / physical_baseline_total - 1.0) * 100.0,
        }
        for region, value in region_totals.items():
            row[f"{region}_tN"] = value
            row[f"{region}_pct"] = value / total * 100.0 if total else np.nan
        regional_rows.append(row)

    # Identify the two representative cross-sections from the published
    # baseline load/share pairs, then evaluate the same locations under every
    # generated hydrological operator.
    upstream_mask = np.asarray([base.city_region(city) == "Upstream" for city in physical_cities])
    baseline_by_node = original_p @ physical_f
    baseline_node_total_gg = baseline_by_node.sum(axis=1) / 1000.0
    baseline_node_upstream_pct = np.divide(
        baseline_by_node[:, upstream_mask].sum(axis=1) * 100.0,
        baseline_by_node.sum(axis=1),
        out=np.full(len(nodes), np.nan),
        where=baseline_by_node.sum(axis=1) > 0,
    )
    targets = {
        "upstream_representative": (276.8, 97.13),
        "midstream_representative": (486.0, 82.68),
    }
    crosssection_ids = {}
    identification_rows = []
    for section_name, (target_total, target_share) in targets.items():
        score = (
            np.abs(baseline_node_total_gg - target_total) / target_total
            + np.abs(baseline_node_upstream_pct - target_share) / 100.0
        )
        best_indices = np.argsort(np.nan_to_num(score, nan=np.inf))[:5]
        crosssection_ids[section_name] = int(nodes[int(best_indices[0])])
        for rank, idx in enumerate(best_indices, start=1):
            identification_rows.append(
                {
                    "section": section_name,
                    "candidate_rank": rank,
                    "node_id": int(nodes[int(idx)]),
                    "baseline_total_Gg": float(baseline_node_total_gg[int(idx)]),
                    "baseline_upstream_pct": float(baseline_node_upstream_pct[int(idx)]),
                    "target_total_Gg": target_total,
                    "target_upstream_pct": target_share,
                    "matching_score": float(score[int(idx)]),
                }
            )

    crosssection_rows = []
    for section_name, node_id in crosssection_ids.items():
        node_idx = node_to_idx[node_id]
        for matrix_group, matrix_id, hydro_class, matrix in matrix_records:
            node_by_city = (matrix @ physical_f)[node_idx, :]
            total = float(node_by_city.sum())
            crosssection_rows.append(
                {
                    "section": section_name,
                    "node_id": node_id,
                    "matrix_group": matrix_group,
                    "matrix_id": matrix_id,
                    "hydrology_class": hydro_class,
                    "total_Gg": total / 1000.0,
                    "upstream_pct": float(node_by_city[upstream_mask].sum() / total * 100.0),
                }
            )

    interface_df = pd.DataFrame(interface_rows)
    delivery_df = pd.DataFrame(delivery_rows)
    regional_df = pd.DataFrame(regional_rows)
    crosssection_df = pd.DataFrame(crosssection_rows)
    summary_rows = []
    for (source_name, matrix_group), group in delivery_df.groupby(["source_interface", "matrix_group"]):
        changes = group["change_pct_vs_original_2018_P"]
        summary_rows.append(
            {
                "source_interface": source_name,
                "matrix_group": matrix_group,
                "scenario_count": int(len(group)),
                "change_pct_min": float(changes.min()),
                "change_pct_p05": float(changes.quantile(0.05)),
                "change_pct_median": float(changes.median()),
                "change_pct_p95": float(changes.quantile(0.95)),
                "change_pct_max": float(changes.max()),
            }
        )

    interface_df.to_csv(SUMMARY_DIR / "original_F_interface_validation.csv", index=False)
    delivery_df.to_csv(SUMMARY_DIR / "terminal_delivery_by_generated_P.csv", index=False)
    regional_df.to_csv(SUMMARY_DIR / "terminal_regional_share_by_generated_P.csv", index=False)
    pd.DataFrame(identification_rows).to_csv(
        SUMMARY_DIR / "representative_crosssection_identification.csv", index=False
    )
    crosssection_df.to_csv(
        SUMMARY_DIR / "representative_crosssection_by_generated_P.csv", index=False
    )
    pd.DataFrame(summary_rows).to_csv(SUMMARY_DIR / "terminal_delivery_uncertainty_summary.csv", index=False)

    result = {
        "source_interfaces_tested": list(sources),
        "terminal_nodes": base.TERMINAL_OUTLETS,
        "all_generated_R_finite": bool(np.isfinite(delivery_df["terminal_delivery_tN"]).all()),
        "max_calibrated_R_abs_diff": float(interface_df["calibrated_R_max_abs_diff"].max()),
    }
    (SUMMARY_DIR / "interface_validation_summary.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("Original F interface validation completed.")
    print(interface_df.to_string(index=False))
    print(pd.DataFrame(summary_rows).to_string(index=False))


if __name__ == "__main__":
    main()
