//+------------------------------------------------------------------+
//|                                            RobotConfig.mqh       |
//|                     Config — All Input Parameters & Validation    |
//+------------------------------------------------------------------+
// All parameters defined as MT5 input variables AND mirrored in
// robot_config.json for remote push via dashboard.
//+------------------------------------------------------------------+

#property strict

//+------------------------------------------------------------------+
//| STRATEGY MODE                                                     |
//+------------------------------------------------------------------+
enum StrategyMode
{
   STRATEGY_PULLBACK = 0,             // Pullback (legacy)
   STRATEGY_AURUM    = 1,             // AURUM (multi-layer)
   STRATEGY_BOOM     = 2,             // BOOM (clock marks + pre-boom entry)
   STRATEGY_MA_CROSS = 3,             // MA Cross (isolated SMA cross/touch)
   STRATEGY_MEAN_REVERSION = 4,       // Mean Reversion (stretch ATR + RSI)
   STRATEGY_HFT      = 5,             // HFT scalp (tick-based, throttled)
   STRATEGY_GANN     = 6,             // Gann map (price/time grid + diagonais)
   STRATEGY_VISIONMAP = 7             // VisionMap (sinal R1 do zonemap)
};

input group "=== Strategy Mode ==="
input StrategyMode InpStrategyMode    = STRATEGY_VISIONMAP;  // Strategy

//+------------------------------------------------------------------+
//| AURUM PARAMETERS                                                 |
//+------------------------------------------------------------------+
input group "=== AURUM Strategy ==="
input double InpAurumMinRR            = 1.5;   // AURUM min risk:reward
input int    InpAurumClockTolerance   = 0;     // AURUM CLOCK tolerance (min)
input int    InpAurumMaxZoneAgeBars   = 48;    // AURUM max zone age (M15 bars)
input double InpAurumSLBufferATR      = 0.25;  // AURUM SL buffer (x ATR5)
input int    InpAurumMaxOpenTrades    = 1;     // AURUM max open positions

//+------------------------------------------------------------------+
//| BOOM PARAMETERS                                                   |
//+------------------------------------------------------------------+
input group "=== BOOM Strategy ==="
input int    InpBoomEntryWindowMin = 5;    // BOOM wait after mark (min) - post-boom entry
input int    InpBoomWindowMaxMin   = 15;   // BOOM post-boom window cap (min after mark, EMA mode)
input int    InpBoomHoldbackMin    = 15;   // BOOM post-boom window end (min after mark, FVG mode)
input double InpBoomMinRR          = 1.5;  // BOOM min risk:reward
input int    InpBoomMaxOpenTrades  = 1;    // BOOM max initial positions
input int    InpBoomMaxAddOns      = 2;    // BOOM max continuation add-ons
input bool   InpBoomUseEmaCross    = false;  // BOOM entry: SMA9/21 cross (true) vs FVG+pin/engulf (false)
input group "=== BOOM Confluence Filter ==="
input bool   InpBoomUseConfluenceFilter = true;  // gate L3 = OR de 4 sinais pós-boom (sweep/poc/vol/ob)
input int    InpBoomSweepMinutes         = 15;   // janela de sweep de liquidez (M5)
input double InpBoomVolExpansionMult     = 1.5;  // range/ATR5 mínimo p/ volatilidade do momento
input int    InpBoomMinConfluence        = 2;    // min de sinais de confluência p/ entrar (1-4)
input double InpBoomMinSlAtrMult         = 1.0;  // distância mínima de SL (x ATR do contexto)
input double InpBoomOBLevel1             = 0.88; // (reservado p/ fib; não usado nas detectors atuais)
input double InpBoomOBLevel2             = 0.95; // (reservado p/ fib; não usado nas detectors atuais)
input bool   InpBoomUseH1BiasWeight      = true; // H1 vira PESO (penaliza confidence), não gate — reservado
input bool   InpBoomRequireClock         = true; // L1 CLOCK obrigatório só se BOOM for a estratégia ativa
input int    InpBoomMinQuality           = 2;    // piso mínimo do score de qualidade (não-veto de confluência)
input bool   InpBoomDiag                 = false; // Print "[BOOM-DIAG]" (ruidoso; só para debug)

