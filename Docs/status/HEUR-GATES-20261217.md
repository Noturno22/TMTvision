# HEUR-GATES — Tabela acumulada de vereditos (B-heur · gates de confluência)

> Protocolo e definições: `HANDOFF-HEUR-GATES-2026-12-17.md` +
> `VisionMap/DECISIONS.md` **D24**. 1 gate por vez: implementar → suíte
> verde → `sweep_gates.py --gate X --spread 0.20` → KEEP/DROP aqui →
> próximo. Gate = filtro AND sobre a R1 (baseline intacta; nunca troca
> de lado). Causalidade + no-look-ahead + subconjunto exigidos antes do
> backtest (checklist §7 do handoff).

## Baseline (comparação, MESMO run/harness, spread 0.20)

| Métrica | R1 pura |
|---|---|
| N trades | 169 |
| Win rate | 33.1% |
| PF (R) | 1.21 |
| netR (líquido) | +24.22 |
| Max drawdown (R) | 21.83 |

- Reproduz exatamente `BACKTEST-COMPARE-ZONEMAP-20261217.md` (B-heur:
  169 / PF 1.21 / +24.22 / maxDD 21.83).
- Período: 2025-07-18 → 2026-12-15 (33346 barras M15), warmup 850.
- Nota: o run "completo" do handoff (3889 trades) era do estado anterior
  com `grid_auto`; o working tree atual removeu essa fonte
  (`zone_sources.py`) → full == zonemap-only. Avaliação feita no run
  full = recorte zonemap (cobre o fim da amostra, D6).
- **Baseline do gate 7 (`ltf`, 15:54Z) = 177 / PF 1.08 / +9.44 /
  maxDD 21.49** — diferente das gates 1–6 porque o commit `dfbde33`
  (14:48Z, fix pandas 3 em `zone_sources._ts_ns`: matava as diagonais
  do zonemap no filtro `max_dist_atr`) entrou DEPOIS do sweep do
  `ma_cross` (13:07Z) e ANTES do `ltf`. Comparação do gate 7 é
  interna ao mesmo run (ambos os lados no mesmo harness — protocolo
  §2 intacto); os vereditos das gates 1–6 seguem válidos em sua
  baseline.

## Vereditos

| # | Gate | Status | N trades | PF | netR | Evidência |
|---|---|---|---|---|---|---|
| 1 | `liq_sweep` | **DROP** | 42 (default, inconclusivo) → grade conclusiva 52–61 | 0.58–0.83 | −1.58 a −19.13 | `SWEEP-GATES-liq_sweep-20261218.md`, `SWEEP-GATES-liq_sweep-CALIB-20261218.md` |
| 2 | `sr_strength` | **DROP** | 60 | 0.70 | −14.26 | `SWEEP-GATES-sr_strength-20261218.md` |
| 3 | `ote` | **DROP** (fecha INCONC; D45+D46) | 59 (grade G1) | 0.98 | −0.71 | `SWEEP-GATES-ote-20261218.md` (INCONC) + `SWEEP-GATES-ote_g1_band050-20261221.md` (**D46**) |
| 4 | `ob_fvg` | **DROP** | 135 | 1.13 | +11.94 | `SWEEP-GATES-ob_fvg-20261218.md` |
| 5 | `rsi_div` | **KEEP @age=48 (fecha INCONC; D48+D49)** | 142 (grade G1; default 42 inconc) | 1.29 | +27.47 | `SWEEP-GATES-rsi_div-20261218.md` (INCONC, D27) + `SWEEP-GATES-rsi_div_g1_age48-20261221.md` (**D49**) |
| 6 | `ma_cross` | **KEEP** | 131 | 1.29 | +25.45 | `SWEEP-GATES-ma_cross-20261218.md` |
| 7 | `ltf` | **KEEP** | 173 | 1.09 | +10.46 | `SWEEP-GATES-ltf-20261218.md` |
| 8 | `diag_reject` | **KEEP @0.95 (grade alta; default 0.5 inerte = D43)** | 1040 (M5) / 216 (M15) | 1.07 (M5) / 1.23 (M15) | +60.70 (M5) / +33.76 (M15) | `SWEEP-GATES-diag_reject_{p50,p65,p80,m15_p80}-20261221.md` (D43) + `{p90,p95,m15_p95}-20261221.md` (**D44**) |
| 9 | `wyckoff_accum` | **KEEP @G3 flat0.20/tol1.00/minT1 (D52)** | 162 (combo `ma_cross,ltf,wyckoff_accum`) | 1.27 | +29.27 | `SWEEP-GATES-ma_cross_ltf_{ctrl,wyckoff_accum_g1,g2,g3,wyckoff_range_g4}-20261223.md` (**D52**) |

