# HANDOFF — Wyckoff unificado no VisionMap (gate de acumulação)

> Data: 2026-12-23 | Stream A (CEO) | Status: **CICLO DE GATES CONCLUÍDO
> (D52 = KEEP @ G3); pendências: cache ctx (§5.2) e charts boom_vision (§5.3)**
> Pedido do usuário: unificar a estratégia Wyckoff de alto nível em um só
> lugar (VisionMap) para parar de perder trade em zona de acumulação, testar
> se houve mudança significativa e mostrar teste com marcações de acumulação
> e boas entradas na saída.

## 1. O que foi feito (código — fonte única VisionMap)

Wyckoff portado para dentro do VisionMap (D15: sem import de
`PythonAI/strategies.*`; lógica espelha `structure_context.py` /
`MQL5/Indicators/StructureContext.mqh`):

| Arquivo | Conteúdo |
|---|---|
| `VisionMap/python/wyckoff.py` | Fase por barra M15 — `precompute_phases(m15, m5, window=300/400)`, replay sequencial causal (M15<=i + último M5 fechado), `WyckoffPhase` (UNKNOWN/DECLINE/ACCUMULATION/DISTRIBUTION/MARKUP/MARKDOWN), eventos SC/AR/ST/SPRING/SOS/SOW, histerese de breakout 2 closes |
| `VisionMap/python/wyckoff_gate.py` | Gates: `wyckoff_accum` (bloqueia ACCUMULATION), `wyckoff_dist` (bloqueia DISTRIBUTION), `wyckoff_range` (bloqueia ACC+DIST); `WyckoffPhaseCtx` |
| `VisionMap/python/heur_gates.py` | Registry `GATES` + `build_gate_contexts` (ctx compartilhado `_wyckoff`, exige `m5=`) |
| `VisionMap/python/backtest_compare.py` / `sweep_gates.py` | carregam M5 quando gate começa com `wyckoff_` |
| `VisionMap/python/tests/test_wyckoff_gate.py` | 3 testes: bloqueia ACCUM/permite MARKUP; range; no-lookahead (M5 futuro não muda passado) |

- Suíte: `pytest VisionMap/python/tests` → **373 passed** (inclui 3 novos).
- **NÃO** alterado: `DEFAULT_HEUR_GATES` segue `("ma_cross","ltf")` (D36);
  nada em `DECISIONS.md`; nada em `MQL5/**`; nada commitado.

## 2. Teste honesto no dataset real (2026-01-01 → agora, 22.909 barras M15)

Comando equivalente: 3 runs com custos (spread 0.20, comm 0), mesmos sinais R1:

| Config | n | WR | PF | netR | DD |
|---|---:|---:|---:|---:|---:|
| BASE `ma_cross,ltf` | 168 | 35.1% | 1.24 | +26.47 | 24.05 |
| + `wyckoff_accum` | 168 | 35.1% | 1.24 | +26.47 | 24.05 |
| + `wyckoff_range` | 168 | 35.1% | 1.24 | +26.47 | 24.05 |

**Resultado: ZERO mudança.** `PHASE_COUNTS = {UNKNOWN: 22909}` — 0 barras
ACCUMULATION, 0 runs, 0 trades removidos. O detector Wyckoff estrito
(range <= 1.5×ATR, 2+ toques em cada linha, flat slope, eventos SC/SOS com
spike de volume) **nunca confirmou** no dado real deste período → gate
fail-open (UNKNOWN não bloqueia) → gated ≡ pure.

Baseline replica o KEEP D36 (n=168/PF 1.24/netR +26.47 — idêntico ao sweep
2026-12-21), então o harness está correto; o problema é o **detector**.

### 2.1 Diagnóstico do detector (passo 1 — 2026-12-23, CONCLUÍDO)

Script descartável `%TEMP%\opencode\wyckoff_diag.py` replica os internos de
`WyckoffContext.update` barra a barra (window=300, mesmo do teste real) e
mede qual condição de `range_valid` falha + estado de `detect_events`
(22.896 barras válidas, 168s):

