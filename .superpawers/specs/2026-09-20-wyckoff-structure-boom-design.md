# Design - Estrutura Wyckoff + LTB/LTA + Janela de Boom (Gate de Fase)

**Data:** 2026-09-20
**Branch:** `feature/boom-strategy`
**Status:** Aprovado pelo usuario (brainstorming)

---

## 1. Contexto e Motivacao

O bot BOOM leva muitos losses em **zonas (estruturas) de acumulacao**: dentro de
uma faixa horizontal os setups long pos-mark entram em churn e saem por SL
repetidamente. Hoje nao existe reconhecimento de estrutura/fase - o EA so conhece
pivos, zonas e sweeps pontuais.

O gate de horario pos-boom aceita entradas **ate o proximo mark**
(`IsPostBoomWindowUntilNextMark` full-cycle): praticamente os 45 min do ciclo sao
janela, o que nao respeita os horarios de boom do usuario.

Objetivos do usuario:
1. Estrategia **Wyckoff** acoplada: entender a fase (acumulacao/distribuicao/
   tendencia) e nao comprar churn em acumulacao nem entrar em topo.
2. O bot **desenhar LTB e LTA** (linhas de tendencia baixa/alta) no grafico.
3. **Respeitar horarios de boom**: entrar so na janela pos-mark, nunca no ciclo.

## 2. Decisoes do usuario (brainstorming, 2026-09-20)

1. **Gate de fase (duro):** fase `ACCUMULATION` ou `DISTRIBUTION` -> **nenhuma**
   entrada de boom. Volta a operar quando a fase vira `MARKUP`/`MARKDOWN`
   (rompimento confirmado). Eventos Wyckoff servem **apenas** para detectar a
   fase - nao liberam trade dentro da zona (sem excecao Spring).
2. **LTB/LTA = linhas de tendencia** desenhadas como `OBJ_TREND`, atualizadas a
   cada barra M15.
3. **Janela pos-boom limitada:** entrada somente em `[1,5 min, 15 min]` apos o
   mark (`InpBoomWindowMaxMin = 15`), em todos os modos (inclui EMA-cross).
4. **Abordagem:** arquitetura A (modulo `StructureContext`) com a **taxonomia
   Wyckoff completa (C)** como motor de deteccao de fase.

## 3. Arquitetura

Novo `MQL5/Indicators/StructureContext.mqh` (espelho
`PythonAI/strategies/boom/structure_context.py`), calculado no **M15**
(`iHigh/iLow, PERIOD_M15`; grafico e estrategia continuam no M5), avaliado a cada
fechamento de barra M5.

```
pivos M15 (janela 2-2, mesma mecanica de COrderBlock/CSweepDetector)
  -> LTA (liga fundos ascendentes) e LTB (liga topos descendentes)
  -> faixa [baixo..topo], altura, toques por linha
  -> maquina de fase Wyckoff (regras numericas M15)
  -> Phase() / IsEntryBlocked()
```

**Interface publica (MQL5):**
- `enum STRUCTURE_PHASE { PHASE_UNKNOWN, PHASE_DECLINE, PHASE_ACCUMULATION, PHASE_DISTRIBUTION, PHASE_MARKUP, PHASE_MARKDOWN };`
- `bool StructureContext::Update(const datetime t)` - recalcula ao fechar barra M5.
- `STRUCTURE_PHASE Phase() const;`
- `bool IsEntryBlocked() const;` - true so em `ACCUMULATION`/`DISTRIBUTION`.
- `bool DrawObjects(void);` - desenha LTB, LTA, zona e rotulo de fase.
- `double LtaLevel() const; double LtbLevel() const;` - niveis p/ logs/backtest.

## 4. Fases e regras numericas (maquina no M15)

| Fase | Significado | Gate |
|---|---|---|
| `PHASE_UNKNOWN` | estrutura insuficiente (< N pivos / faixa nao formada) | **nao bloqueia** |
| `PHASE_ACCUMULATION` | faixa horizontal apos declinio (fundo) | **bloqueia** |
| `PHASE_DISTRIBUTION` | faixa horizontal no topo | **bloqueia** |
| `PHASE_MARKUP` | acumulacao rompida (SOS/LPS confirmados) | abre |
| `PHASE_MARKDOWN` | distribuicao rompida (SOW/LPSY confirmados) | abre |
| `PHASE_DECLINE` | tendencia de queda sem faixa | abre |

**Acumulacao** (volume = tick volume M15):
- `PS` support preliminar; `SC` selling climax (maior barra de forca da queda +
  spike de volume); `AR` automatic rally saindo do fundo do SC;
- `ST` secondary test (retest do fundo com range/volume menores);
- `SPRING` (penetra o fundo do SC e **fecha de volta**) ou `Test`;
- `SOS` sign of strength (barra forte fechando **acima do topo do AR** ou do 50%
  da faixa); `LPS` last point of support (fundo ascendente acima do suporte);
- Transicao p/ `MARKUP`: `SOS` no M15 **e** `close M5 alem da LTA` por
  `>= InpStructureBreakoutAtrMult * ATR5` em `InpStructureBreakoutBars` closes M5
  consecutivos.

**Distribuicao**:
- `BU` buying climax (spike no topo); `BC/AR`; `ST`;
- `UT`/`UTAD` (penetra o teto e fecha de volta);
- `SOW` sign of weakness (fecha abaixo do meio/do suporte); `LPSY` (topo
  descendente abaixo da resistencia);
- Transicao p/ `MARKDOWN`: `SOW` no M15 **e** `close M5 alem da LTB` por
  `>= mult * ATR5` em N closes M5 consecutivos.

