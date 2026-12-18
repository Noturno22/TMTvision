# HANDOFF — Fase 1 ao vivo (features do mapa no /ai/score) — 2026-12-18

> Continuar de aqui. Objetivo do plano: "ensinar o bot a se comportar dentro
> do mapa TMT" (dica.txt) em 4 fases. Esta sessão atacou a **Fase 1**.

## O que foi feito (não commitado)

### 1. Serviço vivo `VisionMap/python/live_features.py` (NOVO)
- **Opção A** do `data-contracts.md` §4: as 22 features são calculadas NO
  SERVIDOR com o mesmo `FeatureBuilder` do walker + `ZoneMapSource`.
- Classes:
  - `StaticBarsProvider` (testes), `Mt5BarsProvider` (MT5 → fallback CSV
    `dataset/XAUUSD_*.csv`).
  - `LiveFeatureService.score_rows(...)` → `None` (indisponível → legado),
    `[]` (mapa sem zonas acionáveis), `[rows]` (paridade com o walker).
  - `drop_forming_bar`, `resolve_closed_index` (bar_time do EA = barra em
    formação → usa a fechada anterior).
- Cache por barra nova (builder + source + label_cache).

### 2. `PythonAI/api/routes/ai.py`
- `_live` + `init_live_features()`; `warmup()` inicia e prewarma o serviço.
- `score()`: se `_live.score_rows` retornar linhas → features reais no
  scoreboard; `[]` → resposta vazia (`approve=false`); `None` → fallback
  legado `_build_features` (como antes).
- Helper `_score_row` / `_empty_response` (dedup do loop).

### 3. `VisionMap/python/schemas.py`
- `coerce_bar_time`: aceita `TimeToString` do MQL (`YYYY.MM.DD HH:MM:SS`)
  além de ISO — evita 422 no request do EA.

### 4. `MQL5/AI/PythonBridgeAI.mqh`
- `BuildBody` **não manda mais** `features` fake (`bars_since_touch` etc.)
  nem `zones` de EMA — manda `zones: []` e snapshot (symbol/bar_time/price/
  atr14/model/min_score). O servidor escolhe as zonas do mapa.
- `IsoBarTime()` para formato ISO no `bar_time`.

### 5. Bugfix
- `zone_walker.py:288`: `zm.get('')` → `zm.get('$schema')` (manifest).

### 6. Testes
- NOVOS: `VisionMap/python/tests/test_live_features.py` (paridade, filtro
  de zonas, fora do range, forming bar, etc.).
- `test_ai_route.py`: fixture `_no_live`, testes de caminho vivo, empty map,
  fallback `None`, coerência de `bar_time` MQL.

## Estado dos testes (parou aqui)

```
pytest VisionMap/python/tests/test_live_features.py VisionMap/python/tests/test_ai_route.py
13 passed, 2 FAILED
```

| teste | falha |
|---|---|
| `test_out_of_map_range_returns_empty` | `bar_time` 1 ano à frente ainda resolve `bar_index=299` (última barra) em vez de `[]` — `resolve_closed_index` faz clamp para a última barra; o check `source.active(i)` usa o tempo DA BARRA (ainda no range), não o `bar_time` pedido. **Fix:** se `bar_time > t1` (ou `< t0`) do mapa → `[]` antes de resolver índice; ou comparar `times[i]` com `bar_time` excedendo `time_range`. |
| `test_score_uses_live_features_when_available` | assert do CSV: o json fica com aspas duplicadas por CSV (`""bars_since_touch"": 7.0`). **Fix:** assert em `'"bars_since_touch": 7'` sem aspas externas, ou parsear o CSV com `csv.DictReader`. |

Suíte completa da Fase 1 **não foi rodada** (só estes 2 arquivos).

## Próximos passos (ordem do plano aprovado)

1. **Corrigir os 2 testes acima** → rodar suíte completa:
   - `python -m pytest VisionMap/python/tests -q`
   - `python -m pytest PythonAI/tests -q`
2. Commit da Fase 1.
3. **Fase 2a**: persistir `nodes[]` (interseções) no zonemap
   (`zone_extractor._crossings` já calcula e descarta) + features
   `node_dist_atr` / touch por tipo de linha.
4. **Fase 2b**: pasta `VisionMap/study/diagonais/` — recortes de reações em
   diagonais + "becos" (imagens de `magic/` e overlays), com índice.
5. **Fase 3**: dataset rico **só-zonemap** + retrain v3 (com calibration +
   `score_min_recommended` — hoje `null` no meta; `InpAIScoreMin=0.38` manual).
6. **Fase 4**: walk-forward restrito `--source zonemap` (veredito pendente do
   `ANALISE-CURVA-ZONEMAP-20261217.md`) + alvos-próxima-zona no modo C.

## Decisões do usuário (sessão)

- Atacar tudo em fases: gap ao vivo → mapa rico → walk-forward → laço.
- Escopo: score enriquecido + alvos/próxima zona + estudo contínuo
  (scoreboard → retrain) + **pasta de estudo de diagonais/becos**.
- Diagonal forte: analisar continuação vs reversão com retest (score, não veto).
- Dataset: features ricas **depois** regenerar só-zonemap e retrain uma vez.
- Ressalva do ANALISE segue: look-ahead do mapa desenhado + walk-forward
  pendente antes de decidir C-modelo.

## Arquivos tocados (working tree)

```
M  VisionMap/python/zone_walker.py          (bug $schema)
M  VisionMap/python/schemas.py              (coerce bar_time)
M  PythonAI/api/routes/ai.py                (serviço vivo)
M  MQL5/AI/PythonBridgeAI.mqh               (BuildBody Opção A)
?? VisionMap/python/live_features.py        (novo)
?? VisionMap/python/tests/test_live_features.py (novo)
M  VisionMap/python/tests/test_ai_route.py
```

+ todo o resto do worktree sujo pré-existente (zone_sources sem grid_auto,
Control/, magic/, etc.) — não commitar nada disso junto sem revisão.

## Comandos

```powershell
# testes
PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q
PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q
```
