"""Fontes de zonas do walker: ZoneMap (Fase 0) + multi-zonemap (Fase C).

- `ZoneMapSource` consome o JSON da Fase 0 (`visionmap.zonemap.v1`).
- `MultiZoneSource` costura N ZoneMaps por janela de tempo (Fase C): zonas
  só das fontes ativas na barra, ids prefixados `<fonte>:<id>`.
- Sem fallback `grid_auto`: o mapa (humano ou gerado de extremos — mesmo
  contrato `visionmap.zonemap.v1`) é a única fonte de zonas.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from VisionMap.python.feature_builder import (
    TOUCH_WINDOW,
    _line_touch_count,
    _touch_mask,
)


def _naive_ts(value) -> pd.Timestamp:
    """Timestamp do JSON (com Z/offset) -> naive, casando com o índice das barras.

    Convenção do repo: relógio de parede dos dados MT5 (naive) = dígitos do JSON
    (anclas do tempo são horários de servidor transcritos à mão). Remover o tz
    SEM converter preserva os dígitos e mantém consistência com `_x_to_ns`
    (`.value` de aware UTC == `.value` de naive com os mesmos dígitos).
    """
    ts = pd.Timestamp(value)
    return ts.tz_localize(None) if ts.tzinfo is not None else ts


@dataclass(frozen=True)
class Zone:
    """Zona de preço ativa na barra snapshot (preço congelado nela)."""

    id: str
    kind: str                       # "horizontal" | "diagonal"
    source: str                     # "zonemap" | nome do mapa (multi)
    _price_fn: Callable[[np.ndarray], np.ndarray]
    ratio: float | None = None      # raz�o Gann (diagonais)
    # ângulo da diagonal no espaço da imagem (graus, atan2(dy, dx) com y
    # p/ baixo): <0 = preço sobe (rising), >0 = preço desce. None quando o
    # mapa não declara (gate `diag_angle` nesse caso não restringe).
    angle_deg: float | None = None
    step: float = float("nan")      # price_step do mapa dono (dist_step)
    # dominio temporal em ns (so diagonais): fora dele a linha NAO existe
    # no desenho. None = sempre valido (horizontais / ponto degenerado).
    t_lo: float | None = None
    t_hi: float | None = None


    def prices_at(self, idx) -> np.ndarray:
        idx = np.asarray(idx, dtype=np.int64)
        return np.asarray(self._price_fn(idx), dtype=float)

    def price_at(self, j: int) -> float:
        return float(self.prices_at(np.array([int(j)]))[0])


def _const_zone(zid: str, price: float, source: str, kind: str = "horizontal",
                step: float = float("nan")) -> Zone:
    p = float(price)
    return Zone(id=zid, kind=kind, source=source, step=step,
                _price_fn=lambda idx, _p=p: np.full(idx.shape, _p, dtype=float))


class ZoneMapSource:
    """ZoneMap da Fase 0 (sem fallback)."""

    def __init__(self, zonemap: dict | str | Path, bar_times: pd.DatetimeIndex,
                 *, name: str | None = None):
        if isinstance(zonemap, (str, Path)):
            zonemap = json.loads(Path(zonemap).read_text(encoding="utf-8"))
        self.zm = zonemap
        self.source_name = name or "zonemap"
        val = zonemap.get("validation") or {}
        self.passed = bool(val.get("passed", False))

        tr = zonemap.get("time_range")
        self.t0 = _naive_ts(tr["start"]) if tr and tr.get("start") else None
        self.t1 = _naive_ts(tr["end"]) if tr and tr.get("end") else None
        self.bar_times = pd.DatetimeIndex(bar_times)
        if self.bar_times.tz is not None:
            self.bar_times = self.bar_times.tz_localize(None)

        ps = zonemap.get("price_scale")
        self.price_step = float(ps["step"]) if ps and ps.get("step") else float("nan")
        self._a = float(ps["a"]) if ps else None
        self._b = float(ps["b"]) if ps else None

        ts = zonemap.get("time_scale")
        if ts and ts.get("start") and ts.get("x_left") is not None:
            self._t_left = pd.Timestamp(ts["start"]).value
            self._t_right = pd.Timestamp(ts["end"]).value
            self._x_left = float(ts["x_left"])
            self._x_right = float(ts["x_right"])
            self._has_time = self._x_right != self._x_left
        else:
            self._has_time = False

        # timestamps em ns por barra p/ interpolação de diagonais.
        # pandas >= 3 devolve o índice em datetime64[us]/[ms]; Timestamp.value
        # é ns — sem normalizar, a reta da diagonal misturava unidades e o
        # preço extrapolava para centenas de milhares (diagonais invisíveis
        # p/ o filtro max_dist_atr do walker). Regressão: test_diagonal_price_*.
        self._ts_ns = (
            self.bar_times.astype("datetime64[ns]").astype("int64").to_numpy()
        )

        # Modo espaço-X (opção D do §8.10, handoff TOUCH-AUDIT-GRANDE-M15):
        # com `time_anchors` persistido no JSON, o eixo da imagem é refito no
        # ÍNDICE de barra (x = slope*bar_pos + intercept, mesmo fit do
        # `fit_x_by_bar` do touch_audit). O fit wall-clock do `time_scale`
        # atravessa o fim de semana (parada diária + fim de semana
        # comprimidos no eixo real) e errava +21.5h no início / +14.3h no fim
        # (§8.8): recorte t0/t1 e preço das diagonais passam a ser por
        # índice. Sem âncoras válidas → fallback = comportamento wall-clock
        # anterior (testes existentes verdes). Offset índice (S3.4):
        # `time_anchors_bar_shift` do JSON, com fallback no dispatch do
        # ref_levels p/ JSON antigo — mesmo valor do fit do overlay.
        from VisionMap.python.ref_levels import map_bar_shift

        _anchors = zonemap.get("time_anchors")
        _shift = zonemap.get("time_anchors_bar_shift")
        if _shift is None:
            _shift = map_bar_shift(zonemap.get("source", ""))
        self._xfit = self._load_bar_fit(_anchors, _shift)
        if self._xfit is not None:
            roi = zonemap.get("roi") or {}
            if roi.get("x0") is not None and roi.get("x1") is not None:
                self.t0 = self._x_to_ts(float(roi["x0"]))
                self.t1 = self._x_to_ts(float(roi["x1"]))


        self._horizontals = [
            (h["id"], float(h["price"]))
            for h in zonemap.get("horizontals", [])
            if h.get("price") is not None
        ]
        self._diagonals = self._build_diagonals()

        # linhas do mapa (sem gate de barra) p/ zonas_at e toques por tipo
        self._h_lines = [
            _const_zone(zid, p, self.source_name, step=self.price_step)
            for zid, p in self._horizontals
        ]
        self._d_lines = [
            self._diagonal_zone(zid, p0, t0, p1, t1, ratio, angle_deg,
                                x1, x2)
            for zid, p0, t0, p1, t1, ratio, angle_deg, x1, x2
            in self._diagonals
        ]

        # nós = interseções com diagonal (Fase 2a); price/time podem ser null
        self._nodes: list[tuple[float, pd.Timestamp | None]] = []
        for node in zonemap.get("nodes", []):
            price = node.get("price")
            if price is None:
                continue
            node_time = _naive_ts(node["time"]) if node.get("time") else None
            self._nodes.append((float(price), node_time))

        # primeira barra coberta pelo range do mapa (recorta janelas)
        self.range_lo = (
            int(np.searchsorted(self.bar_times, self.t0, side="left"))
            if self.t0 is not None else 0
        )

    def _load_bar_fit(self, anchors, bar_shift: int = 0):
        """Fit `x = slope*bar_pos + intercept` nas âncoras — None = fallback.

        Import tardeio do `fit_x_by_bar` (mesmo fit do overlay do touch_audit)
        para não criar ciclo de import no carregamento do módulo. Âncoras
        fora do índice ou slope inválido → None (comportamento wall-clock).
        `bar_shift` = offset índice imagem↔CSV (S3.4) — mesmo valor do
        overlay; sem ele o preço da diagonal erra 4 barras de x.
        """
        if not anchors or len(anchors) < 2 or not len(self.bar_times):
            return None
        from VisionMap.python.touch_audit import fit_x_by_bar
        try:
            parsed = [(float(px), ts) for px, ts in anchors]
            return fit_x_by_bar(parsed, self.bar_times, bar_shift=int(bar_shift))
        except (TypeError, ValueError, OverflowError):
            return None

    def _pos_to_ns(self, pos: float) -> float:
        """ns na posição fracionária do índice de barras (linear no índice).

        Barras ausentes (fim de semana) fazem o tempo NÃO ser linear no
        relógio de parede; aqui o avanço é por barra — entre a última sexta
        e a primeira segunda o tempo anda 1 posição de barra (interpolação
        de 15 min), não 52h. Posição fora do índice é aparada nos limites.
        """
        n = len(self._ts_ns)
        p = min(max(float(pos), 0.0), n - 1)
        i = int(p)
        if i >= n - 1:
            return float(self._ts_ns[-1])
        f = p - i
        return float(self._ts_ns[i] + f * (self._ts_ns[i + 1] - self._ts_ns[i]))

    def _x_to_ts(self, x: float) -> pd.Timestamp:
        """Timestamp do px `x` no índice de barras, NA UNIDADE do índice.

        `searchsorted` do `range_lo` recusa conversão lossy (índice em µs,
        ns com dígitos sub-µs daria "Cannot losslessly convert units") —
        por isso o Timestamp nasce já arredondado p/ a unidade do índice.
        """
        pos = (float(x) - self._xfit.intercept) / self._xfit.slope
        n = len(self._ts_ns)
        p = min(max(pos, 0.0), n - 1)
        i = int(p)
        if i >= n - 1:
            return self.bar_times[-1]
        f = p - i
        ns = float(self._ts_ns[i]) + f * (float(self._ts_ns[i + 1])
                                           - float(self._ts_ns[i]))
        ts = pd.Timestamp(int(round(ns)))
        unit = getattr(self.bar_times, "unit", None) or getattr(
            self.bar_times.dtype, "unit", None)
        return ts.as_unit(unit) if unit else ts

    def _x_to_ns(self, x: float) -> float:
        if self._xfit is not None:
            pos = (float(x) - self._xfit.intercept) / self._xfit.slope
            return self._pos_to_ns(pos)
        frac = (float(x) - self._x_left) / (self._x_right - self._x_left)
        return self._t_left + frac * (self._t_right - self._t_left)

    def _y_to_price(self, y: float) -> float:
        return self._a * float(y) + self._b

    def _build_diagonals(self) -> list[tuple]:
        """(id, p0, t0_ns, p1, t1_ns, ratio, angle_deg, x1, x2) por diagonal.

        `x1/x2` (px da imagem) entram p/ o preço no espaço-X do modo com
        âncoras; no modo wall-clock são ignorados.
        """
        out = []
        if self._a is None or not self._has_time:
            return out
        for d in self.zm.get("diagonals", []):
            x1, y1 = float(d["from"]["x"]), float(d["from"]["y"])
            x2, y2 = float(d["to"]["x"]), float(d["to"]["y"])
            ang = d.get("angle_deg")
            out.append((
                d["id"],
                self._y_to_price(y1), self._x_to_ns(x1),
                self._y_to_price(y2), self._x_to_ns(x2),
                None if d.get("ratio") is None else float(d["ratio"]),
                None if ang is None else float(ang),
                x1, x2,
            ))
        return out

    #-- queries ---------------------------------------------------------------
    def _diagonal_zone(self, zid, p0, t0, p1, t1, ratio,
                       angle_deg=None, x1=None, x2=None) -> Zone:
        if abs(t1 - t0) < 1e-9:
            p = float(p0)
            return Zone(id=zid, kind="diagonal", source=self.source_name,
                        ratio=ratio, angle_deg=angle_deg,
                        step=self.price_step,
                        _price_fn=lambda idx, _p=p: np.full(idx.shape, _p,
                                                             dtype=float))
        # dominio do DESENHO: a linha so existe entre os endpoints da
        # diagonal. Sem isto a reta extrapolava infinitamente e gerava
        # toques/linhas onde o mapa nao tem nada (29% dos toques eram
        # fantasma em zonemap_xuusd_aula).
        lo, hi = (t0, t1) if t0 <= t1 else (t1, t0)

        if self._xfit is not None and x1 is not None and x2 is not None:
            # espaço-X: o preço é linear no ÍNDICE de barra (geometria do
            # gráfico), não em ns — no modo wall-clock o preço no meio da
            # diagonal errava onde o relógio de parede diverge do índice
            # (fim de semana). Domínio continua em ns via índice (monótono).
            s, c = self._xfit.slope, self._xfit.intercept
            m = (p1 - p0) * s / (x2 - x1)
            b = p0 + (p1 - p0) * (c - x1) / (x2 - x1)

            def _fn(idx, m=m, b=b, ts=self._ts_ns, lo=lo, hi=hi):
                sel = ts[idx]
                out = m * np.asarray(idx, dtype=float) + b
                return np.where((sel < lo) | (sel > hi), np.nan, out)
        else:
            slope = (p1 - p0) / (t1 - t0)
            intercept = p0 - slope * t0

            def _fn(idx, m=slope, b=intercept, ts=self._ts_ns, lo=lo, hi=hi):
                sel = ts[idx]
                out = m * sel + b
                return np.where((sel < lo) | (sel > hi), np.nan, out)

        return Zone(
            id=zid, kind="diagonal", source=self.source_name, ratio=ratio,
            angle_deg=angle_deg,
            step=self.price_step, _price_fn=_fn, t_lo=lo, t_hi=hi,
        )

    def in_range(self, i: int) -> bool:
        if self.t0 is None or self.t1 is None:
            return False
        t = self.bar_times[i]
        return self.t0 <= t <= self.t1

    def active(self, i: int) -> bool:
        return self.passed and self.in_range(i)

    def step_at(self, i: int) -> float:
        return self.price_step if self.active(i) else float("nan")

    def zones_at(self, i: int) -> list[Zone]:
        if not self.active(i):
            return []
        # diagonal so existe na barra i se o segmento DESENHado a cobre;
        # sem o filtro o walker/backtest/sinais recebem NaN (abs(close-nan)
        # > x e False -> linha fantasma nao e descartada, vira zone_price=NaN)
        t = int(self._ts_ns[i])
        out: list[Zone] = []
        for z in self._h_lines + self._d_lines:
            if z.t_lo is not None and not (z.t_lo <= t <= z.t_hi):
                continue
            out.append(z)
        return out

    def lines_at(self, i: int) -> list[tuple[str, float, str, float | None]]:
        return [(z.id, z.price_at(i), z.kind, z.ratio) for z in self.zones_at(i)]

    def line_groups(self) -> tuple[list[Zone], list[Zone]]:
        """Todas as H e D do mapa (contexto de toques por tipo de linha)."""
        return list(self._h_lines), list(self._d_lines)

    def touch_counts_at(self, builder, i: int) -> tuple[int, int]:
        """(touch_h_200, touch_d_200) na barra i — janela recortada ao range."""
        lo = max(0, i - TOUCH_WINDOW + 1)
        lo = max(lo, self.range_lo)
        h_lines, d_lines = self.line_groups()
        return (
            _line_touch_count(builder, i, lo, h_lines),
            _line_touch_count(builder, i, lo, d_lines),
        )

    def node_prices_at(self, i: int) -> np.ndarray:
        """Preços dos nós elegíveis na barra i.

        Causal no eixo do tempo: um nó só vale a partir da própria barra
        (`time <= barra i`); nós sem calibração de tempo valem desde o início.
        """
        if not self._nodes:
            return np.empty(0, dtype=float)
        t = self.bar_times[i]
        return np.array(
            [p for p, node_time in self._nodes
             if node_time is None or node_time <= t],
            dtype=float,
        )


class MultiZoneSource:
    """Vários ZoneMap costurados por janela de tempo (Fase C).

    - `zones_at(i)` = zonas das fontes **ativas** na barra; ids prefixados
      `<fonte>:<id>` (espaços de id colidem entre mapas) e `Zone.source` =
      nome da fonte (stem do arquivo) — `source_counts` vira por-mapa.
    - `step_at(i)` = `price_step` da 1ª fonte ativa; cada `Zone` carrega o
      `step` do próprio mapa (calibração por imagem).
    - `node_prices_at` = união de todos os mapas (mesma semântica do mapa
      único: nó não tem gate de janela); toques (`touch_counts_at`) recortam
      cada mapa no próprio `range_lo` antes de unir as máscaras — a
      diagonal de um mapa não conta toque antes da janela dele.
    """

    def __init__(self, sources: list[ZoneMapSource]):
        if not sources:
            raise ValueError("MultiZoneSource exige >= 1 ZoneMapSource")
        self.sources = list(sources)
        self.bar_times = self.sources[0].bar_times
        if self.bar_times.tz is not None:
            self.bar_times = self.bar_times.tz_localize(None)
        # ns por barra p/ o filtro de dominio em zones_at (mesma convencao
        # do ZoneMapSource: datetime64[ns] -> int64, nunca int64 cru)
        self._ts_ns = (
            self.bar_times.astype("datetime64[ns]").astype("int64").to_numpy()
        )
        self.range_lo = min(s.range_lo for s in self.sources)
        self.passed = any(s.passed for s in self.sources)
        # zonas prefixadas 1× (ids já com namespace da fonte)
        self._zones: list[tuple[ZoneMapSource, list[Zone]]] = []
        for s in self.sources:
            h_lines, d_lines = s.line_groups()
            pref = [
                replace(z, id=f"{s.source_name}:{z.id}",
                        source=s.source_name)
                for z in h_lines + d_lines
            ]
            self._zones.append((s, pref))

    def in_range(self, i: int) -> bool:
        return any(s.in_range(i) for s in self.sources)

    def active(self, i: int) -> bool:
        return any(s.active(i) for s in self.sources)

    def step_at(self, i: int) -> float:
        for s in self.sources:
            if s.active(i):
                return s.price_step
        return float("nan")

    def zones_at(self, i: int) -> list[Zone]:
        # mesmo filtro de dominio do ZoneMapSource: a diagonal pré-calculada
        # em line_groups() só vale nas barras cobertas pelo segmento.
        t = int(self._ts_ns[i])
        out: list[Zone] = []
        for s, zones in self._zones:
            if s.active(i):
                for z in zones:
                    if z.t_lo is not None and not (z.t_lo <= t <= z.t_hi):
                        continue
                    out.append(z)
        return out

    def lines_at(self, i: int) -> list[tuple[str, float, str, float | None]]:
        return [(z.id, z.price_at(i), z.kind, z.ratio) for z in self.zones_at(i)]

    def line_groups(self) -> tuple[list[Zone], list[Zone]]:
        """União (prefixada) das H e D de todos os mapas."""
        h_out: list[Zone] = []
        d_out: list[Zone] = []
        for s, zones in self._zones:
            for z in zones:
                (h_out if z.kind == "horizontal" else d_out).append(z)
        return h_out, d_out

    def touch_counts_at(self, builder, i: int) -> tuple[int, int]:
        """(touch_h_200, touch_d_200): união das máscaras, lo por mapa."""
        lo0 = max(0, i - TOUCH_WINDOW + 1)
        n = i - lo0 + 1
        if n <= 0:
            return 0, 0
        mask_h = np.zeros(n, dtype=bool)
        mask_d = np.zeros(n, dtype=bool)
        for s in self.sources:
            lo = max(lo0, s.range_lo)
            if lo > i:
                continue
            off = lo - lo0
            h_lines, d_lines = s.line_groups()
            mh = _touch_mask(builder, lo, i, h_lines)
            md = _touch_mask(builder, lo, i, d_lines)
            mask_h[off: off + mh.size] |= mh
            mask_d[off: off + md.size] |= md
        return int(mask_h.sum()), int(mask_d.sum())

    def node_prices_at(self, i: int) -> np.ndarray:
        parts = [p for p in (s.node_prices_at(i) for s in self.sources)
                 if p.size]
        if not parts:
            return np.empty(0, dtype=float)
        return np.concatenate(parts)


def build_source(zonemap_path, m15: pd.DataFrame) -> ZoneMapSource:
    """Carrega 1 ZoneMap. Exige caminho válido (sem fallback)."""
    if not zonemap_path:
        raise ValueError("zonemap_path é obrigatório (grid_auto removido)")
    return ZoneMapSource(zonemap_path, m15.index)


def build_sources(zonemap_paths, m15: pd.DataFrame):
    """Carrega 1..N ZoneMaps: 1 → `ZoneMapSource`, N → `MultiZoneSource`.

    Com N mapas cada fonte recebe o stem do arquivo como nome (prefixo dos
    ids e valor de `Zone.source`).
    """
    paths = [p for p in (zonemap_paths or []) if p]
    if not paths:
        raise ValueError("zonemap_paths é obrigatório (grid_auto removido)")
    if len(paths) == 1:
        return ZoneMapSource(paths[0], m15.index)
    sources = [
        ZoneMapSource(p, m15.index, name=Path(p).stem) for p in paths
    ]
    return MultiZoneSource(sources)
