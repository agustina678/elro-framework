"""Route source-labelled LSU loads to selected river outlets."""
from pathlib import Path
import numpy as np
import pandas as pd

# ---------- Paths and configuration ----------
ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
OUT = ROOT / 'output'
OUTLETS = [381, 382, 384, 398, 537, 542, 547, 558]
SPECIES = {'orgn': 'orgn_kg', 'nh3': 'nh3n_kg', 'no3': 'no3n_kg',
           'sedp': 'sedp_kg', 'solp': 'solp_kg'}
LABELS = ['city_gb', 'city_name', 'source', 'sector_42_id']

# ---------- LSU-to-outlet propagation ----------
def route_loads(loads, nodes, P, outlets, column):
    index = {u: i for i, u in enumerate(nodes)}
    if P.shape != (len(nodes), len(nodes)):
        raise ValueError('Propagation matrix and node mapping do not match.')
    if not np.isfinite(P).all() or (P < 0).any():
        raise ValueError('Invalid propagation matrix.')
    values = loads[column].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError('Non-finite LSU load.')
    labels = loads[LABELS].drop_duplicates().reset_index(drop=True)
    labels['label_id'] = labels.index
    local = loads.merge(labels, on=LABELS, validate='many_to_one')
    D = np.zeros((len(nodes), len(labels)))
    rows = local['lsu_unit'].map(index)
    if rows.isna().any():
        raise ValueError('LSU loads outside the routing domain.')
    np.add.at(D, (rows.to_numpy(dtype=int), local['label_id'].to_numpy()),
              local[column].to_numpy(dtype=float))
    if not np.isclose(D.sum(), values.sum(), rtol=1e-10, atol=1e-6):
        raise ValueError('LSU matrix assembly does not conserve load.')
    M = P[[index[u] for u in outlets], :] @ D
    i, j = np.nonzero(M)
    result = labels.iloc[j][LABELS].reset_index(drop=True)
    result['outlet'] = np.asarray(outlets)[i]
    result['value_kg'] = M[i, j]
    return result


def main():
    # ---------- Source-preserved LSU input from Land operator ----------
    loads = pd.read_csv(DATA / 'lsu_injection.csv')
    mapping = pd.read_csv(OUT / 'river_Pmatrix_mapping.csv').sort_values('matrix_index')
    nodes = mapping['unit'].tolist()
    if len(set(nodes)) != len(nodes) or mapping['matrix_index'].tolist() != list(range(len(nodes))):
        raise ValueError('Invalid river matrix mapping.')
    if not set(loads['mon']).issubset(range(1, 13)):
        raise ValueError('Invalid inventory month.')
    if not loads['lsu_unit'].isin(nodes).all():
        raise ValueError('Resolve and record out-of-domain LSU loads in Land operator.')

    # ---------- Monthly outlet delivery ----------
    results = []
    with np.load(OUT / 'river_Pmatrix.npz') as matrices:
        for month in range(1, 13):
            local = loads[loads['mon'] == month]
            for sp, column in SPECIES.items():
                result = route_loads(local, nodes, matrices[f'm{month:02d}_{sp}'],
                                     OUTLETS, column)
                result.insert(0, 'species', sp)
                result.insert(0, 'month', month)
                results.append(result)

    # ---------- Output ----------
    pd.concat(results, ignore_index=True).to_csv(OUT / 'outlet_loads.csv', index=False)


if __name__ == '__main__':
    main()
