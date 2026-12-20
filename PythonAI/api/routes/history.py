"""Histórico e performance com persistência Supabase e fallback MT5."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException

from api.config import load_config
from api.mt5_client import MT5Client
from db.history_store import HistoryStoreError, SupabaseHistoryStore, is_configured

router = APIRouter(prefix="/api", tags=["history"])
MAX_HISTORY_ROWS = 50000


def _magics() -> tuple[int, ...]:
    cfg = load_config()
    return tuple(int(m) for m in cfg.get("magics", []))


def _period_since(period: str | None) -> int | None:
    if period is None:
        return None
    if period != "today":
        raise HTTPException(status_code=400, detail=f"período inválido: {period}")
    now = datetime.now(timezone.utc)
    return int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())


def _store() -> SupabaseHistoryStore | None:
    if not is_configured():
        return None
    try:
        return SupabaseHistoryStore()
    except HistoryStoreError as exc:
        print(f"[history] Supabase indisponível: {exc}")
        return None


def _fetch_deals(
    days: int, *, limit: int = MAX_HISTORY_ROWS, period: str | None = None
) -> tuple[list[dict[str, Any]], str]:
    since = _period_since(period)
    fetch_days = 1 if since is not None else days
    magics = _magics()
    store = _store()
    deals: list[dict[str, Any]] = []
    source = "mt5"
    try:
        try:
            with MT5Client() as client:
                deals = client.history_out_deals(magics, days=fetch_days)
        except Exception as exc:  # noqa: BLE001 — MT5 may be offline
            if store is None:
                raise HTTPException(
                    status_code=502,
                    detail=f"MetaTrader5 indisponível: {exc}",
                ) from exc
            try:
                deals = [
                    deal
                    for deal in store.read_deals(fetch_days, limit=limit, since=since)
                    if int(deal.get("magic", 0)) in magics
                ]
                source = "supabase"
            except HistoryStoreError as store_exc:
                raise HTTPException(
                    status_code=502,
                    detail=f"MetaTrader5 indisponível: {exc}; Supabase: {store_exc}",
                ) from exc
        else:
            if since is not None:
                deals = [deal for deal in deals if int(deal.get("time", 0)) >= since]
            if store is not None:
                try:
                    store.upsert_deals(deals)
                except HistoryStoreError as store_exc:
                    print(f"[history] Supabase upsert ignorado: {store_exc}")
    finally:
        if store is not None:
            store.close()
    return deals, source


@router.get("/history")
def get_history(
    days: int = 30, limit: int = 500, period: str | None = None
) -> dict[str, Any]:
    deals, source = _fetch_deals(
        days, limit=max(limit, MAX_HISTORY_ROWS), period=period
    )
    deals.reverse()  # newest first for the table
    return {
        "days": days,
        "period": period,
        "total": len(deals),
        "deals": deals[:limit],
        "source": source,
    }


@router.get("/performance")
def get_performance(days: int = 90, period: str | None = None) -> dict[str, Any]:
    deals, source = _fetch_deals(days, period=period)
    if not deals:
        return {
            "days": days,
            "period": period,
            "count": 0,
            "wins": 0,
            "winRate": 0.0,
            "pnl": 0.0,
            "profitFactor": 0.0,
            "maxDrawdown": 0.0,
            "daily": [],
            "equity": [],
            "source": source,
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
        "period": period,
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
        "source": source,
    }
