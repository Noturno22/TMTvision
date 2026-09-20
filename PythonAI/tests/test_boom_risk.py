import pytest

from strategies.boom.risk import adaptive_legs, leg_risk_cash, margin_ok


def test_leg_risk_cash_usd():
    # XAUUSD: tick_size 0.01, tick_value 1.00 (USD por 1.0 lote por tick).
    # O valor por unidade de preco por lote e (tick_value/tick_size) = $100.
    # A 0.01 lote, um SL de 7.0 unidades de preco = 7*100*0.01 = $7.
    risk = leg_risk_cash(sl=7.0, tick_value=1.0, tick_size=0.01, min_lot=0.01)
    assert risk == pytest.approx(7.0)


def test_leg_risk_cash_zero_tick_guard():
    assert leg_risk_cash(7.0, 0.0, 0.01, 0.01) == 0.0


def test_adaptive_legs_skip_when_one_leg_over_box():
    # leg de $7 > box de $3 (3% de $100) -> PULA (N = 0) sem fallback.
    n, total = adaptive_legs(
        leg_risk=7.0, per_leg_box=3.0, setup_budget=1.5, max_legs=3
    )
    assert n == 0
    assert total == 0.0


def test_adaptive_legs_fallback_one_leg_over_box():
    # $100, StopEquity 20% -> fallback_cap = 10% do saldo = $10.
    # leg de $7 > box $3 mas < cap $10 -> FALLBACK: 1 perna a min-lot.
    n, total = adaptive_legs(
        leg_risk=7.0, per_leg_box=3.0, setup_budget=1.5, fallback_cap=10.0, max_legs=3
    )
    assert n == 1
    assert total == pytest.approx(7.0)


def test_adaptive_legs_hard_block_when_leg_hits_stop_cap():
    # leg de $11 >= cap $10 (metade do StopEquity 20% em $100) -> HARD block.
    n, total = adaptive_legs(
        leg_risk=11.0, per_leg_box=3.0, setup_budget=1.5, fallback_cap=10.0, max_legs=3
    )
    assert n == 0
    assert total == 0.0


def test_adaptive_legs_single_leg_under_budget():
    n, total = adaptive_legs(
        leg_risk=1.2, per_leg_box=3.0, setup_budget=1.5, max_legs=3
    )
    assert n == 1
    assert total == pytest.approx(1.2)


def test_adaptive_legs_two_legs():
    n, total = adaptive_legs(
        leg_risk=0.6, per_leg_box=3.0, setup_budget=1.5, max_legs=3
    )
    assert n == 2
    assert total == pytest.approx(1.2)


def test_adaptive_legs_three_legs():
    n, total = adaptive_legs(
        leg_risk=0.4, per_leg_box=3.0, setup_budget=1.5, max_legs=3
    )
    assert n == 3
    assert total == pytest.approx(1.2)


def test_adaptive_legs_never_exceeds_max_legs():
    n, _ = adaptive_legs(
        leg_risk=0.1, per_leg_box=100.0, setup_budget=100.0, max_legs=3
    )
    assert n == 3


def test_margin_ok_true_and_false():
    assert margin_ok(free_margin=300.0, margin_needed=100.0, buffer=3.0)
    assert not margin_ok(free_margin=250.0, margin_needed=100.0, buffer=3.0)
    assert not margin_ok(free_margin=1000.0, margin_needed=0.0, buffer=3.0)