import numpy as np
from elro import attribution, economy, land, river


def test_leontief_and_output():
    Z = np.array([[1.0, 2.0], [3.0, 1.0]]); x = np.array([10.0, 10.0])
    L = economy.leontief_inverse(Z, x)
    y = np.array([4.0, 5.0])
    assert np.allclose((np.eye(2) - Z / x) @ economy.sectoral_output(L, y), y)


def test_responsibility_closes():
    L = np.array([[1.2, 0.1], [0.2, 1.1]]); Y = np.array([[3.0, 1.0], [2.0, 4.0]])
    s = economy.responsibility_shares(L, Y)
    assert np.allclose(s.sum(1), 1)
    rel = np.array([5.0, 7.0])
    assert np.allclose(economy.assign_release(rel, s).sum(1), rel)


def test_land_allocation_conserves():
    D = land.nutrient_emissions(np.array([0.5, 0.2]), np.array([10.0, 20.0]))
    w = np.array([[0.3, 1.0], [0.7, 0.0]])
    assert np.allclose(land.allocate_to_land_units(D, w).sum(0), D)


def test_river_mass_balance_and_cycle():
    nodes = ["a", "b", "o"]; edges = [("a", "b", 1.0), ("b", "o", 1.0)]
    P = river.propagation_matrix(nodes, edges, {"a": 1, "b": 0.5, "o": 1})
    assert np.isclose(P[2, 0], 0.5)
    try:
        river.propagation_matrix(["a", "b"], [("a", "b", 1.0), ("b", "a", 1.0)], [1, 1])
        raise SystemExit("cycle not detected")
    except ValueError:
        pass


def test_attribution_linear_model_sums_to_total():
    P = np.array([[0.5, 0.2, 0.1], [0.1, 0.4, 0.6]]); D = np.array([1.0, 2.0, 3.0])
    K = np.array([[1.0, 0.5], [0.2, 1.0]])
    f = lambda M: M @ K          # linear -> contributions are additive
    dR = attribution.attribute_by_group(f, P, D, ["g1", "g1", "g2"])
    assert np.allclose(sum(dR.values()), f(P @ D))
