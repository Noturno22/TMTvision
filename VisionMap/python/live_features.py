"""Features ao vivo no servidor — Opção A (data-contracts.md §4).

O `/ai/score` monta as 25 features com o MESMO `FeatureBuilder` do walker:
histórico M15/H1 + `ZoneMapSource` (zonemap desenhado). O EA manda só o
snapshot (símbolo, bar_time, price, atr14); o servidor calcula tudo.

Contrato de disponibilidade do `score_rows`:
- `None` → serviço indisponível (sem dados/MT5/mapa) → rota cai no
  caminho legado degradado (features do request)
- `[]`  → mapa carregado mas sem zonas acionáveis nesta barra
  (fora de `time_range` / `validation.passed` / filtro de distância)
- `[...]` → uma entrada por zona×barra, features na ordem de
  `FEATURE_COLUMNS` (paridade com `zone_walker.iter_rows`)

Frame de dados ancorado em `bar_time` (F2 §6, D1–D6 do
`HANDOFF-F2-CORRECAO-FRAME-20261223.md`): `âncora = data(bar_time) −
FRAME_SPAN_DAYS`, `fim = data(bar_time) + 1 dia` (eod, corte exclusivo).
Mesmo `bar_time` ⇒ mesmos parâmetros de janela ⇒ mesmo frame ⇒ mesmas
features (pureza no tester; ao vivo a causalidade do builder — features
≤ i — garante o corte em `bar_time`). A cauda (`bar_time=None`, só
`prewarm`) fica isolada em `anchors=None` e nunca serve uma query
ancorada.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Protocol

import pandas as pd

from VisionMap.python.feature_builder import (
    FEATURE_COLUMNS,
    FeatureBuilder,
    map_context,
)
from VisionMap.python.backtest_compare import (
    DEFAULT_EXIT_MODE,
    DEFAULT_EXIT_VARIANT,
    DEFAULT_MIN_RISK_USD,
)
from VisionMap.python.heur_gates import (
    DEFAULT_HEUR_GATES,
    build_gate_contexts,
)
from VisionMap.python.labels import N_LABEL_BARS
from VisionMap.python.zone_sources import ZoneMapSource
from VisionMap.python.zone_walker import MAX_DIST_ATR

M15_MIN_BARS = 30
DEFAULT_M15_COUNT = 1500
DEFAULT_H1_COUNT = 600
# M5 para o gate ltf (D29/D36): 3 barras de 5min por M15
DEFAULT_M5_COUNT = DEFAULT_M15_COUNT * 3
# TTL dos frames cacheados (ver LiveFeatureService._fetch_frames): no
# Strategy Tester cada copy_rates contends com a simulacao (~300ms/barra);
# com cache o fetch acontece 1x/TTL para barras historicas.
FRAMES_TTL_SEC = 300.0
# Janela do frame ancorado em bar_time (F2 §6 / D1): âncora = data(bar_time)
# − FRAME_SPAN_DAYS; fim = data(bar_time) + 1 dia (eod, corte exclusivo).
# Mesma constante p/ M15/H1/M5 — o mapeamento ltf (D29) exige âncora/fim
# alinhados entre M15 e M5. ≈1630 M15 / ≈400 H1 (warmup H1 = SMA 210 ✓) /
# ≈4900 M5 por janela.
FRAME_SPAN_DAYS = 24


class BarsProvider(Protocol):
    def m15(self, symbol: str, count: int) -> pd.DataFrame: ...
    def h1(self, symbol: str, count: int) -> pd.DataFrame: ...
    def m5(self, symbol: str, count: int) -> pd.DataFrame: ...
    def m15_range(self, symbol: str, date_from, date_to) -> pd.DataFrame: ...
    def h1_range(self, symbol: str, date_from, date_to) -> pd.DataFrame: ...
    def m5_range(self, symbol: str, date_from, date_to) -> pd.DataFrame: ...


def _naive(ts) -> pd.Timestamp:
    t = pd.Timestamp(ts)
    return t.tz_localize(None) if t.tzinfo is not None else t


def _base_symbol(raw: str | None) -> str:
    from VisionMap.python.scoreboard import canonical_symbol

    s = str(canonical_symbol(raw or "")).upper()
    if len(s) > 3 and s[-1] in ("M", "C"):
        s = s[:-1]
    return s


def _frame_anchors(bar_time) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """`(âncora, fim)` da janela ancorada; `None` => cauda (prewarm).

    Função pura de `date(bar_time)`: mesmo `bar_time` ⇒ mesma janela (D1).
    """
    if bar_time is None:
        return None
    day = _naive(bar_time).normalize()
    anchor = day - pd.Timedelta(days=FRAME_SPAN_DAYS)
    end = day + pd.Timedelta(days=1)          # eod, corte exclusivo
    return anchor, end


def _frame_log(symbol: str, prov: dict, anchors, m15, bar_time, *,
               hit: int) -> None:
    """Proveniência do frame por request (D6/F2 §6.3) — estilo `[tag]` da API."""
    p = prov or {}
    provider = f"m15:{p.get('m15', '?')}/h1:{p.get('h1', '?')}"
    anchor = "tail" if anchors is None else str(anchors[0])
    first = str(m15.index[0]) if m15 is not None and len(m15) else "-"
    last = str(m15.index[-1]) if m15 is not None and len(m15) else "-"
    print(f"[frame] symbol={symbol} provider={provider} anchor={anchor} "
          f"first={first} last={last} bar_time={bar_time} hit={hit}")


def drop_forming_bar(df: pd.DataFrame, *, minutes: int = 15,
                     now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Remove a barra em formação (ainda não fechada)."""
    if df.empty:
        return df
    now = now or pd.Timestamp.now()
    last = _naive(df.index[-1])
    if last + pd.Timedelta(minutes=minutes) > _naive(now):
        return df.iloc[:-1]
    return df