| Condição | Passagem | Detalhe |
|---|---|---|
| Ambas linhas existem | **21,3%** | falha nº 1 = *sentido errado* dos **últimos 2 pivôs** (lta: 49,2% com lows descendentes; ltb: 48,0% com highs ascendentes); pivôs plentiful (mediana 39–40/janela) — não é escassez |
| `flat slope ≤ 0,02×ATR` | **1,0%** das com linhas | **gargalo nº 1**: p50 real \|slope\|/ATR = **0,109** (5× o limiar); p75=0,204 |
| Toques ≥2 @ tol 0,25 | **1,9%** das com linhas | **gargalo nº 2**: p50 de toques = 0; tol 0,50/minT 1 → 18,4% |
| Largura ≤ 1,5×ATR | 45,9% das com linhas | **não** é gargalo (42,3% negativa = linhas cruzadas, p50=0,26 ATR) |
| **`range_valid` default** | **12/22.896 = 0,052%** | ≈0 — bate com `PHASE_COUNTS={UNKNOWN: 22909}` |
| `DECLINE` (extra) | 0 | bate com PHASE_COUNTS (só UNKNOWN) |
| Eventos SC/SOS | 52,5% / 53,4% | **não** é gargalo — `detect_events` dispara normal |

Grid de thresholds relaxados (só contagem, 96 combos): pico = **5,0%** de
ocupação com (flat 0,20 · tol 1,00 · minT 1 · w≤3,0); default = 0,000%.
Conclusão: **o detector estrito é matematicamente incapaz de acusar** — flat
0,02 e tol 0,25 são ~5× mais restritivos que a escala real do XAUUSD M15.
Mesmo relaxando ao máximo, ocupação teto ≈5% das barras (ranges reais são
raros por construção — linhas só existem quando os 2 últimos pivôs convergem).

**Ação (passo 1b):** thresholds expostos p/ sweep, não hardcoded (precedente
D45): `precompute_phases`/`WyckoffPhaseCtx`/`build_gate_contexts` ganham
`min_touches`/`range_atr_mult`/`flat_atr_mult`/`tol_atr_mult` + CLI
`--wyckoff-{flat,tol,min-touches,range}` no `sweep_gates` (defaults =
constantes, retro-compatíveis; teste novo `test_wyckoff_thresholds_threaded_and_defaults_preserved`;
suíte **374 passed**).

### Limitações registradas
- **Janela recorte:** teste rodou só 2026+ (dataset completo vai de
  2025-07-18). Recortes anteriores (2025-10→12) deram também só UNKNOWN.
- **Performance:** `precompute_phases` = 171s p/ 22.9k barras (window=300);
  `build_gate_contexts` com wyckoff = ~110s por run (re-precompute; baseline
  16s). Precisa cache/incremental antes de virar default.
- **Série sintética passa, real não:** o fixture `_accumulation_m15()` dos
  testes unitários dispara ACCUMULATION→MARKUP, mas o padrão equivalente não
  aparece com os thresholds atuais no XAUUSD M15 real → thresholds
  calibráveis (RANGE_ATR_MULT, min_touches, SC_RANGE_MULT, VOL_SPIKE_MULT).

## 3. Qualidade das marcações (pedido do usuário)

- **Feito e ruim:** `VisionMap/output/wyckoff_accum_test.png` — série
  sintética, 1 chart, usuário rejeitou ("bosta") em comparação com
  `magic/magicboom/new/backtest/`.
- **Referência de qualidade (boom_vision):** 115 charts por-trade
  (`trade_XXX_data_TIME_L/S_calibra|valida_R±X.XX.png`) + grids
  (`setup_grid_P*.png`, `trade_grid_P*.png`), split calibra/valida, R por
  trade, dataset real. **É esse o padrão a replicar.**
- **Parcial:** `VisionMap/output/wyckoff_backtest/summary_equity.png`
  (equity curva BASE vs +wyckoff_accum — idênticas, como esperado);
  charts por-trade bloqueados/kept **não gerados** (0 eventos p/ plotar,
  porque detector = UNKNOWN).

## 4. Contexto: o que já existia (para não re-fazer)

- **boom_vision (acumulação→fake→expansão):** `Docs/status/ANALISE-BOOM-VISION-20261221.md`
  — sinal fraco borderline, backtest honesto **FALHOU** (PF 1.04 valida,
  n 115<150). Não é gate.
