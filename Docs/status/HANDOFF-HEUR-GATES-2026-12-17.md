# HANDOFF — Evolução da B-heur (gates de confluência) — 2026-12-17

> Para continuar em outro sessão/chat. **STATUS 2026-12-18 (tarde):
> CICLO DOS 7 GATES CONCLUÍDO.** Vereditos: 1 `liq_sweep` **DROP** ·
> 2 `sr_strength` **DROP** · 3 `ote` **INCONCLUSIVO** (n=27) ·
> 4 `ob_fvg` **DROP** · 5 `rsi_div` **INCONCLUSIVO** (n=42) ·
> 6 `ma_cross` **KEEP** (n=131) · 7 `ltf` **KEEP** (n=173, PF 1.09,
> netR +10.46 — baseline do run 177 pelo fix `dfbde33`, ver nota em
> `HEUR-GATES`). Dois gates sobreviveram. Suíte VisionMap: **verde
> (214 passed** na última checagem — inclui testes de outras sessões;
> 11+1 são do `ltf`**). Artefatos:
> `heur_gates.py` (7 gates), `sweep_gates.py`,
> `tests/test_heur_gates.py`, spikes em `test_no_lookahead.py`,
> `--heur-gate`/`--m5` no `backtest_compare.py`, D24–D29 em
> `VisionMap/DECISIONS.md`, vereditos em `HEUR-GATES-20261217.md`,
> evidência `SWEEP-GATES-ltf-20261218.md`.
> **Próximo: wiring dos KEEP** (`ma_cross ∧ ltf` conjunto na R1) —
> ver "Próxima ação" de `HEUR-GATES-20261217.md`; pendências
> opcionais D25/D27 só se os gates importarem. O resto deste documento
> é o plano original congelado (§1–§10).
>
> **2026-12-19 (Fortuna/B): wiring medido — 4 braços no MESMO run**
> (33346 barras M15, spread 0.20, `--m5` carregado, subconjunto da R1
> verificado). Baseline R1 pura `177 / PF 1.08 / +9.44R / maxDD 21.49`;
> `ma_cross` `133 / 1.28 / +24.06 / 9.53`; `ltf`
> `173 / 1.09 / +10.46 / 20.47`; `ma_cross ∧ ltf`
> `129 / 1.35 / +28.47 / 7.47` (WR 38,0%) — **KEEP em todos os
> critérios de D24** contra a baseline fresca, inclusive n≥50. Suíte
> VisionMap 258 passed. Nada alterado em código, `DECISIONS.md` ou
> defaults: virar default exige decisão de produto registrada com
> número novo (§4.1 do `AGENTS.md`). Detalhe em `dica.txt` (2026-12-19
> 15:39).
>
> **2026-12-19 (Fortuna/B): teste MT5 do EA no tester** (designação
> pontual do usuário, exceção a `i.md`; sem ordens reais). Após 3
> tentativas abortadas (símbolo `XAUUSDm` inexistente, timeout inválido
> >1000 ms, `Expert=` com prefixo duplicado), o run 4 em `XAUUSDc`,
> M15, 25nov–19dez, modo 7, score mín. 0 completou: **253 trades,
> WR 50,59%, PF 1,58, lucro líquido +3 879,46 USD (+38,79% sobre
> 10 000), maxDD equity 6,16%, Sharpe 14,02**, 457 linhas `[AI]` sem
> `file_timeout`. Relatório: `quan5_fortuna_trades_r4.htm`. Para que o
> score respondesse em <1 s (limite da EA) a API foi subida com patch
> **apenas em memória** (`append_decision` no-op; drift desativado);
> nenhum arquivo do repo foi alterado por isso, `Config/dashboard_config.json`
> foi restaurado para os caminhos de Noturno. Isso é evidência de
> execução do tester, não veredito de gate nem mudança de default.
> Complementa: `HANDOFF-VISIONMAP-FASE2-2026-12-17.md`,
> `HANDOFF-VISIONMAP-FASE1-2026-12-17.md`, `VisionMap/PLAN-EVOLUCAO.md`.

