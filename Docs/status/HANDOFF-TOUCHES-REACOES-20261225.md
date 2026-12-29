# HANDOFF — Toques/Reações no extrator + Dashboard (2026-12-25)

> **Status:** PLANO APROVADO PELO USUÁRIO — **implementado em §9**
> (rota `/touches` + testes + botão no Dashboard + smoke; suítes
> verdes), **commitado em `6d7486f` (2026-12-27, pedido — stage §3 do
> HANDOFF-TOUCH-AUDIT-GRANDE-M15 no mesmo commit)** e **no ar desde
> 2026-12-27 (§11: uvicorn re-subida pós-commit, probes 400/422 OK,
> smoke HTTP 143 toques do mapa M15 grande)**. **`§12` (2026-12-27,
> pedido «sim»): `kinds` diagonal/horizontal no motor + rota + toggle do
> Dashboard — código/testes/docs FEITOS e verdes, NÃO commitado (stage
> p/ PEDIDO); uvicorn :8000 RE-SUBIDO após pedido do usuário (filho
> 7444, logs `api_run.20261227.170535.*`) com a rota nova VIVA (probes
> 400/422 OK — §12.5).** Stream A
> (CEO/opencode), 2026-12-25/27.

## 1. Contexto (pedido do usuário)

Pergunta do usuário: «extrator de imagem e dashboard — ativar marcações
verticais ou não? e se pode ver reações ou não?» + confirmações:

1. **Verticais = MANTER ligadas** (decisão tomada, sem mudança):
   - `detect_vertical_lines` roda sempre em
     `VisionMap/python/zone_extractor.py:458` (não há toggle);
   - overlay desenha verticais em laranja (`zone_extractor.py:790-793`);
   - badge `V {n}` no `Dashboard/src/screens/ZonemapScreen.tsx:357`;
   - elas sustentam: `time_scale.step_px/step_bars`
     (`zone_extractor.py:557`), snap do `chart_center` PASSADO/FUTURO
     (≤8 px, `zone_extractor.py:652`) e nodes DxV (`zone_extractor.py:678`).
   - **Conclusão: não mexer.**

2. **Reações/toques = SIM, o usuário quer que o sistema reconheça**
   (pedido explícito: «SIM precisamos que ele reconheça reações e toque»).

3. **Explicação dada (D0/D13/D17 do overlay):** são as **diagonais
   detectadas** — índice 0-based de detecção (D=18 no mapa do usuário,
   logo D0..D17), cada uma com razão Gann no rótulo (`D17 r=0.5`).
   **Não são reações.** Legenda do overlay
   (`render_overlay`, `zone_extractor.py:785-844`):
   | Cor | Elemento |
   |---|---|
   | Verde | Horizontais (H) — preço |
   | Azul/laranja | Verticais (V) — tempo |
   | Vermelho | Diagonais (D) — Gann |
   | Magenta | Nós/interseções (D×H, D×V) |
   | Amarelo | Centro PASSADO/FUTURO |
   | Laranja | Zonas de tempo (Z) |

## 2. O que já existe (motor pronto, só CLI)

`VisionMap/python/touch_audit.py`:

- **`iter_touches(m15, source, n_label=40, warmup)`** — para cada toque
  (episódio) em cada diagonal/zona do zonemap na janela, emite linha com:
  `zone_id`, `bar_index`, `zone_price`, `label` = **REJECT/BREAK/NONE**
  (`labels.resolve_label`, janela N=40, causal), `latencia_bars`,
  `reaction_atr`, `direcao` (buy/sell/none), `n_toque_na_zona`,
  `bars_in_touch`, `angle_deg`, `ratio`, etc.
  Colunas canônicas: `AUDIT_COLUMNS` (`touch_audit.py:73`).
- **`fit_x_by_bar(anchors, index)`** — mapeia x da imagem por índice de
  barra M15 (âncoras do `map_calibration`); sem fit, fallback
  `touch_xy_time` (relógio de parede, pode cair fora da vela).
- **`render_touch_overlay(zm, img, rows, fit)`** — copia da imagem com
  marcadores: **cheio = REJECT, X = BREAK, vazado = NONE**; cor =
  direção (verde buy / vermelho sell / cinza none — `DIRECAO_COLORS`);
  rótulo `<zona>#<nº toque>`; legenda de contagens.
- **`write_catalog` / `write_overlay`** — grava `touch_catalog.csv` +
  `touch_overlay.png` no out dir.
- CLI: `python -m VisionMap.python.touch_audit --zonemap ... --m15 ...
  --since ... --warmup ... --out ...`

**Gap:** nenhuma rota na API e nenhuma tela no Dashboard expõem isso.

## 3. Plano de implementação (3 passos)

### 3.1 API — `POST /api/zonemap/touches` (PythonAI/api/routes/zonemap.py)

- **Request:** `zonemapPath` (caminho do `zonemap.json` de run anterior
  em `VisionMap/output/upload/...`) **ou** `jobId`/reuso da última run;
  opcional `m15` (default `ROOT/dataset/XAUUSD_M15.csv`), `since`
  (default: derivar do `time_range.start` do zonemap), `warmup`
  (default 0), `nLabel` (default 40).
- **Execução:** `asyncio.to_thread` (mesmo padrão das rotas atuais),
  dentro do sistema de jobs/progresso já existente se rápido o
  suficiente; caso contrário síncrono com resposta única (toques é
  barato — varredura de ~1200 barras).
- **Lógica:** `_load_ohlcv(m15)` → recorte `since` →
  `build_source(zonemap, m15)` → `fit_x_by_bar(map_calibration(...))`
  → `iter_touches(...)` → `render_touch_overlay(...)` sobre a imagem
  original da run → dataURL.
- **Response:** `rows` (JSON do catálogo), `counts`
  `{reject, break, none, buy, sell, total}`, `fit` (slope/intercept/
  maxResid/nAnchors ou null), `overlay` (dataURL), `warning` (ex.:
  «janela sem barras no CSV — 0 toques», «fit indisponível → fallback
  de relógio»).
- **Regra importante:** janela sem cobertura no CSV = **resposta 200
  com 0 toques + warning**, não erro (decisão do plano).
- Erros: zonemap inexistente → 404; CSV inexistente → 404; sem
  `price_scale`/`time_scale` → 422 com detalhe.

### 3.2 Dashboard — botão no `ZonemapScreen.tsx`

- No card «Resultado» (já existente), botão **«Ver toques/reações»**
  habilitado quando houver `result` (modo extract com zonemap salvo).
- Ao clicar: POST na rota → estado de loading → exibe:
  - `touch_overlay.png` como `<img>` (dataURL);
  - badge `REJECT x · BREAK y · NONE z` (+ buy/sell se quiser);
  - se `warning`, mostra em âmbar.