input group "=== BOOM Timeframes (analise / entrada / contexto) ==="
input ENUM_TIMEFRAMES InpBoomAnalysisTF  = PERIOD_H1;  // Analise: Wyckoff/LTA-LTB/bias/zonas/alvos
input ENUM_TIMEFRAMES InpBoomEntryTF     = PERIOD_M1;  // Entrada: gatilho (SMA/sweep/POC/vol/candle)
input ENUM_TIMEFRAMES InpBoomContextTF   = PERIOD_M5;  // Contexto: confirmacao de rompimento

input group "=== BOOM Structure (Wyckoff) ==="
input bool   InpStructureGate             = true;  // skip ACC/DIST zones (hard gate)
input int    InpStructureMinTouches       = 2;     // touches minimos em LTA/LTB
input double InpStructureRangeAtrMult     = 1.5;   // altura maxima da faixa (x ATR15)
input double InpStructureBreakoutAtrMult  = 0.3;   // distancia de rompimento (x ATR5)
input int    InpStructureBreakoutBars     = 2;     // closes M5 p/ confirmar rompimento

//+------------------------------------------------------------------+
//| BOOM SPLIT ENTRY (scalp + long legs of the same setup)            |
//+------------------------------------------------------------------+
input group "=== BOOM Split Entry ==="
input bool   InpBoomSplitEntry        = true;   // Open scalp + long leg per setup (same SL)
input double InpBoomScalpTargetR      = 1.0;    // Scalp take-profit (x initial risk)
input double InpBoomLongTargetR       = 2.75;   // Long take-profit (x initial risk)
input double InpBoomTrailAfterScalpATR = 2.0;   // Long trailing distance after scalp TP (x ATR)

input group "=== BOOM Millisecond Cycle ==="
input bool   InpBoomCycleEnable     = false;   // High-prob (4 confirmations) setups -> cycle scalp 3rd leg
input double InpBoomCycleTargetR    = 0.3;     // Cycle take-profit (x initial risk)
input double InpBoomCycleLotMult    = 1.0;     // Cycle lot (x main leg lot; min-lot floor, <= 1.0)

input group "=== BOOM Strict Confirmation ==="
input bool   InpBoomObMitigatedGate = true;   // OB mitigado e no lado do trade
input bool   InpBoomMaTouchGate     = true;   // trigger: toca SMA(P1) ou SMA(P2) no entry TF
input int    InpBoomMaTouchP1       = 50;     // periodo SMA touch 1
input int    InpBoomMaTouchP2       = 210;    // periodo SMA touch 2
input int    InpBoomMaTouchBars     = 3;      // barras de lookback do touch
input bool   InpBoomMaCrossGate     = true;   // cross fresco SMA21x9 / SMA21x3
input bool   InpBoomM1HhGate        = true;   // estrutura final M1 HH (long) / LL (short)
input int    InpBoomM1HhBars        = 3;      // barras M1 da sequencia HH/LL

//+------------------------------------------------------------------+
//| MA CROSS STRATEGY (standalone + confluence)                      |
//+------------------------------------------------------------------+
input group "=== MA Cross Strategy (standalone) ==="
input bool            InpMaCrossEnabled     = false;     // Enable MA cross strategy
input bool            InpMaCrossAsConfluence = false;    // Use MA cross as BOOM confluence filter
input ENUM_TIMEFRAMES InpMaCrossTF          = PERIOD_M15; // MA cross timeframe
input int             InpMaCrossFast        = 9;         // Fast SMA period
input int             InpMaCrossSlow        = 21;        // Slow SMA period
input int             InpMaCrossTouchPeriod = 50;        // Touch SMA period (0=off)
input int             InpMaCrossLookback    = 5;         // Touch lookback bars
input double          InpMaCrossMinRR       = 1.5;       // Min RR (standalone entry)
input double          InpMaCrossSlAtrMult   = 1.0;       // SL distance (x ATR14)

//+------------------------------------------------------------------+
//| MEAN REVERSION STRATEGY                                          |
//+------------------------------------------------------------------+
input group "=== Mean Reversion Strategy ==="
input ENUM_TIMEFRAMES InpMeanRevTF        = PERIOD_M5; // timeframe de decisão
input int             InpMeanRevPeriod    = 50;        // média (SMA)
input int             InpMeanRevLookback  = 20;        // barras para extremo do SL
input double          InpMeanRevDevAtrMult = 2.0;      // afastamento mínimo da média (x ATR)
input int             InpMeanRevRsiPeriod = 14;        // período do RSI
input double          InpMeanRevOversold   = 30.0;     // sobrevenda (long)
input double          InpMeanRevOverbought = 70.0;     // sobrecompra (short)
input double          InpMeanRevSlAtrMult  = 1.0;      // buffer do SL (x ATR)
input double          InpMeanRevMinRR      = 1.2;      // RR mínimo

