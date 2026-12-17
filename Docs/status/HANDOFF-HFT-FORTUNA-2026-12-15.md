# HANDOFF — HFT Fortuna (modo híbrido + multi-trade) — 2026-12-15

## Objetivo
Transformar o engine HFT (`CHftScalpStrategyEngine`) para agir como o EA Fortuna, mas mantendo
a infraestrutura do HFT (spread filter, ATR, throttle, cooldown, diagnóstico), com:
- trava diária de lucro/stop (fecha posições HFT e para no dia);
- mais de 1 posição HFT simultânea;
- mistura de trades rápidos (SCALP) e lentos (SWING, TP maior + trailing).

**Aviso realidade:** nenhum EA garante "dia verde todo dia". O que existe é trava de lucro,
stop diário, filtros e gestão — não garantia de resultado.

## Estado atual
- Fase 1 (modo Fortuna + trava diária) **implementada e compilada: 0 erros, 16 warnings** (warnings
  pré-existentes de `InfoPanel.mqh`).
- Fase 2 (multi-trade + SWING) **parcialmente implementada**. O código ainda NÃO foi recompilado e
  deve estar com erro de chamada de função em `Quan5.mq5:795` (faltam 3 argumentos novos).

## Arquivos alterados

### `MQL5/Config/RobotConfig.mqh`
Inputs HFT adicionados/alterados:
- `InpHftFortunaMode = 1` (0=z-score original, 1=Fortuna RSI+Stoch, 2=ambos concordando)
- `InpHftSignalTF=PERIOD_M5`, `InpHftRsiPeriod=14`, `InpHftRsiBuy=35`, `InpHftRsiSell=65`
- `InpHftStochK=5`, `InpHftStochD=3`, `InpHftStochSlowing=3`, `InpHftStochOversold=30`, `InpHftStochOverbought=70`
- `InpHftUseTrendFilter=true`, `InpHftTrendTF=PERIOD_M15`, `InpHftEmaPeriod=50`, `InpHftCandleConfirm=true`
- `InpHftFortunaSlAtrMult=1.2`, `InpHftFortunaRewardRatio=1.5`
- `InpHftDailyLock=true`, `InpHftDailyTargetPct=0.5`, `InpHftDailyLossPct=1.0`
- `InpHftMaxTradesPerDay=12` (era 6)
- `InpHftMaxOpenTrades=3` (era 1)
- `InpHftSwingEvery=3`, `InpHftSwingRewardMult=3.0`, `InpHftSwingSlAtrMult=1.5`
- validação adicionada para todos os inputs acima em `ValidateConfig()`.

### `MQL5/Core/Types/Types.mqh`
- `#define HFT_SWING_MAGIC 123465`
- `IsRobotMagic()` inclui o novo magic
- novo helper `inline bool IsHftMagic(const long m)` (HFT_MAGIC ou HFT_SWING_MAGIC)

### `MQL5/Engines/HftScalpStrategyEngine.mqh`
- handles RSI/Stoch criados em `SetFortunaParameters()`, liberados no destrutor
- `FortunaDirection()`: RSI+Stoch na barra fechada (shift 1), filtro EMA no TF de tendência
  e confirmação de candle; retorna 1/-1/0
- `Evaluate()`: modo 1 usa Fortuna puro, modo 0 z-score, modo 2 exige concordância;
  SL/TP por ATR + piso de spread; cooldown; `reason` com `F<modo> SCALP/SWING`
- trava diária: `RefreshDailyState()`, `DailyPnlNow()` (realizado + flutuante, com swap/comissão
  dos deals, magics HFT), `ShouldCloseAll()`, `TradesToday()`, `DayPnl()`
- contagem de trades por dia via `Observe()` comparando nº de posições HFT
- Fase 2: campos `m_swingEvery`, `m_swingRewardMult`, `m_swingSlAtrMult`, `m_signalSeq`;
  `SetFortunaParameters()` ganhou 3 parâmetros no fim; `Evaluate()` alterna SWING a cada N sinais
  (`s.highProb = swing`), com SL/TP mais largos; `CountHftPositions()`/`DailyPnlNow()` usam `IsHftMagic()`

### `MQL5/Engines/TradeEngine.mqh`
- `ClosePositionsByMagic(long magic)` adicionado
- **Importante:** `ManageOpenPositions()` já só pula `HFT_MAGIC`; `HFT_SWING_MAGIC` já passa
  pelo BE/trailing existente. Não precisa editar (só o comentário pode ser atualizado).

### `MQL5/Quan5.mq5`
- OnInit: `g_hft.SetFortunaParameters(...)` chamado (linha ~795) — **faltam os 3 args novos**
- OnTick: bloco de trava diária chama `RefreshDailyState()` + `ClosePositionsByMagic(HFT_MAGIC)`
  (linha ~991) — falta fechar também `HFT_SWING_MAGIC`
- log de init HFT inclui `fortunaMode`, metas e maxTrades
- **Falta:** escolher magic SWING na execução e contar as duas magics no status JSON

## Passos exatos para terminar a Fase 2

1. `Quan5.mq5:795-802` — acrescentar ao fim da chamada:
   `, InpHftSwingEvery, InpHftSwingRewardMult, InpHftSwingSlAtrMult`

2. `Quan5.mq5:~1173` — trocar:
   `executed = g_trade.ExecuteLeg(signal, rd.approvedLotSize, cands[ci].magic);`
   por:
   ```
   long execMagic = cands[ci].magic;
   if(cands[ci].name == "HFT" && signal.highProb)
      execMagic = HFT_SWING_MAGIC;
   executed = g_trade.ExecuteLeg(signal, rd.approvedLotSize, execMagic);
   ```

3. `Quan5.mq5:662` — trocar `else if(mg==HFT_MAGIC) hftPos++;`
   por `else if(IsHftMagic(mg)) hftPos++;`

4. `Quan5.mq5:996` — chamar também:
   `n += g_trade.ClosePositionsByMagic(HFT_SWING_MAGIC);`
   (declarar `int n = 0;` antes das duas chamadas, somar e logar uma vez)

5. Opcional: incluir `swingEvery` no log de init HFT (`Quan5.mq5:~946`).

6. Recompilar (comando abaixo) e corrigir qualquer erro.

## Como compilar
```
$exe  = "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe"
$src  = "C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5\MQL5\Quan5.mq5"
$log  = "C:\Users\Noturno\AppData\Local\Temp\opencode\fortuna_compile.log"
Start-Process -FilePath $exe -ArgumentList @("/compile:`"$src`"", "/log:`"$log`"") -Wait | Out-Null
Start-Sleep -Seconds 2
Get-Content -LiteralPath $log | Select-String -Pattern "error|Result:"
```

## Como usar
- `InpStrategyMode = STRATEGY_HFT` (5)
- `InpHftFortunaMode = 1`
- Meta diária 0,5% / stop 1,0% / máx 12 entradas / máx 3 posições abertas
- RSI 35/65 + Stoch 30/70 na barra fechada M5, EMA50 M15 e candle a favor
- A cada 3 sinais, o 3º vira SWING (SL 1.5x ATR, TP = SL x 1.5 x 3 = 4.5R) e recebe
  breakeven/trailing do `TradeEngine`; os demais são SCALP com TP/SL curtos.

## Fora de escopo
- `tmt.mq5`, `tmt2.mq5` (tem marcador de conflito `<<<<<<<` na linha 275) e `boot2.mq5`
  são os Fortuna antigos, **não** foram alterados. O caminho ativo é o HFT dentro do `Quan5.mq5`.
- Dashboard/PythonAI não foram alterados.
