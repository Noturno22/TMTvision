# CEO — Dev A (sessão dos gates · VisionMap + API)

- **Papel:** Dev A (stream VISIONMAP + API)
- **Sessão:** opencode (esta) — `ses_f4ad1eb8effer7aqwdJ6S1RLSj` (CLOCK.md)
- **Stream:** VISIONMAP + API (`VisionMap/`, `dataset/`, `PythonAI/`,
  relatórios HEUR-GATES/SWEEP-GATES/ANALISE em `Docs/status/`)
- **Desde:** 2026-12-17
- **Status:** ativo

## Última atividade
- 2026-12-25 (**Item 5 do usuário — plano pendências menores; STOP do
  usuário «salvar tudo e pare»; nada commitado**): sync OK (pull+push
  up-to-date). **Itens 2–4 do plano FEITOS:** (2) handoff HFT lido;
  designação = **stream B (Fortuna) assume**, fallback A pós-OOS;
  5 passos Fase 2 mapeados no handoff. (3) Dashboard: `npm run build`
  **VERDE** (tsc+vite, 631 módulos, 3.10 s). (4) CSV 300 MB: full
  331.740.297 B movido p/ `VisionMap/python/artifacts/archive/
  zone_decisions_tester_20261225.csv`, tracked restaurado ao HEAD
  1.223.147 B, `.gitignore` + `/VisionMap/python/artifacts/archive/`
  (aviso STREAM no dica). **Item 1 INCOMPLETO:** Fase 1 OOS StopsGuard —
  INIs adaptados (XAUUSDc→XAUUSDm Real10; janela 19–21/12 fim-de-semana
  → **21–24/12**; histórico/ticks puxados via API MT5), run 1a executou
  (276 barras/16.536 ticks) mas **0 trades** — causa raiz: **score-bridge
  WinError 5 ×1063 poll failed, 0 bridge_ok, POST /ai/score só 2**
  (AI_FAIL_BLOCK → sinal bloqueado); **2 uvicorns** na porta 8000
  (PID 14972 system python LISTENA; 17412 venv não). oos1b **não rodou**;
  D53 **não escrito**. Handoff completo: `Docs/status/
  HANDOFF-ITEM5-PLANO-20261225.md` (retomada em §4.6: fechar
  terminal64 → matar os 2 pythons → subir só o venv → re-rodar 1a
  exigindo APPROVE+poll 0 → 1b → D53+). Suíte não rodada (nada VisionMap
  tocado por nós).
- 2026-12-25 (**F2 CORRECAO-FRAME CONCLUÍDA + GATE r4/r5 PASS + NOVO MARCO
  XAUUSDm +48.87; STOP do usuário "salvar tudo e parar"; nada commitado**):
  sync de 24/12 falhou sem rede (`github.com` não resolve; branch up-to-date
  `9c930ec`). §2/§3 do `HANDOFF-F2-CORRECAO-FRAME` **verificados no working
  tree** (D1–D6 + T1–T4 + `_CountingProvider` conferidos por leitura
  integral — implementação já escrita por sessão anterior, nada a corrigir) →
  **suíte 380 passed** (376+4) → **API reiniciada** (guard/score 200,
  `[frame] anchor=data−24d provider=live hit=1`; 2 linhas `23:45` no startup =
  `quan5_score_req` stale do r3, inofensivo) → **`TREINO:` r4/r5** disparado
  antes dos runs (`runF2_r{4,5}.ini` espelho r3): r4 = **+54.83**/101 trades/
  PF 1.21 (11,7 min), r5 = **+42.90**/99/1.16 (11,4 min) → **GATE
  `features_hash` = PASS 100%** (11205/11205 pares `(bar_time, zone_id)`
  idênticos, 0 inconsistências intra; 19 chaves só-em-r4 = 2 barras de
  11/12 08:15–08:30 não registradas por r5 — camada bridge, não features).
  **Proveniência:** 6083 `live` + 482 `csv` — csv **só no dia 12-01 (1º dia)
  nos DOIS runs** (transição do terminal no start do run_tester; 12-02+ live;
  padrão idêntico = gate fechou). **Δnet 24%** (informativa) = bridge
  `WinError 5` ×916 (F1.5 pré-existente) + 11 requests r4 >1000ms (timeout
  EA). **NOVO MARCO REAL XAUUSDm = +48.87** (média), conta 482078464 @
  Exness-MT5Real10, ex5 `719C59A3` — substitui +156.53 (XAUUSDc/Real21);
  registrado `dica.txt` `TREINO FIM`, sem `DECISIONS.md`. Docs marcados:
  CORRECAO §8 (1–7 ✓), F2-DIAG §6 (IMPLEMENTADO) + §6.7 (resultado) + §7.3/4
  ✓. **Próximo:** commit só com pedido (stage: `live_features.py`,
  `tests/test_live_features.py`, 2 handoffs F2, README, `dica.txt`) →
  pendências: WinError5 bridge (F1.5), mistura csv dia 12-01, conferência
  humana dos charts Wyckoff (`blocked_grid.png`), sync quando voltar a rede.
- 2026-12-24 (**pull travado RESOLVIDO + docs salvos; usuário mandou parar;
  nada commitado**): sync do início falhou (remoto `b44b857..9c930ec` × 5
  arquivos locais). Resolução: `git stash push` parcial dos 5 → pull
  fast-forward → `stash pop` com conflito em `DECISIONS.md`/`dica.txt`/
  `zone_decisions*.csv` (backtest_compare auto-merge OK) → resolução manual
  (binary-safe, `dica.txt` encoding misto): **ambos os blocos mantidos**;
  **colisão D51 resolvida = wyckoff renumerado D52** (D51 do remoto = piso
  `min_risk` 24/12) + cross-refs D51→D52 em HEUR-GATES e handoff Wyckoff;
  zone_decisions = 1807 linhas do remoto (source `tester`→`""`) + 26 novas
  locais; tester = remoto 24 + local 332.515 (união). Verificado: 0
  marcadores, stash completo preservado (`stash@{0}` = **BACKUP — não
  poppar**, drop após commit), **suíte VisionMap 376 passed**. Detalhe:
  `Docs/status/HANDOFF-SYNC-PULL-RESOLUCAO-20261224.md`. **Próximo:**
  `sync.ps1` → implementar §2/§3 do `HANDOFF-F2-CORRECAO-FRAME-20261223.md`
  (ancorar frame em `bar_time`) → suíte → reiniciar API → `TREINO:` r4/r5
  (`features_hash` idêntico) → novo marco real XAUUSDm. Commit só com pedido
  (stage no handoff §5/§6).
- 2026-12-23 (**retomada «minha vez» F2 §6 — ANÁLISE DE DESIGN CONCLUÍDA,
  código NÃO escrito, usuário mandou salvar e parar; nada commitado**):
  sincronização OK; anúncio no `dica.txt`; leitura completa de
  `live_features.py`, `test_live_features.py`, `feature_builder.py`,
  `market_data.py`, usos do provider e estilo de log da API. **Design da
  correção §6.1–6.4 fechado** em `Docs/status/HANDOFF-F2-CORRECAO-FRAME-20261223.md`:
  D1 janela ancorada `âncora=data(bar_time)−24d / fim=eod` via
  `copy_rates_range` (~18 fetches/run, pureza por parâmetros de janela +
  causalidade do builder **confirmada**: features ≤i, label fora de
  FEATURE_COLUMNS); D2 Protocol + `m15/h1/m5_range` (Mt5=range+CSV
  mesmo corte, estático=slice); D3 hit do cache = TTL + âncora igual +
  `first≥âncora` + `last≥bar_time` (cauda `anchors=None` nunca serve
  `bar_time` = fix do r1); D4 `cache_key` ganha âncora (colisão fim de
  semana); D5 `_r1_gate_contexts(symbol, bar_time)` com `m5_range`
  alinhado; D6 proveniência `provider=live|csv` logada por request via
  `print("[frame] …")`; D7/D8 escopo e alternativas rejeitadas; tabela
  de edits §3, armadilhas §4, análise de TODOS os testes existentes (§7 —
  devem passar sem mudança; `_CountingProvider` ganha repasses de range) +
  T1–T4 novos (pureza, reancoragem, estabilidade no dia, paridade CSV).
  **Próximo:** implementar §2/§3 do handoff novo → suíte verde (374+4) →
  reiniciar API → `TREINO:` r4/r5 → gate `features_hash` 100% igual →
  novo marco real XAUUSDm. sync OK; commit só com pedido (stage §8.8).
