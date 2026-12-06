# -*- coding: utf-8 -*-
"""
Small-magnitude hydrological sensitivity using retention scaling.

The earlier coefficient-scaling experiment perturbed the transmission
coefficient itself. Because the baseline coefficients are close to one, a
coefficient -10% case compounds into an unrealistically large retention case.

This script instead perturbs node-level retention:

    retention = 1 - sum(outgoing transmission coefficients)

Branch split proportions are preserved. A retention +/-10% perturbation changes
transmission only by the observed retention magnitude, typically 0.00x.
"""

from __future__ import annotations

import importlib.util
import sys
from itertools import product
from pathlib import Path

import numpy as np


BASE_SCRIPT = Path(__file__).with_name("run_hydrological_P_sensitivity.py")
SPEC = importlib.util.spec_from_file_location("p_sensitivity_base", BASE_SCRIPT)
base = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = base
SPEC.loader.exec_module(base)


RETENTION_OUT_ROOT = base.OUT_ROOT / "retention_scaled_small_perturbation"
base.OUT_ROOT = RETENTION_OUT_ROOT
base.DIRS = {
    "snapshot": RETENTION_OUT_ROOT / "01_inputs_snapshot",
    "matrices": RETENTION_OUT_ROOT / "02_matrices",
    "channel_phy": RETENTION_OUT_ROOT / "03_channel_results" / "phy",
    "channel_mrio": RETENTION_OUT_ROOT / "03_channel_results" / "mrio",
    "summary": RETENTION_OUT_ROOT / "04_summary_tables",
    "figures": RETENTION_OUT_ROOT / "05_figures",
}


def make_retention_scenarios():
    scenarios = [
        base.Scenario("baseline", "baseline", "Original retention and transmission", 1.0),
        base.Scenario(
            "global_retention_minus10_low_retention",
            "ret_m10",
            "All river-unit retention -10%; transmission changes by the small baseline retention magnitude",
            0.90,
        ),
        base.Scenario(
            "global_retention_plus10_high_retention",
            "ret_p10",
            "All river-unit retention +10%; transmission changes by the small baseline retention magnitude",
            1.10,
        ),
        base.Scenario(
            "global_retention_minus20_low_retention",
            "ret_m20",
            "All river-unit retention -20%; transmission changes by the small baseline retention magnitude",
            0.80,
        ),
        base.Scenario(
            "global_retention_plus20_high_retention",
            "ret_p20",
            "All river-unit retention +20%; transmission changes by the small baseline retention magnitude",
            1.20,
        ),
    ]

    for region, label in [
        ("Topological_Upstream", "up"),
        ("Topological_Midstream", "mid"),
        ("Topological_Downstream", "down"),
    ]:
        scenarios.append(
            base.Scenario(
                f"{region}_retention_minus10",
                f"{label}_ret_m10",
                f"{region} retention -10%; branch split proportions preserved",
                1.0,
                {region: 0.90},
            )
        )
        scenarios.append(
            base.Scenario(
                f"{region}_retention_plus10",
                f"{label}_ret_p10",
                f"{region} retention +10%; branch split proportions preserved",
                1.0,
                {region: 1.10},
            )
        )

    for multipliers in product([0.90, 1.10], repeat=3):
        if multipliers in [(0.90, 0.90, 0.90), (1.10, 1.10, 1.10)]:
            continue
        up, mid, down = multipliers
        code = (
            f"het_ret_u{'m' if up < 1 else 'p'}"
            f"_m{'m' if mid < 1 else 'p'}"
            f"_d{'m' if down < 1 else 'p'}"
        )
        desc = (
            "Spatial heterogeneous retention +/-10%: "
            f"upstream {up:.2f}, midstream {mid:.2f}, downstream {down:.2f}"
        )
        scenarios.append(
            base.Scenario(
                code,
                code,
                desc,
                1.0,
                {
                    "Topological_Upstream": up,
                    "Topological_Midstream": mid,
                    "Topological_Downstream": down,
                },
            )
        )
    return scenarios


def build_retention_scaled_coefficients(edges, partitions, scenario):
    part_map = dict(zip(partitions["Node_ID"], partitions["topological_region"]))
    coeffs = edges.copy()
    coeffs["topological_region"] = coeffs["from_node"].map(part_map).fillna("Topological_Downstream")

    node_base_t = coeffs.groupby("from_node")["base_coeff"].transform("sum")
    coeffs["node_base_total_transmission"] = node_base_t
    coeffs["node_base_retention"] = (1.0 - node_base_t).clip(lower=0.0, upper=1.0)

    coeffs["multiplier"] = scenario.default_multiplier
    if scenario.topo_region_multipliers:
        for region, multiplier in scenario.topo_region_multipliers.items():
            coeffs.loc[coeffs["topological_region"] == region, "multiplier"] = multiplier

    coeffs["node_scenario_retention"] = (
        coeffs["node_base_retention"] * coeffs["multiplier"]
    ).clip(lower=0.0, upper=1.0)
    coeffs["node_scenario_total_transmission"] = 1.0 - coeffs["node_scenario_retention"]

    coeffs["transmission_scale"] = np.where(
        coeffs["node_base_total_transmission"] > 0,
        coeffs["node_scenario_total_transmission"] / coeffs["node_base_total_transmission"],
        0.0,
    )
    coeffs["scenario_coeff"] = coeffs["base_coeff"] * coeffs["transmission_scale"]

    # Compatibility with the base summary writer.
    coeffs["raw_coeff"] = coeffs["scenario_coeff"]
    coeffs["raw_sum_by_node"] = coeffs["node_scenario_total_transmission"]
    coeffs["mass_cap_scale"] = 1.0
    coeffs["was_mass_capped"] = False
    coeffs["scenario"] = scenario.name
    coeffs["scenario_short"] = scenario.short_name
    return coeffs


base.make_scenarios = make_retention_scenarios
base.build_coefficients = build_retention_scaled_coefficients


if __name__ == "__main__":
    base.main()
