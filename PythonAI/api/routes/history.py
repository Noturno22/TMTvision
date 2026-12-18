"""History + performance (closed deals via the MetaTrader5 Python API)."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, HTTPException

from api.config import load_config
from api.mt5_client import MT5Client

router = APIRouter(prefix="/api", tags=["history"])


def _magics() -> tuple[int, ...]:
    cfg = load_config()
    return tuple(int(m) for m in cfg.get("magics", []))


def _fetch_deals(days: int) -> list[dict[str, Any]]:
    try:
        with MT5Client() as client:
            return client.history_out_deals(_magics(), days=days)
    except Exception as exc:  # noqa: BLE001 — MT5 may be offline
        raise HTTPException(
            status_code=502,
            detail=f"MetaTrader5 indisponível: {exc}",
        ) from exc


@router.get("/history")
def get_history(days: int = 30, limit: int = 500) -> dict[str, Any]:
    deals = _fetch_deals(days)
    deals.reverse()  # newest first for the table
    return {"days": days, "total": len(deals), "deals": deals[:limit]}


@router.get("/performance")
def get_performance(days: int = 90) -> dict[str, Any]:
    deals = _fetch_deals(days)
    if not deals:
        return {
            "days": days,
            "count": 0,
            "wins": 0,
            "winRate": 0.0,
            "pnl": 0.0,
            "profitFactor": 0.0,
            "maxDrawdown": 0.0,
            "daily": [],
            "equity": [],
        }

    gross_win = 0.0
    gross_loss = 0.0
    wins = 0
    pnl = 0.0
    daily: dict[int, float] = {}
    equity_points: list[dict[str, Any]] = []
    curve = 0.0
    peak = 0.0
    max_dd = 0.0

    for deal in deals:
        profit = float(deal["profit"])
        pnl += profit
        curve += profit
        peak = max(peak, curve)
        max_dd = max(max_dd, peak - curve)
        if profit > 0:
            wins += 1
            gross_win += profit
        elif profit < 0:
            gross_loss += abs(profit)

        day = int(deal["time"] // 86400) * 86400
        daily[day] = daily.get(day, 0.0) + profit
        equity_points.append({"t": int(deal["time"]), "equity": round(curve, 2)})

    count = len(deals)
    profit_factor = (gross_win / gross_loss) if gross_loss > 0 else (
        round(gross_win, 2) if gross_win > 0 else 0.0
    )

    return {
        "days": days,
        "count": count,
        "wins": wins,
        "winRate": round(100.0 * wins / count, 1) if count else 0.0,
        "pnl": round(pnl, 2),
        "profitFactor": round(profit_factor, 2) if isinstance(profit_factor, float) else profit_factor,
        "maxDrawdown": round(max_dd, 2),
        "daily": [
            {"day": day, "pnl": round(value, 2)}
            for day, value in sorted(daily.items())
        ],
        "equity": equity_points,
        "generatedAt": time.time(),
    }
