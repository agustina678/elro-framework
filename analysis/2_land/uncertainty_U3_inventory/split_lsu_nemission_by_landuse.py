# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


import os
BASE = Path(os.environ.get("ELRO_PRB_DATA_ROOT", Path(__file__).resolve().parent))
INVENTORY_CSV = BASE / "M1 inventory编制" / "new_基于lsu的清单编制" / "lsu_n_emissions_pivot.csv"
LANDUSE_WIDE_CSV = BASE / "M7 uncertainty" / "U3_inventory" / "lsu_landuse_area_2020_wide.csv"
OUT_DIR = BASE / "M7 uncertainty" / "U3_inventory"

OUT_WIDE = OUT_DIR / "lsu_nemission_split_by_landuse_2020_wide.csv"
OUT_LONG = OUT_DIR / "lsu_nemission_split_by_landuse_2020_long.csv"
OUT_CHECKS = OUT_DIR / "lsu_nemission_split_by_landuse_2020_checks.csv"
OUT_XLSX = OUT_DIR / "lsu_nemission_split_by_landuse_2020.xlsx"


LANDUSE_SOURCES = [
    {
        "source_group": "NPS",
        "source_type": "paddy_field",
        "lulc_code": 11,
        "lulc_name": "水田",
        "area_col": "lulc_11_水田_ha",
    },
    {
        "source_group": "NPS",
        "source_type": "dry_land",
        "lulc_code": 12,
        "lulc_name": "旱地",
        "area_col": "lulc_12_旱地_ha",
    },
    {
        "source_group": "PS",
        "source_type": "urban_land",
        "lulc_code": 51,
        "lulc_name": "城镇用地",
        "area_col": "lulc_51_城镇用地_ha",
    },
    {
        "source_group": "PS",
        "source_type": "rural_residential_land",
        "lulc_code": 52,
        "lulc_name": "农村居民点",
        "area_col": "lulc_52_农村居民点_ha",
    },
    {
        "source_group": "PS",
        "source_type": "other_construction_land",
        "lulc_code": 53,
        "lulc_name": "其他建设用地",
        "area_col": "lulc_53_其他建设用地_ha",
    },
]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    inv = pd.read_csv(INVENTORY_CSV)
    lu = pd.read_csv(LANDUSE_WIDE_CSV)

    inv["lusid"] = pd.to_numeric(inv["lusid"], errors="raise").astype(int)
    lu["LSUID"] = pd.to_numeric(lu["LSUID"], errors="raise").astype(int)

    area_cols = [item["area_col"] for item in LANDUSE_SOURCES]
    missing_cols = [c for c in area_cols if c not in lu.columns]
    if missing_cols:
        raise ValueError(f"Missing required landuse area columns: {missing_cols}")

    year_cols = [c for c in inv.columns if c.startswith("yr")]
    if not year_cols:
        raise ValueError(f"No year columns found in {INVENTORY_CSV}")

    area_base_cols = [
        "LSUID",
        "gis_id",
        "lsu_area_shp_ha",
        "lsu_geometry_area_ha",
        "lulc_mapped_area_ha",
    ] + area_cols
    df = inv.merge(lu[area_base_cols], left_on="lusid", right_on="LSUID", how="left")
    if df["LSUID"].isna().any():
        missing = df.loc[df["LSUID"].isna(), "lusid"].tolist()
        raise ValueError(f"These inventory lusid values have no landuse row: {missing}")

    df = df.drop(columns=["LSUID"])
    df[area_cols] = df[area_cols].fillna(0.0)
    df["selected_split_area_ha"] = df[area_cols].sum(axis=1)
    df["NPS_area_ha"] = df[["lulc_11_水田_ha", "lulc_12_旱地_ha"]].sum(axis=1)
    df["PS_area_ha"] = df[["lulc_51_城镇用地_ha", "lulc_52_农村居民点_ha", "lulc_53_其他建设用地_ha"]].sum(axis=1)

    basin_selected_area = df[area_cols].sum()
    basin_total_selected_area = float(basin_selected_area.sum())
    if basin_total_selected_area <= 0:
        raise ValueError("Total selected landuse area is zero; cannot build split ratios.")
    basin_ratio = basin_selected_area / basin_total_selected_area

    for item in LANDUSE_SOURCES:
        ratio_col = f"ratio_{item['source_type']}"
        area_col = item["area_col"]
        local_ratio = np.where(df["selected_split_area_ha"] > 0, df[area_col] / df["selected_split_area_ha"], np.nan)
        df[ratio_col] = pd.Series(local_ratio, index=df.index).fillna(float(basin_ratio[area_col]))

    ratio_cols = [f"ratio_{item['source_type']}" for item in LANDUSE_SOURCES]
    df["split_basis"] = np.where(df["selected_split_area_ha"] > 0, "lsu_selected_landuse_area", "fallback_basin_selected_landuse_ratio")
    df["ratio_NPS_total"] = df["ratio_paddy_field"] + df["ratio_dry_land"]
    df["ratio_PS_total"] = df["ratio_urban_land"] + df["ratio_rural_residential_land"] + df["ratio_other_construction_land"]
    df["ratio_sum"] = df[ratio_cols].sum(axis=1)

    for col in year_cols:
        year = col.replace("yr", "")
        total = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        for item in LANDUSE_SOURCES:
            df[f"{item['source_group']}_{item['source_type']}_{year}_t"] = total * df[f"ratio_{item['source_type']}"]
        df[f"NPS_total_{year}_t"] = df[f"NPS_paddy_field_{year}_t"] + df[f"NPS_dry_land_{year}_t"]
        df[f"PS_total_{year}_t"] = (
            df[f"PS_urban_land_{year}_t"]
            + df[f"PS_rural_residential_land_{year}_t"]
            + df[f"PS_other_construction_land_{year}_t"]
        )
        df[f"allocated_total_{year}_t"] = df[f"NPS_total_{year}_t"] + df[f"PS_total_{year}_t"]
        df[f"allocation_diff_{year}_t"] = df[f"allocated_total_{year}_t"] - total

    id_cols = [
        "lusid",
        "lusgisid",
        "lsu_name",
        "area_hrus",
        "gis_id",
        "lsu_area_shp_ha",
        "lsu_geometry_area_ha",
        "lulc_mapped_area_ha",
        "selected_split_area_ha",
        "NPS_area_ha",
        "PS_area_ha",
        "split_basis",
    ]
    wide_cols = id_cols + area_cols + ratio_cols + ["ratio_NPS_total", "ratio_PS_total", "ratio_sum"] + year_cols
    split_cols = [c for c in df.columns if c.endswith("_t")]
    wide = df[wide_cols + split_cols].copy()

    long_rows = []
    for item in LANDUSE_SOURCES:
        ratio_col = f"ratio_{item['source_type']}"
        tmp = df[
            [
                "lusid",
                "lusgisid",
                "lsu_name",
                "area_hrus",
                "selected_split_area_ha",
                "split_basis",
                item["area_col"],
                ratio_col,
            ]
            + year_cols
        ].copy()
        tmp = tmp.rename(columns={item["area_col"]: "landuse_area_ha", ratio_col: "ratio_used"})
        tmp["source_group"] = item["source_group"]
        tmp["source_type"] = item["source_type"]
        tmp["lulc_code"] = item["lulc_code"]
        tmp["lulc_name"] = item["lulc_name"]
        value_vars = year_cols
        tmp_long = tmp.melt(
            id_vars=[
                "lusid",
                "lusgisid",
                "lsu_name",
                "area_hrus",
                "selected_split_area_ha",
                "split_basis",
                "source_group",
                "source_type",
                "lulc_code",
                "lulc_name",
                "landuse_area_ha",
                "ratio_used",
            ],
            value_vars=value_vars,
            var_name="year",
            value_name="total_Nemission_t",
        )
        tmp_long["year"] = tmp_long["year"].str.replace("yr", "", regex=False).astype(int)
        tmp_long["Nemission_allocated_t"] = tmp_long["total_Nemission_t"] * tmp_long["ratio_used"]
        long_rows.append(tmp_long)
    long = pd.concat(long_rows, ignore_index=True)
    long = long.sort_values(["lusid", "year", "source_group", "lulc_code"]).reset_index(drop=True)

    check_rows = []
    for col in year_cols:
        year = col.replace("yr", "")
        check_rows.append(
            {
                "year": int(year),
                "source_total_t": float(df[col].sum()),
                "allocated_total_t": float(df[f"allocated_total_{year}_t"].sum()),
                "allocation_diff_t": float(df[f"allocation_diff_{year}_t"].sum()),
                "max_abs_lsu_diff_t": float(df[f"allocation_diff_{year}_t"].abs().max()),
                "NPS_total_t": float(df[f"NPS_total_{year}_t"].sum()),
                "PS_total_t": float(df[f"PS_total_{year}_t"].sum()),
                "fallback_lsu_count": int((df["split_basis"] == "fallback_basin_selected_landuse_ratio").sum()),
                "fallback_lsu_total_t": float(df.loc[df["split_basis"] == "fallback_basin_selected_landuse_ratio", col].sum()),
            }
        )
    checks = pd.DataFrame(check_rows)

    fallback = df.loc[
        df["split_basis"] == "fallback_basin_selected_landuse_ratio",
        ["lusid", "lusgisid", "lsu_name", "area_hrus", "selected_split_area_ha"] + year_cols,
    ].copy()

    wide.to_csv(OUT_WIDE, index=False, encoding="utf-8-sig")
    long.to_csv(OUT_LONG, index=False, encoding="utf-8-sig")
    checks.to_csv(OUT_CHECKS, index=False, encoding="utf-8-sig")

    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        wide.to_excel(writer, sheet_name="wide", index=False)
        long.to_excel(writer, sheet_name="long", index=False)
        checks.to_excel(writer, sheet_name="checks", index=False)
        fallback.to_excel(writer, sheet_name="fallback_lsus", index=False)

    print(f"Saved: {OUT_WIDE}")
    print(f"Saved: {OUT_LONG}")
    print(f"Saved: {OUT_XLSX}")
    print(checks.to_string(index=False))
    if not fallback.empty:
        print("\nFallback LSUs:")
        print(fallback.to_string(index=False))


if __name__ == "__main__":
    main()