## Detalhe por gate avaliado

### 1. `liq_sweep` — DROP (2026-12-18)

- Default (janela=3, sep=0.5): n=42 < 50 → **inconclusivo**; §8 mandou
  calibrar (janela 2–6 × sep {0.5, 0.25}) ANTES de concluir.
- Grade (10 configs, mesma baseline): 6 conclusivas (n ≥ 50) — **todas
  DROP** (PF 0.60–0.83 vs 1.21; netR −1.58 a −19.13). As inconclusivas
  também estão abaixo da baseline em PF/netR.
- Escolha da conclusiva mais conservadora: janela=4, sep=0.25
  (n=52, PF 0.60, netR −16.93) → DROP. Veredito robusto: nenhuma
  configuração se aproxima do KEEP.
- Sinal diagnóstico: o gate mantém 42–61 dos 169 trades e os mantidos
  são piores que a média da R1 — sweep de pivot 2-2 a favor não separa
  lucrativos nesta amostra.

### 2. `sr_strength` — DROP (2026-12-18)

- Definição mínima (D24): `touch_count_200 ≥ 3` ∧
  `touch_rejected_before ≥ 0.5` ∧ `touch_broken_before ≤ 0.25`.
- n=60 ≥ 50 (conclusivo) mas netR −14.26 < +24.22 e PF 0.70 < 1.21 →
  DROP direto, sem calibração sancionada para este gate.
- Sinal diagnóstico: zonas "fortes" retro-causais concentram perdas —
  toques muitos + rejeitados = zona em range testada demais.

### 3. `ote` — DROP (2026-12-21; era INCONCLUSIVO em 2026-12-18)

- Definição mínima (D25, registrada ANTES do código): banda OTE
  `r ∈ [0.618, 0.79]` da perna fractal 2-2 mais recente confirmada
  (`pos+2 ≤ i`) a favor do sinal; perna ≥ 1.0·ATR[i].
- Default (spread 0.20, MESMO harness): **n=27 < 50 → INCONCLUSIVO**
  (não é DROP — §2). Números do run: PF 0.59 vs 1.21, netR −8.90 vs
  +24.22, maxDD 10.04, WR 22.2% — ruins, mas n < 50 impede concluir.
- Diagnóstico: 591 sinais R1 → 51 passam a banda → 27 trades após
  simulate. Gargalo = banda (504 sinais fora; 36 perna < 1·ATR).
  Bandas mais largas dariam ~95 (`[0.5,0.79]`) a ~108 (`[0.5,0.886]`)
  sinais — na borda de 50 trades, conclusivo só no melhor caso.
- Decisão (usuário, 2026-12-18): **registrar INCONCLUSIVO e seguir ao
  gate 4 sem calibrar** — ciclo do handoff (sweep → registro → próximo),
  harness só calibra `liq_sweep` (§8) e D25 não sanou faixa calibrável.
  Se no fim dos 7 gates o `ote` ainda importar, retomar com grade
  banda × perna mínima (amendar D25 antes).
- **UPDATE 2026-12-21 (D45 grade pré-registrada → D46 veredito):**
  grade banda × perna rodada com o CLI novo `--ote-band/--ote-leg`
  (parâmetros do `OteCtx` expostos em `build_gate_contexts`; suíte 365
  verde). Run G1 = config mais conservadora (`[0.50, 0.79]`, perna
  1.0×ATR) foi **conclusivo n=59 ≥ 50 → regra D45 parou aqui** (G2/G3
  não rodados): **PF 0.98 < 1.14, netR −0.71 < +19.46 → DROP** (maxDD
  18.62 até melhorou; WR 30.5%). Alargar 0.618→0.50 quase não muda o
  filtro (27→59 trades) e o acrescimo é abaixo da baseline — a banda
  OTE clássica não separa lucrativos. Evidência:
  `SWEEP-GATES-ote_g1_band050-20261221.md`. **Gate 3 fechado: DROP.**

