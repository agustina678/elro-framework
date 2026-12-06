# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from pyproj import Geod
from rasterio.features import rasterize


import os
BASE = Path(os.environ.get("ELRO_PRB_DATA_ROOT", Path(__file__).resolve().parent))
OUT_DIR = BASE / "M7 uncertainty" / "U3_inventory" / "lsu_city_landuse_allocation"

LSU_SHP = BASE / "M3 EE-MRIO" / "SWAT" / "shp" / "lsus.shp"
CITY_SHP = BASE / "PRBSWAT" / "省市行政区划" / "市.shp"
LULC_TIF = BASE / "M3 EE-MRIO" / "LULC PRB" / "LULC 2020" / "2020lulc_4326.tif"
RATIO_XLSX = BASE / "M1 inventory编制" / "new_基于lsu的清单编制" / "ratio.xlsx"
LSU_LANDUSE_EMISSION_LONG = BASE / "M7 uncertainty" / "U3_inventory" / "lsu_nemission_split_by_landuse_2020_long.csv"

OUT_PAIR_AREA = OUT_DIR / "lsu_city_landuse_area_2020.csv"
OUT_WEIGHTS = OUT_DIR / "lsu_city_landuse_weights_2020.csv"
OUT_DETAIL = OUT_DIR / "lsu_city_nemission_landuse_detail.csv"
OUT_CITY_LONG = OUT_DIR / "city_nemission_landuse_long.csv"
OUT_CITY_WIDE = OUT_DIR / "city_nemission_landuse_wide.csv"
OUT_CHECKS = OUT_DIR / "allocation_checks.csv"
OUT_FALLBACK = OUT_DIR / "fallback_lsu_landuse_codes.csv"
OUT_XLSX = OUT_DIR / "city_nemission_landuse_allocation.xlsx"


LANDUSE_META = pd.DataFrame(
    [
        {"source_group": "NPS", "source_type": "paddy_field", "lulc_code": 11, "lulc_name": "水田"},
        {"source_group": "NPS", "source_type": "dry_land", "lulc_code": 12, "lulc_name": "旱地"},
        {"source_group": "PS", "source_type": "urban_land", "lulc_code": 51, "lulc_name": "城镇用地"},
        {"source_group": "PS", "source_type": "rural_residential_land", "lulc_code": 52, "lulc_name": "农村居民点"},
        {"source_group": "PS", "source_type": "other_construction_land", "lulc_code": 53, "lulc_name": "其他建设用地"},
    ]
)
SELECTED_CODES = set(LANDUSE_META["lulc_code"].astype(int))


def pixel_area_by_row_ha(transform: rasterio.Affine, height: int) -> np.ndarray:
    geod = Geod(ellps="WGS84")
    x_left = transform.c
    x_right = transform.c + transform.a
    areas = np.zeros(height, dtype=np.float64)
    for row in range(height):
        y_top = transform.f + row * transform.e
        y_bottom = y_top + transform.e
        area_m2, _ = geod.polygon_area_perimeter(
            [x_left, x_right, x_right, x_left],
            [y_top, y_top, y_bottom, y_bottom],
        )
        areas[row] = abs(area_m2) / 10_000.0
    return areas


def build_lsu_city_pairs() -> gpd.GeoDataFrame:
    ratio = pd.read_excel(RATIO_XLSX, sheet_name="ratio")
    target_city_codes = set(pd.to_numeric(ratio["市代码"], errors="coerce").dropna().astype(int))

    cities = gpd.read_file(CITY_SHP, encoding="utf-8")
    if cities.crs is None:
        cities = cities.set_crs("EPSG:4326", allow_override=True)
    cities = cities[cities["市代码"].isin(target_city_codes)].copy()

    missing = sorted(set(ratio["市"]) - set(cities["市"]))
    if missing:
        raise ValueError(f"Missing city boundaries for: {missing}")

    lsu = gpd.read_file(LSU_SHP)
    if lsu.crs is None:
        raise ValueError(f"LSU shapefile has no CRS: {LSU_SHP}")
    lsu["geometry"] = lsu.geometry.make_valid()
    cities = cities.to_crs(lsu.crs)
    cities["geometry"] = cities.geometry.make_valid()

    inter = gpd.overlay(
        lsu[["LSUID", "gis_id", "Shape_Area", "geometry"]],
        cities[["省代码", "省", "市代码", "市", "类型", "geometry"]],
        how="intersection",
        keep_geom_type=True,
    )
    inter = inter[~inter.geometry.is_empty].copy()
    inter["vector_area_ha"] = inter.geometry.area / 10_000.0
    inter = inter[inter["vector_area_ha"] > 0].copy()
    inter = inter.rename(
        columns={
            "省代码": "province_code",
            "省": "province",
            "市代码": "city_code",
            "市": "city",
            "类型": "city_type",
        }
    )
    inter["LSUID"] = inter["LSUID"].astype(int)
    inter["pair_id"] = np.arange(1, len(inter) + 1, dtype=np.int32)
    inter["lsu_city_vector_weight"] = inter["vector_area_ha"] / inter.groupby("LSUID")["vector_area_ha"].transform("sum")
    return inter


