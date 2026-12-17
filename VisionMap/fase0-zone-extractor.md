# FASE 0 — Extrator de zonas por visão

> **Objetivo:** PNG (mapa desenhado) → `ZoneMap` JSON validado, sem alucinação.
> **Decisões:** D1 (visão clássica), D2 (gate REF_LEVELS), D8 (só opencv-python).
> **Código:** `VisionMap/python/zone_extractor.py` + `VisionMap/python/tests/test_zone_extractor.py`

---

## 1. Inputs aceitos

| Fonte | Exemplo | Calibração preço↔pixel |
|---|---|---|
| PNGs manuais (ground truth) | `magic/mapa até 21 dez.png`, `magic/bigmap até 2030.png`, `magic/mapa estudi de reacao a linhas.png` | OCR eixo direito + eixo inferior |
| Screenshot MT5 | `ChartScreenShot()` (função nativa MQL5) | Propriedades do gráfico (preço min/max da janela) — **não precisa OCR** |
| Screenshot web | Playwright (TradingView/Exness) — Fase 4 | OCR eixo (TradingView tem labels de preço nítidos) |

## 2. Output: `ZoneMap` JSON

Contrato completo em `architecture/data-contracts.md`. Resumo:

```json
{
  "source": "magic/mapa até 21 dez.png",
  "image_size": {"w": 1920, "h": 1080},
  "price_scale": {"min": 3430.0, "max": 3860.0},
  "time_range": {"start": "2026-11-25", "end": "2026-12-21"},
  "horizontals": [{"price": 3641.01, "pixel_y": 512, "support_px": 1800, "confidence": 0.95}],
  "verticals":   [{"time": "2026-12-09", "pixel_x": 1024, "confidence": 0.9}],
  "diagonals":   [{"anchor": "top", "from": {"x":0,"y":0}, "to": {"x":1920,"y":1080},
                   "ratio": 1.0, "angle_deg": 45.0, "support_px": 900, "confidence": 0.88}],
  "zones":       [{"x1": 1400, "x2": 1450, "color": "pink", "time_start": "...", "time_end": "..."}],
  "validation":  {"ref_levels_matched": 26, "ref_levels_total": 26, "passed": true}
}
```

## 3. Pipeline passo-a-passo

### Passo 1 — Pré-processamento
1. `cv2.imread` → grayscale
2. Threshold binário (linhas pretas sobre fundo claro): `cv2.threshold(THRESH_BINARY_INV)`
3. Separar **camadas** por cor:
   - Linhas pretas (grid) → binário
   - Zonas rosadas → HSV range (`cv2.inRange` para vermelho/rosa)
   - Labels do eixo (caixas pretas com texto branco à direita) → região x > 85% width

### Passo 2 — Detecção de linhas (anti-alucinação: D1)
1. `cv2.HoughLinesP(minLineLength=50, maxLineGap=10)` → segmentos
2. **Ou** `cv2.ximgproc.LineSegmentDetector` (LSD) se Hough fragmentar demais
3. Fusão de segmentos colineares:
   - Agrupar por ângulo (tolerância ±2°)
   - Se dois segmentos colineares com gap < 30px → unir em linha completa
4. Classificar cada linha completa:
   - `|slope| < 0.02` → **horizontal**
   - `|slope| > 50` (≈ vertical) → **vertical**
   - caso contrária → **diagonal**

### Passo 3 — Calibração de eixos (pixel → preço/tempo)
**Caminho A (MT5 screenshot):** receber do chamador `price_min, price_max, time_start, time_end`
(janela visível) → linear map y→price, x→time. Sem OCR.

**Caminho B (PNG manual / TradingView):**
1. Recortar faixa do eixo de preços (edge direito, ~10% width)
2. Detectar caixas pretas (labels) → contornos → centroides y
3. OCR cada caixa (tesseract, se instalado) → número
4. Ajuste linear: `price = a*y + b` via least squares nos labels
5. **Fallback sem OCR:** usar `REF_LEVELS` já transcritos + posições y das caixas
   (os labels são posicionados no y do preço — sem ler o texto, sabemos que são os REF_LEVELS
   ordenados). *É por isso que o Tesseract é opcional.*

**Eixo temporal (inferior):** mesma lógica com labels de data (ou âncoras conhecidas
start/end do mapa).

