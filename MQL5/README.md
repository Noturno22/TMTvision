//+------------------------------------------------------------------+
//|                                            MT5Robot_Architecture.md |
//|               Institutional-Grade MT5 Trading System              |
//+------------------------------------------------------------------+

# MT5 Robot — Project Structure

## Overview
This directory contains the MQL5 source code for the institutional-grade
day trading robot. See `MT5_Robot_Architecture.md` at the project root
for the full architecture specification.

## Directory Map

```
/Core/          — Interfaces, types, event bus
/Engines/       — Market data, trend, volatility, entry, risk, trade
/Filters/       — Session filter, news filter
/AI/            — AI decision stub (future ML bridge)
/Indicators/    — EMA, VWAP, ATR wrappers
/Logging/       — File logger, DB logger
/Config/        — Robot configuration parameters
MT5Robot.mq5    — Main EA entry point
```

## Deployment
Copy the contents of this folder into the MQL5/Experts/ directory of your
MetaTrader 5 data folder. Compile `MT5Robot.mq5` from the MetaEditor.