- **Wyckoff no BOOM (MQL5):** gate L2' `InpStructureGate` já existe em
  `MQL5/Engines/BoomStrategyEngine.mqh` (skip ACC/DIST) com testes
  sintéticos em `PythonAI/tests/test_structure_context.py`. O do VisionMap
  é o espelho para o pipeline de gates R1.
- **Gates atuais VisionMap:** KEEP = `ma_cross,ltf` (D36). `liq_sweep`
  INCONC (SMC não entra).

## 5. Próximos passos (retomar aqui)

1. ~~**Calibrar o detector p/ dado real**~~ **CONCLUÍDO 2026-12-23** —
   diagnóstico §2.1: gargalo = `flat 0,02` (p50 real 0,109) + `tol 0,25/minT 2`
   (não faixa, não eventos); thresholds expostos via CLI `--wyckoff-*`
   (suíte 374 passed).
1b. ~~**Sweep da grade pré-registrada G1–G3**~~ **CONCLUÍDO 2026-12-23
   (G1+G2+G3+contingência G4; veredito D52):**
   - **C0 controle CONCLUÍDO:** `--gate ma_cross,ltf` → baseline pura
      209/1.14/+19.46/21.62 vs gated **168/1.24/+26.47/24.05** = réplica
      exata do D36 (harness OK). Relatório
      `Docs/status/SWEEP-GATES-ma_cross_ltf_ctrl-20261223.md`.
   - **G1 CONCLUÍDO = KEEP parcial:** `flat 0.10 · tol 0.50 · minT 1 ·
      range 1.5` → gated **166 trades (−2 vs controle) · WR 35.5% · PF 1.26
      · netR +28.55 (+2.08 vs controle) · DD 21.97 (−2.08, melhor que
      controle) · expect 0.172**; 2 trades bloqueados eram líquidos
      negativos (~−2R somados). Relatório
      `Docs/status/SWEEP-GATES-ma_cross_ltf_wyckoff_accum_g1-20261223.md`.
   - **G2 CONCLUÍDO = KEEP, idêntico ao G1:** `flat 0.10 · tol 1.00 ·
      minT 1` → 166/35.5%/1.26/+28.55/21.97 (tol 0.50→1.00 sem efeito).
      Relatório `..._g2-20261223.md`.
   - **G3 CONCLUÍDO = KEEP, melhor variante:** `flat 0.20 · tol 1.00 ·
      minT 1` → **162 trades (−6 vs controle) · WR 35.8% · PF 1.27 ·
      netR +29.27 (+2.80) · DD 19.90 (−4.15) · expect 0.181**.
      Relatório `..._g3-20261223.md`.
   - **G4 contingência CONCLUÍDO = KEEP mas pior que G3:** todos os
      bloqueios <10 vs C0 dispararam a pré-registrada → `wyckoff_range`
      com params de G3 → 159/35.8%/1.27/+28.49/19.90. Relatório
      `SWEEP-GATES-ma_cross_ltf_wyckoff_range_g4-20261223.md`.
   - **VEREDITO = D52:** `wyckoff_accum` KEEP @ G3; utilizável sob
      pedido; default intacto; promoção a default condicionada a cache
      ctx + OOS + pedido.
2. **Cache/incremental do WyckoffCtx** (hoje ~110s/run; viável 1x/run
   compartilhado já que ctx é compartilhado — mas `build_gate_contexts`
   reconstrói; guardar no cache do `LiveFeatureService._gate_ctxs`).
   Obs. 2026-12-23: na janela completa (33691 barras, window=400) o
   precompute custa ~5,5 min/run — sweep de grades inteiras fica caro;
   cache/param único por run ajuda, mas 1 run = 1 precompute.
3. ~~**Repetir o teste com marcações no padrão boom_vision:** per-trade
   charts com fase Wyckoff sombreada, blocked vs kept, split calibra/valida,
   R por trade — só depois que detector acusar ACCUMULATION no real
   (**JÁ ACUSA** com params calibrados: G3 bloqueou 6 trades).~~
   **CONCLUÍDO 2026-12-23 (§7 executado; validação D13 §7.4 OK — falta
   só a conferência humana do usuário):** dump + render + grids em
   `VisionMap/output/wyckoff_charts_g3/` (169 `trade_*.png` =
   161 kept + 6 blocked + 1 cascade + 1 new; 6 `trade_grid_P*` +
   `blocked_grid` + `cascade_grid`; CSVs kept/blocked/cascade/new/pure
   + `wyckoff_phases_g3.csv`). Resultado da validação em §7.4 abaixo.
