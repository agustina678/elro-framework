"""Operator 3 - River: M = P D.

``P`` is the transport matrix (outlet x source) built from a directed river network;
``M`` the outlet loads.
"""
from __future__ import annotations

from collections import defaultdict, deque

import numpy as np


def _topological_order(nodes, edges):
    degree = {node: 0 for node in nodes}
    downstream = defaultdict(list)
    for upstream, target, _ in edges:
        degree[target] += 1
        downstream[upstream].append(target)
    queue = deque(node for node in nodes if degree[node] == 0)
    order = []
    while queue:
        node = queue.popleft()
        order.append(node)
        for target in downstream[node]:
            degree[target] -= 1
            if degree[target] == 0:
                queue.append(target)
    if len(order) != len(nodes):
        raise ValueError("River network contains a directed cycle")
    return order


def propagation_matrix(nodes, edges, transmission, tolerance: float = 1e-9) -> np.ndarray:
    """Full P[receptor, source] from edges (upstream, target, split) and node transmission."""
    nodes = list(nodes)
    index = {node: i for i, node in enumerate(nodes)}
    edges = list(edges)
    split = defaultdict(float)
    downstream = defaultdict(list)
    for upstream, target, fraction in edges:
        if fraction < 0:
            raise ValueError("Routing fractions must be non-negative")
        split[upstream] += fraction
        downstream[upstream].append((target, fraction))
    for node, total in split.items():
        if abs(total - 1.0) > tolerance:
            raise ValueError(f"Fractions leaving {node} sum to {total}, not one")

    def coefficient(node):
        return transmission[node] if isinstance(transmission, dict) else transmission[index[node]]

    p = np.eye(len(nodes))
    for upstream in _topological_order(nodes, edges):
        for target, fraction in downstream[upstream]:
            p[index[target], :] += p[index[upstream], :] * coefficient(upstream) * fraction
    return p


def outlet_matrix(P: np.ndarray, nodes, outlet_nodes) -> np.ndarray:
    """Select outlet rows of a full propagation matrix -> transport matrix (outlet x source)."""
    index = {node: i for i, node in enumerate(nodes)}
    return np.asarray(P)[[index[node] for node in outlet_nodes], :]


def outlet_loads(P: np.ndarray, D: np.ndarray) -> np.ndarray:
    """M = P D. ``D`` may be (source,) or (source x contributor/species)."""
    P = np.asarray(P, dtype=float)
    D = np.asarray(D, dtype=float)
    if P.ndim != 2 or P.shape[1] != D.shape[0]:
        raise ValueError("P columns must match D sources")
    if np.any(P < 0):
        raise ValueError("Transport matrix must be non-negative")
    return P @ D
