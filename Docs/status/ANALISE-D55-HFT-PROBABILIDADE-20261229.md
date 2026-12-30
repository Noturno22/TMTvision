# Análise pré-código §4.1 — D55 → score de probabilidade + gatilho HFT condicional (2026-12-29)

> Stream A (CEO/opencode). Pedido do usuário (2026-12-29): «D55 acertou mais direção; o que falta é ativar HFT quando há trades de alta probabilidade, para maior lucro e assim abater B0 simples; e D55 precisa de gráfico de alta resolução/ampliado para reagir bem às zonas.»
> **Só análise antes do código** (§4.1 AGENTS.md): problema, alternativas, riscos e critério de aceite congelado ANTES de escrever código. Nenhum default alterado, nenhum veredito novo em `DECISIONS.md` (último = D56), `MQL5/**` pausada e intocada, nada commitado.

## 1. Problema — o que a intuição acerta e onde ela tropeça

A intuição tem duas partes distintas, que **não devem ser misturadas**:

**(A) «D55 acertou mais direção»** — verdadeiro *no domínio onde foi medido*, falso como prova de lucro no harness de produção:
- No estudo D55 (`DECISIONS.md` D55) a regra acertou direção em **78,9%** (`estudo`, 19 entradas) e **62,6%** (`minmap`, 99 entradas), com +77,69R em 99 trades — mas sobre **toques/reações**, com saída própria `p50` e janela de queda forte (SELL favorito), não sobre entradas R1 com `max_open=1`, spread 0,20 e piso 6,0.
- No teste causal limpo (D56, `Docs/status/RELATORIO-D55-CAUSAL-D24-20261229.md`), a mesma geometria como **gate AND sobre a R1**: `combined` 631 / +48,56R / PF 1,10 / DD 49,24 vs B0 734 / +52,93R / PF 1,09 / DD 45,34 (piora netR e DD); H1 −28,65R vs −13,90R; H2 melhora R/PF mas **perde 61 trades**. `quadrant` isolado tem netR maior no full (+54,40R) e H2 (+81,83R), mas corta **235 trades** e afunda em H1 (−27,43R vs −13,90R). Veredito = `DROP`.
- Ou seja: **acurácia direcional maior ≠ netR maior**, porque o custo de filtrar (perda de `n`), o drawdown e o regime H1 anulam o ganho por trade. Para «abater B0» não basta acertar mais direção: é preciso **ganhar mais R líquido por unidade de risco sem perder volume nem aumentar DD**.

**(B) «Ativar HFT em trades de alta probabilidade»** — hoje não existe o que ligar, por 3 razões factuais do código:
1. `CHftScalpStrategyEngine` (`MQL5/Engines/HftScalpStrategyEngine.mqh:471`) é uma **estratégia de entrada independente** (RSI+Stoch M5 + EMA M15 / z-score, `InpStrategyMode=STRATEGY_HFT` = 5), **não** um módulo de execução/saída que aumenta o lucro de um sinal R1. O default do EA é `STRATEGY_VISIONMAP` (= 7) e `runHft`/`runVisionMap` são mutuamente exclusivos (`Quan5.mq5:347-351`, `RobotConfig.mqh:27`).
2. O `signal.highProb` do HFT (`HftScalpStrategyEngine.mqh:662`, `s.highProb = swing`) **não é probabilidade**: é só a flag do «a cada `InpHftSwingEvery=3` sinais, o 3º vira SWING» (`HANDOFF-HFT-FORTUNA-2026-12-15.md:48-50,105`). Usá-lo como «alta probabilidade» seria uma interpretação errada do campo.
3. Já existe `InpHftUseVisionBias = false` (`RobotConfig.mqh:172`; `HftScalpStrategyEngine.mqh:601-617`): ligado, ele apenas **bloqueia** HFT quando a direção discorda do sinal VisionMap (`IAIDecisionLayer`), e **não** dispara HFT em confiança alta. Além disso a Fase 2 do HFT está parcial (handoff, 5 passos pendentes em `Quan5.mq5`), o guard `ai_drift` segue `blocked=true` (hit 0,59 < floor 0,7363, D54 = ACEITAR provisório), e não há OOS válido do HFT.

**(C) «Gráfico de alta resolução/ampliado»** — esta é a parte mais madura e de menor risco: atua na **qualidade do mapa** (calibração das LTA/LTB, níveis e ângulos), que alimenta o próprio B0, e não cria um gate novo. O kit CDP já foi validado ao vivo e o conversor `tv_drawings_to_zonemap.py` já existe (`HANDOFF-TV-MAPAS-20261229.md`, suíte 500 passed, lote real em `magic/tv_mapas/teste_bigmap/zonemap/...`), pendente só a conferência visual do usuário.

