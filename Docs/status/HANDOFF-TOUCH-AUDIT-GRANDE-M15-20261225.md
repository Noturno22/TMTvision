# HANDOFF — Touch audit do estudo 23–24/12 + calibração do mapa maior M15 (2026-12-25)

> **Status:** PARTE 1 (touch audit do estudo) **FEITA** (artefatos versionados,
> não commitados); PARTE 2 (mapa maior `XAUUSD_M15 17.12 TO 25.12.2026 .png`)
> **CALIBRAÇÃO + EXTRACT + FIX D2 + TOUCH_AUDIT FEITOS (§8):** refs + âncoras
> em `ref_levels.py`, extract REF 16/16 → `zones/zonemap_minmap_m15big.json`
> (com `time_anchors`), achado `time_range` dessincronizado (§8.8) resolvido
> pelo fix D2 no `ZoneMapSource` (§8.10/§8.11), touch_audit **145 toques** +
> sanidade vs estudo **PASSOU** (§8.11) — **commit `8084712` PUSHADO** (stage
> §8.11 executado pela janela paralela 26/12 19:56, verificado 17/17 arquivos).
> Pendências da lista avançadas em **§8.12** (uvicorn re-subido, parser
> `runVM_only.htm` feito, Order FAILED 33×`10018` investigado, guard
> `ai_drift` = D53+ pendente) e refinadas em **§8.13** (re-investigação
> independente: cross-validação do parser, padrão semanal Qui–Sex da
> janela 10018 vs agenda oficial Exness, anomalia da sessão do
> simulador, impacto +17 entradas e trailing #130 ≈ +59$). Parado por
> STOP do usuário («salve tudo processo detalhado e para tudo vamos
> continuar depois») 2026-12-27 02:05. Stream A (CEO/opencode); retomada
> 2026-12-26 (§8).

## 1. Contexto / pedidos do usuário

1. «goo» — rodar `touch_audit`/`diag_leg_study` sobre
   `zones/zonemap_estudo_reacao.json` para medir as reações (círculos
   vermelhos/azuis) em ATR → **FEITO (§2)**.
2. «ótimo, vejo que ele sabe reagir às diagonais, mas as marcações não estão
   nos lugares exatos tipo (pivo, ponta da vela)» → **PENDENTE (§5.1)**:
   marcador do overlay deve cair no pivo/ponta da vela, não só na interseção
   barra×linha.
3. `magic/Minmap_m15/XAUUSD_M15 17.12 TO 25.12.2026 .png` «é uma parte deste
   mapa maior» — escolha do usuário (question tool): **«Calibrar + extrair +
   touch_audit nele»** → **EM ANDAMENTO (§4)**.

## 2. Touch audit + pernas do estudo 23–24/12 — FEITO

- **Armadilha:** `dataset/XAUUSD_M15.csv` termina em 2026-12-20 23:00 →
  1ª rodada deu **0 toques** (previsto no HANDOFF-TOUCHES §4).
- **Solução SEM tocar no dataset:** export M15 via MetaTrader5 (terminal64
  vivo na época) p/ CSV temporário
  `%TEMP%\opencode\XAUUSD_M15_window.csv` — 2268 barras, 2026-11-20 →
  2026-12-24 19:30 (script `fetch_m15_window.py` no mesmo dir).
- **Resultados** (`--zonemap zones/zonemap_estudo_reacao.json --m15 <temp>`):
  - `fit_x_by_bar`: **resid máx 0.31px, 6 âncoras** (TIME_ANCHORS_ESTUDO_REACAO
    agora cobertas pelo índice → fit por barra ativo, sem fallback de relógio);
  - **20 toques em 8 diagonais** (D1=7, D4=3, D0/D3/D5/D6=2, D8/D9=1);
  - **REJECT 14 (70%) · BREAK 6 (30%) · NONE 0**; BUY 11 / SELL 9;
  - latência média 4.8 barras (mediana 2); `reaction_atr` REJECT mediana 3.49;
  - `diag_leg_study`: 20 linhas (40 barras): `outcome_96` **target 9 × stop 11**
    (REJECT 7/14 target, BREAK 2/6); `ret_atr` médio +3.81 target / −1.93 stop;
  - overlay 20/20 marcadores dentro do ROI (conferido visualmente).
- **Artefatos copiados (uncommitted):**
  - `VisionMap/study/diagonais/touch_catalog_estudo_reacao.csv`
  - `VisionMap/study/diagonais/legs_estudo_reacao.csv`
  - `VisionMap/study/diagonais/overlays/touch_overlay_estudo_reacao.png`
  - `VisionMap/study/diagonais/INDEX.md` → nova **sec 6** (não commitado)
  - saída crua: `VisionMap/python/output/{touch_estudo_reacao,legs_estudo_reacao}`
    (untracked, fora do git de propósito)
  - entrada em `dica.txt` (prefixo `[VISIONMAP]`, stage p/ pedido).

## 3. Feedback do usuário → marcadores em pivo/ponta da vela (2026-12-26)

O marcador hoje = interseção (barra âncora × `zone_price` da diagonal)
(`touch_audit.touch_point` → `touch_xy(bar_index, zone_price)`). O usuário
quer o ponto **exato** do pivo/ponta da vela (extremo do wick que tocou a
linha).

### 3.1 Análise (alternativas, riscos, critério — antes do código)

- **A.** y = extremo (high/low) da **barra âncora** mais próximo de
  `zone_price`, x inalterado — mínima mudança, mas o pivo real do episódio
  pode estar em outra barra.
- **B.** y/x = barra do **episódio** com **maior penetração no lado de
  origem** (`lado`: veio de cima → barra com menor `low − pz`; de baixo →
  maior `high − pz`; empate = mais antiga) e y = o extremo dessa barra —
  o pivo exato que tocou/cruzou a linha; x acompanha via fit (senão o
  marcador cairia na vertical errada).
- **C.** só deslocar y na âncora (híbrido A) — descartado: não resolve o
  caso episódio multi-barra.
- **Decisão: B** — regra unificada também cobre o caso "nunca cruzou,
  só chegou perto via tol" (argmin/argmax ainda escolhe o extremo mais
  próximo da linha). Riscos: (1) y sai da interseção → testes que
  assertam posição exata precisam de update (comportamento novo
  pedido); (2) colunas novas no catálogo são aditivas — consumidores
  (`diag_leg_study` DictReader, rota `/touches`, Dashboard) leem por
  nome; (3) fallback de relógio (mapas sem âncoras) mantém x na barra
  âncora (wall-clock já é impreciso) e só aplica o y do wick.
- **Critério de aceite:** marcador cair sobre a ponta do wick no overlay
  do estudo (20 toques) + teste novo em `test_touch_audit.py` + suíte
  verde.

### 3.2 Implementação (2026-12-26)

- `iter_touches._flush`: busca no episódio `[anchor..end]` o extremo de
  maior penetração no lado `side` (com `pz_j = z.price_at(j)` por barra,
  NaN pulado, empate = mais antigo) → colunas novas **`wick_bar`**,
  **`wick_price`** em cada linha do catálogo (`AUDIT_COLUMNS` ganha as 2
  após `close`).
- `touch_point`: y = `wick_price` (fallback `zone_price` p/ linhas antigas
  sem as colunas); x = `fit(wick_bar)` com fit, senão fallback de relógio
  pela âncora (y do wick aplicado igual). ROI inalterado.
- `render_touch_overlay`/docstrings: marcador = ponta do wick (pivo), não
  mais a interseção barra×linha.
- Dashboard `TOUCH_COLUMNS` (espelho): + `wick_bar`, `wick_price`.
- Critério de aceite confirmado no overlay do estudo regenerado (§3.3).

### 3.3 Validação (2026-12-26)

- **Testes:** `test_touch_audit.py` **17 passed** (2 novos:
  `test_wick_bar_episodio_maior_penetracao`,
  `test_touch_point_no_pivo_e_fallback_sem_wick` + update do render p/
  ponta do wick); suíte VisionMap completa **391 passed**; rotas API
  `test_zonemap_routes` **23 passed**; `npm run build` verde.
- **Aceitação visual (§3.1):** overlays regenerados — estudo **26/26
  marcadores na ponta do wick** (conferido crop a crop: marcador sobre
  a vela; único caso com divergência chart×CSV = barra 2173, low do CSV
  3601.18 mais fundo que a vela desenhada ≈3604.7 — x correto, y segue
  o CSV); m15big **143/143**. Checagem automática ±6px de pixel escuro:
  **26/26 e 143/143**.
- **Re-extração** dos 2 zonemaps (REF inalterados: estudo 11/11
  H9 V6 D10 nodes54; m15big 16/16 H14 V13 D24 nodes216) com
  `time_anchors=6` + `time_anchors_bar_shift=4` persistidos.
- **Números novos (substituem os de §2/§8.11 — medidos com o bug):**
  - estudo: **26 toques** em 8 diagonais (D0=3 D1=8 D3=4 D4=3 D5=2
    D6=2 D8=2 D9=2), REJECT 15 / BREAK 10 / NONE 1, BUY 16 / SELL 9,
    latência média 8.4 (mediana 5), fit `bar_shift=4` resid 0.31px;
    legs: target 17 × stop 8, `ret_atr` +2.77 target / −0.45 stop;
  - m15big: **143 toques** em 23 diagonais, REJECT 77 / BREAK 54 /
    NONE 12, BUY 48 / SELL 83, latência média 5.4 (mediana 3), resid
    0.27px; legs: target 78 × stop 52, `ret_atr` +1.54;
  - sanidade novo: **21/26** casam timestamp vs m15big, |Δpreço| p50
    0.17$ / p90 0.40$, labels 90.5%.
- **Artefatos copiados** p/ `study/diagonais/` (catálogo, legs e overlay
  dos 2 mapas) + `INDEX.md` secs 6/7 atualizados.
