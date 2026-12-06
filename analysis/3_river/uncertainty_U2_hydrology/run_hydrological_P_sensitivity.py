# -*- coding: utf-8 -*-
"""
Hydrological propagation matrix sensitivity experiments.

This script reproduces the V2 reduced-form routing workflow, perturbs the
river-unit transmission coefficients, and exports robustness diagnostics.
It does not modify any M5/M6 baseline files.
"""

from __future__ import annotations

import json
import math
import shutil
from collections import defaultdict, deque
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Tuple

import numpy as np
import pandas as pd


import os
PROJECT_ROOT = Path(os.environ.get("ELRO_PRB_DATA_ROOT", Path(__file__).resolve().parent))
M5_V2 = PROJECT_ROOT / "M5 efficiency" / "lsu+city_outcome" / "V2"
M5_ROOT = PROJECT_ROOT / "M5 efficiency"
M6_ROOT = PROJECT_ROOT / "M6.2analysis"
OUT_ROOT = PROJECT_ROOT / "M7 uncertainty" / "U2_Hydrological propagation matrix"

TOPO_FILE = M5_V2 / "N_summary_by_year_v2.xlsx"
SAVED_P_FILE = M5_V2 / "P_matrix_2018_split_v5.npy"
SAVED_MAPPING_FILE = M5_V2 / "P_matrix_2018_split_v5_mapping.csv"
MRIO_FLOW_FILE = M5_ROOT / "LSU_Discharge_MRIO_Flow_2018_POPULATION.xlsx"

POP_DIR = next(PROJECT_ROOT.glob("*pop2020*"))


def find_pop_ratio_file() -> Path:
    for path in POP_DIR.glob("PRBpop*.xlsx"):
        try:
            cols = pd.read_excel(path, sheet_name=0, nrows=0).columns
        except Exception:
            continue
        lowered = [str(col).lower() for col in cols]
        has_lsu_total = "lsupop_sum" in lowered
        has_intersection_pop = any(
            "popsum" in col and "lsu" not in col and "city" not in col for col in lowered
        )
        if has_lsu_total and has_intersection_pop and "gis_id" in lowered:
            return path
    raise FileNotFoundError(f"Could not locate LSU-city population intersection file in {POP_DIR}")


POP_RATIO_FILE = find_pop_ratio_file()

CEB_ATTR_FILE = M6_ROOT / "CEB_Attribution_Results" / "CEB_City_Attribution_Topological.xlsx"
HYP_ATTR_FILE = (
    M6_ROOT
    / "CEB_Attribution_Results"
    / "Hypoxia_Attribution_Results"
    / "Bottom_Hypoxia_City_Attribution.xlsx"
)

DIRS = {
    "snapshot": OUT_ROOT / "01_inputs_snapshot",
    "matrices": OUT_ROOT / "02_matrices",
    "channel_phy": OUT_ROOT / "03_channel_results" / "phy",
    "channel_mrio": OUT_ROOT / "03_channel_results" / "mrio",
    "summary": OUT_ROOT / "04_summary_tables",
    "figures": OUT_ROOT / "05_figures",
}

TERMINAL_OUTLETS = [1001, 96, 206, 226]
HUB_ID = 1

GBA_CORE_CITIES = {
    "Dongguan",
    "Foshan",
    "Guangzhou",
    "Huizhou",
    "Jiangmen",
    "Shenzhen",
    "Zhongshan",
    "Zhuhai",
}

MIDSTREAM_CITIES = {
    "Ganzhou",
    "Heyuan",
    "Shaoguan",
    "Chenzhou",
    "Meizhou",
    "Yangjiang",
    "Yunfu",
    "Zhaoqing",
    "Qingyuan",
    "Maoming",
    "Guigang",
    "Guilin",
    "Hezhou",
    "Huaihua",
    "Shaoyang",
    "Wuzhou",
    "Yongzhou",
    "Yuulin",
}

UPSTREAM_CITIES = {
    "Anshun",
    "Baise",
    "Bijie",
    "Chongzuo",
    "Guiyang",
    "Honghe",
    "Kunming",
    "Liupanshui",
    "Qiandongnan",
    "Qiannan",
    "Qianxinan",
    "Qujing",
    "Wenshan",
    "Yuxi",
    "Hechi",
    "Fangchenggang",
    "Laibin",
    "Liuzhou",
    "Nanning",
    "Qinzhou",
}


CITY_RENAME = {
    "Qiandongnan Miao And Dong": "Qiandongnan",
    "Qiandongnan Miao and Dong": "Qiandongnan",
    "Qianxinan Buyei And Miao": "Qianxinan",
    "Qianxinan Buyei and Miao": "Qianxinan",
    "Qiannan Buyei And Miao": "Qiannan",
    "Qiannan Buyei and Miao": "Qiannan",
    "Honghe Hani And Yi": "Honghe",
    "Honghe Hani and Yi": "Honghe",
    "Wenshan Zhuang And Miao": "Wenshan",
    "Wenshan Zhuang and Miao": "Wenshan",
    "Dehong Dai And Jingpo": "Dehong",
    "Dehong Dai and Jingpo": "Dehong",
    "Dali Bai": "Dali",
    "Chuxiong Yi": "Chuxiong",
    "Xishuangbanna Dai": "Xishuangbanna",
}