4. ~~**Decisão:** terminar G2/G3 (+G4 se contingência) → veredito →
   `DECISIONS.md` **D52**~~ **CONCLUÍDO 2026-12-23:** D52 escrito
   (KEEP, variante G3; reler FIM do DECISIONS feito antes de escrever)
   → eventual promoção a `DEFAULT_HEUR_GATES` segue **só com pedido**
   + cache ctx + OOS (§5.2).
5. Nada commitado; working tree com `VisionMap/python/wyckoff*.py`,
   `heur_gates.py`, `backtest_compare.py`, `sweep_gates.py`,
   `tests/test_wyckoff_gate.py`, `output/wyckoff_*` alterados/novos +
   `VisionMap/DECISIONS.md` (D52) + este handoff + `HEUR-GATES-20261217.md`
   (§9) alterados + relatórios novos `SWEEP-GATES-ma_cross_ltf_{ctrl,
   wyckoff_accum_g1,g2,g3,wyckoff_range_g4}-20261223.md` (untracked).

## 6. Reprodução

```
.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q   # 374 passed
# diagnostico (passo 1): %TEMP%\opencode\wyckoff_diag.py  (window=300, 168s)
# grade (janela completa, spread 0.20, ~5.5 min/run c/ wyckoff):
python -m VisionMap.python.sweep_gates --gate ma_cross,ltf --spread 0.20 \
  --report Docs/status/SWEEP-GATES-ma_cross_ltf_ctrl-20261223.md            # C0 feito
python -m VisionMap.python.sweep_gates --gate ma_cross,ltf,wyckoff_accum --spread 0.20 \
  --wyckoff-flat 0.10 --wyckoff-tol 0.50 --wyckoff-min-touches 1 \
  --report Docs/status/SWEEP-GATES-ma_cross_ltf_wyckoff_accum_g1-20261223.md  # G1 feito
# PENDENTE G2/G3:  (TODOS FEITOS 2026-12-23 → D52)
python -m VisionMap.python.sweep_gates --gate ma_cross,ltf,wyckoff_accum --spread 0.20 \
  --wyckoff-flat 0.10 --wyckoff-tol 1.00 --wyckoff-min-touches 1 \
  --report Docs/status/SWEEP-GATES-ma_cross_ltf_wyckoff_accum_g2-20261223.md      # G2 feito
python -m VisionMap.python.sweep_gates --gate ma_cross,ltf,wyckoff_accum --spread 0.20 \
  --wyckoff-flat 0.20 --wyckoff-tol 1.00 --wyckoff-min-touches 1 \
  --report Docs/status/SWEEP-GATES-ma_cross_ltf_wyckoff_accum_g3-20261223.md      # G3 feito
# contingência G4 (disparou: bloqueios todos <10 vs C0):
python -m VisionMap.python.sweep_gates --gate ma_cross,ltf,wyckoff_range --spread 0.20 \
  --wyckoff-flat 0.20 --wyckoff-tol 1.00 --wyckoff-min-touches 1 \
  --report Docs/status/SWEEP-GATES-ma_cross_ltf_wyckoff_range_g4-20261223.md      # G4 feito
```

## 7. Plano detalhado — charts por-trade do gate (padrão `magic/magicboom/new/backtest/`)

> Item 3/§5.3. Pedido original do usuário: "mostrar teste com marcações de
> acumulação e boas entradas na saída" no **padrão de qualidade** de
> `magic/magicboom/new/backtest/` (§3) — o PNG sintético foi rejeitado.
> Pré-condição (detector acusar no real) **já cumprida**: G3 bloqueou 6
> trades. Criado 2026-12-23; executar na retomada.

### 7.1 Objetivo e escopo

- **Objetivo:** evidência VISUAL do KEEP D52 — (a) os 6 trades
  bloqueados pelo `wyckoff_accum` @ G3 estavam mesmo em zona de
  acumulação (faz sentido bloquear); (b) os 162 kept não perderam
  qualidade; (c) o usuário audita as marcações (pedido §3).
