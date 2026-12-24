# Auditoria Profunda de Performance — RUN R6 (VisionMap / XAUUSDc M15)

**Data:** 2026-12-20 (Dom)  
**Autor:** Stream B (Fortuna / sessão opencode)  
**Missão:** `R6-DEEP-AUDIT` — auditoria quantitativa **READ-ONLY** do R6.  
**Governança:** `AGENTS.md` — nenhum código, config, parâmetro, modelo, engine, Risk Engine, ZoneMap ou AURUM foi alterado. Nenhum trade foi colocado. Nenhum commit/reset/checkout/clean/`git add -A`. Único arquivo novo no repo: este relatório. Scripts auxiliares ficaram em `%TEMP%\opencode` (§15).

## 1) Resumo executivo

- O R6 foi **realmente positivo**: 249 trades, 124 vitórias / 125 derrotas, WR 49,80%, **+392,64 USD**, PF 1,62, DD máx. 76,80 USD (5,67%), saldo final 1 392,64.
- A reconciliação fechou exatamente: soma de `profit + swap` dos 249 exits = **392,64**; soma sem swap = 395,62; os **-2,98** são **6 swaps** em posições BUY que ficaram overnight.
- O lucro não veio de “muitos acertos”: veio de **42 saídas por TP** (+697,20; 41 vencedoras) compensando **207 saídas por SL** (-304,56; das quais 83 foram vencedoras por trailing, somando +324,32).
- **BUY gerou 244,78 (62,3% do lucro) e SELL 147,86 (37,7%)**. BUY teve WR 54,84% / PF 1,886; SELL WR 44,80% / PF 1,419. Contudo, a diferença **não é estatisticamente confirmada** (MW p=0,169; IC bootstrap da diferença de média [-1,37; +2,98]).
- Perdas concentraram-se em poucos bolsões: **SELL H6 (-35,98)**, **SELL D2 (-18,07)**, **SELL H17 (-17,33)** e **BUY H5 (-11,88)** — juntos -83,26, e em 5 sequências ≥5 derrotas entre 08 e 10/12.
- Sinal exploratório mais forte: **SELL com tendência M15 de 4 barras anterior alta perdeu** (-106,06 em 26 trades, WR 23,1%; p=0,00264, q_BH=0,0119), mas cobre só 195/249 trades e é pós-hoc — **não autoriza filtro operacional**.
- Conclusão: R6 lucrou pela assimetria TP/trailing, não por vantagem direcional comprovada. **Nada deve ser alterado com base neste único run.**

## 2) Escopo, fontes e integridade

| Fonte | Uso | Observação |
|---|---|---|
| `C:\Users\Fortuna\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\quan5_fortuna_trades_r6.htm` | Fonte primária de ordens/deals/saldo | 596 090 B, gerado 2026-12-20 00:27:29; XAUUSDc M15, 2026.11.25–2026.12.19; `InpStrategyMode=7`, `InpAIScoreMin=0.0`. |
| `dica.txt:7`, `dica.txt:36` | Baseline declarada | 249 trades, 124W/125L, PF 1,62, +392,64, DD 5,67%/6,16%, Sharpe 14,56, Recovery 4,68. |
| `C:\Users\Fortuna\AppData\Local\Temp\opencode\quan5_fortuna_tester_r6.ini` | Config do run | `InpAIScoreMin=0.0`; sem filtro adicional. |
| `C:\Users\Fortuna\AppData\Local\Temp\opencode\quan5_fortuna_tester_r7.ini` | Contexto apenas | **Sem relatório htm localizado**; R7 não foi misturado com R6. |
| `C:\Users\Fortuna\AppData\Roaming\MetaQuotes\Tester\53785E099C927DB68A545C249CDBCE06\Agent-127.0.0.1-3000\MQL5\Files\MT5Robot_2026-11-25-csv` | Log de eventos do EA | 666 eventos; usado para contagem de bloqueios. |
| `VisionMap/python/artifacts/zone_decisions_tester.csv` | Features do scorer | 1 500 linhas, 165 `bar_time`, `action=REJECT` em todas; `outcome`/`correct` vazios. |
| `dataset\XAUUSD_M15.csv` | Regime M15 parcial | Termina em 2026-12-15; 195/249 trades com barra correspondente. |