//+------------------------------------------------------------------+
//| HFT SCALP STRATEGY (tick-based, throttled)                       |
//+------------------------------------------------------------------+
// Muitas operacoes curtas com edge pequeno (>50% acerto). Avalia a
// cada tick, mas so dispara uma decisao a cada InpHftIntervalMs.
// Entra contra o estiramento micro (z-score) quando o tick confirma
// exaustao; SL/TP sao escalados por ATR do contexto + spread real.
input group "=== HFT Scalp (tick-based, throttled) ==="
input int             InpHftIntervalMs      = 250;    // Throttle: avalia a cada N ms
input ENUM_TIMEFRAMES InpHftContextTF       = PERIOD_M1; // TF de contexto/painel
input int             InpHftWindowSec       = 20;     // Janela micro (s) do fair value
input int             InpHftMinSamples      = 12;     // Amostras minimas na janela
input double          InpHftEntryZ          = 1.5;    // Desvio z-score minimo p/ entrar
input double          InpHftSlAtrMult       = 0.35;   // SL minimo (x ATR do contexto)
input double          InpHftRewardRatio     = 1.0;    // TP = max(SL x ratio, spread x 3)
input double          InpHftMaxSpreadAtr    = 0.80;   // Spread maximo (x ATR do contexto)
input int             InpHftCooldownMs      = 1500;   // Cooldown entre sinais (ms)
input bool            InpHftMomentumConfirm = true;   // Exige tick de exaustao (reversao)
input int             InpHftMaxOpenTrades   = 3;      // Max posicoes HFT simultaneas
input int             InpHftMaxConsecLosses = 8;      // HFT: perdas seguidas antes do cooldown
input int             InpHftCooldownMinutes = 10;     // HFT: cooldown apos perdas seguidas (min)
input double          InpHftMinRR           = 0.8;     // RR minimo aceito pelo risco
input int             InpHftFortunaMode     = 1;      // 0=z-score, 1=Fortuna RSI+Stoch, 2=ambos
input ENUM_TIMEFRAMES InpHftSignalTF        = PERIOD_M5;
input int             InpHftRsiPeriod       = 14;
input double          InpHftRsiBuy          = 35.0;
input double          InpHftRsiSell         = 65.0;
input int             InpHftStochK          = 5;
input int             InpHftStochD          = 3;
input int             InpHftStochSlowing    = 3;
input double          InpHftStochOversold   = 30.0;
input double          InpHftStochOverbought = 70.0;
input bool            InpHftUseTrendFilter  = true;
input ENUM_TIMEFRAMES InpHftTrendTF         = PERIOD_M15;
input int             InpHftEmaPeriod       = 50;
input bool            InpHftCandleConfirm   = true;
input double          InpHftFortunaSlAtrMult   = 1.2;
input double          InpHftFortunaRewardRatio = 1.5;
input bool            InpHftDailyLock       = true;    // Trava lucro/perda do dia e encerra posicoes HFT
input double          InpHftDailyTargetPct  = 0.5;     // Meta diaria: encerra e para no dia
input double          InpHftDailyLossPct    = 1.0;     // Stop diario: encerra e para no dia
input int             InpHftMaxTradesPerDay = 12;      // Max entradas HFT por dia
input int             InpHftSwingEvery      = 3;       // 1 a cada N sinais fica SWING (TP maior, trailing)
input double          InpHftSwingRewardMult = 3.0;     // TP do swing = SL x reward x este multiplicador
input double          InpHftSwingSlAtrMult  = 1.5;     // SL do swing (x ATR do contexto)
input bool            InpHftUseVisionBias   = false;   // Filtra HFT pela direcao VisionMap (vies)

