# data-contracts — Contratos de dados (VisionMap)

> Schemas canônicos. Python gera, MQL5 consome (ou vice-versa).
> Mudança de schema = atualizar ESTE arquivo + testes de contrato.

---

## 1. ZoneMap JSON (Fase 0 → resto do sistema)

```json
{
  "$schema": "visionmap.zonemap.v1",
  "version": 1,
  "source": "magic/mapa até 21 dez.png",
  "created_at": "2026-12-16T12:00:00Z",
  "image_size": {"w": 1322, "h": 699},
  "roi": {"x0": 1, "y0": 1, "x1": 1245, "y1": 678},
  "chart_center": {"pixel_x": 520.0, "left": "passado",
                   "right": "futuro", "vertical": "V8"},
  "price_scale": {"min": 3428.34, "max": 3865.54, "step": 17.208,
                  "y_top": 1, "y_bottom": 678,
                  "a": -0.64578, "b": 3866.1833},
  "time_range": {"start": "2026-11-25T00:00:00Z", "end": "2026-12-21T00:00:00Z"},
  "time_scale": {"start": "2026-11-25T00:00:00Z", "end": "2026-12-21T00:00:00Z",
                 "x_left": 1, "x_right": 1245,
                 "step_px": 49.5, "step_bars": 99.3},

  "horizontals": [
    {"id": "H0", "price": 3641.01, "pixel_y": 512,
     "support_px": 1800, "confidence": 0.95}
  ],

  "verticals": [
    {"id": "V0", "time": "2026-12-09T00:00:00Z",
     "pixel_x": 1024, "confidence": 0.90}
  ],

  "diagonals": [
    {"id": "D0", "anchor": "top",
     "from": {"x": 0, "y": 0}, "to": {"x": 1920, "y": 900},
     "ratio": 1.0, "ratio_estimated": false, "angle_deg": 45.0,
     "support_px": 900, "confidence": 0.88}
  ],

  "zones": [
    {"id": "Z0", "kind": "time_band",
     "x1": 1400, "x2": 1450, "color": "pink",
     "time_start": "2026-12-14T00:00:00Z", "time_end": "2026-12-16T00:00:00Z"}
  ],

  "nodes": [
    {"id": "N0", "pixel_x": 612.5, "pixel_y": 340.0,
     "price": 3641.01, "time": "2026-12-09T13:45:00Z",
     "lines": ["D0", "H3"], "kinds": ["D", "H"]}
  ],

  "validation": {
    "ref_levels_matched": 26,
    "ref_levels_total": 26,
    "match_rate": 1.0,
    "passed": true,
    "discarded_candidates": 3
  }
}
```

**Regras:**
- `validation.passed == false` → consumidor **ignora** o ZoneMap (usa fallback grid_auto)
- `confidence` ∈ [0,1]; horizontais com `support_px < 50% width` nunca entram (gate D2)
- `id` estável entre extrações do mesmo source (para scoreboard)
- Diagonal: preço na barra `b` = interpolação `from→to` em coordenadas preço/tempo
  (fórmula atual: `map.py:150-154`)
- **Sem calibração → `null`, nunca chute:** se não houve fit de preço, `price_scale`
  é `null` e todo `horizontals[].price` é `null`; se não houve âncoras de tempo,
  `time_range` e `time_scale` são `null` e `verticals[].time`,
  `zones[].time_start`/`time_end` são `null`. O item continua válido em
  coordenadas de pixel (`pixel_y`/`pixel_x`/`x1`/`x2`)
- **`nodes[]` = nós do mapa** (cruzamentos envolvendo ≥1 diagonal: DxD/DxH/DxV;
  HxV fica de fora), gerados por `zone_extractor.add_nodes` (dedup 4 px).
  Cada nó tem `id` (`N0`…), `pixel_x/y`, `lines`/`kinds` (ids e tipos das
  linhas que se cruzam) e, **só quando há calibração**, `price`
  (`price_scale.a/b`) e `time` (`time_scale`, ISO Z); sem calibração os dois
  são `null` (mesma regra "sem calibração → null, nunca chute"). Consumidor:
  `ZoneMapSource.node_prices_at(i)` — causal no tempo, nó só vale a partir da
  própria barra (`time <= barra`; nó sem time vale desde o início) → feature
  `node_dist_atr`
