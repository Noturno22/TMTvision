# HANDOFF — Fase 2a (nodes[] + features de contexto) — 2026-12-18

> Continuar daqui. Plano de 4 fases em `HANDOFF-FASE1-AOVIVO-2026-12-18.md`
> (Fase 1 commitada em `258d85c`). Esta sessão atacou a **Fase 2a** e PAROU
> no meio (pedido do usuário: "parar e salvar tudo").

## Decisões congeladas (usuário, nesta sessão)

- `node_dist_atr` = (close − preço do nó mais próximo)/ATR14 com sinal;
  **causal no eixo do tempo**: nó só é elegível a partir da própria barra
  (`time <= barra i`); nó sem calibração de tempo vale desde o início;
  sem nó elegível ou sem ATR → `NaN`.
- "touch por tipo de linha" = 2 colunas de contexto por barra:
  `touch_h_200` e `touch_d_200` = nº de barras das últimas 200
  (recortadas ao `range_lo` do mapa) cujo preço tocou — tol `0.25·ATR`
  da própria barra — alguma horizontal / alguma diagonal do mapa.
  Contagem por BARRA (uma barra que toca 3 H conta 1).

## O que já está feito (código, testes verdes)

Suíte VisionMap: **141 passed** (inclui `test_heur_gates.py` de OUTRA
sessão que está trabalhando no mesmo worktree).

### 1. `VisionMap/python/zone_extractor.py`
- `_crossing_nodes(zm, roi)`: nós = cruzamentos com ≥1 diagonal (DxD/DxH/DxV,
  HxV fica de fora), dedup 4 px (igual ao `_crossings` antigo), cada nó com
  `id` (`N0`…), `pixel_x/y`, `price` (via `price_scale.a/b`), `time` (via
  `time_scale`, ISO com Z), `lines` (ids) e `kinds`.
- `_crossings()` agora devolve só os pontos (x, y) — overlay inalterado.
- `add_nodes(zm)`: recalcula `zm["nodes"]` a partir do próprio JSON.
- `extract_zones()` retorna `add_nodes(out)` → **nodes[] persistido na extração**.
- CLI: `--add-nodes <zonemap.json>` faz backfill in-place de mapa existente.

### 2. `VisionMap/python/zone_sources.py`
- Parse de `nodes[]` → `self._nodes = [(price, time|None), ...]` (price null
  descartado).
- `node_prices_at(i)`: só nós com `time <= bar_times[i]` (ou sem time).
- `line_groups()`: `(h_lines, d_lines)` — Zone objects cacheados
  (`_h_lines`/`_d_lines`); `zones_at()` agora reutiliza essas listas
  (mesmo conteúdo de antes, sem rebuild por chamada).
- `range_lo`: primeira barra dentro do `time_range` (recorta janelas de toque).

### 3. `VisionMap/python/feature_builder.py`
- `FEATURE_COLUMNS` += `node_dist_atr`, `touch_h_200`, `touch_d_200` →
  **25 features** (ordem: no fim da lista).
- `MAP_CONTEXT_DEFAULTS` = `{node_dist_atr: NaN, touch_h_200: 0, touch_d_200: 0}`.
- `map_context(source, builder, i)` (função módulo, duck-typed: fonte sem
  `node_prices_at`/`line_groups` devolve defaults) + `_line_touch_count`.
- `build_row()` injeta `MAP_CONTEXT_DEFAULTS` no início → nenhuma linha sai
  sem as 3 colunas (quem chama sobrescreve via `bar_feats`).
- Docstring: "25 features".

### 4. Call sites (bar_feats.update(map_context(source, builder, i)))
- `zone_walker.iter_rows` ✅
- `live_features.score_rows` ✅ (+ docstrings 22→25)
- `backtest_compare._model_candidates` ✅ **mas o arquivo NÃO foi commitado**
  (ver "cuidado" abaixo)

## O que FALTA (ordem sugerida)