- **Pendências remanescentes:** restart do uvicorn (rota `/touches` —
  decisão do usuário, API :8000 viva); commit só com `PEDIDO:` (§8.11
  PROXIMO EXATO, + arquivos §3.4: `tests/test_touch_audit.py`,
  `PythonAI/api/routes/zonemap.py`, `backtest_compare.py`,
  `zones/zonemap_estudo_reacao.json`).

### 3.4 BUG PRÉ-EXISTENTE encontrado na validação: relógio da imagem 1h atrás do CSV (2026-12-26)

**Sintoma:** os marcadores do §3.2 estavam corretos *pelo CSV* (`wick_price`
== high/low da `wick_bar`, 20/20) mas caíam em **área em branco** da imagem
— só 6/20 perto de pixel escuro de vela. Os marcadores antigos "pareciam"
certos só porque ficavam sobre as linhas desenhadas (validação circular).

**Evidência do deslocamento (pico nítido em −4 barras = −1h):**

| checagem | shift 0 | **−4** | −3 | −5 |
|---|---|---|---|---|
| estudo: marcador no wick com vela escura (20) | 4 | **15** | 12 | 12 |
| m15big: idem (145) | 90 | **126** | 123 | 111 |
| body-match open/close (estudo, Δ barras) | 9% | **40% (Δ+4)** | — | — |

+ 3 pares visuais (cruz azul D0 em branco × cruz amarela D+4 na vela).
O estudo é recorte do m15big (mesma imagem/fonte) → mesmo Δ.

**Interpretação:** o rótulo "09:15" da imagem identifica a vela que o CSV
registra como **10:15** (relógio do gráfico 1h atrás do broker). Logo
`x_imagem(barra j) = fit(j − 4)` — hoje `fit(j)` cai 31px à direita da vela
de `j`. Impacto real: (1) marcador fora da vela (§3.3 não passa sem o fix);
(2) `price_at(j)` das diagonais avalia a linha onde a barra **não está**
(erro até ~$5 em diagonal 45°) → toques/labels levemente errados;
(3) zonas horizontais não afetadas (preço constante).

**Decisão: `bar_shift` = +4 por mapa** (deslocamento por ÍNDICE, não ts+1h —
`ts+1h` no searchsorted quebraria na pausa do fim do dia). Pontos:

1. `fit_x_by_bar(anchors, index, *, bar_shift=0)`: `p = _bar_position(ts) + bar_shift`
   (com guarda de faixa);
2. `ref_levels.TIME_ANCHOR_BAR_SHIFT` (needle → 4 p/ estudo + m15big;
   default 0) + `map_bar_shift(path)`;
3. extractor persiste **`time_anchors_bar_shift`** no JSON (junto a
   `time_anchors`); ts das âncoras permanecem o rótulo da imagem (documentado);
4. `zone_sources._load_bar_fit` lê a chave do JSON (default 0);
5. `touch_audit.main`, rota `/touches` e `backtest_compare` usam
   JSON-first (`time_anchors` + shift) com fallback dispatch;
6. mapas sem chave/dispatch = 0 → **sem regressão** (big_view etc. intactos).

**Riscos:** contagens de toques/labels **mudam** (os números de §2/§8.11
foram medidos com o erro) → re-rodar os 2 audits + `diag_leg_study` e
registrar os números novos. `fit_time_scale`/`time_range` (§8.8 wall-clock)
fora do escopo. Teste novo: `bar_shift` unitário (intercept −4×slope).

**Critério do fix:** wick-check ≥ ~18/20 (estudo) e ≥ ~140/145 (m15big) +
suítes verdes.

## 4. Mapa maior Minmap M15 — EM MEDICAO (parado aqui)

**Arquivo:** `magic/Minmap_m15/XAUUSD_M15 17.12 TO 25.12.2026 .png`
(1319×703 RGBA — mesmo canvas do estudo 23–24/12; o estudo é recorte dele).
Só existe este + `m5.png` em `magic/Minmap_m15/`. `zones/zonemap_minmap_m5.json`
é do M5 (outro arquivo).

### Feito até agora (scripts em `%TEMP%\opencode\`)

1. `mm15big_axis.py` — mediu:
   - **14 caixas do eixo de preço** (x=1266..1317, dark<90), cy:
     `19.0, 72.0, 126.5, 178.5, 232.0, 276.0, 327.0, 403.5, 447.5, 500.5,
     532.5, 560.5, 610.0, 673.0` (⚠️ y=548..573 e y=590..630 saíram
     agrupadas h=26/41 — podem ser 2 caixas coladas cada: conferir no recorte);
   - **rodapé** (y 677..702): caixas `x=0..134 | 164..479 | 629 | 697..1145 |
     1242` + caixinhas 1265..1316 (eixo) — as 3 grandes parecem agrupadas,
     precisa separar por recorte;
   - linhas h com suporte ≥400px em x=200..1100: y = 0, 18.5, 71.5, 126.5,
     178.5, 231.5, 275.5, **339.5**, 403.5, 447.5, 500, 532, 553.5,
     596..609 (faixa cinza = zona R/S?), 620.5, 660.5, 679..697 (rodapé), 701.5;
   - plot ocupa x=0..1265.