//+------------------------------------------------------------------+
//| GANN MAP STRATEGY (standalone + confluence)                       |
//+------------------------------------------------------------------+
// Mapa geometrico preco/tempo: grade de niveis (low->high / cells) +
// fãs diagonais (4x1..1x4) ancoradas nos pivots M15. Entra no toque +
// reacao numa linha; bloqueia entradas contra linha (filtro) e soma
// confluencia p/ as outras estrategias.
input group "=== Gann Map Strategy ==="
input bool            InpGannEnabled           = false;      // Enable Gann map strategy
input bool            InpGannAsConfluence      = false;      // Usar Gann como filtro/confluencia
input ENUM_TIMEFRAMES InpGannTF                = PERIOD_M15; // Timeframe da estrategia Gann
input int             InpGannLookbackBars      = 1440;       // Ancoragem: barras M15 de lookback
input int             InpGannTimeStepBars      = 192;        // Time step (barras M15 por vertical)
input int             InpGannCells             = 24;         // Celulas low->high (25 niveis)
input double          InpGannPriceStep         = 0.0;        // Price step (0 = auto range/cells)
input double          InpGannTouchTolAtr       = 0.25;       // Tolerancia de toque (x ATR15)
input double          InpGannMinRR             = 1.5;        // Min RR do Gann (entrada standalone)
input double          InpGannSlAtrMult         = 0.5;        // SL do Gann (x ATR14)
input bool            InpGannBlockIntoResistance = true;     // Bloqueia entrada contra linha do mapa
input bool            InpGannConfluenceBonus   = true;       // +1 confidence se Gann concorda
input bool            InpGannSnapTP            = true;       // TP snap na linha do mapa
input bool            InpGannDraw              = true;       // Desenha o mapa no grafico

//+------------------------------------------------------------------+
//| RISK PARAMETERS                                                   |
//+------------------------------------------------------------------+
input group "=== Risk Management ==="
input double InpRiskPerTradePct      = 1.5;     // Risk per trade (%)
input double InpMaxDailyDrawdownPct  = 10.0;    // Max daily drawdown (%) — REGRA: 10%/dia, mesmo em banca de $100
input double InpMaxWeeklyDrawdownPct = 20.0;    // Max weekly drawdown (%)
input int    InpMaxConsecLosses      = 3;       // Max consecutive losses
input int    InpCooldownMinutes      = 60;      // Cooldown after max losses (min)
input double InpStopEquityPct        = 20.0;    // Emergency stop equity (%)
input double InpMaxRiskPerLegPct     = 5.0;     // Max leg risk (% do saldo) - regra N0: bloqueia se risco REAL do lote aprovado > cap
input bool   InpRiskPerLegHardBlock  = true;    // N0 hard block (risco min-lote OU real do lote > InpMaxRiskPerLegPct); false = fallback min-lote legado
input double InpRiskMarginBuffer     = 3.0;     // Box de margem: free margin >= n x margem do lote
input int    InpMaxOpenTrades        = 2;       // Max open positions
input double InpMinRR                = 1.8;     // Minimum risk:reward ratio

//+------------------------------------------------------------------+
//| VOLATILITY PARAMETERS                                             |
//+------------------------------------------------------------------+
input group "=== Volatility Filters ==="
input double InpMaxSpreadPips        = 2.0;     // Max allowed spread (pips)
input double InpMinATR               = 5.0;     // Min ATR (pips) — dead market filter
input double InpMaxATR               = 50.0;    // Max ATR (pips) — news spike filter

//+------------------------------------------------------------------+
//| TREND PARAMETERS                                                  |
//+------------------------------------------------------------------+
input group "=== Trend Analysis ==="
input int    InpEMAFast              = 20;      // Fast EMA period
input int    InpEMASlow              = 50;      // Slow EMA period
input int    InpEMAMacro             = 200;     // Macro EMA period
input bool   InpVWAPEnabled          = true;    // Enable VWAP filter

//+------------------------------------------------------------------+
//| SESSION PARAMETERS                                                |
//+------------------------------------------------------------------+
input group "=== Trading Sessions ==="
input bool   InpLondonEnabled        = true;    // London session (08:00-16:00)
input bool   InpNewYorkEnabled       = true;    // New York session (13:00-20:00)
input bool   InpAsianEnabled         = true;    // Asian session (00:00-08:00)
input int    InpRolloverBlockMinutes = 0;       // Rollover blackout (min) — 0 = disabled (24h)

//+------------------------------------------------------------------+
//| OFF POR HORÁRIO (modo off automático de entradas)                 |
//+------------------------------------------------------------------+
input group "=== Off por horário ==="
input bool   InpOffScheduleEnabled   = false;   // Agenda off: bloqueia entradas na janela
input int    InpOffScheduleStartMin  = 1320;    // Início da janela off (min da meia-noite, servidor) — 22:00
input int    InpOffScheduleEndMin    = 360;     // Fim da janela off (min da meia-noite, servidor) — 06:00

