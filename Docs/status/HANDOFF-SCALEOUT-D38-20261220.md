# HANDOFF — Fluxo hmin/scale-out (D38 passo 1-3) — 2026-12-20

> Stream A (CEO/VisionMap). Sessão encerrada pelo usuário («salve tudo em
> md e pare») DEPOIS de diagnóstico + OOS + implementação do scale-out
> com suíte verde, ANTES dos docs finais (D40/§7.6) e do commit.
> `AGENTS.md` vale (§3 git, §4 qualidade, §7.2 «minha vez»).
> Continuar exatamente do §4 (próximos passos), sem reexplicar contexto.

## 0. Estado num relance

- **D38 já existe e está COMMITADO** pela sessão paralela (`3245662`,
  duplicado `150851d` + merge `a4f6dce`, docs `b9650a2`): **hmin/p50
  PROMOVIDO como default** — mesmo veredito que o usuário reconfirmou
  nesta sessão. `DECISIONS.md` D38 + ANALISE §7.5 + wiring
  (`DEFAULT_EXIT_MODE="hmin"`) no ar. Também `c1274b9` = **D39**
  (promotion_check mesmo-dataset, outra sessão).
- **Esta sessão (passo 1-3 do improvement, fluxo escolhido pelo
  usuário: «1 e 2 depois 3»):** diagnóstico do gap + OOS bigmap +
  **scale-out 50/50 implementado e testado** — NÃO commitado.
- Suíte no fim: **VisionMap 333 passed** (7 testes novos do scale).
- Usuário pediu **promover hmin/p50** no veredito final (= D38 já
  commitado; nada a reverter). `DEFAULT_EXIT_MODE` segue `"hmin"` ✓.

## 1. Passo 1 — Diagnóstico do gap (dist − linha)

Script em `C:\Users\Noturno\AppData\Local\Temp\opencode\gap_diag.py`
(temp, fora do repo); saída em `VisionMap/output/escala/gap_diag.txt`
(gitignored). Harness idêntico ao D37/D38 (spread 0.20, gates D36,
zonemap_ref, 33.346 barras; reproduz linha n133 PF1.45 +37.29 DD8.95).

- 133 trades: **31 com spec** (diagonal calibrada), 102 sem.
- Gap (tp_dist − tp_line) em ATR nos 31: **p50 = +1,69 ATR**
  (razão dist/linha p50 = **1,91×**) — o alvo p50 fica ~2× mais longe
  que a próxima linha; **só 1/31** tem dist mais perto (−0,28 ATR).
- Guarda MIN_RR passa 31/31 — **não é o limitante; é a distância**.
- Troca efetiva do hmin = **1 trade**: bar 32758 D7 buy, flip
  sl→tp, dR **+4,21R** = o ganho inteiro do D38 naquele mapa.
- **Achado estrutural:** os 133 trades estão todos em
  **2026-11-25 → 2026-12-15** = janela do `zonemap_ref` (25 dias).
  A seleção das 4 variantes do D37/D38 foi em **21 dias**.

## 2. Passo 2 — OOS com `zonemap_bigmap` (independente da seleção)

Comandos (40 s cada) com `--zonemap VisionMap/python/zones/zonemap_bigmap.json`
(janela 2022-09→2029-04, REF 16/16); relatórios
`VisionMap/output/escala/oos_bigmap_{linha,hmin,scale}.md|json`
(gitignored):

| saída | n | WR | PF | netR | maxDD |
|---|---:|---:|---:|---:|---:|
| linha | 461 | 12,8% | 0,94 | −24,21 | 64,76 |
| hmin/p50 | 468 | 15,0% | 1,00 | **+0,97** | 63,61 |
| scale | 461 | 15,2% | 0,98 | −8,90 | **61,46** |

- Flips linha→hmin (459 comuns): **129 com TP diferente** (vs 1/131 na
  janela de seleção) — 13 `sl→tp` (+~60R) vs **9 capados**
  `time→tp` (−~33R, ex.: +10,10→+3,54); líquido **+25R**.
- **Mecanismo depende do mapa:** no ref a linha é ~1,9× mais perto
  (hmin ≈ no-op); no bigmap o dist morda em 28% dos trades.
- **hmin ≥ linha nos 2 mapas**, mas no bigmap os dois ≈ breakeven
  (PF 0,94–1,00) — e a tabela p50 foi calibrada nos episódios do
  próprio bigmap (meio in-sample). Ressalva registrada.

## 3. Passo 3 — Scale-out 50/50 (IMPLEMENTADO, não commitado)

**Design (aprovado pelo usuário: «scale-out 50/50»):** SL de linha;
50% fecha no TP1 = min(linha, dist) com guarda MIN_RR; 50% segue com
o MESMO SL até TP2 = linha. Sem spec / dist ≥ linha / guarda falha →
`tp2=0` = saída única de linha (população = linha por construção).

