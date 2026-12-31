"""Catálogo toque-a-toque das diagonais (Fase 4.1 — PLANO-TREINO-DIAGONAIS-AULA).

Para cada TOQUE (barra cujo range intersecta a faixa da zona, tol = 0.25*ATR14)
em cada diagonal ativa do zonemap na janela, emite uma linha com:

| campo                  | origem                                        |
|------------------------|-----------------------------------------------|
| zone_id, bar_index,    | walker: `z.price_at(i)` + close da barra      |
| zone_price, close      |                                               |
| tipo_reação (`label`)  | `labels.resolve_label` → REJECT/BREAK/NONE    |
| label_event_bar        | `label_event_bar` (âncora i, olha i+1..i+N)   |
| latencia_bars          | event_bar − âncora (barras até reagir)        |
| n_toque_na_zona        | episódio incremental por zona (1º, 2º, 3º…)   |
| reaction_atr           | deslocamento pós-evento / ATR da âncora       |
| lado                   | `labels._origin_side` (acima/abaixo na origem)|
| angle_deg, price_rising, ratio | inclinação da diagonal no mapa (ANALISE- |
|                        | INCLINACAO-PERNAS 2026-12-20: ângulo <0 = preço |
|                        | sobe; ratio = razão Gann; vazio sem ângulo)   |

Decisão de catálogo: **toque = episódio** — barras consecutivas em contato com
a mesma diagonal contam como UM toque (ancorado na 1ª barra do contato); uma
visita de 5 barras é o "1º toque", não 5. `bars_in_touch` guarda o comprimento.

`iter_touches(kinds=...)` também aceita `"horizontal"` (preço constante —
episódio/lado/label/wick iguais aos da diagonal); default `("diagonal",)`
mantém testes e CLI intactos (pedido 2026-12-27, toggle D/H no Dashboard).

O label é o MESMO do dataset (`resolve_label`, N=40, âncora na barra do toque,
olha i+1..i+N): ferramenta de TREINO/auditoria — em produção o label não
existe. âncoras com janela de label incompleta (i > n-1-N) são descartadas
(mesmo gate do walker).

Saída (default): `VisionMap/output/aula/touch_catalog.csv` + overlay da imagem
da aula marcando cada toque (cor = reação). O x do overlay é **linear no
índice de barra M15** (`fit_x_by_bar`: `x = slope*bar_index + intercept`,
ajustado às `TIME_ANCHORS` do mapa via `map_calibration`) — o fit linear de
relógio de parede do `time_scale` desloca o marcador até ±58 px no meio da
janela (resíduo ±22h), o suficiente para cair fora da vela nos gaps de fim
de semana. `touch_xy_time` fica só como fallback para mapas sem âncoras
utilizáveis (índice não cobre as âncoras).

Uso:
    python -m VisionMap.python.touch_audit \\
        --zonemap VisionMap/python/zones/zonemap_xuusd_aula.json \\
        --m15 dataset/XAUUSD_M15.csv --since 2026-10-20 --warmup 850 \\
        --out VisionMap/output/aula
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.labels import (
    LABEL_BREAK,
    LABEL_NONE,
    LABEL_REJECT,
    N_LABEL_BARS,
    TOL_ATR_MULT,
    _origin_side,
    resolve_label,
)
from VisionMap.python.market_data import atr as _atr
from VisionMap.python.zone_walker import _load_ohlcv

AUDIT_COLUMNS = [
    "timestamp", "bar_index", "zone_id", "zone_kind", "zone_price", "close",
    "wick_bar", "wick_price",
    "lado", "n_toque_na_zona", "bars_in_touch", "touch_end_bar",
    "label", "direcao", "label_event_bar", "latencia_bars", "reaction_atr",
    "atr14", "angle_deg", "price_rising", "ratio", "source",
]

# Cor do marcador = DIRECAO do trade (verde buy / vermelho sell / cinza sem
# sinal); a REACAO (reject/break/toque) vai na FORMA do marcador.
DIRECAO_COLORS = {                # BGR p/ cv2
    "buy": (0, 200, 0),           # verde
    "sell": (0, 0, 255),          # vermelho
    "none": (170, 170, 170),      # cinza - toque puro, nada confirmou
}


def touch_xy_time(ts_ns: float, price: float, zm: dict) -> tuple[float, float]:
    """(x, y) via `time_scale` do zonemap — fit linear de RELÓGIO de parede.

    Só como fallback: o eixo real da imagem é linear em índice de barra, e o
    fit por tempo tem resíduo de ±22h no meio da janela (marcador fora da
    vela). `ts_ns` em nanossegundos (Timestamp.value — dígitos de relógio de
    parede, convenção do repo); `time_scale.start/end` também em ns.
    """
    ts = zm["time_scale"]
    ps = zm["price_scale"]
    t_left = pd.Timestamp(ts["start"]).value
    t_right = pd.Timestamp(ts["end"]).value
    frac = (float(ts_ns) - t_left) / (t_right - t_left)
    x = float(ts["x_left"]) + frac * (float(ts["x_right"]) - float(ts["x_left"]))
    y = (float(price) - float(ps["b"])) / float(ps["a"])
    return x, y


class XFit(NamedTuple):
    """Mapeamento x da imagem por índice de barra: `x = slope*i + intercept`."""

    slope: float
    intercept: float
    max_resid: float          # resíduo máximo do fit nas âncoras (px)
    n_anchors: int            # âncoras usadas (dentro do índice M15)


def _bar_position(ts, index) -> float | None:
    """Posição fracionária da barra que contém `ts` no `index` M15.

    Barras ausentes (fim de semana) fazem o tempo NÃO ser linear no índice —
    por isso a posição é buscada no índice, nunca dividida por 15 min.
    Convenção do repo: âncoras são dígitos de relógio de parede (aware-UTC ==
    naive com os mesmos dígitos) e o índice das barras é naive; o tz é
    normalizado sem converter para preservar os dígitos (ver
    `zone_sources._naive_ts`). None = fora do coberto pelo índice.
    """
    t = pd.Timestamp(ts)
    if index.tz is None:
        if t.tzinfo is not None:
            t = t.tz_localize(None)
    elif t.tzinfo is None:
        t = t.tz_localize(index.tz)
    if t < index[0] or t > index[-1]:
        return None
    i = int(index.searchsorted(t, side="right")) - 1
    if i < 0:
        return None
    if i >= len(index) - 1:
        return float(i) if t == index[-1] else None
    t0, t1 = index[i], index[i + 1]
    if t1 <= t0:
        return float(i)
    return i + float((t - t0) / (t1 - t0))


def fit_x_by_bar(anchors, m15_index, *, bar_shift: int = 0) -> XFit | None:
    """Fit linear `x = slope*bar_index + intercept` a partir das âncoras de tempo.

    Cada âncora `(px, timestamp)` vira uma posição fracionária no índice M15 e
    o lstsq ajusta px ~ bar_index (resíduo reportado em `XFit.max_resid`).
    None se o índice não cobre ≥2 âncoras (aí o overlay cai no fallback de
    relógio, com aviso em `main`).

    `bar_shift` (S3.4): deslocamento por ÍNDICE entre o rótulo da imagem e a
    vela do CSV — a posição vira `p + bar_shift` antes do lstsq, equivalente
    a `x_imagem(j) = fit_sem_shift(j - bar_shift)`. Âncora cuja posição
    deslocada sai do índice é descartada.
    """
    if m15_index is None or len(m15_index) < 2 or not anchors:
        return None
    n = len(m15_index)
    pos: list[float] = []
    pxs: list[float] = []
    for px, ts in anchors:
        p = _bar_position(ts, m15_index)
        if p is None:
            continue
        p = p + int(bar_shift)
        if p < 0.0 or p > n - 1:
            continue
        pos.append(p)
        pxs.append(float(px))
    if len(pos) < 2:
        return None
    xs = np.asarray(pos, dtype=float)
    ys = np.asarray(pxs, dtype=float)
    slope, intercept = np.polyfit(xs, ys, 1)
    if not np.isfinite(slope) or slope <= 0.0:
        return None
    resid = float(np.max(np.abs(slope * xs + intercept - ys)))
    return XFit(float(slope), float(intercept), resid, len(pos))


def touch_xy(bar_index: float, price: float, zm: dict, fit: XFit) -> tuple[float, float]:
    """(x, y) do toque no espaço da imagem — x por ÍNDICE de barra (fit das
    âncoras de tempo), y pelo `price_scale` do zonemap (inalterado).
    """
    x = float(fit.slope) * float(bar_index) + float(fit.intercept)
    ps = zm["price_scale"]
    y = (float(price) - float(ps["b"])) / float(ps["a"])
    return x, y


#: kinds de linha aceitos por `iter_touches` (pedido 2026-12-27: toggle
#: Diagonais/Horizontais no Dashboard; default preserva o comportamento
#: antigo = só diagonais).
TOUCH_KINDS = ("diagonal", "horizontal")


def parse_kinds(spec: str | None) -> tuple[str, ...]:
    """CLI `--kinds`: None/branco → default `("diagonal",)`; csv por vírgula.

    Entrada vazia no meio do csv (ex. `"diagonal,"`) vira ValueError com as
    mesmas mensagens de `iter_touches` (rota da API já responde 422 antes).
    """
    if spec is None or not spec.strip():
        return ("diagonal",)
    kinds = tuple(k.strip() for k in spec.split(","))
    desconhecidos = frozenset(kinds) - set(TOUCH_KINDS)
    if desconhecidos:
        raise ValueError(
            f"kinds invalido: {sorted(desconhecidos)} (aceitos: {list(TOUCH_KINDS)})")
    return kinds


def iter_touches(
    m15: pd.DataFrame,
    source,
    *,
    n_label: int = N_LABEL_BARS,
    warmup: int = 0,
    kinds: tuple[str, ...] | list[str] = ("diagonal",),
):
    """Gera uma linha por episódio de toque nas linhas de `kinds` (ordem de âncora).

    `kinds` = subconjunto de `TOUCH_KINDS` (`("diagonal",)` = default, o
    comportamento antigo — testes e CLI intactos). Horizontal tem preço
    constante (`Zone.price_at`), então episódio/lado/label/wick funcionam
    exatamente igual ao da diagonal; `zone_kind` da linha identifica o tipo.
    ValueError em kind desconhecido ou `kinds` vazio (a rota da API já
    responde 422 antes de chegar aqui).

    Episódio = sequência maximal de barras consecutivas em contato com a mesma
    linha; zona saindo do range do mapa encerra o episódio. Só episódios
    com `warmup <= âncora <= n-1-n_label` (janela de label completa).
    """
    kinds_set = frozenset(kinds)
    if not kinds_set:
        raise ValueError("kinds vazio (use ao menos um de TOUCH_KINDS)")
    desconhecidos = kinds_set - set(TOUCH_KINDS)
    if desconhecidos:
        raise ValueError(
            f"kinds invalido: {sorted(desconhecidos)} (aceitos: {list(TOUCH_KINDS)})")
    n = len(m15)
    i_last = n - 1 - n_label
    close = m15["close"].to_numpy(dtype=float)
    high = m15["high"].to_numpy(dtype=float)
    low = m15["low"].to_numpy(dtype=float)
    atr14 = _atr(m15, 14).to_numpy(dtype=float)
    arrays = (close, high, low)
    times = m15.index

    open_eps: dict[str, dict] = {}
    rows: list[dict] = []
    n_toque: dict[str, int] = {}

    def _flush(zid: str) -> None:
        ep = open_eps.pop(zid)
        anchor = int(ep["anchor"])
        if anchor < int(warmup) or anchor > i_last:
            return
        z = ep["zone"]
        pz = float(z.price_at(anchor))
        a = float(atr14[anchor])
        if not (a > 0.0) or not np.isfinite(pz):
            return
        label, ev = resolve_label(
            pz, anchor, arrays, n_bars=n_label, atr14=a
        )
        side = _origin_side(
            close[anchor], close[anchor - 1] if anchor > 0 else close[anchor], pz
        )
        # pivo/ponta da vela (§3 do HANDOFF-TOUCH-AUDIT-GRANDE-M15): barra do
        # episodio com MAIOR PENETRACAO no lado de origem (veio de cima ->
        # mais abaixo de pz: pz-low; de baixo -> mais acima: high-pz; empate =
        # barra mais antiga). O marcador do overlay cai na ponta desse wick,
        # nao na intersecao barra x linha. Nunca cruzou (só via tol) ->
        # pen negativo = extremo mais proximo da linha na mesma regra.
        end = int(ep["end"])
        j_wick, best = anchor, None
        for j in range(anchor, end + 1):
            pz_j = pz if j == anchor else float(z.price_at(j))
            if not np.isfinite(pz_j):
                continue
            ext = float(low[j]) if side > 0 else float(high[j])
            if not np.isfinite(ext):
                continue
            pen = (pz_j - ext) if side > 0 else (ext - pz_j)
            if best is None or pen > best:
                j_wick, best = j, pen
        wick_price = (
            pz if best is None
            else float(low[j_wick]) if side > 0 else float(high[j_wick])
        )
        latencia = int(ev - anchor) if ev >= 0 else None

        j_hi = min(anchor + n_label, n - 1)
        reaction = float("nan")
        if j_hi > anchor:
            js = np.arange(anchor + 1, j_hi + 1, dtype=np.int64)
            zp = z.prices_at(js)
            if label == LABEL_REJECT:
                reaction = float(np.max((close[js] - zp) * side) / a)
            elif label == LABEL_BREAK:
                reaction = float(np.max((zp - close[js]) * side) / a)
            else:
                reaction = float(np.max(np.abs(close[js] - zp)) / a)

        n_toque[zid] = n_toque.get(zid, 0) + 1
        # direcao do trade: REJECT segurou a linha (supportou/resistiu) ->
        # compra se veio de cima, venda se veio de baixo; BREAK rompeu ->
        # compra se rompeu pra cima, venda se rompeu pra baixo.
        if label == LABEL_REJECT:
            direcao = "buy" if side > 0 else "sell"
        elif label == LABEL_BREAK:
            direcao = "buy" if side < 0 else "sell"
        else:
            direcao = "none"
        # inclinacao da diagonal (ANALISE-INCLINACAO-PERNAS 2026-12-20):
        # angle_deg do mapa (espaco da imagem, y p/ baixo) e o derived
        # price_rising = sobe quando o angulo e negativo; ratio = Gann.
        ang = getattr(z, "angle_deg", None)
        rows.append({
            "timestamp": times[anchor].isoformat(),
            "bar_index": anchor,
            "zone_id": zid,
            "zone_kind": z.kind,
            "zone_price": pz,
            "close": float(close[anchor]),
            "wick_bar": int(j_wick),
            "wick_price": wick_price,
            "lado": "acima" if side > 0 else "abaixo",
            "n_toque_na_zona": n_toque[zid],
            "bars_in_touch": int(ep["end"]) - anchor + 1,
            "touch_end_bar": int(ep["end"]),
            "label": label,
            "direcao": direcao,
            "label_event_bar": int(ev),
            "latencia_bars": latencia,
            "reaction_atr": reaction,
            "atr14": a,
            "angle_deg": "" if ang is None else float(ang),
            "price_rising": "" if ang is None else bool(ang < 0),
            "ratio": ("" if getattr(z, "ratio", None) is None
                      else float(z.ratio)),
            "source": z.source,
        })

    for i in range(n):
        dz = {
            z.id: z for z in source.zones_at(i) if z.kind in kinds_set
        }
        for zid in [z for z in open_eps if z not in dz]:
            _flush(zid)                     # zona saiu do range do mapa
        if not dz:
            continue
        a = float(atr14[i])
        tol = TOL_ATR_MULT * a if a > 0.0 else None
        for zid, z in dz.items():
            pz = float(z.price_at(i))
            touch = (
                tol is not None and np.isfinite(pz)
                and low[i] <= pz + tol and high[i] >= pz - tol
            )
            ep = open_eps.get(zid)
            if touch:
                if ep is None:
                    open_eps[zid] = {"zone": z, "anchor": i, "end": i}
                else:
                    ep["end"] = i
            elif ep is not None:
                _flush(zid)
    for zid in list(open_eps):
        _flush(zid)

    rows.sort(key=lambda r: (r["bar_index"], r["zone_id"]))
    return rows


def write_catalog(rows: list[dict], out_dir) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "touch_catalog.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=AUDIT_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in AUDIT_COLUMNS})
    return path


def touch_point(
    r: dict, zm: dict, fit: XFit | None, w: int, h: int
) -> tuple[float, float] | None:
    """(x, y) do marcador do toque `r`, ou None se cair fora do ROI do gráfico.

    Marcador na PONTA do wick (pivo) da barra `wick_bar`/`wick_price`
    (§3 do HANDOFF-TOUCH-AUDIT-GRANDE-M15); linhas antigas sem essas
    colunas caem no comportamento antigo (interseção âncora × `zone_price`).
    `fit` None => fallback de relógio (`touch_xy_time`, x pela âncora — só
    mapas sem âncoras). O ROI (margens de preço/tempo da imagem) fica fora
    da faixa de velas: marcador lá dentro não é desenhado.
    """
    price = float(r.get("wick_price", r["zone_price"]))
    if fit is not None:
        bar = r.get("wick_bar", r["bar_index"])
        x, y = touch_xy(bar, price, zm, fit)
    else:
        x, y = touch_xy_time(
            pd.Timestamp(r["timestamp"]).value, price, zm
        )
    roi = zm.get("roi") or {}
    x_lo = float(roi.get("x0", 0))
    x_hi = float(roi.get("x1", w))
    y_lo = float(roi.get("y0", 0))
    y_hi = float(roi.get("y1", h))
    if not (x_lo <= x < x_hi and y_lo <= y < y_hi):
        return None
    return x, y


def touch_legend(rows: list[dict], counts: dict, drawn: int) -> str:
    """Legenda do overlay de toques (função testável — pedido 2026-12-27).

    Base = legenda de SEMPRE (contagens por direção + formato do marcador);
    **só quando há toque horizontal** ela ganha o sufixo `| D=n H=m`
    (contagens por `zone_kind` em `rows`, o catálogo inteiro — não só os
    marcadores dentro do ROI). Rows só com diagonais (overlay antigo /
    default) devolvem a base EXATA, byte a byte.
    """
    base = (f"toques={drawn}/{len(rows)} BUY={counts['buy']} "
            f"SELL={counts['sell']} toque={counts['none']} | "
            f"cheio=reject X=break vazado=toque puro")
    n_h = sum(1 for r in rows if r.get("zone_kind") == "horizontal")
    if n_h == 0:
        return base
    n_d = sum(1 for r in rows if r.get("zone_kind") == "diagonal")
    return f"{base} | D={n_d} H={n_h}"


def render_touch_overlay(
    zm: dict,
    img: np.ndarray,
    rows: list[dict],
    fit: XFit | None = None,
) -> np.ndarray:
    """Copia da imagem marcando cada toque na PONTA do wick (pivo).

    O marcador cai em `wick_bar`/`wick_price` — extremo da barra do episódio
    com maior penetração no lado de origem (§3 do HANDOFF-TOUCH-AUDIT-GRANDE-
    M15) —, não mais na interseção barra × linha.

    `fit` = mapeamento x por índice de barra (`fit_x_by_bar`); sem fit, cai no
    fallback de relógio (`touch_xy_time`) — só para mapas sem âncoras.
    Fora do ROI do gráfico (margens de preço/tempo da imagem) o marcador NÃO
    é desenhado, para nunca sobreviver fora da faixa de velas.

    Cor = direcao do trade: verde BUY, vermelho SELL, cinza toque puro.
    Forma = reacao: cheio=REJECT, X=BREAK, vazado=NONE (toque sem desfecho).
    Rotulo `<zona>#<nº do toque>` + legenda de contagens (`touch_legend`:
    ganha `D=n H=m` só quando há toque horizontal).
    """
    import cv2

    out = img.copy()
    h, w = out.shape[:2]
    counts = {"buy": 0, "sell": 0, "none": 0}
    for r in rows:
        pt = touch_point(r, zm, fit, w, h)
        if pt is None:
            continue
        x, y = pt
        direcao = r.get("direcao", "none")
        color = DIRECAO_COLORS.get(direcao, DIRECAO_COLORS["none"])
        counts[direcao] = counts.get(direcao, 0) + 1
        cx, cy = int(round(x)), int(round(y))
        lab = r["label"]
        if lab == LABEL_REJECT:
            cv2.circle(out, (cx, cy), 5, color, -1, cv2.LINE_AA)     # cheio
        elif lab == LABEL_BREAK:
            cv2.circle(out, (cx, cy), 5, color, 2, cv2.LINE_AA)      # X
            cv2.line(out, (cx - 4, cy - 4), (cx + 4, cy + 4), color, 2, cv2.LINE_AA)
            cv2.line(out, (cx - 4, cy + 4), (cx + 4, cy - 4), color, 2, cv2.LINE_AA)
        else:
            cv2.circle(out, (cx, cy), 5, color, 2, cv2.LINE_AA)      # vazado
        label = f"{r['zone_id']}#{r['n_toque_na_zona']}"
        cv2.putText(out, label, (cx + 7, cy - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, color, 1, cv2.LINE_AA)
    drawn = sum(counts.values())
    legend = touch_legend(rows, counts, drawn)
    (tw, th), _ = cv2.getTextSize(legend, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    cv2.rectangle(out, (4, 4), (tw + 14, th + 16), (0, 0, 0), -1)
    cv2.putText(out, legend, (10, th + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                (255, 255, 255), 1, cv2.LINE_AA)
    return out


def write_overlay(
    zm: dict,
    rows: list[dict],
    out_dir,
    image: str | None = None,
    fit: XFit | None = None,
) -> Path | None:
    """Grava `<out>/touch_overlay.png`; retorna None se a imagem não existir."""
    import cv2

    from VisionMap.python.axis_calibration import imread_u

    src = image or zm.get("source")
    if not src:
        return None
    img_path = Path(src)
    if not img_path.is_absolute():
        img_path = _ROOT / img_path
    if not img_path.exists():
        print(f"overlay pulado: imagem nao encontrada {img_path}", file=sys.stderr)
        return None
    img = imread_u(img_path)
    out = render_touch_overlay(zm, img, rows, fit=fit)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "touch_overlay.png"
    ok, buf = cv2.imencode(".png", out)
    if not ok:
        raise ValueError(f"nao foi possivel codificar o overlay: {path}")
    try:
        buf.tofile(str(path))
    except OSError:
        # arquivo aberto em outro programa (visualizador) - grava ao lado
        alt = out_dir / "touch_overlay_NOVO.png"
        buf.tofile(str(alt))
        print(f"overlay: {path} travado (aberto em outro programa) -> {alt}",
              file=sys.stderr)
        return alt
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="VisionMap Fase 4.1 — catálogo de toques nas diagonais")
    ap.add_argument("--m15", default=str(_ROOT / "dataset" / "XAUUSD_M15.csv"))
    ap.add_argument("--zonemap", default=str(
        Path(__file__).resolve().parent / "zones" / "zonemap_xuusd_aula.json"))
    ap.add_argument("--out", default=str(
        Path(__file__).resolve().parents[1] / "output" / "aula"))
    ap.add_argument("--since", default=None,
                    help="recorta M15 a partir desta data (YYYY-MM-DD); "
                         "use o mesmo --since do dataset p/ bar_index alinhado")
    ap.add_argument("--warmup", type=int, default=0,
                    help="descarta toques com âncora antes desta barra "
                         "(dataset usou 850)")
    ap.add_argument("--n-label", type=int, default=N_LABEL_BARS)
    ap.add_argument("--kinds", default=None,
                    help="csv de TOUCH_KINDS (default: diagonal); "
                         "ex.: diagonal,horizontal")
    ap.add_argument("--image", default=None,
                    help="imagem p/ o overlay (default: source do zonemap)")
    ap.add_argument("--no-overlay", action="store_true")
    args = ap.parse_args(argv)

    m15 = _load_ohlcv(args.m15)
    if args.since:
        cut = pd.Timestamp(args.since)
        m15 = m15[m15.index >= cut]
        if len(m15) < 1000:
            raise SystemExit(f"--since {args.since} deixa so {len(m15)} barras")

    from VisionMap.python.zone_sources import build_source

    if not args.zonemap or not Path(args.zonemap).exists():
        raise SystemExit("zonemap obrigatorio (grid_auto removido)")
    source = build_source(args.zonemap, m15)
    zm = json.loads(Path(args.zonemap).read_text(encoding="utf-8"))

    # x do overlay por ÍNDICE de barra: âncoras de tempo do mapa -> posição
    # no mesmo índice M15 usado aqui (bar_index do catálogo é deste índice).
    # Preferir `time_anchors` persistido no JSON (D2 do §8.10 — mapa
    # autossuficiente); dispatch do ref_levels fica como fallback p/ mapas
    # antigos sem a chave.
    from VisionMap.python.ref_levels import map_bar_shift, map_calibration

    anchors = zm.get("time_anchors") or map_calibration(zm.get("source", ""))[1]
    # offset índice (S3.4): JSON novo traz `time_anchors_bar_shift`; JSON
    # antigo cai no dispatch do ref_levels (mesmo resultado p/ o mesmo mapa).
    if zm.get("time_anchors_bar_shift") is None:
        bar_shift = map_bar_shift(zm.get("source", ""))
    else:
        bar_shift = int(zm["time_anchors_bar_shift"] or 0)
    fit = fit_x_by_bar(anchors, m15.index, bar_shift=bar_shift)
    if fit is None:
        print("fit x por bar_index INDISPONIVEL (ancoras fora do M15) -> "
              "fallback de relogio (marcador pode cair fora da vela)",
              file=sys.stderr)
    else:
        print(f"fit x = {fit.slope:.9f} * bar_index {fit.intercept:+.5f} "
              f"(resid max {fit.max_resid:.2f} px, {fit.n_anchors} anc., "
              f"bar_shift={bar_shift})", file=sys.stderr)

    rows = iter_touches(
        m15, source, n_label=args.n_label, warmup=args.warmup,
        kinds=parse_kinds(args.kinds),
    )
    csv_path = write_catalog(rows, args.out)

    labels = {LABEL_REJECT: 0, LABEL_BREAK: 0, LABEL_NONE: 0}
    direcoes = {"buy": 0, "sell": 0, "none": 0}
    zones: dict[str, int] = {}
    for r in rows:
        labels[r["label"]] = labels.get(r["label"], 0) + 1
        direcoes[r.get("direcao", "none")] = direcoes.get(r.get("direcao", "none"), 0) + 1
        zones[r["zone_id"]] = zones.get(r["zone_id"], 0) + 1
    total = len(rows) or 1
    print(f"toques: {len(rows)} em {len(zones)} linhas "
          f"({', '.join(f'{k}={v}' for k, v in sorted(zones.items()))})",
          file=sys.stderr)
    print("reacoes: " + " ".join(
        f"{k}={v} ({v / total:.1%})" for k, v in labels.items()), file=sys.stderr)
    print("direcao: " + " ".join(
        f"{k.upper()}={v} ({v / total:.1%})" for k, v in direcoes.items()),
        file=sys.stderr)
    lat = [r["latencia_bars"] for r in rows if r["latencia_bars"] is not None]
    if lat:
        print(f"latencia media: {np.mean(lat):.1f} barras "
              f"(mediana {int(np.median(lat))})", file=sys.stderr)
    print(f"catalogo: {csv_path}", file=sys.stderr)

    if not args.no_overlay:
        isz = zm.get("image_size") or {}
        if isz:
            w, h = int(isz["w"]), int(isz["h"])
            drawn = sum(
                touch_point(r, zm, fit, w, h) is not None for r in rows
            )
            print(f"overlay: {drawn}/{len(rows)} marcadores dentro do ROI",
                  file=sys.stderr)
        ov = write_overlay(zm, rows, args.out, image=args.image, fit=fit)
        print(f"overlay: {ov}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