**Validação estrutural:** 498 ordens = 249 entradas + 249 saídas; 498 deals (249 `in`, 249 `out`); todas `filled`; 249 trades reconstruídos; 0 breakeven. Razão contrato/preço mediana 1,000038 (p5/p95 0,99276/1,00425); `risk_price` presente e >0 em 249/249. Única linha de deals ignorada é a linha `balance` inicial de 1 000,00 sem `order id`.

## 3) Reconciliação financeira (por que 395,62 ≠ 392,64)

| Item | Valor |
|---|---|
| Soma de `profit` dos 249 exits | 395,62 |
| Swaps em 6 exits BUY | -2,98 |
| Soma de `profit + swap` | **392,64** |
| Saldo final no relatório | **1 392,64** |
| Lucro bruto / perda bruta reconstruídos | 1 021,59 / -628,95 |
| PF reconstruído | 1,6243 → 1,62 no cabeçalho |

Os 6 swaps (todos em saídas `sell` de posições **BUY**) ocorreram em 2026-11-26, 2026-12-04, 06, 09, 10 e 13: -0,52 / -0,54 / -0,37 / -0,69 / -0,46 / -0,40. Comissão = 0,00 em todas. **Não há mistério contábil**: a divergência preliminar de 2,98 era swap, não erro de parse.

## 4) Decomposição do resultado — o que realmente pagou a conta

| Tipo de saída | n | Vitórias | Derrotas | Líquido | Média vencedora | Média perdedora |
|---|---:|---:|---:|---:|---:|---:|
| `tp` | 42 | 41 | 1 | **+697,20** | +17,01 | -0,07 (swap) |
| `sl` | 207 | 83 | 124 | **-304,56** | +3,91 | -5,07 |
| Total | 249 | 124 | 125 | **+392,64** | +8,24 | -5,03 |

- As **83 saídas por SL com lucro** (trailing) somam **+324,32** (média +3,91; min +0,24; max +18,37) — **82,6% do lucro líquido**. Sem elas o R6 teria +68,32. Isto é descritivo da mecânica de saída, **não** uma recomendação de filtro.
- A perda bruta está concentrada nas 124 saídas `sl` derrotadas; o payoff global (1,64) só supera 1 porque as 42 saídas `tp` têm média +17,01.
- Melhor trade: **BUY H13, 2026-12-03 01:15, +32,18, TP**. Pior trade: **BUY H10, 2026-12-17 21:00, -16,74, SL**.
- Recovery recalculado = 5,113; cabeçalho diz 4,68 — diferença de definição, sem impacto nas conclusões.

## 5) Direção — BUY vs SELL

| Lado | n | W/L | WR | Líquido | PF | Média | Mediana | Avg win | Avg loss | Expectativa R | Mediana R |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BUY | 124 | 68/56 | 54,84% | **244,78** | 1,886 | +1,974 | +0,375 | +7,66 | -4,93 | +0,4231 | +0,0643 |
| SELL | 125 | 56/69 | 44,80% | **147,86** | 1,419 | +1,183 | -1,080 | +8,94 | -5,11 | +0,3923 | -1,000 |

- IC Wilson da WR: BUY 46,07–63,32%; SELL 36,37–53,54% — **sobrepõem-se**.
- Welch p=0,488; Mann-Whitney p=0,169; teste de proporção p=0,113; bootstrap 5 000 amostras da diferença de média BUY−SELL: IC95 **[-1,374; +2,983]**.
- Conclusão: BUY foi **melhor no resultado realizado**, mas **não há evidência suficiente** para dizer que “BUY é melhor que SELL” de forma estável. Diferença de R médio = +0,031 R a favor de BUY.

## 6) Zonas

| Lado / tipo | n | W | Líquido | Média | WR |
|---|---:|---:|---:|---:|---:|
| BUY horizontal | 105 | 55 | +202,97 | +1,933 | 52,4% |
| SELL horizontal | 101 | 48 | +182,71 | +1,809 | 47,5% |
| BUY diagonal | 19 | 13 | +41,81 | +2,201 | 68,4% |
| SELL diagonal | 24 | 8 | **-34,85** | -1,452 | 33,3% |