//+------------------------------------------------------------------+
//| TRADE MANAGEMENT PARAMETERS                                       |
//+------------------------------------------------------------------+
input group "=== Trade Management ==="
input double InpBreakevenTriggerATR  = 1.0;     // Breakeven trigger (ATR multiple)
input double InpTrailingATR          = 1.0;     // Trailing stop distance (ATR)           
input double InpTrailMinStepATR      = 0.3;     // Trailing min step before modify (ATR)
input double InpPartialCloseRatio    = 0.5;     // Partial close ratio (50%)

input group "=== Stops Guard ==="
input double InpMinRiskPriceFloor    = 0.0;     // Piso |entry-sl| em unidades de preco (0=off; XAUUSD ref 7.0)

//+------------------------------------------------------------------+
//| LOGGING PARAMETERS                                                |
//+------------------------------------------------------------------+
input group "=== Logging ==="
input bool   InpFileLoggingEnabled   = true;    // Enable file logging
input bool   InpDBLoggingEnabled     = true;    // Enable DB logging
input string InpDBSocketHost         = "127.0.0.1";  // DB socket host
input int    InpDBSocketPort         = 9876;    // DB socket port

enum AIFailMode
{
   AI_FAIL_STUB,   // API/modelo indisponível: comportamento stub (approve)
   AI_FAIL_BLOCK   // API/modelo indisponível: bloquear entradas (live)
};

input group "=== VisionMap AI ==="
input bool   InpAIEnabled            = true;
input string InpAIEndpoint           = "http://127.0.0.1:8000/ai/score";
input double InpAIScoreMin           = 0.80;
input int    InpAITimeoutMs          = 190;
input AIFailMode InpAIFailMode       = AI_FAIL_BLOCK;
input bool   InpAIPaperMode          = false;
input string InpAIModelVersion       = "";
input int    InpMaxOrdersPerMinute   = 30;
input int    InpMaxOrdersPerBar      = 6;

input group "=== VisionMap Strategy (sinal R1) ==="
input ENUM_TIMEFRAMES InpVisionMapTF = PERIOD_M15;      // TF de avaliacao (paridade c/ modelo)
input double InpVisionMapMinRR       = 1.5;             // RR minimo (mesmo MIN_RR do backtest)
input int    InpVisionMapMaxOpenTrades = 1;             // posicoes simultaneas (backtest: 1)

input group "=== Combo / Confluence ==="
input int  InpComboMode         = 0;     // 0=off(indep),1=AND,2=OR,3=N_OF_M
input int  InpComboMin          = 2;     // N minimo (modo 3)
input bool InpConfVisionMap     = false; // VisionMap vota no combo
input bool InpConfBoom          = false; // BOOM vota no combo (override; false=segue runBoom+confluence)