### 4. `ob_fvg` — DROP (2026-12-18)

- Definição mínima (D26, registrada ANTES do código — protocolo do D25):
  **FVG** (3ª barra `k+2 ≤ i`, idade ≤ 48 barras) **ou** envelope do
  **último pivô 2-2 confirmado** do lado (`pos+2 ≤ i` + close de volta),
  a ≤ 0.25·ATR[i] de `level`, direção a favor. Port fiel de
  `aurum/structure.py::find_fvgs:97-127` + `boom/confluence.py::_ob_zone:84-103`.
- Default (spread 0.20, MESMO harness): **n=135 ≥ 50 → conclusivo**.
  netR +11.94 < +24.22, PF 1.13 < 1.21, maxDD 26.93 > 1.2×21.83=26.20 →
  **DROP** em todos os critérios de KEEP (nenhum passou).
- Sinal diagnóstico: o gate mantém 135/169 trades (80%) — aperta pouco;
  os 34 descartados eram acima da média da R1 e os mantidos rendem
  menos. OB/FVG a favor da linha do mapa não separa lucrativos aqui.
- Sem calibração sancionada (só `liq_sweep` tem grade §8; default já é
  conclusivo).

### 5. `rsi_div` — KEEP @age=48 (fecha INCONC; D48+D49, 2026-12-21)

- Definição mínima (D27, registrada ANTES do código — §8 do handoff):
  port do RSI-14 Wilder de `boom/decision.py::rsi:18-41`
  (`heur_gates.rsi_series`, paridade testada) + divergência estrita no
  **par dos dois pivôs 2-2 mais recentes do lado** (ambos `pos+2 ≤ i`,
  RSI real `pos ≥ 14`): LONG = fundo de preço mais baixo ∧ fundo de RSI
  mais alto; SHORT espelhado. `zone`/`level` ignorados.
- Default (spread 0.20, MESMO harness): **n=42 < 50 → INCONCLUSIVO**
  (não é DROP — §2). Números do run: PF 1.87 vs 1.21, netR +21.26 vs
  +24.22, maxDD 6.58 vs 21.83, WR 42.9% vs 33.1%.
- Diagnóstico: a div estrita segura 42/169 trades (25%) — qualidade
  dos mantidos é alta (PF e maxDD muito melhores), mas o netR fica
  2.96R abaixo da baseline; **mesmo com n ≥ 50 o KEEP reprovaria no
  netR**. Gargalo = exigir divergência no par mais recente (par
  divergente antigo não vale).
- ~~Sem calibração sancionada (só `liq_sweep` tem grade §8; D27 não
  congelou parâmetro calibrável — como o D25). Se ao fim dos 7 gates
  este gate importar: amend em D27 (parâmetro + grade) antes de rerodar.~~
- **UPDATE 2026-12-21 (D48 grade → D49): KEEP com `age_bars=48`.** O
  gatilho do §8 disparou (7 gates fim + pedido do usuário). Grade de
  janela de idade do par pré-registrada em **D48** (48/96/192 barras,
  regra anti-cherry-picking do D45: para na 1ª conclusiva n ≥ 50). Run
  **G1 (48 barras = 12h) já CONCLUSIVO n=142** → G2/G3 não rodados:
  PF 1.29 ≥ 1.14, netR **+27.47** ≥ +19.46, maxDD 12.53 ≤ 25.94 (1.2×),
  WR 35.2% vs 33.0% = **KEEP em todos os critérios D24** (baseline do
  run: 209 / 1.14 / +19.46 / 21.62, 33.691 barras). Relatório:
  `SWEEP-GATES-rsi_div_g1_age48-20261221.md`. Escopo: gate utilizável
  **SOB PEDIDO** (`--gate rsi_div --rsi-age 48`), `DEFAULT_HEUR_GATES`
  segue `("ma_cross","ltf")` (D36); combo `ma_cross,ltf,rsi_div` não
  testado (só com pedido — precedente D47). Código: `RsiDivCtx(age_bars)`
  + `build_gate_contexts(rsi_age_bars)` + CLI `--rsi-age`.

