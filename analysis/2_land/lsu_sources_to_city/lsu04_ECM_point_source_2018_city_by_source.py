# -*- coding: utf-8 -*-
import os
from pathlib import Path

import pandas as pd

ROOT = Path(os.environ["ELRO_PRB_DATA_ROOT"])
input_file = ROOT / "ToAixi" / "ecm_county_prb_flux - To Aixi.csv"
output_file = ROOT / "ToAixi" / "CoupledGBA5yrs" / "04_ECM_point_source_2018_city.xlsx"

ratio_dict = {
    "urban": {"tn":{"org":0.45,"nh3":0.20,"no3":0.35}, "tp":{"sedp":0.60,"solp":0.40}},
    "rural": {"tn":{"org":0.50,"nh3":0.25,"no3":0.25}, "tp":{"sedp":0.70,"solp":0.30}},
    "industrial": {"tn":{"org":0.35,"nh3":0.20,"no3":0.45}, "tp":{"sedp":0.70,"solp":0.30}},
    "manure": {"tn":{"org":0.50,"nh3":0.30,"no3":0.20}, "tp":{"sedp":0.80,"solp":0.20}},
    "aquaculture": {"tn":{"org":0.40,"nh3":0.30,"no3":0.30}, "tp":{"sedp":0.70,"solp":0.30}},
}

city_map = {
    "安顺":"安顺市","百色":"百色市","毕节":"毕节市","郴州":"郴州市",
    "崇左":"崇左市","东莞":"东莞市","防城港":"防城港市","佛山":"佛山市",
    "赣州":"赣州市","广州":"广州市","贵港":"贵港市","贵阳":"贵阳市",
    "桂林":"桂林市","河池":"河池市","河源":"河源市","贺州":"贺州市",
    "红河":"红河哈尼族彝族自治州","惠州":"惠州市","江门":"江门市",
    "昆明":"昆明市","来宾":"来宾市","柳州":"柳州市","六盘水":"六盘水市",
    "茂名":"茂名市","梅州":"梅州市","南宁":"南宁市",
    "黔东南":"黔东南苗族侗族自治州","黔南":"黔南布依族苗族自治州",
    "黔西南":"黔西南布依族苗族自治州","钦州":"钦州市","清远":"清远市",
    "曲靖":"曲靖市","汕尾":"汕尾市","韶关":"韶关市","深圳":"深圳市",
    "文山":"文山壮族苗族自治州","梧州":"梧州市","阳江":"阳江市",
    "永州":"永州市","玉林":"玉林市","玉溪":"玉溪市","云浮":"云浮市",
    "肇庆":"肇庆市","中山":"中山市","珠海":"珠海市"
}

df = pd.read_csv(input_file, skiprows=1)
df = df[df["year"] == 2018].copy()

source_types = ["urban","rural","industrial","manure","aquaculture"]

for s in source_types:
    df["tn_"+s] = pd.to_numeric(df["tn_"+s], errors="coerce").fillna(0)
    df["tp_"+s] = pd.to_numeric(df["tp_"+s], errors="coerce").fillna(0)

df["city_std"] = df["city"].map(city_map)
if df["city_std"].isna().any():
    print(df.loc[df["city_std"].isna(),"city"].drop_duplicates().tolist())
    raise ValueError("Some city names are not matched.")

parts = []

for s in source_types:
    tmp = df[["year","province","city_std","county"]].copy()
    tmp["source"] = s

    tmp["orgn_t"] = df["tn_"+s] * ratio_dict[s]["tn"]["org"]
    tmp["nh3n_t"] = df["tn_"+s] * ratio_dict[s]["tn"]["nh3"]
    tmp["no3n_t"] = df["tn_"+s] * ratio_dict[s]["tn"]["no3"]
    tmp["tn_t"] = tmp["orgn_t"] + tmp["nh3n_t"] + tmp["no3n_t"]

    tmp["sedp_t"] = df["tp_"+s] * ratio_dict[s]["tp"]["sedp"]
    tmp["solp_t"] = df["tp_"+s] * ratio_dict[s]["tp"]["solp"]
    tmp["tp_t"] = tmp["sedp_t"] + tmp["solp_t"]

    parts.append(tmp)

county_long = pd.concat(parts, ignore_index=True)

city_long = county_long.groupby(
    ["year","province","city_std","source"], as_index=False
)[["orgn_t","nh3n_t","no3n_t","tn_t","sedp_t","solp_t","tp_t"]].sum()

for v in ["orgn","nh3n","no3n","tn","sedp","solp","tp"]:
    city_long[v+"_kg"] = city_long[v+"_t"] * 1000

city_long = city_long.rename(columns={"city_std":"city_name"})

city_total = city_long.groupby(
    ["year","province","city_name"], as_index=False
)[["orgn_t","nh3n_t","no3n_t","tn_t","sedp_t","solp_t","tp_t",
  "orgn_kg","nh3n_kg","no3n_kg","tn_kg","sedp_kg","solp_kg","tp_kg"]].sum()

mapping = pd.DataFrame({
    "city_original": list(city_map.keys()),
    "city_name": list(city_map.values())
}).sort_values("city_name")

check_rows = []
for s in source_types:
    tn_original = df["tn_"+s].sum()
    tp_original = df["tp_"+s].sum()
    tn_split = city_long.loc[city_long["source"]==s,"tn_t"].sum()
    tp_split = city_long.loc[city_long["source"]==s,"tp_t"].sum()

    check_rows.append({
        "source":s,
        "tn_original_t":tn_original,
        "tn_split_t":tn_split,
        "tn_diff_t":tn_split-tn_original,
        "tp_original_t":tp_original,
        "tp_split_t":tp_split,
        "tp_diff_t":tp_split-tp_original
    })

check = pd.DataFrame(check_rows)

with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
    city_long.to_excel(writer, sheet_name="city_2018_pt_source", index=False)
    city_total.to_excel(writer, sheet_name="city_2018_pt_total", index=False)
    county_long.to_excel(writer, sheet_name="county_2018_pt_source", index=False)
    mapping.to_excel(writer, sheet_name="name_mapping", index=False)
    check.to_excel(writer, sheet_name="mass_check", index=False)

print("Cities:", city_long["city_name"].nunique())
print("Rows city x source:", len(city_long))
print("Output:", output_file)
