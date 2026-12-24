# Support/Resistance, Zonas e Diagonais (Pesquisa/Auditoria) — sem implementação

**Data:** 2026-12-18 (Sat)  
**Autor:** Stream A (sessão de auditoria)  
**Escopo:** pesquisa/tomada de decisão técnica. **Nenhum código implementado nesta fase.**  
**Restrição de governança:** `AGENTS.md` — MQL5 pausado (§1.1, não editar/compilar/tester); Dashboard stream C (não alterar); VisionMap código stream A (não alterado aqui); este documento é `Docs/` novo (owner = criador/stream A).

## 1) O que já existe no projeto

### 1.1 AURUM (`PythonAI/strategies/aurum/`)

| Área | Evidência (arquivo: símbolo/função) | O que faz | Limites observados |
|---|---|---|---|
| Pivôs | `structure.py:_pivots` (`PIVOT_LEFT=2`, `PIVOT_RIGHT=2`) | Pivot high/low por janela fixa simétrica; retorna `(time, level, pos)`. | Janela fixa; sem força/score; sem merge por proximidade; sem teste dedicado do detector isolado. |
| Sweep (liquidez) | `structure.py:find_sweeps(lookback=20)` | Sweep de high/low pivotado: wick rompe nível e close volta. | `lookback` conta barras desde fim (`min_pos = n-lookback`), não “tempo”; depende de pivot já confirmado (lookahead estrutural do pivot = `PIVOT_RIGHT` barras, ver §4). |
| BOS | `structure.py:bos_breaks(direction, lookback=20)` | Primeiro close além do pivot extremo recente na direção. | Só 1 break (o mais recente pivot reverso); sem deslocamento mínimo/ATR; sem distinção BOS/CHoCH. |
| FVG / zona | `structure.py:find_fvgs`, `structure.py:Zone` | Gap de 3 candles (i,i+1,i+2) gera zona bull/bear com `sl_level` por extensão do gap. | Sem filtro de tamanho mínimo/ATR; sem invalidação por mitigação; zona vive pela lista inteira + filtro de idade na seleção. |
| Seleção de zona | `structure.py:choose_zone(max_age_bars=48)` | Filtra direção/idade/created<=now e escolhe mais próxima do `prev_close`. | Distância em preço absoluto (não ATR/pontos); desempate implícito por ordem; aceita “dentro” (dist=0). |
| Bias/EMA | `bias.py:compute_bias_series/compute_bias` (EMA20/50, ATR14, VWAP sessão) | Direção/regime/preferência com dead-zones (`BIAS_DEAD_ZONE=0.10`, `PRICE_DEAD_ZONE=0.05`). | VWAP depende de `volume/tick_volume` (`indicators.py:vwap_session`); sem S/R explícito. |
| Confirmação | `confirmation.py:confirm_signal` | Exige toque na zona (últimas 3 barras), desaceleração de momentum (3 barras, `mom_ratio=0.6`) e pin/engulfing. | Heurístico fixo; usa `df.index[-1]+5min` para `entry_time` (hardcode M5). |
| Engine | `engine.py:run_aurum` | Orquestra H1 bias + M15 FVG + M5 confirmação; clock beat; sessão; RR mínimo; filtro de gap por ATR M15. | `is_clock_beat`/sessões/tempos em minutos hardcoded (M5/M15/H1); depende de índices datetime alinhados. |

### 1.2 BOOM (`PythonAI/strategies/boom/`)

| Área | Evidência | O que faz | Limites observados |
|---|---|---|---|
| Estrutura Wyckoff | `structure_context.py` (`StructurePhase`, `TrendLine`, `build_lines`, `compute_touches`, `range_valid`, `detect_events`) | LTA/LTB por pivôs M15, contagem de toques, range válido por ATR, eventos SC/AR/ST/Spring/SOS/LPS/UTAD/SOW/LPSY. | Espelha `MQL5/Indicators/StructureContext.mqh` (claim no docstring); pivôs importados de `aurum.structure._pivots`; eventos heurísticos sensíveis a volume/ATR. |
| Confluência | `confluence.py` (`score_confluence`, `passes_confluence`) | Score 0..1 (gate+fase+anchor+cycle+regime+momentum); gate principal `allow_buy && !range_valid`. | Não calcula S/R/zona por si; consome estrutura já computada. |
| Clock/ciclo/veredito | `clock.py`, `cycle_scan.py`, `verdict.py`, `engine.py` | Janela de decisão por ciclo de barras, compra só em 4ª vela, HOLD determinístico. | Domínio BOOM-específico; sem pivôs horizontais próprios. |

