import os
# -*- coding: utf-8 -*-
"""Intersect city–LSU fragments with 2020 LULC and build source-specific weights.

The output weight is normalised within each LSU (not within a city), so it can
be multiplied directly by an LSU load to apportion that load across the cities
overlapping the LSU.  A source label is retained throughout the table.
"""
from pathlib import Path
import math

import numpy as np
import pandas as pd
import geopandas as gpd
from osgeo import gdal, ogr, osr

ROOT = Path(os.environ["ELRO_PRB_DATA_ROOT"])
INTERSECTIONS = ROOT / "shp" / "lsu_city_weights" / "lsu_city_weights.gpkg"
LSU_FILE = ROOT / "shp" / "LSU.gpkg"
RASTER = ROOT.parent / "M3 EE-MRIO" / "LULC PRB" / "LULC 2020" / "2020lulc_4326.tif"
OUT_DIR = ROOT / "shp" / "lsu_city_weights"
OUT_LSU_AREA = OUT_DIR / "lsu_lulc2020_area.csv"
OUT_AREA = OUT_DIR / "lsu_city_lulc2020_area.csv"
OUT_WEIGHTS = OUT_DIR / "lsu_city_source_lulc2020_weights.csv"
OUT_CHECK = OUT_DIR / "lsu_city_source_lulc2020_weight_checks.csv"

LULC_NAMES = {
    11: "paddy_field", 12: "dry_land", 21: "forest_land", 22: "shrub_land",
    23: "open_forest", 24: "other_forest", 31: "high_grassland",
    32: "medium_grassland", 33: "low_grassland", 41: "river", 42: "lake",
    43: "reservoir_or_pond", 45: "mudflat", 46: "shoal", 51: "urban_land",
    52: "rural_residential_land", 53: "other_construction_land", 61: "sandy_land",
    63: "saline_alkali_land", 64: "marsh_land", 65: "bare_land", 66: "bare_rocky_land",
}

# This is deliberately explicit: no source is silently assigned to a generic
# population or total-area weight.  all_lulc is used for diffuse SWAT response
# scenarios; point sources are ready for the later city->LSU stage.
SOURCE_CLASSES = {
    "fertilizer": ("cropland", {11, 12}),
    "manure": ("cropland", {11, 12}),
    "aquaculture": ("reservoir_or_pond", {43}),
    "urban": ("urban_land", {51}),
    "rural": ("rural_residential_land", {52}),
    "industrial": ("other_construction_land", {53}),
    "ndepo": ("all_lulc", set(LULC_NAMES)),
    "baseline": ("all_lulc", set(LULC_NAMES)),
    "pt_effect_on_lsu": ("all_lulc", set(LULC_NAMES)),
    "full_effect": ("all_lulc", set(LULC_NAMES)),
    "interaction": ("all_lulc", set(LULC_NAMES)),
}


def cell_area_ha(gt, row_indices, width):
    """Exact spherical areas for geographic pixels in the selected rows."""
    radius = 6371008.8
    dlon = math.radians(abs(gt[1]))
    north = gt[3] + row_indices * gt[5]
    south = gt[3] + (row_indices + 1) * gt[5]
    areas = radius * radius * dlon * np.abs(np.sin(np.radians(north)) - np.sin(np.radians(south))) / 1e4
    return np.repeat(areas[:, None], width, axis=1)


def class_areas_for_geometry(dataset, geometry):
    """Return LULC-code areas for one city × LSU intersection geometry."""
    gt = dataset.GetGeoTransform()
    band = dataset.GetRasterBand(1)
    minx, miny, maxx, maxy = geometry.bounds
    x0 = max(0, int(math.floor((minx - gt[0]) / gt[1])))
    x1 = min(dataset.RasterXSize, int(math.ceil((maxx - gt[0]) / gt[1])))
    y0 = max(0, int(math.floor((maxy - gt[3]) / gt[5])))
    y1 = min(dataset.RasterYSize, int(math.ceil((miny - gt[3]) / gt[5])))
    if x1 <= x0 or y1 <= y0:
        return {}

    values = band.ReadAsArray(x0, y0, x1 - x0, y1 - y0)
    mask = gdal.GetDriverByName("MEM").Create("", x1 - x0, y1 - y0, 1, gdal.GDT_Byte)
    mask.SetGeoTransform((gt[0] + x0 * gt[1], gt[1], 0, gt[3] + y0 * gt[5], 0, gt[5]))
    mask.SetProjection(dataset.GetProjection())
    vector = ogr.GetDriverByName("Memory").CreateDataSource("")
    spatial_ref = osr.SpatialReference()
    spatial_ref.ImportFromWkt(dataset.GetProjection())
    layer = vector.CreateLayer("geometry", spatial_ref, ogr.wkbUnknown)
    feature = ogr.Feature(layer.GetLayerDefn())
    feature.SetGeometry(ogr.CreateGeometryFromWkb(geometry.wkb))
    layer.CreateFeature(feature)
    if gdal.RasterizeLayer(mask, [1], layer, burn_values=[1]) != 0:
        raise RuntimeError("Failed to rasterize an LSU-city intersection geometry")
    inside = mask.GetRasterBand(1).ReadAsArray().astype(bool)
    areas = cell_area_ha(mask.GetGeoTransform(), np.arange(y1 - y0), x1 - x0)
    records = {}
    for code in LULC_NAMES:
        area = float(areas[inside & (values == code)].sum())
        if area:
            records[code] = area
    return records


