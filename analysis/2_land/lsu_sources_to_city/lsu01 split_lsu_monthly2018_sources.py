# -*- coding: utf-8 -*-
import os
from pathlib import Path

import pandas as pd
import numpy as np

ROOT = Path(os.environ["ELRO_PRB_DATA_ROOT"])
input_file = ROOT / "ToAixi" / "CoupledGBA5yrs" / "CoupledGBA5yrs_lsunit_ls_mon_2018_2022.xlsx"
output_file = ROOT / "ToAixi" / "CoupledGBA5yrs" / "01_CoupledGBA5yrs_lsunit_ls_mon_2018_source_separated.xlsx"

year = 2018
keep_vars = ["sedorgn","sedorgp","surqno3","lat3no3",
    "surqsolp","usle","sedminp","tileno3","lchlabp"]
meta = ["jday","mon","day","yr","unit","gis_id","name"]
keys = ["yr","mon","unit","gis_id"]

BL = pd.read_excel(input_file, sheet_name="BL_ls_mon")
FC = pd.read_excel(input_file, sheet_name="FC_ls_mon")
PF = pd.read_excel(input_file, sheet_name="PF_ls_mon")
PN = pd.read_excel(input_file, sheet_name="PN_ls_mon")
PP = pd.read_excel(input_file, sheet_name="PP_ls_mon")

dfs = {"BL":BL, "FC":FC, "PF":PF, "PN":PN, "PP":PP}

for k in dfs:
    dfs[k].columns = dfs[k].columns.astype(str).str.strip().str.lower()
    if "sedmin" in dfs[k].columns and "sedminp" not in dfs[k].columns:
        dfs[k] = dfs[k].rename(columns={"sedmin":"sedminp"})
    dfs[k]["yr"] = pd.to_numeric(dfs[k]["yr"], errors="coerce")
    dfs[k] = dfs[k][dfs[k]["yr"] == year].copy()
    dfs[k] = dfs[k][meta + keep_vars].sort_values(keys).reset_index(drop=True)

BL, FC, PF, PN, PP = dfs["BL"], dfs["FC"], dfs["PF"], dfs["PN"], dfs["PP"]

for x in [FC, PF, PN, PP]:
    if not BL[keys].equals(x[keys]):
        raise ValueError("Scenario rows are not aligned with BL")

FERT = BL[meta].copy()
NDEPO = BL[meta].copy()
PT = BL[meta].copy()
FULL = BL[meta].copy()
INTERACTION = BL[meta].copy()

for v in keep_vars:
    FERT[v] = PF[v] - BL[v]
    NDEPO[v] = PN[v] - BL[v]
    PT[v] = PP[v] - BL[v]
    FULL[v] = FC[v] - BL[v]
    INTERACTION[v] = FULL[v] - FERT[v] - NDEPO[v] - PT[v]

OUT_WIDE = BL[meta].copy()
for v in keep_vars:
    OUT_WIDE[v+"_BL"] = BL[v]
    OUT_WIDE[v+"_FERT"] = FERT[v]
    OUT_WIDE[v+"_NDEPO"] = NDEPO[v]
    OUT_WIDE[v+"_PT"] = PT[v]
    OUT_WIDE[v+"_FULL"] = FULL[v]
    OUT_WIDE[v+"_INT"] = INTERACTION[v]

parts = []
for name, df in {
    "baseline":BL,
    "fertilizer":FERT,
    "ndepo":NDEPO,
    "pt_effect_on_lsu":PT,
    "full_effect":FULL,
    "interaction":INTERACTION
}.items():
    tmp = df.copy()
    tmp["source"] = name
    parts.append(tmp)

OUT_LONG = pd.concat(parts, ignore_index=True)
OUT_LONG = OUT_LONG[meta + ["source"] + keep_vars]

MONTHLY_SUM = []
for name, df in {
    "fertilizer":FERT,
    "ndepo":NDEPO,
    "pt_effect_on_lsu":PT,
    "full_effect":FULL,
    "interaction":INTERACTION
}.items():
    tmp = df.groupby(["yr","mon"], as_index=False)[keep_vars].sum()
    tmp["source"] = name
    MONTHLY_SUM.append(tmp)

MONTHLY_SUM = pd.concat(MONTHLY_SUM, ignore_index=True)
MONTHLY_SUM = MONTHLY_SUM[["yr","mon","source"] + keep_vars]

with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
    OUT_LONG.to_excel(writer, sheet_name="source_long", index=False)
    OUT_WIDE.to_excel(writer, sheet_name="source_wide", index=False)
    FERT.to_excel(writer, sheet_name="FERT", index=False)
    NDEPO.to_excel(writer, sheet_name="NDEPO", index=False)
    PT.to_excel(writer, sheet_name="PT", index=False)
    FULL.to_excel(writer, sheet_name="FULL", index=False)
    INTERACTION.to_excel(writer, sheet_name="INTERACTION", index=False)
    MONTHLY_SUM.to_excel(writer, sheet_name="monthly_sum", index=False)

print("Done:", output_file)
