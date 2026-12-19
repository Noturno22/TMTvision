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

Decisão de catálogo: **toque = episódio** — barras consecutivas em contato com
a mesma diagonal contam como UM toque (ancorado na 1ª barra do contato); uma
visita de 5 barras é o "1º toque", não 5. `bars_in_touch` guarda o comprimento.

O label é o MESMO do dataset (`resolve_label`, N=40, âncora na barra do toque,
olha i+1..i+N): ferramenta de TREINO/auditoria — em produção o label não
existe. âncoras com janela de label incompleta (i > n-1-N) são descartadas
(mesmo gate do walker).

Saída (default): `VisionMap/output/aula/touch_catalog.csv` + overlay da imagem
da aula marcando cada toque (cor = reação). O x do overlay usa o `time_scale`
do zonemap (fit linear de relógio de parede — mesmo resíduo conhecido do
zonemap, ±22h no meio da janela; pontas corretas).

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
    "lado", "n_toque_na_zona", "bars_in_touch", "touch_end_bar",
    "label", "direcao", "label_event_bar", "latencia_bars", "reaction_atr",
    "atr14", "source",
]

# Cor do marcador = DIRECAO do trade (verde buy / vermelho sell / cinza sem
# sinal); a REACAO (reject/break/toque) vai na FORMA do marcador.
DIRECAO_COLORS = {                # BGR p/ cv2
    "buy": (0, 200, 0),           # verde
    "sell": (0, 0, 255),          # vermelho
    "none": (170, 170, 170),      # cinza - toque puro, nada confirmou
}


def touch_xy(ts_ns: float, price: float, zm: dict) -> tuple[float, float]:
    """(x, y) de preço+tempo no espaço da imagem via scales do zonemap.

    `ts_ns` em nanossegundos (Timestamp.value — dígitos de relógio de parede,
    convenção do repo); `time_scale.start/end` também em ns (aware UTC ==
    naive com mesmos dígitos, ver zone_sources._naive_ts).
    """
    ts = zm["time_scale"]
    ps = zm["price_scale"]
    t_left = pd.Timestamp(ts["start"]).value
    t_right = pd.Timestamp(ts["end"]).value
    frac = (float(ts_ns) - t_left) / (t_right - t_left)
    x = float(ts["x_left"]) + frac * (float(ts["x_right"]) - float(ts["x_left"]))
    y = (float(price) - float(ps["b"])) / float(ps["a"])
    return x, y


def iter_touches(
    m15: pd.DataFrame,
    source,
    *,
    n_label: int = N_LABEL_BARS,
    warmup: int = 0,
):
    """Gera uma linha por episódio de toque em DIAGONAL (ordem de âncora).

    Episódio = sequência maximal de barras consecutivas em contato com a mesma
    diagonal; zona saindo do range do mapa encerra o episódio. Só episódios
    com `warmup <= âncora <= n-1-n_label` (janela de label completa).
    """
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
        rows.append({
            "timestamp": times[anchor].isoformat(),
            "bar_index": anchor,
            "zone_id": zid,
            "zone_kind": z.kind,
            "zone_price": pz,
            "close": float(close[anchor]),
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
            "source": z.source,
        })

    for i in range(n):
        dz = {
            z.id: z for z in source.zones_at(i) if z.kind == "diagonal"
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


def render_touch_overlay(zm: dict, img: np.ndarray, rows: list[dict]) -> np.ndarray:
    """Copia da imagem marcando cada toque na LINHA exata.

    Cor = direcao do trade: verde BUY, vermelho SELL, cinza toque puro.
    Forma = reacao: cheio=REJECT, X=BREAK, vazado=NONE (toque sem desfecho).
    Rotulo `<zona>#<nº do toque>` + legenda de contagens.
    """
    import cv2

    out = img.copy()
    h, w = out.shape[:2]
    counts = {"buy": 0, "sell": 0, "none": 0}
    for r in rows:
        x, y = touch_xy(
            pd.Timestamp(r["timestamp"]).value, r["zone_price"], zm
        )
        if not (0 <= x < w and 0 <= y < h):
            continue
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
    legend = (f"toques={len(rows)} BUY={counts['buy']} SELL={counts['sell']} "
              f"toque={counts['none']} | cheio=reject X=break vazado=toque puro")
    (tw, th), _ = cv2.getTextSize(legend, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    cv2.rectangle(out, (4, 4), (tw + 14, th + 16), (0, 0, 0), -1)
    cv2.putText(out, legend, (10, th + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                (255, 255, 255), 1, cv2.LINE_AA)
    return out


def write_overlay(zm: dict, rows: list[dict], out_dir, image: str | None = None) -> Path | None:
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
    out = render_touch_overlay(zm, img, rows)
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

    rows = iter_touches(
        m15, source, n_label=args.n_label, warmup=args.warmup,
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
    print(f"toques: {len(rows)} em {len(zones)} diagonais "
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
        ov = write_overlay(zm, rows, args.out, image=args.image)
        print(f"overlay: {ov}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
