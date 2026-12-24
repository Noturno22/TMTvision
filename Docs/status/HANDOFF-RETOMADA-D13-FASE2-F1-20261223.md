# HANDOFF — Retomada 2026-12-23: validação D13 (charts Wyckoff) + Fase 2 (r1/r2/r3) + F1 confirmada

> **Stream A (CEO/opencode) — 2026-12-23 — sessão concluída.**
> Ordem do usuário atendida: (1) validar D13 + registrar Wyckoff;
> (2) registrar Fase 2 + descartar critério de marco; (3)
> F1.2→F1.4→F1.5; (4) sync no início, **commit só com pedido**.
> **NADA COMMITADO.** Contextos anteriores:
> `HANDOFF-WYCKOFF-VISIONMAP-20261223.md` (§7 = plano dos charts),
> `HANDOFF-F2-DIAG-FRAME-20261223.md` (diagnóstico da Fase 2),
> `HANDOFF-DIAG-RUNA-REAL10-20261223.md` (Fase 1 Real10).

---

## 0. Resumo executivo

| Item | Resultado |
|---|---|
| (1) Validação D13 charts Wyckoff | **OK** — 169/169 nomes = CSV; checklist visual 3 kept + 6/6 blocked com todos os elementos; **6/6 blocked `fase=ACCUMULATION`**; falta só a conferência humana do usuário |
| (2) Fase 2 | **Triplo completo: r1 +28.30 / r2 +131.81 / r3 +52.34** (spread 4.7×) → critério \|Δnet\|≤10% FALHOU → **critério de marco DESCARTADO pelo usuário** (§6.1 substituto) |
| (3) F1.2/F1.4/F1.5 | **Confirmados FEITOS** na sessão F2 (§1.3–1.5 daquele handoff) — marcadores de status atualizados |
| (4) Git | `sync.ps1` OK (pull+push up-to-date); **nada commitado** (stage listado na §7) |

---

## 1. Item (1) — Validação D13 dos charts por-trade do gate Wyckoff

**Lição D13** (origem: overlay D13 do bigmap, 2026-12-20): *nunca
declarar um artefato pronto sem checar TODOS os elementos pedidos.*

### 1.1 Inventário — `VisionMap/output/wyckoff_charts_g3/`

| Artefato | Contagem | Detalhe |
|---|---|---|
| `trade_*_kept_*.png` | **161** | trades do C0 presentes no G3 |
| `trade_*_blocked_*.png` | **6** | C0 cortados pelo `wyckoff_accum` @G3 (D51) |
| `trade_*_cascade_*.png` | **1** | `#032` — sumiu do C0 por reentrada em vaga |
| `trade_*_new_*.png` | **1** | `#169` — só existe no G3 (entra na vaga) |
| `trade_grid_P1..P6.png` | 6 | grids dos 168 trades do C0 (montagem 6×5+1) |
| `blocked_grid.png` | 1 | zoom maior dos 6 blocked |
| `cascade_grid.png` | 1 | o trade cascade |
| CSVs | 6 | `kept` (161) / `blocked` (6) / `cascade` (1) / `new` (1) / `pure` (209) + `wyckoff_phases_g3.csv` |

**Desvio honesto do plano:** o §7.3/§7.4 do handoff Wyckoff previa
**168** PNGs (162 kept + 6 blocked). O total real é **169** porque as
tags saem da lógica do gate (`wyckoff_charts.py`): C0 168 =
161 kept + 6 blocked + 1 cascade; G3 162 = 161 kept + 1 new.
Contagens conferidas: `pure=209`, `c0=168`, `g3=162`, `blocked=6` —
batem com o `EXPECTED` do script e com o D51.

### 1.2 Nomes × CSV (checagem programa-a-programa)

Rotina refez o nome esperado de cada linha dos 4 CSVs
(`nnn` + `entry_time` yyyymmdd_HHMM + LONG/SHORT + tag + `R` com
sinal e 2 casas, separador `.` invariante) e testou `Test-Path`:

```
kept.csv    : 161/161 OK
blocked.csv : 6/6    OK
cascade.csv : 1/1    OK
new.csv     : 1/1    OK
→ 169/169 nomes batem com os CSVs
```

### 1.3 Checklist visual (≥3 kept aleatórios + os 6 blocked completos)

