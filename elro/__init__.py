"""Source-to-sea nutrient attribution: five coupled operators.

economy (x = Ly) -> land (D = e*x) -> river (M = PD) -> ocean (R = f(M))
-> attribution (dR_g = R(M) - R(M^(-g))).
"""
from . import attribution, economy, land, ocean, river

__all__ = ["economy", "land", "river", "ocean", "attribution"]
__version__ = "0.1.0"
