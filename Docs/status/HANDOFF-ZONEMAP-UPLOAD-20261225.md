# HANDOFF-ZONEMAP-UPLOAD-20261225

**Data:** 2026-12-25 · **Stream:** A (+ Dashboard, stream C orfã — §1) · **Status:** implementado, testado, NÃO commitado (commit só com pedido)

## 1. Origem e objetivo

`dica.txt:287` — `PEDIDO/PENDENTE (CEO 2026-12-19)`: script automático no Dashboard que recebe **imagem de gráfico** e gera/zona-traça o zonemap automaticamente (auto_zonemap + overlay), para área de estudo: envio de imagens para aula, teste e novos gráficos a percorrer.

Bloqueio anotado em 19/12: CSV M15 terminava em 15/12 enquanto a imagem era 17–19/12 → faltavam dados MT5 frescos para alinhar. **Resolvido:** `dataset/XAUUSD_M15.csv` hoje cobre até `2026-12-20 23:00`, dentro do range das imagens de 17–19/12.

## 2. Decisões de design (antes do código, §4.1)

| Ponto | Decisão | Alternativa rejeitada / motivo |
|---|---|---|
| Transporte do upload | **base64 em JSON** (`POST /api/zonemap/extract`, `/auto`) | `multipart/form-data` exige `python-multipart`, **ausente no venv** (verificado); adicionar dependência viola §4.2 sem aviso prévio. Base64 usa o `apiPost` fino já existente no Dashboard, cap 24 MB. |
| Duas vias | `extract` = `zone_extractor` analisa a própria imagem; `auto` = `auto_zonemap` gera de pivots M15 e usa a imagem como **fundo** do overlay (`--bg-image`) | Uma via só perderia metade do fluxo pedido: o PEDIDO cita explicitamente `auto_zonemap + overlay`; `zone_extractor` é a via de leitura da imagem (linhas/diagonais/gate Gann ±20%). |
| Callbacks pesados | `asyncio.to_thread` para `extract_zones` / `build_auto_zonemap` / `_render_overlay_png` | Chamar no event loop congelaria `/api/status` e `/ws` (1 Hz) durante a análise. |
| Execução do VisionMap | **in-process** (import das funções), não subprocess CLI | Reusa `load_map_calibration` (dispatch D16), `extract_zones`, `write_overlay`, `build_auto_zonemap`, `_render_overlay_png` sem duplicar parsing/argparse nem depender de `python.exe` externo. |
| Artefatos | `VisionMap/output/upload/<stem>_<YYYYmmdd-HHMMSS>/` com `imagem.png`, `zonemap.json`, `overlay.png` | Evita sobrescrever `VisionMap/output/overlays/` (usado por backtests/handoffs anteriores). Overlay também volta embutido como `data:image/png;base64,...` para o `<img>` do Dashboard. |
| Janela do `auto` | `start`/`end` opcionais, default = CSV inteiro (causal: apenas barras `<= end`) | Permite recortar ao período da imagem e não injetar futuro. |

## 3. Contrato da API (`PythonAI/api/routes/zonemap.py`, registrado em `PythonAI/api/app.py`)

### `POST /api/zonemap/extract`
Body: `{ "image": "<dataURL ou base64>", "name": "mapa.png" }`

106 → `extract_zones` com `ref_levels, time_anchors = load_map_calibration(image_path)` → `write_overlay(zm, imread_u(path), run_dir/"overlay.png")` → grava `zonemap.json`.

### `POST /api/zonemap/auto`
Body: `{ "image"?: "<dataURL>", "name"?, "m15"?: "dataset/XAUUSD_M15.csv", "start"?: "YYYY-MM-DD", "end"?: "YYYY-MM-DD" }`

`load_mt5_csv` → `build_auto_zonemap(df, start=, end=, source_name="<auto:...>")` → `_render_overlay_png(zm, run_dir/"overlay.png", bg_path=image_path)`. Sem `image`, o fundo é a grade branca sintética padrão do `auto_zonemap`.

### Resposta comum (200)
```json
{
  "ok": true,
  "mode": "extract" | "auto",
  "summary": {"horizontals":..,"verticals":..,"diagonals":..,"zones":..,"nodes":..,
              "refMatched":..,"refTotal":..,"passed":..,"pivots":..,"timeRange":{..}},
  "zonemap": { ... },
  "overlay": "data:image/png;base64,...",
  "files": {"dir": "...", "zonemap": "...", "overlay": "..."},
  "m15": "..."   // só no modo auto
}
```
Erros: `400` base64 inválido/vazio ou `m15` não-`.csv`; `404` CSV inexistente; `413` imagem > 24 MB; `500` falha do extrator com `detail` legível.

### Progresso real (`?wait=false`, adicionado 2026-12-25)

`POST /api/zonemap/{extract,auto}?wait=false` → `202 {"jobId": ...}` com a execução em thread daemon; polling `GET /api/zonemap/jobs/{jobId}` devolve `{status: queued|running|done|error, pct, stage, steps[], elapsedSec, result, error}` (pct monotono ≤ 99; 100 só quando a API conclui; máx. 32 jobs, LRU). `GET /api/zonemap/jobs` lista os últimos. `extract_zones` e `build_auto_zonemap` ganharam callback `progress(pct, stage)` que reporta as fases reais do cálculo (carregar imagem → ROI → horizontais → verticais → calibrar escalas → diagonais Gann ±20% com sub-progresso interno → zonas de tempo → overlay).

### Categorização por nome do arquivo (pedido do usuário 2026-12-25, opção "inferir do nome")

