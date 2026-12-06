"""Operator 4 - Ocean: R = f(M).

``f`` is an external ocean/ecological model (e.g. CMOMS); this module defines the
interface and a loader for pre-computed scenario output. The model itself is never
re-implemented or distributed here.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Mapping

import numpy as np
import pandas as pd

OceanModel = Callable[[np.ndarray], np.ndarray]  # outlet loads M -> response R[cell]


def validate_outlet_forcing(outlet_load: np.ndarray, outlet_ids) -> None:
    """Check a non-negative outlet-by-time/species load ledger before forcing export."""
    loads = np.asarray(outlet_load, dtype=float)
    if loads.ndim < 1 or loads.shape[0] != len(outlet_ids):
        raise ValueError("Outlet loads must start with an outlet axis matching outlet_ids")
    if np.any(~np.isfinite(loads)) or np.any(loads < 0):
        raise ValueError("Outlet loads must be finite and non-negative")


def run_ocean(model: OceanModel, M: np.ndarray) -> np.ndarray:
    """R = f(M) for any callable ocean model."""
    return np.asarray(model(np.asarray(M, dtype=float)), dtype=float)


def load_scenarios(path: str | Path) -> Mapping[str, np.ndarray]:
    """Read pre-computed responses: CSV with ``scenario`` column and one column per cell.

    Expected scenarios: ``baseline`` and ``minus_<group>`` for each source group.
    """
    table = pd.read_csv(path, index_col="scenario")
    return {name: row.to_numpy(dtype=float) for name, row in table.iterrows()}
