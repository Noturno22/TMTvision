# FASE 1 — Walker + features (1º entregável)

> **Objetivo:** percorrer o histórico barra-a-barra, montar features por zona×barra,
> gerar labels, emitir dataset e rodar backtest comparativo.
> **Decisões:** D4 (walker primeiro), D5 (Python fonte de verdade), D6 (ZoneMap vs grid),
> D7 (labels REJECT/BREAK/NONE), D8 (nenhuma instalação nova).
> **Código:** `VisionMap/python/zone_walker.py`, `feature_builder.py`

---

## 1. Contrato no-look-ahead (OBRIGATÓRIO)

Herdado do padrão do repo (`map.py:201`, `GannStrategyEngine.mqh`):

1. Barra `i` só é avaliada **depois de fechada** (`gmap.last_pos == i` no padrão atual)
2. Features da barra `i` usam **apenas** barras `≤ i`
3. Label da barra `i` olha barras `i+1 .. i+N` — **só para treino**; em produção o
   label não existe (é o que o modelo prevê)
4. Walker nunca "pula para frente" e usa o futuro em features

**Teste que garante:** inserir uma anomalia futura (ex: preço ×100 na barra i+50)
→ features da barra i não mudam.

## 2. Fontes de dados

| Dado | Fonte | Como |
|---|---|---|
| OHLCV M15 | MT5 | `PythonAI/api/mt5_client.py::copy_rates` (já existe) |
| OHLCV H1 (bias) | MT5 | idem, timeframe H1 |
| ZoneMap | Fase 0 | `ZoneMap` JSON |
| Fallback de zonas | grid automático | port de `GannMap.mqh`/`map.py` (25H+10D) — D6 |

**Período:** ≥ 6 meses de M15 (ideal 12) para dataset com volume.

## 3. O walker

```python
# Visão geral de zone_walker.py
for bar i in history:                    # M15, fechadas
    zones = active_zones(i)              # ZoneMap ou grid; só zonas ainda relevantes
    for z in zones:
        feats = build_features(z, i, history)      # ≤ i apenas
        if labeling_mode:
            label = resolve_label(z, i, history, N=20)   # i+1..i+N
        emit(z, i, feats, label)
```

**Zonas "ativas" na barra i:**
- Horizontais: sempre relevantes (estáticas)
- Diagonais: preço da diagonal na barra i (fórmula já existe em `map.py:150-154`)
- Verticais/zonas de tempo: relevantes quando i está dentro do range da banda

**Custo:** ~25-40 zonas × 6 meses M15 (~17k barras) ≈ 400-700k linhas de dataset —
gerenciável em pandas.

## 4. Features (por zona×barra) — detalhamento

### 4.1 Features da distância (núcleo)
| Feature | Definição |
|---|---|
| `dist_atr` | `(price - zone_price) / atr14` — normalizada, **sinal** importa (acima/abaixo) |
| `dist_step` | distância em unidade de price_step do grid |
| `zone_kind` | one-hot: horizontal / diagonal / vertical |
| `dir_to_zone` | +1 se zona acima do preço, −1 se abaixo (zona alvo próxima) |

### 4.2 Features de histórico de toques
| Feature | Definição |
|---|---|
| `touch_count_200` | nº de barras das últimas 200 onde low/high tocou a zona (tol = 0.25·ATR) |
| `touch_count_50` | idem nas últimas 50 |
| `bars_since_touch` | barras desde o último toque (∞ se nunca) |
| `touch_rejected_before` | fração dos toques anteriores que viraram REJECT (retro-causal, label antigo) |
| `touch_broken_before` | fração que virou BREAK |

### 4.3 Features de contexto de mercado
| Feature | Definição |
|---|---|
| `h1_bias` | −1/0/+1 — SMA21/210 H1 (mesmo cálculo de `engine.py::compute_bias_series`) |
| `session` | one-hot: Ásia / Londres / NY (horário da barra) |
| `hour` | hora UTC da barra |
| `atr14` | ATR atual (regime de volatilidade) |
| `vol_ratio` | volume da barra / média 20 (se disponível; MT5 ticks) |
| `bar_range_atr` | (high-low)/ATR — tamanho da barra |

### 4.4 Features de confluência / mapa
| Feature | Definição |
|---|---|
| `confluence_count` | nº de linhas do mapa dentro de 0.25·ATR do preço (port de `map.py:196-199`) |
| `nearest_line_dist` | distância à linha mais próxima (qualquer) / ATR |
| `diagonal_nearby` | 1 se há diagonal a < 0.5·ATR, senão 0 |
| `angle_ratio` | razão Gann da diagonal mais próxima (se houver) |

### 4.5 Features de tendência / estrutura
| Feature | Definição |
|---|---|
| `ema9_21_state` | −1/0/+1 cruzamento recente (padrão do boom) |
| `swing_high_dist` | distância ao swing high mais recente / ATR |
| `swing_low_dist` | idem para low |
| `in_range` | 1 se preço dentro de range de 20 barras (StructureContext-like) |

**Total esperado:** ~25-30 features. Começar com as 4.1-4.3 (essenciais), adicionar
4.4-4.5 se baseline fraco.