def compute_pair_landuse_area(pair_gdf: gpd.GeoDataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    with rasterio.open(LULC_TIF) as src:
        pair_raster_crs = pair_gdf.to_crs(src.crs)
        shapes = (
            (geom, int(pair_id))
            for geom, pair_id in zip(pair_raster_crs.geometry, pair_raster_crs["pair_id"])
            if geom is not None and not geom.is_empty
        )
        pair_zone = rasterize(
            shapes=shapes,
            out_shape=(src.height, src.width),
            transform=src.transform,
            fill=0,
            dtype="uint32",
            all_touched=False,
        )
        lulc = np.rint(src.read(1)).astype(np.int16)
        row_area_ha = pixel_area_by_row_ha(src.transform, src.height)

    valid = (pair_zone > 0) & np.isin(lulc, list(SELECTED_CODES))
    rows, cols = np.nonzero(valid)
    pair_area = pd.DataFrame(
        {
            "pair_id": pair_zone[rows, cols].astype(np.int64),
            "lulc_code": lulc[rows, cols].astype(np.int16),
            "pixel_count": 1,
            "landuse_area_ha": row_area_ha[rows],
        }
    )
    if pair_area.empty:
        raise ValueError("No selected landuse pixels were found inside LSU-city intersections.")
    pair_area = (
        pair_area.groupby(["pair_id", "lulc_code"], as_index=False)
        .agg(pixel_count=("pixel_count", "sum"), landuse_area_ha=("landuse_area_ha", "sum"))
        .merge(LANDUSE_META, on="lulc_code", how="left")
        .sort_values(["pair_id", "lulc_code"])
    )

    pair_attrs = pd.DataFrame(pair_gdf.drop(columns="geometry"))
    pair_area_full = pair_attrs.merge(pair_area, on="pair_id", how="left")
    return pair_area, pair_area_full


def build_weights(pair_gdf: gpd.GeoDataFrame, pair_area: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    pair_attrs = pd.DataFrame(pair_gdf.drop(columns="geometry"))
    pair_code_grid = pair_attrs.merge(LANDUSE_META, how="cross")
    pair_code_grid = pair_code_grid.merge(
        pair_area[["pair_id", "lulc_code", "pixel_count", "landuse_area_ha"]],
        on=["pair_id", "lulc_code"],
        how="left",
    )
    pair_code_grid["pixel_count"] = pair_code_grid["pixel_count"].fillna(0).astype(int)
    pair_code_grid["landuse_area_ha"] = pair_code_grid["landuse_area_ha"].fillna(0.0)

    denom = (
        pair_code_grid.groupby(["LSUID", "lulc_code"], as_index=False)["landuse_area_ha"]
        .sum()
        .rename(columns={"landuse_area_ha": "lsu_city_landuse_area_ha"})
    )
    weights = pair_code_grid.merge(denom, on=["LSUID", "lulc_code"], how="left")
    weights["city_weight"] = np.where(
        weights["lsu_city_landuse_area_ha"] > 0,
        weights["landuse_area_ha"] / weights["lsu_city_landuse_area_ha"],
        weights["lsu_city_vector_weight"],
    )
    weights["weight_basis"] = np.where(
        weights["lsu_city_landuse_area_ha"] > 0,
        "lsu_city_landuse_area_normalized",
        "fallback_lsu_city_vector_area",
    )

    weight_checks = (
        weights.groupby(["LSUID", "lulc_code", "source_group", "source_type", "lulc_name", "weight_basis"], as_index=False)
        .agg(
            lsu_city_landuse_area_ha=("lsu_city_landuse_area_ha", "max"),
            city_weight_sum=("city_weight", "sum"),
            city_count=("city_code", "nunique"),
        )
        .sort_values(["LSUID", "lulc_code"])
    )
    return weights, weight_checks


def allocate_to_city(weights: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    emission = pd.read_csv(LSU_LANDUSE_EMISSION_LONG)
    emission["lusid"] = pd.to_numeric(emission["lusid"], errors="raise").astype(int)
    emission["lulc_code"] = pd.to_numeric(emission["lulc_code"], errors="raise").astype(int)
    emission["year"] = pd.to_numeric(emission["year"], errors="raise").astype(int)

    merge_cols = [
        "pair_id",
        "LSUID",
        "gis_id",
        "province_code",
        "province",
        "city_code",
        "city",
        "city_type",
        "vector_area_ha",
        "lsu_city_vector_weight",
        "source_group",
        "source_type",
        "lulc_code",
        "lulc_name",
        "landuse_area_ha",
        "lsu_city_landuse_area_ha",
        "city_weight",
        "weight_basis",
    ]
    detail = emission.merge(
        weights[merge_cols],
        left_on=["lusid", "lulc_code", "source_group", "source_type", "lulc_name"],
        right_on=["LSUID", "lulc_code", "source_group", "source_type", "lulc_name"],
        how="left",
        suffixes=("_lsu", "_city_intersection"),
    )
    if detail["city_weight"].isna().any():
        missing = detail.loc[detail["city_weight"].isna(), ["lusid", "lulc_code"]].drop_duplicates()
        raise ValueError(f"Missing city weights for these LSU-landuse combinations:\n{missing.to_string(index=False)}")

    detail["city_Nemission_t"] = detail["Nemission_allocated_t"] * detail["city_weight"]
    detail = detail.rename(
        columns={
            "landuse_area_ha_city_intersection": "lsu_city_landuse_area_ha",
            "landuse_area_ha_lsu": "lsu_landuse_area_ha",
        }
    )

    city_keys = ["province_code", "province", "city_code", "city", "city_type", "year", "source_group", "source_type", "lulc_code", "lulc_name"]
    city_long = (
        detail.groupby(city_keys, as_index=False)["city_Nemission_t"]
        .sum()
        .sort_values(["province_code", "city_code", "year", "source_group", "lulc_code"])
    )

    city_totals = (
        city_long.groupby(["province_code", "province", "city_code", "city", "city_type", "year", "source_group"], as_index=False)[
            "city_Nemission_t"
        ]
        .sum()
        .pivot_table(
            index=["province_code", "province", "city_code", "city", "city_type", "year"],
            columns="source_group",
            values="city_Nemission_t",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reset_index()
    )
    for col in ["NPS", "PS"]:
        if col not in city_totals.columns:
            city_totals[col] = 0.0
    city_totals["total_Nemission_t"] = city_totals["NPS"] + city_totals["PS"]
    city_totals = city_totals.rename(columns={"NPS": "NPS_t", "PS": "PS_t"})

    city_wide = city_long.pivot_table(
        index=["province_code", "province", "city_code", "city", "city_type"],
        columns=["year", "source_group", "source_type", "lulc_code", "lulc_name"],
        values="city_Nemission_t",
        aggfunc="sum",
        fill_value=0.0,
    )
    city_wide.columns = [
        f"{source_group}_{source_type}_{lulc_code}_{lulc_name}_{year}_t"
        for year, source_group, source_type, lulc_code, lulc_name in city_wide.columns
    ]
    city_wide = city_wide.reset_index()

    return detail, city_long, city_totals, city_wide


def build_checks(detail: pd.DataFrame, city_long: pd.DataFrame, weights: pd.DataFrame, weight_checks: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    yearly = []
    for year, grp in detail.groupby("year"):
        source_total = grp[["lusid", "lulc_code", "source_group", "source_type", "Nemission_allocated_t"]].drop_duplicates()[
            "Nemission_allocated_t"
        ].sum()
        allocated_total = grp["city_Nemission_t"].sum()
        yearly.append(
            {
                "year": int(year),
                "source_lsu_landuse_total_t": float(source_total),
                "allocated_city_total_t": float(allocated_total),
                "allocation_diff_t": float(allocated_total - source_total),
                "NPS_city_total_t": float(city_long.loc[(city_long["year"] == year) & (city_long["source_group"] == "NPS"), "city_Nemission_t"].sum()),
                "PS_city_total_t": float(city_long.loc[(city_long["year"] == year) & (city_long["source_group"] == "PS"), "city_Nemission_t"].sum()),
            }
        )
    checks = pd.DataFrame(yearly).sort_values("year")

    lsu_year = (
        detail.groupby(["lusid", "year"], as_index=False)
        .agg(allocated_t=("city_Nemission_t", "sum"), source_t=("Nemission_allocated_t", "sum"))
    )
    # source_t above is duplicated over cities, so recompute source from unique landuse rows.
    lsu_year_source = (
        detail[["lusid", "year", "lulc_code", "source_group", "source_type", "Nemission_allocated_t"]]
        .drop_duplicates()
        .groupby(["lusid", "year"], as_index=False)["Nemission_allocated_t"]
        .sum()
        .rename(columns={"Nemission_allocated_t": "source_t"})
    )
    lsu_year = lsu_year.drop(columns="source_t").merge(lsu_year_source, on=["lusid", "year"], how="left")
    lsu_year["diff_t"] = lsu_year["allocated_t"] - lsu_year["source_t"]

    checks["max_abs_lsu_year_diff_t"] = float(lsu_year["diff_t"].abs().max())
    checks["weight_sum_min"] = float(weight_checks["city_weight_sum"].min())
    checks["weight_sum_max"] = float(weight_checks["city_weight_sum"].max())
    checks["fallback_lsu_landuse_code_count"] = int(
        (weight_checks["weight_basis"] == "fallback_lsu_city_vector_area").sum()
    )
    checks["fallback_weight_row_count"] = int((weights["weight_basis"] == "fallback_lsu_city_vector_area").sum())
    checks["city_count"] = int(city_long["city_code"].nunique())
    checks["lsu_count"] = int(detail["lusid"].nunique())

    fallback = weight_checks.loc[weight_checks["weight_basis"] == "fallback_lsu_city_vector_area"].copy()
    return checks, fallback


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Building LSU-city intersections...")
    pair_gdf = build_lsu_city_pairs()

    print("Computing LSU-city-landuse areas...")
    pair_area, pair_area_full = compute_pair_landuse_area(pair_gdf)

    print("Building city weights...")
    weights, weight_checks = build_weights(pair_gdf, pair_area)

    print("Allocating LSU landuse emissions to city...")
    detail, city_long, city_totals, city_wide = allocate_to_city(weights)
    checks, fallback = build_checks(detail, city_long, weights, weight_checks)

    print("Writing outputs...")
    pair_area_full.to_csv(OUT_PAIR_AREA, index=False, encoding="utf-8-sig")
    weights.to_csv(OUT_WEIGHTS, index=False, encoding="utf-8-sig")
    detail.to_csv(OUT_DETAIL, index=False, encoding="utf-8-sig")
    city_long.to_csv(OUT_CITY_LONG, index=False, encoding="utf-8-sig")
    city_wide.to_csv(OUT_CITY_WIDE, index=False, encoding="utf-8-sig")
    checks.to_csv(OUT_CHECKS, index=False, encoding="utf-8-sig")
    fallback.to_csv(OUT_FALLBACK, index=False, encoding="utf-8-sig")

    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        city_totals.to_excel(writer, sheet_name="city_total_by_year", index=False)
        city_long.to_excel(writer, sheet_name="city_landuse_long", index=False)
        city_wide.to_excel(writer, sheet_name="city_landuse_wide", index=False)
        checks.to_excel(writer, sheet_name="checks", index=False)
        fallback.to_excel(writer, sheet_name="fallback_lsu_codes", index=False)
        weights.to_excel(writer, sheet_name="weights", index=False)

    print(checks.to_string(index=False))
    print(f"Saved folder: {OUT_DIR}")


if __name__ == "__main__":
    main()