### 6. `ma_cross` — KEEP (2026-12-18)

- Definição mínima (D28, registrada ANTES do código — protocolo do
  D25–D27; precedência do "ou" confirmada pelo usuário): **(A)**
  `ema9_21_state[i] == direction` ∧ cruzamento fresco (última mudança
  de estado em `[i−K+1, i]`, K=6) **OU (B)** `h1_bias[i] == direction`
  (último H1 fechado ≤ fecho da M15; neutro não passa). Sem port
  externo — ambos os campos já são do VisionMap. `zone`/`level`
  ignorados.
- Default (spread 0.20, MESMO harness): **n=131 ≥ 50 → conclusivo**.
  Números do run: PF 1.29 ≥ 1.21, netR +25.45 ≥ +24.22, maxDD 11.73
  ≤ 26.20 (1.2× baseline), WR 35.1% vs 33.1% → **KEEP em todos os
  critérios de KEEP** (netR +1.23R acima, maxDD quase −47%).
- Sinal diagnóstico: o gate mantém 131/169 trades (78%) e descarta 38
  que arrastavam o DD — o cruzamento MA a favor (fresco ou via h1_bias)
  separa positivamente nesta amostra.
- Default já conclusivo → nenhuma calibração necessária; K=6 congelado
  no D28 (calibrável 1–6 se algum dia importar).

### 7. `ltf` — KEEP (2026-12-18)

- Definição mínima (D29, registrada ANTES do código — protocolo do
  D25–D28): **último candle M5 fechado** (`time+5min ≤ m15_close`,
  paridade do mapeamento causal de `_map_h1_bias`) mapeado para a barra
  M15 i, a favor via **(A) `close_m5` vs EMA9 das closes M5**
  (`market_data.ema`, estrito) **OU (B) barra de reação M5** (espelho do
  `_reaction`: piercing + fecho de volta em `level`, tol
  `0.25·ATR15[i]`). Sem M5 fechado ou sem dataset → gate fechado
  (precedente "sem H1" do D28). `LtfCtx` em `heur_gates.py` (mapeamento +
  EMA pré-computados 1× por run; reação vendorada — D15, sem import
  circular de `backtest_compare`).
- Default (spread 0.20, MESMO harness; baseline 177 — ver nota da
  baseline acima): **n=173 ≥ 50 → conclusivo**. Números do run: PF 1.09
  ≥ 1.08, netR +10.46 ≥ +9.44, maxDD 20.47 ≤ 25.79 (1.2× baseline),
  WR 32.9% vs 32.8% → **KEEP em todos os critérios de KEEP**.
- Sinal diagnóstico: o gate mantém 173/177 trades (97.7%) e descarta
  só 4 — mas esses 4 puxavam o netR para baixo: descartá-los sobe
  +1.02R e corta ~1R do maxDD, com PF e WR levemente melhores. A
  direção do último M5 a favor é um filtro barato que não perde
  amostra.
- Testes: 11 novos em `test_heur_gates.py` (mapeamento só por
  fechamento, EMA +/−/estrito, reação +/−/tol, sem dataset, entradas
  inválidas, factory/registry, subconjunto R1) + spike **M5-futuro**
  dedicado `test_future_m5_spike_does_not_change_ltf_gate` em
  `test_no_lookahead.py` (suíte 214 passed).
- Default já conclusivo → nenhuma calibração; sem parâmetro
  calibrável congelado (EMA span 9 e tol 0.25·ATR são fixos do §5/D29).

### 8. `diag_reject` — NAO PROMOVER (grade baixa) → **KEEP @0.95** (2026-12-21, ver D44 no fim)

- **Fora do plano original dos 7** (gate pós-plano, D42/D43): domínio
  **M5** x `zonemap_bigmap`, baseline própria do run — **não comparar
  com a baseline M15 de 169** desta tabela.
- Definição mínima (D42, ANTES do código): horizontais passam; diagonal
  passa se `P(REJECT) >= diag_reject_min` na barra fechada; sem score →
  bloqueada (fail-closed); score injetado do `zone_model_v2` (D15).
  Grade {0.5, 0.65, 0.8} + run M15 @0.80.