- **Saída:** `VisionMap/output/wyckoff_charts_g3/` (dir. novo, minha
  stream). **NÃO escrever em `magic/**`** (dir. da stream B — lá é só
  leitura/referência; escrita em dir alheio exige `PEDIDO:` §1).
- **Escopo fora:** não muda gates/código de estratégia; script novo de
  render é ferramenta (minha stream), sem tocar em default/vivo/EA.

### 7.2 Padrão de referência (o que replicar)

De `magic/magicboom/new/backtest/` (131 arquivos, gerados em 21/12 por
`%TEMP%\opencode\boom_vision_backtest_png.py` — temp é efêmero, copiar a
lógica para o script estável):

| Elemento | Referência boom_vision | Adaptação Wyckoff |
|---|---|---|
| 1 PNG por trade | `trade_001_20250722_0655_LONG_calibra_R+1.39.png` | `trade_001_YYYYMMDD_HHMM_LONG\|SHORT_kept\|blocked_R±X.XX.png` |
| Zoom | caixa → sweep → entrada → SL/TP → saída, W=12 barras | idem (sinal R1 M15 → candles **M15**; fase também é M15) |
| Tag | `calibra` / `valida` (split temporal do estudo) | `kept` / `blocked` (gated vs controle C0) |
| R no nome | `R+1.39` | idem (`r_net` do harness, custos 0.20) |
| Grids | `setup_grid_P1..12.png`, `trade_grid_P*.png` (montagem 6×5) | `trade_grid_P*.png` (162 kept) + `blocked_grid.png` (6, zoom maior) |
| Fonte de dados | CSV de trades + `dataset/XAUUSD_M5.csv` | CSVs do passo 1 + `dataset/XAUUSD_M15.csv` |
| **Novo** | — | **sombreamento da fase Wyckoff** (ACCUMULATION = fundo saliente) + fase anotada no título na barra de entrada |

### 7.3 Passos (ordem exata)

1. **Dump dos trades** — script novo estável
   `VisionMap/python/wyckoff_charts.py` (fase `--dump`; reutilizável):
   - roda no MESMO harness do sweep (spread 0.20, janela completa
     33691 barras, zonemap default, exit hmin/p50, warmup 850):
     a) baseline pura (esperado 209), b) C0 `ma_cross,ltf` (168),
     c) G3 `+wyckoff_accum` **flat 0.20 · tol 1.00 · minT 1 · range 1.5**
     (162) — **1 único precompute** do ctx wyckoff compartilhado nos 3
     (mesmo mecanismo do `sweep_gates`);
   - chave do trade = `(entry_bar, direction)`; assert de subconjunto do
     harness garante G3 ⊆ C0; blocked = C0 − G3 (esperado **6**);
   - dump em `VisionMap/output/wyckoff_charts_g3/`:
     `kept.csv` (162), `blocked.csv` (6), `pure.csv` (209, referência) —
     colunas: `entry_bar, entry_time, exit_bar, exit_time, direction,
     entry, sl, tp, exit_price, r, r_net, reason, zone_id`;
   - custo: ~6–7 min (1 precompute + 3 simulações) → se >10 min, aviso
     `TREINO:` no `dica.txt` antes (§7.1).
2. **Fases (1×, cacheadas):** `precompute_phases(m15, m5, window=400,
   flat=0.20, tol=1.00, min_touches=1, range=1.5)` — params **G3
   exatos** do sweep (não default) → gravar
   `wyckoff_phases_g3.csv` (barra → fase) p/ reuso sem recompute.
3. **Render** (adaptar `boom_vision_backtest_png.py`, matplotlib Agg no
   venv — já usado para os charts boom):
   - 168 PNGs (162 kept + 6 blocked) + grids;
   - por trade: candles M15 ±W, caixa do setup, seta de entrada, linhas
     SL/TP tracejadas, marca de saída, **fundo = fase Wyckoff** na janela
     (ACCUM destacada), título `#NNN data dir tag R±X.XX fase=...`;
   - blocked: mesmo desenho do sinal C0 (entry/sl/tp existiam no
     controle) + selo `BLOCKED` — é o trade que o gate cortou.
