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
tests/               suíte pytest (41 testes)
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

## Convenções

- Timestamps naive = hora servidor Exness.
- Ouro: `point = 0.01`, `pip = 0.10`. Preços em dólares.
- Tipos: parâmetros de risco `--chunk-days > --warmup-days` (`chunk` 60, `warmup` 30).

## Testes

```
PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q
```