- Download do `touch_catalog.csv` (botão, espelho do «Baixar overlay»).

### 3.3 Testes + qualidade (§4)

- Novos em `PythonAI/tests/test_zonemap_routes.py`:
  - **positivo:** extrair run fixture → `/touches` → 200, overlay
    dataURL, counts somam o total, ao menos 1 row quando CSV cobre a
    janela;
  - **negativo:** janela fora do CSV → 200 com `rows=[]` e warning;
  - **negativo:** zonemap inexistente → 404.
- Suites: `pytest PythonAI/tests/test_zonemap_routes.py -q` +
  `pytest VisionMap/python/tests -q` (não quebrar 386+) +
  `cd Dashboard; npm run build` verde.
- Documentação: atualizar `HANDOFF-ZONEMAP-UPLOAD-20261225.md` (ou este
  handoff) + entrada em `dica.txt` + commit com prefixo `[VISIONMAP]`
  (stage seletivo, só com pedido do usuário).

## 4. Riscos/armadilhas conhecidas

- **Cobertura do CSV:** `dataset/XAUUSD_M15.csv` vai até ~20/12; imagens
  de janela posterior (ex.: mapa 18–25/12 do usuário) darão 0 toques
  parciais — tratar com warning, nunca erro.
- **MAX_PATH:** overlay salvo em dir já limitado (`_safe_stem` 40) —
  reusar o dir da run, não criar stem novo longo.
- **Âncoras/fit:** mapas sem `TIME_ANCHORS` utilizáveis caem no fallback
  de relógio (marcador pode sair da vela) — avisar no response.
- **Labels são de TREINO:** `label` (REJECT/BREAK) usa janela futura
  N=40 — em produção/últimas barras do mapa o label é descartado
  (mesmo gate do walker); esperar 0 labels nas barras finais.
- **Não confundir com diagonais:** o usuário ainda associa D0/D13/D17 a
  «reação» — no Dashboard, o botão novo é o que mostra reação de fato.

## 5. Estado congelado (STOP 2026-12-25)

- `sync.ps1` OK no início da sessão (pull+push up-to-date).
- **Nada commitado** nesta janela; sujo alheio intacto (`MQL5/**`,
  `Config/**`, `magic/**`, `mapnew/`, `a.txt`, `ai.txt`, `_tmp_patch7.py`,
  `wyckoff*`, `live_features*`, handoffs F2/ITEM5).
- API uvicorn **viva em :8000 = PID 6632** (filho LISTEN, serviu o
  runVM_only — **não matar**).
- Nenhum teste pesado rodando.
- Pendências antigas continuam: parser do `runVM_only.htm`, Order FAILED
  17/12, guard `ai_drift`, D53+, commit do stage F2/ITEM5 e do estudo
  reação (Commit 2 pedido) — ver `dica.txt`.

## 6. Próximo passo exato

1. `.\sync.ps1` + `git status` (checklist §5 do AGENTS.md).
2. Implementar 3.1 (rota `/touches` + testes) → suítes verdes.
3. Implementar 3.2 (botão no `ZonemapScreen`) → `npm run build`.
4. Smoke real: extrair imagem → ver toques → conferir legenda.
5. Atualizar este handoff + `dica.txt` → stage seletivo → commit
   `[VISIONMAP]` **só com pedido do usuário**.

## 7. Sessão 2026-12-25 «minha vez» item 3.1 — ANÁLISE/LEITURA FEITA,
código NÃO escrito (STOP do usuário «salve tudo em md, vamos continuar
depois»); nada commitado