## 1. Objetivo

Evoluir a **B-heur** (`B_heuristica`) no zonemap adicionando sinais de
confluência — **1 sinal por vez** — com disciplina de validação:

1. regra **causal** (só barra fechada);
2. **teste no-look-ahead** (spike futuro não muda passado);
3. **backtest com custos** (spread 0.20) antes de manter.

Frase-guia: acurácia não é lucro. Gate só fica se sobreviver a comparação
com custos contra a baseline R1 no **mesmo harness**.

## 2. Decisões congeladas (combinadas com o usuário)

| Item | Decisão |
|---|---|
| Semântica de cada sinal | **Filtro AND sobre a R1** — baseline R1 intacta; o gate só restringe (entra se R1 **E** gate passarem). Nunca substitui partes da R1 na primeira rodada. |
| Critério de KEEP (por gate) | Com **spread 0.20**: **netR ≥ baseline E PF ≥ baseline**, `n_trades ≥ 50` (senão marcado **inconclusivo**, não é DROP), maxDD não piora >20%. |
| Ordem dos sinais | **`liq_sweep` primeiro** (mestre, pedido do usuário) → `sr_strength` → `ote` → `ob_fvg` → `rsi_div` → `ma_cross` → `ltf`. |
| Protocolo | 1 gate por vez: implementar → suíte verde → backtest com custos → KEEP/DROP documentado → próximo. Acumular 2+ gates só depois de todos avaliados isolados (fase 2, fora deste plano). |
| D15 | Tudo **vendorado** em `VisionMap/python/` — **zero import** de `PythonAI/strategies.*` (ver `VisionMap/DECISIONS.md` D15). |

## 3. Baseline (o que se compara)

- **R1 vencedora do sweep 2** (`VisionMap/python/backtest_compare.py:273-325`,
  variantes em `sweep_heuristic.py:105-112`):
  - `HEUR_MAX_DIST_ATR = 1.0` (zona a ≤1.0·ATR do preço)
  - `HEUR_MAX_BARS_SINCE = 12` (toque nas últimas 12 barras)
  - `touch_count_50 >= 1`
  - bias **none**
  - confirmação `_reaction` (piercing + fecho de volta, tol=0.25·ATR)
  - seleção: candidatos filtrados **antes** de escolher; lado below → maior `d`; above → mais negativo; 1 sinal/barra.
- Saída idêntica em todos os modos: `SL=0.5·ATR` além da zona,
  `TP=1ª linha além de 1.5·risco`, `MAX_HOLD_BARS=96`, 1 posição por vez,
  SL vence empate (`backtest_compare.py:52-54`, `simulate`).
- **Referências de resultado:**
  - Run zonemap-only (`Docs/status/BACKTEST-COMPARE-ZONEMAP-20261217.md`):
    B-heur = **169 trades, WR 33.1%, PF 1.21, +24.22R** (A=79/PF1.52/+24.02;
    B-teto=117/PF1.85/+56.93; C=197/PF1.37/+47.94).
  - Run com custos (`BACKTEST-COMPARE-CUSTOS-20261217.md`, spread 0.20,
    warmup 850): B-heur completo = 3889 trades, PF 1.00, −6.86R.
  - **O gate será medido contra a R1 pura no MESMO run/harness com custos.**
- Período dataset: 2025-12-15 → 2026-12-15 (12 meses M15).
- Warmup: `DEFAULT_WARMUP = 850` (`zone_walker.py:45`).

## 4. Gate mestre — `liq_sweep` (topos/fundos relevantes / captura de liquidez)

### 4.1 Definição causal (barra `i` fechada)