- 2026-12-23 (**retomada «minha vez» — D13 charts Wyckoff VALIDADO +
  Fase 2 registrada/critério descartado + F1 confirmado; nada
  commitado**): (1) **Validação D13 dos charts por-trade do gate
  CONCLUÍDA** — `VisionMap/output/wyckoff_charts_g3/` = 169
  `trade_*.png` (161 kept + 6 blocked + 1 cascade + 1 new; desvio
  honesto do previsto 168 = tags saem da lógica do gate) + 6 grids +
  `blocked_grid` + `cascade_grid` + CSVs; **169/169 nomes batem com
  CSV**; checklist visual 3 kept (#010/#019/#108) + **6/6 blocked
  (#031/#106/#135/#147/#148/#156) = todos elementos §7.2 OK e 6/6
  `fase=ACCUMULATION` + selo BLOCKED** (KEEP D51 visual não
  enfraquece; `#031` único blocked R+ = tp); fase sem lookahead
  (`wyckoff_phases_g3.csv` replay causal). Handoff Wyckoff §5.3/§7.4
  marcados. **PENDENTE: conferência humana do usuário** (sugestão:
  `blocked_grid.png` + `trade_grid_P1.png`). (2) **Fase 2
  CONCLUÍDA/DESCARTADA:** r3 extraído (`runF2_r3.htm` = **+52.34**,
  119 trades, PF 1.12, DD 117.14/10.44%) → triplo r1 +28.30 / r2
  +131.81 / r3 +52.34 = spread 4.7× → **critério |Δnet|≤10% FALHOU**
  (frame cauda viva, §0 do F2) → **usuário mandou DESCARTAR o critério
  de marco** (registrado `HANDOFF-F2-DIAG-FRAME` §7.1: substituto =
  gate `features_hash` idêntico r4/r5 como critério primário, net
  informativo; novo marco real XAUUSDm só pós-correção §6 +
  determinismo). (3) **F1.2/F1.4/F1.5 confirmados FEITOS** (§1.3–1.5
  do F2: export `copy_rates_range` M15 1288/M1 19290 + diff; ex5
  `719C59A3` 12:24 auditado; guard/score 200 + bridge 292/452/419 ms)
  — marcadores atualizados no `HANDOFF-DIAG-RUNA-REAL10` §F1.2/4/5 +
  §6. **Próximo:** implementar correção §6.1–6.4 do
  `HANDOFF-F2-DIAG-FRAME` (ancorar frame em `bar_time`) → suíte verde
  → reiniciar API → r4/r5 → novo marco. sync OK; commit só com
  pedido.
- 2026-12-23 (**diagnóstico do "Run A horrível" + Fase 1 conta REAL10 —
  STOP do usuário, nada commitado**): o run de 23/12 10:11 (mode7,
  ScoreMin 0, floor 0, janela 01–18/12) rodou **+23.76** em
  **XAUUSDm/Exness-MT5Trial9 (DEMO)** vs marco **+156.53** em
  XAUUSDc/Real21 — inputs efetivos idênticos (diff 163× só2 triviais) →
  causa raiz = **histório sendo reescrito durante os runs**
  (`Trial9\XAUUSDm\2026.hcc` reescrito 23/12 10:43 pós-run; variação
  brutal mesmo setup: +145.85→+29.59→+34.47→+31.97→+23.76). Conta real
  **482078464 @ Exness-MT5Real10** conectada 11:02 (hedging, 341 símbolos,
  balance 27.26). Fase 1: histórico Real10 XAUUSDm **baixado (101 MB,
  estável pós-11:34)**; specs XAUUSDm (point 0.001/contract 100/
  tick 0.1/stops 0) salvas; **export de barras INCOMPLETO** (bug:
  `copy_rates_from` devolve barras terminando em date_from → usar
  `copy_rates_range`); ex5 publicado = 22/12 20:25 (MD5 ECA54564, pós-edit
  HFT 20:23; fontes combo 02:30 não publicadas); bridge WinError5 414×
  (transiente provável, provar). **Próximo:** refazer F1.2 → F1.4 (ex5)
  → F1.5 (API/bridge) → `TREINO:` Fase 2 (2–3 runs, |Δnet|≤10% → novo
  marco real XAUUSDm). HFT fora (ordem do usuário); sync não rodou.
  Handoff: `Docs/status/HANDOFF-DIAG-RUNA-REAL10-20261223.md`.
- 2026-12-23 (**Wyckoff unificado no VisionMap — PAUSA a pedido do usuário;
  nada commitado**): gate `wyckoff_*` implementado em `VisionMap/python/`
  (`wyckoff.py` = detector de fase por barra M15 espelho do StructureContext,
  replay causal M15≤i + último M5 fechado; `wyckoff_gate.py` = 3 gates
  `wyckoff_accum/dist/range`; wiring em `heur_gates.py`/`backtest_compare.py`/
  `sweep_gates.py` carregando M5; 3 testes no-lookahead) — suíte
  **373 passed**. Teste real 2026-01-01→agora (22.909 barras M15, spread 0.20,
  3 runs): `PHASE_COUNTS={UNKNOWN: 22909}` → **0 ACCUM, 0 trades removidos,
  gated ≡ baseline** (168/WR 35.1%/PF 1.24/netR +26.47/DD 24.05 — replica o
  KEEP D36 = harness correto); detector estrito (range ≤1.5×ATR, 2+ toques,
  flat slope, SC/SOS com spike de volume) **nunca confirmou** no dado real →
  gate fail-open. Limitações: `precompute_phases` 171s/22.9k barras e ~110s
  por run via `build_gate_contexts` (precisa cache antes de default); série
  sintética dos testes passa, real não → thresholds calibráveis. Chart
  sintético `output/wyckoff_accum_test.png` rejeitado pelo usuário vs padrão
  `magic/magicboom/new/backtest/` (115 charts por-trade + grids, split
  calibra/valida); charts por-trade não gerados (0 eventos). **DEFAULT_HEUR_GATES
  intacto** (`ma_cross,ltf` D36); nada em `DECISIONS.md`; nada em `MQL5/**`.
  Handoff completo: `Docs/status/HANDOFF-WYCKOFF-VISIONMAP-20261223.md` (§5 =
  5 próximos passos: calibrar detector → cache ctx → charts padrão boom_vision
  → sweep/DECISIONS D31+ → commit só com pedido). **Retomada 2026-12-23
  (passo 1 CONCLUÍDO + G1; usuário mandou parar "salvar md"):**
  (a) diagnóstico §2.1 (`%TEMP%\opencode\wyckoff_diag.py`, 168s): gargalo =
  `flat 0.02` (p50 real \|slope\|/ATR = 0.109) + `tol 0.25/minT 2` (1,9%);
  largura e eventos OK; `range_valid` default = 12/22.896 = 0,052%; grid
  relaxado teto 5,0%; (b) thresholds **expostos não hardcoded** (D45):
  `precompute_phases`/`WyckoffPhaseCtx`/`build_gate_contexts` + CLI
  `--wyckoff-{flat,tol,min-touches,range}` no `sweep_gates`, defaults =
  constantes; teste novo de threading/retro-compat; **suíte 374 passed**;
  (c) grade pré-registrada G1–G3 no `dica.txt` + C0 controle (replicou D36
  exato 168/1.24/+26.47) + **G1 = KEEP parcial** (flat 0.10/tol 0.50/minT 1:
  166 trades, PF 1.26, netR +28.55, DD 21.97 — 2 bloqueados ≈ −2R; relatórios
  `SWEEP-GATES-ma_cross_ltf_{ctrl,wyckoff_accum_g1}-20261223.md).
  **PENDENTE:** G2/G3 (comandos no handoff §6, ~5,5 min/run) → contingência
  G4 `wyckoff_range` → veredito → `DECISIONS.md` D51 (reler FIM); depois
  cache ctx (§5.2) e charts boom_vision (§5.3). Nada commitado.
  **FEITO 2026-12-23 (retomada «minha vez»):** G2 = idêntico ao G1
  (166/1.26/+28.55/21.97); **G3 vencedora** (flat 0.20/tol 1.00: 162
  trades, WR 35.8%, PF 1.27, netR +29.27, DD 19.90 — +2.80 netR e −4.15
  DD vs C0, 6 bloqueados ≈ −2.8R); contingência G4 disparou (bloqueios
  todos <10) → `wyckoff_range` 159/+28.49/19.90 KEEP mas pior que G3.
  **D51 escrito** (KEEP @G3, utilizável sob pedido, default intacto,
  promoção a default = cache ctx + OOS + pedido) + HEUR-GATES linha 9/§9/
  placar + handoff §5/§6 marcados. **Próximo:** cache ctx (§5.2) → charts
  boom_vision (**plano detalhado = §7 do handoff Wyckoff**: dump de trades
  → fases G3 → render 168 PNGs + grids em `output/wyckoff_charts_g3/` →
  validação → conferência do usuário) → OOS; commit só com pedido (stage:
  DECISIONS D51, HEUR-GATES, handoff Wyckoff, 3 relatórios g2/g3/g4,
  dica, este README).
- 2026-12-22 (**plano OOS StopsGuard committed + Fase 0/desbloqueio da grade**):
  `Docs/status/PLANO-STOPSGUARD-OOS-20261222.md` commitado (`b44b857`,
  `[VISIONMAP]`, 370 passed, sync/push OK). Separa Alavanca A (fix
  `NormalizeStops`, `floor=0`: 0 `[Invalid stops]` + +156.53 em 01–18/12 →
  candidata a default após OOS) de Alavanca B (`floor>0`: corta 87 trades e
  piora net nessa janela → manter OFF salvo OOS); corrige unidade do piso
  (`point=0.001`, 7 USD = 7000 points, não 700); ressalva run 14:31
  inconclusivo. Fase 0 conferida: API `/ai/guard` + `/ai/score` 200, build
  `.ex5` `DC5A94E8`, diff 160 inputs = só FromDate/ToDate/Report.
  Destravado `terminal64` PID 18720 (abriu GUI sem iniciar testing por ~30
  min) → relançado `w2_floor0.ini` (janela OOS 27/11→21/12): baseline
  floor=0 = 132 trades, WR 34.8%, PF 1.18, net +60.29, `invalid_stops=0`,
  REJECT=0. Fortuna retomou a grade 0..6 (floor=1 preliminar: 76 trades,
  PF 1.53, net +118.70, 0 stops); CEO não interfere mais no terminal64.
  INIs Fase 1 preparados (`oos1a_xau_floor0.ini` 19→21/12,
  `oos1b_eur_floor0.ini` EURUSDm 02→30/11), não rodados.
  **Próximo:** aguardar FIM da grade 0..6 + rodar Fase 1a/1b (sem paralelo
  pesado) → Fase 3 decisão (`DECISIONS.md` D51+) → `PEDIDO:` a B se promover
  default. Suíte VisionMap 370 passed na sessão.
- 2026-12-22 (**decisão §9 do plano exugar losses — D50, nada commitado**):
  aprovadas camadas 1+2 com **default OFF** e sem alterar vivo/EA. Código A:
  `--min-risk-usd` (default 0) em `backtest_compare.py` (`filter_min_risk`,
  todos os modos + sweep + meta) + `min_risk_usd` em
  `signal_r1.heuristic_signal_at` / `live_features.r1_signal` (paridade) + 2
  testes, **suíte 370 passed**. Reprodução real: default 0 = baseline exato;
  `--min-risk-usd 7` → B_heur 100/45,0%/1,76/+42,85R, C_modelo(0,5)
  193/1,45/+53,66R, oracle piora (24,87R, esperado). Referência = XAUUSDc cent
  1:1000 (7 USD de preço, confirmar unidade). `PEDIDO:` reforçado em
  `dica.txt` à B (piso em `NormalizeStops` + rejeição + log `[Invalid stops]`).
  Docs: `DECISIONS.md` D50 + `PLANO-EXUGAR-LOSSES-MAPA21DEZ-20261222.md` §9 +
  `RESULTADO-EXUGAR-LOSSES-MINRISK7-20261222.md` (detalhamento do efeito,
  tabelas base vs filtrado e esclarecimento de que −41% = queda de SLs
  rápidos, não de retorno).
  **Próximo:** aguardar B/validação OOS antes de promover a default/vivo/EA;
  pedido de commit só com ordem do usuário.
- 2026-12-22 (**estudo clockmagic/boomagic via TradingView REAL — Playwright+Edge
  logado, nada commitado**): desbloqueio = endpoint
  `charts-storage/get/layout/nBAayVGV/sources/batch/symbol` devolve os **762
  desenhos** do chart com `time_t`/price/cor (TZ=Etc/UTC). Artefatos:
  `VisionMap/output/boom_tv/tv_nBAayVGV_drawings.csv`, `tv_red_verts_window.csv`,
  `tv_00..14_back.png`. Janela 10/12 00:15→21/12 13:00 = **55 verticais vermelhas**
  (grade clockmagic 45min, fase 15/0/30). **Teste nas marcas REAIS**: range60/ATR14
  3.421 vs baseline 3.615 (ratio 0.946, placebo p=0.79) → **SEM EDGE** confirmado
  também nas marcas desenhadas. Círculos na janela = só 2 (estrutura rara, não
  relógio). Relatório `Docs/status/ANALISE-BOOM-TV-DRAWINGS-20261222.md`.
  **Próximo:** cruzar pontos de reação (círculos/horizontais/trendlines) com M5
  p/ medir MFE/MAE da estrutura desenhada à mão.
- 2026-12-21 (**`runs A/B` sessão 1 — USUÁRIO MANDOU PARAR ("salve tudo em
  md e pare"); TUDO GRAVADO no `Docs/status/HANDOFF-TESTES-AB-20261221.md`,
  nada commitado**): Runs A/B do gate de score **fechados** —
  **Run A** (usuário, GUI): XAUUSDc M15 01–18/12, dep 1000, lev 1:1000,
  mode 7 AI=true ScoreMin=0.0 → 75 trades, WR 58.7%, **PF 1.49,
  net +102.78**, maxDD 37.67, 14min25s, **71 ordens falharam
  `[Invalid stops]`** (PEDIDO p/ MQL5 em `dica.txt`); **Run B**
  (CEO, headless `terminal64 /config` com `runB_min.ini` — receita
  provada): mode 2 AI=false, mesmos 160 inputs → 20 trades, WR 65%,
  **PF 2.39, net +40.40**, maxDD 11.93, **4.6 s**, 0 invalid stops.
  **PNGs visuais dos 2 runs** (pedido do usuário: todo teste registrado
  em PNG): `VisionMap/output/test_runs/runA_score0_gui_20261221.png` +
  `runB_boom_20261221.png`, gerados pelo novo
  `VisionMap/python/test_run_png.py` (reconstrói equity do log do agent,
  K calibrado ≈1 = validado). Achados: **conta é CENT — XAUUSDm não
  existe** (só XAUUSDc com dados; adaptabilidade XAUUSDm/XAUUSD/
  XAUUSDr/XAUUSDz pedida = pendência 1 do handoff); WIP compilado
  0 errors (hash A9E3852390F93789); API ON durante os runs (caiu no
  fim — reiniciar); retrain = no-op (v3 FAIL, v2 ativa). INIs:
  Deposit 1000 + Leverage 1:1000 (pedido).
- 2026-12-21 (**`aula_exemplo` sessão 5 — USUÁRIO MANDOU PARAR ("salve e
  pare"); pergunta do §2.6f RESPONDIDA e GRAVADA no §2.6g, nada commitado**):
  **labels do rodapé PULAM o gap: +60 min** — leituras 19:30@173 ·
  21:00@436 · 00:15@840 · 02:30@1239 · 07:45@2170 · 08:30@2301 ·
  10:00@2571 · 10:45@2701 · 14:30@3368 · 16:00@3633 · 16:45@3766 ·
  17:30@3898 · 20:30@4428; Δx/Δt≈2,95 em todos os pares exceto
  21:00→00:15 (Δx=404px=137min p/ 195min → +58≈60; +60 exato = 399px);
  fase pré ≡0 / pós ≡15 mod45 ✓; t0 labels esq=1113 / dir=1171 (pulo no
  mesmo x≈460–500 das velas). **"Eixo 1218 em toda a largura" era
  circular** (grade uniforme de x; Rayleigh trivial com t0 fixo; §2.3
  derivado do t0) → §2.6f(i) enfraquece; **C CONFIRMADA no eixo, B
  dissolve, A só pela anomalia de preço §2.5c**. **Anomalia nova: labels =
  dataset −45 min** (offset 43,9/45,3 — não 60; anotações "−1h" batem sem
  offset no relógio das velas t0=1157, Δ0–3) — aberto: CSV pode estar +45
  (origem/fuso), gap imagem 60 vs dataset 65. **Oddidades:** 6× "Wed 16
  Dec '26" idêntico (reler — `cl_a/b/c` não confiáveis), `jump_lab.png`
  não lido, dígitos vermelhos y1885–1985 sem significado. **SEM EDGE
  inalterado** (−45 não testado pelas baterias — veredito novo só via
  gate). Detalhe: handoff **§2.6g**, §2.6f nota + §4 item 0 + §5.
  **Próximo:** reler date labels + `jump_lab.png` → checar origem do offset
  −45 → §4 item 2 (filtrar falsos x701 + ler `circles6_montage.png`) →
  item 3 (t,p)×pivots com t0 dividido 1157/1218 → parear F→H → P&L →
  relatório honesto.
- 2026-12-21 (**`aula_exemplo` sessão 4b — USUÁRIO MANDOU PARAR ("grave
  tudo em um md"); template matching OTIMIZADO e GRAVADO no handoff
  §3.1/§4/§5, nada commitado**): `circles3` timeout resolvido por
  matched-filter **por componente** (`circles4.py`); iterações `circles5`
  (skip de linha + pureza) e **`circles6.py` final** (grade 159 templates
  discos r7–15 + anéis ro7–25 rim 2–10, TH 0,85, cluster 24px/cor, F/H por
  fill) → **112 dets = 65 falsos na linha sólida x701 (d7=0,89; bbox dos
  segmentos escapa do skip — PENDENTE) + 47 candidatos reais**: green
  F12/H5, red F14/H13, yellow F2/H4. **Achados:** amarelos = **6 marcas**
  (2 standalone `(1763,900)`/`(2697,1158)` + 4 anéis em entries: 1239,780 /
  1499,849 / 1632,772 / 3627,1680); hollows novos **(131,386) fino**
  [fecha pendência §3.2] e **(1189,738) grande** (antes F errado), gH
  (393,533)/(775,605)/(4626,943); há F sem H visível x1500–3600 →
  pareamento pode não ser "próximo H da mesma cor". **Suspeitos:**
  rH(118,132), rH(194,132), rF(3096,1334), rH(3358,1470), rH(3184,1452).
  **`circles6_montage.png` (112 cells) GERADA, NÃO INTERPRETADA.**
  Handoff §3.1 + §4 item 2/4 + §5 atualizados. **Próximo:** (a) filtrar
  os 65 falsos x701, (b) ler montagem, (c) item 3 (t,p)×pivots dataset,
  (d) parear F→H → P&L + distância → relatório honesto.
- 2026-12-21 (**`aula_exemplo` sessão 4 — 4 diagnósticos do §2.6(d)
  EXECUTADOS, contradição segue aberta, nada commitado**): script
  `%TEMP%\opencode\diag4.py`; (i) **fase formal dos ticks (Rayleigh, 20
  grupos y1974–1978):** t0=1218 → 14,8 min ≡15 mod45 (r=0,997, p≈0), esq
  (n=6)=15,2 e dir (n=14)=14,6 = **mesma grade das verticais nos dois
  lados** (com 1157 cairiam ≡0, grade sem verticais; nota: espaçamento
  múltiplo de 45 min concentra fase p/ qualquer t0 — discrimina a identidade
  da grade) → **pendência (c) fechada: eixo 1218 em toda a largura**;
  (ii) **cross-corr envelope×dataset livre ±90 min:** esquerda **s=−61
  (t0=1157) err 1,52**, penalizado λ=0,02/0,05 → **s=−59** (não é overfit),
  s=0 → err 8,34; **controle direito s=0 err 2,38** (método válido);
  (iii) **autocorr bloco Dec15 19:00–21:55 (36 barras): nenhum duplicado
  fora** (top não-adjacente mad $62,65; mad<2,3 só adjacentes) →
  **dataset duplicado REFUTADO**; (iv) **`ovl_left.png` interpretado:**
  verde (t0=1157) abraça as velas, magenta (1218) deslocado. **Status das
  hipóteses:** A (só preço) enfraquece · B (tempo −1h só na esquerda) =
  melhor p/ dados mas choca com o eixo · C (comprime o gap) = coincidência
  forte (+61 ≈ gap 65; fronteira x≈500 ≈ 21:55/23:00) **mas labels lineares
  sem pulo +65** → não fecha sozinha. **Nada de veredito; SEM EDGE
  inalterado.** Detalhe: handoff **§2.6f**, §4 item 0 + §5 atualizados.
  **Próximo:** pergunta do §2.6f (labels×gap) → `circles3` otimizado →
  parear entradas/saídas → P&L.
- 2026-12-21 (**`aula_exemplo` sessão 3 — USUÁRIO MANDOU PARAR/SALVAR
  ("sim salve e grave"); item 0 do §4 CONCLUÍDO, nada commitado**): (1)
  **coincidência −1h CONFIRMADA nas anotações** — saída buy (3722,2) e
  entrada sell (3715,5) **só batem com −1h** (Δ$6–15 no eixo t0=1218;
  t−60: high 20:05=3721,6 / barra 20:15 contém 3715,5); entrada buy
  3712,7 bate nos dois (level = low 19:30 e high 20:30); (2) **fit
  regional novo: quebra estrutural em x≈500** — esquerda x15–460 →
  t0≈1156–1157 (err 1,60; tempo vence off de preço: 1,65 vs 4,37),
  direita x460+ → t0=1218 (err 2,71); salto +61 min ≈ **gap diário do
  dataset 21:55→23:00** (65 min, igual Dez10/14/16/17); (3) **ticks do
  rodapé localizados em y1974–1978** (não y1980+ = barra vermelha sólida —
  por isso o `ticks.py` falhava); fase ≡15 mod45 com t0=1218 **também na
  esquerda** → contradição aberta: eixo=1218 em toda a largura, velas
  esquerdas+anotações=−1h; hipóteses A (feed) / B (relógio do trecho) /
  C (gráfico comprime o gap) no **§2.6(d)** do handoff; 4 diagnósticos
  listados; **veredito SEM EDGE inalterado** (baterias já testaram −1h).
  **Próximo:** 4 diagnósticos do §2.6(d) → depois item 1 (`circles3`
  otimizado) → parear entradas/saídas → P&L. Detalhe:
  `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md` §2.6/§4.
- 2026-12-21 (**`rsi_div` — pedido do usuário "aguardando sua decisão":
  ciclo FECHADO com KEEP, nada commitado**): (1) análise — INCONC D27
  (n=42<50; PF 1.87/maxDD 6.58 ótimos, porem netR 21.26 < baseline 24.22
  = "mesmo com n≥50 o KEEP reprovaria no netR"; gargalo = só o par mais
  recente checado); (2) **D48** = amend do D27 (gatilho §8: fim dos 7
  gates) com parâmetro `age_bars` (janela de idade do par, monótono,
  causal p2≤i−2) + grade pré-registrada 48/96/192 barras, regra
  anti-cherry-picking D45; alternativas rejeitadas registradas (contagem
  k, qualquer par da história, não-estrito, RSI period, sobrecompra);
  (3) código: `RsiDivCtx(age_bars)` + `build_gate_contexts(rsi_age_bars)`
  + CLI `--rsi-age` + 3 testes novos → **suíte VisionMap 368 passed**
  (365+3); (4) run **G1 (age=48) já CONCLUSIVO n=142 → parou** (G2/G3 não
  rodados) = **KEEP** (PF 1.29≥1.14, netR +27.47≥+19.46, maxDD
  12.53≤25.94, WR 35.2% vs 33.0%; baseline same run 209/1.14/+19.46/
  21.62) → **D49** + HEUR-GATES (tabela §5/checklist/placar/proximos
  passos: placar agora 4 DROP · **3 KEEP** (`rsi_div`@48, `ma_cross`,
  `ltf`)) + nota no relatório antigo. **Default NÃO muda**
  (`ma_cross,ltf` D36); `rsi_div` utilizável **sob pedido**
  (`--gate rsi_div --rsi-age 48`); combo `ma_cross,ltf,rsi_div` não
  testado (só pedido, precedente D47). Relatórios:
  `SWEEP-GATES-rsi_div_g1_age48-20261221.md` (+ nota em
  `..._rsi_div-20261218.md`). Pendência: commit (pedido) — stage:
  DECISIONS D48/D49, HEUR-GATES, `heur_gates.py`, `sweep_gates.py`,
  `test_heur_gates.py`, 2 relatórios SWEEP-GATES, dica, este README.
  Sujo alheio intacto: MQL5/**, Dashboard/**, Config/**, magic/**,
  mapnew/, a.txt, ai.txt, _tmp_patch7.py.
- 2026-12-21 (**retomada `aula_exemplo.png` sessão 2 — USUÁRIO MANDOU
  PARAR/SALVAR ("salve tudo em md e pare"); crop + rodapé CONCLUÍDOS, nada
  commitado**): (1) **`crop_topleft.png` interpretado** — pendência (a)
  fechada: são **velas pretas reais** (bodies w=7px, h=10–74px) + anotações
  do usuário (verde cheio entrada 3712,7 → verde oco saída 3722,2; vermelho
  cheio entrada 3715,5); hipótese "não é candle/texto" **cai**; (2) **eixo X
  confirmado pelos 21 ticks do rodapé** (y1974–1980): dx 265px=89,7min /
  134px=45,3min → **p=2,955** e com t0=1218 caem **todos** em ≡15 mod 45
  (22:00·23:30·00:15·01:00…) = grade nativa **regreço/main−1h** →
  confirmação independente da resposta ao usuário; t0 alternativo (1160)
  vetado (daria 21:02, 22:32…); (3) anomalia restante = **divergência de
  feed OANDA×dataset** na janela 20:23–21:54 (image topo 3720,7 vs data
  3706,6 no pico x125–158; pico do dataset 3723,3 às 20:00 fica **fora da
  janela** da imagem, x<0). **Coincidência nova a conferir (item 0 do §4):**
  as anotações batem com −1h — entrada 3712,7 = low 19:30 (3712,6), saída
  3722,2 ≈ high 20:00 (3723,3) — comprar na baixa/vender na alta; se real,
  ainda assim as baterias já testaram −1h → veredito SEM EDGE não muda.
  **Restam:** template matching otimizado (circles3 timeout 120s →
  ROI/oaconvolve; 8/~20 círculos) → parear entradas/saídas → P&L +
  distância até vertical → relatório honesto (1 dia = piloto). Detalhe:
  `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md` §2.5/§4.
- 2026-12-21 (**ordem do usuário A→B→C executada; nada commitado**):
  **A** combo sweep → wiring: `ma_cross,ltf` ref = KEEP (168/1,24/+26,47)
  e combo `ma_cross,ltf,diag_reject@0.95` = **DROP** (162/1,17/+18,34 <
  baseline 19,46; pior que o par sozinho) → **wiring NÃO feito**, default
  segue `("ma_cross","ltf")` (D47 + HEUR-GATES §8); **B** deixar estar
  (skip, resposta do usuário); **C** calibração `ote`: **D45** grade
  banda × perna pré-registrada + código novo (`build_gate_contexts`
  expõe `ote_min_retr/max_retr/min_leg_atr`, CLI `--ote-band/--ote-leg`
  no `sweep_gates`, teste novo, suíte **365 passed**) + run G1
  `[0.50,0.79]` leg 1,0 **conclusivo n=59** → regra D45 parou (G2/G3 não
  rodados) → **D46 = `ote` DROP de vez** (PF 0,98 < 1,14; netR −0,71 <
  +19,46). HEUR-GATES tabela/§3/§próxima-ação atualizados (placar: 4
  DROP · 1 INCONC (`rsi_div`) · 2 KEEP + `diag_reject` isolado D44).
  Pendência: commit (pedido) — stage: DECISIONS D45-D47, HEUR-GATES,
  `heur_gates.py`, `sweep_gates.py`, `test_heur_gates.py`, 3 relatórios
  SWEEP-GATES (`ma_cross_ltf-20261221-combo`,
  `ma_cross_ltf_diag_reject_p95-20261221`, `ote_g1_band050-20261221`),
  dica, este README.
- 2026-12-21 (**validação `aula_exemplo.png` — INTERROMPIDA pelo usuário
  "PARAR SALVAR"; calibração FECHADA, extração de círculos incompleta, nada
  commitado**): analisando as anotações manuais do usuário (entrada =
  círculo fechado, saída = aberto; vermelho = venda, verde = compra) para
  provar boom_vision/clockmagic. **Calibração travada:** y exato (12,16 px/$,
  y181↔3740, badge 3657,895); x = fit 2D `fit2d.py` → **p=2,955 px/min,
  t0=2026-12-15 20:18**, erro mediano $1,37/$1,54 (mínimo nítido; hipótese
  p=2,80 fora do top-10). **Resposta à pergunta do usuário: SIM — as 24
  linhas verticais estão na grade ≡15 mod 45 = regreço = main −1h** (linha
  sólida x701 = Dec16 00:15); nota: baterias já testaram 0 e −1h, veredito
  SEM EDGE não muda. **Pendências:** (1) anomalia borda esquerda (comps
  3716–3721 ↔ dados ≤3712) — crop `crop_topleft.png` salvo, não interpretado;
  (2) template matching dos círculos (`circles3.py`) **timeout 120s** →
  otimizar (ROI/oaconvolve); erosão r=2 só achou 8 de ~20 círculos; (3)
  depois: (t,price)×pivots do dataset → parear entradas/saídas → P&L +
  distância até vertical → relatório honesto (1 dia = piloto). Detalhe:
  `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md`.
- 2026-12-21 (**pedido do usuário: "faça" — commit + retrain + grade alta**):
  commit `7fe51e2` pushado (ciclo diag_reject D42/D43 + fix h1_bias M5 +
  estudos boom + walker M5; suíte 364 passed). **retrain --dry-run** no
  dataset M5 top-down: **gate FAIL — `zone_model_v3` NÃO promovido**
  (acc +0,16pp OK, F1(REJECT) −15,73pp; `zone_model_v2` segue ativo;
  audit `retrain_audit.jsonl` 11:17Z). **Sweeps diag_reject grade alta
  {0.90, 0.95} → KEEP real nos dois domínios** (M5 @0.95: 1040 trades,
  PF 1,07, netR +60,70, maxDD 65,86; M15 @0.95: PF 1,23, netR +33,76) —
  veredito **D44** (limiar recomendado **0.95**) + HEUR-GATES §8 UPDATE +
  3 relatórios `SWEEP-GATES-diag_reject_{p90,p95,m15_p95}-20261221.md`.
  **Sem wiring** (default/vivo/EA só com pedido — D42). Próximo: pedido
  do usuário sobre wiring do `diag_reject @0.95` no default da R1.
MYBULLET- 2026-12-21 (**erro + recuperação + estudo novo, nada commitado**): esta
  sessão **sobrescreveu por engano** o `ANALISE-BOOM-CLOCK-20261221.md`
  da sessão paralela (untracked, Write sem Read) — tabelas originais
  perdidas; **Parte I reconstruída** a partir dos blocos do `dica.txt`
  (números preservados, marcado no cabeçalho do doc) e **Parte II =
  estudo novo íntegro** (baseline aleatória de quarter-hours, B=1000,
  seed 20261221, excursão futura/ATR14 M5/M15 pós-fix DST): nenhum set
  vence o baseline (z −1,0…0; diário z −0,84/−0,21), regreço 00:15 =
  sinal nominal explicado pelo bloco 00:00–00:45, **achado: curva de
  volatilidade intradiária ±60% (quente 00:00–00:45/05:00–05:15/
  11:45–13:30; frio 02:45–04:30/15:30–17:15/19:15–21:00) = candidata
  a gate de sessão (D42)**. Veredito consolidado do doc: **ambas as
  baterias = SEM EDGE, gate boom_clock não implementa** (nada swept,
  nada em DECISIONS). Suíte **359 passed**; script novo
  `VisionMap/python/boom_clock_study.py` + `VisionMap/output/
  boom_clock_slots.md`. Lição gravada no `dica.txt`: sempre Read +
  `git status` antes de Write em arquivo existente. Pendências seguem
  as do bloco abaixo (commit só com pedido).
- 2026-12-21 (**Fase 1 boom_clock — ANÁLISE CONCLUÍDA, SEM EDGE, gate
  não implementa; NADA commitado**): estudo empírico dos horários do
  `magic/magicboom/clockmagic.txt` (29+31+1) e `CLOCK.md` (32) em
  XAUUSD_M5 2025-07-18→2026-12-20 (101k barras): range/ATR ratio
  0,98–1,00 em todas as grades, controlado por sessão 0,99–1,00, split
  H1/H2 estável, cauda sem lift, direção win_rate ≈ baseline (0,50),
  **placebo 200 grids aleatórios: P(placebo≥observado)=1,000**, fuso
  ±60min nada muda — consistente com `boom_clock_marks` REJECTED
  anterior. Entrega: `Docs/status/ANALISE-BOOM-CLOCK-20261221.md`;
  scripts em `%TEMP%\opencode\`. **Pendente:** decisão do usuário —
  (a) programa boom_vision (imagens `magic/magicboom/new/`),
  (b) sweep estrutura × `liq_sweep` (SMC), (c) Fase 3 banca pequena,
  (d) filtro de janelas fracas; commit do doc só com pedido.
  **UPDATE mesmo dia (1b/1c/1d):** correção −1h (Angola) + microestrutura
  fake-then-real + condicional 2×2 mark×zona (bigmap) — **tudo sem edge**
  (4 baterias independentes); doc com §5B/§5C/§5D + leitura do
  `boom_exemplo.png`.
  **UPDATE mesmo dia (itens a+b do usuário):** (b) SMC — par
  `ma_cross,ltf` KEEP no dado novo (n168/+26,47), liq_sweep solo INCONC
  (tend. DROP), combo `…,liq_sweep` INCONC n16 e calibragem 10 configs
  **todas INCONC** → SMC **não entra**; `--calibrate` liberado p/ ANDs
  com liq_sweep (sweep_gates.py, 1 linha). (a) boom_vision — 4 gráficos
  gerados em `magic/magicboom/new/` (autorização do usuário p/ dir. da
  stream B; matplotlib no venv c/ aviso) + estudo acumulação→fake→
  expansão: **candidato vivo** (W12≤2,0ATR n691, inversão 53,7%,
  H1 51,9%/H2 55,3%, move +0,11 ATR/2h; controle morto 50,7%) mas
  borderline → exige backtest custos+walk-forward antes de DECISIONS.
  Docs: `ANALISE-BOOM-VISION-20261221.md` + 4 relatórios SWEEP-GATES
  novos. **Pendente:** commit (pedido); decisão: backtest do padrão /
  mais imagens p/ anotação / Fase 3 banca pequena.
- 2026-12-21 (sessão **retomada «minha vez» HANDOFF-MINMAP-M5 §4.7 —
  CONCLUÍDA, nada commitado**): (1) ajuste 10→7 no
  `test_map_calibration_dispatch_minmap_m5` + span do fit de tempo
  33,5h→21,5h (00:00→21:30 de 18/12) + docstring `ref_levels.py`
  10→7 âncoras; (2) **suíte VisionMap 359 passed** — no caminho, 1
  falha nova em `test_trade_overlay.py` (`last_x=1064` fora de
  800..870): **causa = o refresh §3 do handoff** estendeu o M15 até
  12-20 23:00, além da última vela da imagem (x=840 = 12-15 04:45);
  check substituído por pin estável da âncora px=839 ↔ x=840 (§7 do
  handoff — protege typo que o check de slope não pegava); (3)
  `zone_extractor` → **rate 1,0** (REF 11/11, H=11 V=10 D=15) →
  zonemap regenerado com as 7 âncoras (time_range inalterado);
  (4) `touch_audit` → **resid max 0,42 px, 7 âncoras** (slope
  2,6813 ≈ esperado 2,6817): 34 toques/10 diagonais, REJECT 58,8% ·
  BREAK 29,4% · NONE 11,8%, latência média 8,5 barras, 34/34 no ROI;
  (5) `diag_leg_study` 34 linhas. Outputs regenerados:
  `VisionMap/output/overlays/m5.overlay.png` +
  `VisionMap/output/minmap_m5/` (catalog/overlay/leg_study).
  **Próximo:** decisões de produto **§4.8** do handoff (zonemaps no
  `zone_walker`, parâmetros M5, treino do C, deslocamento DST §3.1) —
  perguntar ao usuário; commit só com pedido (stage §9 do handoff,
  agora c/ `tests/test_trade_overlay.py`). Pendência anterior não
  executada nesta janela: TREINO boom_clock (linha do dica).
- 2026-12-20 (sessão **item 5/6 código + sweeps D24 — CONCLUÍDO e salvo
  em md, para e continuar depois; NADA commitado**): (1) **código:**
  `Zone.angle_deg` propagado (zone_sources); colunas
  `angle_deg/price_rising/ratio` no `touch_audit`; colunas iguais +
  first-touch (`tt_target_bars/tt_stop_bars/outcome_96`, walk 96, spec
  p50) no `diag_leg_study`; gate **`diag_angle`** em `heur_gates`
  (`ANGLE_MIN_DEG=30`, só diagonais com ângulo conhecido, exclude de
  ids, horizontais/desconhecido passam) + CLI `--angle-min`/
  `--diag-exclude` no `sweep_gates`; **+10 testes → suíte VisionMap
  345 passed**. (2) **Sweeps D24** (spread 0.20, 33.346 barras, hmin/p50;
  baseline pura n174/PF1,24/+28,15/DD14,48):
  `diag_angle` isolado **KEEP** (n166/PF1,28/+30,62/DD14,02) ·
  `ma_cross,ltf` KEEP replica D36 (n133/PF1,51/+41,50/DD7,07) ·
  `ma_cross,ltf,diag_angle` **DROP** (n124/PF1,35/+27,30/DD7,76) e pior
  que o par sozinho em tudo (netR −14,20) → **NÃO promover para
  `DEFAULT_HEUR_GATES`**. Relatórios
  `Docs/status/SWEEP-GATES-{diag_angle,ma_cross_ltf_diag_angle}-20261220.md`
  + `SWEEP-GATES-ma_cross_ltf-20261220-hmin.md`. (3) Docs: ANALISE §5
  (status) + **§8** (detalhe + stage), handoff TESTES-AFINACOES **§10**.
  **Pendente:** sweep `--diag-exclude D2` (parou a pedido), decisão D41+
  (wiring do candidato isolado), commit (só com pedido). — **FEITO
  depois (mesma data):** sweep exclude D2 **KEEP** (n162/PF1,31/+32,72,
  melhor variante), **D41** escrito (KEEP isolado, NÃO entra no default),
  commit do item 5/6 pedido e feito (stage §8.3 com os 4 relatórios +
  D41; ver bloco GIT no `dica.txt`).
- 2026-12-20 (sessão **retomada Fase 2 — item 3 calibração `new estudo.png`
  CONCLUÍDO, passos 1–8; commit a pedido (passo 9)**): (1) re-OCR/medições
  fechadas — 5 refs **4228.589** (não 4278) / 4167.409 / 3962.441 /
  3909.175 / 3827.640, rodapé 8 âncoras x (146,5…1173,5) com as 3
  ilegíveis resolvidas por fit **1,65298 px/barras H1 (resid máx 1,353
  px)** → b6=10 Nov 18h, b7=12 Nov 18h, b8=13 Nov 22h; (2) `ref_levels.py`
  completo (`REF_LEVELS_NEW_ESTUDO`, `TIME_ANCHORS_NEW_ESTUDO`, ROI
  `(0,46,1171,518)`, `_MAP_DISPATCH`, docstring) + testes novos
  **test_zone_extractor 32 passed**; (3) `zone_extractor` → **rate 1,0
  passed** (H=5 V=8 D=11 Z=0) → `zones/zonemap_new_estudo.json`;
  `test_fit.py` 5/5 (price_err máx 0,67 $); (4) `touch_audit` H1
  `--since 2026-10-01 --warmup 213` → **74 toques / 8 diagonais**, 74/74
  no ROI, REJECT 50,0% / BREAK 40,5% / NONE 9,5%, SELL 48,6% / BUY
  41,9%, latência média 5,5 barras; `diag_leg_study` 88 linhas / 80
  válidas (sell REJECT **+2,91** n20, sell BREAK **+1,85** n21, buy
  REJECT −0,63 n24, buy BREAK +0,27 n15 — período em queda) em
  `VisionMap/output/fase2_h1_newestudo/`; (5) docs: **ANALISE §7.7**
  (§7.6 tomado pelo D40 na sessão paralela — tabelas itens 1–3) +
  handoff Fase 2 §3.3 virou checklist ✓ + README/dica. Stage do commit:
  `ref_levels.py`, `test_zone_extractor.py`, `zones/zonemap_new_estudo.json`,
  ANALISE, handoff Fase 2, README, dica — NÃO magic/** nem sujo alheio.
- 2026-12-20 (sessão **retomada «minha vez» — commit D39 + estudos item
  5/6, CONCLUÍDOS, nada commitado dos estudos**): (1) **commit `c1274b9`**
  [VISIONMAP] da opção (b)/D39 (stage handoff §9.5, suíte 326 verde
  antes, push OK). (2) Item 3 detectado **em voo na sessão paralela**
  (scale-out/D40 — concluído por ela, `HANDOFF-SCALEOUT-D38`); não toquei.
  (3) **Item 5/6 = estudos só-análise concluídos** em 620 episódios →
  `Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md` (doc novo, meu):
  along-slope rejeitado como direção (quebra 33,9% vs salva 16,9%);
  inclinação = **confiança/filtro** (win do label monotônico por
  |angle| 59,7→86,7%; D2 = diagonal ruim; melhor célula rising/abaixo
  73,1%); perna até TP = first-touch **12–16 barras** (corte 40 escondia
  89); reversão vs continuidade **por diagonal/ângulo** (pooled 0,95x
  esconde 80/20↔33/67). Resposta «ele aprendeu?»: modelo aprende
  zona→label, **não** direção. Handoff §4/§9.6 marcados. **Pendente:**
  commit (só com pedido) + próximos de código (colunas angle/first-touch,
  gate |angle|≥30°/D2 via `TREINO:`+sweep quando `backtest_compare`
  liberar).
- 2026-12-20 (sessão **Fase 2 calibração M5/H1 — INTERROMPIDA pelo usuário
  «salve tudo em md e pare»; itens 1–2 CONCLUÍDOS, item 3 em andamento,
  NADA commitado desta sessão**): (1) estudos `touch_audit`+`diag_leg_study`
  em `XAUUSD_M5` (22 toques/13 diag, fit 0.13px, válidas 20/22: sell
  low0-1 **+2.69** / buy **−1.88**) e `XAUUSD_H1` (21/8, fit **3.91158
  px/bar**, válidas 17/21: sell **+6.77** / buy **−3.41**; `--since
  2026-10-20` falha o guard → usar 2026-10-01) + escala bigmap M5/H1
  (583/5 e 177/5 toques; M5 buy +0.97 n249 / sell +1.44 n203, sell total
  +1.51 vs buy +0.90; H1 ~0; BREAK > REJECT nos dois); (2) backtests R1
  `--no-model spread 0.20 exit hmin/p50`: **M5 n206/WR34%/PF1.43/
  +60.52R/DD15.80R** (baseline M15 133/39.8%/1.51/+41.50/7.07), **H1
  n32/PF1.13/+2.65R** (amostra pequena, não conclusivo); ressalvas:
  ltf degenerado no M5, n_label 60 barras = 5h M5/60h H1, time-stop 96
  = 8h/96h, warmup 850 = 7d/35d; relatórios
  `VisionMap/output/escala/bt_tf_{m5,h1}.md` (gitignored); (3)
  **calibração `magic/diagonais/new estudo.png` (4h) MEDIDA, código NÃO
  escrito** — `detect_chart_roi` (0,0,1171,520); 5 h-lines: y50-53 =
  **4228.589** (OCR "4278" ambíguo — fit linear prova 4228), y118 dashed
  = 4167.409, y335.5 = 3962.441, y393 = 3909.175, y479.5 = **3827.640
  (OCR ✓)**; grid cinza do TV NÃO é linha (excluir); badge 3865.700 =
  preço atual (não entra); tol do fit ≈38px (folgada → validar resíduo
  manual, máx 1.3px); rodapé de tempo: 5 âncoras visuais (07→06 Nov)
  com OCR pendente; y0 da ROI precisa descer p/ 46. Handoff completo:
  `Docs/status/HANDOFF-FASE2-CALIBRACAO-M5H1-20261220.md` (**§3.3 =
  próximos passos exatos**). Sujo alheio intacto: MQL5/**, Dashboard/**,
  magic/** (leitura OK), mapnew/, model.py (D39 paralela).
- 2026-12-20 (sessão **fluxo hmin/scale-out passo 1-3 — retomada;
  docs D40/§7.6 CONCLUÍDOS, COMMIT `817b52e` [VISIONMAP] pushado;
  N0–N3 da banca CONFIRMADOS**): fluxo escolhido pelo
  usuário «1 e 2 depois 3». **Docs (retomada):** **DECISIONS D40**
  (scale-out 50/50 = FERRAMENTA, default segue hmin/p50 do D38, tabelas
  2 mapas, trade-off WR/DD vs netR, vivo só TP1 até wiring) + **ANALISE
  §7.6** (gap/OOS/tabelas); blocos reescritos em UTF-8 (Add-Content do
  PS5.1 gravou em ANSI — `fix_d40_encoding.py` em Temp, diff = só
  acréscimos); suíte VisionMap **333 passed** re-rodada após docs.
  **Commit `817b52e`** = os 8 arquivos da sessão (código scale + docs),
  stage exato, alheio intacto. **OOS bigmap explicado ao usuário:**
  «linha» = modo de saída (TP na próxima linha estrutural), não
  diagonais — mesmas 461 entradas nos 3 modos; OOS ruim para todos
  (estrategia ~breakeven fora da amostra). **N0–N3 (ANALISE-BANCA §5):
  confirmados como propostos + conta = alavancagem 1:500 + contrato
  100 oz** →   **OPERATIONAL_CHECKLIST §9** nova (régua, conta, alertas: §5/§8 da
  checklist desatualizados vs `RobotConfig:201`=10.0). `PEDIDO:` à B no dica
  (carimbar status na ANALISE-BANCA, arquivo dela).
  **Item 1 (teto N0 = 5% — usuário ajustou 3%→5%) CONCLUÍDO:** input
  `InpRiskPerLegHardBlock` (default true) + `InpMaxRiskPerLegPct=5.0` em
  `RobotConfig` + `RiskEngine` (membro/default/setter + 2 pontos do box)
  + `Quan5` (2 call sites); compile **0 errors, 0
  warnings** (log novo `build-ea.ps1`); **stage seletivo** por marcador —
  commits `69ff8ad`+`371a86d` [MQL5] = só meus hunks, WIP parado alheio
  (`CashRiskForMove`/`NormalizeStops`/`InpAIScoreMin`, `TradeEngine`)
  preservado no worktree sem commitar. **Validado no Strategy Tester
  (2026-12-20):** Run A (flag true, cap 0.01%) = 59 blocos
  `per-leg risk > per-leg cap (hard block)` + 0 ordens; Run B (flag
  false) = 47 WARN fallback + 47 ordens — mecanismo provado. **ACHADO:**
  em XAUUSDc min-lot risk = SL×$0.01 (contract≈1oz) → teto 5% inerte
  (precisaria SL>$500); conta da ANALISE-BANCA assume contract 100oz —
  decisão do usuário pendente (PEDIDO à B no dica).
  **(1) Diagnóstico do gap** (`%TEMP%\opencode\gap_diag.py` →
  `VisionMap/output/escala/gap_diag.txt`): nos 133 trades do ref, 31
  com spec, gap p50 **+1,69 ATR** (alvo p50 ~1,9× mais longo que a
  próxima linha), guarda MIN_RR passa 31/31, **só 1/31** dist mais
  perto = o flip +4,21R do D38 (bar 32758); **achado: os 133 trades
  estão todos em 2026-11-25→12-15 = janela do zonemap_ref (21 dias)**.
  **(2) OOS bigmap** (`--zonemap zonemap_bigmap`, 17 meses): linha
  −24,21/PF0,94 vs **hmin +0,97/PF1,00** (461/468 trades, 129 TPs
  diferentes, 13 sl→tp vs 9 capados time→tp, +25R); mecanismo
  depende do mapa. **(3) Scale-out 50/50 implementado** (`EXIT_MODES`
  += scale, `Signal.tp2`, `_Open`/legs no `simulate` com 1 Trade
  combinado + custo 1×, render/CLI/docstrings): **7 testes novos,
  suíte VisionMap 333 passed**; backtests scale: ref n133 WR39,9%
  PF1,48 **+39,40** DD7,07 · bigmap n461 WR15,2% PF0,98 −8,90
  DD61,46 (mais vencedores e melhor DD; netR entre linha e hmin).
  Veredito do usuário = **promover hmin/p50** (=D38 já commitado
  `3245662` — conferido, nada a reverter). Código + docs desta sessão
  **commitados em `817b52e`** (stage exato, alheio intacto); N0–N3
   confirmados (§9 da checklist). **Próximo exato:** change MQL5 teto N0
   = **5%** (usuário ajustou 3%→5%) — **CONCLUÍDA + VALIDADA**
   (`69ff8ad`+`371a86d` [MQL5], compile 0/0; Strategy Tester headless:
   Run A flag true = 59 blocos hard-block/0 ordens, Run B flag false =
   47 WARN fallback/47 ordens). **ACHADO: teto 5% inerte em XAUUSDc**
   (min-lot risk = SL×$0.01, contract≈1oz — precisaria SL>$500);
   usuário decide a forma do teto. Commit destes docs de N0–N3
   (checklist/dica/README);
   `PEDIDO:` à B no dica para carimbar
   status na ANALISE-BANCA (arquivo dela). Sessão paralela ativa.
- 2026-12-20 (sessão **retomada «minha vez» — item 4 opção (b) do gate,
  CONCLUÍDA, nada commitado**): **D39** implementado —
  `model.evaluate_booster_on_folds` (eval-only nos MESMOS folds do
  dataset novo, sem retreino, baseline `tr_fit` igual ao candidato) +
  `retrain.evaluate_active_on_dataset` (falha → None/aviso) +
  `promotion_check(..., current_new=)` com `comparison:
  "same_dataset"|"legacy"` no check e no audit record (retrain +
  run_weekly, retro-compatível). Testes **+7** (positivo/negativo/
  fallback em `test_retrain`; folds/ordem/guardas em `test_model`);
  suítes **VisionMap 326 + PythonAI 212 passed**. **Smoke real:** v2
  reavaliado no fase5 = acc **0,7305** / F1 0,7188 / margin **22,69pp**
  vs candidato v3 0,7149/0,7182/21,13 → com opção (b) o v3 **ainda não
  promove** e o «melhor em margin» da ANALISE era também cross-dataset.
  Docs: **DECISIONS D39** (D38 já commitado `3245662`/`a4f6dce`),
  ANALISE-REGRESSAO §Status, handoff
  `HANDOFF-TESTES-AFINACOES-METRICA-GATE` **§9** (stage exato §9.5).
  **Commit da opção (b) pedido e feito na retomada 2026-12-20**
  (stage §9.5, suíte 326 verde antes). Depois: item 3 (melhorar
  saídas híbrido) + item 5/6 (§4 do handoff, via `TREINO:`).
- 2026-12-20 (sessão **retomada D38 — «minha vez», CONCLUÍDA,
  commitada e pushada**): veredito **D38 = PROMOVER hmin/p50** escrito no
  `DECISIONS.md` (decisão do usuário; fragilidade = 1 trade dos 133
  registrada, reversão = `--exit linha`). **Wiring:** `DEFAULT_EXIT_MODE`
  `"hmin"`/`DEFAULT_EXIT_VARIANT` `"p50"` em `backtest_compare` → CLI
  `--exit`, `gen_mode_heuristic`, `heuristic_signal_at`, `r1_signal`
  (paridade mantida; baselines de teste explícitos `exit_mode="linha"`) +
  2 testes novos (default promovido nos 2 lados + assinatura do serviço
  vivo). **ANALISE-DIAGONAIS §7.5** com a tabela/critério D24/fragilidade
  + handoff `HANDOFF-HIBRIDOS-D38` atualizado. Suítes **VisionMap 319 +
  PythonAI 212 passed**. **Commit `3245662`** [VISIONMAP] D38 (corpo
  documentado §4.3) + merge `a4f6dce` pushados — nota: sync paralelo da
  Fortuna pushou o `150851d` (mesmo conteúdo) durante o meu amend;
  history com commit duplicado + merge, **árvores idênticas** (diff
  vazio), não reescrever (force-push proibido). Depois: Fase 2
  (calibração `magic/diagonais` p/ M5/H1). Não tocar: Passo 2/MQL5/
  Dashboard/magic alheios.
- 2026-12-20 (sessão **Fase 0+1 do plano D37** — **INTERROMPIDA pelo
  usuário «salve tudo em md e pare»**; Fase 0 commitada, Fase 1 fechada
  em código/testes/backtests, **D38 não escrito**): (1) Fase 0 = 3
  commits pushados (`9f2a7e4` bar_index, `2342af5` D37, `698bba2` docs).
  (2) Híbridos D38 em `backtest_compare`/`signal_r1`/`live_features`:
  `EXIT_MODES` + `exit_mode` `{linha,dist,hmin,hdist}` — hmin = SL de
  linha + TP min(linha,dist), hdist = SL de linha + TP dist, guarda
  MIN_RR, população = linha por construção, fail-fast; CLI `--exit` 4
  escolhas. (3) Testes: geometria/guarda/fallback/população + paridade
  híbrida 2 modos × p50/p75 × puro/gated (8) + pass-through vivo —
  suítes **VisionMap 317 passed + PythonAI 212 passed**. (4) 4
  backtests (harness D37): **hmin/p50 PASSA o critério D24** (n133 ·
  PF 1,51 · +41,50 · maxDD 7,07 vs linha 133/1,45/+37,29/8,95), hmin/p75
  = no-op idêntico à linha, hdist p50/p75 falham (n 119/98, DD 10,69);
  **⚠ ganho do hmin/p50 = 1 trade dos 133** (flip −1R→+3,21R) — frágil,
  in-sample. **Próximo exato:** re­ler FIM do DECISIONS e escrever D38
  (veredito: promover hmin/p50 vs não promover por frágil — decidir na
  retomada com o usuário) + ANALISE §7.5 + dica/README + commit. Detalhe:
  `Docs/status/HANDOFF-HIBRIDOS-D38-20261220.md`. Nada da Fase 1
  commitado. Não tocar: Passo 2 (Fortuna) em `ref_levels`/`zone_extractor`
  + `HANDOFF-LINHA-D13`/`HANDOFF-PASSO2` alheios.
- 2026-12-20 (sessão **D13 bigmap** — retomada do handoff no passo 5,
  **CONCLUÍDA, nada commitado**): diagonal manual **D13**
  `(20,277)→(925,502)` ratio 0.5 (pedido do usuário: H10/D8 → rótulo
  "2") no `zonemap_bigmap.json` + `label_offset` no `render_overlay`
  (`zone_extractor.py`) + teste novo `test_render_overlay_label_offset`
  (janela do controle 36→38 pela sessão Passo 2 — caixas PASSADO/FUTURO
  terminam na y37). Nodes 147→**163**; overlay regenerado
  `H=16 D=14 N=163`; verificação numérica: vermelho contínuo
  **0,9735** (> 0,95; resto = rótulo/magneta/chart center por design),
  D13 em (200,337) + D8 intacto, `ZoneMap.model_validate` OK; suíte
  **305 passed**. Detalhe: `HANDOFF-LINHA-D13-BIGMAP-20261220.md` §4.
  **Commitado e pushado: `b9e9b47`; overlay confirmado pelo usuário**
  («ok agora sim») — lição: **nunca declarar overlay/feature pronto sem
  verificar que TODOS os elementos pedidos estão desenhados** (erro
  anterior: «quase perfeito» com a diagonal do usuário faltando — não
  repetir). D13 não detectada na imagem → `manual: true`;
  re-extração futura apaga (religar registro manual).
- 2026-12-20 (sessão **item 2 diagonais** — CONCLUÍDO, **D37**,
  nada commitado): saída condicionada da R1 implementada e testada —
  `VisionMap/python/diag_exit.py` (tabela 620 episódios, direção × banda
  conf, **sem label** = lookahead, variantes `p50`/`tgt75`/`p75`,
  `--check` regenera dos CSVs), `backtest_compare --exit {linha,dist}` +
  `--exit-variant` (só R1; horizontais = fallback linha),
  `signal_r1.exit_variant` + pass-through vivo (paridade 3 variantes ×
  puro/gated). **Backtest A/B (spread 0,20, gates D36, 33.346 barras):
  LINHA vence** — n133/PF 1,45/+37,29 vs dist p50 116/1,45/+32,12,
  tgt75 84/1,25/+14,05, p75 76/1,25/+12,64 (alvo longo trava a posição:
  hold 5,8→12,9 barras e `max_open=1` corta entradas; TP estático em
  ATR ignora a próxima linha). **D37 = NÃO PROMOVER**, linha continua
  default; código mantido como ferramenta. Testes novos 16;
  suíte VisionMap **301 passed**. Detalhe:
  `ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` §7.2–§7.4 +
  `DECISIONS.md` D37. **Próximo:** usuário decide (hibrido
  min(linha,dist)? calibrar `magic/diagonais` p/ M5/H1? métrica
  promotion_check da Fase 5?) — próximo nº D38+.
- 2026-12-19 (sessão **Fase 5** do PLANO-VISIONMAP-TUDO — «minha vez»,
  **CONCLUÍDA, nada commitado**): (1) **Fase D/bigmap quality:** REF
  16/16 passed; H=16 support 925/925 (100% da ROI) e `line_quality` 1.0;
  D=13 support 500–1009 px, conf 1.0, Gann exato (0.5/1/2,
  ±26.57°/45°/63.43°); V=8 support 474–509/512; **alinhamento re-checado
  sobre a imagem original = 100% das linhas assentadas**; `time_range`
  2022-09→2029-04 (~79 meses ≥ 6). STATUS marcado no
  `VisionMap/PLAN-LACO-APRENDIZADO.md`. **Pendente do usuário: conferir
  visualmente** `VisionMap/output/overlays/bigmap_at__2030.overlay.png`.
  (2) **Regressão v3 (−2,14pp) investigada:** NÃO é regressão do modelo
  — controle (mesmo recipe no dataset antigo, audit 17/12) = −0,10pp;
  o `promotion_check` compara acc bruto **cross-dataset** (baseline 56,1%
  → 50,4% no fase5 mais balanceado); **margin sobre baseline melhorou
  17,57 → 21,13pp**, pior fold 15,10 → 16,63pp, F1_REJECT +3,77pp;
  folds do candidato (7): 0.7372/0.6890/0.7021/0.7134/0.7323/0.7257/
  0.7048. Análise: `Docs/status/ANALISE-REGRESSAO-V3-20261219.md` —
  **decisão do usuário pendente:** corrigir métrica do gate (margin /
  reavaliar ativo no dataset novo / manter). Nota:
  `weekly_retrain_audit_c2bal.jsonl` é duplicata **sem** balanceamento
  (nºs balanced reais em `retrain_audit.jsonl` 10:08 = 0.7153).
  (3) **HANDOFF-VALIDACAO-R1-20261218.md §6/§7 atualizados** (stale →
  real: 5 testes do cache em `test_live_features.py` via `62df3b0` +
  `916884e`; 3 commits do plano `db70b27`/`e8d61a2`/`62df3b0` existem).
  Suítes **285 + 203 = 488 passed**. Runs A/B GUI + auditoria 4.3 =
  usuário. **Fase 5 do plano FECHADA** (exceto conferência visual).
- 2026-12-19 (sessão escala diagonais — **item 1 do ANALISE-DIAGONAIS
  CONCLUÍDO, salvar/continuar**): `sync.ps1` pull/push OK; escala de
  episódios n=38 → **620** (`touch_audit`+`diag_leg_study`: bigmap no M15
  inteiro 2025-07→2026-12 = 355 toques/5 diagonais, big_view desde
  2026-09-15 = 261/11). **Bug corrigido** em `diag_leg_study._leg_metrics`
  (extremos ignoravam o lado — sell MFE/MAE com sinal/estilo errado) +
  teste novo `test_diag_leg_study.py`; suíte **285 passed**. Distribuição
  (p50 ATR, h=40): sell low0-1 n=222 MFE 4,04/MAE 1,27/ret +1,58 (RR~3,2);
  buy low0-1 n=261 MFE 3,21/MAE 2,20/ret +0,41; mid2 estável; high3-4 n=7
  descartável; buy REJECT ret −0,02 (não compra). Detalhe:
  `Docs/status/ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` §7.
  **Próximo exato (item 2):** campo alvo/stop no `signal_r1`
  (mfe/mae_p50 condicionado) + `backtest_compare` + decisão **D37+**
  (D36 tomado pela sessão gates — reler o FIM do DECISIONS);
  **bloqueado** enquanto `signal_r1.py`/`DECISIONS.md`/`heur_gates.py`
  estiverem sujos da outra sessão. Nada commitado.
- 2026-12-19 (sessão «fazer tudo» pt2 — **Fase 4 COMPLETA, SALVA, continuar
  em outro chat**): sweep conjunto `sweep_gates --gate ma_cross,ltf --spread
  0.20` → **KEEP** (n=133 ≥ 50, PF 1.45 vs 1.17, netR +37.29 vs +19.58,
  maxDD 8.95 ≤ 1.2×19.51, WR 39.1% vs 34.1%) — relatório
  `Docs/status/SWEEP-GATES-ma_cross_ltf-20261219.md` + `HEUR-GATES`
  §próxima ação atualizados. **D36** no `DECISIONS.md` (**AVISO: D36 tomado
  — sessão overlay/promoção de diagonais usa D37+**) + **wiring**:
  `DEFAULT_HEUR_GATES = ("ma_cross","ltf")` em `heur_gates.py` (default do
  `--heur-gate` no `backtest_compare`), gates portados p/
  `signal_r1.heuristic_signal_at` (`gates`/`gate_ctxs`, AND idêntico ao
  backtest) + `LiveFeatureService.r1_signal` com **contextos incrementais**
  (`_r1_gate_contexts`: ctxs 1× por barra nova via cache_key; m5 1×/janela
  via `provider.m5()` Mt5+CSV; sem M5 → gate fechado, D29). Paridade
  parametrizada (puro + gated, mesmos ctxs nos dois lados) + 6 testes
  novos. Suítes **VisionMap 282 + PythonAI 203 = 485 passed**.
  **Próximo exato (Fase 5 do PLANO-VISIONMAP-TUDO):** 1) qualidade do
  bigmap — conferência visual do overlay com o usuário + `line_quality`/
  `support_px`, marcar STATUS no `VisionMap/PLAN-LACO-APRENDIZADO.md`;
  2) regressão v3 — investigar acc −2,14pp vs F1 +3,77pp (ruído de fold ×
  regressão real); 3) handoff `HANDOFF-VALIDACAO-R1-20261218.md` §6/§7
  stale (os 4 testes e os 3 commits já existem). Runs A/B GUI + auditoria
  4.3 = usuário. Detalhe do retomar: bloco final do `dica.txt`.
- 2026-12-19 (sessão overlay diagonais — **SALVA, continuar em outro chat**):
  x do overlay corrigido por `bar_index` (`fit_x_by_bar`/`touch_point` em
  `touch_audit.py`, fit **0,73 px** vs **60,8 px** do relógio), PNG novo
  **confirmado pelo usuário («ficou perfeito»)**, 6 testes, suíte VisionMap
  **276 passed**, **nada commitado**. Nova direção do usuário gravada em
  `Docs/status/ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` — toques em
  **qualquer** gráfico (print/TradingView) + aprender "até onde vai" para
  entrar. **Próximo exato:** escala de episódios (`touch_audit` +
  `diag_leg_study` na janela inteira, n=38 → ≥~500) → distribuição
  MFE/MAE → alvo/stop no sinal R1 (**D36+**); commit só com pedido.
  Detalhe: handoff `HANDOFF-VISIONMAP-DIAGONAIS-20261219.md` §2–§4.
- 2026-12-19 (sessão «fazer tudo» — **SALVA, continuar em outro chat**):
  plano `Docs/status/PLANO-VISIONMAP-TUDO-20261219.md`. **Fases 0–3
  concluídas + Fase 4 parcial**, tudo commitado:
  `fce0336` payoff Fase 5 · `b6b4ef1` audits retrain · `ed974be` fix
  lookahead B (decisão do usuário) · `5bef344` D33/D34+handoff ·
  `21d9aa8` proveniência/guard · `55e7bfc` docs · `d3a87b3` WinError5
  `replace_with_retry` · `ab9aa6d`+`02b6001` **D35** gate de score =
  zona do sinal R1 (fallback `global_approve`; cuidado: `Set-Content`
  PS5.1 corrompeu encoding do DECISIONS — usar só Edit tool) ·
  `e306994` **sweep_gates aceita `--gate a,b`** (AND conjunto).
  **Próximo exato:** rodar `sweep_gates --gate ma_cross,ltf --spread
  0.20` → relatório → `HEUR-GATES`; se KEEP → **D36** (reler FIM do
  DECISIONS) + wiring default + portar gates p/ `signal_r1` (paridade);
  depois Fase 5 (D qualidade bigmap com o usuário, acc −2,14pp do v3,
  handoff VALIDACAO §6/7 stale). Suíte: meus arquivos verdes; **falha
  alheia** `test_touch_audit.py::test_fit_x_by_bar` (WIP da sessão de
  overlay — não mexer). Detalhe do retomar: bloco final do `dica.txt`.
- 2026-12-19 (sessão «fazer tudo» / PLANO-VISIONMAP-TUDO): **Fase 0+1
  concluídas** — plano em `Docs/status/PLANO-VISIONMAP-TUDO-20261219.md`.
  Suíte baseline verde (263+203=466). **6 commits** (pedido do usuário,
  todos na ordem): `fce0336` payoff Fase 5 (bigmap/auto/walker) ·
  `b6b4ef1` audits retrain (v3 não promovido) · `ed974be` **fix lookahead
  opção B** (resolve open<bar_time + contrato data-contracts; decisão do
  usuário manter B — handoff Paridade §4 atualizado) · `5bef344` D33/D34
  (diagonal ativável + diag_confluence/leg_study + handoff paridade) ·
  `21d9aa8` proveniência source→CSV tester separado + guard por predição
  crua + ensure_columns header-only · docs (este README + plano + dica).
  Próximas fases do plano: **2** WinError5 retry no os.replace ·
  **3** D35 gate de score = zona do sinal R1 (decisão do usuário) ·
  **4** sweep conjunto `ma_cross ∧ ltf` (estender sweep_gates p/ lista) ·
  **5** Fase D + regressão v3 + handoffs stale. Runs A/B GUI e auditoria
  4.3 ficam com o usuário.
- 2026-12-19 (laco aprendizado / Fase A, sessão salva 00:45): **A0–A7
  completas** — `bar_time` em `DECISION_FIELDS` + `ensure_columns`
  (migra atomico), `_score_row` loga `bar_time`, novo
  `VisionMap/python/resolve_outcomes.py` (resolver + CLI), loop no
  lifespan da API (`app.py`), guard honesto + `GET /ai/guard` + drift
  atua 1x/episodio (`ai.py`); CSV migrado p/ 19 cols (15.696
  inelegiveis, 0 resolvidas = esperado); suítes **VisionMap 248 +
  PythonAI 201**. **Commitada `83e1dc3`** (pedido 2026-12-19) + Fase B
  validada ao vivo (21/21 resolvidas, guard `blocked=false`) — ver
  seção «Fase A commitada + Fase B validada» no fim deste arquivo.
  Handoff: `Docs/status/HANDOFF-LACO-APRENDIZADO-20261219.md` (§2.1 =
  Fase B, §4 = próximos passos) + STATUS no
  `VisionMap/PLAN-LACO-APRENDIZADO.md`.
- 2026-12-19 (sessão paralela — Paridade R1, parada p/ outro chat): análise
  completa, **zero código alterado, nada commitado**. Cadência Python×MT5
  **OK** (591↔593 sinais; "60×" era trades×sinais; janela real do baseline
  é 25nov–15dez, não 17 meses). Score: paridade **numérica exata**
  (live 0.648 = offline 0.6479517) mas o gate do EA usa `decisions[0]`
  (**zona errada** — pass 1,2% ≈ os 99% de REJECT; zona da R1 passa 100%,
  mediana 0.93 → gate sobre a R1 é no-op com o modelo v2). **Bug novo:**
  lookahead no tester (barra em formação pontuada com OHLC completo —
  prova 0.648 vs 0.456; vivo não é afetado; 3 opções de fix analisadas).
  Runs A (`InpAIScoreMin=0.0`) e B (BOOM) **não rodaram**. Detalhe:
  `Docs/status/HANDOFF-PARIDADE-R1-20261219.md`.
- 2026-12-18: gate 6 `ma_cross` = **KEEP** (n=131, PF 1.29, netR +25.45);
  D28 + `HEUR-GATES` §6 + `SWEEP-GATES-ma_cross-20261218.md`; suíte
  181 passed; push `b0bf124` em `origin/feature/boom-strategy` (TMTvision).
- 2026-12-18: criação de `AGENTS.md` (regras da equipe) e `Colaboradores/`.
- 2026-12-18 (gate 7 `ltf`): **ciclo completo e veredito KEEP** — D29
  antes do código; port `LtfCtx` em `heur_gates.py` (mapeamento só por
  fechamento, ramos EMA9 M5 ∨ reação vendorada, `m5=` em
  `build_gate_contexts` + `--m5` no sweep/backtest_compare); 11 testes
  + spike M5-futuro dedicado (suíte **214 passed**);
  `sweep_gates --gate ltf --spread 0.20` → **KEEP** (n=173 ≥ 50, PF
  1.09 ≥ 1.08, netR +10.46 ≥ +9.44, maxDD 20.47 ≤ 1.2×);
  D29 veredito + `HEUR-GATES` §7/checklist/próxima ação + handoff §9
  item 7 + `SWEEP-GATES-ltf-20261218.md`.
- 2026-12-18: **os 7 gates do plano estão avaliados** — placar: DROP
  liq_sweep/sr_strength/ob_fvg · INCONC. ote/rsi_div · **KEEP
  ma_cross + ltf**. Baseline do run do ltf = 177/1.08/+9.44 (fix
  `dfbde33` reativou diagonais — nota em `HEUR-GATES` §baseline).
- 2026-12-18 (treino VisionMap / PLANO-TREINO-DIAGONAIS-AULA): Fase 4
  fechada e commitada (`6ef178f` — `touch_audit.py` + 7 testes + 4.2
  ADIADA n=55); **Fase 5 (merge+retrain) bloqueada e commitada**
  (`9810f21`): dataset principal 20261217 sem as 3 features Fase 2a →
  regenerado só-zonemap `zone_dataset_20261218.csv` (12.152 linhas) +
  merge `zone_dataset_merged_20261218.csv` (16.505), mas `zonemap_ref`
  cobre só 25nov–20dez → 2 meses vs >6 do walk-forward congelado.
  Direção do usuário: **Fase C multi-zonemap + auto-zonemap dos
  extremos** ("os dois"; nada de `grid_auto`; gerador tem que sair
  **igual aos mapas humanos** — mesmo contrato `visionmap.zonemap.v1`).
- 2026-12-18 (Fase C parte 1, commit desta sessão): `MultiZoneSource`
  costura N mapas (ids prefixados `<stem>:`, `Zone.step` por zona,
  `touch_counts_at` com `range_lo` por mapa, nós em união),
  `build_sources`, `feature_builder._touch_mask` + `map_context` com
   precedência, `zone_walker --zonemap nargs='+'` + manifest `zonemaps[]`;
   `test_multi_zonemap.py` (8 testes) — suíte **222 passed**.
- 2026-12-18 (sessão paralela — Validação R1, parada p/ outro chat): ponte de
  score **por arquivo** implementada e PROVADA no tester (`[AI] … score=0.171`
  em 175 requests; fix do bug `$schema` que daria 422 até no vivo); cache de
  frames em `live_features.py` (suíte 225+201 verdes). **Nada commitado** —
  estado completo + próximos passos + rascunho de testes no
  `Docs/status/HANDOFF-VALIDACAO-R1-20261218.md` (§5–§7).

## Fazendo agora
- **SESSÃO 2026-12-21 `aula_exemplo` sessão 5 SALVA (usuário: "salve e
  pare, vamos continuar depois"), nada commitado:** §2.6g no handoff =
  labels do rodapé pulam +60 min (C confirmada no eixo; "eixo 1218"
  circular), labels = dataset −45 (checar origem/fuso do CSV), oddidades
  (6× date idêntico, `jump_lab.png` não lido). **Próximo (retomar):**
  (a) reler date labels (`cl_a/b/c`) + ler `jump_lab.png`, (b) offset −45 ×
  origem do dataset, (c) §4 item 2: filtrar 65 falsos x701 → ler
  `circles6_montage.png`, (d) item 3 (t,p)×pivots com t0 dividido (1157
  esq / 1218 dir), (e) parear F→H → P&L + distância → relatório honesto
  (1 dia = piloto; SEM EDGE inalterado).
- **SESSÃO 2026-12-21 `aula_exemplo` sessão 4b ENCERRADA pelo usuário
  ("grave tudo em um md"), nada commitado:** template matching resolvido
  (`circles6.py`: 47 candidatos + 65 falsos x701 pendentes; montagem
  `circles6_montage.png` não interpretada; amarelos = 6; hollows novos
  131,386 e 1189,738). Handoff §3.1/§4/§5 gravados. **Próximo (retomar em
  novo chat):** §4 do handoff — (a) filtrar falsos x701 → (b) ler montagem
  → (c) (t,p)×pivots `dataset/XAUUSD_M5.csv` → (d) parear F→H → P&L +
  distância até vertical → relatório honesto (1 dia = piloto).
- **SESSÃO 2026-12-21 `aula_exemplo` sessão 4 CONCLUÍDA (4 diagnósticos
  §2.6(d) → §2.6f do handoff), nada commitado:** eixo 1218 formal nos dois
  lados · cross-corr confirma −61 (penalizado −59) · dataset duplicado
  refutado · `ovl_left` = verde abraça as velas; contradição **ABERTA**
  (A enfraquece · B melhor p/ dados × eixo · C não fecha sozinha); veredito
  SEM EDGE inalterado. **Próximo:** pergunta do §2.6f (por que labels não
  pulam o gap / por que dir não está −65) → (1) `circles3.py` otimizado
  (ROI/oaconvolve, timeout 120s) → ~20 círculos → (2) parear entradas/
  saídas → P&L + distância até vertical → relatório honesto (1 dia =
  piloto).
- **SESSÃO 2026-12-21 `rsi_div` CONCLUÍDA (pedido "rsi_div aguardando
  sua decisão"): KEEP @age=48 (D48 grade → D49 veredito), G1 n=142
  conclusivo, suíte 368 verde, nada commitado.** Próximo: pedido de
  commit (stage na "Última atividade"); depois aula_exemplo (em curso,
  §2.5/§4 do `HANDOFF-BOOM-AULA-EXEMPLO-20261221.md`: circles3 → parear
  entradas/saídas → P&L piloto).
- **SESSÃO 2026-12-21 aula_exemplo sessão 3 SALVA (usuario: "sim salve e
  grave — vamos continuar depois em outro chat"):** item 0 do §4 **FECHA**
  (§2.6 do handoff): −1h real nas anotações + quebra em x≈500 ≈ gap
  diário do dataset; contradição eixo(1218)×velas esquerdas(−1h) aberta,
  hipóteses A/B/C + 4 diagnósticos no §2.6(d). ~~Próximo: 4 diagnósticos~~
  **FEITOS na sessão 4 (§2.6f)** — ver bloco acima. Detalhe:
  `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md` §2.6/§4. Nada
  commitado.
- **SESSÃO 2026-12-21 ordem A→B→C CONCLUÍDA, nada commitado:** A = combo
  sweep DROP → wiring não feito (D47); B = skip; C = `ote` **DROP** de
  vez (D45 grade + D46 veredito; G1 n=59 conclusivo; código `--ote-band/
  --ote-leg` + teste, suíte 365 verde). **Próximo:** pedido de commit
  (stage listado em "Última atividade"); depois pendências anteriores
  (aula_exemplo: crop borda esquerda + circles3.py + parear entradas→
  P&L, ver `HANDOFF-BOOM-AULA-EXEMPLO-20261221.md`).
- **SESSÃO 2026-12-21 aula_exemplo.png SALVA (usuario: "PARAR SALVAR PARA
  CONTINUAR DEPOIS"):** calibração da imagem FECHADA (p=2,955 / t0=20:18 /
  linhas = grade −1h = regreço), resposta ao usuario pronta; faltam: crop da
  borda esquerda (`crop_topleft.png`), template matching dos circulos
  (circles3.py timeout -> otimizar), parear entradas/saidas -> P&L +
  distancia ate vertical -> relatorio honesto. Detalhe:
  `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md`. Nada commitado.
- **SESSAO 2026-12-21 anterior SALVA:** diagnostico do gate diag_reject INERT (4 sweeps baseline==gated) incompleto - ver bloco final do dica.txt; walker M5 concluido (datasets/m5_topdown 50861 linhas); fix h1_bias commit-ready; commits (A)(B)(C) pendentes com stage no dica. Proximo ao retomar: fechar diagnostico diag_reject -> veredito D42 honesto -> TREINO retrain M5 (dry-run) -> commits com pedido. *(ciclo fechado depois: D43+D44, retrain dry-run FAIL, commit 7fe51e2)*

## Fazendo agora_ antigo
- **Overlay de entradas (RETOMADA 2026-12-20, «minha vez»): PRONTO,
  aguardando conferência do usuário + pedido de commit.** Janela paralela
  + retomada concluíram tudo do handoff: (1) **fix do fit** — `TIME_ANCHORS`
  principal tinha 2ª âncora `(1245, 2026-12-21)` fora do índice M15 →
  fallback de relógio (~127px de desvio); corrigido em `ref_levels.py`
  (`[(-2.0, 2026-11-25), (839.0, 2026-12-15 04:45)]`, medição
  envelope×OHLC `x=0.653*bar−2`); (2) **3 PNGs regenerados** com fit de
  bar_index em `VisionMap/output/overlays/bt_overlay__{B_heuristica,
  B_teto_oracle,C_modelo}.png` + relatório `output/escala/bt_overlay.md`
  (seção "Historico de entradas (PNG)"); (3) **conferência visual OK**
  (marcadores nas velas; legenda: B_heur diagonal 32 win 50% +17.6R vs
  horizontal 101 win 37% +23.9R); (4) **testes novos
  `test_trade_overlay.py` (10)** incl. regressão das âncoras no M15 real;
  (5) **suíte VisionMap 355 passed** (345+10). Handoff
  `HANDOFF-OVERLAY-ENTRADAS-20261220.md` §Progresso = detalhe.
  **Nada commitado** (pedido pendente).
- **Sessão opção (b) + estudos item 5/6 (salva 2026-12-20):** D39
  commitado `c1274b9`; **estudos inclinação/pernas/reversão CONCLUÍDOS**
  (só análise) → `Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md`;
  **código + sweeps D24 feitos e salvos em md (esta sessão, §8 da
  ANALISE + §10 do handoff): `diag_angle` isolado KEEP, combinado ao par
  default DROP → nada promovido; pendências = sweep `--diag-exclude D2`,
  decisão D41+, commit só com pedido.**
- **Fase 2 M5/H1 (esta sessão):** itens 1–3 **CONCLUÍDOS** —
  calibração `new estudo` gravada (`ref_levels.py` + 32 testes verdes +
  zonemap rate 1,0 + touch_audit H1 74 toques) + docs (ANALISE §7.7 +
  handoff §3.3 = checklist ✓); **commit desta sessão a pedido (passo 9)**.
- **Sessão paralela scale-out/D40:** docs D40/§7.6 + commit pendentes
  (handoff `HANDOFF-SCALEOUT-D38-20261220.md` §4).
- **Opção (b) do `promotion_check` (D39) FEITA e COMMITADA** (`c1274b9`).
- **D13 bigmap:** concluído, commitado (`b9e9b47`) e confirmado visualmente.

## Pendências / bloqueios
- ~~Commit do overlay~~ **FEITO `7f55940` [VISIONMAP] pushado 2026-12-20**
  (stage: `trade_overlay`/`backtest_compare`/`ref_levels` +
  `test_trade_overlay` 10 testes + handoff + dica/README; suíte 355
  verde antes).
- ~~Commit da opção (b)~~ **FEITO** (`c1274b9`, stage handoff §9.5).
- ~~Commit do item 5/6~~ **FEITO 2026-12-20** (pedido «faça»; stage
  exato = ANALISE **§8.3** com os 4 relatórios SWEEP-GATES +
  `DECISIONS.md` (D41); suíte VisionMap 345 verde antes).
- ~~Pendências do item 5/6~~ **(a) sweep exclude D2 FEITO** (KEEP
  n162/+32,72, melhor variante) e **(b) decisão D41 FEITA** (KEEP
  isolado, fora do `DEFAULT_HEUR_GATES`; combo DROP, default segue
  `ma_cross,ltf` D36). **(c) `diag_exit` first-touch + cross-link §7.6
  FEITO 2026-12-20** (CSVs 620 linhas + `--check` verde, derivação em
  ANALISE-INCLINACAO §9, cross-link = §8 da ANALISE-DIAGONAIS). **Ciclo
  do item 5/6 integralmente fechado.**
- **Afinação/wiring KEEP `ma_cross ∧ ltf`** = tarefas `TREINO:` da
  Fortuna (§1.1) — não é comigo.
- Runs A/B GUI + auditoria 4.3 (humana ≥20 toques) = com o usuário.
- ~~Amend D25 (`ote`) / D27 (`rsi_div`) só se os gates importarem no fim~~
  **FEITO 2026-12-21: D45+D46 (`ote` DROP) e D48+D49 (`rsi_div`
  KEEP @age=48)** — placar fechado: 4 DROP · 2 INCONC→0 · 3 KEEP
  (`rsi_div`@48, `ma_cross`, `ltf`).

## Para a próxima sessão («minha vez» — exato de onde parou)
> **ORDEM DO USUÁRIO 2026-12-23 (retomada atual — itens 1–3
> CONCLUÍDOS, ver "Última atividade" acima):** (1) ~~validar D13 +
> registrar Wyckoff~~ **FEITO** (só falta a conferência das imagens
> pelo usuário); (2) ~~registrar Fase 2 + descartar critério de
> marco~~ **FEITO** (`HANDOFF-F2-DIAG-FRAME` §7.1); (3) ~~F1.2→F1.4→
> F1.5~~ **CONFIRMADO FEITO**; (4) sync OK / **commit só com pedido**.
> **PRÓXIMO PASSO CONCRETO:** implementar §6.1–6.4 do
> `Docs/status/HANDOFF-F2-DIAG-FRAME-20261223.md` — ancorar o frame
> do servidor em `bar_time` (`live_features.py` `_fetch_frames`/
> `Mt5BarsProvider` + `_r1_gate_contexts` M5 + log `provider=live|csv`
> + 4 testes em `test_live_features.py`) → suíte VisionMap verde →
> reiniciar API → r4/r5 com gate de `features_hash` 100% igual →
> aí sim novo marco real XAUUSDm (net médio informativo). Commit
> `VisionMap/**` só com pedido (stage provável: `wyckoff*.py`,
> `heur_gates.py`, `backtest_compare.py`, `sweep_gates.py`,
> `test_wyckoff_gate.py`, `DECISIONS.md` D51, HEUR-GATES, handoff
> Wyckoff + F2 + DIAG-RUNA, 5 relatórios SWEEP, `wyckoff_charts.py`,
> dica, README — PNGs só se pedido).
>
> (ordem anterior 2026-12-21, contextos de aula_exemplo ainda
> abertos se o usuário pedir — §4 do HANDOFF-BOOM-AULA-EXEMPLO)
> **SESSÃO RUNS A/B (2026-12-21, parada "salve tudo em md e pare") —
> retomada exata:** ler `Docs/status/HANDOFF-TESTES-AB-20261221.md`
> (completo). **Ordem:** (1) `.\sync.ps1` + `git status` + anunciar no
> `dica.txt`; (2) **pendência 1** = `run_tester.ps1` adaptativo de
> símbolo (prioridade XAUUSDm→XAUUSD→XAUUSDr→XAUUSDz→XAUUSDc, prefilter
> history ≥1MB — receita do /config está no §2.2 do handoff);
> (3) **pendência 2** = `[Invalid stops]` do Run A (71 falhas; WIP
> NormalizeStops não evitou — PEDIDO já em `dica.txt`, decidir com o
> usuário/stream MQL5); (4) reiniciar API (caiu no fim da sessão);
> (5) análise comparativa A/B (§3 do handoff) → DECISIONS/handoff do
> gate (reler o FIM do DECISIONS); (6) commit só com pedido (stage do
> §5.6 do handoff: `test_run_png.py` + 2 PNGs + handoff + dica + README).
> Marcos do PLANO que continuam com o usuário: auditoria 4.3, REF big
> view 18/26.
>
> **ORDEM DO USUÁRIO 2026-12-21 (vale para o próximo chat):** dizer
> «minha vez» e retomar do **§4 do
> `Docs/status/HANDOFF-BOOM-AULA-EXEMPLO-20261221.md`** —
> **item 0 FECHADO (§2.6) + 4 diagnósticos FECHADOS (§2.6f) + template
> matching OTIMIZADO e gravado (§3.1, sessão 4b):** `circles6.py` achou
> **47 candidatos** (green F12/H5, red F14/H13, yellow 6) + **65 falsos
> pendentes** na linha x701; `circles6_montage.png` **não interpretada**.
> **Ordem exata:** (a) filtrar os 65 falsos x701 (medir bbox real dos
> segmentos — o skip `wid≤14` não pegou) → (b) **interpretar a montagem**
> (confirmar 47 + suspeitos rH(118,132)/rH(194,132)/rF(3096,1334)/
> rH(3358,1470)/rH(3184,1452)) → (c) item 3: (t,p)×pivots
> `dataset/XAUUSD_M5.csv` → (d) item 4: parear F→H → **P&L + distância
> até vertical** → (e) item 5: relatório honesto (1 dia = piloto; veredito
> SEM EDGE inalterado). Antes: `.\sync.ps1` + `git status` + anunciar no
> `dica.txt`.
>
> (contexto antigo, já fechado) **Item 5/6 código + sweeps D24 CONCLUÍDO
> e COMMITADO 2026-12-20:**
> `ANALISE-INCLINACAO-PERNAS-20261220.md` §5/§8 + handoff
> `HANDOFF-TESTES-AFINACOES-METRICA-GATE` §10 — sweep exclude D2
> **KEEP** (melhor variante +32,72), **D41** gravado (`diag_angle` fora
> do default), commit pedido pelo usuário (stage §8.3, 4 relatórios +
> D41). ~~Resta do item: `diag_exit` first-touch + cross-link §7.6.~~
> **FEITO 2026-12-20 (retomada «minha vez»):** CSVs do estudo
> regenerados com first-touch (620 linhas, `--check` do `diag_exit`
> verde), derivação de barras/hit-rate = first-touch documentada em
> ANALISE-INCLINACAO **§9** + docstring do `diag_exit` (tabela de quantis
> intocada), cross-link gravado na ANALISE-DIAGONAIS **§8**; suíte 355
> verde. **Item 5/6 = CICLO TOTALMENTE FECHADO** (nada pendente).
> **Overlay de entradas CONCLUÍDO 2026-12-20 (retomada «minha vez»):**
> fix `TIME_ANCHORS` (fit por bar_index), 3 PNGs regenerados e conferidos,
> `test_trade_overlay.py` 10 testes, suíte **355 verde** — só falta o
> **pedido de commit** (stage no §Progresso do
> `HANDOFF-OVERLAY-ENTRADAS-20261220.md`).
> Fase 2 M5/H1: `Docs/status/HANDOFF-FASE2-CALIBRACAO-M5H1-20261220.md`
> (**item 3 CONCLUÍDO** — §3.3 = checklist de resultados; §1–§2 = estudos/
> backtests). Pendências paralelas: D40/§7.6 + commit scale-out
> (`HANDOFF-SCALEOUT-D38-20261220.md` §4); estado opção (b) em
> `HANDOFF-TESTES-AFINACOES-METRICA-GATE` §9.
1. `.\sync.ps1` + `git status` + anunciar no `dica.txt`.
2. ~~Overlay~~ **FEITO 2026-12-20** (fix âncoras + PNGs + testes 10 +
   suíte 355): próximo = usuário confere os 3 PNGs e **pede commit**
   (stage: `VisionMap/python/{trade_overlay,backtest_compare,ref_levels}.py`,
   `tests/test_trade_overlay.py`, handoff OVERLAY, dica, este README).
3. **Fase 2 item 3 FEITO** (§7.7 + handoff §3.3): próximo = novos
   `TREINO:`/sweeps sobre o zonemap `new estudo` (74 toques H1) e/ou
   estudos M5/H1 da Fase 2; commit destes docs = pedido desta sessão.
4. Pendências da sessão scale-out (D40 + §7.6 + commit) = sessão paralela.
5. Item 5/6 (§4/§10 do handoff TESTES-AFINACOES): **CICLO FECHADO**
   (código + 4 sweeps + D41 + commit). ~~Resta: `diag_exit` first-touch
   (§5.3 da ANALISE) e cross-link §7.6 (PEDIDO — arquivo alheio).~~
   **FEITO 2026-12-20** (ANALISE-INCLINACAO §9 + ANALISE-DIAGONAIS §8).
   Nada restante desta agenda.
6. Métrica do gate: sem pendência (D39 commitado `c1274b9`).

---

## Sessão paralela — Validação R1 / ponte por arquivo (parada 2026-12-18)

> Estado detalhado: `Docs/status/HANDOFF-VALIDACAO-R1-20261218.md` (§5 = próximos
> passos, §6 = rascunho dos testes do cache, §7 = status git/plano de commits).

- **Feito:** `PythonAI/api/score_bridge.py` + task no lifespan + 12 testes
  (201 passed); `PythonBridgeAI.mqh` com ponte por arquivo no tester +
  fix do bug `$schema` (compila 0/0); **prova no tester: `[AI] VISIONMAP:
  AI REJECT score=0.171` em 175 requests, sem `http_-1`**; cache de frames
  em `live_features.py` (gargalo era copy_rates ~330ms/request no tester)
  — suíte **225 passed** pós-edição (testes novos do cache FALTAM, rascunho
  pronto no handoff §6).
- **Parou em:** usuário mandou parar e salvar. Tudo **não commitado**.
- **Próximo passo exato:** 1) colar/ajustar os 4 testes do cache (handoff §6)
  e rodar a suíte; 2) commit em 3 mensagens separadas (handoff §7 — sem push);
  3) reiniciar API e relançar o tester com `Model=1`; 4) validar ao vivo
  (`activeSource: terminal`) e voltar o `activeSource` antes de conta real.
- **Ambiente:** API morta, MT5 fechado; `metatester64` PID 1680 (Agents
  Manager) aberto — **usuário fecha** antes do rerun. `activeSource` está
  **"tester"** no `Config/dashboard_config.json`.

---

## Sessão paralela — Paridade R1 (parada 2026-12-19)

> Estado detalhado: `Docs/status/HANDOFF-PARIDADE-R1-20261219.md`
> (cadência §2 · score §3 · lookahead §4 · runs §5 · próximos §6).

- **Feito:** análise de paridade cadência + score (script em
  `C:\Users\Noturno\AppData\Local\Temp\opencode\parity_score_r1.py`,
  dump `parity_score_r1.csv`); 2 achados: gate do EA na **zona errada**
  (zona R1 passa 100% → gate no-op) e **lookahead no tester** (barra
  formando com OHLC completo; vivo OK). Walker da Fase 5 terminou
  (`datasets/fase5/zone_dataset_20261219.csv`, 114 MB).
- **Parou em:** usuário mandou parar e salvar. **Nada commitado.**
- **Próximo passo exato:** 1) decidir/aplicar fix do lookahead (opção A =
  EA manda `iTime(M15,1)`; opção B = `resolve` estrito + ajustar 2 testes
  — tradeoffs no handoff §4); 2) Run A `InpAIScoreMin=0.0` + Run B BOOM
  (handoff §5, ~13 min cada, API em cima `activeSource: tester`);
  3) decisão de produto do gate de score → `DECISIONS.md` (reler FIM —
  próximo pode ser D32+); 4) wiring dos KEEP; 5) pendências da sessão 2
  (testes do cache + 3 commits).
- **Bloqueios:** confirmar com o usuário se aviso de teste >10 min em
  `dica.txt` vale ainda (handoff da sessão 2 mandou não gravar mais lá);
  Agents Manager do MT5 aberto (usuário fecha antes dos runs).

---

## Sessão laco aprendizado — Fase A commitada + Fase B validada (2026-12-19 02:05)

> Estado detalhado: `Docs/status/HANDOFF-LACO-APRENDIZADO-20261219.md`
> (feito §2 · Fase B §2.1 · próximos §4 · git §5) + STATUS no
> `VisionMap/PLAN-LACO-APRENDIZADO.md`.

- **Fase A (A0–A7) COMMITADA: `83e1dc3`** (pedido do usuário 01:20,
  stage exato do handoff §4.1, suítes **248+201** verdes antes, sem
  push). `bar_time` + `resolve_outcomes` + guard honesto +
  `GET /ai/guard` + loop no lifespan.
- **Fase B VALIDADA AO VIVO (aceite OK):** API no ar, **21/21** decisões
  novas com `bar_time` resolvidas (100%), **`zone_scores.json` nasceu**
  (34 zonas), guard `resolved=21 hit_rate=0.762 ≥ floor → blocked=false`.
  Achado: 1× `WinError 5` no replace durante janela de 2 instâncias
  (não repetiu com instância única; fix proposto no handoff §2.1).
- **Docs da Fase B atualizadas, não commitadas** (plano: B sem commit
  se não mudar código) — entram no próximo pedido. `dica.txt` com o
  bloco de estado.
- **Próximo passo exato:** Fase C — `retrain_request.json` →
  `run_weekly_retrain --refresh-dataset --dry-run` → gate; depois
  Fase D (validar `time_range` do `zonemap_bigmap.json`).

---

## Sessão laco aprendizado — Fase C análise feita, código NÃO começou (salva 2026-12-19 02:40)

> Análise completa gravada em `dica.txt` (bloco 02:35) + resumo aqui.
> **Nada commitado** (docs da Fase B + esta sessão seguem sujos até o
> próximo pedido de commit).

- **Feito:** Fase A commitada (`83e1dc3`) + Fase B validada ao vivo
  (21/21 resolvidas, guard `blocked=false`) + **análise da Fase C**
  (§4.1): consumidor do `retrain_request.json` **não existe** (só o
  guard escreve; `train_retrain.py` do handoff é stale — a maquina é
  `run_weekly_retrain.py` + `retrain.py`); `--refresh-dataset` com o
  zonemap_ref atual (time_range 25nov–20dez) geraria dataset de ~20
  dias → walkforward `SystemExit` → usar `--dataset
  zone_dataset_20261217.csv` (12 meses, gate PASS 17/12).
- **NÃO começou:** código do `consume_request()` + `_retrain_loop`.
- **Próximo passo exato:** 1) implementar `consume_request()` em
  `run_weekly_retrain.py` (audit gravado → ack apagando request;
  exceção SystemExit/Exception → `attempts+1`, máx 3 → abandona) +
  flag `--consume-request`; 2) `_retrain_loop` no lifespan de `app.py`
  (300s, `to_thread`, padrao score_bridge/resolve) com `resumeAI` via
  `ctx.bridge` ao consumir (done/abandoned); 3) ~5 testes em
  `test_run_weekly_retrain.py` (absent/done/retry/abandoned/flag) +
  suítes verdes; 4) C2: dry-run e depois rodada real com `--dataset
  zone_dataset_20261217.csv` (aviso TREINO antes, walkforward+perm
  pesado); 5) C4: `DECISIONS.md` — rele o FIM na hora (próximo D30+,
  cuidado sessão paralela) — "treino = dataset do walker; scoreboard =
  avaliação/drift/guard" + semântica pause/resume/attempts; 6) docs
  (handoff §4/§5, PLAN STATUS) e commit só quando o usuário pedir.

## Sessão payoff Fase 5 — CONCLUÍDA (2026-12-19 01:30)

> Resultado completo: `VisionMap/PLANO-TREINO-DIAGONAIS-AULA.md` §Fase 5
> + `dica.txt` (TREINO 01:30) + `Docs/status/BACKTEST-COMPARE-20261219.md`.

- **Feito:** (1) `bigmap até 2030` extraído — REF 16/16, calibração nova
  em `ref_levels.py` (`REF_LEVELS_BIGMAP` 16 refs + `TIME_ANCHORS_BIGMAP`
  11 âncoras, res máx 1.24px) + dispatch + teste; (2) 12 zonemap auto
  mensais em `zones/auto/`; (3) walker multi 16 mapas →
  `datasets/fase5/zone_dataset_20261219.csv` (382.662 linhas, 16 fontes);
  (4) `retrain --dry-run`: gate PASS mas `promotion_check` bloqueou
  (acc −2.14pp) → **v2 mantida, nada salvo**; (5) backtest modo C
  spread 0.20: **PF 1.24, +40.50R → GATE ECONÔMICO PASSOU**.
  Suíte VisionMap 231 passed.
- **Nada commitado** (pedido pendente; usuário pediu sem commit/push).
  Stage exato se pedir: `ref_levels.py`, `test_zone_extractor.py`,
  `auto_zonemap.py`, `tests/test_auto_zonemap.py`, `zones/zonemap_big_view.json`,
  `zones/zonemap_bigmap.json`, `zones/auto/`, `DECISIONS.md` (D30/D31),
  `PLANO-TREINO-DIAGONAIS-AULA.md`, `Docs/status/BACKTEST-COMPARE-20261219.*`,
  `dica.txt`, `Colaboradores/CEO/README.md` — NÃO incluir: `live_features.py`,
  `retrain_audit.jsonl`, `zone_decisions.csv`, `magic/**`, sujo da sessão
  laco aprendizado.
- **Próximo passo:** investigar regressão de acc do candidato v3 (ruído do
  fold vs regressão real) antes do próximo retrain; auditar `B_heur < A`;
  4.3 auditoria humana da aula; Fase D do laco (validar time_range do
  `zonemap_bigmap.json` — já cobre 2022-09 → 2029-04, pronto).
- **Bloqueios:** nenhum. Commit/push só quando o usuário pedir.

---

## Sessão 2026-12-19 14:20 — Run A/B (salva para continuar depois)

> Detalhe: `Docs/status/HANDOFF-PARIDADE-R1-20261219.md` §10 + `dica.txt`.

- **Feito:** API subida (`activeSource=tester`); INIs em `$env:TEMP\opencode\`
  (`runA_score0.ini` com `InpAIScoreMin=0.0`, `runB_boom.ini` com BOOM/AI off,
  UTF-16 LE com BOM). **Lentidão do tester diagnosticada e corrigida:**
  `scoreboard.ensure_columns()` lia o CSV inteiro (13,3 MB / 15.789 linhas)
  em cada `append_decision` — medido **951 ms** × 9 zonas/request ≈ 8,5 s,
  o que disparava "infinite Sleep loop" no EA e deixava 0 linhas `[AI]`.
  Passou a ler só o header: **0,39 ms**. Teste novo
  (`test_ensure_columns_reads_only_header_when_current`) em
  `test_scoreboard_contract.py`; suíte **VisionMap 252 passed**. API
  reiniciada com o fix.
- **Não feito:** Run A e Run B **não rodaram**. O CLI `/config:` deste build
  Exness ignora o tester (testado caminho absoluto/relativo, aspas, ASCII,
  `/portable`; o INI original de 18/12 também). Pela GUI funciona.
- **Próximo passo exato:** 1) usuário roda pela GUI — Run A = VISIONMAP,
  `InpAIEnabled=true`, `InpAIScoreMin=0.0`; Run B = BOOM, `InpAIEnabled=false`;
  XAUUSDm M15, modelo 1-min OHLC, 01→18/dez; 2) ler
  `Agent-127.0.0.1-3000\logs\20261219.log` + `MT5Robot_2026-12-01-csv`
  (funil, trades, PF); 3) decisão do gate de score → `DECISIONS.md`
  (**reler o FIM**: D30/D31 sujos de outra sessão, próximo pode ser D32+);
  4) wiring/sweep conjunto `ma_cross ∧ ltf`.
- **Bloqueios / ressalvas:** lookahead do tester (§4 do handoff) não corrigido
  — execução com dados futuros; decisões do tester com lookahead estão
  entrando no scoreboard e poluindo o loop de aprendizado (decisão de
  produto pendente); `WinError 5` intermitente no `os.replace` do resolver
  (1× hoje); tester anterior rodou em **XAUUSDc**, não XAUUSDm.
- **Git:** nada commitado. Meus: `VisionMap/python/scoreboard.py`,
  `VisionMap/python/tests/test_scoreboard_contract.py`, `dica.txt`, este
  README, handoff §10. Intacto o sujo das outras sessões — não commitar
  sem pedido. **Ambiente:** API ON porta 8000 (PID 13440), nenhum MT5 aberto.

**Atualização (proveniência, §11 do handoff):** implementado
`ScoreRequest.source`, roteamento tester→`zone_decisions_tester.csv`,
escrita em lote e testes de regressão. Suítes: VisionMap **258 passed**,
PythonAI **203 passed**. API reiniciada (PID 18076), `/ai/guard` 200,
header real migrado com `source`. **Bloqueio novo antes dos runs:**
guard `ai_drift` (hit_rate 0,14 vs floor 0,7363) pausa a IA — decidir
entre investigar o rótulo `correct`, aceitar guard bloqueado para os
runs, ou recalibrar o floor (não mexer sem §4.1).

**Resolvido (§12 do handoff):** não era drift — o guard media `action`
(pós-gate; com `min_score=0.0` tudo vira REJECT) em vez da predição crua,
e a janela estava poluída com 1807 linhas `XAUUSDc` do tester. Corrigido
com `MODEL_THRESHOLD=0.5`, filtro `source=tester` e backfill único.
`/ai/guard` agora `blocked=False`, `hit_rate=0.8095 > 0.7363`.
Suítes: VisionMap **261 passed**, PythonAI **203 passed**.
**Atualização (13/12/2026, itens 3/4 do usuário):** analisados os 4 runs
do Agent-3000 — todos em XAUUSDc com `ScoreMin=0.0`, logo o gate não foi
testado; lotes 9,68–200 e DD 272–786% por sizing cent-account errado,
além de 2 `Invalid stops`. Corrigido: `RiskEngine` usa `OrderCalcProfit`
para risco em cash, `TradeEngine::NormalizeStops()` aplica
stop/freeze level antes do `Approve` e após o snap do Gann, e o card
VISIONMAP do Dashboard agora usa `runVisionMap` + **Aplicar** (Gate IA
separado). Validação: EA 0 errors/0 warnings (hash `3B00470CFD27BA31`),
`npm run build` OK, lint sem erros (avisos antigos), suítes 261/203.
Nada commitado.

**Próximo passo:** usuário roda tester com o ex5 novo e confere lotes
coerentes com 1,5% do saldo, DD plausível e zero `Invalid stops`; só
então decidir gate em `DECISIONS.md` (reler FIM, `D32+`) e seguir com
wiring/sweep `ma_cross ∧ ltf`.

---

## Sessão diagonais D33/D34 + overlay (salva 2026-12-19 18:53)

> Detalhe completo: `Docs/status/HANDOFF-VISIONMAP-DIAGONAIS-20261219.md`
> (feito §1 · overlay §2 · próximos §3 · git §4).

- **Feito:** D33/D34 aplicadas — diagonal não descarta por falta de toque,
  entra por proximidade+reação+confluência; horizontal inalterada. Novos
  `diag_confluence.py` (RSI/FVD/POC/sweep) e `diag_leg_study.py` (MFE/MAE/ret
  em ATR por perna pós-reação). Estudo real: 38 episódios, confluência
  melhora REJECT sell/BREAK sell. 2 testes novos; suíte VisionMap
  **263 passed**. `sync.ps1` rodado (up-to-date).
- **Parou em:** usuário mandou parar e salvar. Overlay PNG com marcadores
  fantasmas diagnosticado (x via fit linear de relógio, ±22h de resíduo;
  eixo real é linear em índice de barra M15). **Nada commitado.**
- **Próximo passo exato:** 1) `sync.ps1`; 2) corrigir `touch_xy`/overlay
  para mapear x por `bar_index` (teste pos/neg); 3) gerar PNG novo e
  validar com `touch_catalog.csv`; 4) corrigir acentos corrompidos em
  `DECISIONS.md` D33/D34; 5) decidir promoção D33/D34 para baseline
  (`DECISIONS.md` D35+, reler FIM). Não mexer no sujo das outras streams.

---

## Sessao calibracao 3 diagonais (salva 2026-12-19, continuar em outro chat)

> Tarefa dica.txt:245; detalhe no dica.txt (linha STREAM A ... SESSAO SALVA)
> e no handoff Docs/status/HANDOFF-VISIONMAP-DIAGONAIS-20261219.md.

- **Feito:** handoff ja existe com medicoes M5/M15/M30 (refs, escalas, ROI).
  Novo: bordas direitas reais das linhas (M5 x=1206, M15 x=1223, M30 x=1230);
  rodape M30 (borda plot y=495..498, faixa tempo y=529..547); clusters x dos
  rotulos de tempo das 3 imagens (Temp\opencode\measure_final.py, probe_bottom.py);
  recortes lidos (c_m15_time, c_m30_time, c_m15_price - 5 refs M15 confirmadas,
  3668.910 cinza/excluida; M15 tempo mostra ate 18dez mas dataset M15 so ate 15dez).
- **Nada commitado**; sujo das outras streams intocado.
- **Proximo passo exato:** 1) sync.ps1; 2) transformar clusters de tempo em
  TIME_ANCHORS_* (reler handoff sec. 0); 3) gravar REF_LEVELS_*/TIME_ANCHORS_*/
  ROI_OVERRIDES/_MAP_DISPATCH em VisionMap/python/ref_levels.py (needle
  **'continue' ANTES de 'mapa estudi'**) + testes em 	est_zone_extractor.py;
  4) pytest VisionMap/python/tests; 5) zone_extractor nas 3 imagens
  (passed=true) -> 	ouch_audit --since 2026-10-20 --warmup 850;
  6) atualizar handoff/README. Nao commitar magic/** e arquivos de outras streams.

---

## Sessão overlay x por bar_index — CONCLUÍDA (2026-12-19, «minha vez»)

> Detalhe: `Docs/status/HANDOFF-VISIONMAP-DIAGONAIS-20261219.md` §2 (correção
> + validação) · §3 (próximos) · §4 (git).

- **Feito:** `sync.ps1` (pull OK; push `HTTP 408` — repetir). `touch_audit.py`
  agora mapeia o x do overlay por **índice de barra**: `fit_x_by_bar`
  (âncoras `TIME_ANCHORS` → posição fracionária no M15) + `XFit` +
  `touch_xy(bar_index, ...)` + `touch_point` (não desenha fora do ROI;
  legenda `toques=<desenhados>/<total>`); `touch_xy_time` vira só fallback.
  Fit real **`x = 0.977895712*bar_index − 1207.26324`** (10 âncoras, resíduo
  **0,73 px**) vs fit de relógio **errando até 60,8 px** (rms 31,1) nas
  mesmas âncoras. PNG novo `VisionMap/output/aula/touch_overlay.png`
  (1191×576, **38/38** no ROI). Validação: y na banda da barra 38/38;
  pixel de vela sob o marcador 38/38; banda high/low coberta **37/38 vs
  20/38** do antigo (única falha = `high` da barra 1416 imagem×CSV);
  contagens **BUY17/SELL14/NONE7 = 38** linhas do catálogo. 6 testes novos
  (`test_touch_audit.py` **13 passed**); suíte VisionMap **275 passed + 1
  falha alheia** (`test_apply_gates_combined_and_is_intersection` — WIP de
  `sweep_gates.py`/`test_heur_gates.py` de outra sessão).
- **Parou em:** nada commitado (pedido pendente). **Usuário confirmou o
  PNG: «ficou perfeito».** Nova direção do usuário gravada em
  `Docs/status/ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md`.
- **Próximo passo exato:** 1) **escala de episódios** — `touch_audit` +
  `diag_leg_study` na janela inteira do M15 (12 meses) para sair de n=38 e
  virar distribuição MFE/MAE (critério n ≥ ~500); 2) distribuição →
  alvo/stop/RR como campo do sinal R1 + `backtest_compare`; 3) pendências
  de commit: acentos D33/D34 em `DECISIONS.md` (só Edit/UTF8) e promoção
  **D36+** (reler o FIM) — commit só mediante pedido. Não mexer no sujo
  das outras streams.

---

## Sessao analise C-modelo (ai.txt) - 2026-12-20 (retomada "minha vez")

- **Feito:** analise COMPLETA do C-modelo antes de codigo (pedido do ai.txt),
  documentada em `Docs/status/ANALISE-C-MODELO-20261220.md`. Nada de codigo
  alterado; nada commitado.
- **Achados principais:** (1) threshold 0.80 validado OOS no walk-forward
  (precision OOF 92.8%, estavel 0.91-0.95 nos 7 meses) - manter 0.80, nao
  calibrar apos 0.85 (curva de trade ruidosa); (2) gates ma_cross,ltf NO C
  cortam o netR pela metade (47.8 -> 23.0R) - NAO wirear; (3) perdas do C se
  aglomeram em dias/regime (sem cap de entradas/dia, ~12 entradas/dia) e o
  score satura >=0.90 sem ver regime (72% do ganho do modelo = 2 features de
  proximidade); (4) OOS real de tempo: no ano bigmap pre-treino o C foi o
  melhor dos 3 (+8.52R vs oracle +6.48 vs heur -0.46), mas ambiente marginal
  para todos; (5) bloquear as 4 piores zonas daria +80R - so teto pos-hoc,
  exige regra causal + amostra nova.
- **Amostra esgotada:** dataset termina 2026-12-15, treino do modelo ate
  14/12, zonemap_ref vence 20/12 - janela de referencia esta toda in-sample;
  validacao definitiva = dado novo (2026-12-15+).
- **Proximo passo exato (com o usuario):** decidir entre (a) testar
  `--max-trades-per-day`/cooldown por zona no C (CLI ja existe, ~1min cada),
  (b) estudar feature de regime/tendencia para SELL, (c) atualizar dataset +
  mapa para validar OOS de tempo. Comit do docs (`ANALISE-C-MODELO` + dica +
  README) so mediante pedido.
- **(a) FEITO 2026-12-20 (mesma sessao, 12 backtests leves):** sweep das
  familias cap/dia {3,5,8}, stop-day `--daily-loss-limit-r` {2,3,4} e
  `--max-consec-losses` {3,4} na ref + ano bigmap (dll2/dll3/cap3) com split
  temporal TRAIN_START=2025-12-29. **Veredito (ANALISE-C-MODELO sec6):**
  cap bruto **DROP** (ref: C 47.8->10.6..15.1R, a cauda removida era
  positiva), mcl **DROP**, **dll -2/-3 = unico candidato** (PF 1.32->1.44,
  netR -15%) mas sem replicacao no OOS pre-treino (C +8.52 -> +1.8..2.9R;
  ganho todo do segmento tardio, efeito de regime do fluxo, nao do modelo).
  **Nenhuma guarda wirear**; so promove validando em dado novo (opcao c).
  Cooldown por zona = codigo pendente + so faz sentido com amostra nova.
  Relatorios `output/escala/cmodel_*` (gitignored); NADA commitado.

---

## Sessao MINMAP M5 (magic/Minmap_m5/m5.png) - 2026-12-20 (2 janelas, "salve tudo em md e pare")

- **Escopo do usuario:** "precisamos treinar em timeframe menor em M5 -
  magic/m5.png" (arquivo real `magic/Minmap_m5/m5.png`, 1322x699,
  TradingView Gold vs US Dollar 5, janela 17-19/12/2026).
- **Handoff:** `Docs/status/HANDOFF-MINMAP-M5-20261220.md` (untracked).
- **FEITO:** §2 precos (lstsq) + §2.3 rodape de tempo - ambas as medicoes
  FECHADAS. **Nenhum arquivo de codigo alterado; nada commitado.**
- **Achados principais:**
  - Preco: `price = -0.143370*y + 3723.5557`, residuo max **0.63px** nas
    11 refs; y=670.5 (3627.413) e ref de verdade (tirar nao muda o fit);
    y=456 = badge vermelho 3656.931 a excluir; ROI detectado (1,1,1264,678)
    devolve exatamente as 12 h-lines.
  - Tempo: `x_centrotexto = -583.95 + 0.53643*t` (t = min desde
    2026-12-17T00:00Z), resíduo <1px em 7 pontos; = 2.682 px/barra M5.
    Confirmado por 4 vias independentes (caixa vermelha 15:00 x vertical
    634.5; cinza 22:00; dia 18 = 00:00; cinza 07:30) + 10 v-lines nos ticks.
  - **ANOMALIA:** rótulo cortado da borda esquerda le "18:25" (zoom 30x)
    mas o fit coloca 19:26 ali (60 min) -> EXCLuido das ancoras (box0).
  - Faixa de labels fica em y=679..697, FORA do ROI (y1=678).
- **PROXIMO EXATO (passo 3 do §4 do handoff):** escrever em
  `VisionMap/python/ref_levels.py` -> `REF_LEVELS_MINMAP_M5` (11),
  `TIME_ANCHORS_MINMAP_M5` (10 ancoras, valores prontos no §2.3),
  `ROI_OVERRIDES["m5"] = (1,1,1264,678)`, `_MAP_DISPATCH["m5"]`
  (unicidade da needle "m5" ja verificada: nenhum outro stem de magic/
  contem "m5") + docstring; depois testes em `test_zone_extractor.py`
  (dispatch/roi/monotonicidade), suíte baseline 355, zone_extractor com
  `python -m VisionMap.python.zone_extractor` exigindo rate 1.0.
- **Depois:** refresh dos 3 CSVs (MT5 `XAUUSDc` - TODAS as ancoras sao
  > 2026-12-15, audit so funciona apos o refresh) -> touch_audit ->
  diag_leg_study -> PERGUNTAR AO USUARIO as decisoes de produto do §4.8
  (quais zonemaps no zone_walker, parametros M5, treino do C).
- **Avisos:** `read` de imagens em lote devolveu imagem trocada - ler 1
  arquivo por mensagem. Recortes/OCR em `%TEMP%\opencode\mm5_*` (nao
  versionados). Nenhum teste pesado rodando no fim da sessao.
- Sujo alheio intacto: `MQL5/**`, `Dashboard/**`, `Config/**`, `magic/**`,
  `VisionMap/mapnew/`, `a.txt`, `ai.txt`, `_tmp_patch7.py`.

---

## Sessao 2026-12-21 (diag_reject + walker M5 + respostas boom) - SALVA "pare"

- **Respostas dadas:** ltf != liq_sweep (ltf=M5-confirmation no default D36; liq_sweep=SMC INCONC, nao entra). Boom: clockmagic SEM EDGE (4 baterias+placebo); boom_vision FALHOU barra 6/8 no backtest honesto (ANALISE-BOOM-VISION sec6) - proximo = mais anotacoes (opcao 2) + gate de sessao candidato (ANALISE-BOOM-CLOCK sec4/6b).
- **diag_reject D42:** 4 sweeps rodados mas baseline==gated identico (M5 1200 nos 3 niveis; M15 660) = gate INERTE, "KEEP" do relatorio e trivial/falso. Diagnostico incompleto: Signal so tem zone_id (nao .zone); falta (1) contar sinais R1 em diagonais, (2) cobertura scores (i,zone_id), (3) conferir zonemap dos sweeps (default=ref; D42 manda bigmap). NAO escrever veredito D42/HEUR-GATES ate fechar isso.
- **Walker M5 top-down FEITO:** datasets/m5_topdown/zone_dataset_20261221.csv (50861 linhas, 3 fontes, 25 feat). Proximo TREINO: retrain --dry-run nesse dataset (aviso antes) -> gate -> backtest C M5.
- **Fix h1_bias M5 pronto** (feature_builder + 1 teste; suite 364).
- **Commits pendentes** (stages no dica.txt bloco 2026-12-21 SALVA): (A) D42+diag_reject code+tests+4 reports SO APOS diagnostico; (B) h1_bias; (C) ANALISE-BOOM-VISION sec6 + HANDOFF-MINMAP-M5 + boom_clock_study + dica/README.
- **Nao tocar:** MQL5/**, Dashboard/**, Config/**, magic/**, mapnew/, a.txt, ai.txt, _tmp_patch7.py.


---

## Sessao 2026-12-21 (diag_reject + walker M5 + respostas boom) - SALVA "pare"

- **Perguntas respondidas:** ltf != liq_sweep (ltf = M5 a favor da M15, no default D36; liq_sweep = SMC, INCONC, nao entra). Boom: clockmagic SEM EDGE (4 baterias); boom_vision sinal real mas backtest honesto FALHOU 6/8 - continuacao: mais anotacao / gate de sessao / Fase 3.
- **Walker M5 top-down CONCLUIDO:** `VisionMap/python/datasets/m5_topdown/zone_dataset_20261221.csv` (50861 linhas, 3 zonemaps, 25 feat). Fix h1_bias M5 + gate diag_reject (D42) + 4 sweeps rodados - tudo SUJO, suite 364.
- **ACHADO diag_reject:** sweeps com baseline == gated identico = gate inerte, KEEP trivial. Diagnostico incompleto (ver dica.txt). Nao committar D42 sem veredito honesto.
- **PROXIMO EXATO (dica.txt bloco SALVA):** (1) diagnostico diag_reject (zone_id vs kinds; zonemap usado = ref default vs bigmap do D42); (2) veredito D43/D42-amend honesto; (3) commits stage (A) + suite; (4) TREINO retrain --dry-run no m5_topdown (aviso antes).
- **Sujo alheio intacto:** MQL5/**, Dashboard/**, Config/**, magic/**, mapnew/, a.txt, ai.txt, _tmp_patch7.py.