**Piores zonas por líquido:** SELL H6 -35,98 (n11, 3W/8L, PF 0,285, avg -3,27, DD interna 67,97/5,03%); SELL D2 -18,07 (n5, 1W/4L); SELL H17 -17,33 (n7, 2W/5L); SELL D7 -13,41 (n3, 0W); SELL D11 -12,51 (n3, 0W); BUY H5 -11,88 (n9, 2W/7L).

**Melhores zonas:** SELL H8 +79,76 (n8); BUY H13 +46,49 (n11); SELL H12 +43,81 (n12); BUY D6 +36,69 (n6); BUY H14 +34,78; BUY H17 +31,41; SELL H10 +28,77; BUY H16 +28,11; BUY D7 +27,59; BUY H8 +27,19.

- SELL diagonal vs SELL horizontal: p=0,106, q_BH=0,211 → **exploratório, não significativo após correção**.
- Zonas são identificadas pelo comentário (`zon`/`zo`/`zone`, 28 zonas distintas). Não há persistência consistente testada fora do R6: remover as 4 piores zonas elevaria o líquido para 475,90 **apenas in-sample**.

## 7) Saídas, duração e conversão R

- Bins R (limites -2, -1, 0, 1, 2): `0, 11, 114, 61, 21, 42`. Ou seja: 11 trades < -2R, 114 entre -2R e -1R, 61 entre -1R e 0, 21 entre 0 e 1R, 42 > 2R.
- Bins de P&L USD: `3, 64, 30, 28, 37, 22, 22, 43` para `[-∞,-10),[-10,-5),[-5,-2),[-2,0),[0,2),[2,5),[5,10),[10,∞)`.
- Duração mediana: vencedoras **48,39 min**, perdedoras **19,58 min**; Mann-Whitney p=1,4e-13. Diferença é em grande parte **mecânica** (TP/trailing deixam a posição correr; SL cedo encerra), por isso classificada como **D — não filtrável**.
- Max streak: 9 vitórias consecutivas; 7 derrotas consecutivas.
- DD máx.: 76,80 USD (5,67%). Pico 1 355,34 em 2026-12-08 00:15 → vale 1 278,54 em 2026-12-10 14:30 → recuperação em 2026-12-14 08:30.

## 8) Tempo (hora/dia da semana — hora do servidor MT5)

| Piores horas (servidor) | n | Líquido | WR |
|---|---:|---:|---:|
| 00h | 12 | -21,28 | 33,3% |
| 21h | 7 | -19,09 | 57,1% |
| 06h | 17 | -19,04 | 41,2% |
| 09h | 7 | -14,62 | 28,6% |
| 23h | 12 | -12,46 | 25,0% |

| Melhores horas | n | Líquido | WR |
|---|---:|---:|---:|
| 01h | 16 | +51,26 | 56,3% |
| 03h | 12 | +50,36 | 58,3% |
| 07h | 12 | +49,71 | 58,3% |
| 05h | 9 | +48,35 | 66,7% |
| 11h | 9 | +45,55 | 55,6% |

- Dia: Thursday +115,61 (n53), Friday +101,56 (n48), Monday +101,76 (n38), Wednesday +81,96 (n57); **Tuesday +2,36 (n50, WR 38%)** e Sunday -10,61 (n3) são os piores.
- **Timezone não confirmado.** Não rotular como Ásia/Londres/NY; os buckets acima são apenas hora naive do relatório MT5.
- Equidade acumulada por semana ISO: W48 +125,69 → W49 +323,38 → W50 +326,06 → W51 +392,64. Séries em terços sequenciais (sem split aleatório): média BUY 3,56 → 1,79 → 0,67; SELL 1,00 → 1,21 → 1,35 — vantagem BUY **enfraquece** ao longo do run.

## 9) Features do scorer — disponibilidade real

| Feature/hipótese | Status no R6 | Evidência |
|---|---|---|
| H1 bias | **Indisponível** para quase todo o run | `zone_decisions_tester.csv` junta só **6/249 trades**, todos BUY e todos vencedores (4 H1=+1, 2 H1=-1). Zero SELL. |
| BOS M15 / CHoCH M5 | **Indisponível** | Não há coluna por trade; `features_json` cobre apenas as 6 linhas acima. |
| Qualidade S/R | **Parcial** | ID de zona disponível nas 249 entradas; análise da §6. Sem score de qualidade/força. |
| Spread | **Indisponível** | Sem coluna de spread no htm; não inferir de swap. |
| ATR/volatilidade do scorer | **Praticamente indisponível** | 6 joins com ATR idêntico (6,99); estratificação impossível. |
| Swap/custo | **Disponível** | -2,98 em 6 BUY; ver §3. |
| Duração/saída | **Disponível** | Ver §4 e §7. |