```text
1. Pivôs fractais 2-2 (lag de 2 barras — paridade com FeatureBuilder.swing_*)
   em M15: pivot high = máxima local, pivot low = mínima local.
2. Sweep = wick BEYOND o pivô + fechamento de volta para dentro
   (high[j] > level AND close[j] < level)  → "sweep fake"/stop hunt.
   Se close fica do outro lado → NÃO é sweep (é BOS — fora do gate).
3. Janela: evento nas últimas N barras M15 (default 3 = 45 min, espelhando
   InpBoomSweepMinutes=15 × ratio M15/M5=3; calibrável 2–6).
4. Alinhamento com a direção do sinal R1:
   - R1 LONG  exige sweep de LOW  (sell-side limpa → fuel de alta)
   - R1 SHORT exige sweep de HIGH (buy-side limpa  → fuel de baixa)
   (espelha BoomStrategyEngine.mqh:1365-1372 / score R4)
5. Relevância do topo/fundo: pivô varrido deve ser pivot mais recente
   daquele lado E separação ≥ 0.5·ATR do vizinho (senão ruído de range;
   calibrável 0.25–0.5·ATR).
6. Anti-look-ahead duro: evento só conta se pos+2 <= j <= i
   (pivô confirmado antes do evento; evento ≤ barra fechada).
```

### 4.2 Código a vendorar (origem → destino, D15)

| Peça | Origem | Vira em |
|---|---|---|
| `_pivots` 2-2 estrito | `PythonAI/strategies/aurum/structure.py:26-40` | `heur_gates.py::pivots_2_2` |
| `find_sweeps` (wick+close back, 1º evento/pivot) | `structure.py:43-65` | `heur_gates.py::find_sweeps` **vetorizado** (custo 8,5s medido em `.superpawers/plans/2026-12-15-tester-performance.md:192` — pré-computar, nunca chamar por barra) |
| Lado separado high/low | `MQL5/Indicators/SweepDetector.mqh:64-75` | `sweep_high_recent` / `sweep_low_recent` |
| Janela por evento com teto `now` | `SweepDetector.mqh:146-148` (corrige caveat do Python que não checa `s.time <= now`) | incluído no port |
| Contrato comportamental | `PythonAI/tests/test_structure.py:12-40`, `test_confluence.py:11-58` | espelhar em `test_heur_gates.py` |

Nota: `_reaction` (piercing+fecho na **linha do mapa**) já está no R1; o
`liq_sweep` detecta sweep no **pivot estrutural** — camadas complementares,
não duplicatas.

### 4.3 Semântica fake vs real (não confundir)

- **Sweep fake / rejeição** = wick + close de volta → é o gate `liq_sweep`.
  Equivalente VisionMap: label `REJECT` (`labels.py:127-135`).
- **Real / break** = close atravessa e fica → `bos_breaks` / label `BREAK`
  (`labels.py:113-125`) — **fora do escopo** deste gate.
- No VisionMap atual não há coluna `sweep` em `FEATURE_COLUMNS`; o mais
  próximo por barra é `_reaction` (`backtest_compare.py:63-73`).

## 5. Sequência completa dos 7 gates (1 por vez)

| # | Gate | Regra causal (só dados ≤ i fechada) | Origem do port / cuidado |
|---|---|---|---|
| **1** | **`liq_sweep`** | Sweep de pivot 2-2 nas últimas 3 barras M15, lado a favor do sinal, pivot com sep. ≥0.5·ATR; `pos+2 ≤ j ≤ i` | §4 acima |
| 2 | `sr_strength` | Só zonas **fortes**: `touch_count_200≥3` ∧ `touch_rejected_before≥0.5` ∧ `touch_broken_before` baixo | já em `feature_builder.py::touch_stats`/`touch_fractions` (retro-causais) |
| 3 | `ote` | Zona em `[0.618, 0.79]` da retramação do swing fractal (lag-2) **confirmado antes de i** | Fib não existe no repo — definir mínimo e documentar em DECISIONS.md; swings já em `feature_builder.py:100-129` |
| 4 | `ob_fvg` | Último OB/FVG válido (3ª barra do gap ≤ i) a ≤0.25·ATR da zona, direção a favor | port de `aurum/structure.py::find_fvgs:97-127` e `boom/confluence.py::_ob_zone:84-103` |
| 5 | `rsi_div` | RSI-14 Wilder; div de alta/baixa nos pivôs lag-2 a favor da direção | port de `PythonAI/strategies/boom/decision.py:18` (`rsi`) |
| 6 | `ma_cross` | `ema9_21_state` a favor **E** cruzamento fresco (mudança de estado nos últimos K≤6 barras) ou `h1_bias` alinhado | já em `feature_builder.py:74-80` e `market_data.py` |
| 7 | `ltf` | Último candle M5 **fechado** ≤ fechamento da M15 i a favor (EMA9 M5 ou barra de reação) | `dataset/XAUUSD_M5.csv` existe; mapeamento só por fechamento (`time+5min ≤ m15_close`); teste dedicado M5-futuro |

