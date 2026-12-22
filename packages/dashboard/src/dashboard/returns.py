from dataclasses import dataclass
from math import exp


@dataclass(frozen=True)
class ReturnEffects:
    total: float
    btc: float
    fx: float


def return_effects(log_total: float, log_btc: float, log_fx: float) -> ReturnEffects:
    return ReturnEffects(exp(log_total) - 1, exp(log_btc) - 1, exp(log_fx) - 1)