### 1.3 Market data (base M1)

| Área | Evidência | O que faz |
|---|---|---|
| Validação OHLC | `marketdata/validator.py:validate_ohlc` | Campos obrigatórios, tipo numérico finito >0, `high>=max(open,close,low)`, `low<=min(open,close,high)`, razão estruturada (`ValidationResult`). |
| Cronologia | `marketdata/validator.py:validate_chronology` | Ordem estrita, duplicata, gap por timeframe (`M1..D1`), índice/timestamp na razão. |
| Normalização temporal | `marketdata/time_normalize.py:normalize_timestamp/to_utc/safe_compare/localize_naive/resolve_timezone` | UTC-aware interno, rejeita ambíguo DST por padrão, `nonexistent` raise ou shift_forward scan (<=6h), `EXNESS_SERVER_TZ=None` (desconhecido). |
| Loader MT5 CSV | `backtesting/data_loader.py:load_mt5_csv/synthetic_ohlc` | Parse `date+time` ou coluna datetime; normaliza colunas; `synthetic_ohlc` determinístico por seed. |

**Lacuna M1:** loader não passa por `validate_ohlc/validate_chronology/normalize_timestamp`; não há contrato de timeframe por dataset nem alinhamento MTF.

### 1.4 VisionMap (zonas/diagonais geométricas — origem mapa/imagem)

| Área | Evidência | O que faz | Limites observados |
|---|---|---|---|
| Extração de zonas | `VisionMap/python/zone_extractor.py` | Detecta ROI/linhas H/V/segmentos (OpenCV), calibra preço/tempo por refs (`ref_levels.py`), gera zonemap JSON (`visionmap.zonemap.v1`), overlays. | Depende de imagem calibrada; heurística visual (não preço/OHLC). |
| Fonte de zonas | `VisionMap/python/zone_sources.py:ZoneMapSource/Zone` | Lê zonemap, expõe horizontais/diagonais/nós com preço em função do índice/tempo da barra; sem fallback grid. | Acoplado a convenção de tempo naive (dígitos MT5) e a escala do mapa; `passed` vem do zonemap. |
| Walker/labels | `VisionMap/python/zone_walker.py`, `label_engine.py`, `feature_builder.py` | Gera dataset de toques em zonas com labeling forward (toca futuro) e modo rotulagem desligável. | Risco de lookahead se usado fora do contrato (há guardas/testes, ver §4). |
| No-lookahead (teste) | `VisionMap/python/tests/test_no_lookahead.py` | Prova que anomalia futura não altera features passadas (`assert_frame_equal` exato) para features até `I_REF`. | Cobre `collect_rows`/feature builder; não cobre AURUM/BOOM/marketdata. |

## 2) O que NÃO existe (lacunas objetivas)

- **S/R horizontal por preço (swing highs/lows) com score/força:** não há módulo dedicado; só pivôs crus (`_pivots`) e FVG.
- **Clusterização/merge de níveis por tolerância (ATR/pontos/%):** inexistente.
- **Toques/testes de nível + contagem/recência/qualidade:** só existe para LTA/LTB (`structure_context.compute_touches`) e para zonemap (VisionMap walker), não para S/R de preço.
- **Zonas de oferta/demanda por preço com lifecycle (ativa/mitigada/invalida/expirada):** AURUM tem `Zone` FVG sem lifecycle; VisionMap tem zona geométrica de mapa (outro domínio).
- **Diagonais de preço (trendlines por regressão/ancoras de pivô com validação estatística):** BOOM tem LTA/LTB por 2 pivôs; VisionMap tem diagonais de imagem calibrada. Não há trendline por preço com score/resíduos/breakout confirmado.
- **Canais/retângulos/regimes de range unificados:** range só no BOOM (`range_valid`) com critérios fixos.
- **Multi-timeframe S/R unificado (M1/M5/M15/H1) com mesmo contrato:** inexistente.
- **Contrato comum de “nível/zona/linha”** entre AURUM, BOOM e VisionMap (campos, tempo, validade, fonte): inexistente.
- **Métricas de qualidade de nível** (hit rate, RR após toque, false break) no backtest PythonAI: inexistente.
- **Validação de entrada no loader/backtest:** `data_loader.load_mt5_csv` não valida OHLC/cronologia/tempo.
- **Especificação formal de “sem lookahead”** para pivôs/S/R/diagonais em PythonAI (além do teste VisionMap).