Cada etapa: implementar → suíte verde → `sweep_gates.py --gate X --spread 0.20`
→ KEEP/DROP na tabela → próximo.

## 6. Arquivos a criar/modificar

**Novos**
```text
VisionMap/python/heur_gates.py            # pivots_2_2, find_sweeps vet., gates
VisionMap/python/sweep_gates.py           # baseline R1 vs R1+gate, spread=0.20
VisionMap/python/tests/test_heur_gates.py # causal + sintéticos + subconjunto R1
Docs/status/HEUR-GATES-20261217.md        # tabela acumulada de vereditos
```

**Modificados**
```text
VisionMap/python/backtest_compare.py
  - gen_mode_heuristic(..., gates: list[str] = ())   # AND na R1
  - CLI: --heur-gate liq_sweep,sr_strength,... (default: vazio = R1 pura)
VisionMap/python/tests/test_no_lookahead.py
  - estender cobertura p/ gates (spike futuro não muda gate na barra i)
Docs/status/  (relatórios de keep/drop por gate)
```

**Esqueleto sugerido de `heur_gates.py`:**
```python
# GateFn: usa só dados <= barra i FECHADA; retorna bool
# GATES = {"liq_sweep": gate_liq_sweep, "sr_strength": ..., ...}
# def apply_gates(name, ctx, i, zone, lv, direction) -> bool
```

## 7. Testes e comandos de verificação

```powershell
# suíte VisionMap (hoje ~96 passed; deve continuar verde)
.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q

# baseline R1 com custos (reproduz referência)
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.backtest_compare `
  --spread 0.20 --source zonemap --no-model

# varredura de gates (a criar)
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.sweep_gates `
  --gate liq_sweep --spread 0.20
```

**Checklist por gate (obrigatório antes de KEEP):**
- [ ] Unit: caso sintético positivo e negativo do gate.
- [ ] Causalidade: spike futuro (espelho de `test_no_lookahead.py`) não muda
      o resultado do gate na barra `i`.
- [ ] `liq_sweep` adicional: `pos+2 ≤ j ≤ i` (pivô confirmado antes do evento).
- [ ] Integração: sinais de `R1+gate` são **subconjunto** dos da R1 pura.
- [ ] Suíte completa verde.
- [ ] `sweep_gates.py --gate X --spread 0.20` → netR ≥ baseline E PF ≥
      baseline, `n_trades ≥ 50`, maxDD ≤ 1.2× baseline.
- [ ] Veredito registrado em `Docs/status/HEUR-GATES-20261217.md`.

## 8. Riscos conhecidos

- **`liq_sweep` pode apertar demais a R1** (169 trades zonemap-only) → se
  `< 50` trades = **inconclusivo**, não DROP; calibrar janela (2–6 barras) e
  sep. mínima (0.5→0.25·ATR) antes de concluir.
- Vetorização do `find_sweeps` **obrigatória** (8,5s medidos em loop).
- Zonemap cobre só o fim da amostra (D6 fallback) — gates pesados tendem a
  inconclusivo no run completo; avaliar também no recorte `--source zonemap`.
- OTE/Fib e RSI-div sem precedente no VisionMap: definição mínima + registro
  em `DECISIONS.md` antes de implementar.
- `metaeditor.exe` ausente no ambiente → compilação MT5 pendente (irrelevante
  para este plano, que é Python-only).