def clean_city_name(value: object) -> str:
    if pd.isna(value):
        return "Unknown"
    name = str(value).strip()
    if not name:
        return "Unknown"
    # Preserve unusual encodings in the MRIO city list, but normalize common PRB names.
    title_name = name.title()
    return CITY_RENAME.get(name, CITY_RENAME.get(title_name, title_name))


def city_region(city: object) -> str:
    name = clean_city_name(city)
    if name in GBA_CORE_CITIES:
        return "GBA_Core"
    if name in MIDSTREAM_CITIES:
        return "Midstream"
    if name in UPSTREAM_CITIES:
        return "Upstream"
    return "Outside_PRB"


@dataclass(frozen=True)
class Scenario:
    name: str
    short_name: str
    description: str
    default_multiplier: float = 1.0
    topo_region_multipliers: Mapping[str, float] | None = None


def make_scenarios() -> List[Scenario]:
    scenarios = [
        Scenario("baseline", "baseline", "Original transmission coefficients", 1.0),
        Scenario("global_plus10_low_retention", "glob_p10", "All coefficients +10%", 1.10),
        Scenario("global_minus10_high_retention", "glob_m10", "All coefficients -10%", 0.90),
        Scenario("global_plus20_low_retention", "glob_p20", "All coefficients +20%", 1.20),
        Scenario("global_minus20_high_retention", "glob_m20", "All coefficients -20%", 0.80),
    ]

    for region, label in [
        ("Topological_Upstream", "up"),
        ("Topological_Midstream", "mid"),
        ("Topological_Downstream", "down"),
    ]:
        scenarios.append(
            Scenario(
                f"{region}_plus10",
                f"{label}_p10",
                f"{region} coefficients +10%",
                1.0,
                {region: 1.10},
            )
        )
        scenarios.append(
            Scenario(
                f"{region}_minus10",
                f"{label}_m10",
                f"{region} coefficients -10%",
                1.0,
                {region: 0.90},
            )
        )

    # Mixed spatially heterogeneous cases. Global +/- cases already cover +++ and ---.
    for signs in product([1.10, 0.90], repeat=3):
        if signs in [(1.10, 1.10, 1.10), (0.90, 0.90, 0.90)]:
            continue
        up, mid, down = signs
        code = f"het_u{'p' if up > 1 else 'm'}_m{'p' if mid > 1 else 'm'}_d{'p' if down > 1 else 'm'}"
        desc = (
            "Spatial heterogeneous +/-10%: "
            f"upstream {up:.2f}, midstream {mid:.2f}, downstream {down:.2f}"
        )
        scenarios.append(
            Scenario(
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


def ensure_dirs() -> None:
    for path in DIRS.values():
        path.mkdir(parents=True, exist_ok=True)


def as_node_id(value: object) -> int | None:
    if pd.isna(value) or str(value).lower() == "outlet":
        return None
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def load_topology() -> Tuple[pd.DataFrame, List[int], Dict[int, int], Dict[int, list]]:
    df_topo = pd.read_excel(TOPO_FILE, sheet_name="topo")
    raw_nodes = set(df_topo["flowin_gis_id"]).union(set(df_topo["obj_gisid"]))
    nodes = sorted({n for value in raw_nodes if (n := as_node_id(value)) is not None})
    node_to_idx = {node: idx for idx, node in enumerate(nodes)}

    downstream: Dict[int, list] = defaultdict(list)
    for row in df_topo.itertuples(index=False):
        row_dict = row._asdict()
        u = as_node_id(row_dict["flowin_gis_id"])
        v = as_node_id(row_dict["obj_gisid"])
        if u is None or u not in node_to_idx or v is None or v not in node_to_idx:
            continue
        branch_in = float(row_dict.get("_5", row_dict.get("2018total_in", 0)) or 0)
        branch_out = float(row_dict.get("_6", row_dict.get("2018total_out", 0)) or 0)
        downstream[u].append({"next": v, "in": branch_in, "out": branch_out})

    return df_topo, nodes, node_to_idx, downstream


def get_col(row_dict: Mapping[str, object], desired: str, fallback_pos: int) -> object:
    if desired in row_dict:
        return row_dict[desired]
    # itertuples renames invalid identifiers to positional names such as _5.
    return list(row_dict.values())[fallback_pos]


def build_edges(df_topo: pd.DataFrame, nodes: List[int]) -> pd.DataFrame:
    node_set = set(nodes)
    rows = []
    for _, row in df_topo.iterrows():
        u = as_node_id(row.get("flowin_gis_id"))
        v = as_node_id(row.get("obj_gisid"))
        if u is None or v is None or u not in node_set or v not in node_set:
            continue
        rows.append(
            {
                "from_node": u,
                "to_node": v,
                "branch_in": float(row.get("2018total_in", 0) or 0),
                "branch_out": float(row.get("2018total_out", 0) or 0),
            }
        )
    edges = pd.DataFrame(rows)
    if edges.empty:
        raise ValueError("No valid downstream edges found in topo sheet.")
    total_in = edges.groupby("from_node")["branch_in"].sum().rename("node_total_in")
    edges = edges.merge(total_in, left_on="from_node", right_index=True, how="left")
    edges["effective_out"] = edges[["branch_out", "branch_in"]].min(axis=1)
    edges["base_coeff"] = np.where(
        edges["node_total_in"] > 0,
        edges["effective_out"] / edges["node_total_in"],
        0.0,
    )
    return edges


def topological_order(nodes: List[int], edges: pd.DataFrame) -> List[int]:
    downstream = defaultdict(list)
    in_degree = defaultdict(int)
    for node in nodes:
        in_degree[node] = 0
    for row in edges.itertuples(index=False):
        downstream[int(row.from_node)].append(int(row.to_node))
        in_degree[int(row.to_node)] += 1

    queue = deque([node for node in nodes if in_degree[node] == 0])
    order = []
    while queue:
        u = queue.popleft()
        order.append(u)
        for v in downstream.get(u, []):
            in_degree[v] -= 1
            if in_degree[v] == 0:
                queue.append(v)
    if len(order) < len(nodes):
        order.extend([node for node in nodes if node not in set(order)])
    return order


def classify_topological_regions(nodes: List[int], edges: pd.DataFrame) -> pd.DataFrame:
    adjacency: Dict[int, List[int]] = defaultdict(list)
    for row in edges.itertuples(index=False):
        adjacency[int(row.from_node)].append(int(row.to_node))

    visiting = set()
    memo: Dict[int, int] = {}

    def distance_to_terminal(node: int) -> int:
        if node in memo:
            return memo[node]
        if node in visiting:
            memo[node] = 0
            return 0
        visiting.add(node)
        next_nodes = adjacency.get(node, [])
        if not next_nodes:
            dist = 0
        else:
            dist = 1 + min(distance_to_terminal(v) for v in next_nodes)
        visiting.remove(node)
        memo[node] = dist
        return dist

    records = [{"Node_ID": node, "downstream_hops_to_terminal": distance_to_terminal(node)} for node in nodes]
    df = pd.DataFrame(records)
    q33, q67 = df["downstream_hops_to_terminal"].quantile([1 / 3, 2 / 3]).tolist()

    def label(dist: float) -> str:
        if dist >= q67:
            return "Topological_Upstream"
        if dist >= q33:
            return "Topological_Midstream"
        return "Topological_Downstream"

    df["topological_region"] = df["downstream_hops_to_terminal"].apply(label)
    return df.sort_values(["topological_region", "Node_ID"])


def build_coefficients(edges: pd.DataFrame, partitions: pd.DataFrame, scenario: Scenario) -> pd.DataFrame:
    part_map = dict(zip(partitions["Node_ID"], partitions["topological_region"]))
    coeffs = edges.copy()
    coeffs["topological_region"] = coeffs["from_node"].map(part_map).fillna("Topological_Downstream")
    coeffs["multiplier"] = scenario.default_multiplier
    if scenario.topo_region_multipliers:
        for region, multiplier in scenario.topo_region_multipliers.items():
            coeffs.loc[coeffs["topological_region"] == region, "multiplier"] = multiplier

    coeffs["raw_coeff"] = coeffs["base_coeff"] * coeffs["multiplier"]
    coeffs["raw_coeff"] = coeffs["raw_coeff"].clip(lower=0.0)
    coeffs["raw_sum_by_node"] = coeffs.groupby("from_node")["raw_coeff"].transform("sum")
    coeffs["mass_cap_scale"] = np.where(coeffs["raw_sum_by_node"] > 1.0, 1.0 / coeffs["raw_sum_by_node"], 1.0)
    coeffs["scenario_coeff"] = coeffs["raw_coeff"] * coeffs["mass_cap_scale"]
    coeffs["was_mass_capped"] = coeffs["raw_sum_by_node"] > 1.0 + 1e-12
    coeffs["scenario"] = scenario.name
    coeffs["scenario_short"] = scenario.short_name
    return coeffs


def build_p_matrix(nodes: List[int], node_to_idx: Mapping[int, int], coeffs: pd.DataFrame) -> np.ndarray:
    order = topological_order(nodes, coeffs)
    coeff_lookup = defaultdict(list)
    for row in coeffs.itertuples(index=False):
        coeff_lookup[int(row.from_node)].append((int(row.to_node), float(row.scenario_coeff)))

    p_matrix = np.eye(len(nodes), dtype=float)
    for u in order:
        u_idx = node_to_idx[u]
        for v, coeff in coeff_lookup.get(u, []):
            v_idx = node_to_idx[v]
            p_matrix[v_idx, :] += p_matrix[u_idx, :] * coeff
    return p_matrix


def build_phy_f_matrix(df_topo: pd.DataFrame, nodes: List[int], node_to_idx: Mapping[int, int]) -> Tuple[np.ndarray, List[str]]:
    df_ratio = pd.read_excel(POP_RATIO_FILE, sheet_name=0)
    pop_intersect_col = next(
        col
        for col in df_ratio.columns
        if "popsum" in str(col).lower()
        and "lsu" not in str(col).lower()
        and "city" not in str(col).lower()
    )
    pop_total_col = next(col for col in df_ratio.columns if "lsupop" in str(col).lower())

    ratio_clean = df_ratio[["City_EN", "gis_id", pop_intersect_col, pop_total_col]].copy()
    ratio_clean.columns = ["City", "LSU_ID", "Pop_Intersect", "Pop_LSU_Total"]
    ratio_clean["City"] = ratio_clean["City"].apply(clean_city_name)
    ratio_clean["LSU_ID"] = pd.to_numeric(ratio_clean["LSU_ID"], errors="coerce")
    ratio_clean = ratio_clean.dropna(subset=["LSU_ID"])
    ratio_clean["LSU_ID"] = ratio_clean["LSU_ID"].astype(int)

    lsu_weights: Dict[int, Dict[str, float]] = defaultdict(dict)
    for row in ratio_clean.itertuples(index=False):
        if row.Pop_LSU_Total and row.Pop_LSU_Total > 0:
            lsu_weights[int(row.LSU_ID)][str(row.City)] = float(row.Pop_Intersect) / float(row.Pop_LSU_Total)

    for lid, weights in lsu_weights.items():
        total_w = sum(weights.values())
        if total_w > 0:
            for city in list(weights):
                weights[city] = weights[city] / total_w

    consumer_cities = sorted(ratio_clean["City"].dropna().unique().tolist())
    city_to_idx = {city: idx for idx, city in enumerate(consumer_cities)}
    f_pop = np.zeros((len(nodes), len(consumer_cities)), dtype=float)

    for _, row in df_topo.iterrows():
        u = as_node_id(row.get("flowin_gis_id"))
        if u is None or u not in node_to_idx:
            continue
        lsu_load = float(row.get("lsu_yr2018", 0) or 0)
        if lsu_load == 0 or u not in lsu_weights:
            continue
        weights = lsu_weights[u]

        if u == HUB_ID:
            target = as_node_id(row.get("obj_gisid"))
            if target is None or target not in node_to_idx:
                continue
            target_idx = node_to_idx[target]
            for city, weight in weights.items():
                if city in city_to_idx:
                    f_pop[target_idx, city_to_idx[city]] += lsu_load * weight
        else:
            u_idx = node_to_idx[u]
            for city, weight in weights.items():
                if city in city_to_idx:
                    f_pop[u_idx, city_to_idx[city]] += lsu_load * weight

    return f_pop, consumer_cities


def build_mrio_f_matrix(df_topo: pd.DataFrame, nodes: List[int], node_to_idx: Mapping[int, int]) -> Tuple[np.ndarray, List[str]]:
    hub_branches = []
    for _, row in df_topo.iterrows():
        u = as_node_id(row.get("flowin_gis_id"))
        v = as_node_id(row.get("obj_gisid"))
        if u == HUB_ID and v is not None and v in node_to_idx:
            hub_branches.append({"target_id": v, "lsu_weight": float(row.get("lsu_yr2018", 0) or 0)})

    total_lsu = sum(item["lsu_weight"] for item in hub_branches)
    ratio_map = {
        item["target_id"]: item["lsu_weight"] / total_lsu
        for item in hub_branches
        if total_lsu > 0 and item["target_id"] in node_to_idx
    }

    df_flow = pd.read_excel(MRIO_FLOW_FILE, sheet_name="LSU_Flow_Details")
    df_flow["Consumer_City"] = df_flow["Consumer_City"].apply(clean_city_name)
    consumer_cities = sorted(df_flow["Consumer_City"].dropna().unique().tolist())
    city_to_idx = {city: idx for idx, city in enumerate(consumer_cities)}
    f_mrio = np.zeros((len(nodes), len(consumer_cities)), dtype=float)

    for row in df_flow.itertuples(index=False):
        lsu = as_node_id(getattr(row, "LSU_ID"))
        city = str(getattr(row, "Consumer_City"))
        value = float(getattr(row, "LSU_Flow_Contribution") or 0)
        if lsu is None or city not in city_to_idx:
            continue
        c_idx = city_to_idx[city]
        if lsu == HUB_ID and ratio_map:
            for target_id, ratio in ratio_map.items():
                f_mrio[node_to_idx[target_id], c_idx] += value * ratio
        elif lsu in node_to_idx:
            f_mrio[node_to_idx[lsu], c_idx] += value

    return f_mrio, consumer_cities


def matrix_to_dataframe(matrix: np.ndarray, nodes: List[int], columns: List[str]) -> pd.DataFrame:
    df = pd.DataFrame(matrix, index=nodes, columns=columns)
    df.index.name = "flowin_gis_id"
    return df.reset_index()


def terminal_city_vector(df_channel: pd.DataFrame) -> pd.Series:
    df = df_channel[df_channel["flowin_gis_id"].isin(TERMINAL_OUTLETS)].copy()
    city_cols = [col for col in df.columns if col != "flowin_gis_id"]
    return df[city_cols].sum(axis=0)


def summarize_terminal(
    scenario: Scenario,
    perspective: str,
    df_channel: pd.DataFrame,
    baseline_total: float | None = None,
) -> Tuple[List[dict], pd.DataFrame]:
    rows = []
    outlet_rows = df_channel[df_channel["flowin_gis_id"].isin(TERMINAL_OUTLETS)].copy()
    city_cols = [col for col in df_channel.columns if col != "flowin_gis_id"]
    outlet_rows["Outlet_Total_tN"] = outlet_rows[city_cols].sum(axis=1)
    terminal_total = outlet_rows["Outlet_Total_tN"].sum()
    base = terminal_total if baseline_total is None else baseline_total

    rows.append(
        {
            "scenario": scenario.name,
            "scenario_short": scenario.short_name,
            "perspective": perspective,
            "outlet": "All_4_Outlets",
            "terminal_delivery_tN": terminal_total,
            "terminal_delivery_GgN": terminal_total / 1000.0,
            "change_tN_vs_baseline": terminal_total - base,
            "change_pct_vs_baseline": ((terminal_total / base) - 1) * 100 if base else 0.0,
        }
    )

    for row in outlet_rows.itertuples(index=False):
        outlet_total = float(getattr(row, "Outlet_Total_tN"))
        rows.append(
            {
                "scenario": scenario.name,
                "scenario_short": scenario.short_name,
                "perspective": perspective,
                "outlet": int(getattr(row, "flowin_gis_id")),
                "terminal_delivery_tN": outlet_total,
                "terminal_delivery_GgN": outlet_total / 1000.0,
                "change_tN_vs_baseline": np.nan,
                "change_pct_vs_baseline": np.nan,
            }
        )
    return rows, outlet_rows[["flowin_gis_id", "Outlet_Total_tN"]]


def summarize_regions(scenario: Scenario, perspective: str, df_channel: pd.DataFrame) -> dict:
    city_vec = terminal_city_vector(df_channel)
    region_totals = defaultdict(float)
    for city, value in city_vec.items():
        region_totals[city_region(city)] += float(value)
    total = sum(region_totals.values())
    row = {
        "scenario": scenario.name,
        "scenario_short": scenario.short_name,
        "perspective": perspective,
        "terminal_delivery_tN": total,
    }
    for region in ["Upstream", "Midstream", "GBA_Core", "Outside_PRB"]:
        value = region_totals[region]
        row[f"{region}_tN"] = value
        row[f"{region}_pct"] = (value / total * 100) if total else 0.0
    return row


def top_city_table(
    scenario: Scenario,
    perspective: str,
    city_vec: pd.Series,
    baseline_vec: pd.Series,
    top_n: int = 10,
) -> Tuple[List[dict], dict]:
    baseline_sorted = baseline_vec.sort_values(ascending=False)
    scenario_sorted = city_vec.sort_values(ascending=False)
    baseline_top = baseline_sorted.head(top_n)
    scenario_top = scenario_sorted.head(top_n)
    union_cities = list(dict.fromkeys(list(baseline_top.index) + list(scenario_top.index)))
    total_base = baseline_vec.sum()
    total_scenario = city_vec.sum()

    detail_rows = []
    for city in union_cities:
        base_rank = int(baseline_sorted.index.get_loc(city) + 1) if city in baseline_sorted.index else math.nan
        scenario_rank = int(scenario_sorted.index.get_loc(city) + 1) if city in scenario_sorted.index else math.nan
        detail_rows.append(
            {
                "scenario": scenario.name,
                "scenario_short": scenario.short_name,
                "perspective": perspective,
                "city": city,
                "baseline_rank": base_rank,
                "scenario_rank": scenario_rank,
                "rank_shift": scenario_rank - base_rank if not pd.isna(base_rank) and not pd.isna(scenario_rank) else math.nan,
                "baseline_tN": float(baseline_vec.get(city, 0.0)),
                "scenario_tN": float(city_vec.get(city, 0.0)),
                "baseline_share_pct": float(baseline_vec.get(city, 0.0)) / total_base * 100 if total_base else 0.0,
                "scenario_share_pct": float(city_vec.get(city, 0.0)) / total_scenario * 100 if total_scenario else 0.0,
                "retained_in_baseline_top10": city in set(baseline_top.index),
                "retained_in_scenario_top10": city in set(scenario_top.index),
            }
        )

    base_set = set(baseline_top.index)
    scen_set = set(scenario_top.index)
    overlap = len(base_set & scen_set)
    summary = {
        "scenario": scenario.name,
        "scenario_short": scenario.short_name,
        "perspective": perspective,
        "top_n": top_n,
        "top1_baseline": baseline_sorted.index[0],
        "top1_scenario": scenario_sorted.index[0],
        "top1_stable": baseline_sorted.index[0] == scenario_sorted.index[0],
        "top10_overlap_count": overlap,
        "top10_jaccard": overlap / len(base_set | scen_set) if (base_set | scen_set) else 1.0,
    }
    return detail_rows, summary


def load_hotspot_sheet(path: Path, sheet_name: str) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=sheet_name)
    if "City" not in df.columns:
        raise ValueError(f"Missing City column in {path}::{sheet_name}")
    df["City"] = df["City"].apply(clean_city_name)
    if "Region" not in df.columns:
        df["Region"] = df["City"].apply(city_region)
    else:
        df["Region"] = df["City"].apply(city_region)
    return df


def h12_delivery_rescaled_summary(
    scenario: Scenario,
    indicator: str,
    perspective: str,
    attr_df: pd.DataFrame,
    city_vec: pd.Series,
    baseline_vec: pd.Series,
    baseline_attr_totals: Mapping[Tuple[str, str, str], float],
) -> Tuple[List[dict], List[dict]]:
    city_factor = {}
    for city in attr_df["City"].unique():
        base = float(baseline_vec.get(city, 0.0))
        scen = float(city_vec.get(city, 0.0))
        if base > 0:
            city_factor[city] = scen / base
        else:
            city_factor[city] = 1.0

    df = attr_df.copy()
    df["delivery_factor"] = df["City"].map(city_factor).fillna(1.0)
    summary_rows = []
    top_rows = []

    for hotspot_col in ["L1_H1", "L1_H2"]:
        if hotspot_col not in df.columns:
            continue
        out_col = f"{hotspot_col}_rescaled"
        df[out_col] = df[hotspot_col] * df["delivery_factor"]
        total = float(df[out_col].sum())
        baseline_total = baseline_attr_totals[(indicator, perspective, hotspot_col)]
        row = {
            "scenario": scenario.name,
            "scenario_short": scenario.short_name,
            "indicator": indicator,
            "perspective": perspective,
            "hotspot": hotspot_col.replace("L1_", ""),
            "attribution_total_rescaled": total,
            "change_abs_vs_baseline": total - baseline_total,
            "change_pct_vs_baseline": ((total / baseline_total) - 1) * 100 if baseline_total else 0.0,
        }

        region_sum = df.groupby("Region", dropna=False)[out_col].sum()
        for region in ["Upstream", "Midstream", "GBA_Core", "Outside_PRB"]:
            value = float(region_sum.get(region, 0.0))
            row[f"{region}_attribution"] = value
            row[f"{region}_pct"] = value / total * 100 if total else 0.0

        top = df[["City", "Region", out_col]].copy().sort_values(out_col, ascending=False).head(10)
        row["top_city"] = top.iloc[0]["City"] if len(top) else ""
        row["top_city_share_pct"] = float(top.iloc[0][out_col]) / total * 100 if len(top) and total else 0.0
        summary_rows.append(row)

        for rank, item in enumerate(top.itertuples(index=False), start=1):
            top_rows.append(
                {
                    "scenario": scenario.name,
                    "scenario_short": scenario.short_name,
                    "indicator": indicator,
                    "perspective": perspective,
                    "hotspot": hotspot_col.replace("L1_", ""),
                    "rank": rank,
                    "city": item.City,
                    "region": item.Region,
                    "attribution_rescaled": float(getattr(item, out_col)),
                    "share_pct": float(getattr(item, out_col)) / total * 100 if total else 0.0,
                }
            )

    return summary_rows, top_rows


def plot_outputs(terminal_df: pd.DataFrame, region_df: pd.DataFrame, top_summary_df: pd.DataFrame) -> None:
    try:
        import matplotlib.pyplot as plt
    except Exception as exc:  # pragma: no cover
        print(f"Skipping figures because matplotlib is unavailable: {exc}")
        return

    summary = terminal_df[terminal_df["outlet"] == "All_4_Outlets"].copy()
    order = summary["scenario_short"].drop_duplicates().tolist()
    fig, ax = plt.subplots(figsize=(13, 5), dpi=180)
    for perspective, marker in [("Physical_Source", "o"), ("MRIO_Consumption", "s")]:
        sub = summary[summary["perspective"] == perspective].set_index("scenario_short").loc[order]
        ax.plot(order, sub["change_pct_vs_baseline"], marker=marker, label=perspective)
    ax.axhline(0, color="#333333", linewidth=0.8)
    ax.set_ylabel("Terminal delivery change vs baseline (%)")
    ax.set_xlabel("Scenario")
    ax.tick_params(axis="x", rotation=60)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(DIRS["figures"] / "terminal_delivery_sensitivity.png", bbox_inches="tight")
    plt.close(fig)

    mrio = region_df[region_df["perspective"] == "MRIO_Consumption"].copy()
    mrio = mrio.set_index("scenario_short").loc[order]
    fig, ax = plt.subplots(figsize=(13, 5), dpi=180)
    for region, color in [
        ("Upstream", "#00798C"),
        ("Midstream", "#FFB703"),
        ("GBA_Core", "#D1495B"),
        ("Outside_PRB", "#8E9AAF"),
    ]:
        ax.plot(order, mrio[f"{region}_pct"], marker="o", label=region, color=color)
    ax.set_ylabel("MRIO terminal share (%)")
    ax.set_xlabel("Scenario")
    ax.tick_params(axis="x", rotation=60)
    ax.legend(frameon=False, ncol=4)
    fig.tight_layout()
    fig.savefig(DIRS["figures"] / "mrio_regional_share_sensitivity.png", bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(13, 4.5), dpi=180)
    phy = top_summary_df[top_summary_df["perspective"] == "Physical_Source"].set_index("scenario_short").loc[order]
    mrio_top = top_summary_df[top_summary_df["perspective"] == "MRIO_Consumption"].set_index("scenario_short").loc[order]
    ax.plot(order, phy["top10_jaccard"], marker="o", label="Physical_Source")
    ax.plot(order, mrio_top["top10_jaccard"], marker="s", label="MRIO_Consumption")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Top-10 city Jaccard stability")
    ax.set_xlabel("Scenario")
    ax.tick_params(axis="x", rotation=60)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(DIRS["figures"] / "top_city_stability.png", bbox_inches="tight")
    plt.close(fig)


def write_readme(scenarios: Iterable[Scenario]) -> None:
    readme = OUT_ROOT / "README.md"
    lines = [
        "# Hydrological Propagation Matrix Sensitivity",
        "",
        "This folder contains sensitivity experiments for the reduced-form hydrological routing operator.",
        "",
        "Key implementation choices:",
        "- Baseline P is rebuilt from `M5 efficiency/lsu+city_outcome/V2/N_summary_by_year_v2.xlsx` using the same edge coefficient definition as the V2 scripts: `min(total_out,total_in) / summed_downstream_total_in`.",
        "- Perturbed coefficients are capped at the no-retention mass-conservation limit, so the sum of outgoing coefficients for a river unit cannot exceed 1.",
        "- Spatial perturbation regions are topological terciles based on downstream hops to a terminal outlet. They are river-unit groups, not the city attribution regions.",
        "- H1/H2 attribution is a delivery-rescaled screening calculation using existing M6 hotspot city attribution tables. It is not a rerun of the ocean model.",
        "",
        "Scenarios:",
    ]
    for scenario in scenarios:
        lines.append(f"- `{scenario.name}` (`{scenario.short_name}`): {scenario.description}")
    lines.extend(
        [
            "",
            "Important outputs:",
            "- `04_summary_tables/terminal_delivery_summary.csv`",
            "- `04_summary_tables/regional_share_summary.csv`",
            "- `04_summary_tables/h1_h2_attribution_summary.csv`",
            "- `04_summary_tables/top_source_city_stability_summary.csv`",
            "- `03_channel_results/phy/*.csv` and `03_channel_results/mrio/*.csv`",
        ]
    )
    readme.write_text("\n".join(lines), encoding="utf-8")


def copy_input_snapshots(partitions: pd.DataFrame, scenario_df: pd.DataFrame) -> None:
    for source in [TOPO_FILE, SAVED_MAPPING_FILE]:
        target = DIRS["snapshot"] / source.name
        if not target.exists():
            shutil.copy2(source, target)
    partitions.to_csv(DIRS["summary"] / "river_unit_topological_partition.csv", index=False)
    scenario_df.to_csv(DIRS["summary"] / "scenario_overview.csv", index=False)


def validate_baseline_p(p_matrix: np.ndarray, nodes: List[int]) -> pd.DataFrame:
    records = []
    if not SAVED_P_FILE.exists() or not SAVED_MAPPING_FILE.exists():
        return pd.DataFrame(records)

    saved_p = np.load(SAVED_P_FILE)
    saved_map = pd.read_csv(SAVED_MAPPING_FILE)
    saved_nodes = saved_map.sort_values("Matrix_Index")["Node_ID"].astype(int).tolist()
    if saved_p.shape != p_matrix.shape or saved_nodes != nodes:
        records.append(
            {
                "check": "saved_p_alignment",
                "status": "mismatch",
                "max_abs_diff": np.nan,
                "note": "Shape or node ordering differs from saved V2 P matrix.",
            }
        )
    else:
        max_abs = float(np.max(np.abs(saved_p - p_matrix)))
        records.append(
            {
                "check": "saved_p_alignment",
                "status": "ok" if max_abs < 1e-9 else "diff",
                "max_abs_diff": max_abs,
                "note": "Baseline rebuilt P compared with P_matrix_2018_split_v5.npy.",
            }
        )
    return pd.DataFrame(records)


def main() -> None:
    ensure_dirs()

    scenarios = make_scenarios()
    scenario_df = pd.DataFrame(
        [
            {
                "scenario": s.name,
                "scenario_short": s.short_name,
                "description": s.description,
                "default_multiplier": s.default_multiplier,
                "topological_region_multipliers": json.dumps(dict(s.topo_region_multipliers or {})),
            }
            for s in scenarios
        ]
    )

    print("Loading topology and constructing source matrices...")
    df_topo, nodes, node_to_idx, _ = load_topology()
    edges = build_edges(df_topo, nodes)
    partitions = classify_topological_regions(nodes, edges)

    f_phy, phy_cities = build_phy_f_matrix(df_topo, nodes, node_to_idx)
    f_mrio, mrio_cities = build_mrio_f_matrix(df_topo, nodes, node_to_idx)

    copy_input_snapshots(partitions, scenario_df)
    write_readme(scenarios)

    attr_inputs = {
        ("CEB", "Physical_Source"): load_hotspot_sheet(CEB_ATTR_FILE, "Physical_Source"),
        ("CEB", "MRIO_Consumption"): load_hotspot_sheet(CEB_ATTR_FILE, "MRIO_Consumption"),
        ("Hypoxia", "Physical_Source"): load_hotspot_sheet(HYP_ATTR_FILE, "Physical_Source"),
        ("Hypoxia", "MRIO_Consumption"): load_hotspot_sheet(HYP_ATTR_FILE, "MRIO_Consumption"),
    }
    baseline_attr_totals = {
        (indicator, perspective, hotspot): float(df[hotspot].sum())
        for (indicator, perspective), df in attr_inputs.items()
        for hotspot in ["L1_H1", "L1_H2"]
        if hotspot in df.columns
    }

    terminal_rows = []
    region_rows = []
    top_detail_rows = []
    top_summary_rows = []
    hotspot_rows = []
    hotspot_top_rows = []
    coeff_summary_rows = []
    all_coeffs = []

    baseline_totals: Dict[str, float] = {}
    baseline_city_vectors: Dict[str, pd.Series] = {}

    print(f"Running {len(scenarios)} scenarios...")
    for scenario in scenarios:
        coeffs = build_coefficients(edges, partitions, scenario)
        p_matrix = build_p_matrix(nodes, node_to_idx, coeffs)
        np.save(DIRS["matrices"] / f"P_{scenario.short_name}.npy", p_matrix)

        coeff_summary_rows.append(
            {
                "scenario": scenario.name,
                "scenario_short": scenario.short_name,
                "mean_multiplier": float(coeffs["multiplier"].mean()),
                "mean_base_coeff": float(coeffs["base_coeff"].mean()),
                "mean_scenario_coeff": float(coeffs["scenario_coeff"].mean()),
                "capped_edge_count": int(coeffs["was_mass_capped"].sum()),
                "capped_node_count": int(coeffs.loc[coeffs["was_mass_capped"], "from_node"].nunique()),
            }
        )
        all_coeffs.append(
            coeffs[
                [
                    "scenario",
                    "scenario_short",
                    "from_node",
                    "to_node",
                    "topological_region",
                    "base_coeff",
                    "multiplier",
                    "scenario_coeff",
                    "was_mass_capped",
                ]
            ]
        )

        r_phy = p_matrix @ f_phy
        r_mrio = p_matrix @ f_mrio
        df_phy = matrix_to_dataframe(r_phy, nodes, phy_cities)
        df_mrio = matrix_to_dataframe(r_mrio, nodes, mrio_cities)

        df_phy.to_csv(DIRS["channel_phy"] / f"{scenario.short_name}_Channel_Phy.csv", index=False)
        df_mrio.to_csv(DIRS["channel_mrio"] / f"{scenario.short_name}_Channel_MRIO.csv", index=False)

        for perspective, df_channel in [("Physical_Source", df_phy), ("MRIO_Consumption", df_mrio)]:
            city_vec = terminal_city_vector(df_channel)
            if scenario.name == "baseline":
                baseline_city_vectors[perspective] = city_vec
                baseline_totals[perspective] = float(city_vec.sum())
            rows, _ = summarize_terminal(
                scenario,
                perspective,
                df_channel,
                baseline_totals.get(perspective),
            )
            terminal_rows.extend(rows)
            region_rows.append(summarize_regions(scenario, perspective, df_channel))

            top_details, top_summary = top_city_table(
                scenario,
                perspective,
                city_vec,
                baseline_city_vectors.get(perspective, city_vec),
            )
            top_detail_rows.extend(top_details)
            top_summary_rows.append(top_summary)

            for indicator in ["CEB", "Hypoxia"]:
                attr_df = attr_inputs[(indicator, perspective)]
                h_rows, h_top = h12_delivery_rescaled_summary(
                    scenario,
                    indicator,
                    perspective,
                    attr_df,
                    city_vec,
                    baseline_city_vectors.get(perspective, city_vec),
                    baseline_attr_totals,
                )
                hotspot_rows.extend(h_rows)
                hotspot_top_rows.extend(h_top)

        if scenario.name == "baseline":
            validation = validate_baseline_p(p_matrix, nodes)
            if not validation.empty:
                validation.to_csv(DIRS["summary"] / "baseline_p_validation.csv", index=False)

    terminal_df = pd.DataFrame(terminal_rows)
    region_df = pd.DataFrame(region_rows)
    top_detail_df = pd.DataFrame(top_detail_rows)
    top_summary_df = pd.DataFrame(top_summary_rows)
    hotspot_df = pd.DataFrame(hotspot_rows)
    hotspot_top_df = pd.DataFrame(hotspot_top_rows)
    coeff_summary_df = pd.DataFrame(coeff_summary_rows)
    coeff_df = pd.concat(all_coeffs, ignore_index=True)

    terminal_df.to_csv(DIRS["summary"] / "terminal_delivery_summary.csv", index=False)
    region_df.to_csv(DIRS["summary"] / "regional_share_summary.csv", index=False)
    top_detail_df.to_csv(DIRS["summary"] / "top_source_city_stability_detail.csv", index=False)
    top_summary_df.to_csv(DIRS["summary"] / "top_source_city_stability_summary.csv", index=False)
    hotspot_df.to_csv(DIRS["summary"] / "h1_h2_attribution_summary.csv", index=False)
    hotspot_top_df.to_csv(DIRS["summary"] / "h1_h2_top_city_stability.csv", index=False)
    coeff_summary_df.to_csv(DIRS["summary"] / "coefficient_perturbation_summary.csv", index=False)
    coeff_df.to_csv(DIRS["summary"] / "edge_coefficients_by_scenario.csv", index=False)

    xlsx_path = DIRS["summary"] / "hydrological_P_sensitivity_summary.xlsx"
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        scenario_df.to_excel(writer, sheet_name="scenarios", index=False)
        terminal_df.to_excel(writer, sheet_name="terminal_delivery", index=False)
        region_df.to_excel(writer, sheet_name="regional_shares", index=False)
        hotspot_df.to_excel(writer, sheet_name="H1_H2_attribution", index=False)
        top_summary_df.to_excel(writer, sheet_name="top_city_summary", index=False)
        coeff_summary_df.to_excel(writer, sheet_name="coeff_summary", index=False)

    plot_outputs(terminal_df, region_df, top_summary_df)

    print("Done.")
    print(f"Summary workbook: {xlsx_path}")
    print(f"Terminal delivery summary: {DIRS['summary'] / 'terminal_delivery_summary.csv'}")


if __name__ == "__main__":
    main()
