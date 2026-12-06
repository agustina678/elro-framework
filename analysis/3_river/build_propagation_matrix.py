"""Build monthly, species-specific river propagation matrices."""
from pathlib import Path
from collections import defaultdict, deque
import numpy as np
import pandas as pd

# ---------- Paths and configuration ----------
ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
OUT = ROOT / 'output'
SPECIES = ['orgn', 'nh3', 'no3', 'sedp', 'solp']
EXCLUDE_UNITS = {550, 553, 556}  # PRB routing-domain exclusions

# ---------- River network ----------
def build_network(topology, excluded):
    nodes = sorted(set(topology['id'].astype(int)) - excluded)
    index = {u: i for i, u in enumerate(nodes)}
    downstream = defaultdict(list)
    indegree = dict.fromkeys(nodes, 0)
    if topology['id'].duplicated().any():
        raise ValueError('Duplicate channel IDs.')

    for row in topology.itertuples(index=False):
        u = int(row.id)
        if u not in index:
            continue
        fractions = []
        for j in range(1, 4):
            v = getattr(row, f'out_{j}_obj_id')
            f = getattr(row, f'out_{j}_frac')
            if pd.isna(v) or v == 0:
                continue
            v = int(v)
            if not np.isfinite(f) or f < 0:
                raise ValueError(f'Invalid routing fraction at {u}.')
            fractions.append(f)
            if v in excluded:
                continue
            if v not in index:
                raise ValueError(f'Unknown downstream node {v}.')
            downstream[u].append((v, f))
            indegree[v] += 1
        if fractions and not np.isclose(sum(fractions), 1, rtol=0, atol=1e-10):
            raise ValueError(f'Routing fractions at {u} do not sum to one.')

    # ---------- Topological order ----------
    queue = deque(u for u in nodes if indegree[u] == 0)
    order = []
    while queue:
        u = queue.popleft()
        order.append(u)
        for v, _ in downstream[u]:
            indegree[v] -= 1
            if indegree[v] == 0:
                queue.append(v)
    if len(order) != len(nodes):
        raise ValueError('River network contains a cycle.')
    return nodes, index, downstream, order

# ---------- Propagation matrix ----------
def propagation_matrix(nodes, index, downstream, order, sigma):
    P = np.eye(len(nodes))
    for u in order:
        for v, fraction in downstream[u]:
            P[index[v], :] += P[index[u], :] * sigma[index[u]] * fraction
    return P


def main():
    topology = pd.read_excel(DATA / 'river_topology.xlsx')
    channel = pd.read_excel(DATA / 'channel_monthly.xlsx')
    nodes, index, downstream, order = build_network(topology, EXCLUDE_UNITS)
    channel = channel[~channel['unit'].isin(EXCLUDE_UNITS)]
    if 'yr' in channel and channel['yr'].nunique() != 1:
        raise ValueError('Supply channel data for one analysis year.')
    matrices = {}

    # ---------- Monthly transmission coefficients ----------
    for month in range(1, 13):
        m = channel[channel['mon'] == month].set_index('unit')
        if not m.index.is_unique or set(m.index) != set(nodes):
            raise ValueError(f'Invalid channel coverage in month {month}.')
        m = m.loc[nodes]
        for sp in SPECIES:
            fin = m[f'{sp}_in'].to_numpy(dtype=float)
            fout = m[f'{sp}_out'].to_numpy(dtype=float)
            if not np.isfinite(fin).all() or not np.isfinite(fout).all():
                raise ValueError('Missing or non-finite channel flux.')
            sigma = np.divide(fout, fin, out=np.zeros_like(fin), where=fin > 0)
            sigma = np.clip(sigma, 0, 1)
            matrices[f'm{month:02d}_{sp}'] = propagation_matrix(
                nodes, index, downstream, order, sigma)

    # ---------- Output ----------
    OUT.mkdir(exist_ok=True)
    np.savez_compressed(OUT / 'river_Pmatrix.npz', **matrices)
    pd.DataFrame({'matrix_index': range(len(nodes)), 'unit': nodes}).to_csv(
        OUT / 'river_Pmatrix_mapping.csv', index=False)


if __name__ == '__main__':
    main()
