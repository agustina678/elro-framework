"""Operator 5 - Attribution: dR_g = R(M) - R(M^(-g)).

``g`` is a source group (region, sector, city ...) and ``M^(-g)`` the outlet loads
with group g's emissions removed. The same physical result is reported under
producer labels (nutrient chain) and final-demand labels (supply chain).
"""
from __future__ import annotations

import numpy as np


def delta_R(R_baseline: np.ndarray, R_without_g: np.ndarray) -> np.ndarray:
    """dR_g = R(M) - R(M^(-g)), cell by cell."""
    base = np.asarray(R_baseline, dtype=float)
    without = np.asarray(R_without_g, dtype=float)
    if base.shape != without.shape:
        raise ValueError("Baseline and removal responses must share a grid")
    return base - without


def attribute_by_group(model, P: np.ndarray, D: np.ndarray, group_of_source) -> dict:
    """Run the removal experiments for every group with an arbitrary callable ocean model.

    Returns {group: dR_g}. ``group_of_source[i]`` labels each source (column of P).
    """
    P = np.asarray(P, dtype=float)
    D = np.asarray(D, dtype=float)
    labels = np.asarray(group_of_source)
    R_base = np.asarray(model(P @ D), dtype=float)
    out = {}
    for g in dict.fromkeys(labels.tolist()):
        D_minus = np.where(labels == g, 0.0, D)
        out[g] = delta_R(R_base, model(P @ D_minus))
    return out


def delivery_shares(contributor_outlet_load: np.ndarray) -> np.ndarray:
    """Return w[contributor, outlet], normalised independently for each outlet."""
    loads = np.asarray(contributor_outlet_load, dtype=float)
    total = loads.sum(axis=0, keepdims=True)
    return np.divide(loads, total, out=np.zeros_like(loads), where=total > 0)


def apply_responsibility(producer_outlet_load: np.ndarray, producer_consumer_share: np.ndarray) -> np.ndarray:
    """Relabel physical producer outlet loads as final-demand consumer outlet loads."""
    load = np.asarray(producer_outlet_load, dtype=float)
    share = np.asarray(producer_consumer_share, dtype=float)
    if load.ndim != 2 or share.shape[0] != load.shape[0] or not np.allclose(share.sum(axis=1), 1.0):
        raise ValueError("Producer load/share shapes or responsibility closure are invalid")
    consumer_load = share.T @ load
    if not np.allclose(consumer_load.sum(axis=0), load.sum(axis=0)):
        raise AssertionError("Supply-chain labels changed physical outlet totals")
    return consumer_load


def allocate(baseline_burden: np.ndarray, outlet_response: np.ndarray,
             contributor_outlet_load: np.ndarray, cell_area: np.ndarray,
             analysis_mask: np.ndarray | None = None):
    """Allocate baseline burden; response-zero cells remain explicitly unattributed."""
    baseline = np.asarray(baseline_burden, dtype=float).ravel()
    response = np.asarray(outlet_response, dtype=float)
    area = np.asarray(cell_area, dtype=float).ravel()
    if response.ndim != 2 or response.shape[1] != len(baseline) or area.shape != baseline.shape:
        raise ValueError("Baseline, response and cell area dimensions are incompatible")
    mask = np.ones(len(baseline), dtype=bool) if analysis_mask is None else np.asarray(analysis_mask, dtype=bool)
    denominator = response.sum(axis=0)
    active = denominator > 0
    fraction = np.divide(delivery_shares(contributor_outlet_load) @ response, denominator[None, :],
                         out=np.zeros((len(contributor_outlet_load), len(baseline))), where=active[None, :])
    burden = baseline * area
    contribution = (fraction * burden[None, :])[:, mask].sum(axis=1)
    unattributed = float(burden[mask & ~active].sum())
    if not np.isclose(contribution.sum() + unattributed, burden[mask].sum()):
        raise AssertionError("Allocated and unattributed burden do not close on baseline")
    return contribution, unattributed
