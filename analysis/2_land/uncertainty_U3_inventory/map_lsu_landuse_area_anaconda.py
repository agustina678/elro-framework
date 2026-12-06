# -*- coding: utf-8 -*-
from __future__ import annotations

import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from pyproj import Geod
from rasterio.features import rasterize


import os
BASE = Path(os.environ.get("ELRO_PRB_DATA_ROOT", Path(__file__).resolve().parent))
LSU_SHP = BASE / "M3 EE-MRIO" / "SWAT" / "shp" / "lsus.shp"
LULC_TIF = BASE / "M3 EE-MRIO" / "LULC PRB" / "LULC 2020" / "2020lulc_4326.tif"
LULC_CLR = BASE / "M3 EE-MRIO" / "LULC PRB" / "LULC 2020" / "LULC 2020.clr"
OUT_DIR = BASE / "M7 uncertainty" / "U3_inventory"

OUT_WIDE = OUT_DIR / "lsu_landuse_area_2020_wide.csv"
OUT_LONG = OUT_DIR / "lsu_landuse_area_2020_long.csv"
OUT_LOOKUP = OUT_DIR / "lulc_2020_code_lookup.csv"
OUT_CHECKS = OUT_DIR / "lsu_landuse_area_2020_checks.csv"
OUT_XLSX = OUT_DIR / "lsu_landuse_area_2020.xlsx"