- Sweeps (4 runs, criterio D24, spread 0.20): **gated == baseline
  IDENTICO** em todos — M5 1200 / PF 1.04 / +39.01 (3 níveis, scores
  47388) e M15 660 / 1.12 / +63.97. **0 bloqueios.**
- Diagnóstico fechado (D43): o gate **não é inerte por construção** —
  915/2421 sinais R1 são diagonais com cobertura 915/915 nos scores; a
  causa é o modelo: **P(REJECT) nessas diagonais ∈ [0.824, 0.964],
  p50 0.951** → todos passam em todos os limiares. O "KEEP" impresso
  nos relatórios é **trivial** (critério de igualdade — gate inerte
  passa por construção), não é evidência de filtro.
- Veredito: **NAO PROMOVER** (`DECISIONS.md` **D43**). Alternativas
  registradas e NÃO adotadas: grade > 0.824 (0.95 bloquearia ~metade;
  exige novo sweep + pedido) ou DROP por não-discriminar. Código
  (`DiagRejectCtx` + CLI) fica como ferramenta, wiring só após KEEP
  real + pedido (escopo FORA da Fase 2 do D42).

**UPDATE 2026-12-21 (grade ALTA, pedido do usuário → D44): KEEP.**
Grade {0.90, 0.95} acima da saturação 0.824 filtra de verdade, mesmo
harness/spread 0.20:
- M5 bigmap @0.90: 1157 trades (43 bloqueados), PF 1.06, netR **+62.73**
  (baseline +39.01), maxDD 72.25 → `..._p90-20261221.md`;
- M5 bigmap @0.95: 1040 (160 bloqueados), PF **1.07**, netR **+60.70**,
  maxDD **65.86 (caiu)**, expectativa 0.033 → 0.058 → `..._p95-20261221.md`;
- M15 @0.95 (domínio do modelo): 216, PF **1.23**, netR **+33.76**,
  maxDD 16.08 → `..._m15_p95-20261221.md` (N pode superar o baseline
  porque bloquear um sinal libera slot do max-open — subconjunto de
  sinais garantido pelo assert do harness).
- Sem ambiguidade M5×M15 (dois KEEP) → veredito direto, sem INCONC.
- **Limiar recomendado: 0.95** (melhor expectatura/maxDD no M5, único
  validado também no M15, p50 0.951 das diagonais). Veredito:
  **KEEP @0.95** — `DECISIONS.md` **D44**. Wiring no default/vivo/EA
  continua exigindo pedido do usuário (D42).

**UPDATE 2026-12-21 (combo sweep pedido → D47): wiring NÃO faz.**
Pedido do usuário "combo sweep → wiring" rodou `ma_cross,ltf,
diag_reject@0.95` no mesmo harness M15: **DROP** (netR +18.34 <
baseline +19.46; e pior que `ma_cross,ltf` sozinho em tudo —
168/1.24/+26.47 → 162/1.17/+18.34). `DEFAULT_HEUR_GATES` segue
`("ma_cross","ltf")`; `diag_reject` continua candidato ISOLADO sob
pedido (D44). Relatórios: `SWEEP-GATES-ma_cross_ltf-20261221-combo.md`
+ `SWEEP-GATES-ma_cross_ltf_diag_reject_p95-20261221.md`.

### 9. `wyckoff_accum` — **KEEP @G3** (2026-12-23, ver **D52**; fora do plano original dos 7, pós-plano como o `diag_reject`)

- **Domínio:** M15 `XAUUSD_M15` janela completa 2025-07-18 → 2026-12-20
  (33691 barras), spread 0.20, fonte all, **combo AND com o default**
  (`--gate ma_cross,ltf,wyckoff_accum`); baseline R1 pura do MESMO run =
  209 / 1.14 / +19.46 / 21.62; controle C0 (`ma_cross,ltf` sem wyckoff)
  = 168 / 1.24 / +26.47 / 24.05 (réplica exata do D36).
- **Ciclo completo:** detector estrito nunca acusou no real
  (`PHASE_COUNTS={UNKNOWN:22909}`) → diagnóstico (gargalo = `flat 0.02`
  vs p50 real 0,109 + `tol 0.25/minT 2` = 1,9%) → thresholds expostos
  via CLI `--wyckoff-*` (D45, suíte 374) → grade pré-registrada
  G1–G3 + contingência G4 → **D52 KEEP**.