## 2. Alternativas para definir «alta probabilidade» (avaliadas ANTES do código)

| Alternativa | mecanismo | risco / evidência atual | veredito preliminar |
|---|---|---|---|
| **A1** — gate binário D55 (`combined` / `quadrant`) como gatilho | liga HFT só quando D55 confirma | já medido em D56: `DROP` (perda de `n`, H1 negativo) | **rejeitada** (sem teste extra) |
| **A2** — score causal calibrado `p` (D55 + contexto R1) → gatilho `p ≥ τ` | modelo probabilístico com features só `≤ i`, OOS por folds, τ congelado antes do run | Fase 3 (`ANALISE-MODELO-DIRECAO-FASE3-20261228.md`): 0 barras contestadas por construção; AUC OOF 0,5705 e **decis não-monotônico** (decil mais baixo realiza 35,3% de alvo); `p≥0,5` reteve 50 sinais com **netR negativo** (−7,14R ind. / −11,54R `max_open=1`) | **pré-requisito obrigatório**: só avança se calibrar OOS |
| **A3** — usar `confidence`/`score` já emitido por `/score` (zone_model_v2) | sem modelo novo | modelo sob `ai_drift` (D54); score de zona ≠ probabilidade de alvo (Fase 3: `P(REJECT)` do v2 ≈ aleatório para TP antes de SL, AUC 0,4775) | **não usar sem auditoria de calibração** |
| **A4** — gestão de posição condicional (scale-out / trailing / piso de risco reforçado) quando D55 confirma, **dentro da R1** | não liga engine HFT; altera só saída/gestão por trade | D40 (`scale-out 50/50`) = FERRAMENTA, D41/D47 (`diag_angle`,`diag_reject`) = DROP empilhados; D50/D51 (piso `min_risk` 6,0) já é o único melhoramento causal promovido | **candidato mais barato**, testa-se primeiro em Python |
| **A5** — HFT como estratégia paralela com viés VisionMap | `InpHftUseVisionBias=true` + resolver Fase 2 | mudança de `InpStrategyMode`/magic/risco; sem OOS do HFT; **MQL5 pausada**; custos de spread/slippage de scalping não modelados no harness Python | **só após A2 verde e designação do usuário** |

**Decisão de desenho:** seguir a ordem **A2 (calibração) → A4/A5 (teste de execução/gestão condicional)**, nunca A1/A3. Se A2 falhar o critério de calibração, o projeto para antes de tocar em HFT.

## 3. Desenho de teste congelado (Fase A — Python, stream A, sem tocar MQL5)

1. **População e rótulo**: entradas R1 canônicas do harness de produção (`gen_mode_heuristic` + `filter_min_risk 6.0` + `ma_cross,ltf` + `hmin/p50`, `simulate(max_open=1, spread=0.20)`, `FeatureBuilder(m15, h1)` + `day_ids`, idêntico a `d55_causal_gate.py` / Fase 5). Rótulo `y=1` = TP antes de SL no walk de 96 barras SL-primeiro; nada de `label`, MFE/MAE pós-entrada nem features de barras `> i`.
2. **Score `p`**: features causais D55 (`quadrant`, `breakout`, `rsi14`, `poc` lookback 200, `angle_deg`, `lado`) + contexto R1 disponível na barra `i`. Modelo simples (logístico/Platt) com calibrador ajustado **só em `tr_val`** de cada fold, allowlist fechada, sem tuning no teste.
3. **OOS**: mesmos 10 folds mensais `2026-03..2026-12` da Fase 3/4, com **embargo ≥97 em `bar_index`** atravessando fins de semana, mais as 2 metades H1/H2 de D56. Reportar AUC, Brier e **monotonicidade por decil** (critério que derrubou a Fase 3).
4. **Critério de calibração (congelado antes do run)**: `AUC(model) > AUC(baseline_constante_por_fold)` em ≥ 8/10 folds · deciles monotônicos (sem decil inferior realizando mais alvo que o superior) · `p ≥ τ` com `τ` pré-registrado retém `n ≥ 50` entradas OOS. Se falhar → **`INSUFICIENTE`**, nada vai para `DECISIONS.md`, nada de HFT.
5. **Critério de lucro (D24 adaptado, congelado antes do run)**, no mesmo harness, contra B0:
   - variante **A4** (gestão condicional dentro do R1) e variante **A5** (execução HFT simulada sobre o mesmo sinal/lado, nunca trocando lado): `netR ≥ B0` **E** `PF ≥ B0` **E** `n ≥ 50` **E** `maxDD ≤ 1,2× B0`, **sem queda de `n`**, em H1 **e** H2 **e** `pooled_full`. KEEP exige `netR > B0` estrito.
   - **Custo HFT explícito**: o custo de scalping é maior que o de swing (spread efetivo, slippage, comissão, multiple pernas). Simular sensitivity de `spread ∈ {0,20, 0,30, 0,50}` + comissão por perna; se o edge só existir a spread 0,20 sem comissão → **não promover**.
   - Toda decisão de promoção passa pelo processo D24 e entra em `DECISIONS.md` como novo número (próximo livre D57), **sem alterar `DEFAULT_HEUR_GATES`, `DEFAULT_EXIT_*`, `/score` ou o EA sem pedido explícito**.

