from math import log

from dashboard.returns import return_effects


def test_multiplicative_effects_match_total():
    effects = return_effects(log(1.008), log(1.05), log(0.96))
    error = abs((1 + effects.btc) * (1 + effects.fx) - (1 + effects.total))
    assert error < 1e-12
