"""Operator 2 - Land: D = e (.) x.

``e`` is the emission intensity (nutrient released per unit output) and ``D`` the
nutrient emission of each producer; ``(.)`` is the element-wise product.
"""
from __future__ import annotations

import numpy as np


def nutrient_emissions(e: np.ndarray, x: np.ndarray) -> np.ndarray:
    """D = e (.) x. Broadcasts over trailing axes (e.g. species)."""
    e = np.asarray(e, dtype=float)
    x = np.asarray(x, dtype=float)
    if x.ndim == 1 and e.ndim > 1:
        x = x.reshape((-1,) + (1,) * (e.ndim - 1))
    if np.any(e < 0) or np.any(x < 0):
        raise ValueError("Emission intensity and output must be non-negative")
    return e * x


def allocate_to_land_units(release: np.ndarray, producer_to_land: np.ndarray) -> np.ndarray:
    """Return injection[land_unit, producer, ...] and enforce physical mass closure."""
    e = np.asarray(release, dtype=float)
    weights = np.asarray(producer_to_land, dtype=float)
    if e.ndim < 1 or weights.ndim != 2 or weights.shape[1] != e.shape[0]:
        raise ValueError("release and producer-to-land allocation are incompatible")
    if np.any(weights < 0) or not np.allclose(weights.sum(axis=0), 1.0):
        raise ValueError("Each producer-to-land allocation column must be non-negative and sum to one")
    injection = weights[(slice(None), slice(None)) + (None,) * (e.ndim - 1)] * e[None, ...]
    if not np.allclose(injection.sum(axis=0), e):
        raise AssertionError("Land allocation does not conserve producer release")
    return injection
