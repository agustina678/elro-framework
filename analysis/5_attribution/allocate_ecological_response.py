"""Allocate simulated regional ecological responses to city-sector loads."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA, OUT = ROOT / 'data', ROOT / 'output'
ALPHAS = (0.25, 0.50, 0.75)
PRIMARY_ALPHA = 0.50
TERMS = ['NetBurden', 'PositiveBurden', 'NegativeBurden']
GROUP = ['framework', 'region', 'month']

# ---------- Monthly city-sector attribution ----------
def allocate(loads, responses):
    keys = GROUP + ['city', 'sector']
    loads = loads.groupby(keys, as_index=False)[['TN_kg', 'TP_kg']].sum()
    # Non-negative weights are formed after summing the signed outlet loads.
    loads[['TN_kg', 'TP_kg']] = loads[['TN_kg', 'TP_kg']].clip(lower=0)
    if responses.duplicated(GROUP + ['Metric']).any():
        raise ValueError('Duplicate regional responses')
    available = responses[GROUP].drop_duplicates()
    # Nutrient-chain sources outside the experiment domain have no assigned response.
    loads = loads.loc[~(loads.framework.eq('nutrient_chain') & loads.region.isin(['Not_in_PHY_removal', 'Not_in_nutrient_chain_removal']))]
    loads = loads.merge(available, on=GROUP, how='left', indicator=True, validate='many_to_one')
    if not loads['_merge'].eq('both').all():
        raise ValueError('Missing regional ecological response')
    loads = loads.drop(columns='_merge')
    if not responses.groupby(['framework', 'Metric', 'month']).BaselineBurden.nunique().eq(1).all():
        raise ValueError('Inconsistent baseline across regional experiments')
    for nutrient in ['TN', 'TP']:
        total = loads.groupby(GROUP)[f'{nutrient}_kg'].transform('sum')
        if (total <= 0).any():
            raise ValueError(f'Undefined {nutrient} share')
        loads[f'{nutrient}_share'] = loads[f'{nutrient}_kg'] / total
    result = loads.merge(responses, on=GROUP, validate='many_to_many')
    for alpha in ALPHAS:
        tag = f'{alpha:.2f}'.replace('.', '_')
        weight = alpha * result.TN_share + (1 - alpha) * result.TP_share
        result[f'NP_weight_alpha_{tag}'] = weight
        for term in TERMS:
            name = f'{term}_allocated_alpha_{tag}'
            result[name] = result[term] * weight
            result[f'{term}_pct_of_monthly_BASE_alpha_{tag}'] = 100 * result[name] / result.BaselineBurden.where(result.BaselineBurden > 0)
            actual = result.groupby(GROUP + ['Metric'])[name].sum()
            expected = responses.set_index(GROUP + ['Metric'])[term]
            if not np.allclose(actual.reindex(expected.index), expected, atol=1e-8, rtol=1e-12):
                raise ValueError('Regional response allocation does not close')
    return result

# ---------- Annual ecological attribution ----------
def main():
    loads = pd.read_csv(OUT / 'city_sector_outlet_loads.csv')
    response = pd.read_csv(DATA / 'regional_ecological_responses.csv').rename(
        columns={'Framework': 'framework', 'Region': 'region', 'Month': 'month'})
    # Accept historical case-study labels while emitting the public terminology.
    response['framework'] = response['framework'].replace({'PHY': 'nutrient_chain', 'MRIO': 'supply_chain'})
    monthly = allocate(loads, response)
    fields = [c for c in monthly if '_allocated_alpha_' in c]
    annual = monthly.groupby(['framework', 'region', 'city', 'sector', 'Metric'], as_index=False)[['TN_kg', 'TP_kg'] + fields].sum()
    baseline = response.groupby(['framework', 'Metric', 'month']).BaselineBurden.first().groupby(level=[0, 1]).sum().rename('Annual_BASE_Burden')
    annual = annual.merge(baseline.reset_index(), on=['framework', 'Metric'], validate='many_to_one')
    for col in fields:
        annual[col.replace('_allocated_', '_pct_of_annual_BASE_')] = 100 * annual[col] / annual.Annual_BASE_Burden.where(annual.Annual_BASE_Burden > 0)
    primary = f'NetBurden_allocated_alpha_{PRIMARY_ALPHA:.2f}'.replace('.', '_')
    annual['Annual_NetResponsePct_of_BASE'] = 100 * annual[primary] / annual.Annual_BASE_Burden.where(annual.Annual_BASE_Burden > 0)
    annual['Annual_NetResponseRank'] = annual.groupby(['framework', 'Metric'])[primary].rank(method='dense', ascending=False).astype(int)
    monthly.to_csv(OUT / 'city_sector_monthly_ecological_attribution.csv', index=False)
    annual.to_csv(OUT / 'city_sector_annual_ecological_attribution.csv', index=False)


if __name__ == '__main__':
    main()