//+------------------------------------------------------------------+
//| Config validation �?" call from OnInit                              |
//+------------------------------------------------------------------+
//| Config validation — call from OnInit                              |
//+------------------------------------------------------------------+
bool ValidateConfig()
{
   if(InpRiskPerTradePct <= 0.0 || InpRiskPerTradePct > 100.0)
   {
      Print("[CONFIG] ERROR: RiskPerTradePct must be between 0 and 100");
      return false;
   }
   if(InpMaxDailyDrawdownPct <= 0.0)
   {
      Print("[CONFIG] ERROR: MaxDailyDrawdownPct must be positive");
      return false;
   }
   if(InpMaxConsecLosses < 1)
   {
      Print("[CONFIG] ERROR: MaxConsecLosses must be >= 1");
      return false;
   }
   if(InpStopEquityPct <= 0.0 || InpStopEquityPct >= 100.0)
   {
      Print("[CONFIG] ERROR: StopEquityPct must be between 0 and 100");
      return false;
   }
   if(InpMaxRiskPerLegPct <= 0.0 || InpMaxRiskPerLegPct > 15.0)
   {
      Print("[CONFIG] ERROR: MaxRiskPerLegPct must be between 0 and 15");
      return false;
   }
   if(InpRiskMarginBuffer < 1.0 || InpRiskMarginBuffer > 100.0)
   {
      Print("[CONFIG] ERROR: RiskMarginBuffer must be between 1 and 100");
      return false;
   }
   if(InpMaxOpenTrades < 1)
   {
      Print("[CONFIG] ERROR: MaxOpenTrades must be >= 1");
      return false;
   }
   if(InpMinRR < 1.0)
   {
      Print("[CONFIG] ERROR: MinRR must be >= 1.0");
      return false;
   }
   if(InpAurumMinRR < 1.0)
   {
      Print("[CONFIG] ERROR: AurumMinRR must be >= 1.0");
      return false;
   }
   if(InpAurumMaxZoneAgeBars < 1)
   {
      Print("[CONFIG] ERROR: AurumMaxZoneAgeBars must be >= 1");
      return false;
   }
   if(InpAurumMaxOpenTrades < 1)
   {
      Print("[CONFIG] ERROR: AurumMaxOpenTrades must be >= 1");
      return false;
   }
   if(InpMaxSpreadPips <= 0.0)
   {
      Print("[CONFIG] ERROR: MaxSpreadPips must be positive");
      return false;
   }
   if(InpEMAFast >= InpEMASlow)
   {
      Print("[CONFIG] ERROR: EMAFast must be < EMASlow");
      return false;
   }
   if(InpEMASlow >= InpEMAMacro)
   {
      Print("[CONFIG] ERROR: EMASlow must be < EMAMacro");
      return false;
   }
   if(InpBoomEntryWindowMin < 2)
   {
      Print("[CONFIG] ERROR: BoomEntryWindowMin (wait after mark) must be >= 2");
      return false;
   }
   if(InpBoomHoldbackMin < 0)
   {
      Print("[CONFIG] ERROR: BoomHoldbackMin must be >= 0");
      return false;
   }
   if(InpBoomEntryWindowMin > InpBoomHoldbackMin)
   {
      Print("[CONFIG] WARN: BoomHoldbackMin (window end) < wait; clamping to wait=",
            InpBoomEntryWindowMin);
   }
   if(InpBoomMinRR < 1.0)
   {
      Print("[CONFIG] ERROR: BoomMinRR must be >= 1.0");
      return false;
   }
   if(InpBoomMaxOpenTrades < 1)
   {
      Print("[CONFIG] ERROR: BoomMaxOpenTrades must be >= 1");
      return false;
   }
   if(InpBoomMaxAddOns < 0 || InpBoomMaxAddOns > 5)
   {
      Print("[CONFIG] ERROR: BoomMaxAddOns must be between 0 and 5");
      return false;
   }
   if(InpTrailMinStepATR < 0.0)
   {
      Print("[CONFIG] ERROR: TrailMinStepATR must be >= 0");
      return false;
   }
   if(InpBoomWindowMaxMin < InpBoomEntryWindowMin)
   {
      Print("[CONFIG] ERROR: BoomWindowMaxMin must be >= BoomEntryWindowMin (wait)");
      return false;
   }
   if(InpBoomUseEmaCross)
   {
      Print("[CONFIG] NOTE: BOOM bounded window [", InpBoomEntryWindowMin,
            ", ", InpBoomWindowMaxMin, ") min after mark (InpBoomWindowMaxMin cap)");
   }
   if(InpBoomUseConfluenceFilter && InpBoomUseEmaCross)
   {
      Print("[CONFIG] WARN: InpBoomUseConfluenceFilter=true -> InpBoomUseEmaCross ignored (confluence path wins)");
   }
   if(InpBoomUseConfluenceFilter && InpBoomSweepMinutes <= 0)
   {
      Print("[CONFIG] ERROR: BoomSweepMinutes must be > 0");
      return false;
   }
   if(InpBoomVolExpansionMult < 1.0)
   {
      Print("[CONFIG] ERROR: BoomVolExpansionMult must be >= 1.0");
      return false;
   }
   if(InpBoomScalpTargetR <= 0.0)
   {
      Print("[CONFIG] ERROR: BoomScalpTargetR must be positive");
      return false;
   }
   if(InpBoomLongTargetR <= InpBoomScalpTargetR)
   {
      Print("[CONFIG] ERROR: BoomLongTargetR must be > BoomScalpTargetR");
      return false;
   }
   if(InpBoomTrailAfterScalpATR < 0.0)
   {
      Print("[CONFIG] ERROR: BoomTrailAfterScalpATR must be >= 0");
      return false;
   }
   if(InpBoomCycleTargetR <= 0.05)
   {
      Print("[CONFIG] ERROR: BoomCycleTargetR must be > 0.05");
      return false;
   }
   if(InpBoomCycleLotMult <= 0.0 || InpBoomCycleLotMult > 1.0)
   {
      Print("[CONFIG] ERROR: BoomCycleLotMult must be in (0, 1] (igual ou menor que a main)");
      return false;
   }
   if(InpBoomMaTouchP1 < 2)
   {
      Print("[CONFIG] ERROR: BoomMaTouchP1 must be >= 2");
      return false;
   }
   if(InpBoomMaTouchP2 < InpBoomMaTouchP1)
   {
      Print("[CONFIG] ERROR: BoomMaTouchP2 must be >= BoomMaTouchP1");
      return false;
   }
   if(InpBoomMaTouchBars < 1)
   {
      Print("[CONFIG] ERROR: BoomMaTouchBars must be >= 1");
      return false;
   }
   if(InpBoomM1HhBars < 2)
   {
      Print("[CONFIG] ERROR: BoomM1HhBars must be >= 2");
      return false;
   }
   if(InpBoomMinQuality < 1)
   {
      Print("[CONFIG] ERROR: BoomMinQuality must be >= 1");
      return false;
   }
   if(InpMeanRevPeriod < 5)
   {
      Print("[CONFIG] ERROR: MeanRevPeriod must be >= 5");
      return false;
   }
   if(InpMeanRevLookback < 2)
   {
      Print("[CONFIG] ERROR: MeanRevLookback must be >= 2");
      return false;
   }
   if(InpMeanRevDevAtrMult <= 0.0)
   {
      Print("[CONFIG] ERROR: MeanRevDevAtrMult must be > 0");
      return false;
   }
   if(InpMeanRevOversold >= InpMeanRevOverbought)
   {
      Print("[CONFIG] ERROR: MeanRevOversold must be < MeanRevOverbought");
      return false;
   }
   if(InpMeanRevSlAtrMult <= 0.0)
   {
      Print("[CONFIG] ERROR: MeanRevSlAtrMult must be > 0");
      return false;
   }
   if(InpMeanRevMinRR < 1.0)
   {
      Print("[CONFIG] ERROR: MeanRevMinRR must be >= 1.0");
      return false;
   }
   if(InpHftIntervalMs < 50)
   {
      Print("[CONFIG] ERROR: HftIntervalMs must be >= 50");
      return false;
   }
   if(InpHftWindowSec < 1)
   {
      Print("[CONFIG] ERROR: HftWindowSec must be >= 1");
      return false;
   }
   if(InpHftMinSamples < 5)
   {
      Print("[CONFIG] ERROR: HftMinSamples must be >= 5");
      return false;
   }
   if(InpHftEntryZ <= 0.0)
   {
      Print("[CONFIG] ERROR: HftEntryZ must be > 0");
      return false;
   }
   if(InpHftSlAtrMult <= 0.0)
   {
      Print("[CONFIG] ERROR: HftSlAtrMult must be > 0");
      return false;
   }
   if(InpHftRewardRatio <= 0.0)
   {
      Print("[CONFIG] ERROR: HftRewardRatio must be > 0");
      return false;
   }
   if(InpHftMaxSpreadAtr <= 0.0)
   {
      Print("[CONFIG] ERROR: HftMaxSpreadAtr must be > 0");
      return false;
   }
   if(InpHftCooldownMs < 0)
   {
      Print("[CONFIG] ERROR: HftCooldownMs must be >= 0");
      return false;
   }
   if(InpHftMaxOpenTrades < 1)
   {
      Print("[CONFIG] ERROR: HftMaxOpenTrades must be >= 1");
      return false;
   }
   if(InpHftMaxConsecLosses < 1)
   {
      Print("[CONFIG] ERROR: HftMaxConsecLosses must be >= 1");
      return false;
   }
   if(InpHftCooldownMinutes < 0)
   {
      Print("[CONFIG] ERROR: HftCooldownMinutes must be >= 0");
      return false;
   }
    if(InpHftMinRR < 0.5)
    {
       Print("[CONFIG] ERROR: HftMinRR must be >= 0.5");
       return false;
    }
    if(InpHftFortunaMode < 0 || InpHftFortunaMode > 2)
    {
       Print("[CONFIG] ERROR: HftFortunaMode must be 0, 1 or 2");
       return false;
    }
    if(InpHftRsiPeriod < 2 || InpHftStochK < 1 || InpHftStochD < 1 || InpHftStochSlowing < 1)
    {
       Print("[CONFIG] ERROR: HFT indicator periods must be positive");
       return false;
    }
    if(InpHftRsiBuy <= 0.0 || InpHftRsiSell >= 100.0 || InpHftRsiBuy >= InpHftRsiSell)
    {
       Print("[CONFIG] ERROR: HFT RSI levels invalid");
       return false;
    }
    if(InpHftStochOversold <= 0.0 || InpHftStochOverbought >= 100.0 || InpHftStochOversold >= InpHftStochOverbought)
    {
       Print("[CONFIG] ERROR: HFT Stochastic levels invalid");
       return false;
    }
    if(InpHftFortunaSlAtrMult <= 0.0 || InpHftFortunaRewardRatio <= 0.0)
    {
       Print("[CONFIG] ERROR: HFT Fortuna SL/TP multipliers must be > 0");
       return false;
    }
    if(InpHftDailyTargetPct <= 0.0 || InpHftDailyLossPct <= 0.0)
    {
       Print("[CONFIG] ERROR: HFT daily target/loss must be > 0");
       return false;
    }
    if(InpHftMaxTradesPerDay < 1)
    {
       Print("[CONFIG] ERROR: HftMaxTradesPerDay must be >= 1");
       return false;
    }
    if(InpHftSwingEvery < 2)
    {
       Print("[CONFIG] ERROR: HftSwingEvery must be >= 2");
       return false;
    }
    if(InpHftSwingRewardMult <= 1.0 || InpHftSwingSlAtrMult <= 0.0)
    {
       Print("[CONFIG] ERROR: HFT swing multipliers invalid");
       return false;
    }

   if(InpGannMinRR < 1.0)
   {
      Print("[CONFIG] ERROR: GannMinRR must be >= 1.0");
      return false;
   }
   if(InpGannLookbackBars < 60)
   {
      Print("[CONFIG] ERROR: GannLookbackBars must be >= 60");
      return false;
   }
   if(InpGannTimeStepBars < 2)
   {
      Print("[CONFIG] ERROR: GannTimeStepBars must be >= 2");
      return false;
   }
   if(InpGannCells < 4 || InpGannCells > 64)
   {
      Print("[CONFIG] ERROR: GannCells must be between 4 and 64");
      return false;
   }
   if(InpGannTouchTolAtr <= 0.0)
   {
      Print("[CONFIG] ERROR: GannTouchTolAtr must be positive");
      return false;
   }
   if(InpGannSlAtrMult <= 0.0)
   {
      Print("[CONFIG] ERROR: GannSlAtrMult must be positive");
      return false;
   }
   if(PeriodSeconds(InpGannTF) < PeriodSeconds(PERIOD_M15))
   {
      Print("[CONFIG] ERROR: GannTF must be >= M15 (map anchors on M15 bars)");
      return false;
   }

   if(PeriodSeconds(InpBoomEntryTF) > PeriodSeconds(InpBoomContextTF)
      || PeriodSeconds(InpBoomContextTF) > PeriodSeconds(InpBoomAnalysisTF))
   {
      Print("[CONFIG] ERROR: BOOM timeframes must satisfy EntryTF <= ContextTF <= AnalysisTF");
      return false;
   }

   Print("[CONFIG] BOOM timeframes: entry=", EnumToString(InpBoomEntryTF),
         " context=", EnumToString(InpBoomContextTF),
         " analysis=", EnumToString(InpBoomAnalysisTF));

   if(InpAIEnabled && StringFind(InpAIEndpoint, "http://") != 0
      && StringFind(InpAIEndpoint, "https://") != 0)
   {
      Print("[CONFIG] ERROR: AIEndpoint must start with http:// or https://");
      return false;
   }
   if(InpAIScoreMin < 0.0 || InpAIScoreMin > 1.0)
   {
      Print("[CONFIG] ERROR: AIScoreMin must be between 0 and 1");
      return false;
   }
   if(InpAITimeoutMs < 50 || InpAITimeoutMs > 1000)
   {
      Print("[CONFIG] ERROR: AITimeoutMs must be between 50 and 1000");
      return false;
   }
   if(InpMaxOrdersPerMinute < 0)
   {
      Print("[CONFIG] ERROR: MaxOrdersPerMinute must be >= 0");
      return false;
   }
   if(InpMaxOrdersPerBar < 0)
   {
      Print("[CONFIG] ERROR: MaxOrdersPerBar must be >= 0");
      return false;
   }
   if(InpMinRiskPriceFloor < 0.0)
   {
      Print("[CONFIG] ERROR: MinRiskPriceFloor must be >= 0");
      return false;
   }

   Print("[CONFIG] All parameters validated successfully");
   return true;
}