4. **Validação (lição D13 — nunca declarar pronto sem checar TODOS os
   elementos):**
   - contagem: 168/168 PNGs + grids presentes;
   - checklist por imagem (candles, seta, SL/TP, saída, R no nome,
     sombreado de fase, legenda) em ≥3 kept aleatórios + **os 6 blocked
     completos**;
   - fase sem lookahead (mesma replay causal do teste no-lookahead);
   - conferir 3 nomes de arquivo batendo com o CSV.
5. **Docs:** marcar item 3/§5.3 ~~pendente~~ **FEITO** + anexar 1–2
   miniaturas referenciadas no handoff; linha no `dica.txt`; README CEO
   atualizado. **Nada commitado** (commit só com pedido — stage seria:
   script + handoff + dica + README; PNGs só se o usuário pedir).

### 7.4 Critério de aceite — VALIDAÇÃO D13 FEITA 2026-12-23

- [x] `VisionMap/output/wyckoff_charts_g3/` com `trade_*.png` no padrão
      de nome + grids: **169 imagens de trade** (161 kept + 6 blocked +
      1 cascade + 1 new) + 6 `trade_grid_P*.png` + `blocked_grid.png` +
      `cascade_grid.png`. **Desvio do plano (honesto):** o plano previa
      168 = 162 kept + 6 blocked, mas a tag sai da lógica do gate
      (§7.3.1): `cascade` = sumiu do C0 por reentrada em vaga (1),
      `new` = só existe no G3 (1) → C0 168 = 161+6+1, G3 162 = 161+1.
      **169/169 nomes batem com os CSVs** (checagem programa-a-programa
      das 4 tags, `nnn`+data+hora+dir+tag+R).
- [x] todos os elementos do §7.2 visíveis e legíveis: checklist visual
      em **≥3 kept aleatórios** (`#010`, `#019`, `#108`) + **os 6
      blocked completos** (`#031`, `#106`, `#135`, `#147`, `#148`,
      `#156`) — em todas: candles M15, seta ENTRADA, SL/TP tracejadas
      com preço, marca de × de SAÍDA, R no título, zona+level,
      sombreado da fase (banda ACCUM) e legenda `fase=…` + `custos 0.20`.
- [x] os 6 blocked identificados com selo **BLOCKED** e fase na entrada
      = **ACCUMULATION** nos 6/6 (título + banda âmbar) — KEEP visual
      de D52 **não enfraquece**; nota: `#031` é o único blocked com
      R positivo (+2.40, tp) — 5 de 6 blocked eram SL (~−1R), coerente
      com "os 6 bloqueados somavam ~−2.8R".
- [x] fase sem lookahead: fases vêm de `wyckoff_phases_g3.csv`
      (precompute G3 = replay causal M15≤i, mesmo caminho do teste
      no-lookahead §1); kept sem banda = `fase=UNKNOWN` (detector só
      acusa ACCUM na entrada quando confirmou).
- [x] conferência de 3 nomes vs CSV (itens 1) — OK.
- [ ] **conferência humana do usuário** (pedido original §3) —
      **PENDENTE: usuário olhar as imagens** (sugestão: começar pelo
      `blocked_grid.png` + `trade_grid_P1.png`) antes de fechar a
      pendência.

### 7.5 Riscos / decisões já tomadas

- **M15 p/ candles** (não M5 como boom_vision): o sinal R1 e a fase
  Wyckoff são M15; zoom M5 só se o usuário pedir mais detalhe (fase
  inalterada, re-render barato).