### Passo 4 — Classificação de diagonais (fan)
1. Diagonais vêm em pares espelhados a partir dos cantos (âncoras top/bot)
2. Agrupar por âncora de origem
3. Calcular razão = slope_normalizado (Gann: 4x1=0.25, 2x1=0.5, 1x1=1.0, 1x2=2.0, 1x4=4.0)
   - slope em pixel→price/tempo: `ratio = (dPrice/dTime) / price_step * time_step`
   - aproximar para a razão Gann mais próxima; se distância > 20% → manter valor
     cru mas marcar `ratio_estimated: true`
4. âncoras esperadas: canto superior-esquerdo/direito (top), inferior (bot)

### Passo 5 — Zonas rosadas
1. `cv2.inRange` HSV para vermelho/rosa (as bandas verticais do mapa)
2. Contornos → retângulos → filtrar por aspect ratio (alto e fino = banda de tempo)
3. Converter x-range → time-range via calibração

### Passo 6 — GATE anti-alucinação (D2) — OBRIGATÓRIO
```
para cada horizontal candidata:
  1. support_px ≥ 50% da largura da imagem (linha atravessa quase tudo)
     → senão: DESCARTAR
  2. match com REF_LEVELS: |price - ref| ≤ 0.5 * price_step
     → match em ≥ 70% dos REF_LEVELS esperados para o mapa de referência
     → senão: marcar validation.passed=false e NÃO publicar ZoneMap como válido

para cada diagonal:
  1. support_px ≥ 30% da diagonal esperada
  2. slope dentro das razões Gann (±20%) OU ratio_estimated
  3. originate de âncora válida (canto)

para cada zona:
  1. cor no range rosa/vermelho confirmada
  2. largura < 10% da imagem (banda, não mancha)
```
**Regra de ouro:** dúvida → descarta. Melhor perder zona do que inventar.

## 4. Validação com os REF_LEVELS (ground truth)

Fonte: `PythonAI/tests/test_gann_map.py:13-19` — 26 níveis transcritos à mão de
`magic/mapa até 21 dez.png`.

Teste principal:
```python
def test_extractor_matches_ref_levels():
    zm = extract_zones("magic/mapa até 21 dez.png")
    matched = match(zm.horizontals, REF_LEVELS, tol=0.5*STEP)
    assert len(matched) >= int(0.9 * len(REF_LEVELS))   # ≥90% dos 26
    assert zm.validation.passed
```

## 5. Testes (`pytest`)

| Teste | O que garante |
|---|---|
| `test_hough_detects_synthetic_lines` | imagem sintética com 5 linhas conhecidas → 5 detectadas |
| `test_no_ghost_lines` | imagem só com 3 linhas → output nunca > 3 |
| `test_horizontal_classification` | slope zero → classifica horizontal |
| `test_diagonal_ratio_gann` | linha 45° → ratio ≈ 1.0 |
| `test_extractor_matches_ref_levels` | gate principal (acima) |
| `test_zone_color_detection` | retângulo rosa sintético → detectado |
| `test_pixel_to_price_roundtrip` | price→pixel→price idêntico |
| `test_validation_fails_on_empty_image` | imagem em branco → passed=false, sem linhas |

## 6. Arquivos a criar

```
VisionMap/
├── python/
│   ├── __init__.py
│   ├── zone_extractor.py        # pipeline completo (cv2)
│   ├── axis_calibration.py      # pixel↔price/tempo (OCR + fallback REF_LEVELS)
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py          # fixtures: imagens sintéticas
│       └── test_zone_extractor.py
```

## 7. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| OCR impreciso no eixo | fallback REF_LEVELS sem OCR (Passo 3, Caminho B) |
| Imagem baixa resolução → linhas fragmentadas | Hough com maxLineGap adaptativo; fusão colinear |
| Zonas rosadas com cor variada | range HSV amplo + validação geométrica |
| Fan de diagonais incompleto (mapa parcial) | não exigir 10 diagonais; validar só as presentes |
| PNG com anotações extras (setas, texto) | filtrar por geometria (linhas = comprimento + linearidade) |

## 8. Critério de "pronto" (copiar de PLAN-MASTER)

- [ ] Extrai ≥90% dos 26 REF_LEVELS de `magic/mapa até 21 dez.png`
- [ ] Detecta diagonais com ângulo consistente, zero linhas fantasma
- [ ] Detecta zonas rosadas
- [ ] pytest verde
- [ ] `validation.passed` só true quando gate passa
