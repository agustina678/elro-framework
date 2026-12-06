# -*- coding: utf-8 -*-
"""Step 2. Allocate SWAT LSU loads to city fragments by source-specific LULC.

Run Step 1 (build_lsu_city_lulc2020_source_weights.py) first.  The source
label is part of the merge key and is retained in every output table.
"""
import os
from pathlib import Path

import pandas as pd
import numpy as np

ROOT = Path(os.environ["ELRO_PRB_DATA_ROOT"])
mass_file = ROOT / "ToAixi" / "CoupledGBA5yrs" / "02_CoupledGBA5yrs_lsunit_ls_mon_2018_mass.xlsx"
source_lulc_weight_file = ROOT / "shp" / "lsu_city_weights" / "lsu_city_source_lulc2020_weights.csv"
output_file = ROOT / "ToAixi" / "CoupledGBA5yrs" / "03_CoupledGBA5yrs_2018_LSU_to_city_LULC2020.xlsx"

mass_vars = [
    "sedorgn_kg","sedorgp_kg","surqno3_kg","lat3no3_kg",
    "surqsolp_kg","sedminp_kg","tileno3_kg","lchlabp_kg"
]

species_vars = [
    "orgn_kg","nh3n_kg","no3n_kg","tn_kg",
    "sedp_kg","solp_kg","tp_kg"
]

lsu = pd.read_excel(mass_file, sheet_name="source_long_mass")
weights = pd.read_csv(source_lulc_weight_file)

lsu["unit"] = pd.to_numeric(lsu["unit"], errors="coerce")
weights["lsu_unit"] = pd.to_numeric(weights["lsu_unit"], errors="coerce")
weights["source_lulc_weight"] = pd.to_numeric(weights["source_lulc_weight"], errors="coerce")
if weights[["lsu_unit", "city_gb", "source", "source_lulc_weight"]].isna().any().any():
    raise ValueError("LULC weight table has missing LSU, city, source, or weight values")
weight_sum = weights.groupby(["lsu_unit", "source"])["source_lulc_weight"].sum()
bad_weight = weight_sum[(weight_sum - 1).abs() > 1e-10]
if len(bad_weight):
    raise ValueError("Source-LULC weights do not sum to one:\n" + str(bad_weight.head()))

mass_lsu = set(lsu["unit"].dropna().unique())
weight_lsu = set(weights["lsu_unit"].dropna().unique())
missing_lsu = sorted(mass_lsu - weight_lsu)

print("LSU missing from both city-weight tables:", missing_lsu)

unmatched = lsu[lsu["unit"].isin(missing_lsu)].copy()

# ---------- source-specific LULC allocation ----------
lsu_city = lsu.merge(
    weights[["lsu_unit", "city_gb", "city_name", "source", "lulc_target", "target_lulc_area_ha", "source_lulc_weight", "allocation_method"]],
    left_on=["unit", "source"],
    right_on=["lsu_unit", "source"],
    how="inner",
    validate="many_to_many"
)

for v in mass_vars:
    lsu_city[v] = lsu_city[v] * lsu_city["source_lulc_weight"]

# SWAT pathway -> common nutrient species
lsu_city["orgn_kg"] = lsu_city["sedorgn_kg"]
lsu_city["nh3n_kg"] = 0.0
lsu_city["no3n_kg"] = (
    lsu_city["surqno3_kg"] +
    lsu_city["lat3no3_kg"] +
    lsu_city["tileno3_kg"]
)
lsu_city["tn_kg"] = (
    lsu_city["orgn_kg"] +
    lsu_city["nh3n_kg"] +
    lsu_city["no3n_kg"]
)

lsu_city["sedp_kg"] = (
    lsu_city["sedorgp_kg"] +
    lsu_city["sedminp_kg"]
)
lsu_city["solp_kg"] = (
    lsu_city["surqsolp_kg"] +
    lsu_city["lchlabp_kg"]
)
lsu_city["tp_kg"] = (
    lsu_city["sedp_kg"] +
    lsu_city["solp_kg"]
)

city_month = lsu_city.groupby(
    ["yr","mon","source","city_gb","city_name","lulc_target"], as_index=False
)[species_vars].sum()

# ---------- mass-conservation check ----------
original = lsu[~lsu["unit"].isin(missing_lsu)].copy()
original["orgn_kg"] = original["sedorgn_kg"]
original["nh3n_kg"] = 0.0
original["no3n_kg"] = (
    original["surqno3_kg"] +
    original["lat3no3_kg"] +
    original["tileno3_kg"]
)
original["tn_kg"] = original["orgn_kg"] + original["no3n_kg"]
original["sedp_kg"] = original["sedorgp_kg"] + original["sedminp_kg"]
original["solp_kg"] = original["surqsolp_kg"] + original["lchlabp_kg"]
original["tp_kg"] = original["sedp_kg"] + original["solp_kg"]

original = original.groupby(
    ["yr","mon","source"], as_index=False
)[species_vars].sum()

lsu_check = lsu_city.groupby(
    ["yr","mon","source"], as_index=False
)[species_vars].sum()

check = original.merge(
    lsu_check,
    on=["yr","mon","source"],
    suffixes=("_original","_LULC")
)

for v in species_vars:
    check[v+"_LULC_diff"] = check[v+"_LULC"] - check[v+"_original"]

with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
    lsu_city.to_excel(writer, sheet_name="LSU_city_source_LULC", index=False)
    city_month.to_excel(writer, sheet_name="city_month_source_LULC", index=False)
    unmatched.to_excel(writer, sheet_name="unmatched_LSU", index=False)
    check.to_excel(writer, sheet_name="mass_check", index=False)

print("Done:", output_file)