Pipeline real confirmado (claims de `score_bridge.py` estão erradas): `PythonAI/api/routes/ai.py`, `VisionMap/python/live_features.py`, `VisionMap/python/score_one.py`, `VisionMap/python/heur_gates.py`, `VisionMap/python/signal_r1.py`.

## 10) Regime via dataset M15 (cobertura parcial)

Matching por timestamp arredondado à barra M15 e preço dentro de ±8: **195/249 trades**, até 2026-12-15 (o dataset termina aí; símbolo `XAUUSD`, não `XAUUSDc`).

| Regime (retorno M15 das 4 barras anteriores) | Lado | n | Líquido | Média | WR |
|---|---|---:|---:|---:|---:|
| Alta (> +0,15%) | BUY | 41 | +72,58 | +1,77 | 53,7% |
| Alta | **SELL** | 26 | **-106,06** | **-4,08** | **23,1%** |
| Baixa (< -0,15%) | BUY | 17 | -9,91 | -0,58 | 52,9% |
| Baixa | SELL | 45 | +133,14 | +2,96 | 46,7% |
| Lateral | BUY | 31 | +139,78 | +4,51 | 64,5% |
| Lateral | SELL | 35 | +60,55 | +1,73 | 51,4% |

- ATR terços: BUY baixa +44,26 / média +67,29 / alta +90,90; SELL baixa +54,35 / média +2,26 / alta +31,02.
- Retorno futuro de 4 barras não separou vencedores de perdedores (p=0,803) — **sem evidência de que o sistema “preveja” o movimento seguinte**.
- Este é o sinal mais forte do audit, mas é **pós-hoc e parcial**; classificado como **B**, não como confirmação.

## 11) Hipóteses A–E (rótulos operacionais desta auditoria)

Escala: **A** = confirmado com dados completos e teste pré-registrado; **B** = sinal estatístico exploratório/pós-hoc; **C** = parcial/insuficiente; **D** = mecânico, não acionável como filtro.

| Hipótese | Veredito | Justificação |
|---|---|---|
| **A** — Viés H1 / BOS M15 / CHoCH M5 explica as perdas | **C** | Sem cobertura: 6/249 joins, todos BUY vencedores. Nada pode ser afirmado. |
| **B** — Qualidade/zona explica as perdas | **B** | SELL H6/D2/H17 e BUY H5 concentram -83,26; SELL diagonal -34,85. q_BH=0,211 para diagonal — direção plausível, não confirmada. |
| **C** — Custos explicam as perdas | **C** (swap medido) / **E** (spread) | Swap -2,98 (0,76% do lucro); spread ausente. Custos **não** explicam o padrão de perdas. |
| **D** — Regime tendência/volatilidade explica as perdas | **B** | SELL contra alta M15 de 4 barras: -106,06, q_BH=0,0119, mas só 195 trades e pós-hoc. |
| **E** — Duração/trailing explica os resultados | **D** | Vencedoras duram mais (p=1,4e-13) por mecânica de TP/trailing; filtrar por duração cortaria vencedores. |

## 12) Testes estatísticos e correções

| Teste | p | q_BH | Leitura |
|---|---:|---:|---|
| Duração vencedoras vs perdedoras | <1e-4 | 0,0000 | Mecânico; ver hipótese E. |
| SELL em tendência alta (M15 4 barras) | 0,00264 | **0,0119** | Exploratório; único sinal sobrevive a BH. |
| SELL H6 vs restante | 0,08522 | 0,2111 | Não significativo. |
| SELL diagonal vs horizontal | 0,10584 | 0,2111 | Não significativo. |
| BUY H5 vs restante | 0,12809 | 0,2111 | Não significativo. |
| BUY vs SELL (P&L, MW) | 0,16878 | 0,2111 | Não significativo. |
| SELL D2 / H17, BUY lateral | ≥0,17361 | ≥0,2111 | Não significativo. |