**6/6 blocked inspecionados** — `#031`, `#106`, `#135`, `#147`,
`#148`, `#156`. Em **todas** as imagens, todos os elementos do §7.2
visíveis e legíveis:

- [x] candles M15 no zoom;
- [x] seta **ENTRADA** (▲ azul = long / ▼ magenta = short);
- [x] SL/TP tracejadas **com preço** (`SL 3637.61`, `TP 3667.93` etc.);
- [x] marca **× de SAÍDA** + label `SAÍDA R±X.XX`;
- [x] **R no título** (`R=+2.40`, `R=-1.03`…) batendo com o CSV;
- [x] linha tracejada da **zona** (level) + info `zona H13 | saída …`;
- [x] **sombreado da fase** (banda âmbar = ACCUMULATION na janela);
- [x] legenda `fase=…` + `custos 0.20 (spread)`;
- [x] selo **BLOCKED** vermelho no centro (blocked only).

**6/6 blocked com `fase=ACCUMULATION` no título** — o KEEP visual de
D51 **não enfraquece** (critério §7.4 cumprido, nenhuma ressalva
necessária). Observação honesta: `#031` é o único blocked com R
positivo (+2.40, fechou no tp); os outros 5 = SL ~−1R — coerente com
"os 6 bloqueados somavam ~−2.8R" (D51).

**3 kept aleatórios** (`#010`, `#019`, `#108`): mesmos elementos
todos visíveis; `fase=UNKNOWN` no título (detector só acusa ACCUM na
entrada quando confirmou a fase — comportamento esperado; sem banda
ACCUM na entrada = trade de verdade, não cortado).

### 1.4 Fase sem lookahead

As fases vêm de `wyckoff_phases_g3.csv`, gerado por
`precompute_phases(..., flat=0.20, tol=1.00, min_touches=1,
range=1.5)` = **params G3 exatos** + replay causal M15≤i (mesmo
caminho do teste no-lookahead do handoff Wyckoff §1). Nenhum dado
futuro entra no sombreado.

### 1.5 Pendência restante

- [ ] **conferência humana do usuário** (pedido original §3) —
  sugestão: abrir `blocked_grid.png` (os 6 de uma vez) +
  `trade_grid_P1.png`. Só depois disso a pendência fecha.

---

## 2. Item (2) — Fase 2: o que é r1/r2/r3 e quem é o **r2**

### 2.1 Contexto: os 3 runs da Fase 2

A Fase 2 (aprovada no plano §4 do `HANDOFF-DIAG-RUNA-REAL10`) pedia
**2–3 runs idênticos** no mesmo INI para provar reprodutibilidade e
firmar um **novo marco real XAUUSDm**. Os runs foram executados na
sessão anterior (2026-12-23 ~12:33–13:54) com launcher
`%TEMP%\opencode\run_tester.ps1` (mata GUI → `/config:<ini>` →
espera → `ShutdownTerminal=1`), INIs `%TEMP%\opencode\
runF2_r{1,2,3}.ini` = cópia de `runA_floor0_m.ini` só trocando
`Report=`:

| Run | O que é | Janela local | Relatório | Net | Trades | PF | maxDD |
|---|---|---|---|---|---|---|---|
| **r1** | 1º run idêntico (baseline do protocolo) | 12:33:41–12:41:51 | `runF2_r1.htm` | **+28.30** | 122 | 1.11 | 89.13 (8.51%) |
| **r2** | **2º run idêntico** — repetição imediata do mesmo INI | 12:46:11–12:56:52 | `runF2_r2.htm` | **+131.81** | 122 | 1.40 | 49.95 (4.52%) |
| **r3** | 3º run = **run de diagnóstico** (sonda `probe_rates.py` acoplada durante ele) | 13:42:50–13:53:59 | `runF2_r3.htm` | **+52.34** | 119 | 1.12 | 117.14 (10.44%) |

**Resposta direta: "r2" = o segundo run idêntico da Fase 2**
(`runF2_r2.htm`, 23/12 12:46–12:56, XAUUSDm/Real10, mode7, janela
01–18/12, dep 1000, lev 1:1000, ScoreMin 0, floor 0, ex5 `719C59A3`).
Ele é o que **mais perto do marco antigo** terminou (+131.81) e o
melhor de PF/DD dos três — e é justamente a comparação **r1 × r2**
(+28.30 vs +131.81 = **Δ 366% ≫ 10%**) que matou o critério. Não há
"donos" diferentes: os 3 usam o MESMO INI; só o relógio de parede e o
frame do servidor mudam entre eles.

