# Robô de Day Trading MT5 — Sistema de Grau Institucional

> Estratégia de **Seguimento de Tendência + Pullback + Confirmação de Volatilidade** construída para trading ao vivo em produção, integração com IA, escalabilidade multi-par e monitoramento profissional.

**Versão:** 1.0  
**Plataforma:** MetaTrader 5 (MQL5) · Python 3.11+ · PostgreSQL · Next.js  
**Status:** Fundação completa — Tipos core, configuração, logging e motor de dados de mercado implementados.

---

## Índice

- [Visão Geral do Sistema](#visão-geral-do-sistema)
- [Arquitetura](#arquitetura)
- [Estrutura de Pastas](#estrutura-de-pastas)
- [Documentação dos Módulos](#documentação-dos-módulos)
- [Sistema de Configuração](#sistema-de-configuração)
- [Gestão de Risco](#gestão-de-risco)
- [Fluxo de Dados](#fluxo-de-dados)
- [Deploy](#deploy)
- [Diretrizes de Desenvolvimento](#diretrizes-de-desenvolvimento)
- [Padrões de Performance MQL5](#padrões-de-performance-mql5)
- [Roadmap de Escalabilidade](#roadmap-de-escalabilidade)
- [Design Patterns](#design-patterns)

---

## Visão Geral do Sistema

Este é um sistema profissional de trading algorítmico construído em torno de uma estratégia de **Seguimento de Tendência + Pullback + Confirmação de Volatilidade**. A arquitetura segue princípios de clean architecture: a lógica de negócio é totalmente desacoplada da execução, cada módulo tem uma única responsabilidade e todas as interfaces são definidas antes da implementação.

O sistema é estruturado em quatro camadas físicas:

| Camada | Tecnologia | Responsabilidade |
|--------|------------|------------------|
| **Core EA** | MQL5 | Geração de sinais, gestão de risco, execução de ordens, ciclo de vida das operações |
| **Camada IA** | Python 3.11+ | Análises, modelos ML (futuro), backtesting, API REST/WebSocket |
| **Persistência** | PostgreSQL + logs em arquivo | Diário de trades, métricas, exportação estruturada de eventos |
| **Dashboard** | Next.js | Monitoramento em tempo real, relatórios, ajuste remoto de configuração |

### Resumo da Estratégia

1. **Identificação de Tendência** — Fita de EMAs (20/50/200), VWAP por sessão, detecção de Break of Structure (BOS), pontuação de momentum
2. **Confirmação de Volatilidade** — Piso/teto de ATR, filtro de spread, verificação de expansão de candle, janela de liquidez por sessão
3. **Confluência de Entrada** — Todas as condições devem se alinhar: viés de tendência, BOS confirmado, pullback para zona EMA, volatilidade negociável, sessão permitida, calendário de notícias limpo, candle de confirmação, aprovação da IA
4. **Gestão de Risco** — Dimensionamento fracionário fixo, circuit breakers (DD diário, perdas consecutivas, stop de equity), guarda de trades abertos máximos
5. **Gestão de Trades** — Break-even com lucro de 1× ATR, trailing stop a 1× ATR, parcial a 1.5× ATR, ajuste dinâmico de TP

---

## Arquitetura

```
┌─────────────────────────────────────────────────────────────┐
│                        Feed do Broker MT5                     │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
              ┌──────────────────────┐
              │  MarketDataEngine    │  ← Fonte única de verdade
              │  (CopyRates, ATR,    │     para todo estado de mercado
              │   spread, nova barra)│
              └──┬───────┬───────┬───┘
                 │       │       │
          ┌──────┘  ┌────┘  ┌───┘
          ▼         ▼       ▼
   ┌──────────┐ ┌────────┐ ┌─────────────────┐
   │ Session  │ │ News   │ │ TrendEngine      │
   │ Filter   │ │ Filter │ │ (EMA, VWAP, BOS) │
   └────┬─────┘ └───┬────┘ └────────┬────────┘
        │           │               │
        └─────┬─────┘               │
              ▼                     ▼
     ┌─────────────────┐   ┌──────────────────┐
     │ VolatilityEngine│   │ EntryStrategy    │
     │ (spread, ATR,   │   │ (validação de    │
     │  range candle)  │   │  confluência)     │
     └────────┬────────┘   └────────┬─────────┘
              │                     │
              │                     ▼
              │              ┌──────────────┐
              │              │ AIDecision   │
              │              │ Stub (v1.0)  │
              │              └──────┬───────┘
              │                     │
              │                     ▼
              │              ┌──────────────┐
              │              │ RiskEngine   │
              │              │ (sizing, DD, │
              │              │  circuit brk)│
              │              └──────┬───────┘
              │                     │
              │                     ▼
              │              ┌──────────────┐
              │              │ TradeEngine  │
              │              │ (executar,   │
              │              │  trail, BE)  │
              │              └──────┬───────┘
              │                     │
              ▼                     ▼
     ┌──────────────┐      ┌──────────────────┐
     │  FileLogger  │      │    DBLogger      │
     │  (CSV/JSON)  │      │  (TCP → Python)  │
     └──────────────┘      └────────┬─────────┘
                                    │
                          ┌─────────▼─────────┐
                          │  Python FastAPI   │
                          │  + PostgreSQL     │
                          └─────────┬─────────┘
                                    │
                          ┌─────────▼─────────┐
                          │  Next.js Dashboard│
                          └───────────────────┘
```

---

## Estrutura de Pastas

```
Quan5/
│
├── MQL5/                              # Código-fonte do EA MetaTrader 5
│   ├── Core/
│   │   ├── Interfaces/                # Definições de interfaces puras
│   │   │   ├── IAIDecisionLayer.mqh   # Contrato de integração IA/ML
│   │   │   ├── IEntryStrategy.mqh     # Contrato de geração de sinais
│   │   │   ├── IMarketDataProvider.mqh # Contrato de acesso a dados de mercado
│   │   │   ├── INewsProvider.mqh      # Contrato de filtro de notícias
│   │   │   ├── IRiskManager.mqh       # Contrato de gestão de risco
│   │   │   ├── ITradeExecutor.mqh     # Contrato de execução de trades
│   │   │   ├── ITrendAnalyzer.mqh     # Contrato de análise de tendência
│   │   │   └── IVolatilityFilter.mqh  # Contrato de filtro de volatilidade
│   │   ├── Types/
│   │   │   └── Types.mqh              # Enums, structs, constantes
│   │   └── EventBus.mqh               # Dispatcher pub/sub interno
│   │
│   ├── Engines/
│   │   ├── MarketDataEngine.mqh       # Candle, tick, ATR, spread, sessão
│   │   ├── TrendEngine.mqh            # EMA, VWAP, BOS, momentum
│   │   ├── VolatilityEngine.mqh       # Contexto ATR, spread, expansão candle
│   │   ├── EntryStrategyEngine.mqh    # Validação de confluência, detecção setup
│   │   ├── RiskEngine.mqh             # Dimensionamento, drawdown, shutdown
│   │   └── TradeEngine.mqh            # Abrir, trail, breakeven, parcial
│   │
│   ├── Filters/
│   │   ├── SessionFilter.mqh          # Londres, NY, overlap, evitar rollover
│   │   └── NewsFilter.mqh             # Blackout de eventos de alto impacto
│   │
│   ├── AI/
│   │   └── AIDecisionStub.mqh         # Pass-through para futura integração ML
│   │
│   ├── Indicators/
│   │   ├── EMAWrapper.mqh             # Handle iMA encapsulado com cache
│   │   ├── VWAPCalculator.mqh         # Cálculo VWAP por sessão
│   │   └── ATRWrapper.mqh             # Handle iATR encapsulado com cache
│   │
│   ├── Logging/
│   │   ├── FileLogger.mqh             # Logging em arquivo CSV / JSON
│   │   └── DBLogger.mqh               # Encaminhamento de logs via socket para Python
│   │
│   ├── Config/
│   │   └── RobotConfig.mqh            # Todos os parâmetros de entrada + validação
│   │
│   ├── MT5Robot.mq5                   # Ponto de entrada principal do EA
│   └── README.md
│
├── PythonAI/                          # Serviço Python de análise + IA
│   ├── analytics/                     # Métricas de performance
│   ├── ml/                            # Modelos ML (stub)
│   ├── api/                           # Rotas FastAPI + WebSocket
│   ├── backtesting/                   # Executor de backtest + relatórios
│   ├── db/                            # Modelos SQLAlchemy + migrações
│   └── main.py                        # Ponto de entrada do serviço
│
├── Dashboard/                         # UI de monitoramento Next.js
│   ├── app/                           # Páginas (P&L, trades, analytics, config)
│   ├── components/                    # Componentes de UI reutilizáveis
│   └── lib/api.ts                     # Cliente REST + WebSocket
│
├── Config/                            # Configuração de runtime
│   ├── robot_config.json              # Parâmetros padrão (espelho JSON)
│   └── pairs_config.json              # Multiplicadores ATR por símbolo, overrides
│
├── Docs/                              # Documentação
│   ├── Architecture.md
│   ├── ModuleContracts.md
│   ├── RiskRules.md
│   ├── notes/                         # Notas de pesquisa / scratch
│   └── status/                        # STATUS, HANDOFF e checklist operacional
│
├── Backtests/                         # Resultados de backtest
│   ├── Reports/                       # Relatórios HTML/PDF gerados
│   └── Data/                          # Exportações de dados tick/barra históricos
│
├── William/                           # Pesquisa WD-GANN (Gann, BOOM)
├── MT5_Robot_Architecture.md          # Referência de arquitetura autoritativa
├── CLOCK.md                           # Marks do relógio BOOM (dado de runtime)
└── README.md                          # Este arquivo
```

---

## Documentação dos Módulos

### Tipos Core (`MQL5/Core/Types/Types.mqh`)

Definições centrais de tipos compartilhadas por todos os módulos. Contém:

**Enums:**
- `SignalType` — `SIGNAL_BUY`, `SIGNAL_SELL`, `SIGNAL_NONE`
- `TrendBias` — `BIAS_BULL`, `BIAS_BEAR`, `BIAS_RANGING`
- `LogEventType` — 13 tipos de evento, de `SIGNAL_DETECTED` a `EMERGENCY_SHUTDOWN`
- `RiskState` — `NORMAL`, `DAILY_BLOCKED`, `COOLDOWN`, `EMERGENCY`
- `SessionFlag` — Bitmask para Londres, NY, Overlap, Rollover, Asiática

**Structs:**
- `MarketSnapshot` — Bid, ask, spread, ATR, volume, flags de sessão, hora da barra
- `TrendContext` — Viés HTF/LTF, score de momentum, posição VWAP, status BOS, valores EMA
- `VolatilityContext` — Flag negociável, razão ATR, spread em pips, motivo de rejeição
- `TradeSignal` — Tipo, entrada, SL, TP, razão risco:retorno, motivo legível
- `RiskDecision` — Flag aprovado, lotes aprovados, motivo de bloqueio

### Interfaces (`MQL5/Core/Interfaces/`)

Oito interfaces puras definindo contratos para cada subsistema:

| Interface | Propósito | Implementada Por |
|-----------|-----------|------------------|
| `IMarketDataProvider` | Contrato de acesso a dados de mercado | `CMarketDataEngine` |
| `ITrendAnalyzer` | Contrato de análise de tendência | `CTrendEngine` |
| `IVolatilityFilter` | Contrato de avaliação de volatilidade | `CVolatilityEngine` |
| `IEntryStrategy` | Contrato de geração de sinais | `CEntryStrategyEngine` |
| `IRiskManager` | Contrato de decisão de risco | `CRiskEngine` |
| `ITradeExecutor` | Contrato de execução de trades | `CTradeEngine` |
| `IAIDecisionLayer` | Contrato de aprovação IA/ML | `CAIDecisionStub` (v1.0), `PythonBridgeAI` (v2.0) |
| `INewsProvider` | Contrato de filtro de notícias | `CMockNewsProvider` (v1.0), `ForexFactoryNewsProvider` (v2.0) |

### Market Data Engine (`MQL5/Engines/MarketDataEngine.mqh`)

**Papel:** Fonte única de verdade para todo estado de mercado. Nenhum outro módulo acessa a API MT5 diretamente.

**Responsabilidades:**
- Cache `CopyRates` invalidado em evento de nova barra
- Handles de indicadores (ATR14, ATR5) criados uma vez no `OnInit`
- Coleta de spread a partir de bid/ask
- Rastreamento de estado de sessão via bitmask
- Cache de rates multi-timeframe (M5, H1, H4)
- Detecção de nova barra via comparação de hora da barra

**Performance:** Zero redundância de recálculo. Todas as operações custosas são cacheadas. Gestão de handles segura em memória com `Deinitialize()` explícito.

### Trend Engine (`MQL5/Engines/TrendEngine.mqh`)

**Papel:** Determinar viés e força do mercado. Nunca dispara trades — apenas fornece contexto.

**Stack de Algoritmos:**
1. Fita de EMAs (20, 50, 200 em H1/H4) → viés macro
2. VWAP (sessão) → zona de reversão à média intraday
3. Break of Structure (BOS) → sequências HH/HL ou LH/LL em M15
4. Filtro de momentum → taxa de variação vs média de 20 períodos

**Detecção de Lateralização:** Quando o preço oscila dentro de 1.5× ATR da EMA 50 sem BOS confirmado → `BIAS_RANGING`. Nenhum trade em mercados lateralizados.

### Volatility Engine (`MQL5/Engines/VolatilityEngine.mqh`)

**Papel:** Proteger contra condições ruins de mercado. Atua como um gate antes de qualquer entrada.

| Verificação | Lógica | Ação em Falha |
|-------------|--------|---------------|
| Filtro de spread | spread > MaxSpreadPips | REJEITAR |
| Piso ATR | ATR14 < MinATR | REJEITAR (mercado morto) |
| Teto ATR | ATR14 > MaxATR | REJEITAR (spike de notícias) |
| Expansão de candle | Range da barra > 2.5× ATR14 | REJEITAR |
| Janela de liquidez | Fora da sessão permitida | REJEITAR |

### Entry Strategy Engine (`MQL5/Engines/EntryStrategyEngine.mqh`)

**Papel:** Validar confluência completa e gerar sinal de trade. O único módulo autorizado a solicitar um novo trade.

**Lógica de Confluência (todas obrigatórias para LONG):**
1. `TrendContext.htfBias == BIAS_BULL`
2. `TrendContext.bosConfirmed == true`
3. Preço fez pullback para zona EMA20 (dentro de 0.3× ATR)
4. `VolatilityContext.tradeable == true`
5. `SessionFilter.isPermittedWindow == true`
6. `NewsFilter.isClear == true`
7. Candle de confirmação: engulfing altista ou pin bar em M5/M15
8. `AIDecisionStub.approve() == true` (sempre true na v1.0)

### Risk Engine (`MQL5/Engines/RiskEngine.mqh`)

**Papel:** Última linha de defesa. Sobrescreve tudo. Nunca contornado.

**Dimensionamento de Posição (Fracionário Fixo):**
```
lotSize = (AccountBalance × RiskPerTrade%) / (StopLossPips × PipValue)
lotSize = clamp(lotSize, MinLot, MaxLot)
```

**Circuit Breakers:**

| Gatilho | Condição | Ação |
|---------|----------|------|
| Drawdown diário | PnL diário < -MaxDailyDrawdownPct% | Fechar tudo + bloquear até próximo dia |
| Perdas consecutivas | N perdas >= MaxConsecLosses | Pausar por CooldownMinutes |
| Stop de equity | Equity < StopEquityPct% do saldo | Shutdown de emergência (tudo fechado, EA desabilitado) |
| Máx. trades abertos | Posições abertas >= MaxOpenTrades | Bloquear novas entradas |
| Drawdown semanal | PnL semanal < -MaxWeeklyDrawdownPct% | Bloquear até segunda-feira |

**Máquina de Estados:**
```
NORMAL → DAILY_BLOCKED (reseta 00:05 UTC)
NORMAL → COOLDOWN (timer reseta no próximo trade)
NORMAL → EMERGENCY (reset manual necessário)
```

### Trade Engine (`MQL5/Engines/TradeEngine.mqh`)

**Papel:** Gerenciar o ciclo de vida de posições abertas.

**Funcionalidades:**
- **Break-even:** Mover SL para entrada + 0.5 pips quando preço avança 1× ATR a favor
- **Trailing stop:** Após break-even, trail SL a 1× ATR abaixo do swing low (longs) / acima do swing high (shorts)
- **Parcial:** Fechar 50% com lucro de 1.5× ATR; restante corre com trailing stop
- **TP Dinâmico:** TP inicial a 2× ATR; ajustado para swing high/low recente se mais próximo

Usa classe `CTrade` com tolerância de slippage e lógica de retry. Tempo de execução logado.

### Session Filter (`MQL5/Filters/SessionFilter.mqh`)

**Janelas Permitidas (UTC):**

| Sessão | Abertura | Fechamento | Notas |
|--------|----------|------------|-------|
| Londres | 08:00 | 16:00 | Janela principal |
| Nova York | 13:00 | 20:00 | Janela principal |
| Overlap Londres/NY | 13:00 | 16:00 | Maior prioridade |
| Rollover | 21:45 | 22:15 | BLOQUEADO sempre |
| Asiática | 00:00 | 08:00 | BLOQUEADO por padrão (configurável) |

Offsets de DST aplicados automaticamente com base no fuso horário do servidor do broker.

### News Filter (`MQL5/Filters/NewsFilter.mqh`)

**Arquitetura:** Mock-ready, live-ready. Interface `INewsProvider` injetada no momento de construção.

- **v1.0:** `CMockNewsProvider` — sempre retorna `true` (sem filtro)
- **v2.0:** `ForexFactoryNewsProvider` — requisição HTTP para API Python, dados cacheados do ForexFactory/TradingEconomics

Janela de blackout: ±30 minutos ao redor de eventos de alto impacto (NFP, CPI, FOMC, decisões de taxa).

### AI Decision Stub (`MQL5/AI/AIDecisionStub.mqh`)

**v1.0:** Interface pass-through. `approve()` sempre retorna `true`, `scoreSetup()` retorna `0.5`, `predictVolatilityRegime()` retorna `1.0`.

**Futuro:** Substituído por `PythonBridgeAI` que chama o endpoint FastAPI `/ai/score` via socket TCP local.

### Sistema de Logging (`MQL5/Logging/`)

Dois sinks simultâneos:

1. **FileLogger** — Escreve linhas CSV por evento. Schema:
   ```
   timestamp, event_type, symbol, direction, price, sl, tp, lots,
   spread_pips, atr, slippage_pips, exec_ms, reason, equity, balance
   ```

2. **DBLogger** — Encaminha JSON estruturado para API Python via socket TCP local (porta 9876). Fallback para file-only com fila de retry em falha de socket.

**Tipos de Evento:** `SIGNAL_DETECTED | ORDER_PLACED | ORDER_FILLED | SL_HIT | TP_HIT | TRAIL_MOVED | BREAKEVEN | PARTIAL_CLOSE | RISK_BLOCK | FILTER_BLOCK | EMERGENCY_SHUTDOWN | ERROR | HEARTBEAT`

---

## Sistema de Configuração

Todos os parâmetros definidos em `MQL5/Config/RobotConfig.mqh` como variáveis `input` do MT5 (acessíveis via Strategy Tester e diálogo de propriedades do EA) E espelhados em `Config/robot_config.json` para push remoto via dashboard.

### Grupos de Parâmetros

#### Gestão de Risco
| Parâmetro | Padrão | Descrição |
|-----------|--------|-----------|
| `InpRiskPerTradePct` | 0.5 | % do saldo arriscado por trade |
| `InpMaxDailyDrawdownPct` | 2.0 | Drawdown diário máximo (% do saldo inicial do dia) |
| `InpMaxWeeklyDrawdownPct` | 4.0 | Drawdown semanal máximo (%) |
| `InpMaxConsecLosses` | 3 | Perdas consecutivas antes do cooldown |
| `InpCooldownMinutes` | 60 | Duração do cooldown após perdas máximas |
| `InpStopEquityPct` | 20.0 | Limite de shutdown de emergência (%) |
| `InpMaxOpenTrades` | 2 | Máximo de posições abertas simultâneas |
| `InpMinRR` | 1.8 | Razão risco:retorno mínima |

#### Filtros de Volatilidade
| Parâmetro | Padrão | Descrição |
|-----------|--------|-----------|
| `InpMaxSpreadPips` | 2.0 | Spread máximo permitido em pips |
| `InpMinATR` | 5.0 | ATR mínimo (pips) — filtro de mercado morto |
| `InpMaxATR` | 50.0 | ATR máximo (pips) — filtro de spike de notícias |

#### Análise de Tendência
| Parâmetro | Padrão | Descrição |
|-----------|--------|-----------|
| `InpEMAFast` | 20 | Período da EMA rápida |
| `InpEMASlow` | 50 | Período da EMA lenta |
| `InpEMAMacro` | 200 | Período da EMA macro |
| `InpVWAPEnabled` | true | Habilitar filtro VWAP |

#### Sessões de Trading
| Parâmetro | Padrão | Descrição |
|-----------|--------|-----------|
| `InpLondonEnabled` | true | Permitir trading na sessão de Londres |
| `InpNewYorkEnabled` | true | Permitir trading na sessão de Nova York |
| `InpAsianEnabled` | false | Permitir trading na sessão asiática |
| `InpRolloverBlockMinutes` | 30 | Janela de blackout do rollover (minutos) |

#### Gestão de Trades
| Parâmetro | Padrão | Descrição |
|-----------|--------|-----------|
| `InpBreakevenTriggerATR` | 1.0 | Múltiplo ATR para ativar breakeven |
| `InpTrailingATR` | 1.0 | Distância do trailing stop (múltiplo ATR) |
| `InpPartialCloseRatio` | 0.5 | Fração a fechar no primeiro TP (50%) |

#### Logging
| Parâmetro | Padrão | Descrição |
|-----------|--------|-----------|
| `InpFileLoggingEnabled` | true | Habilitar logging em arquivo CSV |
| `InpDBLoggingEnabled` | true | Habilitar logging via socket TCP para Python |
| `InpDBSocketHost` | 127.0.0.1 | Host do socket da API Python |
| `InpDBSocketPort` | 9876 | Porta do socket da API Python |

### Regras de Validação

`ValidateConfig()` é chamado no `OnInit()` e aplica:
- `RiskPerTradePct` entre 0 e 100
- `MaxDailyDrawdownPct` positivo
- `MaxConsecLosses` >= 1
- `StopEquityPct` entre 0 e 100
- `MaxOpenTrades` >= 1
- `MinRR` >= 1.0
- `MaxSpreadPips` positivo
- `EMAFast < EMASlow < EMAMacro` (ordem estrita)

Falha rápida com `INIT_PARAMETERS_INCORRECT` se qualquer regra for violada.

---

## Gestão de Risco

### Máquina de Estados do Guard de Drawdown

```
                    NORMAL
                      │
        ┌─────────────┼─────────────┐
        │             │             │
        ▼             ▼             ▼
  DAILY_BLOCKED   COOLDOWN     EMERGENCY
        │             │             │
        ▼             ▼             ▼
   novo dia      timer expirado   reset manual
        │             │             │
        └─────────────┴─────────────┘
                      │
                      ▼
                   NORMAL
```

### Fórmula de Dimensionamento de Posição

```
pip_value     = contract_size × tick_value / tick_size
sl_value_base = sl_pips × pip_value
risk_amount   = AccountBalance() × RiskPerTradePct / 100
raw_lots      = risk_amount / sl_value_base
final_lots    = NormalizeDouble(clamp(raw_lots, MinLot, MaxLot), LotStep_digits)
```

### Sequência de Shutdown de Emergência

1. Fechar todas as ordens de mercado abertas a mercado
2. Deletar todas as ordens pendentes
3. Escrever evento `EMERGENCY_SHUTDOWN` no log
4. Definir `shutdownFlag = true` internamente
5. Enviar alerta ao dashboard via API

---

## Fluxo de Dados

```
[Feed do Broker MT5]
         │
         ▼
[MarketDataEngine] ──── constrói MarketSnapshot ────────────────────────┐
         │                                                               │
         ├──► [SessionFilter]  ──► isPermitted?                          │
         ├──► [NewsFilter]     ──► isClear?                              │
         │    (ambos devem passar)                                       │
         ▼                                                               │
[TrendEngine]  ──── produz TrendContext                                 │
         │                                                               │
         ▼                                                               │
[VolatilityEngine] ──── produz VolatilityContext                        │
         │                                                               │
         ▼                                                               │
[EntryStrategyEngine] ──── produz TradeSignal (ou NONE)                │
         │                                                               │
         ▼                                                               │
[AIDecisionStub] ──── aprovar / rejeitar (futuro gate ML)              │
         │                                                               │
         ▼                                                               │
[RiskEngine] ──── valida drawdown / sizing → RiskDecision              │
         │                                                               │
         ▼                                                               │
[TradeEngine] ──── execução / gestão de ordens                          │
         │                                                               │
         ▼                                                               │
[LoggingSystem] ──────────────────────────────────────────────────────►┘
         │
    ┌────┴────┐
    ▼         ▼
[FileLog] [Python API] ──► [PostgreSQL] ──► [Next.js Dashboard]
```

---

## Deploy

### EA MT5

1. Copie todo o conteúdo da pasta `MQL5/` para a pasta de dados do MetaTrader 5:
   ```
   <Dados MT5>/MQL5/Experts/MT5Robot/
   ```
2. Abra o MetaEditor, navegue até `Experts/MT5Robot/MT5Robot.mq5`
3. Compile (F7) — garanta zero erros e zero warnings
4. Anexe ao gráfico no terminal MT5
5. Configure os parâmetros de input pelo diálogo de propriedades do EA
6. Habilite "Allow Algo Trading" e "Allow DLL imports" nas configurações do terminal

### Serviço Python AI (Futuro)

```bash
cd PythonAI
pip install -r requirements.txt
python main.py
```

FastAPI roda em `localhost:8000`, PostgreSQL em `localhost:5432`.

### Dashboard (Futuro)

```bash
cd Dashboard
npm install
npm run dev
```

Next.js roda em `localhost:3000`.

---

## Diretrizes de Desenvolvimento

### Princípios

- **Clean Architecture** — Lógica de negócio desacoplada da execução e infraestrutura
- **SOLID** — Responsabilidade única, aberto/fechado, substituição Liskov, segregação de interfaces, inversão de dependência
- **Injeção de Dependência** — Toda conexão de módulos no `OnInit()`, sem dependências ocultas
- **Tipagem Forte** — Enums, structs, interfaces em todo lugar. Sem números mágicos ou strings soltas
- **Modular** — Cada módulo isolado, reutilizável e testável independentemente

### Proibido

- Sistemas de martingale ou grid
- Lógica de recuperação perigosa
- Valores de broker hardcoded
- Misturar lógica de execução com lógica de negócio
- Classes gigantes monolíticas
- Código spaghetti ou lógica duplicada

### Adicionando um Novo Módulo

1. Defina a interface em `Core/Interfaces/`
2. Implemente a classe na pasta `/Engines/` ou `/Filters/` apropriada
3. Conecte no `OnInit()` do `MT5Robot.mq5`
4. Limpe no `OnDeinit()`
5. Adicione parâmetros de configuração ao `RobotConfig.mqh` se necessário
6. Atualize `ValidateConfig()` com regras de validação

---

## Padrões de Performance MQL5

| Regra | Justificativa |
|-------|---------------|
| Handles de indicadores criados uma vez no `OnInit` | Evita leak de handles e alocação repetida |
| Handles liberados no `OnDeinit` | Previne vazamento de recursos na remoção do EA |
| `CopyRates` cacheado, invalidado em nova barra | Elimina fetches redundantes de dados |
| Sem operações custosas no `OnTick` | Mantém processamento de tick abaixo de 1ms |
| Lógica de nova barra para avaliação de sinais | Previne repainting e verificações redundantes |
| `NormalizeDouble` para todos os valores de preço/lotes | Evita rejeição do broker por precisão |
| Classe `CTrade` para todas as operações de ordem | Tratamento de erro e retry embutidos |
| Minimizar alocações dinâmicas no hot path | Reduz pressão de GC e fragmentação de memória |

---

## Roadmap de Escalabilidade

| Fase | Marco | Adições Principais |
|------|-------|-------------------|
| **v1.0** | Par único, paper trading | Arquitetura completa + IA mock + logs em arquivo |
| **v1.1** | Trading real (1 par) | DB logging live, dashboard v1 |
| **v1.2** | Multi-par (3–5 pares) | Config por símbolo, filtro de correlação |
| **v2.0** | Integração IA | Classificador de setups deployado, bridge Python ativa |
| **v2.1** | Detecção de regime | ML de regime de volatilidade com gate no trend engine |
| **v3.0** | Aprendizado por reforço | SL/TP adaptativo via política RL, gate paper → live |
| **v3.1** | Multi-broker | Camada de abstração de broker, benchmark de latência |

---

## Design Patterns

| Pattern | Onde Usado | Justificativa |
|---------|------------|---------------|
| **Strategy** | `EntryStrategyEngine`, `INewsProvider` | Trocar algoritmos sem alterar chamadores |
| **Facade** | `MarketDataEngine` | Interface única sobre múltiplas chamadas API MT5 |
| **Observer / Event Bus** | `EventBus.mqh` | Desacoplar eventos de log da lógica de negócio |
| **Dependency Injection** | `INewsProvider`, `IAIDecisionLayer` | Permite troca mock/live sem mudanças no código |
| **Template Method** | `BaseFilter` (SessionFilter, NewsFilter herdam) | Ciclo de vida compartilhado, lógica customizada por filtro |
| **Circuit Breaker** | `RiskEngine` | Proteger capital sob condições adversas |
| **Repository** | `db/models.py` | Desacoplar persistência da lógica de análise |

---

## Quick Start

1. Leia `MT5_Robot_Architecture.md` para a especificação completa da arquitetura
2. Revise `Config/robot_config.json` para os valores padrão dos parâmetros
3. Compile `MQL5/MT5Robot.mq5` no MetaEditor
4. Anexe a um gráfico com os parâmetros desejados
5. Monitore os logs em `<Dados MT5>/MQL5/Files/MT5Robot_*.csv`
6. (Futuro) Inicie o serviço Python AI e o dashboard Next.js para monitoramento live

---

*Esta é a documentação autoritativa do projeto. Toda implementação segue `MT5_Robot_Architecture.md` como fonte única de verdade.*
