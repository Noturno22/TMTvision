# Design — Filtro de Entrada Pós-Boom (Substitui L3/L4)

**Data:** 2026-09-20
**Branch:** `feature/boom-strategy`
**Status:** Aprovado pelo usuário (brainstorming)

---

## 1. Contexto e Motivação

O teste 3 (2026-01-01 → 2026-09-20, build novo) revelou que o gate clássico
estrangula o boom: dos 245 `L1 post-boom full-cycle` válidos, **157 morreram em
"no FVG zone (bear)"** e 18 no candle → apenas **7 sinais** (todos short, mesmo
dia), 1 TP / 6 SL, final 116.39 USD após `EMERGENCY SHUTDOWN` em 04-01.

Problemática confirmada:
- O FVG M15 é raro e recessivo: 0 bull observado em janeiro; «bias» H1 preso em bear.
- Exigência de todos os layers (FVG + candle pin/engulfing + momentum) gera
  clusters de um lado só e atrasa/deixa de operar os booms reais.
- O usuário definiu: **todo boom principal (`:00`) e sub-boom é importante e deve
  gerar trade** — continuação, reversão para entrada, ou saída — e o filtro não
  pode impedir o boom de operar.

### Decisões do usuário (brainstorming, 2026-09-20)

1. **Gatilho:** depois que o boom bate (mark), **esperar 1,5 a 15 min** e então
   verificar as condições de entrada.
2. **Sinais (qualquer 1 válido basta para operar):**
   1. Limpeza de liquidez (sweep)
   2. Volatilidade do momento
   3. POC do volume profile da sessão anual diária — mitigado
   4. Mitigação de order block nos níveis de **Fibonacci 88%/95%** do swing
      retracement (OB da base)
3. **Lado do trade:** quem define long/short é o **cruzamento SMA9×SMA21 no M5**
   (direção) — MAS a condição de entrada é unária: se **um** sinal válido estiver
   presente, decide-se a operação (não exige todos).
4. **Viés H1:** vira *peso/confirmação*, não gate obrigatório (decisão do usuário).

---

## 2. Arquitetura da Decisão (contorno novo de EvaluateInternal)

Cada barra M5 no mod BOOM roda o ciclo em 2 camadas:

```
L1 CLOCK  → mark(p) disparou há [1,5 min, 15 min]  (janela pós-boom)
L2 CONTEXTO:
   - viés H1 (SMA21×SMA210 + dead-zone ATR, `BiasDirection`) → peso (não gate)
   - SMA9×SMA21 M5 → define o lado long/short no momento (reusa `EvaluateEmaCross`)
L3 CONFLUÊNCIA (qualquer 1 dispara ENTRY):
   a) Sweep de liquidez recente (≤ N min) na direção contrária
   b) Volatilidade do momento (expansão ATR/range pós-boom)
   c) POC do VolumeProfile da sessão — mitigado
   d) Order block da base do swing retraído no nível Fib 88% ou 95%
L4 → cria TradeSignal (entrada = close atual, SL no OB/extremo + ATR5, TP swing)
```

Regra: se `L1` OK **e** `L3` tem **pelo menos um** dos 4 sinais válido →
operação. O lado vem do cruzamento SMA9×SMA21 no M5 no fechamento da barra.

---

## 3. Sinais de Confluência (L3)

### (a) Sweep de Liquidez

- Detecção: pivots em M5 (raiz esquerda/direita 2, como `structure.py`), sweep =
  preço rompeu o extrema de um pivot e **fechou** de volta para dentro
  (`_pivots` + `find_sweeps` na Python).
- Janela: sweep ocorrido nos últimos `InpBoomSweepMinutes` **antes** do
  fechamento da barra avaliada (padrão: 15 min).
- Importância: confirma que a reposição de liquidez aconteceu (o «plugin» do
  boom sucou o outro lado).

### (b) Volatilidade do Momento

- Referência: range do candle do mark (alta-baixa) ou banda ATR(5).
- Condição: barra atual fecha fora do range do boom (breakout) **ou** ATR5 de
  contrato > `InpBoomVolExpansionMult` × ATR5 pré-boom (expansão de momento).
- Direção: breakout para cima → long; para baixo → short (coerente com o lado
  do SMA cross — o lado final é definido em L2).

### (c) POC do Volume Profile (sessão)

- Calculado sobre a sessão diária (desde 00:00), consistente com o VWAP de
  sessão existente (`CVWAPCalculator`/`vwap_session`).
- POC = nível de preço com maior volume acumulado na sessão.
- Mitigado = preço **retomou e fecha além do POC** da sessão:
  - acima do POC → viés long
  - abaixo do POC → viés short
- Implementação: componente novo `CVumeProfile` (port Python) alimentado por
  barras M5 (volume ticks). Fallback em dados OHLCV do tester.

### (d) Order Block + Fibonacci 88%/95%

- OB = **última vela da base** que deu origem ao swing (a vela oposta ao
  movimento), no timeframe M15 (mesmo do BuildFVGs).