`_infer_category(name)` tokeniza o stem do arquivo enviado e procura um timeframe da lista branca (`M1..M45`, `H1..H8`, `D1/D2`, `W1/W2`, `MN1`, case-insensitive); **symbol** = token anterior com ≥3 chars e ≥2 letras. A run vai para `VisionMap/output/upload/<SYMBOL>/<TIMEFRAME>/<stem>_<ts>/`:

- timeframe sem symbol anterior → pasta `Geral/<TF>/`; **sem** timeframe no nome → layout plano de antes (`upload/<stem>_<ts>/`);
- modo `auto`: sem match no nome da imagem a categoria sai do próprio CSV (`XAUUSD_M15.csv`) e o timeframe default é `M15` (contrato do modo = pivots M15);
- resposta ganha `category: {symbol, timeframe, inferred}` e **toda** run grava `meta.json` (mode, source, symbol, timeframe, created, summary, timeRange, files) — o índice "com todas as informações" da extração.

## 4. Dashboard (`Dashboard/src/screens/ZonemapScreen.tsx`, aba `Zonemap` em `App.tsx`)

- `<input type="file" accept="image/*">` → `FileReader.readAsDataURL` → preview da imagem enviada.
- Alternância **Extrair da imagem** / **Auto-zonemap (CSV M15)**; no modo `auto`, campos opcionais CSV M15 / início / fim.
- Botão **Gerar zonemap** → `apiPost('?wait=false')` → polling do job a 200 ms → badges `H/V/D/Z/N`, pivots, `REF matched/total`, janela causal → `<img src={result.overlay}>` → download de `overlay.png` e `zonemap.json`, mais caminho dos artefatos no disco.
- **Card de progresso profissional** (mesmo extração/auto): barra com `role="progressbar"`, etapa atual real em destaque, ETA derivado de `pct × elapsed`, histórico das últimas 6 etapas (pct/etapa/tempo, atual em branco, anteriores esmaecidos), estado "na fila" com barra pulsante, badge com % e título por modo; guarda de `runId` evita pintar resultado de run anterior; botões/inputs desabilitados enquanto `busy`.
- **Badge da categoria** no card de resultado: `SYMBOL · TIMEFRAME` (tone accent) quando a resposta traz `category.timeframe` — ex.: `XAUUSD · M15`; sem categoria, só os badges H/V/D/Z/N de sempre.
- Busy state (`Spinner`), erros em `<Notice tone="error">`, nenhuma dependência nova no `package.json`.

## 5. Validação executada

| Comando | Resultado |
|---|---|
| `pytest PythonAI/tests/test_zonemap_routes.py -q` | **16 passed** (8 do fluxo upload: positivos extract/auto+sem-imagem+nome longo e negativos base64 inválido/vazio/CSV ausente/não-CSV; 4 do progresso: `extract`/`auto` async reportando progresso real, `jobs/{id}` 404 e `jobs` listando concluídos; 4 da categorização: `_infer_category` unit, extract categorizado `XAUUSD/M15/` + `meta.json`, sem-TF no nome = layout plano, auto default `XAUUSD/M15` vindo do CSV) |
| `pytest VisionMap/python/tests -q` | **380 passed** |
| `pytest PythonAI/tests -q` | **363 passed, 1 skipped, 2 failed** — `test_gann_map.py` **pré-existentes** por dataset ampliado (`bot_price` 3426.481 esperado vs 3570.683 atual; registrado em `dica.txt:600`), sem relação com esta mudança |
| `cd Dashboard; npm run build` | **VERDE** (`tsc -b && vite build`, 632 módulos, dist 729 KB js + 25 KB css, 2.26 s; warning chunk >500 kB pré-existente) |
| Smoke manual via `TestClient` | extract 0.3 s (H=4/V=2), auto 1.8 s (H=37/D=12/N=271/pivots=177), erros 400/404 OK |

## 6. Como usar / próximos passos

1. **Reiniciar o uvicorn** em `127.0.0.1:8000` — o processo atual roda o código antigo e não tem as rotas novas. Não foram mortos processos de outras sessões ativas; critério de unicidade do uvicorn do `HANDOFF-ITEM5` §4.6/§4.7 deve ser respeitado ao reiniciar.
2. Abrir o Dashboard (`http://127.0.0.1:8000` serve `Dashboard/dist` recém-buildado), aba **Zonemap**, enviar a imagem e escolher o modo.
3. Conferência visual de uma imagem real de aula (17–19/12) nos dois modos; ajustar calibração D16/ROI por nome de arquivo se necessário (dispatch em `VisionMap/python/ref_levels.py`, não tocado aqui).
4. **Commit só com pedido.** Stage exato:
   - `PythonAI/api/app.py`
   - `PythonAI/api/routes/zonemap.py`
   - `PythonAI/tests/test_zonemap_routes.py`
   - `Dashboard/src/App.tsx`
   - `Dashboard/src/screens/ZonemapScreen.tsx`
   - `Docs/status/HANDOFF-ZONEMAP-UPLOAD-20261225.md`
   - `dica.txt`

   Prefixo: `[VISIONMAP]` ou `[DASH]` (mistura streams → só com pedido do usuário, §3.7). `VisionMap/output/upload/` é artefato gerado (não stagear); `Dashboard/dist` é gitignored. Sujo alheio intacto: `MQL5/**`, `Config/**`, `magic/**`, `mapnew/`, `a.txt`, `ai.txt`, `_tmp_patch7.py`, `wyckoff*`.