def read_lulc_lookup(path: Path) -> pd.DataFrame:
    rows = []
    text = None
    for encoding in ("utf-8", "gbk", "gb18030"):
        try:
            text = path.read_text(encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = path.read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        parts = line.strip().split(maxsplit=5)
        if len(parts) < 6:
            continue
        try:
            code = int(float(parts[0]))
        except ValueError:
            continue
        rows.append(
            {
                "lulc_code": code,
                "r": int(parts[1]),
                "g": int(parts[2]),
                "b": int(parts[3]),
                "alpha": int(parts[4]),
                "lulc_name": parts[5],
            }
        )
    return pd.DataFrame(rows).sort_values("lulc_code")


def safe_col_name(code: int, name: str) -> str:
    clean = re.sub(r"[^\w]+", "_", str(name), flags=re.UNICODE).strip("_")
    return f"lulc_{code}_{clean}_ha" if clean else f"lulc_{code}_ha"


def pixel_area_by_row_ha(transform: rasterio.Affine, height: int) -> np.ndarray:
    """Geodesic area for one raster pixel in each row, returned in hectares."""
    geod = Geod(ellps="WGS84")
    x_left = transform.c
    x_right = transform.c + transform.a
    row_areas = np.zeros(height, dtype=np.float64)
    for row in range(height):
        y_top = transform.f + row * transform.e
        y_bottom = y_top + transform.e
        area_m2, _ = geod.polygon_area_perimeter(
            [x_left, x_right, x_right, x_left],
            [y_top, y_top, y_bottom, y_bottom],
        )
        row_areas[row] = abs(area_m2) / 10_000.0
    return row_areas


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    lookup = read_lulc_lookup(LULC_CLR)
    lookup = lookup[lookup["lulc_code"] > 0].copy()
    label_by_code = dict(zip(lookup["lulc_code"], lookup["lulc_name"]))
    col_by_code = {int(row.lulc_code): safe_col_name(int(row.lulc_code), row.lulc_name) for row in lookup.itertuples()}

    lsu = gpd.read_file(LSU_SHP)
    if lsu.crs is None:
        raise ValueError(f"LSU shapefile has no CRS: {LSU_SHP}")
    lsu["geometry"] = lsu.geometry.make_valid()
    lsu["LSUID"] = pd.to_numeric(lsu["LSUID"], errors="raise").astype(int)
    lsu["lsu_geometry_area_ha"] = lsu.geometry.area / 10_000.0
    lsu["lsu_area_shp_ha"] = pd.to_numeric(lsu["Shape_Area"], errors="coerce")

    with rasterio.open(LULC_TIF) as src:
        lulc = np.rint(src.read(1)).astype(np.int16)
        lsu_raster_crs = lsu.to_crs(src.crs)
        shapes = (
            (geom, int(lsuid))
            for geom, lsuid in zip(lsu_raster_crs.geometry, lsu_raster_crs["LSUID"])
            if geom is not None and not geom.is_empty
        )
        lsu_zone = rasterize(
            shapes=shapes,
            out_shape=(src.height, src.width),
            transform=src.transform,
            fill=0,
            dtype="uint32",
            all_touched=False,
        )
        row_area_ha = pixel_area_by_row_ha(src.transform, src.height)

    valid = (lsu_zone > 0) & (lulc > 0)
    rows, cols = np.nonzero(valid)
    long = pd.DataFrame(
        {
            "LSUID": lsu_zone[rows, cols].astype(np.int64),
            "lulc_code": lulc[rows, cols].astype(np.int16),
            "pixel_count": 1,
            "area_ha": row_area_ha[rows],
        }
    )
    long = (
        long.groupby(["LSUID", "lulc_code"], as_index=False)
        .agg(pixel_count=("pixel_count", "sum"), area_ha=("area_ha", "sum"))
        .sort_values(["LSUID", "lulc_code"])
    )
    long["lulc_name"] = long["lulc_code"].map(label_by_code).fillna("")

    wide_area = long.pivot_table(index="LSUID", columns="lulc_code", values="area_ha", aggfunc="sum", fill_value=0.0)
    for code in lookup["lulc_code"]:
        if int(code) not in wide_area.columns:
            wide_area[int(code)] = 0.0
    wide_area = wide_area[sorted(wide_area.columns)]
    wide_area = wide_area.rename(columns={code: col_by_code.get(int(code), f"lulc_{int(code)}_ha") for code in wide_area.columns})
    wide_area = wide_area.reset_index()

    base_cols = lsu[["LSUID", "gis_id", "Shape_Area", "lsu_area_shp_ha", "lsu_geometry_area_ha"]].copy()
    wide = base_cols.merge(wide_area, on="LSUID", how="left")
    lulc_area_cols = [c for c in wide.columns if c.startswith("lulc_") and c.endswith("_ha")]
    wide[lulc_area_cols] = wide[lulc_area_cols].fillna(0.0)
    wide["lulc_mapped_area_ha"] = wide[lulc_area_cols].sum(axis=1)
    wide["lulc_mapped_minus_geometry_area_ha"] = wide["lulc_mapped_area_ha"] - wide["lsu_geometry_area_ha"]
    wide["lulc_mapped_minus_shp_area_ha"] = wide["lulc_mapped_area_ha"] - wide["lsu_area_shp_ha"]
    wide = wide.sort_values("LSUID")

    checks = pd.DataFrame(
        [
            {
                "lsu_count": len(lsu),
                "lsu_with_lulc_count": int((wide["lulc_mapped_area_ha"] > 0).sum()),
                "lulc_codes_in_raster_count": int(long["lulc_code"].nunique()),
                "sum_lsu_shp_area_ha": float(wide["lsu_area_shp_ha"].sum()),
                "sum_lsu_geometry_area_ha": float(wide["lsu_geometry_area_ha"].sum()),
                "sum_lulc_mapped_area_ha": float(wide["lulc_mapped_area_ha"].sum()),
                "mean_abs_diff_lulc_vs_geometry_ha": float(wide["lulc_mapped_minus_geometry_area_ha"].abs().mean()),
                "max_abs_diff_lulc_vs_geometry_ha": float(wide["lulc_mapped_minus_geometry_area_ha"].abs().max()),
                "rasterize_rule": "pixel_center_all_touched_false",
                "area_unit": "ha",
            }
        ]
    )

    lookup.to_csv(OUT_LOOKUP, index=False, encoding="utf-8-sig")
    long.to_csv(OUT_LONG, index=False, encoding="utf-8-sig")
    wide.to_csv(OUT_WIDE, index=False, encoding="utf-8-sig")
    checks.to_csv(OUT_CHECKS, index=False, encoding="utf-8-sig")

    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        wide.to_excel(writer, sheet_name="lsu_lulc_wide", index=False)
        long.to_excel(writer, sheet_name="lsu_lulc_long", index=False)
        lookup.to_excel(writer, sheet_name="lulc_lookup", index=False)
        checks.to_excel(writer, sheet_name="checks", index=False)

    print(f"Saved wide table: {OUT_WIDE}")
    print(f"Saved long table: {OUT_LONG}")
    print(f"Saved workbook: {OUT_XLSX}")
    print(checks.to_string(index=False))


if __name__ == "__main__":
    main()
