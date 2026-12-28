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
"""
from __future__ import annotations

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


class BarsProvider(Protocol):
    def m15(self, symbol: str, count: int) -> pd.DataFrame: ...
    def h1(self, symbol: str, count: int) -> pd.DataFrame: ...
    def m5(self, symbol: str, count: int) -> pd.DataFrame: ...


def _naive(ts) -> pd.Timestamp:
    t = pd.Timestamp(ts)
    return t.tz_localize(None) if t.tzinfo is not None else t


def _base_symbol(raw: str | None) -> str:
    from VisionMap.python.scoreboard import canonical_symbol

    s = str(canonical_symbol(raw or "")).upper()
    if len(s) > 3 and s[-1] in ("M", "C"):
        s = s[:-1]
    return s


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

    def m15(self, symbol: str, count: int) -> pd.DataFrame:
        try:
            return self._fetch(symbol, self._api().TIMEFRAME_M15, count)
        except Exception:
            df = self._csv(self._csv_m15, count, symbol)
            if df is not None and len(df) >= M15_MIN_BARS:
                return df
            raise

    def h1(self, symbol: str, count: int) -> pd.DataFrame:
        try:
            return self._fetch(symbol, self._api().TIMEFRAME_H1, count)
        except Exception:
            df = self._csv(self._csv_h1, count, symbol)
            if df is not None and len(df) >= M15_MIN_BARS:
                return df
            return pd.DataFrame(
                columns=["open", "high", "low", "close", "volume"],
                index=pd.DatetimeIndex([]),
            )

    def m5(self, symbol: str, count: int) -> pd.DataFrame:
        """M5 do gate ltf (D29/D36); CSV fallback; vazio = gate fechado."""
        try:
            return self._fetch(symbol, self._api().TIMEFRAME_M5, count)
        except Exception:
            df = self._csv(self._csv_m5, count, symbol)
            if df is not None and len(df) > 0:
                return df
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
        # frames M15/H1 por símbolo: (monotonic_ts, m15, h1) — ver _fetch_frames
        self._frames: dict[str, tuple[float, pd.DataFrame, pd.DataFrame | None]] = {}
        # contextos dos gates da R1 (D36): 1x por barra nova (incremental)
        self._gate_ctxs: dict | None = None
        self._gate_key: tuple | None = None

    #-- cache por barra nova --------------------------------------------------
    def _zonemap_mtime(self) -> float:
        try:
            return self.zonemap_path.stat().st_mtime_ns
        except OSError:
            return -1

    #-- cache de frames (fetch barato só quando importa) ---------------------
    def _fetch_frames(self, symbol: str, bar_time, *,
                      allow_cache: bool) -> tuple[pd.DataFrame,
                                                  pd.DataFrame | None]:
        """M15/H1 do provider com cache por TTL + regra de frescor.

        Serve do cache quando `bar_time` <= última barra fechada do frame:
        barras fechadas são imutáveis, então o cache já contém (e só pode
        conter) todos os dados da barra pedida — refazer copy_rates não muda
        nada, e no Strategy Tester essa chamada contends com a simulação
        (~300ms/chamada, o gargalo da validação R1). `bar_time` maior que a
        última do cache (barra nova fechou) => fetch novo. `bar_time is None`
        (r1_signal sem data) => sempre fetch. O provider descarta a barra em
        formação, então no vivo o padrão é bar_time == última do cache: hit
        dentro da mesma barra, fetch quando a próxima fecha (zero regressão —
        os dados servidos são os mesmos que o fetch traria). `allow_cache=False`
        (prewarm) força fetch. Frames em cache são copiados no hit para
        preservar a semântica de "frame exclusivo" do provider (o
        FeatureBuilder pode mutar).
        """
        now = time.monotonic()
        hit = self._frames.get(symbol)
        if allow_cache and hit is not None and now - hit[0] < FRAMES_TTL_SEC:
            cached_m15, cached_h1 = hit[1], hit[2]
            if bar_time is not None and len(cached_m15) > 0 \
                    and _naive(bar_time) <= _naive(cached_m15.index[-1]):
                return (
                    cached_m15.copy(),
                    cached_h1.copy() if cached_h1 is not None else None,
                )
        m15 = self._provider.m15(symbol, self.m15_count)
        h1 = self._provider.h1(symbol, self.h1_count)
        self._frames[symbol] = (now, m15, h1)
        return m15, h1

    def _refresh(self, symbol: str, bar_time=None, *,
                 allow_cache: bool = True) -> bool:
        if not self.zonemap_path.is_file():
            return False
        m15, h1 = self._fetch_frames(symbol, bar_time, allow_cache=allow_cache)
        if m15 is None or len(m15) < M15_MIN_BARS:
            return False
        h1 = h1 if h1 is not None and len(h1) else None
        key = (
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
        """
        if not self._symbol_allowed(symbol):
            return []
        try:
            if not self._refresh(symbol, bar_time):
                return None
        except Exception:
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
    def _r1_gate_contexts(self, symbol: str) -> dict:
        """Contextos dos gates da R1 (D36) — incremental: 1x por barra nova.

        Reconstroi só quando o `cache_key` do builder muda (barra nova /
        zonemap novo): barras M5 adicionadas depois da última M15 fechada
        não alteram `ok(i)` para nenhum `i` já existente (mapeamento e EMA
        são causais), então o fetch de M5 fica 1x por janela. Sem M5
        disponível → `DataFrame()` vazio → `LtfCtx.has_m5=False` → gate
        fechado (D29).
        """
        key = (self._cache_key, str(symbol))
        if self._gate_ctxs is not None and self._gate_key == key:
            return self._gate_ctxs
        assert self._m15 is not None and self._builder is not None
        try:
            m5 = self._provider.m5(symbol, self.m15_count * 3)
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
            gate_ctxs = self._r1_gate_contexts(symbol)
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