- Homônimo: no VisionMap "sweep" quase sempre = *parameter sweep*
  (`calibration.py`, `--sweep` do modo C); não confundir com *liquidity sweep*.
  `sweep_heuristic.py` = varredura de variantes R1..R6, NÃO detecção de liquidez.
- Working tree sujo de sessões anteriores (refactor `zone_walker`/`zone_sources`,
  `model.py` untracked) — verificar `git status` antes de commit.

## 9. Primeira ação ao retomar

1. ~~`git status` + rodar suíte para confirmar estado verde.~~ ✅ 2026-12-18
   (verde: 150 passed na última checagem — 141 dos gates + testes de
   outras sessões; working tree sujo de sessões anteriores — ver §8).
2. ~~Implementar gate `liq_sweep`~~ ✅ e ~~gate 2 `sr_strength`~~ ✅ —
   ambos **DROP** (registrado em `HEUR-GATES-20261217.md` + D24).
3. ~~Gate 3 (`ote`)~~ ✅ — Fib mínimo registrado em **D25** ANTES do
   código; implementado + testado (141 passed); sweep →
   **INCONCLUSIVO** (n=27 < 50; decisão do usuário 2026-12-18: sem
   calibrar, seguir adiante; detalhe em `HEUR-GATES-20261217.md` §3).
4. ~~Gate 4 (`ob_fvg`)~~ ✅ — definição mínima registrada em **D26**
   ANTES do código (protocolo do D25); port de `find_fvgs` +
   `_ob_zone` em `ObFvgCtx` (FVG com 3ª barra ≤ i + idade 48; OB no
   último pivô confirmado com close de volta; OR entre os dois, dist.
   ≤0.25·ATR); 10 testes novos (suíte 160 passed); sweep → **DROP**
   (n=135 conclusivo, PF 1.13 < 1.21, netR +11.94 < +24.22, maxDD
   26.93 > 1.2× baseline). Detalhe em `HEUR-GATES-20261217.md` §4.
5. ~~Gate 5 (`rsi_div`)~~ ✅ — definição mínima registrada em **D27**
   ANTES do código (protocolo do D25/D26); port de
   `boom/decision.py::rsi` em `rsi_series` (paridade testada) +
   `RsiDivCtx` (par dos dois pivôs 2-2 mais recentes confirmados, div
   estrita, guard do placeholder 50.0); 10 testes novos (suíte 170
   passed); sweep → **INCONCLUSIVO** (n=42 < 50; PF 1.87 > 1.21 mas
   netR +21.26 < +24.22). Detalhe em `HEUR-GATES-20261217.md` §5.
6. ~~Gate 6 (`ma_cross`)~~ ✅ — definição mínima registrada em **D28**
   ANTES do código (protocolo do D25–D27; precedência do "ou" do §5
   confirmada pelo usuário: `(state ∧ fresco) ∨ h1_bias`); sem port
   externo (`ema9_21_state`/`h1_bias` já do VisionMap), `MaCrossCtx`
   com última troca de estado pré-computada (K=6); 10 testes novos +
   spike (suíte 181 passed); sweep → **KEEP** (n=131 conclusivo; PF
   1.29 ≥ 1.21, netR +25.45 ≥ +24.22, maxDD 11.73 ≤ 1.2× baseline,
   WR 35.1%). Detalhe em `HEUR-GATES-20261217.md` §6.