- Swing: pivots M15; swing = último pivô→close (retracement do swing anterior).
- Fibonacci: níveis 88% e 95% do swing (0 = início, 100 = fim).
- Condição: preço **mitiga** a zona OB (toca/entra nela) na faixa do nível
  88–95% do retracement e reage (dobra/vela de rejeição).
- Direção: OB bull (base de alta) → long; OB bear → short.
- Port: `find_order_blocks` + `fib_retracement` no Python
  (`PythonAI/strategies/boom/confluence.py`).

---

## 4. Saída (modelo de trade)

- Entrada: close da barra M5 avaliada (live bid/ask).
- SL: extremo oposto da zona OB (ou extremo do sweep) **+ buffer ATR5**
  (`m_slBufferATR`), reutilizando o modelo AURUM.
- TP: swing de liquidez (`TargetSwings`), RR ≥ `InpBoomMinRR` (1.5).
- Gestão pós-entrada: `BoomManager` continua intacto (estados de ciclo,
  adições, break-even).

---

## 5. Parâmetros Novos (RobotConfig.mqh)

Reutiliza parâmetros existentes onde já há coincidência; adiciona só o que falta:

```mq4
// Reutilizados (já existem em RobotConfig.mqh)
input int    InpBoomEntryWindowMin = 5;    // min pós-mark p/ iniciar avaliação (usa este)
input int    InpBoomWindowMaxMin   = 15;   // min pós-mark p/ encerrar janela
input double InpBoomMinRR          = 1.5;  // min risk:reward
input bool   InpBoomUseEmaCross    = false; // passa a ser ignorado na entrada
```

```mq4
// Novos
input int    InpBoomSweepMinutes     = 15;  // janela de sweep de liquidez (min)
input double InpBoomVolExpansionMult = 1.5; // expansão de ATR p/ volatilidade pós-boom
input double InpBoomOBLevel1         = 0.88; // Fib nível inferior do OB
input double InpBoomOBLevel2         = 0.95; // Fib nível superior do OB
input bool   InpBoomUseH1BiasWeight  = true; // viés H1 como peso (não gate)
```

Observações de implementação:
- Avaliação ocorre a cada fechamento de barra M5; logo a janela 1,5–15 min é
  aproximada pela 1ª barra M5 que fecha dentro de `[mark+1.5min, mark+15min]`
  (int). O "1.5" é arredondado → primeira barra M5 **após** o mark (rigoroso
  será: `barCloseTime >= mark + 2min`).
- `InpBoomMinRR` permanece 1.5 (default atual).

Validação em `ValidateConfig()`:
- `0 < InpBoomEntryWindowMin < InpBoomWindowMaxMin`
- `InpBoomVolExpansionMult >= 1.0`
- `0 < InpBoomOBLevel1 < InpBoomOBLevel2 < 1.0`

---

## 6. Mudanças por Arquivo

| Arquivo | Mudança |
|---------|---------|
| `Engines/BoomStrategyEngine.mqh` | Reescrever `EvaluateInternal`: gate L1 pós-boom (1,5–15 min); L2 lado SMA9×21 + peso H1; L3 confluência (sweep / volatilidade / POC / OB+Fib, qualquer-1); invoca novo contexto. |
| `Indicators/VolumeProfile.mqh` | **Novo** — POC do volume profile da sessão (port Python). |
| `Indicators/OrderBlock.mqh` | **Novo** — detecção OB + retracement Fib 88/95% (M15). |
| `Indicators/SweepDetector.mqh` | **Novo** — port `find_sweeps`/`_pivots` para M5. |
| `BoomManager.mqh` | Sem alteração de contrato; reutilizado para gestão pós-entrada. |
| `Config/RobotConfig.mqh` | Parâmetros novos (secção 5) + validação. |
| `PythonAI/strategies/boom/confluence.py` | **Novo** — espelho Python dos 4 sinais (validate/walk-forward). |
| `PythonAI/tests/*` | Testes unitários do POC, OB+Fib, sweep, confluência. |
| `CLOCK.md` | Documentação (sem mudança de marks; janela pós-boom passa a ser 1,5–15 min). |

---

## 7. Definição de Pronto / Aceitação

1. Compila com 0 erros no MetaEditor (Qt4).
2. Teste MT5 (mesma janela 2026-01-01 → 2026-09-20) exibe **trade em booms
   reais** (múltiplos dias, não cluster), e nenhum «no FVG zone» no diag.
3. Espelho Python (`run_boom_validation.py`) valida os sinais walk-forward com
   os mesmos parâmetros.
4. Sem `EMERGENCY SHUTDOWN` indevido por falta de filtros (equity/Drawdown
   eventual continua aplicável).
5. Booms principal e sub-boom geram trade (entrada) ou atualizam saída
   (continuidade/reversão) — regra de ouro respeitada.

---

## 8. Fora de Escopo (nesta iteração)

- Classificador ML de direção do boom.
- Grade de liquidez H1 + sweep de reconhecimento H1 (ciclo futuro separado).
- Filters/OB em timeframe maior que M15.