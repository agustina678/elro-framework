"""Attribute routed producer loads to final demand without relocating emissions."""
from pathlib import Path
import numpy as np
import pandas as pd

# ---------- Paths and configuration ----------
ROOT = Path(__file__).resolve().parent
DATA, OUT = ROOT / 'data', ROOT / 'output'
RIVER = ROOT.parent / '3_river'
SOURCES = {'fertilizer', 'urban', 'rural', 'industrial', 'manure', 'aquaculture'}
SPECIES = {'orgn': 'orgn', 'nh3': 'nh3n', 'no3': 'no3n', 'sedp': 'sedp', 'solp': 'solp'}
PRODUCER = ['city_gb', 'city', 'mrio_city', 'sector']
ALIASES = {'Yuulin': 'Yulin', 'Qiandongnan Miao and Dong': 'Qiandongnan',
           'Qiannan Buyei and Miao': 'Qiannan', 'Qianxinan Buyei and Miao': 'Qianxinan'}

# ---------- Producer-to-consumer weights ----------
def final_demand_weights(filename, producers):
    keys = ['mrio_city', 'sector']
    active = pd.MultiIndex.from_frame(producers[keys].drop_duplicates())
    parts = []
    cols = ['Producer_City', 'Producer_Sector', 'Consumer_City', 'Consumer_Sector', 'Value']
    for chunk in pd.read_csv(filename, usecols=cols, chunksize=250_000):
        chunk[['Producer_City', 'Consumer_City']] = chunk[['Producer_City', 'Consumer_City']].replace(ALIASES)
        chunk = chunk[pd.MultiIndex.from_frame(chunk[cols[:2]]).isin(active)].copy()
        chunk['Value'] = pd.to_numeric(chunk['Value'], errors='raise')
        if not np.isfinite(chunk.Value).all():
            raise ValueError('Invalid EE-MRIO values')
        parts.append(chunk.groupby(cols[:4], as_index=False).Value.sum())
    flows = pd.concat(parts).groupby(cols[:4], as_index=False).Value.sum()
    table = flows.pivot(index=cols[:2], columns=cols[2:4], values='Value').reindex(active).fillna(0)
    values = table.to_numpy(copy=True)
    proxy = np.full(len(active), 'producer_city_sector', dtype=object)
    # Preserve the case-study allocation rule for zero-sum producer rows.
    for i in np.flatnonzero(values.sum(axis=1) <= 0):
        same = active.get_level_values(1) == active[i][1]
        replacement = values[same].sum(axis=0)
        proxy[i] = 'same_sector'
        if replacement.sum() <= 0:
            replacement = values.sum(axis=0)
            proxy[i] = 'all_active_producers'
        if replacement.sum() <= 0:
            raise ValueError('No positive final-demand distribution')
        values[i] = replacement
    weights = values / values.sum(axis=1, keepdims=True)
    rows = active.get_indexer(pd.MultiIndex.from_frame(producers[keys]))
    return weights[rows], table.columns, proxy[rows]

# ---------- Attribution of routed loads ----------
def main():
    OUT.mkdir(exist_ok=True)
    cities = pd.read_csv(DATA / 'producer_mapping.csv')
    sectors = pd.read_csv(DATA / 'sector_mapping.csv')
    region_table = pd.read_csv(DATA / 'consumer_regions.csv')
    normalize = lambda x: x.str.lower().str.strip().str.replace(' ', '', regex=False).str.replace('-', '', regex=False)
    regions = region_table.set_index(normalize(region_table.city)).region
    regions = regions[~regions.index.duplicated()]
    def harmonize(frame):
        frame = frame[frame.source.isin(SOURCES)].drop(columns=['city_name'], errors='ignore')
        frame = frame.merge(cities, on='city_gb', how='left', validate='many_to_one')
        frame = frame.merge(sectors, on='sector_42_id', how='left', validate='many_to_one')
        if frame[PRODUCER + ['region']].isna().any().any():
            raise ValueError('Incomplete producer mapping')
        return frame
    # Include all injected producers, even when their outlet delivery is zero.
    injection = harmonize(pd.read_csv(RIVER / 'data' / 'lsu_injection.csv'))
    producers = injection[PRODUCER].drop_duplicates().sort_values(['city', 'sector']).reset_index(drop=True)
    physical = harmonize(pd.read_csv(RIVER / 'output' / 'outlet_loads.csv'))
    physical = physical.groupby(['month', 'outlet', 'species', *PRODUCER, 'region'], as_index=False).value_kg.sum()
    consumer_parts, coverage = [], []
    for month in range(1, 13):
        for species, stem in SPECIES.items():
            W, consumers, proxy = final_demand_weights(DATA / 'mrio' / f'{stem}_m{month:02d}_long.csv', producers)
            part = physical[(physical.month == month) & (physical.species == species)]
            labels = pd.MultiIndex.from_frame(producers[PRODUCER])
            M = part.pivot_table(index='outlet', columns=PRODUCER, values='value_kg', aggfunc='sum', fill_value=0)
            if not M.columns.isin(labels).all():
                raise ValueError('Routed producer not in injection inventory')
            M = M.reindex(columns=labels, fill_value=0)
            C = M.to_numpy() @ W
            if not np.allclose(C.sum(axis=1), M.sum(axis=1), rtol=1e-11, atol=1e-6):
                raise ValueError('Final-demand allocation changes outlet mass')
            i, j = np.nonzero(C)
            consumer_parts.append(pd.DataFrame({'month': month, 'species': species,
                'outlet': M.index.to_numpy()[i], 'city': consumers.get_level_values(0).to_numpy()[j],
                'sector': consumers.get_level_values(1).to_numpy()[j], 'value_kg': C[i, j]}))
            if (proxy != 'producer_city_sector').any():
                coverage.append(producers.assign(month=month, species=species, method=proxy).loc[proxy != 'producer_city_sector'])
    nutrient_chain = physical[['month', 'outlet', 'species', 'city', 'sector', 'region', 'value_kg']]
    supply_chain = pd.concat(consumer_parts, ignore_index=True)
    supply_chain['region'] = normalize(supply_chain.city).map(regions).fillna('Outside_PRB')
    nutrient_chain.to_csv(OUT / 'nutrient_chain_outlet_loads.csv', index=False)
    supply_chain.to_csv(OUT / 'supply_chain_outlet_loads.csv', index=False)
    if coverage:
        pd.concat(coverage, ignore_index=True).to_csv(OUT / 'final_demand_proxy_rows.csv', index=False)


if __name__ == '__main__':
    main()
