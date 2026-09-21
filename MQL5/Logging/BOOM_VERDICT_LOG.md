# Contrato de log — BOOM verdicts/outcomes

Linhas **aditivas** que as Tasks 5–6 devem escrever no Journal para alimentar o
scoreboard WD-GANN. Não alterar o formato sem atualizar
`PythonAI/validation/import_mql5_log.py` e a secção 8 de
`William/boom-alinhamento-wdgann.md`.

## Formato

```
[BOOM-VERDICT]|<timestamp>|<mark>|<direction>|<rr>
[BOOM-OUTCOME]|<timestamp>|<mark>|<direction>|<outcome>
```

| Campo | Valores | Notas |
|---|---|---|
| `timestamp` | `2024.01.05 00:25` (`TimeToString(..., TIME_DATE\|TIME_MINUTES)`) | fecho da barra M5 |
| `mark` | minutos-do-dia `0..1439` | usar `MinuteOfDay()`/`MinutesUntilNextMark()` de `MQL5/Filters/BoomClock.mqh` |
| `direction` | `long` \| `short` | minúsculas |
| `rr` | `%.2f` | RR vivo do sinal; `confidence = min(rr/3, 1)` |
| `outcome` | `hit` \| `miss` \| `na` | resolvido pelo `CBoomManager` |

Sem espaços em torno de `|`. Uma ocorrência por veredicto/outcome.

## Onde escrever

Em `CBoomStrategyEngine::EvaluateInternal`, imediatamente antes do `return true`, após
publicar o sinal:

```mql5
PrintFormat("[BOOM-VERDICT]|%s|%d|%s|%.2f",
            TimeToString(decisionClose, TIME_DATE | TIME_MINUTES),
            markAlvo,          // expor o mark usado no sinal
            candDir,           // "long" | "short"
            rrLive);
```

Em `CBoomManager::CloseSeries` (ou onde a série é resolvida), após o fecho:

```mql5
PrintFormat("[BOOM-OUTCOME]|%s|%d|%s|%s",
            TimeToString(TimeCurrent(), TIME_DATE | TIME_MINUTES),
            markDoDia,
            m_dir,
            outcome);          // "hit" | "miss" | "na"
```

> O autor da Task 5 deve **expor** o `mark` efetivamente usado no sinal; o parser
> emparelha veredicto e outcome por `(mark, direction)`, na ordem de aparecimento.

## Consumo no Python

```python
from validation.import_mql5_log import import_log, write_rows
write_rows(import_log("MQL5/Files/journal.log"), "Backtests/Data/verdicts.csv")
```

Veredicto sem outcome correspondente é gravado como `na`. O `pnl_r` derivado é
`+rr` em `hit` e `-1.0` em `miss`.
