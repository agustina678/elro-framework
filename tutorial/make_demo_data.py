"""Generate the fully synthetic tutorial data (not Pearl River data)."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from elro import economy, land, river

out = Path(__file__).resolve().parent / "data"
(out / "ocean_response").mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(2018)

regions = ["Upstream", "Midstream", "Delta"]
sectors = ["Agriculture", "Industry"]
nodes = [f"{r}|{s}" for r in regions for s in sectors]           # 6 producers
groups = [r for r in regions for _ in sectors]                    # source group g
n = len(nodes)

Z = rng.uniform(0.5, 3.0, (n, n)); x0 = Z.sum(0) * 3.0 + 10.0
L = economy.leontief_inverse(Z, x0)
Y = rng.uniform(1.0, 10.0, (n, 3))                                # 3 final consumers
np.savez_compressed(out / "mrio_L_y.npz", L=L, y=Y, nodes=nodes, consumers=regions)

e = np.array([0.30, 0.05] * 3)                                    # emission intensity
pd.DataFrame({"node": nodes, "group": groups, "e": e}).to_csv(out / "emission_intensity_e.csv", index=False)

# toy river: producers drain through two tributary nodes to two outlets
net = nodes + ["T1", "T2", "O1", "O2"]
edges = [(nodes[0], "T1", 1.0), (nodes[1], "T1", 1.0), (nodes[2], "T1", 1.0),
         (nodes[3], "T2", 1.0), (nodes[4], "T2", 1.0), (nodes[5], "O2", 1.0),
         ("T1", "T2", 0.6), ("T1", "O1", 0.4), ("T2", "O1", 0.5), ("T2", "O2", 0.5)]
trans = {k: 0.9 for k in net}
Pfull = river.propagation_matrix(net, edges, trans)
P = river.outlet_matrix(Pfull, net, ["O1", "O2"])[:, :n]
pd.DataFrame(P, index=["O1", "O2"], columns=nodes).rename_axis("outlet").to_csv(out / "transport_matrix_P.csv")

# toy ocean f(M): saturating response of 8 cells to the two outlets
K = rng.uniform(0.0, 1.0, (2, 8))
f = lambda M: (K * M.reshape(-1, 1)[:2]).sum(0) / (1.0 + 0.2 * M.sum())
D = land.nutrient_emissions(e, economy.sectoral_output(L, Y.sum(1)))
rows = {"baseline": f(P @ D)}
for g in regions:
    rows[f"minus_{g}"] = f(P @ np.where(np.array(groups) == g, 0.0, D))
cells = [f"cell_{i}" for i in range(8)]
pd.DataFrame(rows, index=cells).T.rename_axis("scenario").to_csv(out / "ocean_response" / "R_scenarios.csv")
print("Synthetic tutorial data written to", out)