7. ~~**Retomar aqui:** gate 7 (`ltf`) (§5)~~ ✅ 2026-12-18 — definição
   mínima registrada em **D29** ANTES do código (protocolo do D25–D28);
   `LtfCtx` em `heur_gates.py` (mapeamento só por fechamento
   `time+5min ≤ m15_close`, paridade `_map_h1_bias`; ramo A EMA9 M5
   `market_data.ema`, ramo B reação espelho do `_reaction` vendorada
   p/ evitar import circular; `m5=` novo em `build_gate_contexts` +
   `--m5` no `sweep_gates`/`backtest_compare`); 11 testes novos +
   spike **M5-futuro** dedicado (suíte 214 passed); sweep → **KEEP**
   (n=173 conclusivo; PF 1.09 ≥ 1.08, netR +10.46 ≥ +9.44, maxDD 20.47
   ≤ 1.2× baseline — baseline 177 nova pelo fix `dfbde33`, ver nota em
   `HEUR-GATES`). Detalhe em `HEUR-GATES-20261217.md` §7.
   **Ciclo dos 7 gates concluído** — placar em `HEUR-GATES` §próxima
   ação (KEEP: `ma_cross` + `ltf`).
   Pendências opcionais: se os gates importarem no wiring, grade
   banda × perna mínima com **D25** amendado (`ote`) e parâmetro +
   grade com **D27** amendado (`rsi_div`) — ver `HEUR-GATES` §3/§5.

## 10. Parâmetros congelados (referência rápida — não alterar sem decisão)

| Valor | Onde |
|---|---|
| `N_LABEL_BARS=40`, `TOL_ATR_MULT=0.25`, `BREAK/REJECT_ATR_MULT=0.5` | `labels.py:24-29` |
| `SL_ATR_MULT=0.5`, `MIN_RR=1.5`, `MAX_HOLD_BARS=96` | `backtest_compare.py:52-54` |
| `HEUR_MAX_DIST_ATR=1.0`, `HEUR_MAX_BARS_SINCE=12` (R1) | `backtest_compare.py:55-56` |
| `DEFAULT_WARMUP=850`, `MAX_DIST_ATR=6.0` | `zone_walker.py:45-46` |
| `SWING_K=2`, `TOUCH_WINDOW=200` | `feature_builder.py:40-42` |
| Pivô 2-2, `DETECT_BARS=40`, janela sweep 15min M5 (×3 → 45min M15) | `structure.py:4-5`, `SweepDetector.mqh:20-22`, `RobotConfig.mqh:51` |
| Spread de teste: **0.20** | decisão deste plano |
| `TOP_DOWN_FAST=10`, `TOP_DOWN_SLOW=30` (dias D1) | `heur_gates.py` (D58) |

## 11. Gate candidato 8 — `top_down` (2026-12-31) — **DROP**

8. ~~Candidato `top_down` (viés D1 top-down)~~ ✅ encerrado 2026-12-31 —
   ciclo completo do protocolo: **análise §4.1 em `dica.txt` ANTES do
   código** → definição congelada em **D58** (D57 reservado p/ sessão
   TV MAPAS) → `TopDownCtx`/`GATES`/factory + args `--top-down-fast/
   --top-down-slow` no `sweep_gates` → 10 testes novos (9 unitários +
   1 no-lookahead M15-futuro) → suíte alvo **100 passed**, completa
   **518 passed** (excluindo `test_tv_drawings_to_zonemap.py` = WIP TV)
   → 2 sweeps (`spread 0.20`, M15 canônico 33691 barras) → veredito
   **DROP** registrado em **D59**.
   - **Sweep 1 isolado** (`--gate top_down`): baseline n=209/PF 1.14/
     netR 19.46 → com gate n=137/PF 1.03/netR **2.72** → DROP
     (n≥50 = conclusivo). Relatório
     `SWEEP-GATES-top_down-20261231.md`.
   - **Sweep 2 combo** (`--gate ma_cross,ltf,top_down`): n=53/PF 0.84/
     netR **−6.68** → DROP (pior que `ma_cross,ltf` sózinho). Relatório
     `SWEEP-GATES-ma_cross_ltf_top_down-20261231.md`.
   - Evidência contra a hipótese da Cort 1 (10/11 trades contra o bias):
     no horizonte causal de 17 meses o filtro derruba PF e netR — o
     alinhamento sozinho não é filtro de qualidade (mesma leitura do
     D51). **`DEFAULT_HEUR_GATES` (`ma_cross,ltf`) intacto.**
   - Código fica registrado (gate opt-in via `--gate top_down`) para
     futuras calibrações de grade (fast/slow) caso o usuário queira
     retomar; `n<50` em variações = INCONCLUSIVO, não DROP automático.