## 4. Fase B — MQL5 (somente se Fase A for verde + designação do usuário)

- `MQL5/**` está **pausada** (AGENTS §1.1) e com working tree sujo de outra sessão: nenhum edit, nenhuma compilação, nenhum run no tester nesta janela.
- Se autorizado: terminar os 5 passos da Fase 2 do handoff HFT, **corrigir a semântica de `signal.highProb`** (hoje = flag SWING, não probabilidade) antes de ligar qualquer gatilho condicional, definir magic/lotes/risco de um braço HFT sobre R1, compilar com log novo `0 errors` e validar OOS no tester antes de mudar `InpStrategyMode` default.
- `InpHftUseVisionBias` = filtro de direção já existente (`false` por padrão): não confundir com «ativação por alta probabilidade».

## 5. Parte (C) — resolução/ampliação de gráfico (caminho imediato, sem risco ao default)

- Ação: capturas via `VisionMap/study/Tradingview/tv.ps1` com **zoom/ampliação e resolução maiores** dos mapas de referência, e conversão pelo `tv_drawings_to_zonemap.py` já existente (validado no lote real de `teste_bigmap`); conferência visual do usuário em `overview.png`/`pages/page_*.png`.
- Critério de aceite: as zonas re-calibradas (LTA/LTB + níveis) são comparadas **no mesmo harness de B0** (`ref`, `big_view`, `bigmap`) antes de substituir qualquer zonemap em produção. Melhoria de calibração beneficia o próprio baseline, sem criar gate e sem mexer em `DEFAULT_*`.
- Estado atual: `Docs/status/HANDOFF-TV-MAPAS-20261229.md` §7 pendente (conferência visual do usuário); suíte VisionMap 500 passed; nada commitado.

## 6. Riscos principais

1. **Ilusão de probabilidade**: score não-calibrado ou `P(REJECT)` de zona tratado como probabilidade de alvo (já derrubou a Fase 3).
2. **Custo de execução escondido**: HFT paga spread/slippage por perna; ganho teórico em M15 pode virar prejuízo no tick real.
3. **Sobrevivência de regime**: D55 e a Fase 3 mostraram ganho em H2 com perda em H1; sem exigência de ambas as metades, o filtro só «funciona» no regime recente.
4. **Acoplamento indevido**: `signal.highProb` do HFT é flag SWING; reaproveitá-lo como probabilidade geraria wiring silenciosamente errado.
5. **Stream pausada**: tocar em `MQL5/**` sem designação / com working tree sujo viola §1.1 e arrisca sobrescrever WIP alheio.

## 7. Estado desta janela e próximo passo

- **Nesta janela:** só esta análise §4.1 + anúncio `STREAM A` no `dica.txt`. Nenhum código escrito, nenhum default/decisão alterado, `DECISIONS.md` segue em D56 (próximo livre D57), `MQL5/**` pausada e intocada, API `:8000` não mexida, `sync.ps1` pull OK (push falhou por rede, sem commit na janela), sujo alheio intacto.
- **Próximo passo (mediante confirmação do usuário):** (a) parte (C) — capturar/ampliar gráficos de referência e conferir as zonas no mesmo harness B0; e/ou (b) Fase A — implementar score causal `p` + testes + critérios congelados §3 em `VisionMap/python/`, rodar OOS e só então decidir se há base para Fase B (HFT). Commit/push **só com PEDIDO**, stage seletivo, nunca `git add -A`.
