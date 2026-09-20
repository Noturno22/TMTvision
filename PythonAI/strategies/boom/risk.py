"""Pure risk-math mirror for the MQL5 RiskEngine (BOOM).

These functions mirror RiskEngine.mqh so the money-box logic can be unit
tested walk-forward. The authoritative enforcement runs in MQL5 at tick.
"""


def leg_risk_cash(sl, tick_value, tick_size, min_lot):
    """Dolares arriscados por UMA perna no lote minimo.

    IMPORTANTE: tick_value e cotado POR LOTE (1.0) pelo MT5. O valor por
    unidade de preco por lote e (tick_value / tick_size). NAO se multiplica por
    contract_size (causava inflacao de ~100x em XAUUSD).
    """
    if tick_value <= 0.0 or tick_size <= 0.0 or min_lot <= 0.0:
        return 0.0
    per_unit_per_lot = tick_value / tick_size
    return sl * per_unit_per_lot * min_lot


def adaptive_legs(leg_risk, per_leg_box, setup_budget, max_legs=3):
    """Quantas pernas abrir (e risco total) dado o orcamento da conta.

    Returns (n_legs, total_risk):
      - (0, 0.0)    -> PULA o setup (nem 1 perna cabe no box por perna).
      - (1, leg)    -> so LONG (ate o box por perna).
      - (n, n*leg)  -> n = min(max(1, floor(orcamento/legRisk)), max_legs).
    """
    if leg_risk <= 0.0:
        return 0, 0.0
    if leg_risk > per_leg_box:
        return 0, 0.0
    n = max(1, int(setup_budget // leg_risk))
    n = min(n, max_legs)
    return n, n * leg_risk


def margin_ok(free_margin, margin_needed, buffer):
    """True se houver free margin suficiente (free >= needed * buffer)."""
    if margin_needed <= 0.0 or free_margin <= 0.0:
        return False
    return free_margin >= margin_needed * buffer