- `price_scale.a/b` = `price = a*y + b` (a < 0); `y_top`/`y_bottom` = limites do ROI
- `time_scale` = ajuste linear `x → timestamp`; `step_px` = gap mediano entre
  verticais; `step_bars` = barras M15 por esse step (`step_px/(x_right-x_left) ×
  span / bar_seconds`)
- `chart_center.pixel_x` = eixo PASSADO|FUTURO: cruzamento das diagonais
  principais (a mais longa de cada inclinação). Se o cruzamento cair a ≤ 8 px
  de uma `verticals[].pixel_x`, adota a linha dela e registra o id em
  `chart_center.vertical` (ex.: `V8`); sem par de diagonais utilizável, fallback
  no meio do ROI (`(x0+x1)/2`, `vertical: null`). Consumidor: a linha amarela
  do overlay (`render_overlay` lê `chart_center.pixel_x`, não `(x0+x1)/2`)

---

## 2. Dataset features (Fase 1 → Fase 2)

CSV `zone_dataset_*.colunas` — ordem **importa** (contrato do modelo):

| # | coluna | tipo | nota |
|---|---|---|---|
| — | `timestamp` | ISO8601 | âncora temporal |
| — | `bar_index` | int | índice da barra M15 |
| — | `zone_id` | str | id estável |
| — | `zone_kind` | cat | `horizontal`/`diagonal`/`vertical` |
| — | `zone_price` | float | preço da zona (diagonal: preço na barra) |
| 1 | `dist_atr` | float | (price − zone)/ATR14, com sinal |
| 2 | `dist_step` | float | distância em price_step |
| 3 | `dir_to_zone` | int | +1 zona acima / −1 abaixo |
| 4 | `touch_count_200` | int | toques (tol 0.25·ATR) últimas 200 |
| 5 | `touch_count_50` | int | idem 50 |
| 6 | `bars_since_touch` | int | desde último toque; ∞ = 9999 |
| 7 | `touch_rejected_before` | float | fração de toques prévios → REJECT |
| 8 | `touch_broken_before` | float | fração → BREAK |
| 9 | `h1_bias` | int | −1/0/+1 |
| 10 | `session` | cat | `asia`/`london`/`ny` |
| 11 | `hour` | int | 0-23 UTC |
| 12 | `atr14` | float | volatilidade |
| 13 | `vol_ratio` | float | volume/barra ÷ média20 (ou NaN) |
| 14 | `bar_range_atr` | float | (H−L)/ATR |
| 15 | `confluence_count` | int | linhas em 0.25·ATR |
| 16 | `nearest_line_dist` | float | /ATR |
| 17 | `diagonal_nearby` | 0/1 | < 0.5·ATR |
| 18 | `angle_ratio` | float | razão Gann mais próxima; NaN se nenhuma |
| 19 | `ema9_21_state` | int | −1/0/+1 |
| 20 | `swing_high_dist` | float | /ATR |
| 21 | `swing_low_dist` | float | /ATR |
| 22 | `in_range` | 0/1 | range 20 barras |
| 23 | `node_dist_atr` | float | (close − nó mais próximo)/ATR14, com sinal; causal no tempo (nó `time <= barra`); NaN sem nó elegível/sem ATR |
| 24 | `touch_h_200` | int | barras das últimas 200 (≥ `range_lo`) que tocaram qualquer H (tol 0.25·ATR); por barra, 1 toque multiplo conta 1 |
| 25 | `touch_d_200` | int | idem para diagonais |
| — | `label` | cat | `REJECT`/`BREAK`/`NONE` |
| — | `label_event_bar` | int | barra do evento (auditoria) |
| — | `source` | cat | `zonemap`/`grid_auto` |