def resolve_closed_index(times: pd.DatetimeIndex, bar_time) -> int | None:
    """Índice da última barra FECHADA com open < bar_time.

    Semântica de `bar_time`: open da barra em formação (`iTime(...,0)` no EA,
    ou o corte temporal). A barra alvo é sempre a última FECHADA estritamente
    antes de `bar_time` — nunca a própria barra de `bar_time`. Isso evita
    lookahead no tester (onde a "formando" já existe fechada no histórico
    real) e é idêntico ao vivo (onde a formando já foi removida do frame).
    """
    if bar_time is None or len(times) == 0:
        return None
    ts = _naive(bar_time)
    idx = int(times.searchsorted(ts, side="left")) - 1
    if idx < 0:
        return None
    return idx


class StaticBarsProvider:
    """Provider em memória (testes / CSV já carregado)."""

    def __init__(self, m15: pd.DataFrame, h1: pd.DataFrame | None = None,
                 *, drop_forming: bool = False,
                 m5: pd.DataFrame | None = None):
        self._m15 = m15
        self._h1 = h1
        self._m5 = m5
        self._drop = drop_forming
        self.m5_calls = 0                # observabilidade p/ teste de cache

    def m15(self, symbol: str, count: int) -> pd.DataFrame:
        df = self._m15
        if self._drop:
            df = drop_forming_bar(df)
        return df.tail(count).copy()

    def h1(self, symbol: str, count: int) -> pd.DataFrame:
        if self._h1 is None:
            return pd.DataFrame(
                columns=["open", "high", "low", "close", "volume"],
                index=pd.DatetimeIndex([]),
            )
        return self._h1.tail(count).copy()

    def m5(self, symbol: str, count: int) -> pd.DataFrame:
        self.m5_calls += 1
        if self._m5 is None:
            return pd.DataFrame(
                columns=["open", "high", "low", "close", "volume"],
                index=pd.DatetimeIndex([]),
            )
        return self._m5.tail(count).copy()

    #-- range ancorado (F2 §6 / D2): slice [from, to) -------------------------
    @staticmethod
    def _empty() -> pd.DataFrame:
        return pd.DataFrame(
            columns=["open", "high", "low", "close", "volume"],
            index=pd.DatetimeIndex([]),
        )

    def _slice_range(self, df: pd.DataFrame | None, date_from, date_to,
                     *, drop: bool = False) -> pd.DataFrame:
        if df is None or len(df) == 0:
            return self._empty()
        if drop and self._drop:
            df = drop_forming_bar(df)
        lo, hi = _naive(date_from), _naive(date_to)
        return df[(df.index >= lo) & (df.index < hi)].copy()

    def m15_range(self, symbol: str, date_from, date_to) -> pd.DataFrame:
        return self._slice_range(self._m15, date_from, date_to, drop=True)

    def h1_range(self, symbol: str, date_from, date_to) -> pd.DataFrame:
        return self._slice_range(self._h1, date_from, date_to)

    def m5_range(self, symbol: str, date_from, date_to) -> pd.DataFrame:
        self.m5_calls += 1                 # gate conta m5 por ali (D2/D5)
        return self._slice_range(self._m5, date_from, date_to)


