# -*- coding: utf-8 -*-
import os
from pathlib import Path

import pandas as pd

ROOT = Path(os.environ["ELRO_PRB_DATA_ROOT"])
area_file = ROOT / "shp" / "LSU_area_ha.xlsx"
input_file = ROOT / "ToAixi" / "CoupledGBA5yrs" / "01_CoupledGBA5yrs_lsunit_ls_mon_2018_source_separated.xlsx"
output_file = ROOT / "ToAixi" / "CoupledGBA5yrs" / "02_CoupledGBA5yrs_lsunit_ls_mon_2018_mass.xlsx"

kg_ha_vars = ["sedorgn","sedorgp","surqno3","lat3no3","surqsolp","sedminp","tileno3","lchlabp"]


area = pd.read_excel(area_file)
area.columns = area.columns.astype(str).str.strip()
area["LSU"] = pd.to_numeric(area["LSU"], errors="coerce")
area["Area_ha"] = pd.to_numeric(area["Area_ha"], errors="coerce")

if area["LSU"].duplicated().any():
    raise ValueError("LSU_area_ha.xlsx contains duplicated LSU values.")
if area["LSU"].isna().any() or area["Area_ha"].isna().any():
    raise ValueError("LSU or Area_ha contains missing/non-numeric values.")

source = pd.read_excel(input_file, sheet_name="source_long")
source.columns = source.columns.astype(str).str.strip()
source["unit"] = pd.to_numeric(source["unit"], errors="coerce")

out = source.merge(
    area[["LSU","Area_ha"]],
    left_on="unit",
    right_on="LSU",
    how="left",
    validate="many_to_one"
)

if out["Area_ha"].isna().any():
    missing = sorted(out.loc[out["Area_ha"].isna(),"unit"].dropna().unique().tolist())
    raise ValueError("These unit values have no LSU area match: " + str(missing[:30]))

for v in kg_ha_vars:
    out[v + "_kg"] = pd.to_numeric(out[v], errors="coerce") * out["Area_ha"]




fert = out[out["source"]=="fertilizer"].copy()
ndepo = out[out["source"]=="ndepo"].copy()
pt = out[out["source"]=="pt_effect_on_lsu"].copy()
full = out[out["source"]=="full_effect"].copy()
interaction = out[out["source"]=="interaction"].copy()
baseline = out[out["source"]=="baseline"].copy()

with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
    out.to_excel(writer, sheet_name="source_long_mass", index=False)
    baseline.to_excel(writer, sheet_name="BL_mass", index=False)
    fert.to_excel(writer, sheet_name="FERT_mass", index=False)
    ndepo.to_excel(writer, sheet_name="NDEPO_mass", index=False)
    pt.to_excel(writer, sheet_name="PT_mass", index=False)
    full.to_excel(writer, sheet_name="FULL_mass", index=False)
    interaction.to_excel(writer, sheet_name="INTERACTION_mass", index=False)


print("Matched LSU:", out["unit"].nunique())
print("Output:", output_file)