**Como a faixa vira ACC vs DIST (regra deterministica):** faixa valida formada
apos um declinio de H barras (ultimo oscilador maior caiu) e com `SC` presente ->
`ACCUMULATION`; apos um markup e com `BU` presente -> `DISTRIBUTION`. Se nenhum
dos dois eventos for identificavel, o nivel da faixa decide: faixa na metade
inferior do ultimo grande swing (abaixo de 50% do range do swing) -> `ACCUMULATION`;
metade superior -> `DISTRIBUTION`.

**Histerese / anti-flip:** so sai da faixa com evento de rompimento +
confirmacao (N closes M5 + distancia minima). ACC/DIST persistem apesar de ruido
interno. `UNKNOWN` assume a faixa assim que ela fica valida (nada presumido sem
dados). As linhas LTA/LTB sao extrapoladas linearmente entre barras M15 (slope do
ultimo M15 fechado) - o fechamento M5 e comparado contra o valor extrapolado.

## 5. Gate na estrategia BOOM

```
L1 CLOCK      -> janela pos-boom LIMITADA (1,5..15 min)  [secao 7]
L2 STRUCTURE  -> Phase() ACC/DIST ? BLOQUEIA : PROSSEGUE   (novo gate)
L3 CONTEXTO   -> bias H1 (peso) + SMA9/SMA21 M5 (lado)
L3 CONFLUENCIA-> sweep / volatilidade / POC / OB-Fib (qualquer 1)
L4 -> cria TradeSignal
```

- Bloqueio: nenhum sinal criado quando `IsEntryBlocked()`. Log:
  `[Structure] phase ACC/DIST - boom entry blocked` + linha CSV `STRUCTURE_BLOCK`
  (FileLogger).
- Input `InpStructureGate = true` (bool) liga/desliga sem descompilar.
- Posicoes abertas **nao** sao afetadas por mudanca de fase (TP/SL/StopEquity
  seguem gerenciando) - gate de nova entrada apenas.
- `PHASE_UNKNOWN` -> nao bloqueia (EA nunca para de operar por falta de estrutura).

## 6. LTB/LTA + visual

- `OBJ_TREND` **Q5_LTA** - liga fundos ascendentes (cor clara/azul).
- `OBJ_TREND` **Q5_LTB** - liga topos descendentes (vermelho).
- `OBJ_RECTANGLE` **Q5_ZONE** - destacar a faixa ACC/DIST atual (translucida).
- Rotulo de fase no canto (padrao InfoPanel): `STRUCTURE: ACCUMULATION`.
- Objetos recriados a cada barra M15 nova / mudanca de fase; sem interacao manual.

## 7. Janela pos-boom limitada

- Input `InpBoomWindowMaxMin = 15` (minutos).
- Gate L1 passa a usar a variante bound:
  `IsPostBoomWindowUntilNextMark(time, waitMinutes = 1.5, maxWindowMinutes = InpBoomWindowMaxMin)`.
- Todos os modos (split e EMA-cross). `maxWindow <= 0` preserva o comportamento
  antigo (fallback full-cycle).
- Resultado: entradas restritas aos minutos apos o mark; fim do "ciclo aberto".

## 8. Inputs novos

| Input | Default | Descricao |
|---|---|---|
| `InpBoomWindowMaxMin` | 15 | Janela maxima pos-mark p/ entrada (min) |
| `InpStructureGate` | true | Liga/desliga o gate de fase |
| `InpStructurePivotWindow` | 2 | Janela esq/dir dos pivos M15 |
| `InpStructureMinTouches` | 2 | Toques min por linha p/ validar faixa |
| `InpStructureRangeAtrMult` | 1.5 | Altura max da faixa vs ATR M15 |
| `InpStructureBreakoutAtrMult` | 0.3 | Dist. min do close alem da linha (x ATR5) |
| `InpStructureBreakoutBars` | 2 | Closes M5 consecutivos p/ confirmar rompimento |

## 9. Testes e validacao

**Mirror Python + `pytest`:**
- Pivos/fundos/topos; inclinacao e logica de LTA/LTB (slope).
- Deteccao de faixa (altura <= `1.5 x ATR15`, toques >= 2).
- Serie sintetica de acumulacao: declinio -> `SC` -> `AR` -> `ST` -> `Spring` ->
  `SOS` -> `MARKUP` (assercoes das fases intermediarias).
- Serie sintetica de distribuicao: topo -> `UT/UTAD` -> `SOW` -> `MARKDOWN`.
- `IsEntryBlocked()`: false em UNKNOWN/MARKUP/MARKDOWN/DECLINE; true em ACC/DIST.
- Histerese: 1 close alem da linha NAO flips; N closes flips.

**MQL5:** compile CLI com **0 erros** (16 warnings pre-existentes aceitos);
`.ex5` regenerado e espelhado no Terminal Experts.

**Backtests (Tester):**
- Janela **2025.01.01 -> 2025.12.20** (onde ocorreram os losses de acumulacao).
- Janela do plano **2026.01.01 -> 2026.09.20**.
- Criterios: `STRUCTURE_BLOCK` nas zonas ACC/DIST; entradas nessas zonas ~ 0; sem
  piora material fora da zona vs baseline ($77.43 em 2025; 116.39 no teste 2026
  pre-EMERGENCY); nenhuma entrada > 15 min apos o mark.

## 10. Fora de escopo / riscos

- **Fora:** gestao de saida por fase; mudanca na confluencia; dados OHLC de maior
  TF; volume transacional (usa tick volume).
- **Riscos:** reducao de sinais legitimos dentro de ranges (mitigado por
  `UNKNOWN` nao bloquear e histerese); a linha de tendencia tradicional e anual
  (regras numericas, sem desenho manual) - validar nos backtests.