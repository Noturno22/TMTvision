# AURUM Engine — Validação (PythonAI)

## Visão geral

Pipeline Python de validação walk-forward da estratégia AURUM (XAUUSD).
4 camadas com unanimidade: relógio CLOCK + viés H1 + estrutura SMC M15 + confirmação M5.
Backtester OHLC com custos (spread, slippage); relatório markdown com PF, Sharpe e DD.

## Estrutura

```
strategies/aurum/    clock.py, bias.py, indicators.py, structure.py,
                     confirmation.py, order.py, engine.py, timeutil.py
backtesting/         data_loader.py, backtester.py, walk_forward.py, report.py
build_dataset.py     M5 -> M15/H1 (resample)
run_validation.py    orquestrador walk-forward + relatório
strategies/boom/     clock.py, decision.py, verdict.py, cycle_scan.py, engine.py
validation/          scoreboard.py, import_mql5_log.py (governança WD-GANN)
run_boom_validation.py  walk-forward BOOM (marks pré-boom) + relatório
tests/               suíte pytest (AURUM + BOOM + governança)
```

## Exportar dados reais (MT5 Exness)

1. No MetaTrader 5: janela Market Watch -> clicar com o botão direito em `XAUUSD`
   -> guia **Bars** -> selecionar período **M5** e intervalo desejado
   -> **Export** (CSV). O cabeçalho exportado segue o padrão MT5:
   `DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD`.
2. Gravar como `Backtests/Data/XAUUSD_M5.csv` (timestamps em hora do servidor Exness).
3. Construir os timeframes (M5 -> M15 -> H1):

```
PythonAI\.venv\Scripts\python.exe PythonAI/build_dataset.py
```

4. Rodar a validação walk-forward:

```
PythonAI\.venv\Scripts\python.exe PythonAI/run_validation.py
```

O relatório sai em `Backtests/Reports/aurum-validation.md`.

**Critérios de aprovação (OOS contínuo):** `PF > 1.3` e `Sharpe > 1.2`.

## Estratégia BOOM (governança WD-GANN)

Mesmo pipeline, mas a técnica é `boom_clock_marks` (32 marks de 45 min do
`CLOCK.md`), tratada como **hipótese a validar** — ver `William/boom-alinhamento-wdgann.md`.

```
PythonAI\.venv\Scripts\python.exe PythonAI/run_boom_validation.py
```

Gera `Backtests/Reports/boom-validation.md`, `Backtests/Reports/technique_scores.{json,csv}`
e `Backtests/Data/verdicts.csv`. Sem `Backtests/Data/XAUUSD_M5.csv` real, corre em dados
sintéticos e o relatório marca **PENDENTE-DADOS** (nunca inventa resultados).

Scoreboard de decisões do Journal MT5 (`[BOOM-VERDICT]` / `[BOOM-OUTCOME]`):

```python
from validation.import_mql5_log import import_log, write_rows
write_rows(import_log("MQL5/Files/journal.log"), "Backtests/Data/verdicts.csv")
```

## Histórico persistente (Supabase)

O dashboard `/api/history` e `/api/performance` salvam os deals fechados no
Supabase e voltam a ler da base quando o MT5 está offline.

1. Rodar `PythonAI/db/migrations/0002_trade_history_supabase.sql` no SQL Editor
   do projeto Supabase (cria `public.trade_history`, índices e RLS).
2. Definir variáveis de ambiente antes de iniciar a API:
   - `SUPABASE_URL` = URL do projeto;
   - `SUPABASE_KEY` (ou `SUPABASE_SERVICE_ROLE_KEY`) = chave service_role;
   - `SUPABASE_HISTORY_TABLE` = opcional, default `trade_history`.
3. Resposta da API inclui `source`: `mt5` (sync recente) ou `supabase` (fallback).

Nunca gravar chaves em `Config/` ou no repositório.

## Convenções

- Timestamps naive = hora servidor Exness.
- Ouro: `point = 0.01`, `pip = 0.10`. Preços em dólares.
- Tipos: parâmetros de risco `--chunk-days > --warmup-days` (`chunk` 60, `warmup` 30).

## Testes

```
PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q
```