- **Resultado (todos conclusivos e KEEP vs baseline pura):** G1
  (flat 0.10/tol 0.50) = 166/1.26/+28.55/21.97 (2 bloqueados ≈ −2R) ·
  G2 (flat 0.10/tol 1.00) = idêntico ao G1 · **G3 (flat 0.20/tol 1.00)
  = 162/1.27/+29.27/19.90 = vencedora** (6 bloqueados ≈ −2.8R, +2.80
  netR e −4.15 DD vs C0) · G4 `wyckoff_range` (contingência disparada,
  bloqueios todos <10) = 159/1.27/+28.49/19.90 (KEEP mas pior netR).
- **Fragilidades (D52):** efeito pequeno (2–6 trades de 168),
  in-sample única janela, thresholds calibrados no próprio dado →
  **OOS + cache ctx antes de qualquer promoção a default**.
- **Escopo:** utilizável **sob pedido** (`--gate ma_cross,ltf,wyckoff_accum
  --wyckoff-flat 0.20 --wyckoff-tol 1.00 --wyckoff-min-touches 1`);
  `DEFAULT_HEUR_GATES` segue `("ma_cross","ltf")` (D36).
  Código: `wyckoff.py`/`wyckoff_gate.py` + wiring (handoff
  `HANDOFF-WYCKOFF-VISIONMAP-20261223.md`).

## Checklist executado por gate (§7)

| Item | liq_sweep | sr_strength | ote | ob_fvg | rsi_div | ma_cross | ltf |
|---|---|---|---|---|---|---|---|
| Unit sintético +/− | ✅ `test_heur_gates.py` | ✅ | ✅ banda OTE +/−, confirmação `pos+2 ≤ i`, perna mínima, direção espelhada | ✅ FVG +/−, 3ª barra ≤ i, idade 48, envelope OB, close de volta ao pivô, escala ATR | ✅ div +/− (bull/bear/nodiv), par confirmado `pos+2 ≤ i`, guard RSI placeholder, sem pivô, paridade `rsi_series == decision.rsi` | ✅ cruze fresco +/− (borda K=6), stale, h1 sozinho (state oposto/morto), zona morta, bear espelhado, direção/índice inválidos | ✅ mapeamento só por fechamento (+ sem M5), EMA +/−/estrito, reação +/−/tol, sem dataset, entradas inválidas, bear espelhado |
| Causalidade (spike futuro) | ✅ `test_no_lookahead.py::test_future_spike_does_not_change_liq_sweep_gate` | ✅ (só usa `touch_*` retro-causais; subset coberto) | ✅ `test_no_lookahead.py::test_future_spike_does_not_change_ote_gate` | ✅ `test_no_lookahead.py::test_future_spike_does_not_change_ob_fvg_gate` | ✅ `test_no_lookahead.py::test_future_spike_does_not_change_rsi_div_gate` | ✅ `test_no_lookahead.py::test_future_spike_does_not_change_ma_cross_gate` | ✅ `test_no_lookahead.py::test_future_m5_spike_does_not_change_ltf_gate` (spike **M5-futuro** dedicado) |
| `pos+2 ≤ j ≤ i` | ✅ invariante em `find_sweep_events` | n/a | ✅ confirmação do pivô final em `OteCtx.ok` | ✅ 3ª barra do FVG (`k+2 ≤ i`) + confirmação do pivô OB em `ObFvgCtx.ok` | ✅ par de pivôs com `pos+2 ≤ i` em `RsiDivCtx.ok` | n/a (sem pivôs; frescor = última troca de estado ≤ i, pré-computada) | n/a (sem pivôs; causalidade = M5 só via fecho `time+5min ≤ m15_close`, pré-computado) |
| Subconjunto R1 | ✅ teste + assert no `sweep_gates.py` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ teste + assert no `sweep_gates.py` |
| Suíte verde | ✅ 132 passed | ✅ 132 passed | ✅ 141 passed (150 com testes de outras sessões) | ✅ 160 passed | ✅ 170 passed | ✅ 181 passed | ✅ 214 passed |
| Sweep com custos | ✅ | ✅ | ✅ (INCONC n=27 → grade D45 G1 conclusiva n=59 → **DROP**, D46) | ✅ (DROP, n=135 conclusivo) | ✅ (INCONC n=42 (D27) → grade D48 G1 age=48 conclusiva n=142 → **KEEP**, D49) | ✅ (KEEP, n=131 conclusivo) | ✅ (KEEP, n=173 conclusivo) |
| Veredito registrado | ✅ (D24 + este arquivo) | ✅ | ✅ (D25 + este arquivo) | ✅ (D26 + este arquivo) | ✅ (D27 + D48 + D49 + este arquivo) | ✅ (D28 + este arquivo) | ✅ (D29 + este arquivo) |