Checklist §5 executado: `.\sync.ps1` OK (pull+push up-to-date),
`git status` lido (sujo alheio intacto: MQL5/**, Config/**, Dashboard,
magic/**, live_features*, handoffs F2/ITEM5), anúncio `STREAM A`
anexado ao `dica.txt`, handoff + `Colaboradores/CEO/README.md` lidos.
Foco = **item 3.1** (rota `POST /api/zonemap/touches`).

### 7.1 Arquivos LIDOS (base da implementação)

- `PythonAI/api/routes/zonemap.py` (433 linhas, inteiro): padrões a
  espelhar — `ExtractRequest`/`AutoRequest` (pydantic `BaseModel`+`Field`),
  `_resolve_m15` (400 se não `.csv`, **404** se não existe — já pronto p/
  o CSV do plano), jobs `_new_job/_execute/_spawn` + `asyncio.to_thread`,
  resposta `overlay` como `data:image/png;base64,` via
  `base64.b64encode(path.read_bytes())` (ver `_payload:189`),
  `UPLOAD_ROOT`/`DEFAULT_M15`/`ROOT` na raiz do módulo. Router já
  registrado em `PythonAI/api/app.py:165` — nada a registrar à parte.
- `VisionMap/python/touch_audit.py` (532 linhas, inteiro): consumidores
  exatos — `iter_touches(m15, source, n_label=40, warmup=0)` → rows
  (colunas `AUDIT_COLUMNS:73`); `fit_x_by_bar(anchors, m15.index)` →
  `XFit(slope, intercept, max_resid, n_anchors)` ou `None`;
  `render_touch_overlay(zm, img, rows, fit)` → ndarray (legenda já
  embutida); `write_catalog(rows, out_dir)` → `touch_catalog.csv`;
  `touch_point` descarta marcador fora do `roi` do zm. Ancoragem do fit
  (mesma do `main:479`): `map_calibration(zm.get("source",""))[1]` →
  `ref_levels.py:410` (dispatch por stem; default = principal).
- `VisionMap/python/zone_sources.py:365` `build_source(zonemap_path,
  m15)` — aceita path (lê o JSON); **`ZoneMapSource.active()` exige
  `validation.passed=true`** (`:83/:209`) — zonemap reprovado → 0 zonas
  → 0 toques (armadilha: responder com warning, não erro).
- `VisionMap/python/zone_walker.py:216` `_load_ohlcv` = wrapper de
  `load_mt5_csv` (já importado no route como `load_mt5_csv`).
- `VisionMap/python/zone_extractor.py:54` `load_map_calibration` =
  só `map_calibration`; `extract_zones` grava `"source": str(image_path)`
  (`:429/:577`) → **para runs `extract`, `zm["source"]` É o path da
  imagem original salva no run dir** (usar direto no
  `render_touch_overlay`/`imread_u`); runs `auto` com imagem de fundo:
  a imagem fica em `<run_dir>/<stem>.png` (`_save_image`), `source` é
  nome/não-path — procurar no run dir; sem imagem → fundo branco já
  sintetizado no `overlay.png` da run (reusar esse overlay como fundo é
  alternativa válida, decidir na implementação).
- `PythonAI/tests/test_zonemap_routes.py` (347 linhas): helper
  `_client()` = `TestClient(app)` sem lifespan; `_synthetic_chart_b64()`
  p/ fixture de imagem; rotas de teste seguem `assert r.status_code ==
  200, r.text`. `PythonAI/pytest.ini`: `testpaths=tests`,
  `pythonpath=.`.

### 7.2 Decisões de design da 3.1 (fechadas nesta leitura)

1. **Request** `TouchesRequest`: `zonemapPath: str|None`,
   `jobId: str|None` (reuso via `_JOBS[jobId]["result"]["files"]` — o
   job de extract/auto já devolve `files.zonemap`), `m15`, `since`,
   `warmup=0`, `nLabel=40`. Sem nenhum dos 3 → 400 detalhando.
2. **`since` default** = `zm["time_range"]["start"]` (recorte
   `m15.index >= pd.Timestamp(since)` — mesmo corte do CLI `touch_audit`).
3. **Execução** síncrona em `asyncio.to_thread` (toques é barato,
   ~1200 barras), resposta única — sem job/progresso (plano §3.1).
4. **Erros**: zonemap inexistente → **404**; CSV → `_resolve_m15`
   (404/400 já prontos); sem `price_scale` **ou** `time_scale` → **422**
   com detalhe (o `touch_xy_time`/`touch_xy` dependem das duas).
5. **Janela sem barras** (since > fim do CSV) → **200 + `rows=[]` +
   `counts` zerados + `warning`** (regra do plano §3.1, nunca erro).
6. **`fit=None`** (âncoras fora do índice) → 200 com `fit:null` +
   warning «fit indisponível → fallback de relógio» (o
   `render_touch_overlay` já cai no `touch_xy_time` sozinho).
7. **Response**: `rows`, `counts {reject,break,none,buy,sell,total}`
   (contar `label` e `direcao` das rows), `fit {slope,intercept,
   maxResid,nAnchors}|null`, `overlay` dataURL, `warning|null`,
   `files {zonemap,catalog,overlay}` espelhando `_payload`.
8. **`validation.passed=false`** → warning + 0 toques (não 500).
9. Só andam **diagonais** (`iter_touches` filtra `kind=="diagonal"`).

### 7.3 Testes previstos (§3.3 do plano) — NÃO escritos

- positivo: `extract` com `_synthetic_chart_b64()` → `zonemapPath` do
  `files` → `POST /touches` → 200, `overlay` dataURL,
  `sum(counts)==total`, `warning` pode ser null;
- negativo: `since="2030-01-01"` (fora do CSV) → 200 `rows=[]` +
  warning;
- negativo: `zonemapPath` inexistente → 404.
- Suites: `.\PythonAI\.venv\Scripts\python.exe -m pytest
  PythonAI/tests/test_zonemap_routes.py -q` +
  `pytest VisionMap/python/tests -q` (386+) + `cd Dashboard; npm run
  build` (só p/ 3.2).

### 7.4 Estado congelado (STOP)

- Sync OK no início; **nada escrito além deste md + anúncio no
  `dica.txt` + este §7**; sujo alheio intacto; **nenhuma suíte rodada**
  (nada alterado); API uvicorn **viva :8000 = PID 6632 (não matar)**;
  nenhum teste pesado.
- **Retomada:** §6 passo 2 = escrever a rota 3.1 + testes seguindo
  §7.2 → suítes verdes → depois §6 passo 3 (botão 3.2) → smoke →
  commit `[VISIONMAP]` só com pedido.

## 8. Sessão 2026-12-25 «minha vez» — LEITURA + IMPORTS FEITOS, rota
NÃO escrita (STOP «salve tudo em md vamos continuar depois»); nada
commitado

Checklist §5 executado: `.\sync.ps1` OK (pull+push up-to-date),
`git status` lido (sujo alheio intacto), anúncio `STREAM A` já no
`dica.txt` (linha do §7), handoff + `Colaboradores/CEO/README.md`
relidos. Foco = **§6 passo 2** (rota 3.1 + testes).

### 8.1 Arquivos LIDOS nesta janela (base confirmada p/ 3.1)

- `PythonAI/api/routes/zonemap.py` (433 linhas, inteiro) — padrões
  confirmados: `_resolve_m15` (400/404), `_payload` (dataURL via
  `base64.b64encode(path.read_bytes())`), jobs `_new_job/_execute/_spawn`,
  `UPLOAD_ROOT`/`DEFAULT_M15`/`ROOT`; router já em `app.py:165`.
- `VisionMap/python/touch_audit.py` (532, inteiro) — consumidores:
  `iter_touches(m15, source, n_label=40, warmup=0)`,
  `fit_x_by_bar(anchors, m15.index)` → `XFit|None`,
  `render_touch_overlay(zm, img, rows, fit)` → ndarray,
  `write_catalog(rows, out_dir)` → `touch_catalog.csv`; fit ancorado em
  `map_calibration(zm.get("source",""))[1]` (mesmo do `main:479`).
- `VisionMap/python/zone_sources.py` (386, inteiro) — `build_source`
  aceita path; `ZoneMapSource.active()` exige `validation.passed=true`
  (armadilha: zonemap reprovado → 0 zonas → 0 toques = warning, não 500).
- `VisionMap/python/zone_walker.py:216` `_load_ohlcv` = wrapper puro de
  `load_mt5_csv` (já importado no route) — route pode chamar
  `load_mt5_csv` direto.
- `VisionMap/python/market_data.py:63` `load_mt5_csv` — colunas
  open/high/low/close/volume, índice DatetimeIndex naive.
- `PythonAI/tests/test_zonemap_routes.py` (347, inteiro) — helpers
  `_client()`, `_synthetic_chart_b64(width, height)`,
  `assert r.status_code == 200, r.text`.
- `ref_levels.py:410` `map_calibration(path)` → `(path, anchors)`;
  sem match no stem → anchors `None` → `fit_x_by_bar` → `None`.
- `app.py:165` router já registrado — nada a registrar.

### 8.2 ÚNICA alteração no working tree (imports, rota não escrita)

`PythonAI/api/routes/zonemap.py` — topo do módulo ganhou:
`from VisionMap.python.ref_levels import map_calibration`,
`from VisionMap.python.touch_audit import (fit_x_by_bar, iter_touches,
render_touch_overlay, write_catalog)` e
`from VisionMap.python.zone_sources import build_source`.
**Verificado:** `python -c "import api.routes.zonemap"` = **import OK**
(no venv, cwd PythonAI) — sem circularidade; funções ainda não usadas.
Nenhum outro arquivo tocado; nenhum teste rodado (nada de suíte alterado).

### 8.3 Decisões de design re-afirmadas (§7.2 — seguem válidas)

Request `TouchesRequest(zonemapPath|jobId, m15, since, warmup=0,
nLabel=40)`; resolve zonemap (400 sem nenhum, 404 jobId/zonemap
inexistente, 400 job sem result); `since` default =
`zm["time_range"]["start"]`; execução síncrona em `asyncio.to_thread`
(sem job); sem `price_scale`/`time_scale` → 422; janela sem barras →
**200 + `rows=[]` + counts zerados + warning**; `validation.passed=false`
→ warning + 0 toques; `fit=None` → 200 + `fit:null` + warning fallback
de relógio; response `{ok, rows, counts{reject,break,none,buy,sell,total},
fit{slope,intercept,maxResid,nAnchors}|null, overlay dataURL,
warning|null, files{zonemap,catalog,overlay}}`; artefatos gravados no
**dir da run** (`zonemap_path.parent` — reuso p/ MAX_PATH, §4).
Background do overlay: `zm["source"]` se file existir → senão
`<run_dir>/overlay.png` → senão canvas branco de `zm["image_size"]`.
**NaN→None nas rows antes do JSON** (`reaction_atr` pode ser NaN;
`JSONResponse`/browser rejeitam `NaN` cru).

### 8.4 Testes previstos (§7.3) — NÃO escritos

1. positivo: `extract` sintético → `files.zonemap` → `POST /touches` →
   200, `overlay` dataURL, `sum(counts)==total`, `warning` str|null;
2. negativo: `since="2030-01-01"` → 200 `rows=[]` + warning;
3. negativo: `zonemapPath` inexistente → 404;
4. (bom ter) sem `zonemapPath`/`jobId` → 400.
Suites p/ verde: `pytest PythonAI/tests/test_zonemap_routes.py -q` +
`pytest VisionMap/python/tests -q` (386+); `npm run build` só p/ 3.2.

### 8.5 Estado congelado (STOP)

- Sync OK no início da sessão; **apenas** o import editado (§8.2,
  import OK verificado); sujo alheio intacto (MQL5/**, Config/**,
  Dashboard StrategyScreen, magic/**, live_features*, handoffs
  F2/ITEM5, artifacts, etc.); **nenhuma suíte rodada**; API uvicorn
  **viva :8000 = PID 6632 (não matar)**; nenhum teste pesado.
- Pendências antigas inalteradas: parser `runVM_only.htm`, Order FAILED
  17/12, guard `ai_drift`, D53+, stage F2/ITEM5 e estudo reação —
  ver `dica.txt`.
- **Retomada exata:** §8.3 → escrever a rota `POST /touches` logo após
  os imports já deitados (§8.2) → testes §8.4 → suítes verdes → §6
  passo 3 (botão 3.2) → smoke → atualizar este handoff + `dica.txt` →
  commit `[VISIONMAP]` **só com pedido do usuário**.

## 9. Sessão 2026-12-25 «minha vez» §8.5 — ROTA + TESTES + BOTÃO + SMOKE
FEITOS (suítes verdes); commit só com pedido

Checklist §5 executado: `.\sync.ps1` OK (pull+push up-to-date),
`git status` lido (sujo alheio intacto), anúncio `STREAM A` anexado ao
`dica.txt`, handoff §8.5 + `Colaboradores/CEO/README.md` relidos.
Escopo: §6 passos 2–4 (rota 3.1 + testes + botão 3.2 + smoke).

### 9.1 Rota `POST /api/zonemap/touches` (§8.3 implementado)

`PythonAI/api/routes/zonemap.py` (após `post_auto`):

- **`TouchesRequest`**: `zonemapPath|jobId, m15, since, warmup=0,
  nLabel=40` (validação: `nLabel>=1`, `warmup>=0` → 422).
- **`_resolve_touch_zonemap`**: path direto (relativo → ROOT; 404 se
  não existe) ou reuso `_JOBS[jobId]["result"]["files"]["zonemap"]`
  (404 job inexistente, 400 job sem result/zonemap); nenhum dos 2 →
  400.
- **`_run_touches`** (sync, via `asyncio.to_thread`, sem job):
  1. 422 se zonemap sem `price_scale`/`time_scale`;
  2. warning se `validation.passed=false` (ZoneMapSource fica sem
     zonas → 0 toques, nunca 500);
  3. `_resolve_m15` (400/404 já prontos) + recorte
     `since` (default `time_range.start`; Timestamp aware →
     `tz_localize(None)` p/ index naive); **janela vazia → 200 +
     `rows=[]` + counts zerados + warning «janela sem barras no CSV»**;
  4. `build_source` → `fit_x_by_bar(map_calibration(source)[1])`
     (mesma âncora do CLI `main:479`); fit None → 200 + `fit:null` +
     warning «fit indisponível → fallback de relógio»;
  5. `iter_touches` → `write_catalog` + `render_touch_overlay` sobre
     fundo `_touch_background` (`zm["source"]` file → `<run>/overlay.png`
     → canvas branco `image_size`) → grava `touch_overlay.png` no **dir
     da run** (fallback `_NOVO` se arquivo travado, espelho do CLI);
  6. `counts {reject,break,none,buy,sell,total}` (label + direcao);
     **NaN→None nas rows** (`_jsonable_rows` — `JSONResponse`/browser
     rejeitam `NaN` cru);
  7. response `{ok, rows, counts, fit{slope,intercept,maxResid,
     nAnchors}|null, overlay dataURL, warning|null, files{zonemap,
     catalog, overlay}}`; warnings múltiplos unidos por `"; "`.

### 9.2 Testes (§8.4) — 6 novos em `test_zonemap_routes.py`

positivo auto→`zonemapPath` (200, dataURL, labels somam total,
`": NaN"` ausente, files gravados) · reuso via `jobId` (async auto) ·
`since=2030-01-01` → 200 `rows=[]` + warning · zonemap inexistente →
404 · job inexistente → 404 · sem fonte → 400.

**Suites:** rotas **23 passed** · VisionMap **386 passed** ·
PythonAI completo **370 passed + 2 falhas `test_gann_map`
PRE-EXISTENTES** (`dica.txt:600`, alheias a este change) ·
`cd Dashboard; npm run build` **VERDE** (tsc+vite, 632 módulos).

### 9.3 Botão «Ver toques/reações» (`ZonemapScreen.tsx`, §3.2)

- Estado `touches/touchesBusy/touchesError` (reset em novo arquivo e
  nova run); `loadTouches` = `POST /api/zonemap/touches` com
  `zonemapPath` do result;
- no card Resultado: botão âmbar ao lado dos downloads → painel com
  badges `REJECT/BREAK/NONE/BUY/SELL/total` + badge do fit
  (`n ânc · resid px`), `Notice tone="warn"` para o `warning`, overlay
  como `<img>` e **download do `touch_catalog.csv` montado no client**
  (`TOUCH_COLUMNS` espelho de `AUDIT_COLUMNS`, escala CSV mínima).

### 9.4 Smoke real (§6 passo 4) — OK

Script `%TEMP%\opencode\smoke_touches.py` (**TestClient in-process —
uvicorn viva não foi reiniciada por esta sessão**), zonemap real
`zones/zonemap_big_view.json` (source `magic\mapa big view.png`,
janela no CSV):

- `POST /touches` → **200, 288 toques** (REJECT 151 · BREAK 110 ·
  NONE 27 · BUY 144 · SELL 117), **fit 2 âncoras resid ≈0**
  (slope 0,1251), `warning: null`, rows coerentes (ex.: `D13`,
  `angle_deg 63.43`, `ratio 2.0`);
- **legenda conferida na imagem**: `toques=288/288 BUY=144 SELL=117
  toque=27 | cheio=reject X=break vazado=toque puro` = counts da
  resposta; marcadores caindo nas velas (fit correto), rótulos
  `<zona>#<n>` visíveis;
- `since=2030-01-01` → 200 `rows=[]` + warning «janela sem barras» ✓;
- artefatos do smoke em `zones/` **removidos** (eram untracked novos);
  cópia do overlay em `%TEMP%\opencode\smoke_touch_overlay.png`.

### 9.5 Estado / pendências (STOP «salve tudo processo detalhado e para
tudo vamos continuar depois» do usuário)

- **Nada commitado** desta janela. Stage p/ commit `[VISIONMAP]` (só
  com pedido): `PythonAI/api/routes/zonemap.py`,
  `PythonAI/tests/test_zonemap_routes.py`,
  `Dashboard/src/screens/ZonemapScreen.tsx`, este handoff,
  `Colaboradores/CEO/README.md`, `dica.txt`.
- **API :8000 = PID 21884** (python, iniciada 18:03:55 pela sessão
  paralela — o PID 6632 antigo já não existe; verificado via
  `Get-NetTCPConnection`). **Diagnóstico da rota nova no ar (probe
  read-only):**
  - `POST /api/zonemap/extract {}` → **422** = rotas vivas respondendo
    (rota existe, pydantic reclama o campo `image`);
  - `POST /api/zonemap/touches {}` → **405 vazio**;
  - `POST /api/zonemap/nao-existe-rota {}` → **405 vazio** (igual);
  - `GET /api/zonemap/jobs` → **200** (instância saudável);
  - **Causa do 405:** `app.py:217` monta o SPA
    (`StaticFiles(directory=Dashboard/dist)` em `"/"`, montado DEPOIS
    dos routers) — POST sem rota registrada cai no mount e o
    StaticFiles devolve 405. Se a rota `/touches` estivesse carregada,
    o handler responderia **400** («informe zonemapPath ou jobId»).
  - **Conclusão: a instância viva NÃO tem a rota nova** (iniciada
    18:03, anterior às edições desta sessão) → **restart da uvicorn
    necessário** para `POST /touches` ir ao ar (decisão/pedido do
    usuário — «não matar» vinha como regra das sessões anteriores).
    Enquanto isso, o botão novo do Dashboard receberá 405 → erro
    mostrado no painel (tratado, sem crash).
- Sujo alheio intacto (MQL5/**, Config/**, StrategyScreen, magic/**,
  live_features*, handoffs F2/ITEM5, artifacts, etc.); nenhum teste
  pesado rodando; linha paralela `HANDOFF-TOUCH-AUDIT-GRANDE-M15` no
  `dica.txt`/README intocada (esta sessão só leu/inseriu entrada nova
  no topo do README).
- **Retomada exata:** (1) pedir/reiniciar uvicorn :8000 → probe
  `POST /touches {}` → esperado **400**; (2) smoke via Dashboard
  (botão real) ou curl com zonemapPath; (3) commit `[VISIONMAP]` do
  stage acima **só com pedido do usuário**.

## 10. Sessão 2026-12-26 — UVICORN RE-SUBIDA + PROBES + SMOKE HTTP OK
(§9.5 retomada itens 1–2 concluídos; commit segue só com pedido)

Checklist §5 executado: `.\sync.ps1` OK (pull+push up-to-date),
`git status` lido (sujo alheio intacto), anúncio `STREAM A` anexado ao
`dica.txt`, handoff §9.5 + `Colaboradores/CEO/README.md` relidos.

### 10.1 Estado encontrado (nada a matar)

- **PIDs 17584/21884 já não existiam** e a porta 8000 estava **sem
  listener** — a uvicorn tinha morrido entre 25/12 22:53 e o início
  desta sessão (log `api_run.20261225.20261225.225326.err.log` = o
  último boot do PID 17584). Restart = **subir de novo**, sem
  `taskkill` nenhum (rastro de colisão `taskkill /T` → terminal64
  filho morto, dica:676, evitado).
- Verificado antes do boot: **0 `terminal64`/`metatester64`/python**
  vivos — nenhum teste pesado em paralelo.

### 10.2 Boot (receita padrão, §6 passo 1)

`Start-Process PythonAI\.venv\Scripts\python.exe -m uvicorn
api.app:app --host 127.0.0.1 --port 8000` com **cwd=PythonAI**
(armadilha da raiz = `ModuleNotFoundError: api`, dica:676) →
redirect `api_run.20261226.{log,err.log}`. Padrão redirector
conhecido: pai **7436** (venv) → filho **12488** (system python,
**LISTEN :8000**); boot limpo em ~6 s (`Application startup complete`).

### 10.3 Probes (rota nova confirmada NO AR)

| Probe | Antes (§9.5) | Agora | Esperado |
|---|---|---|---|
| `GET /api/zonemap/jobs` | 200 | **200** `{"jobs":[]}` | 200 ✓ |
| `POST /api/zonemap/touches {}` | **405** (SPA mount) | **400** `{"detail":"informe zonemapPath ou jobId"}` | 400 ✓ |
| `POST /api/zonemap/extract {}` | 422 | **422** (pydantic `image`) | 422 ✓ |
| `GET /ai/guard` | 200 | **200** (blocked `ai_drift`, hit 0.59 — pre-existente) | 200 ✓ |
| `POST /touches` zonemap inexistente | — | **404** `zonemap nao encontrado: …` | 404 ✓ |

O 400 é a prova de assinatura: se a rota não estivesse carregada o
mount SPA devolveria 405 (§9.5).

### 10.4 Smoke HTTP real (idêntico ao §9.4 in-process)

`POST /touches {"zonemapPath":"VisionMap/python/zones/zonemap_big_view.json"}`
→ **HTTP 200, 640.138 B**:

- **counts: REJECT 151 · BREAK 110 · NONE 27 · BUY 144 · SELL 117 ·
  total 288** (bate exato com §9.4);
- `rows` 288 · `fit` slope 0,1251 / intercept −6,44 / maxResid ~1e-13 /
  **2 âncoras** · `warning: null` · `overlay` dataURL
  `data:image/png;base64,…` (518.994 chars);
- primeira row `D13 REJECT sell angle 63.43 ratio 2.0` (coerente);
- `files.*` = artefatos gravados no **dir do zonemap**
  (`VisionMap/python/zones/touch_{catalog.csv,overlay.png}`) —
  **removidos após o smoke** (regeneráveis, precedente §9.4);
  `zonemap_minmap_m15big.json` (linha paralela) intocado.

### 10.5 Estado (STOP desta etapa)

- API :8000 **viva com a rota nova** (pai 7436 → filho 12488 LISTEN,
  logs `api_run.20261226.*`); botão do Dashboard agora recebe 200/400
  em vez de 405.
- **Nada commitado.** Stage p/ commit `[VISIONMAP]` (só com pedido):
  `PythonAI/api/routes/zonemap.py`, `PythonAI/tests/test_zonemap_routes.py`,
  `Dashboard/src/screens/ZonemapScreen.tsx`, este handoff (§9+§10),
  `Colaboradores/CEO/README.md`, `dica.txt`.
- Sujo alheio intacto (MQL5/**, Config/**, StrategyScreen, magic/**,
  live_features*, handoffs F2/ITEM5, artifacts, `zonemap_minmap_m15big.json`,
  etc.); nenhum teste pesado rodando; pendências antigas inalteradas
  (parser `runVM_only.htm`, Order FAILED 17/12, marcadores em pivo
  (§3), D53+, guard `ai_drift`).
- **Restante:** (1) commit do stage **só com pedido do usuário**;
  (2) smoke opcional pelo botão real do Dashboard (mesma rota, já
  provada por HTTP).

## 11. Sessão 2026-12-27 — COMMIT `6d7486f` + UVICORN RE-SUBIDA PÓS-COMMIT

Pedido do usuário ("sim, commitar stage agora") = stage §3 do
HANDOFF-TOUCH-AUDIT-GRANDE-M15 commitado como **`6d7486f`** (22
arquivos, incl. esta rota + `ZonemapScreen` + testes) + registro
`712c8a2`, ambos pushados. Suítes antes do commit: VisionMap **394
passed**, PythonAI **370 passed + 2 pre-existentes** `test_gann_map`,
`npm run build` verde.

### 11.1 Boot (porta livre, 0 python/teste antes)

- Instância anterior (pai 9620 antigo? não — a anterior já tinha
  morrido; `:8000` **sem listener** no probe pré-commit).
- Boot receita padrão (cwd=`PythonAI`, venv
  `-m uvicorn api.app:app --host 127.0.0.1 --port 8000`):
  pai **9620** → filho **17368 LISTEN :8000**; logs
  `api_run.20261226.0054.{out,err}.log`; startup ~15 s (o boot roda o
  fold do `ai_drift` no stdout do log).

### 11.2 Probes

- `POST /api/zonemap/touches {}` → **400**
  `{"detail":"informe zonemapPath ou jobId"}` = **rota no ar** (era
  405 quando fora);
- `POST /api/zonemap/extract {}` → 422 · `GET /ai/guard` → 200
  (`blocked=true reason=ai_drift hit_rate=0.59` — pendência
  **guard ai_drift**, ver dica);
- path real dos jobs = **`GET /api/zonemap/jobs`** (meus probes
  `/jobs` e `/api/jobs` davam 404 = erro do probe, não bug).

### 11.3 Smoke 1 (default `m15=dataset/XAUUSD_M15.csv`) — degradação

200 mas **0 toques + `fit: null` + warning fallback**. Causas
diagnosticadas (comportamento, não bug da rota):

1. **CSV canônico acaba 20/12 23:00**; o mapa minmap M15 grande cobre
   17→25/12 → só **1 das 6 âncoras** cai no CSV (< 2 = `fit_x_by_bar`
   → None);
2. janela 18–20/12 (recorte abaixo) sem toques nas diagonais;
3. **`cut` default = `time_range.start` = `2026-12-18T14:05Z`**
   (wall-clock do `fit_time_scale` — o campo `time_range` do JSON
   **não** foi corrigido pelo fix D2/§8.4; o `ZoneMapSource` recalcula
   `t0` por âncora, mas o recorte do route usa o campo cru → perde
   ~86 barras da borda esquerda). Registrado como achado; mudar o
   `cut` exige análise/teste (não fazer sem pedido).

### 11.4 Smoke 2 (CSV da janela + `since=17/12`) — PERFEITO

`POST /touches {"zonemapPath": …minmap_m15big.json,
"m15":"%TEMP%\\opencode\\XAUUSD_M15_window.csv",
"since":"2026-12-17T00:00:00"}` → **HTTP 200**:

- **counts: REJECT 77 · BREAK 54 · NONE 12 · BUY 48 · SELL 83 ·
  total 143** = idêntico ao CLI do §3 (mesmo mapa, mesmos dados);
- `fit` **slope 2.405056 / maxResid 0.266 / 6 âncoras** = idêntico ao
  §8.11; `warning: null`; `overlay` dataURL 683.542 chars;
- primeira row com **`wick_bar=77 wick_price=3719.355`** = colunas
  §3 vivas na API;
- artefatos do smoke (`zones/touch_catalog.csv` +
  `zones/touch_overlay.png`) **removidos após o smoke** (untracked,
  precedente §10.4).

### 11.5 Estado

- API :8000 **viva** (pai 9620 → filho 17368) com a rota em `6d7486f`.
- **Para mapas com janela além de 20/12:** passar `m15` = CSV da
  janela (`%TEMP%\opencode\XAUUSD_M15_window.csv`, 2268 barras
  20/11→24/12) e `since` explícito.
- Próxima pendência da lista: **parser `runVM_only.htm`** →
  Order FAILED 17/12 → guard `ai_drift` → D53+.
- Sujo alheio intacto; nenhum teste pesado rodando.

## 12. Sessão 2026-12-27 — `kinds` diagonal/horizontal (toggle D/H)

Pedido do usuário (plano aprovado com «sim»): o motor de toques passa a
aceitar **horizontais** além das diagonais, com toggle no Dashboard —
`diag_leg_study` (pernas) e `DECISIONS.md` **fora de escopo**.

### 12.1 Motor — `VisionMap/python/touch_audit.py`

- **`TOUCH_KINDS = ("diagonal", "horizontal")`** e
  **`iter_touches(..., kinds=("diagonal",))`**: default = comportamento
  antigo **byte a byte** (testes e CLI `main` intactos — nenhum chamador
  existente passa `kinds`, `diag_leg_study` continua só diagonais).
  `ValueError` em kind desconhecido (`kinds invalido`) ou `kinds` vazio
  (`kinds vazio`); o filtro é `z.kind in kinds_set` no loop.
- Horizontal = `Zone` de preço constante (`_const_zone`), então
  **episódio/lado/label/wick/reação funcionam igual** (mesmo código);
  `zone_kind` da linha identifica o tipo. Com H0 e D0 no mesmo preço,
  saem 2 episódios por visita (um por kind), com `n_toque_na_zona`
  independente.
- **`touch_legend(rows, counts, drawn)`** (função testável): base =
  legenda antiga **exata** quando não há toque horizontal (overlays
  antigos unchanged); com toque horizontal ganha o sufixo
  **`| D=n H=m`** (contagens por `zone_kind` em `rows` = catálogo
  inteiro, não só marcadores no ROI). `render_touch_overlay` passou a
  usá-la.

### 12.2 Rota — `PythonAI/api/routes/zonemap.py`

- **`TouchesRequest.kinds: list[str] | None`** — `None` →
  `["diagonal"]`; `_resolve_kinds` valida ∈ {diagonal, horizontal} e
  **`[]` ou inválido = 422** (checado antes de resolver o zonemap).
- `_run_touches(..., kinds)` repassa ao motor; **`counts` ganhou
  `diagonal`/`horizontal`** (soma por `zone_kind` das rows) e a
  resposta **ecoa `kinds`**.
- Docstring/módulo e comentário da seção atualizados.

### 12.3 Dashboard — `Dashboard/src/screens/ZonemapScreen.tsx`

- **Toggles `Diagonais` / `Horizontais`** (ambos ON por padrão; o
  último ativo não desliga — sempre ≥1 kind).
- **Auto:** ao terminar o extract/auto (`status=done`) roda os toques
  sozinho e mostra o PNG; o botão vira **«Recalcular toques»**.
- Trocar o toggle **recalcula se já houver resultado**;
  `touchesId.current` descarta respostas obsoletas (toggle rápido ou
  nova run durante o voo).
- **Badges `D n` / `H m`** ao lado de REJECT/BREAK/NONE (além de
  BUY/SELL/total/fit).

### 12.4 Testes + suítes (§4)

- VisionMap `test_touch_audit.py` **+7**: default só D0; `kinds` ambos
  = 4 episódios D0/H0 (mesmo preço, label/lado/bars iguais);
  somente-horizontal; kinds inválido/vazio = `ValueError`; 3 do helper
  da legenda (base exata sem H, `| D=2 H=2` com H, `| D=0 H=2`
  horizontal-only).
- PythonAI `test_zonemap_routes.py` **+3**: `kinds` ecoado +
  `diagonal+horizontal == total == len(rows)` + contagem por row;
  `["foo"]` = 422; `[]` = 422. Teste da janela vazia ajustado
  (igualdade exata de `counts` agora com `diagonal:0, horizontal:0`);
  default inalterado assertado (`kinds == ["diagonal"]`, só diagonais).
- **Suítes:** VisionMap **408 passed** (110s) · PythonAI **373 passed
  + 2 pre-existentes `test_gann_map`** (dataset × âncora do mapa
  desenhado — fora do escopo, não relacionado) · **`npm run build`
  verde** (632 módulos, warning pré-existente de chunk >500 kB).

### 12.5 Estado / pendências (STOP 2026-12-27 do usuário)

- **NADA COMMITADO.** STAGE seletivo p/ PEDIDO (re-ler `git status`):
  `VisionMap/python/touch_audit.py`, `VisionMap/python/tests/test_touch_audit.py`,
  `PythonAI/api/routes/zonemap.py`, `PythonAI/tests/test_zonemap_routes.py`,
  `Dashboard/src/screens/ZonemapScreen.tsx`, este handoff,
  `Colaboradores/CEO/README.md`, `dica.txt`.
- **RESTART uvicorn :8000 FEITO** (pedido «Sim, reiniciar agora»):
  a API já tinha morrido sozinha (porta sem LISTEN, 0 pythons — nada
  morto por mim); 1ª tentativa falhou por cwd errado (raiz →
  `ModuleNotFoundError: No module named 'api'`, log
  `api_run.20261227.170446.*`); 2ª com a receita padrão (cwd=`PythonAI`)
  = pai **18392** → filho **7444 LISTEN :8000**, logs
  `api_run.20261227.170535.{out,err}.log` (startup ~15 s, fold do
  `ai_drift` no err.log).
- **Probes p/ restart (rota nova VIVA):**
  `GET /api/zonemap/jobs` = 200 · `GET /ai/guard` = 200 ·
  `POST /touches {}` = **400** (inalterado) ·
  `POST /touches {"kinds":["foo"]}` = **422** ·
  `POST /touches {"kinds":[]}` = **422** — só payloads inválidos
  (400/422), nenhum artefato de smoke gravado.
- **`sync.ps1` no início da janela:** pull OK, **push falhou por rede**
  (github.com:443 timeout/reset) — repetir antes de commitar.
- Sujo alheio intacto (MQL5/**, Config/**, StrategyScreen, DECISIONS.md,
  live_features*/run_weekly_retrain, handoffs F2/ITEM5, magic/**,
  untracked). Nenhum teste pesado rodando.
- **Retomada exata:** (a) PEDIDO do commit do stage acima (só
  `[VISIONMAP]`, stage seletivo, suítes re-rodadas na hora); (b)
  pendências da lista: Order FAILED 17/12 (diagnosticado), guard
  `ai_drift` (hit 0.59 < floor 0.736, blocked=true), D53+ em
  DECISIONS (D52 atual); (c) opcional: smoke HTTP real do `/touches`
  com `kinds` em mapa válido (não feito — só probes 400/422).

### 12.6 Retomada 2026-12-27 (commit `d75619f` + smoke real com `kinds`)

- **PEDIDO do usuário = COMMIT do stage da §12.5** → `d75619f`
  `[VISIONMAP]` pushado (`61afaff..d75619f` via `sync.ps1`, push que
  tinha falhado por rede na janela anterior repetiu OK). Stage
  seletivo 8 arquivos idêntico ao da §12.5; suítes re-rodadas na
  hora antes do commit: **VisionMap 408 passed (104 s)** ·
  **PythonAI 373 passed + 2 `test_gann_map` pre-existentes (231 s)** ·
  `npm run build` verde (`dist/index.html` re-gravado).
- **Smoke HTTP real do `/touches` com `kinds` (opcional, FEITO):**
  `POST /api/zonemap/touches` com
  `zonemapPath=VisionMap/python/zones/zonemap_minmap_m15big.json`,
  `m15=%TEMP%\opencode\XAUUSD_M15_window.csv` (2268 barras),
  `since=2026-12-17`, `kinds=["diagonal","horizontal"]` → **200**:
  `kinds` ecoado `diagonal,horizontal`; counts **diagonal=143 +
  horizontal=112 = total 255** (143 = idêntico ao smoke2 §11.4/CLI
  §3 = zero regressão do default); reject 129 / break 103 / none 23
  (soma 255 ✓), buy 96 / sell 136; fit slope **2.405056** maxResid
  **0.266** (idêntico §8.11); warning null; row0 = `zone_kind`
  horizontal com `wick_bar`/`wick_price` vivos; 112 rows horizontais
  no catálogo. Artefatos do smoke (`zones/touch_catalog.csv` +
  `touch_overlay.png`) **REMOVIDOS** após o teste (padrão §10.4);
  `zones/auto/zonemap_auto_20261215.json` intocado.
- **Pendências da lista — estado pós-smoke:** (1) **guard `ai_drift`**
  probe `GET /ai/guard`: `overdue 0` (pós-D53), `resolved 1890`,
  **`hit_rate 0.59` inalterado**, `blocked=true`, `age 10.29d`,
  modelo `zone_model_v2` — disposition = **D54 ACEITAR drift
  provisoriamente** (entrada escrita, 3 critérios de reabertura);
  (2) **D53+**: D53 (canonicalização, commit `61afaff`) + D54
  (retrain `gate_failed` no dado fresco) **já escritos em
  `VisionMap/DECISIONS.md`** (139 linhas sujas, aguardando PEDIDO de
  commit junto com `run_weekly_retrain.py` (`RETRAIN_DATASET=20261227`),
  `weekly_retrain_audit.jsonl` e `zones/auto/zonemap_auto_20261215.json`);
  (3)   **Order FAILED 17/12**: diagnosticado (§8.12/§8.13 — anomalia
  do simulador do tester, EA descartado); **decisão do usuário
  27/12 = «só documentar»** — sem run de *real ticks* e sem filtro
  de sessão no EA (MQL5 stream pausada). Pendência **FECHADA** como
  documentada; §8.13/(i)-(ii) ficam como futuro se o 10018 voltar
  a aparecer.

### 12.7 Diagnostico 0 toques no Dashboard + plano B+C aprovado (STOP 27/12)

> STATUS: **DIAGNOSTICO COMPLETO, PLANO APROVADO PELO USUARIO
> (question: "B+C estrutural"), NADA IMPLEMENTADO, NADA COMMITADO.**

- **Sintoma:** usuario subiu XAUUSD_M15_17.12_TO_25.12.2026 no
  Dashboard (job 8cb7d21d06ff, 20:41) -> extract OK -> auto
  POST /touches = 200 mas **0 toques** (tabela vazia, overlay sem
  marcadores). Reproduzido: POST /touches {jobId} = counts todos 0,
  fit vazio, warning `fit indisponivel - fallback de relogio`.
- **Causa (caso degradado do smoke1 �11.3, agora com a causa
  exata quantificada):**
  1. default m15 = dataset/XAUUSD_M15.csv = 33691 barras
     **2025-07-18 04:45 -> 2026-12-20 23:00**; o mapa cobre
     **17->25/12** -> so **1 ancora** (18/12 16:15) dentro do CSV ->
     `fit None` -> mapeamento wall-clock atravessa o fim de semana
     = slope das diagonais distorcido = **0 intersecoes**;
  2. cut default = `time_range.start` cru = **18/12 14:05Z**
     (wall-clock �8.8, +21.5h do verdadeiro 17/12 16:37).
- **Prova (mesmo job, CSV da janela `%TEMP%\opencode\
  XAUUSD_M15_window.csv` 20/11->24/12):** `since=2026-12-18` ->
  **138 toques, fit OK, warning null**; `since=2026-12-21` -> 122;
  `since=2026-12-17` -> 143 (= smoke2 �11.4). Dado fresco resolve.
- **Plano APROVADO (question do usuario):**

  **(B) fetch MT5 na rota:** quando `req.m15 is None` (default) e o
  CSV nao cobre `time_range.end`, buscar M15 do terminal via
  `Mt5BarsProvider.m15_range` (`live_features.py:363`; `_api` =
  MetaTrader5 + `api.mt5_client.TERMINAL_PATH`; o retrain ja roda
  `m15:live` dentro do processo API = infra viva). Symbol
  **XAUUSDm** (precedente `fetch_m15_window.py`). Range
  `from = raw_start - 2d`, `to = now + 1d`. Se fetch falhar ->
  manter CSV + warning `terminal indisponivel - toques podem
  faltar`. Helper `_fetch_touches_m15` **monkeypatchavel** (nunca
  `mt5.initialize` em teste: fixtures de teste usam auto zonemap
  01-10/12 = cobertos pelo CSV -> nao disparam o fetch).

  **(C) cut corrigido:** `since=None` -> cut = **t0 D2-corrigido**
  via probe `build_source(zonemap_path, m15).t0`
  (`zone_sources.py:137` corrige t0 com anchors+roi; sem anchors ->
  fallback `time_range.start` cru = comportamento atual). `since`
  explicito = inalterado. Probe = 2o build so no path default (ms).

- **Codigo alvo:** `PythonAI/api/routes/zonemap.py` `_run_touches`
  (559-654) + `post_touches` (657-667, passar
  `default_csv = req.m15 is None`) + `_resolve_m15` (282, sem
  mudanca). Testes novos em `PythonAI/tests/test_zonemap_routes.py`:
  (1) gap do CSV -> fetch chamado (monkeypatch) e toques aparecem;
  (2) fetch falha -> warning de cobertura, comportamento antigo;
  (3) cut default usa t0 corrigido (anchors + time_range.start errado
  -> recorte no t0 real).
- **Pos-implementacao:** suites PythonAI (373 + 2 pre-existentes
  `test_gann_map`) -> **restart uvicorn :8000 (PEDIDO)** -> probe
  `POST /touches {jobId: 8cb7d21d06ff}` = esperado ~138 toques ->
  docs + **stage p/ PEDIDO** (zonemap.py, test_zonemap_routes.py,
  handoff, README, dica). Commit so com PEDIDO.
- **Estado:** API :8000 viva (PID 7444, nao matar); job
  `8cb7d21d06ff` em memoria; nenhum teste pesado; sujo alheio
  intacto.