Correção: Benjamini–Hochberg sobre 9 testes. Nenhuma afirmação de causalidade; nenhuma validação fora da amostra; nenhum split aleatório de série temporal.

## 13) Estabilidade, sensibilidade e clusters de perda

- Remover os piores 1/3/5/10 trades eleva o líquido para 409,38 / 434,94 / 454,33 / 500,92 e o PF para 1,669 / 1,741 / 1,801 / 1,962 — mostra que o resultado depende de poucos outliers positivos e negativos, não de uma ampla margem.
- Cinco sequências ≥5 derrotas, todas em 08–10/12, com zonas H5/H6/D11/D13. Exemplos: 08/12 00:45–06:45 (6 derrotas, H6/H5); 09/12 03:15–07:45 (7 derrotas); 10/12 12:00–14:30 (D11/D5).
- O DD máx. ocorre exatamente nesse cluster (08/12→10/12), recuperado em 14/12. Isto é **agrupamento temporal real**, não ruído isolado.
- Eventos do EA: 666 = 249 `ORDER_PLACED` (todos `VISIONMAP: VISIONMAP`) + 417 `RISK_BLOCK`; bloqueios: 298 `Max open trades reached (1)`, 61 `Gann line blocks dir -1`, 58 `Gann line blocks dir 1`. Ou seja, a restrição dominante foi **concorrência de 1 trade aberto**, não um filtro direcional.

## 14) Por que o R6 ganhou / onde perdeu — síntese

**Ganhou porque:**
1. 41 saídas TP com média +17,01 geraram +697,20.
2. 83 saídas SL vencedoras por trailing geraram +324,32.
3. BUY entregou 62,3% do lucro com WR e PF nominalmente melhores.
4. Zonas horizontais (principalmente SELL H8/H12 e BUY H13/H14/D6) compensaram os bolsões negativos.

**Perdeu onde:**
1. 124 SL derrotados com média -5,07; pior trade -16,74 (BUY H10).
2. SELL H6 (-35,98), SELL D2 (-18,07), SELL H17 (-17,33), BUY H5 (-11,88).
3. Cluster 08–10/12 com 5 sequências ≥5 derrotas e DD de 5,67%.
4. SELL em regime de alta M15 recente (-106,06 em 26 trades) — sinal exploratório.
5. Swap overnight em 6 BUY (-2,98) — pequeno, mas explica a diferença contábil.

## 15) Limitações, artefactos e próximos passos (sem alteração operacional)

**Limitações críticas:** amostra única; sem timezone; features H1/M15/M5 e spread ausentes; regime M15 cobre 78% dos trades e termina 4 dias antes do fim; sinais pós-hoc; compensações múltiplas aplicadas; sem validação walk-forward/out-of-sample; R convertido por risco de SL com contrato ~1,0 mas sem confirmação de corretagem; não promover nada para o bot sem decisão humana.

**Artefactos temporários (fora do repo):**
- `C:\Users\Fortuna\AppData\Local\Temp\opencode\analyze_r6.py`
- `C:\Users\Fortuna\AppData\Local\Temp\opencode\audit_r6.py`
- `C:\Users\Fortuna\AppData\Local\Temp\opencode\audit_r6_out.txt`

**Próximos passos propostos (dependem de autorização):**
1. Capturar H1 bias, BOS M15, CHoCH M5, spread e ATR por trade para um R6 equivalente completo; só então testar as hipóteses A/C.
2. Pré-registrar e testar fora da amostra as duas hipóteses B/D: “SELL diagonal é fraco” e “SELL contra alta M15 de 4 barras é fraco”, em vários símbolos/períodos, com BH e walk-forward sequencial.
3. Comparar versões com/sem swap e com trailing desligado apenas como diagnóstico; **não** transformar duração em filtro.
4. Nenhuma alteração de engine, gates, zonas, risco ou parâmetros até decisão explícita do usuário/CEO.

**Estado operacional:** nenhuma mudança de código/parâmetro/trading realizada; `.\sync.ps1` executado no início da sessão (`Already up to date.` / `Everything up-to-date.`); worktree pré-existente sujo foi preservado; nada foi commitado.