## 3) Proposta técnica (sem implementar)

### 3.1 Modelo de dados mínimo (contrato futuro, Python puro)

Tipos sugeridos (dataclasses/frozen, serializáveis): 
- `SRLevel`: `id, symbol, timeframe, kind(horizontal|diagonal|zone), side(support|resistance|both), price|price_fn_ref, t0, t1, source(pivot|fvg|bos|zonemap|manual), score, touches, last_touch_t, created_t, valid_until_t|age_bars, status(active|mitigated|invalid|expired), meta{...}`.
- `ZoneBand`: `top,bottom, anchor_price, width_mode(atr|points|pct), width_value, direction(bull|bear|neutral)`.
- `DiagonalLine`: `p0(t,price), p1(t,price), slope_per_bar|per_sec, kind(lta|ltb|channel), touches, tolerance, score`.
- `TouchEvent`: `level_id, t, bar_index, price, kind(wick|body_close|break|retest), distance, confirmed`.
- `SRMap`: coleção por `symbol/timeframe` + índice por faixa de preço para consulta barata.

Regras: todos os timestamps normalizados pelo contrato `marketdata.time_normalize` (UTC interno; origem documentada); nenhuma mutação retroativa de níveis já publicados para barras passadas.

### 3.2 Algoritmos (determinísticos, explicáveis, baratos)

1. **Pivôs confirmados (base):** generalizar `_pivots` com `left/right` por timeframe e `confirm_delay=right` (só emitir pivot em `i+right`). Registrar `bar_index`.
2. **Níveis horizontais S/R:** agregar pivôs por cluster (`abs(p1-p2) <= max(k_atr*ATR, k_points*point)`), score = `w_touches*touches + w_recency*decay + w_multi_tf + w_volume_reaction - w_false_breaks`. Manter top-N por proximidade.
3. **Zonas:** transformar nível em banda (`ATR` ou desvio local). Lifecycle: `active -> mitigated` (toque/penetração) -> `invalid` (close confirmado além da invalidação) / `expired` (idade).
4. **Diagonais:** candidatas por pares de pivôs recentes do mesmo lado (2 pontos) + validação por 3º toque (tolerância ATR). Alternativa robusta: regressão/Theil-Sen sobre pivôs (menos sensível a outlier) — avaliar custo/benefício. Rejeitar linhas com slope incoerente/erro alto.
5. **Canais:** LTA+LTB paralelas quando ambos válidos e largura estável (já há semente em BOOM `range_valid`/trendlines).
6. **MTF:** mapear níveis HTF (H1/M15) para LTF (M5/M1) como zonas de confluência, nunca o contrário sem confirmação.

### 3.3 Estratégia de validação e testes (exigidos, sem executar agora)

- **Unit (determinístico):** pivô conhecido -> nível esperado; clusterização; toque dentro/fora tolerância; invalidação; diagonal 2/3 pontos.
- **No-lookahead (obrigatório):** mutação após `t_ref` (preço/volume futuro) não altera níveis/zonas/diagonais emitidos para `<=t_ref` (espelhar padrão `VisionMap/python/tests/test_no_lookahead.py`).
- **Property/sanity:** `low<=high` preservado; níveis dentro do range observado; sem NaN/inf.
- **Integração backtest:** comparar baseline (sem S/R) vs com S/R em dataset sintético determinístico; medir hit rate de toque, false break, RR pós-retest.
- **Regressão temporal:** barra a barra, nível só usa dados confirmados (`index <= i-right`).
- **Performance:** limite de pivôs/janelas por símbolo/TF; sem O(n²) desnecessário por barra em produção.

### 3.4 Riscos / anti-patterns

