"""Overlay do histórico de ENTRADAS do backtest sobre o mapa (PNG).

Cada trade do `backtest_compare` vira um marcador no mesmo espaço da
imagem usado pelo `touch_audit` (x por índice de barra via
`fit_x_by_bar`; y pelo `price_scale` do zonemap) + uma linha fina da
entrada até a saída — para conferir visualmente se as entradas
(toque + reação na linha) caem EM CIMA das diagonais do mapa.

Marcador:
- cor = resultado liquido: verde `r_net>0`, vermelho `r_net<0`, cinza = 0;
- forma = direção: triângulo p/cima = BUY, p/baixo = SELL;
- preenchido = zona DIAGONAL, vazado = horizontal;
- rótulo `<zona>` só quando <= 40 trades (evita poluir a imagem).

Legenda (2 linhas): n/win/loss/netR + win-rate por tipo de zona
(diagonal x horizontal) — é o número que responde "está acertando
nas entradas em diagonais?".

Gerado automaticamente pelo `backtest_compare` (desliga com
`--no-overlay`); também dá para chamar `write_trades_overlay` direto.

Uso:
    from VisionMap.python.trade_overlay import write_trades_overlay
    write_trades_overlay(zm, trades, out_path, fit=fit, kinds=kinds)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.touch_audit import touch_point  # noqa: E402

WIN_COLOR = (0, 210, 0)        # BGR verde
LOSS_COLOR = (0, 0, 255)       # BGR vermelho
EVEN_COLOR = (170, 170, 170)   # BGR cinza (r_net == 0)

LABEL_MAX_TRADES = 40          # acima disso nao rotula zona por trade


def trade_color(r_net: float) -> tuple[int, int, int]:
    """Cor do marcador pelo resultado liquido do trade."""
    r = float(r_net or 0.0)
    if r > 0:
        return WIN_COLOR
    if r < 0:
        return LOSS_COLOR
    return EVEN_COLOR


def kind_stats(trades, kinds: dict[str, str] | None) -> dict[str, dict]:
    """`{kind: {"n", "wins", "net"}}` por tipo de zona (diagonal/horizontal)."""
    out: dict[str, dict] = {}
    for t in trades:
        k = (kinds or {}).get(getattr(t, "zone_id", ""), "?")
        s = out.setdefault(k, {"n": 0, "wins": 0, "net": 0.0})
        r = float(getattr(t, "r_net", 0.0) or 0.0)
        s["n"] += 1
        s["wins"] += 1 if r > 0 else 0
        s["net"] += r
    return out


def legend_lines(trades, kinds: dict[str, str] | None = None, *,
                 drawn: int | None = None, title: str = "") -> list[str]:
    """Linhas de texto da legenda (funcao pura — testavel sem cv2)."""
    n = len(trades)
    wins = sum(1 for t in trades if float(getattr(t, "r_net", 0.0) or 0.0) > 0)
    losses = sum(1 for t in trades if float(getattr(t, "r_net", 0.0) or 0.0) < 0)
    net = sum(float(getattr(t, "r_net", 0.0) or 0.0) for t in trades)
    be = n - wins - losses
    d = drawn if drawn is not None else n
    head = f"{title} | " if title else ""
    line1 = (
        f"{head}entradas={d}/{n} win={wins} loss={losses} be={be} "
        f"net={net:+.1f}R"
    )
    stats = kind_stats(trades, kinds)
    order = [k for k in ("diagonal", "horizontal") if k in stats]
    order += [k for k in sorted(stats) if k not in order]
    parts = []
    for k in order:
        s = stats[k]
        wr = (s["wins"] / s["n"]) if s["n"] else 0.0
        parts.append(f"{k}={s['n']} win={wr:.0%} net={s['net']:+.1f}R")
    line2 = (" | ".join(parts) + " | " if parts else "")
    line2 += "verde=win vermelho=loss | cheio=diagonal vazado=horiz"
    return [line1, line2]


def _marker(out: np.ndarray, x: float, y: float, direction: int,
            color: tuple[int, int, int], filled: bool) -> None:
    """Triangulo de entrada: p/cima = BUY, p/baixo = SELL."""
    import cv2

    cx, cy = int(round(x)), int(round(y))
    s = 6
    if int(direction) > 0:
        pts = np.array([[cx, cy - s], [cx - s, cy + s - 1],
                        [cx + s, cy + s - 1]], dtype=np.int32)
    else:
        pts = np.array([[cx, cy + s], [cx - s, cy - s + 1],
                        [cx + s, cy - s + 1]], dtype=np.int32)
    if filled:
        cv2.fillConvexPoly(out, pts, color)
    else:
        cv2.polylines(out, [pts], True, color, 2, cv2.LINE_AA)


def render_trades_overlay(zm: dict, img: np.ndarray, trades, *,
                          fit=None, kinds: dict[str, str] | None = None,
                          title: str = "") -> np.ndarray:
    """Copia da imagem marcando cada ENTRADA (triângulo) + linha ate a saida.

    `fit` = mapeamento x por índice de barra (`fit_x_by_bar` do
    `touch_audit`); sem fit, cai no fallback de relógio. Fora do ROI do
    gráfico o marcador NÃO é desenhado (mesma regra do touch_audit).

    `kinds` = `{zone_id: kind}` (diagonal/horizontal) — define o
    preenchimento do marcador e os win-rates da legenda.
    """
    import cv2

    out = img.copy()
    h, w = out.shape[:2]
    drawn = 0
    label_on = len(trades) <= LABEL_MAX_TRADES
    for t in trades:
        # fallback de relogio so existe com timestamp preenchido (Trade do
        # backtest); sem fit E sem timestamp nao ha como posicionar.
        ts = getattr(t, "entry_time", "") or None
        if fit is None and not ts:
            continue
        pt = touch_point(
            {"bar_index": int(t.entry_bar), "zone_price": float(t.entry),
             "timestamp": ts},
            zm, fit, w, h,
        )
        if pt is None:
            continue
        x, y = pt
        color = trade_color(getattr(t, "r_net", 0.0))
        ts_x = getattr(t, "exit_time", "") or None
        ex = None
        if fit is not None or ts_x:
            ex = touch_point(
                {"bar_index": int(t.exit_bar),
                 "zone_price": float(t.exit_price), "timestamp": ts_x},
                zm, fit, w, h,
            )
        if ex is not None:
            cv2.line(out, (int(round(x)), int(round(y))),
                     (int(round(ex[0])), int(round(ex[1]))),
                     color, 1, cv2.LINE_AA)
        kind = (kinds or {}).get(getattr(t, "zone_id", ""), "")
        filled = kinds is None or kind == "diagonal"
        _marker(out, x, y, int(getattr(t, "direction", 1)), color, filled)
        if label_on:
            cv2.putText(out, str(getattr(t, "zone_id", "")),
                        (int(round(x)) + 7, int(round(y)) - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.35, color, 1,
                        cv2.LINE_AA)
        drawn += 1

    lines = legend_lines(trades, kinds, drawn=drawn, title=title)
    font, scale, thick = cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
    sizes = [cv2.getTextSize(ln, font, scale, thick)[0] for ln in lines]
    tw = max(s for s, _ in sizes) if sizes else 0
    y0 = 6
    box_h = 10 + sum(lh + 6 for _lw, lh in sizes)
    cv2.rectangle(out, (4, 4), (tw + 14, box_h), (0, 0, 0), -1)
    for ln, (lw, lh) in zip(lines, sizes):
        cv2.putText(out, ln, (10, y0 + lh), font, scale, (255, 255, 255),
                    thick, cv2.LINE_AA)
        y0 += lh + 6
    return out


def write_trades_overlay(zm: dict, trades, out_path, *,
                         image: str | None = None, fit=None,
                         kinds: dict[str, str] | None = None,
                         title: str = "") -> Path | None:
    """Grava o PNG do histórico de entradas; None se a imagem nao existir.

    Mesmo tratamento de arquivo travado do `touch_audit.write_overlay`
    (Windows com o visualizador aberto -> grava `<stem>_NOVO.png`).
    """
    import cv2

    from VisionMap.python.axis_calibration import imread_u

    src = image or zm.get("source")
    if not src:
        return None
    img_path = Path(src)
    if not img_path.is_absolute():
        img_path = _ROOT / img_path
    if not img_path.exists():
        print(f"overlay entradas pulado: imagem nao encontrada {img_path}",
              file=sys.stderr)
        return None
    img = imread_u(img_path)
    out = render_trades_overlay(zm, img, trades, fit=fit, kinds=kinds,
                                title=title)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".png", out)
    if not ok:
        raise ValueError(f"nao foi possivel codificar o overlay: {out_path}")
    try:
        buf.tofile(str(out_path))
    except OSError:
        alt = out_path.with_name(out_path.stem + "_NOVO.png")
        buf.tofile(str(alt))
        print(f"overlay entradas: {out_path} travado -> {alt}",
              file=sys.stderr)
        return alt
    return out_path