**Código (3 arquivos, suíte 333 passed):**
- `backtest_compare.py`:
  - `EXIT_MODES` += `"scale"`; `Signal.tp2: float = 0.0` (2ª perna);
  - `_make_signal`: ramo `scale` (só divide se dist estritamente mais
    perto E passa na guarda; `tp2, tp = tp, tp_near`);
  - `simulate`: posição vira `_Open` (slots sig/entry_bar/frac/legs);
    `_close` combina pernas — **UM `Trade` por posição** (r = média
    ponderada, custo cobrado **1×**, `reason` = `"tp+tp"`/`"tp+sl"`/
    `"tp+time"`/`"tp+eod"`, `exit_price` = média ponderada, `exit_bar`
    = fechamento final); posicao ocupa a vaga `max_open` até a perna
    final; **SL vence empate na mesma barra** (regra do repo) fecha
    100%; ordem por barra: SL → TP1 → TP2 → time.
  - `render_report` + CLI `--exit` + docstring do
    `gen_mode_heuristic` com o modo `scale`.
- `signal_r1.py`: só docstring (modos + nota: vivo usa só `tp`=TP1 até
  o wiring de saída parcial).
- `tests/test_backtest_compare.py`: **7 testes novos** — geometria
  split (buy+sell), degradações (dist≥linha / guarda falha / sem spec /
  população), simulate: split→TP2, parcial→SL (vira vencedor +0,75R),
  parcial→time, mesma barra, SL vence empate.

**Backtests scale (spread 0.20, gates D36, variante p50):**

| mapa | n | WR | PF | netR | maxDD |
|---|---:|---:|---:|---:|---:|
| ref (133) | 133 | **39,9%** | 1,48 | +39,40 | 7,07 |
| bigmap (461) | 461 | **15,2%** | 0,98 | −8,90 | **61,46** |

Síntese: scale = **mais vencedores** (WR +0,8pp ref / +2,4pp bigmap) e
melhor DD; netR fica entre linha e hmin nos 2 mapas (hmin segue líder
em netR). Relatórios `VisionMap/output/escala/bt_exit_scale_ref.md` e
`oos_bigmap_scale.md` (gitignored).

## 4. PRÓXIMOS PASSOS EXATOS (ordem)

1. **Docs do scale** (§4.1/§4.3 antes do commit): reler o **FIM** de
   `VisionMap/DECISIONS.md` (último = D39; próximo = **D40**) e
   escrever **D40 = scale-out 50/50 como FERRAMENTA** (não default —
   default segue hmin/p50 do D38): o que é, 2 mapas, trade-off
   WR/DD vs netR, vivo usa só TP1 até wiring; + `ANALISE-DIAGONAIS`
   **§7.6** com as tabelas §2/§3; dica + README (este estado).
2. **Commit** (pedido do usuário pendente — se pedir: stage SÓ
   `VisionMap/python/backtest_compare.py`,
   `VisionMap/python/signal_r1.py`,
   `VisionMap/python/tests/test_backtest_compare.py`,
   `VisionMap/DECISIONS.md` (D40), `Docs/status/ANALISE-DIAGONAIS-*`,
   `Docs/status/HANDOFF-SCALEOUT-D38-20261220.md` (este),
   `Colaboradores/CEO/README.md`, `dica.txt`;
   prefixo `[VISIONMAP]`, suíte 333 verde antes).
3. **N0–N3 da banca** (`Docs/status/ANALISE-BANCA-100USD-20261219.md`
   §5): confirmação final das regras + **alavancagem/contrato da
   conta** (pergunta ao usuário).
4. **MQL5 teto 3% em N0** (RobotConfig:206 warning-only → regra):
   SÓ com pedido específico do usuário (§1/§4).

## 5. Avisos / bloqueios

- **Sessão paralela (CEO) ativa na mesma árvore:** commits durante
  esta sessão = `150851d`/`3245662` (D38+wiring+docs), `a4f6dce`
  (merge), `b9650a2` (docs pós-commit), `c1274b9` (D39). Se pull
  conflitar em `DECISIONS.md`/README/dica: resolver mantendo o D38/D39
  remotos + anexar o D40 no fim (§2 do AGENTS).
- `dica.txt` estava **sujo com +3 linhas alheias** no fim — não apagar;
  anexar o bloco desta sessão DEPOIS delas.
- Sujo alheio intacto e NÃO commitar: `MQL5/**`,
  `Dashboard/src/screens/StrategyScreen.tsx`, `VisionMap/mapnew/`,
  `_tmp_patch7.py`, `magic/**`.
- `gap_diag.py` e `flip_bigmap.py` em `%TEMP%\opencode\` (temp; se o
  diagnóstico virar rotina, mover para `VisionMap/python/` com teste).
- Runs de backtest concluídos — nenhum teste pesado em andamento.