- **Temp script efêmero:** `boom_vision_backtest_png.py` ainda está em
  `%TEMP%\opencode\` (21/12) — usar como referência, mas a lógica vai
  para `wyckoff_charts.py` estável (não depender de temp).
- **matplotlib no venv:** já usado nos charts boom (aviso registrado
  2026-12-21) — ok.
- **Custo:** ~6–7 min no dump (1 precompute); render ~1–2 min (168
  figuras). Não é teste pesado de backtest, mas se somar a outro >10
  min, avisar no `dica.txt`.
- **Reprodutibilidade:** params G3 congelados aqui; se o usuário pedir
  charts de G1/G4, é só trocar o dump (mesmo render).

## 8. OOS dos KEEP sob pedido + cache do `WyckoffCtx` — 2026-12-28

> Executa os pré-requisitos (a) cache ctx e (b) validação OOS de D52
> (§5.2); veredito dos demais KEEP sob pedido (D44/D49) junto.
> Análise §4.1 e critério congelado ANTES dos runs em `dica.txt`.
> Nada promovido a `DEFAULT_HEUR_GATES` (segue `ma_cross,ltf`, D36).

### 8.1 Protocolo OOS (proxy temporal)

- Mesmo harness/simulador/custos (`spread=0.20`), `zonemap_ref.json`
  (25/11 → 20/12/26), janela completa `dataset/XAUUSD_M15.csv`
  (33.691 barras, `warmup=850`) com sinais calculados na janela FULL e
  **fatiados por `entry_bar >= split`** (preserva warmup; etiquetas
  causais intactas; gated ⊆ pure assegurado por assert).
- Critério congelado (`sweep_gates.evaluate_gate:72`): `n >= 50`,
  `netR >= base`, `PF >= base`, `maxDD <= 1.2 × base`.
- Cortes: `FULL`, `split_1201` (entradas ≥ 01/12), `split_1208`
  (entradas ≥ 08/12). Limitação honesta: thresholds calibrados no
  período completo → proxy temporal, não OOS puro (novo zonemap +
  período fora do mapa necessário para OOS estrito).
- Log integral: `%TEMP%\opencode\oos_keep\oos_split_full.log`.

| Comparação | FULL | split_1201 | split_1208 |
|---|---|---|---|
| `C0 ma_cross,ltf` vs R1 pura | KEEP (209/1.14/+19.46 → 168/1.24/+26.47) | KEEP (172/1.02/+1.92) | KEEP (102/1.05/+3.35) |
| `wyckoff_accum@G3` vs C0 | **KEEP** 162/1.27/+29.27/19.90 | **KEEP** 137/1.14/+12.70/19.90 | **KEEP** 83/1.04/+2.17/19.90 |
| `diag_reject@0.95` vs R1 pura | KEEP 216/1.23/+33.76/16.08 | KEEP 179/1.09/+11.42/16.08 | KEEP 109/1.18/+13.30/14.95 |
| `diag_reject@0.95` empilhado em C0 | DROP 162/1.17/+18.34/21.21 | DROP 137/1.02/+1.77 | DROP 85/0.91/-5.86 |
| `rsi_div@48` vs R1 pura | KEEP 142/1.29/+27.47/12.53 | KEEP 119/1.26/+20.53 | **DROP** 70/0.97/-1.42 (PF 0.97 < 1.05) |
| `rsi_div@48` empilhado em C0 | DROP 89/1.08/+4.89/17.14 | DROP 81/0.92/-4.88 | DROP 55/0.73/-11.43 |

**Conclusão:** nenhum dos 3 entra no default. `wyckoff_accum@G3` é o
único que sobrevive em todas as fatias **sobre C0** (+2,80/+2,80/+5,18
netR e −4,15 maxDD constantes); segue **utilizável sob pedido** (D52)
com o pré-requisito de cache agora satisfeito. `diag_reject@0.95`
confirma D44 vs R1 pura mas é redundante/prejudicial com D36 (coerente
D47). `rsi_div@48` falha na fatia mais recente e empilhado em C0.

### 8.2 Cache do `WyckoffCtx` (pré-requisito D52(a))

- `heur_gates.build_gate_contexts` ganha `ctx_cache: dict | None = None`:
  chave = `(len, index[0], index[-1], close[-1])` de m15 e m5 + os 4
  thresholds `wyckoff_*`; hit reusa o mesmo `WyckoffPhaseCtx` (compartilha
  `phases`); `None` = comportamento anterior. Sem estado global.
- `sweep_gates.main` cria `ctx_cache` por run (compartilha entre os runs
  da grade `--calibrate`). `LiveFeatureService._r1_gate_contexts` já
  cacheava por `(cache_key, symbol)` — inalterado.
- Testes novos em `test_wyckoff_gate.py`: reuse (mesmo objeto, 1 chamada,
  fases idênticas ao `precompute_phases`) e invalidação por params/frame
  (2/3 chamadas, objetos distintos).
- **Prova real (33.691 barras, G3):** 1ª chamada **121,88 s**, 2ª
  **0,008 s**, mesmo objeto, 33.691 fases → viabiliza sweeps de grade
  completos (antes ~5,5 min por config).
- Suítes: VisionMap **409 passed**, PythonAI **375 passed / 1 skipped**.