class Mt5BarsProvider:
    """Barras do MT5 terminal local; fallback opcional para CSVs do dataset."""

    def __init__(self, terminal_path: str | None = None,
                 csv_m15: str | Path | None = None,
                 csv_h1: str | Path | None = None,
                 csv_m5: str | Path | None = None,
                 csv_symbol: str | None = None):
        self._terminal_path = terminal_path
        self._csv_m15 = Path(csv_m15) if csv_m15 else None
        self._csv_h1 = Path(csv_h1) if csv_h1 else None
        self._csv_m5 = Path(csv_m5) if csv_m5 else None
        if csv_symbol is None and self._csv_m15 is not None:
            csv_symbol = self._csv_m15.name.split("_")[0]
        self._csv_symbol = _base_symbol(csv_symbol) if csv_symbol else ""
        self._mt5 = None
        # quem serviu cada TF na última chamada (D6/F2 §6.3): "live"|"csv"|
        # "none" — o _fetch_frames loga por request via print("[frame] …")
        self.provenance: dict[str, str] = {}

    def _api(self):
        if self._mt5 is not None:
            return self._mt5
        import MetaTrader5 as mt5

        ok = mt5.initialize() if not self._terminal_path else \
            mt5.initialize(path=self._terminal_path)
        if not ok and self._terminal_path is None:
            try:
                from api.mt5_client import TERMINAL_PATH

                ok = mt5.initialize(path=TERMINAL_PATH)
            except Exception:
                ok = False
        if not ok:
            raise ConnectionError(f"MT5 init falhou: {mt5.last_error()}")
        self._mt5 = mt5
        return mt5

    def _fetch(self, symbol: str, timeframe: int, count: int) -> pd.DataFrame:
        from datetime import datetime as _dt

        mt5 = self._api()
        mt5.symbol_info(symbol)
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, count)
        if rates is None or len(rates) == 0:
            raise ConnectionError(f"copy_rates falhou: {mt5.last_error()}")
        idx = pd.DatetimeIndex(
            [_dt.fromtimestamp(int(t)) for t in rates["time"]]
        )
        df = pd.DataFrame(
            {
                "open": rates["open"].astype(float),
                "high": rates["high"].astype(float),
                "low": rates["low"].astype(float),
                "close": rates["close"].astype(float),
                "volume": rates["tick_volume"].astype(float),
            },
            index=idx,
        )
        df = df[~df.index.duplicated(keep="last")].sort_index()
        # copy_rates inclui a barra em formação (última) — walker só usa fechadas
        minutes = {mt5.TIMEFRAME_M15: 15, mt5.TIMEFRAME_H1: 60,
                   mt5.TIMEFRAME_M5: 5}.get(timeframe, 15)
        return drop_forming_bar(df, minutes=minutes)

    def _csv(self, path: Path | None, count: int,
             symbol: str | None = None) -> pd.DataFrame | None:
        if path is None or not path.is_file():
            return None
        if symbol is not None and self._csv_symbol \
                and _base_symbol(symbol) != self._csv_symbol:
            return None
        from VisionMap.python.market_data import load_mt5_csv

        return load_mt5_csv(path).tail(count).copy()

    def _fetch_range(self, symbol: str, timeframe: int, date_from,
                     date_to) -> pd.DataFrame:
        """`copy_rates_range` SEM drop de barra formante (path ancorado, D1/D2).

        O corte de pureza é só `index < date_to` (fim da janela); o restante
        do frame é truncado em `bar_time` pela causalidade do builder (não
        pelo relógio de parede — D8.4 rejeitado).
        """
        from datetime import datetime as _dt

        mt5 = self._api()
        mt5.symbol_info(symbol)
        rates = mt5.copy_rates_range(
            symbol, timeframe,
            _naive(date_from).to_pydatetime(),
            _naive(date_to).to_pydatetime(),
        )
        if rates is None or len(rates) == 0:
            raise ConnectionError(f"copy_rates_range falhou: {mt5.last_error()}")
        idx = pd.DatetimeIndex(
            [_dt.fromtimestamp(int(t)) for t in rates["time"]]
        )
        df = pd.DataFrame(
            {
                "open": rates["open"].astype(float),
                "high": rates["high"].astype(float),
                "low": rates["low"].astype(float),
                "close": rates["close"].astype(float),
                "volume": rates["tick_volume"].astype(float),
            },
            index=idx,
        )
        df = df[~df.index.duplicated(keep="last")].sort_index()
        # corte exclusivo do fim da janela (barra 00:00 do dia seguinte, D1)
        return df[df.index < _naive(date_to)]

    def _csv_range(self, path: Path | None, date_from,
                   date_to) -> pd.DataFrame | None:
        """CSV no MESMO corte do live `[from, to)` — paridade exige igualdade."""
        if path is None or not path.is_file():
            return None
        from VisionMap.python.market_data import load_mt5_csv

        df = load_mt5_csv(path)
        lo, hi = _naive(date_from), _naive(date_to)
        return df[(df.index >= lo) & (df.index < hi)].copy()

    def m15(self, symbol: str, count: int) -> pd.DataFrame:
        try:
            df = self._fetch(symbol, self._api().TIMEFRAME_M15, count)
            self.provenance["m15"] = "live"
            return df
        except Exception:
            df = self._csv(self._csv_m15, count, symbol)
            if df is not None and len(df) >= M15_MIN_BARS:
                self.provenance["m15"] = "csv"
                return df
            raise

    def h1(self, symbol: str, count: int) -> pd.DataFrame:
        try:
            df = self._fetch(symbol, self._api().TIMEFRAME_H1, count)
            self.provenance["h1"] = "live"
            return df
        except Exception:
            df = self._csv(self._csv_h1, count, symbol)
            if df is not None and len(df) >= M15_MIN_BARS:
                self.provenance["h1"] = "csv"
                return df
            self.provenance["h1"] = "none"
            return pd.DataFrame(
                columns=["open", "high", "low", "close", "volume"],
                index=pd.DatetimeIndex([]),
            )

    def m5(self, symbol: str, count: int) -> pd.DataFrame:
        """M5 do gate ltf (D29/D36); CSV fallback; vazio = gate fechado."""
        try:
            df = self._fetch(symbol, self._api().TIMEFRAME_M5, count)
            self.provenance["m5"] = "live"
            return df
        except Exception:
            df = self._csv(self._csv_m5, count, symbol)
            if df is not None and len(df) > 0:
                self.provenance["m5"] = "csv"
                return df
            self.provenance["m5"] = "none"
            return pd.DataFrame(
                columns=["open", "high", "low", "close", "volume"],
                index=pd.DatetimeIndex([]),
            )

    #-- range ancorado (F2 §6 / D2): live => copy_ranges_range; senão CSV
    #   no mesmo corte [from, to) — paridade exigida pelo teste T4 ---------
    def m15_range(self, symbol: str, date_from, date_to) -> pd.DataFrame:
        try:
            df = self._fetch_range(
                symbol, self._api().TIMEFRAME_M15, date_from, date_to)
            self.provenance["m15"] = "live"
            return df
        except Exception:
            df = self._csv_range(self._csv_m15, date_from, date_to)
            if df is not None and len(df) >= M15_MIN_BARS:
                self.provenance["m15"] = "csv"
                return df
            raise

    def h1_range(self, symbol: str, date_from, date_to) -> pd.DataFrame:
        try:
            df = self._fetch_range(
                symbol, self._api().TIMEFRAME_H1, date_from, date_to)
            self.provenance["h1"] = "live"
            return df
        except Exception:
            df = self._csv_range(self._csv_h1, date_from, date_to)
            if df is not None and len(df) >= M15_MIN_BARS:
                self.provenance["h1"] = "csv"
                return df
            self.provenance["h1"] = "none"
            return pd.DataFrame(
                columns=["open", "high", "low", "close", "volume"],
                index=pd.DatetimeIndex([]),
            )

    def m5_range(self, symbol: str, date_from, date_to) -> pd.DataFrame:
        """M5 do gate ltf na MESMA janela do M15 (D5); vazio = gate fechado."""
        try:
            df = self._fetch_range(
                symbol, self._api().TIMEFRAME_M5, date_from, date_to)
            self.provenance["m5"] = "live"
            return df
        except Exception:
            df = self._csv_range(self._csv_m5, date_from, date_to)
            if df is not None and len(df) > 0:
                self.provenance["m5"] = "csv"
                return df
            self.provenance["m5"] = "none"
            return pd.DataFrame(
                columns=["open", "high", "low", "close", "volume"],
                index=pd.DatetimeIndex([]),
            )


