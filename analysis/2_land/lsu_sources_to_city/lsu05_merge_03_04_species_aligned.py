# -*- coding: utf-8 -*-
"""Step 3. Merge LULC-allocated SWAT land sources with ECM point sources."""
import os
from pathlib import Path

import pandas as pd

ROOT = Path(os.environ["ELRO_PRB_DATA_ROOT"])
lsu_city_file = ROOT / "ToAixi" / "CoupledGBA5yrs" / "03_CoupledGBA5yrs_2018_LSU_to_city_LULC2020.xlsx"
pt_city_file = ROOT / "ToAixi" / "CoupledGBA5yrs" / "04_ECM_point_source_2018_city.xlsx"
output_file = ROOT / "ToAixi" / "CoupledGBA5yrs" / "05_CoupledGBA5yrs_2018_city_all_sources_LULC2020.xlsx"

species_vars = [
    "orgn_kg","nh3n_kg","no3n_kg","tn_kg",
    "sedp_kg","solp_kg","tp_kg"
]

# ---------- 03: fertilizer + N deposition ----------
land = pd.read_excel(lsu_city_file, sheet_name="city_month_source_LULC")
land = land[land["source"].isin(["fertilizer","ndepo"])].copy()

keep_cols = [
    "yr","mon","source","city_gb","city_name"
] + species_vars

land = land[keep_cols].copy()

# ---------- 04: point sources ----------
pt = pd.read_excel(pt_city_file, sheet_name="city_2018_pt_source")

# annual -> monthly: currently equal split over 12 months
months = pd.DataFrame({"mon": range(1,13)})
pt["key"] = 1
months["key"] = 1
pt = pt.merge(months, on="key").drop(columns="key")

for v in species_vars:
    pt[v] = pt[v] / 12.0

pt["yr"] = 2018

# add city_gb from 03
city_map = land[["city_name","city_gb"]].drop_duplicates()

pt = pt.merge(
    city_map,
    on="city_name",
    how="left",
    validate="many_to_one"
)

if pt["city_gb"].isna().any():
    missing = pt.loc[
        pt["city_gb"].isna(),
        "city_name"
    ].drop_duplicates().tolist()
    print("Excluded ECM cities outside LSU–city LULC coverage:", missing)

# Only sources whose city is represented by the LSU–city LULC weights may enter
# water-withdrawal allocation and Pmatrix propagation.  Retain an explicit
# ledger instead of carrying null city IDs or silently losing their mass.
excluded_pt = pt.loc[pt["city_gb"].isna()].copy()
excluded_pt["exclusion_reason"] = "outside_LSU_city_LULC_coverage"
pt = pt.loc[pt["city_gb"].notna()].copy()

pt = pt[
    ["yr","mon","source","city_gb","city_name"] + species_vars
].copy()

# ---------- combine ----------
all_sources = pd.concat(
    [land, pt],
    ignore_index=True
)

all_sources = all_sources.sort_values(
    ["yr","mon","city_name","source"]
).reset_index(drop=True)

# city × month total
city_month_total = all_sources.groupby(
    ["yr","mon","city_gb","city_name"],
    as_index=False
)[species_vars].sum()

# city × annual × source
city_annual_source = all_sources.groupby(
    ["yr","city_gb","city_name","source"],
    as_index=False
)[species_vars].sum()

# basin × month × source
source_month_total = all_sources.groupby(
    ["yr","mon","source"],
    as_index=False
)[species_vars].sum()

# basin × annual × source
source_annual_total = all_sources.groupby(
    ["yr","source"],
    as_index=False
)[species_vars].sum()

# basin × month total across all sources
monthly_total = all_sources.groupby(
    ["yr","mon"],
    as_index=False
)[species_vars].sum()

with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
    all_sources.to_excel(
        writer,
        sheet_name="city_month_source",
        index=False
    )
    city_month_total.to_excel(
        writer,
        sheet_name="city_month_total",
        index=False
    )
    city_annual_source.to_excel(
        writer,
        sheet_name="city_annual_source",
        index=False
    )
    source_month_total.to_excel(
        writer,
        sheet_name="source_month_total",
        index=False
    )
    source_annual_total.to_excel(
        writer,
        sheet_name="source_annual_total",
        index=False
    )
    monthly_total.to_excel(
        writer,
        sheet_name="monthly_total",
        index=False
    )
    excluded_pt.to_excel(
        writer,
        sheet_name="excluded_ECM_not_in_LSU",
        index=False
    )

print("Sources:", all_sources["source"].drop_duplicates().tolist())
print("Done:", output_file)