def main():
    raster = gdal.Open(str(RASTER), gdal.GA_ReadOnly)
    if raster is None:
        raise FileNotFoundError(RASTER)
    # First overlay the original LSU polygons requested by the workflow.  This
    # is the authoritative LSU × LULC inventory; the city-fragment overlay
    # below is only the subsequent apportionment required for city attribution.
    lsu = gpd.read_file(LSU_FILE).to_crs("EPSG:4326")
    if "unit" not in lsu.columns:
        raise ValueError("Original LSU.gpkg must contain the 'unit' field")
    lsu_rows = []
    for index, feature in lsu.iterrows():
        if index % 250 == 0:
            print(f"Original LSU LULC overlay: {index}/{len(lsu)}")
        if feature.geometry is None or feature.geometry.is_empty:
            continue
        for code, area_ha in class_areas_for_geometry(raster, feature.geometry).items():
            lsu_rows.append({
                "lsu_unit": int(feature.unit), "lulc_code": code,
                "lulc_class": LULC_NAMES[code], "area_ha": area_ha,
            })
    pd.DataFrame(lsu_rows).to_csv(OUT_LSU_AREA, index=False, encoding="utf-8-sig")

    fragments = gpd.read_file(INTERSECTIONS).to_crs("EPSG:4326")
    needed = ["lsu_unit", "city_gb", "city_name", "area_weight"]
    missing = set(needed) - set(fragments.columns)
    if missing:
        raise ValueError(f"LSU-city intersection is missing columns: {sorted(missing)}")

    rows = []
    for index, feature in fragments.iterrows():
        if index % 250 == 0:
            print(f"LULC overlay: {index}/{len(fragments)}")
        if feature.geometry is None or feature.geometry.is_empty:
            continue
        for code, area_ha in class_areas_for_geometry(raster, feature.geometry).items():
            rows.append({
                "lsu_unit": int(feature.lsu_unit), "city_gb": feature.city_gb,
                "city_name": feature.city_name, "area_weight": float(feature.area_weight),
                "lulc_code": code, "lulc_class": LULC_NAMES[code], "area_ha": area_ha,
            })
    area_long = pd.DataFrame(rows)
    if area_long.empty:
        raise ValueError("No LULC pixels were assigned to any LSU-city intersection")
    area_long.to_csv(OUT_AREA, index=False, encoding="utf-8-sig")

    wide = area_long.pivot_table(
        index=["lsu_unit", "city_gb", "city_name", "area_weight"],
        columns="lulc_code", values="area_ha", aggfunc="sum", fill_value=0.0,
    ).reset_index()
    for code in LULC_NAMES:
        if code not in wide:
            wide[code] = 0.0

    weight_frames = []
    for source, (target_class, codes) in SOURCE_CLASSES.items():
        part = wide[["lsu_unit", "city_gb", "city_name", "area_weight"]].copy()
        part["source"] = source
        part["lulc_target"] = target_class
        part["target_lulc_area_ha"] = wide[list(codes)].sum(axis=1)
        denom = part.groupby("lsu_unit")["target_lulc_area_ha"].transform("sum")
        part["allocation_method"] = f"LULC_{target_class}"
        part["source_lulc_weight"] = part["target_lulc_area_ha"] / denom
        # A zero target class can occur in a small city fragment.  Preserve mass
        # with the pre-existing intersection area weight and flag every use.
        fallback = denom <= 0
        fallback_area = part["area_weight"] / part.groupby("lsu_unit")["area_weight"].transform("sum")
        part.loc[fallback, "source_lulc_weight"] = fallback_area.loc[fallback]
        part.loc[fallback, "allocation_method"] = "fallback_intersection_area_no_target_LULC"
        weight_frames.append(part)
    weights = pd.concat(weight_frames, ignore_index=True)
    weights.to_csv(OUT_WEIGHTS, index=False, encoding="utf-8-sig")

    checks = weights.groupby(["lsu_unit", "source", "lulc_target"], as_index=False).agg(
        weight_sum=("source_lulc_weight", "sum"),
        target_lulc_area_ha=("target_lulc_area_ha", "sum"),
        allocation_methods=("allocation_method", lambda x: ";".join(sorted(set(x)))),
    )
    checks["difference_from_one"] = checks["weight_sum"] - 1.0
    checks["status"] = np.where(checks["difference_from_one"].abs() <= 1e-10, "PASS", "FAIL")
    checks.to_csv(OUT_CHECK, index=False, encoding="utf-8-sig")
    if not checks["status"].eq("PASS").all():
        raise ValueError("Source-LULC weights do not sum to one; see " + str(OUT_CHECK))
    print("Created:", OUT_LSU_AREA)
    print("Created:", OUT_AREA)
    print("Created:", OUT_WEIGHTS)
    print("Created:", OUT_CHECK)


if __name__ == "__main__":
    main()
