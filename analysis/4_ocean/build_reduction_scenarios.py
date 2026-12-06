"""Generate nutrient-chain and supply-chain reduction forcing."""
import numpy as np
import pandas as pd
from build_river_forcing import DATA, load_channel, write_forcing

# ---------- Configuration ----------
REDUCTION = 0.999
COMPONENT = {'no3': 'NO3', 'nh3': 'NH4', 'orgn': 'ORGN',
             'sedp': 'PO4', 'solp': 'PO4'}

# ---------- Source-labelled outlet loads ----------
def load_contributions(filename):
    data = pd.read_csv(DATA / filename)
    data['component'] = data['species'].map(COMPONENT)
    if data[['month', 'outlet', 'region', 'component', 'value_kg']].isna().any().any():
        raise ValueError('Incomplete source-labelled loads')
    if not np.isfinite(data.value_kg).all():
        raise ValueError('Non-finite source loads')
    return data.groupby(['month', 'outlet', 'region', 'component']).value_kg.sum()


# ---------- Reduction scenarios ----------
def reduce_loads(baseline, contributions, region=None):
    total = contributions.groupby(level=['month', 'outlet', 'component']).sum()
    selected = total if region is None else contributions.xs(region, level='region')
    result = {}
    for (month, outlet), raw in baseline.items():
        result[month, outlet] = {}
        for component, mass in raw.items():
            key = (month, outlet, component)
            available = float(total.get(key, 0.0))
            source = float(selected.get(key, 0.0))
            if available < 0 or source < 0 or source > available + 1e-6:
                raise ValueError(f'Invalid attribution share: {key}')
            share = source / available if available > 0 else 0.0
            # Reduce the selected share of the attributable channel load.
            result[month, outlet][component] = mass - REDUCTION * min(mass, available) * share
    return result


if __name__ == '__main__':
    baseline = load_channel()
    nutrient_chain = load_contributions('nutrient_chain_outlet_loads.csv')
    supply_chain = load_contributions('supply_chain_outlet_loads.csv')
    for lens, loads in [('nutrient_chain', nutrient_chain), ('supply_chain', supply_chain)]:
        for region in loads.index.get_level_values('region').unique():
            write_forcing(reduce_loads(baseline, loads, region), f'{lens}_{region}.nc')
    write_forcing(reduce_loads(baseline, nutrient_chain), 'all_attributable_reduction.nc')
