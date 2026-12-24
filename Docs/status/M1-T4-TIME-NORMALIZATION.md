# M1-T4 ? Normaliza??o Temporal (Market Data)

**Status:** implementado (M1-T4) ? c?digo + testes + pol?tica documentada.  
**Escopo:** `PythonAI/marketdata/time_normalize.py` (sem integra??o em loader/AURUM/`/ai/decision`).  
**Princ?pio:** n?o inventar timezone; n?o assumir UTC para naive; convers?es expl?citas e audit?veis.

## 1. UTC vs timezone do servidor

- **UTC** ? a refer?ncia absoluta de instante (sem DST). Usado como forma can?nica de compara??o/armazenamento quando a origem ? conhecida.
- **Timezone do servidor (broker/Exness MT5)** ? o timezone local usado pelo servidor para carimbar candles/logs. Pode ter offset fixo ou regras DST dependendo da configura??o do servidor/s?mbolo/infra.
- **Regra:** nunca converter "timestamp do servidor" para UTC sem saber qual ? o timezone do servidor. Se desconhecido, manter como `naive_unknown_timezone` (sem UTC inventado).

## 2. Timestamps aware vs naive

- **Aware (timezone-aware):** `datetime` com `tzinfo` e `utcoffset()` v?lido. Representa um instante inequ?voco (ou ao menos um offset expl?cito). Pode ser convertido para UTC por `astimezone(timezone.utc)`.
- **Naive (timezone-naive):** `datetime` sem tzinfo. **N?o representa instante global seguro**. O mesmo "2026-01-02 12:00" pode ser UTC, Lisboa, Exness-server, etc.
- **Pol?tica:** naive + source_tz conhecido => pode localizar explicitamente; naive + source_tz desconhecido => **n?o converter para UTC**, retornar estado desconhecido.

## 3. Pol?tica de convers?o

Implementada em `PythonAI/marketdata/time_normalize.py`:

| Caso | Comportamento |
|---|---|
| aware | preserva original; `utc = original.astimezone(UTC)`; `source_tz` informativo |
| naive + `source_tz` conhecido | localiza com pol?tica DST expl?cita; converte para UTC; preserva original |
| naive + `source_tz` desconhecido | `utc=None`, `status=naive_unknown_timezone`, `reason=source_timezone_unknown` |
| naive convertido sem `source_tz` | erro `utc_conversion_requires_source_tz` (bloqueio) |
| tipo inv?lido | erro `invalid_type:timestamp` |
| config tz inv?lida/vazia/desconhecida | erro `invalid_timezone_config` / `unknown_timezone:*` |

API: `normalize_timestamp()`, `to_utc()`, `localize_naive()`, `safe_compare()`, `resolve_timezone()`.

## 4. Pol?tica DST

DST s? se aplica a timestamps **naive** localizados numa timezone real (IANA/ZoneInfo). Timestamps aware n?o s?o "relocalizados".

### Amb?guo (hora repete no fall-back)
- `ambiguous="raise"` (default): bloqueia com `ambiguous_local_time`.
- `ambiguous="earliest"`: escolhe fold 0 (instante mais cedo / offset DST, antes do fall-back).
- `ambiguous="latest"`: escolhe fold 1 (instante mais tarde / offset padr?o, ap?s fall-back).

### Inexistente (hora salta no spring-forward)
- `nonexistent="raise"` (default): bloqueia com `nonexistent_local_time`.
- `nonexistent="shift_forward"`: encontra o **pr?ximo minuto local v?lido** na timezone alvo (scan minuto-a-minuto, m?x. 6h). N?o usa salto fixo cego (ex.: "sempre +5 min"); resolve o primeiro wall-time existente conforme as regras da timezone (cobre gaps de 30/45/60/120 min). Se n?o houver tempo v?lido dentro do limite, bloqueia com `nonexistent_local_time_unresolvable`.

Motivo do limite/bloqueio: para dados de trading, uma convers?o inventada ? pior que HOLD/bloqueio audit?vel.

## 5. Timezone desconhecido

- `resolve_timezone(None)` => `None`.
- `normalize_timestamp(naive, source_tz=None)` => n?o assume UTC.
- `to_utc(naive, source_tz=None)` => erro expl?cito.
- Compara??o mixed aware/naive => erro `unsafe_compare_mixed_aware_naive`.

## 6. Conven??o Exness (estado atual)

- `EXNESS_SERVER_TZ = None` no c?digo.
- **Conven??o atual: desconhecida / pendente de confirma??o verific?vel.**
- N?o assumir UTC, n?o assumir Europe/Lisbon, n?o assumir GMT+2/+3 sem evid?ncia de config/servidor/documenta??o oficial confirmada.
- Quando confirmada, registrar em config expl?cita (n?o hardcode silencioso) e adicionar teste de contrato.

## 7. Consequ?ncias de usar naive sem source_tz

- N?o ? poss?vel obter UTC confi?vel => risco de desalinhamento MTF, sinais fora de sess?o, backtest com barras "do futuro" ou fora de ordem real.
- O sistema deve tratar como **dado temporal n?o confi?vel** (bloquear convers?o; gates futuros M1-T5/M1-T7 devem produzir HOLD/raz?o t?cnica).
- Nunca "corrigir" assumindo UTC.

## 8. Evid?ncia de testes (M1-T4)

- `PythonAI/tests/test_marketdata_time_normalize.py` ? cobre UTC, offset, naive, convers?o expl?cita, amb?guo (NY/Lisboa), inexistente (NY/Lisboa/Lord Howe 30min), compare timezones, preserva??o de instante, config TZ inv?lida, Exness desconhecido.
- Regress?o: `test_marketdata_validator.py`, `test_marketdata_chronology.py`, suite PythonAI completa.

## 9. Limita??es

- `shift_forward` resolve por busca do pr?ximo minuto local v?lido (determin?stico com tzdb instalada). N?o cobre casos patol?gicos fora da janela de 6h (bloqueia).
- Sem integra??o no loader/`/ai/decision`/AURUM (escopo posterior: M1-T5/M1-T7).
- Timezone Exness permanece desconhecido (pend?ncia externa de evid?ncia).