**`dataset_manifest.json`:**
```json
{
  "schema": "visionmap.dataset.v1",
  "period": {"start": "...", "end": "..."},
  "rows": 512345,
  "label_distribution": {"REJECT": 0.22, "BREAK": 0.18, "NONE": 0.60},
  "zonemap_version": "...",
  "feature_columns": ["dist_atr", "..."],
  "created_at": "..."
}
```

---

## 3. Modelo artifact (Fase 2 → Fase 3)

### `artifacts/zone_model_v{n}.meta.json`
```json
{
  "schema": "visionmap.model.v2",
  "version": 2,
  "algorithm": "lightgbm",
  "task": "binary_reject_vs_none",
  "classes": ["NONE", "REJECT"],
  "excluded_label": "BREAK",
  "feature_columns": ["dist_atr", "..."],
  "feature_order": "exact_as_dataset",
  "train_period": {"start": "...", "end": "..."},
  "split": {"min_train_months": 6, "label_horizon_bars": 40, "embargo_bars": 41},
  "metrics": {
    "accuracy": 0.736, "baseline": 0.561,
    "f1": {"REJECT": 0.681, "NONE": 0.775},
    "walkforward_folds": 7,
    "gate_pass": true,
    "ece_raw_mean": 0.030, "ece_calibrated_mean": 0.033
  },
  "calibration": {"method": "none", "reason": "within_threshold"},
  "score_min_recommended": 0.38,
  "threshold_sweep": [{"threshold": 0.30, "precision": 0.598,
                        "recall": 0.831, "f1_reject": 0.696,
                        "n_predicted": 61672, "approve_rate": 0.41}],
  "zonemap_schema_version": 1,
  "created_at": "..."
}
```

**Calibração (P1.3):** `calibration.method ∈ none|platt|isotonic` — fit SÓ na
fatia `tr_val` do treino (nunca no teste); `score_one` aplica
`meta["calibration"]` ao `p_reject` bruto (`none`/ausente = identidade).
`score_min_recommended` é a varredura OOF do `InpAIScoreMin` (freeze;
input do MQL5 só muda por decisão humana).

### `artifacts/latest.json`
```json
{"active": "zone_model_v2", "promoted_at": "...", "previous": "zone_model_v1"}
```

**Regra:** Fase 3 carrega APENAS via `latest.json`. Trocar `latest` = rollback/promoção.

---

## 4. API `POST /ai/score` (Fase 3)

### Request
```json
{
  "$schema": "visionmap.score_request.v1",
  "symbol": "XAUUSD",
  "timeframe": "M15",
  "bar_time": "2026-12-16T12:00:00Z",
  "price": 3696.30,
  "atr14": 12.5,
  "zones": [
    {"id": "H12", "kind": "horizontal", "price": 3641.01},
    {"id": "D3",  "kind": "diagonal",   "price_at_bar": 3655.20, "ratio": 1.0}
  ],
  "model": "latest"
}
```

*Nota:* features são calculadas **no servidor** (Opção A — `fase3-live-mt5.md` §3)
usando `feature_builder.py` + histórico via `mt5_client`. O EA manda o snapshot;
o servidor monta as 25 features na ordem do `feature_columns`.

**Semântica de `bar_time` (contrato fechado 2026-12-19, fix lookahead):** é o
open da **barra em formação** (EA: `iTime(M15,0)`). O servidor resolve a
**última barra FECHADA estritamente antes** de `bar_time`
(`resolve_closed_index`: `searchsorted(side="left")-1`, ou seja `open < bar_time`).
Nunca pontua a própria barra de `bar_time` — isso elimina lookahead no tester
(onde a "formando" já existe fechada no histórico real) e é idêntico ao vivo
(frame sem a formando). Para pontuar uma barra fechada específica de open `t`,
passe `bar_time = t + timeframe`.