## Próxima ação

**Os 7 gates do plano estão avaliados** (ciclo completo §5 do handoff).
Placar final: 1 `liq_sweep` DROP · 2 `sr_strength` DROP · 3 `ote`
**DROP** (fecha INCONC; D45+D46, 2026-12-21) · 4 `ob_fvg` DROP ·
5 `rsi_div` **KEEP @age=48** (fecha INCONC; D48+D49, 2026-12-21) ·
6 `ma_cross` **KEEP** · 7 `ltf` **KEEP** — três gates sobreviveram
(`rsi_div` @age=48, `ma_cross`, `ltf`); default segue `ma_cross,ltf`
(D36), os demais sob pedido.

**Pós-plano:** 8 `diag_reject` **KEEP @0.95** isolado (D44; combo com
default DROP, D47) · 9 `wyckoff_accum` **KEEP @G3** (D52, 2026-12-23;
combo com default testado = o próprio KEEP; sob pedido, OOS+cache antes
de default).

**Fase 2 concluída (2026-12-19): sweep conjunto `ma_cross,ltf`.**
`sweep_gates --gate ma_cross,ltf --spread 0.20` (MESMO harness, baseline
R1 pura do mesmo run; relatório
`Docs/status/SWEEP-GATES-ma_cross_ltf-20261219.md`):

| Metrica | R1 pura | R1+ma_cross,ltf |
|---|---|---|
| N trades | 173 | 133 |
| PF (R) | 1.17 | 1.45 |
| netR | +19.58 | +37.29 |
| Max DD (R) | 19.51 | 8.95 |
| Win rate | 34.1% | 39.1% |

**KEEP em todos os critérios** (n ≥ 50, PF/netR ≥ baseline, maxDD ≤ 1.2×).
O AND não apertou demais: corta 40 trades e dobra o netR. Registrado em
`DECISIONS.md` **D36** + wiring: `DEFAULT_HEUR_GATES = ("ma_cross",
"ltf")` como default do `--heur-gate` no backtest e do sinal vivo
(`signal_r1`/`r1_signal` com contextos incrementais), paridade
backtest×vivo atualizada para rodar com os mesmos gates.

Próximos passos:
1. ~~Wiring dos KEEP na R1~~ — **feito (D36, 2026-12-19)**.
2. Pendências opcionais (só se os gates importarem no fim): grade
   banda × perna mínima com **D25** amendado (`ote`) — ~~pendente~~
   **FEITO 2026-12-21 (D45 grade → D46 DROP)** — e parâmetro + grade
   com **D27** amendado (`rsi_div`) — ~~segue pendente~~ **FEITO
   2026-12-21 (D48 grade → D49 KEEP @age=48; G1 n=142 conclusivo,
   G2/G3 não rodados)**.
3. Runs A/B pela GUI + auditoria humana 4.3 ficam com o usuário
   (PLANO-VISIONMAP-TUDO §marcos).
4. ~~Wiring do `diag_reject@0.95` no default~~ — sweep do combo
   `ma_cross,ltf,diag_reject@0.95` **DROP** (D47, 2026-12-21): default
   segue `("ma_cross","ltf")`; `diag_reject` isolado continua candidato
   sob pedido (D44).
5. `rsi_div` @age=48 = KEEP **sob pedido** (`--gate rsi_div --rsi-age
   48`); default não muda. Combo `ma_cross,ltf,rsi_div` não testado —
   sweep só com pedido (precedente D47).