Arquivos (todos no diretório raiz do Terminal
`...\53785E099C927DB68A545C249CDBCE06\`): `runF2_r{1,2,3}.htm` +
PNGs (`-hst`, `-mfemae`, `-holding`, saldo) — gerados pelo tester.

### 2.2 Triplo completo + falha do critério

| Par | \|Δnet\| | Critério ≤10% |
|---|---|---|
| r1 × r2 | \|28.30−131.81\| / 131.81 ≈ **79%** (ou 366% rel. a r1, como registrado no F2 §0) | **FALHOU** |
| r1 × r3 | ≈ **46%** | **FALHOU** |
| r2 × r3 | ≈ **60%** | **FALHOU** |

Causa raiz (já provada na sessão anterior, `HANDOFF-F2-DIAG-FRAME`
§0–§5): o **frame do servidor é cauda viva do relógio de parede**
(`copy_rates_from_pos(0,1500)` desliza +15 min/barra; fallback
silencioso p/ CSV com TTL 300 s) → a MESMA barra simulada recebe
features diferentes entre runs (44% dos pares hash divergente) →
scores/sinais/trades diferentes. **O critério era impossível de ser
atingido — não é o run que falha, é o critério medindo
reprodutibilidade de um sistema não determinístico.**

### 2.3 Extração do r3 (pendência §7.1 do F2 — FEITA nesta sessão)

O `parse_report.py` não casou os labels; regex manual no HTML
(`Lucro L…</td> <td nowrap><b>…`) resolveu:

```
r3 = net +52.34 | 119 trades | Fator de Lucro (PF) 1.12 |
maxDD saldo 117.14 (10.44%) | WR 46.22% (55/119) |
sell 47 (44.68%) | buy 72 (47.22%) | payoff 0.44 |
barras 1196 | ticks 71648 | qualidade histórico 100%
```

### 2.4 DESCARTE do critério de marco (decisão do usuário)

**Registrado em `HANDOFF-F2-DIAG-FRAME-20261223.md` §7.1** (novo):

- O critério **\|Δnet\| ≤ 10%** como gate de marco é **descartado**
  (ordem do usuário na retomada 2026-12-23) — impossível enquanto o
  frame for cauda viva.
- **Substituto:** o gate de **`features_hash` 100% igual** por
  `(bar_time, zone_id)` entre r4/r5 (§6.5 do F2) vira o **critério
  primário de reprodutibilidade**; comparação de net passa a ser
  **informativa** (sem threshold).
- **Novo marco real XAUUSDm** só será definido **depois** da correção
  §6 (frame ancorado em `bar_time`) + r4/r5 determinísticos — aí o
  net médio vira marco. Se mudar vs +156.53 (XAUUSDc), tratar como
  novo marco base (entrada nova em `DECISIONS.md` D30+ só se houver
  dúvida de produto).

---

## 3. Item (3) — F1.2 → F1.4 → F1.5: confirmados FEITOS

Os três foram executados na sessão F2 (§1.3–1.5 do
`HANDOFF-F2-DIAG-FRAME`); nesta retomada **confirmei e atualizei os
marcadores** no `HANDOFF-DIAG-RUNA-REAL10-20261223.md`:

| Fase | Status | Evidência |
|---|---|---|
| **F1.2** export/diff | ✅ FEITO | `f1_export_range.py` com `copy_rates_range` → M15 n=1288 (01–18/12) + M1 n=19290 em `%TEMP%\opencode\f1_export\`; diff vs `dataset/XAUUSD_M15.csv` = mesmo feed, offset rótulo ~1h, p50 Δ0.018 |
| **F1.4** auditar ex5 | ✅ FEITO | ex5 publicado `Terminal\MQL5\Experts\Quan5\Quan5.ex5` **MD5 719C59A3399F669A535C43A80887A874** (build 23/12 12:24, 0 err/0 warn, `.\build-ea.ps1`); `HftScalpStrategyEngine` = só `SetVisionBias` (inerte no mode7, `g_hft` desabilitado); combo WIP = `InpComboMode` default 0 = off; pendência "publicar vs reverter" resolvida = publicado |
| **F1.5** API/bridge | ✅ FEITO | `GET /ai/guard` 200 (zone_model_v2); `POST /ai/score` 200; round-trip bridge = **292/452/419 ms < 1000 ms** (`f15_bridge_test.py`); WinError5 = retries transitórios, 0 falhas AI nos runs |

Também reescrevi a §6 do `HANDOFF-DIAG-RUNA` (itens 1–5 riscados
como FEITOS/RODADOS; item 6 = próximo real).

---

## 4. Item (4) — Git

- `.\sync.ps1` rodou no **início** da sessão: pull + push
  `feature/boom-strategy` up-to-date.
- **NADA COMMITADO** (regra: commit só com pedido explícito §3.7).
- Working tree: sujo alheio **intocado** (`MQL5/**`, `Dashboard/**`,
  `Config/**`, `magic/**`, `mapnew/`, `a.txt`, `ai.txt`,
  `_tmp_patch7.py`).

---

## 5. Docs atualizados nesta sessão

| Arquivo | Mudança |
|---|---|
| `Docs/status/HANDOFF-WYCKOFF-VISIONMAP-20261223.md` | §5 item 3 ~~pendente~~ CONCLUÍDO; §7.4 = checklist de validação D13 preenchido (só resta o item do usuário) |
| `Docs/status/HANDOFF-F2-DIAG-FRAME-20261223.md` | §7 itens 1–2 FEITOS (r3 = +52.34) + **§7.1 nova = descrite do critério \|Δnet\|≤10%** |
| `Docs/status/HANDOFF-DIAG-RUNA-REAL10-20261223.md` | §F1.2/F1.4/F1.5 = ✅ FEITO (com evidências); §6 reescrita = próximos passos |
| `Colaboradores/CEO/README.md` | "Última atividade" (entrada nova 2026-12-23) + "Para a próxima sessão" reescrito |
| `dica.txt` | 5 anexos (stream, D13, Fase 2+descarte, F1, docs) |
| Este handoff | novo, não commitado |

---

## 6. Próximo passo concreto («minha vez»)

1. **Usuário:** conferir os charts (`blocked_grid.png` +
   `trade_grid_P1.png`) → fechar a pendência §7.4 do Wyckoff.
2. **Código:** implementar §6.1–6.4 do
   `HANDOFF-F2-DIAG-FRAME-20261223.md` — ancorar o frame do servidor
   em `bar_time` (`VisionMap/python/live_features.py`:
   `_fetch_frames`/`Mt5BarsProvider` com `copy_rates_range` âncora
   quantizada por dia + cache com validação `first/last` + fallback
   CSV com o MESMO corte; `_r1_gate_contexts` M5 idem; log
   `provider=live|csv` por request; 4 testes novos em
   `test_live_features.py`).
3. Suíte verde → **reiniciar a API** (código novo) → r4/r5 →
   gate `features_hash` 100% igual → aí sim **novo marco real
   XAUUSDm**.
4. **Commit só com pedido.** Stage provável: `wyckoff*.py`,
   `heur_gates.py`, `backtest_compare.py`, `sweep_gates.py`,
   `wyckoff_charts.py`, `tests/test_wyckoff_gate.py`,
   `VisionMap/DECISIONS.md` (D51), `HEUR-GATES-20261217.md`,
   handoffs Wyckoff + F2 + DIAG-RUNA + este, 5 relatórios
   `SWEEP-GATES-*-20261223.md`, `dica.txt`, `Colaboradores/CEO/
   README.md` — PNGs só se o usuário pedir.

## 7. Estado do ambiente

- API uvicorn viva desde 02:33:58 (código antigo — reiniciar após a
  correção §6).
- terminal64 viva desde 13:53:59 (pós-r3); nenhum teste rodando.
- Relatórios `runF2_r{1,2,3}.htm` + PNGs no raiz do Terminal.
- `zone_decisions_tester.csv` (289 MB) cresce a cada request da API.
- Scripts temp (fora do repo): `%TEMP%\opencode\` `runF2_r{1,2,3}.ini`,
  `run_tester.ps1`, `f2_run_compare.py`, `probe_rates.py`,
  `parse_report.py`, `f1_export_range.py`, `f1_diff_m15.py`,
  `f15_bridge_test.py`.