## 5. Labels (D7) — detalhamento

Horizonte `N = 20` barras M15 (default, ajustável).

Seja `tol = 0.25 * atr14` na barra `i` (zona = preço z):

A partir de `i+1` até `i+N`:
- **BREAK** se: close cruza z para o outro lado **e** permanece ≥ `0.5*atr` do outro
  lado por ≥ 2 barras consecutivas (evita whipsaw de 1 tick)
- **REJECT** se: (antes do BREAK) o preço toca z (low/high dentro de tol) e depois
  move `0.5*atr` para longe de z na direção de onde veio, **sem** ter dado BREAK
- **NONE** se: em N barras nada disso acontece
- Desempate: se BREAK e REJECT ambos ocorrerem em N barras → o **primeiro** evento conta

**Label direction:** o label é por zona (o evento), não por trade. Para virar
decisão de trading na Fase 2: `REJECT em zona abaixo → viés LONG`, `REJECT em zona
acima → viés SHORT`, `BREAK` → não entrar contra, ou entrar na direção do break.

**Ajuste obrigatório (critério do PLAN-MASTER):** distribuição de labels —
se qualquer classe <5% ou >80%, ajustar N, tol ou thresholds de 0.5·ATR.

## 6. Output do dataset

`VisionMap/python/datasets/zone_dataset_<YYYYMMDD>.csv`:

| colunas | |
|---|---|
| `timestamp`, `bar_index` | quando |
| `zone_id`, `zone_kind`, `zone_price` | qual zona |
| `f_dist_atr`, … (25-30 cols) | features |
| `label` | REJECT / BREAK / NONE |
| `label_event_bar` | barra onde evento ocorreu (auditoria) |
| `source` | `zonemap` ou `grid_auto` |

+ `dataset_manifest.json`: período, nº linhas, distribuição de labels, versão do ZoneMap.

## 7. Backtest comparativo (entregável da fase)

Dois modos rodando sobre o MESMO histórico:

| Modo | Regra de entrada |
|---|---|
| **A — atual** | regras fixas: `reaction()` (piercing+close) + confluence ≥ limiar (padrão `GannStrategyEngine`) |
| **B — features** | mesmo walker, mas "oracle leve": entrar só quando label futuro seria REJECT (para medir *teto* do sinal) — e uma versão sem oracle usando heurística sobre features (ex: dist_atr baixo + touch_count alto) |

Métricas: nº trades, win rate, avg RR, profit factor, drawdown.
**Objetivo:** provar que as features têm sinal (B ≥ A) antes de treinar modelo.

⚠️ Nota ética/técnica: modo B com label futuro é **só** para medir teto —
nunca é o sistema final (isso seria look-ahead). O sistema final é o modelo da Fase 2.

## 8. Arquivos a criar

```
VisionMap/python/
├── zone_walker.py          # loop principal, contrato no-look-ahead
├── feature_builder.py      # features 4.1-4.5
├── labels.py               # resolve_label (D7)
├── backtest_compare.py     # modo A vs B → relatório
├── datasets/               # (gitignored se grande)
└── tests/
    ├── test_no_lookahead.py
    ├── test_labels.py
    └── test_features.py
```

## 9. Testes pytest

| Teste | Garante |
|---|---|
| `test_no_lookahead` | anomalia futura não muda features passadas |
| `test_label_reject_synthetic` | preço toca zona e volta → REJECT |
| `test_label_break_synthetic` | preço atravessa e fica → BREAK |
| `test_label_none_synthetic` | preço longe → NONE |
| `test_label_desempate` | evento primeiro conta |
| `test_dist_atr_signal` | zona acima → dist_atr **< 0** (fórmula §4.1 `(price−zone)/atr`; a linha antiga "> 0" estava invertida — D13) |
| `test_touch_count` | cenário de toque conhecido → contagem correta |
| `test_dataset_manifest` | distribuição de labels reportada |

## 10. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| Look-ahead acidental | teste `test_no_lookahead` + revisão de toda feature |
| Labels degenerados (tudo NONE) | ajustar N/tol (critério 5%); inspecionar 20 casos |
| Dataset enorme / lento | amostrar zonas por barra; vectorizar pandas |
| ZoneMap indisponível no passado histórico | Fase 0 roda 1× no PNG de referência; grid_auto cobre o resto (D6) |
| Viés de sobrevivência (só zonas "boas") | incluir TODAS as zonas, inclusive as quebradas |

## 11. Critério de "pronto" (copiar de PLAN-MASTER)

- [x] Dataset ≥ 6 meses M15 gerado — **12 meses, 207.616 linhas**
- [x] Distribuição de labels: cada classe 5%-80% — **REJECT 36,7% · BREAK 16,2% · NONE 47,1%**
- [x] Backtest comparativo A vs B com relatório — **§7 PASSOU** (B-heur R1 PF 1,07 / +131,51R ≥ A PF 1,00 / −1,69R); B-teto +764R
- [x] pytest verde (no-lookahead, labels, features) — **35 passed**
- [x] 20 amostras auditadas à mão — **20/20 OK** (`audit_samples.py`, seed 20261217)