- **Lookahead/repaint:** pivot só confirmado após `right` barras; diagonal não pode “usar” pivô futuro; cuidado com `center=True`/rolling futuro.
- **Overfit de thresholds:** ATR multipliers, tolerâncias e min_touches devem ser parametrizados e sweepados com walk-forward (não fixar no olho).
- **Viés de survivorship de nível:** manter níveis invalidados no histórico de avaliação (não apagar).
- **Confundir geometria de imagem com preço:** VisionMap zonemap é fonte visual/calibrada; não misturar com S/R de OHLC sem contrato explícito de precedência.
- **Timezone/DST:** Exness server TZ desconhecido (`EXNESS_SERVER_TZ=None`); comparar/alinhar só via `marketdata.time_normalize` (UTC interno). Não assumir UTC de servidor.
- **Duplicação AURUM/BOOM:** ambos usam `_pivots` e conceitos de range; consolidar por contrato comum, não copiar lógica.

## 4) Critério de aceite para implementação futura (DoD)

Uma entrega de S/R+zonas+diagonais só é “aceita” quando:
1. Contrato de dados documentado (campos, unidade de tempo, timezone, fonte) + tipos no código.
2. Funções puras/determinísticas para detectar/atualizar níveis, com testes unit + no-lookahead (mutação futura não altera passado).
3. Integração opt-in no engine (flag/config), sem mudar comportamento default quando desligado.
4. Backtest comparativo (baseline vs com S/R) em dataset declaradamente sintético/real com evidência; métricas: trades, win/loss, PF/expectancy, drawdown, hit-rate de nível, false-break.
5. Sem alterações em MQL5 (enquanto pausado) exceto pedido explícito; sem tocar Dashboard.
6. `pytest PythonAI/tests -q` verde (e testes VisionMap se tocar VisionMap) + documentação/status atualizados.
7. Nenhum segredo/log sensível; parâmetros versionados.

## 5) Próximas tarefas (propostas — NÃO marcar como Done)

Ver adições em `Docs/status/BACKLOG-EXECUCAO-2026-12-18.md` seção “Propostas (pesquisa S/R-zonas-diagonais, 2026-12-18)”.

## 6) Perguntas que exigem aprovação humana

1. **Fonte de verdade para S/R de trading:** usar S/R calculado de OHLC (PythonAI) como primário, ou zonemap VisionMap (imagem calibrada) como primário? (podem coexistir, mas precisa precedência).
2. **Qual instrumento/timeframes alvo do primeiro corte?** (XAUUSD M5/M15/H1 é o mais implícito pelo código atual.)
3. **Timezone do servidor Exness (DST/região) para preencher `EXNESS_SERVER_TZ`** — necessário antes de confiar em alinhamento de sessão/clock cross-TZ.
4. **Tolerância padrão de zona/nível:** ATR-based (ex.: 0.25–0.5*ATR) ou pontos fixos por símbolo? (impacta overfit/portabilidade.)
5. **Diagonais entram no MVP?** (custo/complexidade maior; recomendação: começar por horizontal S/R + zonas FVG/cluster, diagonais em fase 2.)
6. **Pode habilitar `httpx` no venv / tratar QA-INF-T1?** (pendência de infra de teste, separada.)
7. **Quando autoriza implementação (e em qual stream/arquivos)?** Esta fase foi somente pesquisa.

## 7) Evidências / referências rápidas

- AURUM: `PythonAI/strategies/aurum/structure.py`, `bias.py`, `confirmation.py`, `engine.py`, `indicators.py`.
- BOOM: `PythonAI/strategies/boom/structure_context.py`, `confluence.py`, `engine.py`, `clock.py`, `cycle_scan.py`.
- Market data: `PythonAI/marketdata/bar.py`, `validator.py`, `time_normalize.py`, `__init__.py`; loader `PythonAI/backtesting/data_loader.py`; backtest `PythonAI/backtesting/backtester.py`.
- VisionMap: `VisionMap/python/zone_extractor.py`, `zone_sources.py`, `zone_walker.py`, `ref_levels.py`; teste no-lookahead `VisionMap/python/tests/test_no_lookahead.py`.
- Contratos/status: `Docs/Architecture.md`, `Docs/ModuleContracts.md` (stub), `Docs/status/STATUS-ESTRATEGIAS-2026-12-12.md`, `Docs/status/BACKLOG-EXECUCAO-2026-12-18.md`.
- Observação de ambiente: `httpx` ausente no `.venv` => `test_ai_decision_endpoint.py` skip (QA-INF-T1).
