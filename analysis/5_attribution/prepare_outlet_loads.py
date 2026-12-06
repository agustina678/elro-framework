"""Harmonize routed loads with the nutrient reduction forcing."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA, OUT = ROOT / 'data', ROOT / 'output'
OCEAN = ROOT.parent / '4_ocean'
YEAR = 2018
COMPONENT = {'no3': 'NO3', 'nh3': 'NH4', 'orgn': 'ORGN', 'sedp': 'PO4', 'solp': 'PO4'}
KEYS = ['month', 'outlet', 'component']

# ---------- Forcing-consistent loads ----------
def cap_factors(nutrient_chain, baseline):
    total = nutrient_chain.groupby(KEYS).value_kg.sum().rename('attributable_kg')
    available = baseline.set_index(KEYS).value_kg.rename('baseline_kg')
    factors = total.to_frame().join(available)
    if factors.baseline_kg.isna().any() or (factors.baseline_kg < 0).any():
        raise ValueError('Missing or invalid baseline forcing mass')
    a, b = factors.attributable_kg, factors.baseline_kg
    factors['cap_factor'] = np.where(a > 0, np.minimum(a, b) / a.where(a > 0), 1.)
    return factors.reset_index()[KEYS + ['cap_factor']]


def main():
    nutrient_chain = pd.read_csv(OUT / 'nutrient_chain_outlet_loads.csv').assign(framework='nutrient_chain')
    supply_chain = pd.read_csv(OUT / 'supply_chain_outlet_loads.csv').assign(framework='supply_chain')
    for frame in (nutrient_chain, supply_chain):
        frame['component'] = frame.species.map(COMPONENT)
        if frame.component.isna().any():
            raise ValueError('Unknown nutrient species')
    # Same full-channel baseline and component definitions as the Ocean operator.
    raw = pd.read_excel(OCEAN / 'data' / 'channel_fluxes.xlsx', sheet_name='FC_sd_mon')
    raw.columns = raw.columns.str.strip().str.lower()
    raw = raw.loc[raw.yr.eq(YEAR) & raw.unit.isin(nutrient_chain.outlet.unique())].copy()
    raw = raw.assign(NO3=raw.no3_out + raw.no2_out, NH4=raw.nh3_out,
                     ORGN=raw.orgn_out, PO4=raw.solp_out + raw.sedp_out)
    baseline = raw.rename(columns={'mon': 'month', 'unit': 'outlet'}).melt(
        id_vars=['month', 'outlet'], value_vars=['NO3', 'NH4', 'ORGN', 'PO4'],
        var_name='component', value_name='value_kg')
    if baseline.duplicated(KEYS).any():
        raise ValueError('Duplicate baseline loads')
    p, c = nutrient_chain.groupby(KEYS).value_kg.sum(), supply_chain.groupby(KEYS).value_kg.sum()
    balance = pd.concat([p, c], axis=1).fillna(0)
    if not np.allclose(balance.iloc[:, 0], balance.iloc[:, 1], rtol=1e-11, atol=1e-6):
        raise ValueError('Nutrient-chain and supply-chain component totals differ')
    factors = cap_factors(nutrient_chain, baseline)
    data = pd.concat([nutrient_chain, supply_chain], ignore_index=True).merge(factors, on=KEYS, how='left', validate='many_to_one')
    # A missing nutrient-chain component can only correspond to zero total in both views.
    data['cap_factor'] = data.cap_factor.fillna(1.)
    data['effective_kg'] = data.value_kg * data.cap_factor
    data['nutrient'] = np.where(data.species.isin(['orgn', 'nh3', 'no3']), 'TN', 'TP')
    keys = ['framework', 'month', 'outlet', 'region', 'city', 'sector']
    wide = data.pivot_table(index=keys, columns='nutrient', values='effective_kg', aggfunc='sum', fill_value=0)
    wide = wide.reindex(columns=['TN', 'TP'], fill_value=0).rename(columns={'TN': 'TN_kg', 'TP': 'TP_kg'})
    wide.reset_index().to_csv(OUT / 'city_sector_outlet_loads.csv', index=False)


if __name__ == '__main__':
    main()