class LiveFeatureService:
    """Calcula as 25 features ao vivo com paridade ao walker."""

    def __init__(
        self,
        zonemap_path: str | Path,
        provider: BarsProvider | None = None,
        *,
        m15_count: int = DEFAULT_M15_COUNT,
        h1_count: int = DEFAULT_H1_COUNT,
        max_dist_atr: float = MAX_DIST_ATR,
        n_label: int = N_LABEL_BARS,
        dataset_dir: str | Path | None = None,
        symbol: str | None = None,
    ):
        self.zonemap_symbol = _base_symbol(symbol) if symbol else ""
        self.zonemap_path = Path(zonemap_path)
        self.m15_count = int(m15_count)
        self.h1_count = int(h1_count)
        self.max_dist_atr = float(max_dist_atr)
        self.n_label = int(n_label)
        # zones/zonemap_ref.json -> parents[3] = raiz do repo
        dataset_dir = Path(dataset_dir) if dataset_dir else (
            self.zonemap_path.parents[3] / "dataset"
            if len(self.zonemap_path.parents) > 3 else None
        )
        self._provider = provider or Mt5BarsProvider(
            csv_m15=(dataset_dir / "XAUUSD_M15.csv") if dataset_dir else None,
            csv_h1=(dataset_dir / "XAUUSD_H1.csv") if dataset_dir else None,
            csv_m5=(dataset_dir / "XAUUSD_M5.csv") if dataset_dir else None,
        )
        self._cache_key: tuple | None = None
        self._m15: pd.DataFrame | None = None
        self._h1: pd.DataFrame | None = None
        self._source: ZoneMapSource | None = None
        self._builder: FeatureBuilder | None = None
        self._label_cache: dict = {}
        # frames M15/H1 por símbolo:
        # (monotonic_ts, anchors, m15, h1, prov) — anchors = None (cauda) ou
        # (âncora, fim) da janela ancorada; ver _fetch_frames (D3/D6)
        self._frames: dict[str, tuple] = {}
        # time_range do zonemap em cache (mtime) p/ _out_of_map_range
        self._map_range_cache: tuple | None = None
        # contextos dos gates da R1 (D36): 1x por barra nova (incremental)
        self._gate_ctxs: dict | None = None
        self._gate_key: tuple | None = None

    #-- cache por barra nova --------------------------------------------------
    def _zonemap_mtime(self) -> float:
        try:
            return self.zonemap_path.stat().st_mtime_ns
        except OSError:
            return -1

    def _out_of_map_range(self, bar_time) -> bool:
        """True se `bar_time` está fora do `time_range` do zonemap (F2 §6).

        Lido direto do JSON (cache por mtime) — usado só quando o refresh
        falha por frame insuficiente, para preservar o contrato
        `fora de time_range => []` do `score_rows` com a janela ancorada
        (bar_time além do dado disponível ⇒ fetch vazio ⇒ refresh False).
        """
        try:
            st = self.zonemap_path.stat()
            cached = self._map_range_cache
            if cached is None or cached[0] != st.st_mtime_ns:
                zm = json.loads(self.zonemap_path.read_text(encoding="utf-8"))
                tr = zm.get("time_range") or {}
                t0 = _naive(pd.Timestamp(tr["start"])) if tr.get("start") \
                    else None
                t1 = _naive(pd.Timestamp(tr["end"])) if tr.get("end") else None
                self._map_range_cache = (st.st_mtime_ns, t0, t1)
            _, t0, t1 = self._map_range_cache
        except Exception:
            return False
        ts = _naive(bar_time)
        return (t0 is not None and ts < t0) or (t1 is not None and ts > t1)

    #-- cache de frames (fetch barato só quando importa) ---------------------
    def _fetch_frames(self, symbol: str, bar_time, *,
                      allow_cache: bool) -> tuple[pd.DataFrame,
                                                  pd.DataFrame | None]:
        """M15/H1 do provider com cache por TTL + janela ancorada em `bar_time`.

        A janela é função pura de `date(bar_time)` (D1: âncora = data −
        FRAME_SPAN_DAYS, fim = data + 1 dia) — mesmo `bar_time` ⇒ mesmo frame
        ⇒ mesmas features. No Strategy Tester isso derruba a cauda viva do
        `copy_rates_from_pos` (a causa raiz do F2): o início do frame não
        desliza com o relógio de parede, então o builder é determinístico.

        Regra de hit (D3) — serve do cache só quando TODOS valem:
        1. `allow_cache` e TTL `now − cached < FRAMES_TTL_SEC` (reduz a
           contenção de copy_rates; expiração refaz fetch de conteúdo
           idêntico);
        2. `cached_anchors == anchors` atuais (mesmos parâmetros de fetch;
           cauda `anchors=None` NUNCA serve query ancorada — fix do r1);
        3. sanity `len(cached) > 0 and cached.index[0] >= âncora`;
        4. cobertura `bar_time <= cached.index[-1]`.
        `bar_time is None` (prewarm) só é servido por cauda também None.
        Frames são copiados no hit (semântica de "frame exclusivo" do
        provider — o FeatureBuilder pode mutar). Cada request loga
        proveniência via `print("[frame] …")` (D6).
        """
        now = time.monotonic()
        anchors = _frame_anchors(bar_time)
        hit = self._frames.get(symbol)
        if allow_cache and hit is not None and now - hit[0] < FRAMES_TTL_SEC:
            c_anchors, cached_m15, cached_h1, prov = hit[1], hit[2], hit[3], hit[4]
            covered = len(cached_m15) > 0 and (
                (bar_time is None and c_anchors is None)
                or (bar_time is not None and anchors is not None
                    and c_anchors == anchors
                    and cached_m15.index[0] >= anchors[0]
                    and _naive(bar_time) <= _naive(cached_m15.index[-1]))
            )
            if covered:
                _frame_log(symbol, prov, c_anchors, cached_m15, bar_time,
                           hit=1)
                return (
                    cached_m15.copy(),
                    cached_h1.copy() if cached_h1 is not None else None,
                )
        if anchors is None:                     # cauda (prewarm) — count
            m15 = self._provider.m15(symbol, self.m15_count)
            h1 = self._provider.h1(symbol, self.h1_count)
        else:                                   # janela ancorada — range
            m15 = self._provider.m15_range(symbol, anchors[0], anchors[1])
            h1 = self._provider.h1_range(symbol, anchors[0], anchors[1])
        prov = dict(getattr(self._provider, "provenance", None) or {})
        self._frames[symbol] = (now, anchors, m15, h1, prov)
        _frame_log(symbol, prov, anchors, m15, bar_time, hit=0)
        return m15, h1

    def _refresh(self, symbol: str, bar_time=None, *,
                 allow_cache: bool = True) -> bool:
        if not self.zonemap_path.is_file():
            return False
        m15, h1 = self._fetch_frames(symbol, bar_time, allow_cache=allow_cache)
        if m15 is None or len(m15) < M15_MIN_BARS:
            return False
        h1 = h1 if h1 is not None and len(h1) else None
        # âncora na key (D4): sexta e sábado podem ter o MESMO
        # m15.index[-1] (23:45 sex, sem barras novas) mas âncoras 1 dia
        # diferentes ⇒ primeiro elemento do frame diferente ⇒ features dos
        # pores iniciais diferentes. Sem a âncora, o builder da sexta seria
        # servido ao sábado.
        key = (
            _frame_anchors(bar_time),
            str(m15.index[-1]),
            str(h1.index[-1]) if h1 is not None and len(h1) else "",
            self._zonemap_mtime(),
        )
        if key == self._cache_key and self._builder is not None:
            return True
        source = ZoneMapSource(self.zonemap_path, m15.index)
        builder = FeatureBuilder(m15, h1, n_label=self.n_label)
        self._m15, self._h1 = m15, h1
        self._source, self._builder = source, builder
        self._label_cache = {}
        self._cache_key = key
        self._gate_ctxs = None          # builder novo -> contextos invalidos
        self._gate_key = None
        return True

    def prewarm(self, symbol: str = "XAUUSDm") -> bool:
        try:
            return self._refresh(symbol, allow_cache=False)
        except Exception:
            return False

    def _symbol_allowed(self, symbol: str) -> bool:
        return not self.zonemap_symbol or _base_symbol(symbol) == self.zonemap_symbol

    #-- score ------------------------------------------------------------------
    def score_rows(
        self,
        *,
        symbol: str,
        bar_time,
        price: float | None = None,
        zone_ids: list[str] | None = None,
    ) -> list[dict] | None:
        """Features das zonas acionáveis na última barra fechada <= bar_time.

        Retorna `None` se o serviço não puder calcular (fallback legado), ou
        `[]` fail-closed quando o símbolo não corresponde ao do zonemap
        (nunca servir níveis de XAUUSD para EURUSD).
        `bar_time` fora do `time_range` do mapa continua `[]` mesmo quando a
        janela ancorada vem vazia (dado indisponível naquele recorte) — o
        contrato do docstring não muda; exceção do provider segue `None`.
        """
        if not self._symbol_allowed(symbol):
            return []
        try:
            ok = self._refresh(symbol, bar_time)
        except Exception:
            return None
        if not ok:
            if bar_time is not None and self._out_of_map_range(bar_time):
                return []
            return None

        assert self._m15 is not None and self._source is not None
        assert self._builder is not None
        source = self._source
        ts = _naive(bar_time) if bar_time is not None else None
        # bar_time fora do range do mapa → sem zonas acionáveis (não clampa
        # para a última barra; o mapa não cobre esse momento)
        if ts is not None and (
                (source.t0 is not None and ts < source.t0) or
                (source.t1 is not None and ts > source.t1)):
            return []
        times = self._m15.index
        i = resolve_closed_index(times, bar_time)
        if i is None:
            return None
        if not source.active(i):
            return []
        all_zones = source.zones_at(i)
        if not all_zones:
            return []

        # confluência sempre usa TODAS as linhas da barra (paridade ao walker);
        # o filtro de ids só limita QUais zonas viram linha do dataset/score
        emit_zones = all_zones
        if zone_ids:
            wanted = set(zone_ids)
            matched = [z for z in all_zones if z.id in wanted]
            if matched:
                emit_zones = matched

        builder = self._builder
        close = float(builder.close[i])
        atr_i = float(builder.atr14[i])
        step = source.step_at(i)
        lines = [(z.id, z.price_at(i), z.kind, z.ratio) for z in all_zones]
        bar_feats = builder.bar_features(i)
        bar_feats.update(map_context(source, builder, i))
        confluence = builder.confluence_features(i, lines)

        rows: list[dict] = []
        for z in emit_zones:
            pz = z.price_at(i)
            if self.max_dist_atr > 0 and atr_i > 0 \
                    and abs(close - pz) > self.max_dist_atr * atr_i:
                continue
            feats = builder.build_row(
                i, z, lines, step, self._label_cache,
                bar_feats=bar_feats, confluence=confluence,
            )
            row = {c: feats.get(c) for c in FEATURE_COLUMNS}
            rows.append({
                "zone_id": z.id,
                "zone_kind": z.kind,
                "zone_price": pz,
                "bar_index": i,
                "features": row,
            })
        return rows

    #-- sinal R1 (gerador, Fase 3) -------------------------------------------
    def _r1_gate_contexts(self, symbol: str, bar_time) -> dict:
        """Contextos dos gates da R1 (D36) — incremental: 1x por barra nova.

        Reconstroi só quando o `cache_key` do builder muda (janela nova /
        barra nova / zonemap novo): o M5 vem de `m5_range` na MESMA
        âncora/fim do M15 (D5 — janela alinhada, sem cauda viva), e as
        barras M5 adicionadas depois da última M15 fechada não alteram
        `ok(i)` para nenhum `i` já existente (mapeamento e EMA são
        causais), então o fetch de M5 fica 1x por dia no tester. Sem M5
        disponível → `DataFrame()` vazio → `LtfCtx.has_m5=False` → gate
        fechado (D29).
        """
        key = (self._cache_key, str(symbol))
        if self._gate_ctxs is not None and self._gate_key == key:
            return self._gate_ctxs
        assert self._m15 is not None and self._builder is not None
        try:
            anchors = _frame_anchors(bar_time)
            if anchors is None:                 # cauda (prewarm/sem data)
                m5 = self._provider.m5(symbol, self.m15_count * 3)
            else:
                m5 = self._provider.m5_range(symbol, anchors[0], anchors[1])
        except Exception:
            m5 = None
        if m5 is None or len(m5) == 0:
            m5 = pd.DataFrame()
        ctxs = build_gate_contexts(
            self._m15, self._builder.atr14, DEFAULT_HEUR_GATES,
            builder=self._builder, m5=m5)
        self._gate_ctxs, self._gate_key = ctxs, key
        return ctxs

    def r1_signal(self, *, symbol: str, bar_time,
                  exit_variant: str | None = DEFAULT_EXIT_VARIANT,
                  exit_mode: str = DEFAULT_EXIT_MODE,
                  min_risk_usd: float = DEFAULT_MIN_RISK_USD) -> dict | None:
        """Sinal R1 da última barra FECHADA <= `bar_time`.

        Retorna o payload de `signal_r1.signal_payload` quando há setup,
        ou `None` quando não há (serviço indisponível, `bar_time` fora do
        range do mapa, barra ainda em formação, `source.active()` falso ou
        simplesmente sem setup nesta barra). Mesma regra do backtest
        (`gen_mode_heuristic`) COM os gates padrão D36 (`ma_cross,ltf`),
        garantida por teste de paridade.

        `exit_variant` (D37): variante da saida condicionada da R1
        (p50/tgt75/p75, `diag_exit`); default D38 = `p50`; `None` = sem
        spec (saida de linha quando `exit_mode` nao aproveita).

        `exit_mode` (D38): ``"linha"|"dist"|"hmin"|"hdist"`` — modo da
        saida da R1 (hibridos com guarda MIN_RR); default D38 = `hmin`
        (promovido), `exit_mode="linha"` = regra original; modo invalido =
        ValueError dentro do sinal -> `None` (mesmo tratamento de gate
        indisponivel).
        """
        from VisionMap.python.signal_r1 import (
            heuristic_signal_at,
            signal_payload,
        )

        if not self._symbol_allowed(symbol):
            return None
        try:
            if not self._refresh(symbol, bar_time):
                return None
        except Exception:
            return None

        assert self._m15 is not None and self._source is not None
        assert self._builder is not None
        source = self._source
        ts = _naive(bar_time) if bar_time is not None else None
        if ts is not None and (
                (source.t0 is not None and ts < source.t0) or
                (source.t1 is not None and ts > source.t1)):
            return None
        i = resolve_closed_index(self._m15.index, bar_time)
        if i is None or not source.active(i):
            return None
        try:
            gate_ctxs = self._r1_gate_contexts(symbol, bar_time)
            sig = heuristic_signal_at(self._builder, source,
                                      self._builder.atr14, i,
                                      gates=DEFAULT_HEUR_GATES,
                                      gate_ctxs=gate_ctxs,
                                       exit_variant=exit_variant,
                                       exit_mode=exit_mode,
                                       min_risk_usd=min_risk_usd)
        except Exception:
            return None                    # gate indisponivel = sem sinal
        return signal_payload(sig)


def default_service(root: str | Path | None = None) -> LiveFeatureService | None:
    """Service padrão apontando para o zonemap ativo; None se ausente."""
    if root is None:
        root = Path(__file__).resolve().parents[2]
    path = Path(root) / "VisionMap" / "python" / "zones" / "zonemap_ref.json"
    if not path.is_file():
        return None
    try:
        return LiveFeatureService(path, symbol="XAUUSD")
    except Exception:
        return None