### Response `200`
```json
{
  "$schema": "visionmap.score_response.v2",
  "model_version": "2",
  "latency_ms": 12,
  "decisions": [
    {
      "zone_id": "H12",
      "pred": "REJECT",
      "p_reject": 0.71, "p_break": null, "p_none": 0.29,
      "score_setup": 0.71,
      "approve": true
    }
  ],
  "global": {"approve": true, "best_score": 0.71}
}
```

**Semântica:**
- `visionmap.score_response.v2` é o contrato binário: `BREAK` está fora do alvo; `p_break` é sempre `null` e `p_reject + p_none = 1`
- `score_setup` = `p_reject` quando a zona apoia a direção candidata; caso contrário a decisão não aprova, mesmo que `p_none` seja alto
- `approve` na resposta é recomendação com limiar padrão 0.5; a autoridade final é `score_setup >= InpAIScoreMin` no EA
- `global.approve` = `any(decision.approve)`; `global.best_score` = `max(decision.score_setup)`; sem decisões, `approve=false`

### Erros
| HTTP | corpo | EA faz |
|---|---|---|
| `422` | validation error | log + fallback stub |
| `503` | `{"detail":"model_not_loaded"}` | fallback stub |
| timeout (>500ms) | — | fallback stub + `EVENT_AI_FALLBACK` |

---

## 5. Scoreboard `zone_scores` (Fase 2/3)

```sql
-- migration: PythonAI/db/migrations/0002_zone_scores.sql
CREATE TABLE zone_scores (
  id            BIGSERIAL PRIMARY KEY,
  ts            TIMESTAMPTZ NOT NULL,
  symbol        TEXT NOT NULL,
  zone_id       TEXT NOT NULL,
  zone_kind     TEXT NOT NULL,
  zone_price    DOUBLE PRECISION,
  model_version TEXT NOT NULL,
  features_hash TEXT,
  p_reject      DOUBLE PRECISION,
  p_break       DOUBLE PRECISION,
  p_none        DOUBLE PRECISION,
  action        TEXT,              -- approve/reject
  outcome       TEXT,              -- preenchido depois: REJECT/BREAK/NONE
  outcome_bar   BIGINT,
  correct       BOOLEAN
);
CREATE INDEX idx_zone_scores_ts ON zone_scores(ts DESC);
CREATE INDEX idx_zone_scores_zone ON zone_scores(zone_id, ts DESC);
```

Espelha o padrão de `0001_gann_scoreboard.sql`.

---

## 6. Eventos de log (EA → Python)

Extraídos dos eventos já usados pelo FileLogger/DBLogger:

| Evento | Quando | Payload extra |
|---|---|---|
| `EVENT_AI_SCORE` | score recebido | zone_id, pred, p_*, model_ver |
| `EVENT_AI_REJECTED` | `Approve()==false` | signal resumo, score |
| `EVENT_AI_FALLBACK` | timeout/erro → stub | erro, latency |
| `EVENT_ORDER_PLACED` | já existe (`Quan5.mq5:1238`) | + `ai_score` field |

---

## 7. Versionamento

- Todo schema tem `$schema` com `.v{n}`
- Breaking change → incrementa `v`, atualiza este doc + testes de contrato
- `visionmap.score_response.v2` substitui a v1 por ser binária (`BREAK` fora do alvo)
- Consumidor rejeita versão maior desconhecida (fail safe)
- Testes de contrato: `VisionMap/python/tests/test_contracts.py` valida exemplos
  deste arquivo contra `VisionMap/python/schemas.py`

---

## 8. Modelos Pydantic (fonte de verdade do código)

Implementado em `VisionMap/python/schemas.py`:
```python
class Zone(BaseModel): ...
class ZoneMap(BaseModel): ...
class ScoreRequest(BaseModel): ...
class Decision(BaseModel): ...
class GlobalDecision(BaseModel): ...
class ScoreResponse(BaseModel): ...
class ScoreEvent(BaseModel): ...
```
FastAPI usa estes modelos automaticamente (validação 422 grátis).
MQL5 serializa JSON manualmente seguindo EXATAMENTE este doc
(padrão já usado em `MiniJson.mqh` / `BuildStatusJson()`).
