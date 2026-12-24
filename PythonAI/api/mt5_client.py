"""Conexao direta com o MetaTrader 5 (Exness) instalado localmente.

Uso:
    from api.mt5_client import MT5Client

    with MT5Client() as mt5:
        info = mt5.account_info()
        rates = mt5.rates("XAUUSDc", mt5.TIMEFRAME_M5, count=100)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

try:
    import MetaTrader5 as mt5  # type: ignore[import-not-found]
except Exception:  # ModuleNotFoundError on machines without the MT5 terminal package
    mt5 = None  # type: ignore[assignment]

TERMINAL_PATH = r"C:\Program Files\MetaTrader 5 EXNESS\terminal64.exe"


def mt5_available() -> bool:
    return mt5 is not None


@dataclass(frozen=True)
class AccountSummary:
    login: int
    server: str
    name: str
    balance: float
    equity: float
    margin_free: float
    leverage: int
    currency: str
    company: str


class MT5Client:
    """Wrapper fino sobre o pacote MetaTrader5 oficial."""

    def __init__(self, path: str = TERMINAL_PATH) -> None:
        self._path = path
        self._connected = False

    def __enter__(self) -> "MT5Client":
        self.connect()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.disconnect()

    def connect(self) -> None:
        if self._connected:
            return
        if mt5 is None:
            raise ConnectionError(
                "Pacote MetaTrader5 nao instalado neste Python (pip install MetaTrader5). "
                "Historico/fechamento force exigem o terminal MT5 + pacote."
            )
        if not mt5.initialize(path=self._path):
            raise ConnectionError(
                f"Falha ao inicializar MT5 em {self._path}: {mt5.last_error()}"
            )
        self._connected = True

    def disconnect(self) -> None:
        if self._connected:
            mt5.shutdown()
            self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def api(self) -> Any:
        """Acesso direto ao modulo MetaTrader5 (symbols_get, positions_get, ...)."""
        if not self._connected:
            self.connect()
        return mt5

    def account_info(self) -> AccountSummary:
        info = self.api.account_info()
        if info is None:
            raise ConnectionError(f"account_info falhou: {mt5.last_error()}")
        return AccountSummary(
            login=info.login,
            server=info.server,
            name=info.name,
            balance=info.balance,
            equity=info.equity,
            margin_free=info.margin_free,
            leverage=info.leverage,
            currency=info.currency,
            company=info.company,
        )

    def symbol_info(self, symbol: str) -> Any:
        api = self.api
        info = api.symbol_info(symbol)
        if info is None:
            raise ValueError(f"Simbolo desconhecido: {symbol} | {mt5.last_error()}")
        if not info.visible:
            api.symbol_select(symbol, True)
            info = api.symbol_info(symbol)
        return info

    def rates(
        self,
        symbol: str,
        timeframe: int,
        *,
        start: int | None = None,
        count: int = 100,
    ) -> Any:
        """Retorna barras OHLCV. start=0 = da barra mais recente para tras."""
        api = self.api
        self.symbol_info(symbol)
        if start is None:
            bars = api.copy_rates_from_pos(symbol, timeframe, 0, count)
        else:
            bars = api.copy_rates_from_pos(symbol, timeframe, start, count)
        if bars is None or len(bars) == 0:
            raise ConnectionError(
                f"copy_rates falhou para {symbol}: {mt5.last_error()}"
            )
        return bars

    def tick(self, symbol: str) -> Any:
        self.symbol_info(symbol)
        tick = self.api.symbol_info_tick(symbol)
        if tick is None:
            raise ConnectionError(f"tick falhou para {symbol}: {mt5.last_error()}")
        return tick

    def positions(self) -> list[Any]:
        return list(self.api.positions_get() or [])

    def symbols(self) -> list[Any]:
        return list(self.api.symbols_get() or [])

    # ------------------------------------------------------------------
    # Dashboard helpers
    # ------------------------------------------------------------------
    def close_all_positions(
        self,
        magics: tuple[int, ...] | list[int],
        symbol: str | None = None,
        comment: str = "Q5 dash close",
    ) -> int:
        """Force-close positions by magic (emergency fallback). Returns count."""
        api = self.api
        closed = 0
        for pos in list(api.positions_get() or []):
            if pos.magic not in magics:
                continue
            if symbol and pos.symbol != symbol:
                continue
            tick = api.symbol_info_tick(pos.symbol)
            if tick is None:
                continue
            is_long = pos.type == api.ORDER_TYPE_BUY
            request = {
                "action": api.TRADE_ACTION_DEAL,
                "position": pos.ticket,
                "symbol": pos.symbol,
                "volume": pos.volume,
                "type": api.ORDER_TYPE_SELL if is_long else api.ORDER_TYPE_BUY,
                "price": tick.bid if is_long else tick.ask,
                "deviation": 30,
                "magic": pos.magic,
                "comment": comment,
                "type_time": api.ORDER_TIME_GTC,
                "type_filling": api.ORDER_FILLING_IOC,
            }
            result = api.order_send(request)
            if result is not None and result.retcode == api.TRADE_RETCODE_DONE:
                closed += 1
        return closed

    def history_out_deals(
        self,
        magics: tuple[int, ...] | list[int],
        days: int = 30,
        symbol: str | None = None,
    ) -> list[dict[str, Any]]:
        """Closing deals (DEAL_ENTRY_OUT) for the given magics as plain dicts."""
        from datetime import datetime, timedelta

        api = self.api
        now = datetime.now()
        deals = api.history_deals_get(now - timedelta(days=days), now) or []
        out: list[dict[str, Any]] = []
        for deal in deals:
            if deal.magic not in magics:
                continue
            if deal.entry != api.DEAL_ENTRY_OUT:
                continue
            if symbol and deal.symbol != symbol:
                continue
            out.append(
                {
                    "time": int(deal.time),
                    "ticket": int(deal.ticket),
                    "symbol": deal.symbol,
                    "volume": float(deal.volume),
                    "profit": float(deal.profit + deal.swap),
                    "magic": int(deal.magic),
                    "comment": deal.comment or "",
                    "price": float(deal.price),
                }
            )
        out.sort(key=lambda d: d["time"])
        return out