1. **Contratos/docs**
   - `VisionMap/python/schemas.py`: campo `nodes: list[dict] = []` no `ZoneMap`.
   - `VisionMap/architecture/data-contracts.md`: §1 exemplo + regra de
     `nodes[]` (price/time null sem calibração); §2 tabela +3 linhas
     (23 `node_dist_atr`, 24 `touch_h_200`, 25 `touch_d_200`); §4 "22 → 25".
2. **Testes novos** (nenhum escrito ainda)
   - extractor: `extract_zones` em imagem sintética H+D com calibração →
     `nodes[]` com ids/lines/kinds e price/time não nulos; sem calibração →
     `price/time` null.
   - `map_context`: causalidade do nó (nó com `time` futuro não aparece em
     barra anterior; aparece depois), sinal de `node_dist_atr`, cenário
     conhecido de `touch_h_200`/`touch_d_200`, fonte sem nós → defaults.
   - paridade walker×live já cobre as 3 colunas (loops em FEATURE_COLUMNS).
3. **Backfill do mapa ativo** (ainda SEM nodes):
   ```powershell
   PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor --add-nodes VisionMap/python/zones/zonemap_ref.json
   ```
4. **Commit do `backtest_compare.py`** — ver cuidado abaixo.
5. Suíte `PythonAI/tests` (189) não foi rodada após a Fase 2a.
6. Dataset antigo `VisionMap/python/datasets/zone_dataset_20261217.csv`
   NÃO tem as 3 colunas novas → `model.py::load_dataset` vai falhar com
   "dataset sem colunas" até a **Fase 3** regenerar (é o plano: dataset rico
   + retrain uma vez). Não "consertar" Dataset antigo.

## ⚠️ Cuidado: sessão paralela no mesmo worktree

Enquanto esta sessão rodava, OUTRA sessão escreveu (01:03–01:11):
`VisionMap/python/heur_gates.py`, `sweep_gates.py`, `tests/test_heur_gates.py`
(28 testes), alterações em `backtest_compare.py` (gates AND na R1),
`DECISIONS.md`, `PythonAI/api/app.py`, `PythonAI/api/routes/config.py`.
**Não commitar nada disso sem revisão** — `backtest_compare.py` mistura o
trabalho deles com o 1-line `map_context` desta Fase 2a (por isso ficou de
fora do commit).

## Arquivos

```
Commit Fase 2a (checkpoint):
  M VisionMap/python/feature_builder.py   (3 colunas + map_context + defaults)
  M VisionMap/python/zone_sources.py      (nodes parse + line_groups + range_lo
                                           + remoção pré-existente do grid_auto)
  M VisionMap/python/zone_walker.py       (ctx por barra)
  M VisionMap/python/zone_extractor.py    (_crossing_nodes/add_nodes/CLI)
  M VisionMap/python/live_features.py     (ctx por barra + docstring)
  ?? Docs/status/HANDOFF-FASE2A-NODES-2026-12-18.md

Fora do commit (pendente/paralelo):
  M VisionMap/python/backtest_compare.py  (meu map_context + gates da outra sessão)
  M PythonAI/api/routes/ai.py             (ainda SEM defaults das 3 colunas
                                           no _build_features legado)
  resto do worktree sujo pré-existente
```

## Próximos passos (ordem do plano aprovado)

1. Fechar a Fase 2a: contratos (schemas + data-contracts), testes novos,
   backfill do `zonemap_ref.json`, suíte completa, commit (inclusive
   `backtest_compare.py` + `ai.py`).
2. **Fase 2b**: pasta `VisionMap/study/diagonais/` — recortes de reações em
   diagonais + "becos" (imagens de `magic/` e overlays), com índice.
3. **Fase 3**: dataset rico **só-zonemap** (regenerar, não reaproveitar o de
   17/12) + retrain v3 (calibration + `score_min_recommended`;
   hoje `InpAIScoreMin=0.38` manual).
4. **Fase 4**: walk-forward restrito `--source zonemap` (veredito pendente do
   `ANALISE-CURVA-ZONEMAP-20261217.md`) + alvos-próxima-zona no modo C.

## Comandos

```powershell
PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q   # 141 passed
PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q           # 189 (não rodou pós-2a)
```
