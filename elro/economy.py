"""Operator 1 - Economy: x = L y.

``L = (I - A)^-1`` is the Leontief inverse, ``y`` final demand and ``x`` sectoral
output. Responsibility shares relabel the *same* physical producer release by
final-demand consumer; they never move a pollutant.
"""
from __future__ import annotations

import numpy as np


def leontief_inverse(transactions: np.ndarray, output: np.ndarray) -> np.ndarray:
    """Return L = (I - A)^-1 with A[i, j] = Z[i, j] / x[j]."""
    z = np.asarray(transactions, dtype=float)
    x = np.asarray(output, dtype=float).ravel()
    if z.shape != (len(x), len(x)) or np.any(x <= 0):
        raise ValueError("Z must be square and output must be strictly positive")
    return np.linalg.inv(np.eye(len(x)) - z / x[None, :])


def sectoral_output(L: np.ndarray, y: np.ndarray) -> np.ndarray:
    """x = L y (y may be a vector or a producer-by-consumer demand matrix)."""
    L = np.asarray(L, dtype=float)
    y = np.asarray(y, dtype=float)
    if L.ndim != 2 or L.shape[0] != L.shape[1] or L.shape[1] != y.shape[0]:
        raise ValueError("L must be square and conformable with y")
    return L @ y


def responsibility_shares(L: np.ndarray, final_demand: np.ndarray) -> np.ndarray:
    """Return share[producer, consumer]: output induced by each consumer's demand.

    ``final_demand`` is a (sector x consumer) matrix; each column is one consumer.
    """
    induced = sectoral_output(L, final_demand)
    total = induced.sum(axis=1, keepdims=True)
    return np.divide(induced, total, out=np.zeros_like(induced), where=total > 0)


def assign_release(release: np.ndarray, shares: np.ndarray) -> np.ndarray:
    """Append consumer responsibility without changing the producer release total."""
    release = np.asarray(release, dtype=float)
    shares = np.asarray(shares, dtype=float)
    if release.ndim < 1 or shares.ndim != 2 or shares.shape[0] != release.shape[0]:
        raise ValueError("Release and responsibility shares have incompatible producer axes")
    assigned = shares[(slice(None), slice(None)) + (None,) * (release.ndim - 1)] * release[:, None, ...]
    if not np.allclose(assigned.sum(axis=1), release):
        raise AssertionError("Consumer assignment does not close on producer release")
    return assigned