2. `mm15big_crops.py` → `%TEMP%\opencode\mm15b_20261225-185003\`:
   `price_boxes.png` (montage 14 caixas com banner y-center), `foot_a/b/c.png`
   (rodapé em 3 faixas ×3).
3. `mm15_verify.py` — **ESCRITO, NÃO RODADO**: compara PIL vs cv2 do MESMO
   arquivo com nonce/banner (armadilha do cache de imagem do ambiente, §6).

### ⚠️ Suspeita de contaminação de cache (antes de transcrever)

O recorte `price_boxes.png` exibiu rodapé com datas **23–24/12** (do estudo)
num mapa que deveria ser 17–25/12 — mesmo padrão de cache trocado reportado
na PARTE 2 (dica: leitura de imagem devolve arquivo de outro cache). **RODAR
`mm15_verify.py` PRIMEIRO na retomada** e só transcrever literais do PNG com
banner nonce confere (`NONCE=<hash>` bate com `sha256(file)`).

### Próximo passo exato (calibração — mesma receita da PARTE 2)

1. `mm15_verify.py` → confirmar conteúdo real (PIL==cv2, nonce).
2. Recortes com banner → transcrever os **literais das 14 caixas de preço**
   (separar as agrupadas 548..573 / 590..630) → lstsq y→preço, alvo
   resid ≤ ~0.6px; excluir badge preço atual/last-price/rótulos cinza
   (mesmo critério do estudo).
3. Recortes do rodapé → literais das caixas de data/hora + posição do tick
   (convenção: tick = centro da caixa, como no estudo) → fit temporal;
   tratar parada diária ~1h (fits por dia como `TIME_ANCHORS_ESTUDO_REACAO`);
   escolher só âncoras lineares no índice p/ `fit_x_by_bar`.
4. ROI: `detect_chart_roi` provavelmente corta o eixo (x1≈1073) → override
   `(0,0,1264,675)` igual ao estudo (mesmo canvas); conferir rodapé y≥677.
5. Needle do dispatch: stem = `xauusd_m15 17.12 to 25.12.2026` — conferir
   unicidade (nenhum needle existente pode casar por acidente; ordem no
   `_MAP_DISPATCH` se houver prefixo).
6. Escrever em `VisionMap/python/ref_levels.py`:
   `REF_LEVELS_MINMAP_M15_BIG`, `TIME_ANCHORS_MINMAP_M15_BIG`,
   entrada no `_MAP_DISPATCH` + `ROI_OVERRIDES` (docstring com medições).
7. Extract: `python -m VisionMap.python.zone_extractor --image ...` →
   alvo `REF rate ≥ 0.7` (passed=True, nunca rebaixar threshold) →
   `zones/zonemap_minmap_m15big.json` (nome a definir) + overlay.
8. `touch_audit` + `diag_leg_study` com o CSV da janela
   (`%TEMP%\opencode\XAUUSD_M15_window.csv`; cobre 20/11→24/12 — o mapa vai
   até 25/12 06:30 → ou refazer export com fim 25/12 ou aceitar 0 toques na
   cauda; refazer export é 1 script já pronto, `fetch_m15_window.py`
   `END = datetime(2026, 12, 25, 23, 59)` já está assim — só rodar de novo).
9. Artefatos no padrão §2 (cópia p/ `study/` + sec no INDEX + dica) e
   suítes verdes; **commit só com pedido**.

## 5. Estado congelado (STOP 2026-12-25 ~18:55)

- `sync.ps1` OK no início da sessão; HEAD `aaff7c0` (PARTE 2 do estudo,
  commitado/pushado pela sessão que encerrou).
- **Nada commitado nesta janela** — stage p/ pedido:
  `study/diagonais/touch_catalog_estudo_reacao.csv`,
  `study/diagonais/legs_estudo_reacao.csv`,
  `study/diagonais/overlays/touch_overlay_estudo_reacao.png`,
  `study/diagonais/INDEX.md`, `dica.txt` (+ este handoff quando commitado).
- Sujo alheio **intocado**: `MQL5/**`, `Config/**`, `Dashboard/StrategyScreen`,
  `magic/**` (inclui o novo `Minmap_m15/`), `mapnew/`, `a.txt`, `ai.txt`,
  `_tmp_patch7.py`, `live_features*`, handoffs F2/ITEM5, artifacts.
- Nenhum teste pesado rodando; API :8000 viva (PID 6632 da sessão anterior —
  não matar, se ainda viva).
- Scripts novos só em `%TEMP%\opencode\` (fora do git):
  `fetch_m15_window.py`, `mm15big_axis.py`, `mm15big_crops.py`,
  `mm15_verify.py` + saídas `mm15b_20261225-185003/`, `mm15verify_<ts>/`.

### Pendências outras que continuam (ver dica.txt)

- Marcadores em pivo/ponta da vela (§3 deste handoff).
- Plano aprovado `HANDOFF-TOUCHES-REACOES-20261225.md` §3.1–3.3 (rota
  `/api/zonemap/touches` + botão Dashboard) — código não escrito.
- Parser `runVM_only.htm`, Order FAILED 17/12, guard `ai_drift`, D53+,
  commit do stage F2/ITEM5.

## 6. Armadilhas confirmadas nesta janela

- **Dataset canônico não cobre 21–25/12** → export MT5 p/ CSV temporário
  (nunca editar `dataset/` sem pedido).
- **Cache de imagem do ambiente** contamina leitura (rodapé do estudo apareceu
  no mapa maior) → sempre banner+nonce (`mm15_verify.py`) antes de transcrever.
- `%TEMP%` não expande em argumento de script Python via PowerShell
  (`python %TEMP%\opencode\x.py` vira caminho literal) → usar caminho absoluto.
- Arquivo com espaço no nome (`... 2026 .png`) → sempre aspas no caminho.

---

## 7. Retomada 2026-12-25 ~18:59 → STOP ~19:30 (processo detalhado)

> Esta secao SUPERSEDE o estado do STOP anterior (§5). Nada commitado.

### 7.1 Checklist de inicio (§5 AGENTS.md)

- sync.ps1 OK (pull+push up-to-date); HEAD `aaff7c0` (bate com §5).
- git status: stage anterior do estudo intacto (4 artefatos + dica + README);
  sujo alheio identico ao §5 (MQL5/**, Config/**, Dashboard StrategyScreen,
  magic/** incl. Minmap_m15/, mapnew/, a.txt, ai.txt, _tmp_patch7,
  live_features*, handoffs F2/ITEM5) — intocado.
- Handoff + Colaboradores/CEO/README.md lidos; anuncio STREAM A anexado em
  dica.txt (append binario ASCII, sem tocar nas linhas dos outros).

### 7.2 mm15_verify.py RODADO — suspeita de cache DESCARTADA

- sha256(file)=280feb261cefdf50 (251844 B), PIL (1319x703) == cv2 **True**,
  banners em mm15verify_20261225-185904/full_{pil,cv2}.png (NONCE=280feb26).
- Leitura do `full_pil.png`: rodape **18–25 Dez '26** real (18:15 … 25/06:30)
  = conteudo do mapa maior, NAO o estudo 23–24/12 → **cache trocado foi
  so na leitura anterior; agora confere**. Recortes novos re-gerados com
  banner nonce (mm15big_crops.py atualizado: NONCE nos banners →
  mm15b_20261225-190233/; leitura do price_boxes.png = 14 PB com N=280feb26).

### 7.3 Eixo de preco — DECISAO DE REFS FECHADA (16 refs)

Medicoes (scripts %TEMP%\opencode\): mm15big_detail.py (caixas dark<90 +
classificacao de cor + h-lines dark<180 suporte>=400 em x200..1100 +
pareamento), mm15row_profile.py (perfil por y com contagem+cor),
mm15weak_lines.py (varredura 20..400 = procura de linha fraca),
mm15big_bands.py/mm15big_zoom.py (bands/zooms com guias de y, nonce).

**ACHADOS CHAVE:**
- Badges podem estar DESLOCADOS do seu y de linha por colisao no price scale:
  3,643.500 (badge cy=327, linha real em **339.5**) e 3,567.613 (badge
  cy=673, linha real em **660.5**) — parear VALOR x LINHA, nao badge-y.
  Prova: zoom A_right mostra linha solida em 339.5 passando pelo dot azul do
  preco atual (3,643.436 = badge azul, cy~340); badge preto 3,643.500 empurrado
  ~12.5px p/ cima. Perfis: y315..348 SEM linha fraca (só 339/340).
- 3,590.309 (badge y561..573): **SEM linha** (varredura y555..595 sozinho
  sem suporte) → FLUTUANTE, excluida (mesmo criterio do estudo c/ 3567.613).
- 3,570.782 (azul, cy~659): sem linha em 647 → excluida. Azul 3,643.436
  = preco atual → excluida. Vermelho 3,636.758 (linha pontilhada y369,
  suporte 306 <400) → excluida (badge de posicao/alerta).
- **Zona R/S y596..609** = retangulo: borda preta 596 + fill cinza (93) +
  tracejado magenta em 602 + borda preta 607/608. As BORDAS sao as linhas
  das refs 3,582.963 (596) e 3,580.030 (607.5).
- Cinzas do eixo (3.710,000 / 3.690,000 / 3.650,000 / 3.640,000 / 3.600,000 …)
  = ticks sem linha → fora (mesmo criterio do estudo).
- Slope provisoria **-0.236277 $/px** (ancoras 18.5<->3719.380 e
  532<->3598.052); validacao pontual das 16: |dP| <= 0.19$ (<=0.8px) em todas.

**REF_LEVELS_MINMAP_M15_BIG (16, y -> valor) — PRONTO p/ lstsq (alvo resid<=0.6px):**
| y linha | valor |
|---|---|
| 18.5 | 3719.380 |
| 71.5 | 3706.926 |
| 126.5 | 3694.030 |
| 178.5 | 3681.671 |
| 231.5 | 3669.012 |
| 275.5 | 3658.707 |
| 339.5 | 3643.500 |
| 403.5 | 3628.539 |
| 447.5 | 3618.172 |
| 500.0 | 3605.719 |
| 532.0 | 3598.052 |
| 553.5 | 3593.014 |
| 596.0 | 3582.963 (borda sup. zona) |
| 607.5 | 3580.030 (borda inf. zona) |
| 620.5 | 3577.218 |
| 660.5 | 3567.613 (mid=843, levemente oculta; mark0 mostra o "0" sentado nela) |

Literais transcritos de price_boxes.png/labels_ind.png/bands com nonce
confere (280feb26). Nao rodou ainda: lstsq formal (fit + resid).

### 7.4 Rodape — CAIXAS AGRUPADAS, split PENDENTE

mm15big_foot.py (corrigido: cols>6, y677..700, gap>=5) achou so 3 caixas
GRUPO (varios rotulos por caixa — o rodape do mapa maior mostra 1+ rotulos
por bloco preto):
- **F01 x=0..134 cx=67.0** — lida (`box_01.png`): **"Dez '26 18:15"** (cortada
  a esquerda) + **"ez '26 01:45"** (2o rotulo; 1a leitura = "ez '26 01:45" —
  RE-CONFIRMAR com zoom, pode ser "…Dez '26 01:45" com D escondido).
- **F02 x=164..479 cx=321.5** — lida (`box_02.png`): **"sex. 18 Dez '26 16:15"**
  + **"seg. 21 Dez '26 04:00"** + **"seg. 21 Dez '26 14:45"** (3 rotulos).
- **F03 x=697..1145 cx=921.0** — `box_03.png` GERADO, **NAO LIDO** (esperado:
  "qua. 23 Dez '26 02:4x" + "qua. 23 Dez '26 13:00" + "qua. 23 Dez '26 21:45"
  + "qui. 24 Dez '26 05:00" + "qui. 24 Dez '26 15:00").
- Cinza avulso (sem caixa): x=585..617 cx=601 ("22"?), x=654..665 cx=659.5
  ("06:10"?), x=1181..1198 / 1218..1224 / 1233..1257 (direita, p/ ler).
- Azul final (hora atual): runs 1146..1223+1233..1256+1264..1318 =>
  "sex. 25 Dez '26 06:30", centro ~1232 (badge azul = hora ATUAL, como o
  dot azul do preco — provavel NAO entra como ancora de fit, so referencia).
- Runs de texto branco (gap>=7) e cinza por palavra: mm15foot_runs.py (tabela
  completa no output).
- **mm15foot_cols.py ESCRITO, NAO RODADO** (STOP) — perfil coluna x0..520
  (dark/white por x) p/ achar os limites exatos entre rotulos dentro de
  F01/F02 (gap branco <5px nao splitou no gap>=5) → aí sim caixa/rotulo,
  tick = centro da caixa individual (convencao do estudo).

### 7.5 Janela do grafico (informacao do usuario)

**«inicio: qui. 17 dez '26 18:00  fim  se. 25 dez '26 06:30»** — usar como
ancora x=0 (borda esquerda do plot) <-> 2026-12-17 18:00 e no fit temporal
(mais as caixas do rodape apos o split). Conferir se x=0 = 18:00 exato ou se
a 1a barra aparece some px apos a borda.

### 7.6 Proximo passo exato (retomada)

1. Rodar mm15foot_cols.py → limites exatos dos rotulos em F01/F02 →
   zoom do 2o rotulo da F01 (confirmar "…Dez '26 01:45") → ler `box_03.png`
   + cinzas da direita → **por rotulo: tick = centro da caixa**.
2. TIME_ANCHORS_MINMAP_M15_BIG = (tick, literal) por rotulo; ajustar convencao
   se o lstsq x↔tempo pedir (testar centro-caixa vs centro-texto, como o
   Minmap M5 fez); tratar parada diaria ~1h (fits por dia como o estudo);
   so ancoras lineares no indice entram no `fit_x_by_bar`.
3. lstsq y→preço das 16 refs → resid <= ~0.6px (se falhar, revisar 3643.500
   e 3567.613 primeiro).
4. Needle: stem = xauusd_m15 17.12 to 25.12.2026 — conferir unicidade em
   magic/** (nenhum needle existente pode casar; ordem no _MAP_DISPATCH).
5. Escrever em VisionMap/python/ref_levels.py: REF_LEVELS_MINMAP_M15_BIG,
   TIME_ANCHORS_MINMAP_M15_BIG, entrada no _MAP_DISPATCH + ROI_OVERRIDES
   (0,0,1264,675) (docstring com as medicoes §7.3/7.4).
6. Extract: python -m VisionMap.python.zone_extractor --image ... → alvo
   REF rate >= 0.7 (passed=True, nunca rebaixar threshold) →
   zones/zonemap_minmap_m15big.json (nome a definir) + overlay.
7. Re-export M15: `fetch_m15_window.py` (END=2026-12-25 23:59 ja esta) →
   %TEMP%\opencode\XAUUSD_M15_window.csv novo (cobre ate 25/12) →
   `touch_audit + diag_leg_study` no zonemap do mapa maior.
8. Artefatos no padrao §2 (copias p/ study/ + sec no INDEX.md + dica) e
   suites verdes; **commit so com pedido**.

### 7.7 Estado congelado (STOP ~19:30)

- Nada commitado nesta janela. Stage p/ pedido (continua o do §5) + este
  handoff (atualizado §7) + Colaboradores/CEO/README.md (entrada nova) +
  dica.txt (anuncio STREAM A + STOP).
- API :8000 **LISTEN PID=21884** (nao era o 6632 do §5 — reiniciada por outra
  janela; nao matar). Nenhum teste pesado rodando. `terminal64` nao verificado.
- Scripts novos so em %TEMP%\opencode\ (fora do git): mm15big_crops.py
  (atualizado c/ nonce), mm15big_detail.py, mm15big_bands.py,
  mm15big_zoom.py, mm15row_profile.py, mm15weak_lines.py,
  mm15big_foot.py, mm15foot_runs.py, mm15foot_cols.py (nao rodado),
  `append_dica_streamA.py` + saidas mm15verify_20261225-185904/,
  mm15b_20261225-190233/, mm15detail_20261225-190830/,
  mm15bands_20261225-191327/, mm15zoom_20261225-191436/,
  mm15marks_20261225-192030/, mm15foot_20261225-192343/.
- Pendencias que continuam (§5 +): marcadores em pivo/ponta da vela (§3),
  plano /api/zonemap/touches (HANDOFF-TOUCHES-REACOES §3.1–3.3),
  parser runVM_only, Order FAILED 17/12, guard ai_drift, D53+, stage F2/ITEM5.

## 8. Retomada 2026-12-26 — calibração COMPLETA + extract FEITO (STOP do usuário)

> §8 SUPERSEDE o estado do §7.7. Nada commitado. Scripts novos só em
> `%TEMP%\opencode\` (fora do git).

### 8.1 Checklist de inicio (§5 AGENTS.md)

- `sync.ps1` OK (pull+push up-to-date; HEAD `aaff7c0`); anuncio `STREAM A`
  anexado no `dica.txt`; sujo alheio intacto (MQL5/**, Config/**,
  Dashboard StrategyScreen, magic/**, mapnew/, a.txt, ai.txt, _tmp_patch7,
  live_features*, handoffs F2/ITEM5, artifacts).

### 8.2 Descoberta: janela paralela 25/12 22:56–23:41 avancou SEM registrar

Os scripts `mm15foot_split.py` (22:56, rodou → mm15split_20261225-225647/),
`mm15ctx.py` (23:02), `mm15meas.py`/`mm15meas2.py`/`mm15meas3.py`
(23:16–23:23, rodaram) e `mm15fit1.py` (23:41, **escrito NÃO rodado**)
existiam no %TEMP% sem entrada no dica/handoff. Retomei por `mm15fit1.py`
(o passo 1 do §7.6 — mm15foot_cols — já tinha sido ultrapassado pelo split).

### 8.3 Fit x↔tempo (mm15fit1.py) — FEITO

- 12 grupos de rótulo medidos no rodapé (F01L1–L2, F02L1–L3, F03L1–L5,
  blue1, blue2) com literais atribuídos pela janela paralela; convenção
  **centro do TEXTO** vence a centro-CAIXA (resid **0.266 vs 1.718px**).
- **6 sólidos** (demais são cortados = x derivado do fit, sem info nova):
  (218.0, 18/12 16:15) (321.0, 21/12 04:00) (424.5, 21/12 14:45)
  (629.0, 22/12 13:00 blue1) (850.0, 23/12 13:00) (1091.0, 24/12 15:00);
  slope **2.405056 px/bar M15**, resid máx **0.266px**, n=6.
- **Todos caem em índice de barra INTEIRO** (1886/1929/1972/2057/2149/2249)
  = literais confirmados pelo fit conjunto (se algum estivesse errado 15min
  o resid pularia 2.4px).
- `blue2` (25/12 06:30, pill da hora atual) fora do índice do CSV
  (fecha 24/12 19:30) → excluída (fit ignora, como planejado).
- Parada diária ~1h NÃO polui: fit por índice de barra é linear
  (6 dias, resid 0.266px) — não precisa de fit por dia.
- Bordas: **x=0 → 17/12 ~16:37**; o rótulo 18:00 do usuário cai em
  **x=13.3** (margem esquerda do plot / 1ª barra não começa em x=0).

### 8.4 lstsq y→preço das 16 refs — FEITO (com 2 correções de medição)

- 1ª rodada com os y da tabela §7.3: **FALHOU 0.805px** na borda inferior
  da zona (607.5, 3580.030). Revisão (§7.6 mandava revisar 3643/3567 —
  esses estavam fine: −0.10/−0.19px).
- `mm15lines.py` re-mediou as 16 linhas por deteccao programatica (dark<60
  full-width em x300..1000, centro do bloco): tabela §7.3 tinha ruidos de
  ±1.0px (ex.: linha real em row19 vs 18.5 anotado).
- `mm15axis.py` + recortes: **rótulos do eixo sao EMPURRADOS por colisao**
  (3593.014 com label center ~564 vs linha 554.5; gaps 12.8/14.0 vs
  naturais 12.4/11.9) — label y NAO serve como linha.
- **Decisao da borda inferior da zona:** borda pretas 2px em rows 607–608
  (centro geometrico 608.0), mas o literal 3580.030 e CORRETO —
  confirmado 2x: (1) fit das outras 15 refs prevê **y=608.93**;
  (2) centro do rótulo do eixo = **609.0** (0.07px do fit). A borda de
  2px do retangulo fica ~1px acima do preco (nao e a linha de preco).
  `3593.014` entrou com **y=554.07** (centro subpixel: preta row554 +
  antialias row553 — row553 mean 63, row554 mean 0).
- **Validacao final (16/16): a=-0.236430 b=3723.987, resíduo máx
  0.479px, rms 0.222** ✓ (alvo ≤0.6px). Com centros de borda crus
  (608.0/554.5) daria 0.802/0.604px.

### 8.5 Needle do dispatch — UNICO (varredura 694 imagens)

- `"xauusd_m15 17.12 to 25.12"` → **1 hit** (`magic/Minmap_m15/`).
- `"xauusd_m15_17.12_to_25.12"` → **3 hits**, todos cópias da MESMA
  imagem em `VisionMap/output/upload/` (uploads com underscore — mesma
  imagem, calibração desejável).
- Nenhum needle existente casa nos nossos stems nem vice-versa
  (`"m5"` NAO casa: "m15" não contém "m5") — sem efeito de ordem.

### 8.6 `VisionMap/python/ref_levels.py` ESCRITO

- Docstring: bullet «Minmap M15 grande» (medições, ROI, blue2 excluída).
- `REF_LEVELS_MINMAP_M15_BIG` = 16 valores (y crescente).
- `TIME_ANCHORS_MINMAP_M15_BIG` = 6 sólidos (centro do texto).
- `ROI_OVERRIDES` + `_MAP_DISPATCH`: 2 entradas cada (magic + upload).
- Verificado: `map_calibration(stem)` → 16 refs, 6 âncoras, roi (0,0,1264,675).

### 8.7 Extract — FEITO, REF 16/16

```
python -m VisionMap.python.zone_extractor "magic\Minmap_m15\XAUUSD_M15 17.12 TO 25.12.2026 .png" --out VisionMap\python\zones\zonemap_minmap_m15big.json
→ REF 16/16 rate=1.0 passed=True  H=14 V=13 D=24 Z=0 discarded=0
  overlay: VisionMap\output\overlays\XAUUSD_M15_17.12_TO_25.12.2026_.overlay.png
```

- **H=14, nao 16:** as 2 bordas da zona (y596/y607-608) NAO sao
  detectadas — `detect_horizontal_lines` exige `den - nb >= 0.2` e o
  fill cinza vizinho (dark<180) zera o contraste de todas as linhas da
  faixa (comportamento pré-existente do detector, nao da calibracao).
- Os 2 refs da zona casam pela tolerancia em $ do `fit_price_scale`
  (0.5*price_step = 5.23$): 3582.963 vs linha 620.5 = 4.57$ (**margem
  0.66$**), 3580.030 = 1.63$. Mesmo 15/16 = 0.94 ≥ 0.7 passaria.
  Se algum dia o fit apertar, 3582.963 é o primeiro a cair — registrado.
- `price_scale` do JSON: a=-0.233429 (fit via pares ref↔linha, ok),
  `time_range`/`time_scale` = ver §8.8.

### 8.8 ⚠️ ACHADO PENDENTE: time_range/time_scale dessincronizado (decidir ANTES do touch_audit)

- `fit_time_scale` (`axis_calibration.py:235`) faz lstsq **x ↔ RELÓGIO DE
  PAREDE** pelas 6 âncoras — mas as âncoras atravessam o **fim de semana**
  (18/12→21/12) e este eixo é **tempo de barras** (parada diária + fim de
  semana comprimidos, §7.3/§7.5). Resultado no JSON:
  - `time_range.start = 18/12 14:05` vs verdade bar-index **17/12 16:37**
    → **+21.5h de erro**;
  - `time_range.end = 25/12 23:19` vs verdade ~**25/12 09:00**
    (x=1091↔24/12 15:00 + 173px) → **+14.3h**.
- **Impacto no touch_audit** (ler `zone_sources.py`):
  1. `ZoneMapSource.t0` (zone_sources.py:85-87) recorta o M15 → perde a
     faixa 17/12 16:37 → 18/12 14:05 (~86 barras de toques na borda);
  2. `_build_diagonals` (zone_sources.py:155-171) converte os endpoints
     x→tempo via `_x_to_ns` = **time_scale wall-clock** (148-150) → o
     slope preço/ns das diagonais pode estar **distorcido** (endpoints
     com preço certo, tempos errados → erro no meio da diagonal);
  3. o **x do overlay** usa `fit_x_by_bar` (touch_audit.py:479-488) =
     CORRETO (resid 0.266px).
- No estudo 23–24/12 isso não apareceu: âncoras todas num fim de semana
  só, wall-clock resid 27min. Aqui o erro é de horas.
- **OPCOES p/ a retomada (nao implementadas):**
  (A) extractor calcular `time_range`/`time_scale` por índice de barra
      quando as âncoras forem lineares no índice (mudança de código
      stream A, com teste — §4);
  (B) pré-processar o JSON (recomputar time_range/time_scale por
      bar-index num script) antes do touch_audit;
  (C) rodar o touch_audit mesmo assim, só com o recorte corrigido
      (`--since` nao resolve: o t0 vem do JSON) e validar se os
      `zone_price` batem (teste de sanidade: toques do estudo no
      recorte do mapa maior).
  Recomendação: (A) ou (B) antes de confiar nos números do audit.

### 8.9 Estado congelado (STOP 2026-12-26) / proximo passo exato

- **NADA COMMITADO.** Stage p/ pedido: `VisionMap/python/ref_levels.py`,
  `VisionMap/python/zones/zonemap_minmap_m15big.json` (untracked),
  este handoff (untracked, criado 25/12), `Colaboradores/CEO/README.md`,
  `dica.txt`. Overlay do extract em `VisionMap/output/overlays/`
  (untracked, fora do git de proposito, como §2).
- `fetch_m15_window.py` LIDO, NAO RODADO (END=2026-12-25 23:59 pronto;
  precisa do terminal64 vivo p/ `mt5.initialize()`).
- `touch_audit` CLI confirmado: `--m15 <csv> --zonemap <json> --out <dir>
  [--since] [--image] [--n-label]` — NAO rodado (§8.8).
- **PROXIMO EXATO:** (1) decidir/implementar fix do §8.8 (A/B/C — **ver
  §8.10: análise concluída, recomendação D**); (2) rodar `fetch_m15_window.py` (CSV 20/11→25/12 23:59);
  (3) `touch_audit --zonemap zones/zonemap_minmap_m15big.json --m15
  <window.csv> --out VisionMap/python/output/touch_minmap_m15big` +
  `diag_leg_study`; (4) sanidade: comparar toques na faixa 23–24/12 com
  os do estudo (mesmo pedaco do mapa); (5) artefatos no padrao §2 (cópia
  p/ study/ + sec no INDEX.md + dica); (6) suites verdes (VisionMap 386,
  PythonAI 364+2 pre-existentes); (7) commit SO COM PEDIDO.
- API :8000 viva (PID 17584/21884 da ultima leitura — nao matar);
  nenhum teste pesado rodando; sujo alheio intacto.
- Pendencias que continuam (§7.7 +): §8.8 time_scale, marcadores em
  pivo/ponta da vela (§3), HANDOFF-TOUCHES-REACOES §9 (restart uvicorn +
  commit), parser runVM_only, Order FAILED 17/12, guard ai_drift, D53+.

### 8.10 Análise do fix de tempo — janela pós-STOP 2026-12-26 (SÓ LEITURA, nada implementado)

> Objetivo: decidir A/B/C do §8.8 antes de codar (§4.1). Consumidores de
> `time_scale`/`time_range` mapeados por grep + leitura de
> `touch_audit.py` (inteiro) e `zone_extractor.py:440-600`.

**Mapa de consumidores:**

| consumidor | uso | status neste mapa |
|---|---|---|
| `zone_sources.ZoneMapSource` 85-103 | `time_range` → t0/t1 (`in_range`, `range_lo` = **recorte**); `time_scale` → `_x_to_ns` (148-150) → `_build_diagonals` (155-171): slope **preço/ns** + domínio `[t_lo,t_hi]` | **AFETADO** — `touch_audit.iter_touches` usa `source.zones_at/price_at` (touch_audit:216,289) → `zone_price` e existência das diagonais errados |
| `touch_audit.touch_xy_time` 89-104 | fallback do overlay quando `fit_x_by_bar` é None | OK — primário é `fit_x_by_bar` (touch_audit:479-488), resid 0.266px |
| `live_features._out_of_map_range` 451-477 | lê `time_range` **direto do JSON** (não passa por zone_sources) | limitação p/ produção (este mapa é de estudo) |
| `auto_zonemap._time_scale` 144/508 | gera time_scale da janela real | correto por construção, não afetado |
| `zone_extractor` 472, 548-562 | **origem do bug** (`fit_time_scale` wall-clock); `verticals[].time` 499-506 e `zones[].time_*` 531-538 idem | errados neste mapa (não bloqueiam touch_audit — documentar) |
| `zone_extractor` out dict 574-596 | **NÃO persiste `time_anchors`** (anchors só entram no `time_fit`, vêm de `load_map_calibration`:877) | confirmado por grep + leitura |
| `backtest_compare` 881-891 | usa `fit_x_by_bar` | OK |
| testes (`test_touch_audit`, `test_zone_sources`, …) | zonemaps sintéticos **sem anchors** | fallback mantém comportamento atual |

**Conclusão (atualiza A/B/C do §8.8):**
- **B sozinho NÃO resolve:** `time_scale` são 2 pontos lineares — não
  representa o pulo do fim de semana; só corrigiria o recorte.
- **A sozinho NÃO resolve:** o extractor não tem o CSV/índice de barras.
- **→ Opção D (recomendada): fix no `ZoneMapSource`** — quando houver
  anchors + `bar_times` cobrindo ≥2: (1) fit x↔bar_pos (padrão
  `fit_x_by_bar`; `backtest_compare` já importa de `touch_audit`);
  (2) preço da diagonal avaliado em **espaço X** (linear no índice de
  barra = geometria do gráfico), **não em ns**; (3) t0/t1/domínio via
  x→tempo por índice de barra; (4) **fallback = comportamento atual**
  sem anchors (testes existentes verdes).
- **Pré-requisito a decidir:** como os anchors chegam ao source — hoje
  `touch_audit:479` busca via `map_calibration(stem)`; extractor não
  persiste → (D1) passar anchors no `build_source` ou (D2) persistir
  `time_anchors` no JSON (extract novo, re-extrair).
- **Riscos:** `nodes` (`add_nodes`:598, time via time_scale — fora do
  escopo do touch_audit, registrar); `live_features` lê JSON direto
  (separado); testes (fallback preserva).
- **Aceite:** teste novo com mapa sintético **atravessando weekend**
  (diagonal × barras de segunda → preço correto); suítes verdes;
  sanidade §8.9(4). **Não implementado — STOP antes de codar.**
  (Executado depois → §8.11.)

### 8.11 Fix D implementado (D2) + touch_audit do mapa grande — 2026-12-26 (pós-«minha vez»)

> Executa o §8.9 (1)-(6). Commit SO COM PEDIDO (§8.9(7)).
> Nota: esta seção foi reescrita em UTF-8 em 2026-12-26 — a versão anterior
> tinha 96 bytes inválidos (acentos/`→` gravados em ANSI viravam `?`);
> conteúdo factual idêntico.

**Decisão: D2 (persistir `time_anchors` no JSON) + fix no `ZoneMapSource`.**
Motivo: D2 torna o mapa autossuficiente — TODO consumidor de
`ZoneMapSource` (touch_audit, sweep_gates, backtest_compare, zone_walker,
diag_leg_study, wyckoff_charts) corrige preço/recorte/domínio sem mudar
call sites; D1 só corrigiria quem passa anchors (hoje só o touch_audit),
deixando diagonais erradas nos sweeps/backtests com este mapa de fim de
semana. Custo: 1 re-extract barato. Chave aditiva segura: `ZoneMap`
(schemas.py:185) → `extra="allow"`.

**Edits (3 arquivos + 3 testes novos):**
1. `zone_extractor.py` → `out["time_anchors"]` = `[[px, iso], ...]` ou
   `None` (âncoras brutas do fit, p/ o consumidor refazer o eixo).
2. `zone_sources.py` → modo espaço-X no `ZoneMapSource`:
   `_load_bar_fit` (lazy import do `fit_x_by_bar`, sem ciclo), `_pos_to_ns`
   (interpolação por posição de barra → fim de semana anda 1 posição, não
   52h), `_x_to_ts` (t0/t1 do ROI NA UNIDADE do índice → ver armadilha),
   `_x_to_ns` com fallback wall-clock, `_build_diagonals` passa `x1/x2`,
   `_diagonal_zone` avalia o preço em **índice de barra** quando há
   âncoras (domínio segue em ns via índice, monótono). Sem âncoras
   válidas → **fallback = comportamento anterior** (testes verdes).
3. `touch_audit.py` → `anchors = zm["time_anchors"] or map_calibration(...)`
   (JSON primeiro; dispatch fica p/ mapas antigos).
- **Armadilha encontrada e resolvida:** `range_lo` (`np.searchsorted` em
  `bar_times`) recusa conversão lossy → índice em µs vs `pd.Timestamp(ns)`
  com dígitos sub-ns → `ValueError: Cannot losslessly convert units`.
  Fix: `_x_to_ts` arredonda p/ a unidade do índice (`idx.unit`).
- **Testes novos (3):** `test_time_anchors_bar_index_mode_overrides_wall_clock`
  (mapa sintético qui→seg sem fds: preço 3800.0 no índice vs 3826.7 no
  wall-clock, t0 = bar 68 = 18/12 09:00, fantasma fora do segmento),
  `test_without_time_anchors_keeps_wall_clock_fallback`,
  `test_extract_persists_time_anchors_for_bar_index_mode`.

**Suites:** VisionMap **389 passed** (386+3) — re-rodada e confirmada
2026-12-26 (103s); PythonAI **370 passed + 2 falhas pre-existentes
`test_gann_map`** (dica:600).

**Re-extract:** `REF 16/16 rate=1.0 passed=True H=14 V=13 D=24` →
`zones/zonemap_minmap_m15big.json` agora com `time_anchors` (6 âncoras).

**Fetch CSV:** `fetch_m15_window.py` RODADO (terminal64 lançado p/
`mt5.initialize()`): **2268 barras, 20/11 00:00 → 24/12 19:30** — o
histórico do broker termina em **24/12 19:30** (END pedido 25/12 23:59
sem barras); cobre as 6 âncoras. CSV em `%TEMP%\opencode\XAUUSD_M15_window.csv`
(dataset canônico intacto).

**Sanidade do fix (com a janela):** xfit slope **2.405056056** resid
**0.266px** n=6 (bate com o fit do §8.3); **t0 = 17/12 16:37** (era
18/12 14:05 = +21.5h), t1 = 24/12 19:30 (clamp no fim dos dados; teórico
25/12 09:00 sem barras), `range_lo` = bar 17/12 16:45 (recupera as ~86
barras da borda), `in_range(0)` False; 24 diagonais com domínio em ns
via índice.

**touch_audit + pernas (§8.9(3)):** `--out VisionMap/python/output/touch_minmap_m15big`:
- **145 toques em 22 diagonais** (D8=21, D21=13, D14=D17=11, D16=10, …);
- REJECT **73 (50.3%)** · BREAK **62 (42.8%)** · NONE **10 (6.9%)**;
  BUY 50 / SELL 85; latência média **5.7 barras** (mediana 4);
- fit x 2.405056 resid 0.27px; **145/145 marcadores dentro do ROI**
  (overlay conferido visualmente: marcadores sobre as velas, legenda
  `toques=145/145 BUY=50 SELL=85 toque=10` bate);
- `diag_leg_study`: 145 linhas → `outcome_96` **target 64 × stop 69**
  (+1 timeout, 11 NaN); REJECT 45 stop/26 target, BREAK 24 stop/38
  target; `ret_atr` médio **+1.00** (mfe 3.95 / mae 2.45).

**Sanidade vs estudo 23–24/12 (§8.9(4)) — PASSOU:** janela do mapa
grande = 26 toques (19 em 23/12, 7 em 24/12) vs 20 do estudo (15+5);
**19/20 toques do estudo casam no MESMO timestamp** no mapa grande com
**|Δpreço| p50 = 0.54$ / p90 = 1.58$** (todos < 5$) e **labels iguais em
84.2%** (3 divergências = preço do toque na fronteira REJECT/BREAK +
conjunto de diagonais maior no mapa grande). Contagem extra (26 vs 20)
esperada: o mapa grande tem 24 diagonais vs 10 do estudo.

**Artefatos copiados (padrão §2, uncommitted):**
- `VisionMap/study/diagonais/touch_catalog_minmap_m15big.csv`
- `VisionMap/study/diagonais/legs_minmap_m15big.csv`
- `VisionMap/study/diagonais/overlays/touch_overlay_minmap_m15big.png`
- `VisionMap/study/diagonais/INDEX.md` → nova **sec 7**
- saída crua: `VisionMap/python/output/touch_minmap_m15big/` (untracked)

**Limitações registradas (fora do escopo deste fix):**
- `nodes` (`add_nodes`, extractor) ainda usam `time_scale` wall-clock —
  não afetam o touch_audit (não lê nodes), mas o `time` de um node pode
  errar horas neste mapa;
- `live_features._out_of_map_range` lê `time_range` direto do JSON (não
  passa por zone_sources) — este mapa é de estudo, não de produção;
- `verticals[].time` e `zones[].time_*` do extractor seguem wall-clock
  (origin bug §8.8 → consertar só se um consumidor precisar).

**PROXIMO EXATO:** (7) commit SO COM PEDIDO → stage: `zone_sources.py`,
`zone_extractor.py`, `touch_audit.py`, `tests/test_zone_sources.py`,
`tests/test_zone_extractor.py`, `ref_levels.py`,
`zones/zonemap_minmap_m15big.json`, 3 artefatos
`study/diagonais/*m15big*`, `INDEX.md`, este handoff (README CEO e
`dica.txt` já entram nos commits da linha — re-ler `git status` antes).
Pendências que continuam: restart uvicorn (rota /touches, §9 do
HANDOFF-TOUCHES), marcadores em pivo/ponta da vela (§3), parser
runVM_only, Order FAILED 17/12, guard ai_drift, D53+. API :8000 viva
(não matar); terminal64 lançado pelo fetch (deixado aberto); sujo alheio
intacto.

> **FEITO pela janela paralela 26/12 19:56:** commit `8084712` (stage
> acima, 17 arquivos, pushado) + registro `c9450eb`. O item (7) acima está
> CONCLUÍDO; as pendências da última linha avançaram em **§8.12**.

## 8.12 Pendências da lista — avanço da sessão 26/12 20:01 → 27/12 01:37 (STOP)

**STOP do usuário** 27/12 01:37 («salve tudo processo detalhado e para
tudo vamos continuar depois»). Nada commitado nesta janela. Trabalho feito
nesta sessão (pedido «vamos resolver as pendencias da lista»):

### (1) restart uvicorn (rota /touches) — FEITO

- API **MORTA** no probe inicial (porta 8000 sem listener; `GET /jobs` e
  `POST /touches` = conexão recusada); nenhum python/terminal/tester
  rodando antes do boot (0 processos para matar).
- Boot pela receita padrão: `PythonAI\.venv\Scripts\python.exe -m uvicorn
  api.app:app --host 127.0.0.1 --port 8000` (cwd=`PythonAI`), logs
  `PythonAI/api_run.20261226.2005.{out,err}.log` → redirector pai 6780 →
  filho **14596 LISTEN :8000** (subida ~20:05; startup incluiu retrain
  `promoted: False reason=gate_failed candidate=zone_model_v3` e frame
  anchor log — comportamento normal).
- **Armadilha de prefixo:** probes `/jobs` e `/touches` davam 404/405 —
  as rotas reais têm prefixo **`/api/zonemap/*`** (`zonemap.py:87`).
  Probes corretos: `GET /api/zonemap/jobs` = **200** ·
  `POST /api/zonemap/touches {}` = **400** («informe zonemapPath ou
  jobId») · zonemapPath inexistente = **404** · `GET /ai/guard` = **200**.
  Rota `/touches` NO AR (pendência fechada).
- **Nas 01:37 do STOP:** API viva sob **PID 17368** (start 27/12 00:54 —
  subida nova feita por outra janela; PIDs 6780/14596 não existem mais;
  mesma receita, logs `api_run.20261226.2005.*`), probes jobs=200 /
  touches=400 confirmados de novo. **API :8000 viva — não matar.**

### (2) parser `runVM_only.htm` — FEITO (métricas extraídas)

Relatório do run de 25/12 (`Terminal\runVM_only.htm`, 285.638 B, em
português; seções de resultado ~linhas 840–995, ordens 1021+, deals 1440+):

| Métrica | Valor |
|---|---|
| Barras / Ticks | 1196 / 71648 |
| **Lucro Líquido Total** | **+11.24** (balance final 1011.24 = +11.24) |
| Rebaixamento Absoluto (saldo / equity) | 42.31 / 45.64 |
| **Rebaixamento Máximo (saldo / equity)** | **97.21 (9.22%) / 114.38 (10.34%)** |
| Lucro Bruto / Perda Bruta | 253.12 / −241.88 |
| **Fator de Lucro (PF)** | **1.05** |
| Retorno Esperado (Payoff) | 0.11 |
| **Total de Negociações** | **99** (198 ofertas) |
| Vendas (42, 38.10% ganhos) / Compras (57, 26.32% ganhos) | 42 / 57 |
| Negociações com lucro / perda | **31 (31.31%) / 68 (68.69%)** |
| Maior lucro / maior perda | 24.74 / −23.47 |
| Média lucro / média perda | 8.17 / −3.56 |
| Max ganhos consec ($) / perdas consec | 5 (35.01) / 9 (−1.79) |
| Máx lucro consec / perda consec | 58.94 (4) / −72.71 (7) |
| Duração posição (mín / máx / média) | 0:00:02 / 30:00:38 / 0:53:06 |
| Sharpe / Z-Pontuação / Recuperação | 0.81 / −2.37 (98.22%) / 0.10 |
| OnTester / Margem | 0 / 25291.41% |

- **`invalid_stops` = 0** (nenhum `[Invalid stops]` no relatório).
- Datas com trades no relatório: 01,02,03,07,08,09,10,13,14,15,16,17,18/12
  — **SEM 04,05,06,11,12/12** (sábados/domingos 05-06 e 11-12 + **sexta
  04/12 com ZERO trades**, ver (3)).
- Aprovações `[AI] VISIONMAP APPROVE` circulando (scores 0.05–0.25);
  resultado bruto do run (já registrado antes): **+11.24**, 337 APPROVE,
  guard_block=0.

### (3) Order FAILED 17/12 (retcode=10018) — INVESTIGADO (causa raiz IDENTIFICADA)

Fonte: `Tester\logs\20261225.log` (o .htm não contém os erros — grep
`10018|Order FAILED|market closed` no .htm = 0 hits).

- **33 falhas `Order FAILED: market closed retcode=10018`** no log,
  distribuídas: **2026.12.03 = 6 · 2026.12.04 = 25 · 2026.12.17 = 2**
  (não era só 17/12 como a pendência sugeria).
- **17/12:** 2 falhas, ambas **18:45** (13s e 30s = retry da mesma ordem:
  `sl_req=3692.375 tp_req=3729.924 → tp_norm=3715.466`, bid 3703.851) —
  último trade executado do dia foi 15:50 (deal #199), depois o EA
  tentou abrir posição às 18:45 e o tester respondeu mercado fechado.
- **04/12 (sexta):** **25 falhas o dia INTEIRO** (00:30 → 21:00,
  ex.: 00:30, 01:15, 07:15, 11:30, 12:00, 14:45, 15:15, 15:45, 16:45,
  17:00, 20:45, 21:00) — **todas com `[AI] VISIONMAP APPROVE`
  imediatamente antes** (sinal aprovado, ordem rejeitada) → explica
  **0 trades em 04/12** no relatório. Bid/ask VÁLIDOS em todas
  (ex.: bid=3734.991) — preço existia, o teste considerava o mercado
  fechado naquele instante.
- **03/12:** 6 falhas 18:45–19:45 (mesmo padrão fim-de-dia da 17/12).
- Padrão de horas das 33: 00h×2, 01h×2, 07h×2, 11h×2, 12h×2, 14h×2,
  15h×4, 16h×2, 17h×2, 18h×4, 19h×4, 20h×3, 21h×2.
- **Interpretação:** 18:45 quinta (03/12 e 17/12) = fim da sessão
  diária do ouro no modelo do tester (pausa diária ~18:00–19:00 server
  time do broker); **04/12 inteiro = dia sem sessão no modelo de
  simulação** (provável ausência de ticks de sessão para aquele dia no
  cache do tester — histórico de barras existia, ticks de sessão não).
  Não é bug do EA: `CTrade::OrderSend` devolveu `10018` honesto e o EA
  não re-tentou fora da sessão. **Nenhum trade perdido por invalid
  stops;** os 33 failed = tentativas fora de sessão (sinal aprovado mas
  execução impossível).
- Log contém **2 execuções** do mesmo run (00:10 e 15:57/16:04 wall =
  re-run) — falhas duplicadas idênticas nas duas, confirma o padrão.

**Conclusão:** pendência fechada como **comportamento do modelo de
simulação (sessões do broker), não defeito do EA** — registrado; se
quiser zerar, seria preciso tick-data completo de 04/12 (fora de escopo).

### (4) guard `ai_drift` — DIAGNÓSTICO ATUAL (decisão D53+ pendente)

`GET /ai/guard` (200) no STOP:

```json
{"blocked":true,"reasons":["ai_drift"],"detail":"ai_drift",
 "model":"zone_model_v2","active_model":"zone_model_v2",
 "age_days":9.35,"rows":17586,"eligible":1890,"overdue":39,
 "resolved":1851,"hit_rate":0.59,"floor":0.7363}
```

- **hit_rate 0.59 < floor 0.736** → blocked há ~9.3 dias (desde ~18/12).
- `overdue=39` (acima do limiar 20 de `no_outcomes`) = há episódios sem
  resultado resolvido puxando o hit_rate p/ baixo junto com os reais.
- Na subida da API: `promoted: False reason=gate_failed
  candidate=zone_model_v3` + `[retrain] gate_failed` — **retrain tentou
  promover `zone_model_v3` e o gate reprovou** (v2 segue ativa; retrain
  autônomo já está ativo e continua falhando no gate).
- Caminhos p/ **D53+** (decisão do usuário, §4.7 do HANDOFF-ITEM5):
  (a) **aceitar o drift** (score route não aplica guard; EA só age com
  `detail=ai_drift` — episódios já agiram, risco de pauseAI mid-run
  baixo); (b) **retrain manual** com dados novos (o automático falha no
  gate F1/REJECT); (c) **resolver `overdue=39`** (resolver os episódios
  pendentes pode subir o hit_rate sozinho — mais barato, investigar
  primeiro). **Recomendação provisória: (c) → (a), evitar (b) sem
  investigar por que o v3 falha no gate.** Decisão NÃO tomada (STOP).

### (5) Itens NÃO tocados (confirmado)

- **§3 marcadores em pivo/ponta da vela** = **sessão paralela em curso**
  (diffs novos em `touch_audit.py`/`tests/test_touch_audit.py` após o
  `8084712`, anunciados no dica) — não tocados, sujo intacto.
- **D53+**: não escrito em `DECISIONS.md` (depende da decisão (4);
  `DECISIONS.md` segue em D52, próximo livre D53).
- `live_features*`, artifacts, MQL5/Config/Dashboard/magic, handoffs
  F2/ITEM5, `mapnew/`, `a.txt`, `ai.txt`, `_tmp_patch7.py`: intactos.
- **PROXIMO EXATO (retomada):** (a) decisão do usuário D53+ (recomendação
  (c)→(a) acima); (b) se pedir, commit `[VISIONMAP]` do stage §8.12
  (este handoff + README CEO + dica.txt — re-ler `git status` antes);
  (c) §3 = esperar a paralela; (d) stage F2/ITEM5 continua só com pedido.

## 8.13 Re-investigação independente das pendências 1–2 pela janela 27/12 01:30→02:05 (STOP)

> **Aviso:** escrito por OUTRA janela (CEO/opencode, retomada pos-commit
> `de57fc3`) enquanto o §8.12 acima (janela paralela, parada 01:40) já
> existia — append só, nada do §8.12 foi alterado. Diferenças
> complementares abaixo; fatos novos marcados. Aviso registrado em
> `dica.txt`. STOP do usuário 02:05 («salve tudo processo detalhado e
> para tudo»); nada commitado nesta janela além do `de57fc3` (pedido
> «comita» do início).

### (1) parser `runVM_only.htm` — RE-FEITO, cross-valida §8.12 (2×)

- Extração independente: strip de tags → `%TEMP%\opencode\runVM_only.txt`
  (960 linhas) — **métricas IDÊNTICAS à tabela do §8.12**: +11.24 · PF
  1.05 · 99 trades/198 ofertas · WR 31.31% (31W/68L) · shorts 42
  (38.10%) / longs 57 (26.32%) · DD máx 97.21 (9.22%) saldo / 114.38
  (10.34%) equity · absoluto 42.31/45.64 · gross 253.12/−241.88 ·
  payoff 0.11 · Sharpe 0.81 · Z −2.37 · recup 0.10 · média +8.17/−3.56 ·
  maior 24.74/−23.47 · consec 5W/9L · duração média 0:53:06 · barras 1196
  / ticks 71648 / qualidade 100%.
- **Novo:** tabela de estados das ordens no .htm = **198/198 `filled`,
  0 canceled/rejected** (as falhas 10018 não entram no relatório — são
  tentativas que nunca viraram ordem); **`invalid_stops` = 0** confirmado
  (0 ocorrências de "invalid" no texto).

### (2) Order FAILED 10018 — re-investigação com achados que REFINAM o §8.12

O §8.12 interpretou «18:45 quinta = pausa diária ~18–19h» e «04/12 =
dia sem sessão no tick-model». Evidência nova contradiz/refina:

- **(a) Padrão SEMANAL, não diário:** agregado dos **4 logs** do tester
  (`20261222/23/24/25.log`): falhas **SÓ em qui 18:45–23:30 + sex
  00:15–21:00, ZERO seg–qua**, recorrente em **3 semanas** (03–04,
  10–11, 17–18/12). Pausa diária 18–19h está descartada: fills à noite
  existem em seg/qua (08/12 19:15, 09/12 19:15–21:00, 16/12 18:30–21:00,
  01/12 19:30–21:45). «Ticks faltando em 04/12» está descartada: **13
  `[AI] VISIONMAP APPROVE` dispararam em 04/12** (ticks existiam) e
  `dataset/XAUUSD_M15.csv` tem **88 barras 00:00–21:45 em 04/12 e 11/12**
  (e 4 barras domingos 23:00–23:45).
- **(b) Agenda oficial vs simulador:** Exness XAUUSD (UTC, inverno pos
  01/11/2026, Help Center): abre **dom 23:05**, fecha **sex 21:58**,
  pausa diária **seg–qui 21:58–23:00:30** (+close-only até 23:02), sab
  fechado. O **histórico real do broker CASA com a oficial** (qui 92
  barras dia todo incl. noite; sex 88 até 21:45; dom 4). Mas o **tester
  fecha qui ~18:45 → sex inteira** (até 21:00, última tentativa) →
  **sessão do servidor simulado ≠ agenda oficial ≠ histórico** =
  **anomalia do simulador/symbol-info do tester**, não do EA e não do
  broker.
- **(c) EA descartado:** log de inputs = `InpLondon/NY/AsianEnabled=true`,
  `InpRolloverBlockMinutes=0`, `InpOffScheduleEnabled=false` (janela
  off 22:00–06:00 desligada) — nenhum filtro de sessão do EA bloqueou.
- **(d) Impacto quantificado (NOVO):**
  - **17 tentativas de entrada rejeitadas** no runVM_only (3 qui 03/12 +
    **13 sex 04/12** + 1 qui 17/12); 155 APPROVEs → 99 trades.
  - **Trailing stop bloqueado na janela:** posição **#130** (sell
    10/12 17:00 @3732.794) = **1902 modify failed** (10/12 19:00 → 11/12
    23:59) + **~10340 eventos** em 11/12 (spam de retry a cada ~20s);
    SL travado no original 3732.063 → saída **dom 13/12 23:01 = +0.73**,
    enquanto o trailing apontava alvo **3672–3680** (preço esteve lá na
    sexta) ≈ **+59$ perdidos só nessa posição**.
  - Consequência: **resultados do teste são PESSIMISTICOS** vs mercado
    real nas janelas Qui18:45→Sex (entradas perdidas + saídas sem
    trailing).
- **(e) Fechamentos na janela são permitidos** (13/12 23:01 e 14/12
  23:37 = closes de posição) = coerente com janela «close-only/fechado»
  do servidor (abrir proibido, fechar ok).
- **(f) 17/12 detalhe:** 1ª falha 18:45:13 (APPROVE 0.143 logo antes,
  bid 3703.288); o 2º hit do dia (18:45:30, sl_req 3692.375 idêntico) é
  do **outro bloco de execução** do mesmo log (runs 00:10 e 15:57 =
  mesma re-execução, como já notou o §8.12); após a falha o EA seguiu
  até deinit 23:59:59 sem mais tentativas.
- **Ação sugerida (não feita — STOP):** em próxima run, (i) checar
  `symbol_info`/especificação do símbolo no tester (horário gravado) ou
  rodar 1 dia-sex curto com modelo *real ticks* para ver se o 10018
  persiste; (ii) opcional: filtro de sessão no EA p/ não emitir sinais
  na janela (evita spam de 10018) — só depois de confirmar se é
  anomalia do simulador.

### (3) guard `ai_drift` — probe 02:0x (estado estável)

`GET /ai/guard` = `blocked=true ai_drift, hit_rate 0.59, floor 0.7363,
age 9.53d, eligible 1890, overdue 39, resolved 1851` — idêntico ao
§8.12 (só `age_days` envelheceu 9.35→9.53). **D53+ não decidido
(STOP)**; recomendação do §8.12 **(c) resolver `overdue=39` → (a)
aceitar drift** segue de pé; retrain autônomo continua `gate_failed
zone_model_v3`.

### (4) Estado / stage

- Commit desta janela: **`de57fc3`** [VISIONMAP] (3 docs STOP do início,
  pedido «comita»); resto **nada commitado**.
- **Stage p/ próximo PEDIDO** (re-ler `git status`): `dica.txt`,
  `Colaboradores/CEO/README.md`, este handoff (§8.12 da paralela +
  §8.13 desta janela, mesma árvore de trabalho). FORA: sujo alheio
  intacto (`live_features*`, artifacts, MQL5/Config/Dashboard/magic,
  handoffs F2/ITEM5, untracked).
- API :8000 viva (pai 9620 → filho 17368 LISTEN, não matar); nenhum
  teste pesado; `DECISIONS.md` segue **D52** (próximo livre **D53**).



## 8.14 Fix do `sem_atr` / XAUUSDc -> XAUUSDm (pedido do usuario, STOP 27/12)

> STATUS (retomada 27/12, pos-STOP): **implementacao CONCLUIDA, nada
> commitado**. Ped 1 da question D53 = "1 XAUUSDm, XAUUSDc nunca mais
> deve existir". Testes, suites, migracao dos CSVs, resolve das 39 e
> probe do guard feitos (sec (5) abaixo); commit so com PEDIDO.

### (1) Analise (read-only, antes do codigo)

- **Causa raiz do overdue=39:** as 39 linhas sao `symbol=XAUUSDc`
  (1807 no CSV, posicoes 16004-16042, bar_time 07/12 01:30-02:00).
  Dry-run `resolve_file` = `sem_atr 39` (nao `sem_historico`): o
  provider M15 de XAUUSDc comeca 06/12 23:00 -> `i=9` -> ATR(14)=NaN
  -> `if not atr_i > 0` -> travado pra sempre. Com o CSV canonico as
  39 resolvem (31/39 model-correct).
- **Correcao da recomendacao do §8.12/(c):** resolver as 39 **nao muda
  o hit_rate**. A janela de drift e `resolved[-100:]` em ordem de
  arquivo = posicoes 17486-17585; as 39 (16004-16042) ficam FORA da
  janela -> hit_rate segue 0.59. A hipotese "(c) sobe hit_rate" esta
  errada; overdue so zera no contador.
- **Ciclo do guard (verificado ao vivo):** `blocked=true ai_drift,
  hit_rate 0.59, floor 0.7363, age 9.6d`; o ciclo
  pauseAI -> `retrain_request.json` -> `_retrain_loop` -> resumeAI se
  auto-drena (request ausente = episodio ja consumido, AI retomada,
  EA nao pausado agora). `/score` NAO aplica guard (o EA bloqueia so
  quando a resposta traz `detail` com guard - PythonBridgeAI
  FinalizeScore).
- **Retrain:** v3 falha o gate honestamente (acc 0.7149 vs 0.7305 =
  -1.55pp no mesmo dataset `zone_dataset_20261219.csv`, stale 19/12);
  max `bar_time` das decisoes = 17/12 23:45 (batch de 15,5k linhas em
  18/12 = migracao antiga) - learning loop com dados congelados.
- **XAUUSDc no historico:** 1807 linhas no main (1768 ja resolvidas,
  39 travadas) + 1508 no `zone_decisions_tester.csv`. A conta live
  atual ja e XAUUSDm (ultimas linhas 25/12 sao XAUUSDm).

### (2) Codigo editado (nao commitado)

- `VisionMap/python/scoreboard.py`: `CANONICAL_SYMBOLS` =
  `{XAUUSDC: XAUUSDm}` + `canonical_symbol()`; `append_decisions`
  normaliza `row["symbol"]` de cada linha (choke point de todo write);
  `canonicalize_symbols(path)` = migracao one-shot idempotente atomica
  (tmp + `replace_with_retry`) do historico gravado.
- `VisionMap/python/resolve_outcomes.py`: `default_fetch` passa o
  simbolo por `canonical_symbol` e, se o frame do terminal comeca
  `< 14 barras` antes de `since` (warmup do ATR), concatena com
  `dataset/XAUUSD_M15.csv` (historico desde 2025-07, dedup
  keep="last"); `resolve_file` usa `canonical_symbol` nos 2 pontos de
  leitura de simbolo (min_bt e loop de resolve).
- `PythonAI/api/routes/ai.py`: `score()` normaliza
  `request.symbol` na entrada via `model_copy` - fetch/features/log e
  resposta nascem XAUUSDm.

### (3) Testes

- `test_scoreboard_contract.py`: `test_backfill_source_is_idempotent`
  AJUSTADO (fixtures XAUUSDc -> XAUUSD; o append agora normaliza
  XAUUSDc, intencao do teste = backfill por simbolo, preservada) +
  3 novos: `canonical_symbol` (matriz pos/neg), `append_decisions`
  nunca escreve XAUUSDc, `canonicalize_symbols` one-shot idempotente.
- `test_resolve_outcomes.py`: `_row()` ganhou param `symbol` + 2
  novos: fetch recebe XAUUSDm p/ linha XAUUSDc (e a linha nao e
  reescrita pelo resolve); `default_fetch` warmup com csv real p/
  frame curto (positivo) + frame quente sem leitura de csv (negativo).
- `test_ai_route.py`: teste novo (score c/ XAUUSDc -> live recebe
  XAUUSDm) **NAO ESCrito ainda** (STOP no meio).

### (4) Nao feito no STOP + proximo exato

NAO FEITO: migracao dos 2 CSVs; resolve unico p/ limpar as 39; suites
VisionMap/PythonAI; probe guard pos-fix. PROXIMO EXATO: (1) teste
ai_route; (2) suites; (3) `canonicalize_symbols` nos 2 CSVs; (4)
resolve CLI (esperado `resolvidas=39, sem_atr=0`); (5) probe
`GET /ai/guard` (esperado `overdue=0`, `hit_rate 0.59` inalterado);
(6) stage; (7) commit so com PEDIDO. PENDENCIA INFRA: restart
uvicorn :8000 p/ a normalizacao do caminho vivo valer (API viva nao
matar). `DECISIONS.md` segue **D52** - D53+ continua **sem veredito**
(o usuario so escolheu a opcao 1 de higiene).

### (5) Execucao pos-STOP (retomada 27/12) - TODO FEITO, nada commitado

1. **Bug novo pego pelo teste** (§4.1 - analise antes do codigo): o
   dry-run continuava `sem_atr=39` mesmo com o simbolo canonico. Causa:
   o corte pre-existente do `default_fetch` (`since - 2 dias`) de uma
   decisao de **seg 01:30 cai no sabado** -> so restam ~10 linhas
   (o terminal nem tem as barras de domingo 23:00; o CSV tem, mas o
   corte as deixava de fora junto com a sexta) -> `i=6..11` < 13 ->
   ATR(14) NaN. **Fix:** corte virou *row-based* - constantes
   `ATR_WARMUP_BARS=14`, `CUT_MARGIN_DAYS=2`, `CUT_STEP_DAYS=3`; o
   corte recua em passos de 3 dias ate restar >=14 linhas antes de
   `since` (ou esgotar o frame); o teste de warmup passou a contar
   linhas (`(df.index < since).sum() < 14`) em vez de comparar o
   inicio do frame com `since - 3.5h` (tempo nao conta fds).
2. **Teste ai_route escrito:** `test_score_normalizes_xauusdc_before_fetch_and_log`
   (score c/ XAUUSDc -> `_StubLive` recebe XAUUSDm; log sem "XAUUSDc";
   `logged[-1].symbol == XAUUSDm`).
3. **Suites:** VisionMap **401 passed** (394 + 3 scoreboard + 3 resolve
   + 1 ai_route); PythonAI **370 passed + 2 pre-existentes test_gann_map**
   (mesmas 2 de sempre, alheias).
4. **Migracao dos CSVs** (`scoreboard.canonicalize_symbols`):
   `zone_decisions.csv` **1807** linhas XAUUSDc -> XAUUSDm;
   `zone_decisions_tester.csv` **1508**; pos-verificacao **0 XAUUSDc**
   restante nos 2 arquivos (main fica 17465 XAUUSDm + 121 XAUUSD).
5. **Resolve real:** `{"resolvidas": 39, "sem_atr": 0, ...}` (dry-run
   antes do fix: sem_atr=39; apos fix: 39/0).
6. **Probe guard (API viva):** `overdue 39 -> 0`, `resolved 1851 -> 1890`,
   **`hit_rate 0.59` inalterado** (confirmou a correcao do §8.12/(c):
   as 39 estao fora da janela `resolved[-100:]`), `blocked=true ai_drift`
   segue (D53+ sem veredito), floor 0.7363, age 9.64d.

**STAGE p/ PEDIDO (re-ler `git status`):** `VisionMap/python/scoreboard.py`,
`VisionMap/python/resolve_outcomes.py`, `PythonAI/api/routes/ai.py`,
`VisionMap/python/tests/test_scoreboard_contract.py`,
`VisionMap/python/tests/test_resolve_outcomes.py`,
`VisionMap/python/tests/test_ai_route.py`,
`VisionMap/python/artifacts/zone_decisions.csv` + `zone_decisions_tester.csv`,
`dica.txt`, `Colaboradores/CEO/README.md`, este handoff.
**PENDENCIA INFRA:** restart uvicorn :8000 (normalizacao do caminho vivo
em `score()`/`append` so vale apos restart; API viva nao matar sem pedido).
