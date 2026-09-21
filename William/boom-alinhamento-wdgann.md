# BOOM × WD-GANN — Documento de Alinhamento

> Como a estratégia BOOM (entrada pré-boom nos marks do `CLOCK.md`) se encaixa na
> arquitetura multi-agente WD-GANN v2 (`William/arquitetura-gann-agentes-v2.md`), e o
> contrato de validação que a transforma de "fé" em técnica medida.

**Data:** 2026-09-17
**Branch:** `feature/boom-strategy`
**Estado:** aprovado pelo utilizador — a implementação segue este documento.

---

## 1. Tese central

A estratégia BOOM assume que existem 32 "marks" fixos por dia (grelha de 45 min em
`CLOCK.md`) onde o mercado faz movimentos de impacto. Isso é, na linguagem da v2, uma
**hipótese de ciclo de tempo** — não uma verdade adquirida.

A v2 é explícita (secção 0.2 e 8):

> "Uma arquitetura séria trata cada técnica — ângulos, Square of Nine, ciclos, e sobretudo
> astro-ciclos — como uma hipótese a testar contra dados reais, não como verdade adquirida."

Consequência prática: o BOOM **não pode** ficar como um conjunto de regras que operam
sempre, sem medir se as marcas realmente prevêem algo no ativo em causa. Este documento
define o harness que faz essa medição — o que hoje falta ao plano BOOM.

A **regra de ouro original mantém-se válida** e é preservada: a retração pós-boom é
esperada; só motiva saída quando mitiga o FVG completo e o RSI(14) cruza as médias
(9/21/50/210) contra a posição. O que muda é: cada decisão deixa rasto, cada rasto é
avaliado, e o peso da técnica é ajustado pelo scoreboard — nunca à mão.

---

## 2. Mapeamento por camada (BOOM → v2)

| Componente BOOM | Camada na v2 | Papel |
|---|---|---|
| `CLOCK.md` / `BoomClock` (32 marks, 45 min) | Camada 1 — núcleo quantitativo | Aritmética circular pura. Corresponde ao **"Time MCP = configuração estática dentro do Data Scientist tool"** (v2 §10) e ao `timeCycles` (§3). Não é agente. |
| Viés H1 (`BiasDirection`, EMA20/50 + dead-zones ATR) | Camada 1 — tool determinística | Cálculo, não julgamento (v2 §1). |
| Zona FVG M15 (`BuildFVGs` / `ChooseZone`) | Camada 1 — tool determinística | Cálculo estrutural determinístico. |
| Confirmação M5 (momentum, toque, pin/engulfing) | Camada 1 — tool determinística | Cálculo. |
| `AtrValue`, `TargetSwings`, `BuildExit` | Camada 1 — tool determinística | Order model / risco de trade. |
| `decide()` pós-boom (RSI14 + EMA 9/21/50/210 + FVG mitigado) | Camada 1 — tool determinística | Regra pura, espelhada em Python e MQL5. |
| `RiskEngine.Approve()` / veto | Risk gate (v2 §5) | **Veto rígido, nunca voto.** O orquestrador não anula. |
| `CBoomManager` (máquina de estados) | Camada 1 + execução | Determinístico; emite veredictos e outcomes. |
| Scoreboard / pesos | Governança (v2 §8) | **A peça em falta.** O que este documento acrescenta. |

**Não entra** (nesta fase, por disciplina da v2): nenhum agente LLM decide entrada,
saída, direção ou tamanho no BOOM. Tudo o que é calculável permanece cálculo.

---

## 3. Contrato de veredicto

O BOOM passa a emitir um **`BoomVerdict`** — um subset do `MasterVerdict` da v2 (§4),
com a técnica identificada para o scoreboard.

```python
@dataclass
class BoomVerdict:
    asset: str            # "XAUUSD"
    timeframe: str        # "M5"
    technique: str        # "boom_clock_marks"
    timestamp: str        # fecho da barra M5 (naive, hora servidor Exness)
    mark: int             # minutos-do-dia do mark alvo (0..1439)
    direction: str        # "long" | "short" | "none"
    signal: str           # "bullish" | "bearish" | "neutral" | "no_signal"
    confidence: float     # 0..1, determinística (derivada do RR)
    preboom: bool         # True quando emitido na janela pré-boom
```

Regras:

- `confidence` é **determinística**, nunca produzida por LLM:
  `confidence_from_rr(rr) = min(rr / 3.0, 1.0)`, e `no_signal` quando não há setup válido.
- Um veredicto `no_signal` **também é registado** — saber quando a técnica não disparou
  é tão importante como quando disparou.
- O outcome é avaliado N barras M5 após o mark (default 30) e classificado
  `hit` / `miss` / `na` por `outcome_of()`.

Este contrato é a **interface** entre o BOOM (técnica) e a consolidação da v2 (§7): um
`BoomVerdict` entra no consenso ponderado com peso = precisão histórica validada.

---

## 4. Governança — tabelas

Espelho da v2 §9, com prefixo `gann_` para não colidir com o domínio TMT.
Schema canónico em `PythonAI/db/migrations/0001_gann_scoreboard.sql` (aplicável quando o
projeto principal ligar Postgres; nesta fase o scoreboard roda em ficheiro local).

| Tabela | Propósito |
|---|---|
| `gann_verdicts` | Cada `BoomVerdict` emitido (asset, timeframe, technique, timestamp, mark, direction, signal, confidence, preboom). |
| `gann_outcomes` | Resultado real N barras após cada veredicto (`hit`/`miss`/`na`) + pnl_r medido. |
| `gann_technique_scores` | Scoreboard por técnica × ativo × timeframe: `n`, `hit_rate`, `profit_factor`, `sharpe`, `last_updated`. |

Chave única de correlação: `(technique, asset, timeframe, timestamp, mark)`.

**Nesta fase** (decisão do utilizador): local CSV/JSONL + schema SQL pronto, sem
dependência nova. Ficheiros:
`Backtests/Data/verdicts.csv` (veredictos+outcomes) e
`Backtests/Reports/technique_scores.{json,csv}`.

---

## 5. Scoreboard — como o peso é decidido

A v2 §7 exige que o peso de cada técnica venha da **precisão histórica validada**, não de
um valor fixo. Para o BOOM:

1. Cada `BoomVerdict` é gravado com o seu outcome.
2. `PythonAI/validation/scoreboard.py` agrega por `(technique, asset, timeframe)`:
   - `n` — número de veredictos com outcome;
   - `hit_rate` — fração de `hit`;
   - `profit_factor` — soma de R ganho / soma de R perdido (RR como peso);
   - `sharpe` — média(R)/desvio(R) normalizado.
3. O resultado é persistido em `technique_scores.json`/`.csv`.
4. Numa consolidação futura, `weight(boom) = f(profit_factor, sharpe)` — técnicas fracas
   perdem peso automaticamente; não são apagadas, só deixam de pesar tanto.

Isto vale igualmente para as marks, para o viés H1, para as zonas FVG: nenhuma técnica
tem estatuto especial por vir do `CLOCK.md` ou dos livros do Gann.

---

## 6. Validação estatística das marcas

Antes de confiar no `CLOCK.md`, a pergunta honesta da v2: **existe periodismo real de
45 min nos dados?**

`PythonAI/strategies/boom/cycle_scan.py`:

- detrend da série M5;
- periodograma (FFT real) + autocorrelação;
- top-5 períodos dominantes em minutos;
- **teste de hipótese 45 min**: energia no bin 45 min (e harmónicas 90/135/180) contra o
  piso de ruído espectral;
- sanidade por hora-do-dia (nº de picos vs nº de marks).

Saída `CycleReport`: `dominant_periods`, `hypothesis_energy_ratio`,
`verdict ∈ {strong, weak, none}`. Um `verdict = none` é informação legítima — significa
que o CLOCK.md não deve ser tratado como ciclo dominante, e sim como grelha operacional
não-validada.

---

## 7. Walk-forward

`PythonAI/run_boom_validation.py` espelha `run_validation.py` do AURUM:

1. `build_dataset.py` (M5 → M15/H1) + `backtesting/data_loader.py`;
2. `backtesting/walk_forward.oos_chunks` (chunk 60 / warmup 30);
3. `strategies/boom/engine.py` gera `BoomVerdict`s (gate pré-boom + L2 bias + L3 FVG +
   L4 confirmação; pós-boom via `decision.decide()`);
4. `backtesting/backtester.run_backtest` avalia os trades;
5. colige outcomes → `scoreboard` → `Backtests/Reports/boom-validation.md`.

Critérios de aprovação OOS (iguais ao AURUM): **`PF > 1.3` e `Sharpe > 1.2`**.

Se não houver dados reais no formato MT5 (`Backtests/Data/XAUUSD_M5.csv` no formato
`DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD`), a execução usa **dados sintéticos**
e o relatório marca explicitamente **PENDENTE-DADOS**. Nunca se inventam resultados.

---

## 8. Contrato de log MQL5 → scoreboard

Os ficheiros `MQL5/Engines/BoomStrategyEngine.mqh` e `MQL5/Engines/BoomManager.mqh` são
criados pelas Tasks 5–6 do plano BOOM. Quando existirem, acrescentar **exatamente** estas
linhas (aditivas, sem alterar lógica):

Em `CBoomStrategyEngine::EvaluateInternal`, imediatamente antes do `return true` (após
publicar o sinal):

```mql5
PrintFormat("[BOOM-VERDICT]|%s|%d|%s|%.2f",
            TimeToString(decisionClose, TIME_DATE | TIME_MINUTES),
            m_marks[ /* mark alvo mais próximo */ 0 ],   // ver nota
            candDir, rrLive);
```

Em `CBoomManager::CloseSeries` (ou no ponto onde a série é resolvida), após o fecho:

```mql5
PrintFormat("[BOOM-OUTCOME]|%s|%d|%s|%s",
            TimeToString(TimeCurrent(), TIME_DATE | TIME_MINUTES),
            markDoDia,
            m_dir,
            outcome);   // "hit" | "miss"
```

> **Nota de integração:** o mark alvo deve ser calculado com
> `MinutesUntilNextMark`/`MinuteOfDay` de `MQL5/Filters/BoomClock.mqh`; o autor da Task 5
> deve expor o mark usado no sinal. O formato acima é o contrato — não o alterar sem
> atualizar `PythonAI/validation/import_mql5_log.py`.

`PythonAI/validation/import_mql5_log.py` lê `MQL5/Files/*.log` (Journal exportado) e
converte estas linhas em registos de `Backtests/Data/verdicts.csv`. Parser sem
dependências, sem DB.

---

## 9. Roadmap BOOM dentro da v2

| Fase v2 | Entrega | BOOM |
|---|---|---|
| 0 — Fundação | 1 fonte de dados, núcleo quantitativo chamado diretamente | `clock` + `decision` + engines MQL5 (plano original) |
| 1 — Interpretação | Risk gate + motor de consolidação | `verdict` + `scoreboard` + `cycle_scan` (este doc) |
| 2 — Governança | Scoreboard, backtesting, pesos dinâmicos | `run_boom_validation.py` OOS contínuo |
| 3 — Experimental | Astro + Psychology | — |
| 4 — Produto | Dashboard, alertas | report `boom-validation.md` |

Trend Master / Market Structure Master só entram **depois** da Fase 2, limitados pelo gate
pré-boom: nunca diluem a vantagem determinística do núcleo.

---

## 10. Prática regulatória (v2 §11)

Saída **informativa**, não aconselhamento financeiro; o sistema **não executa ordens por
conta própria**. Análise e execução real ficam separadas, com aprovação humana explícita
enquanto o scoreboard acumula histórico. Se o BOOM for mostrado a terceiros ou
produtizado, confirmar com um advogado se "sinais de trading automatizados" são serviço
regulado na jurisdição aplicável.

---

## 11. Ficheiros que implementam este documento

| Ficheiro | Etapa |
|---|---|
| `PythonAI/strategies/boom/verdict.py` + `tests/test_boom_verdict.py` | Task 9 |
| `PythonAI/validation/scoreboard.py` + `tests/test_scoreboard.py` | Task 10 |
| `PythonAI/db/migrations/0001_gann_scoreboard.sql` | Task 10 |
| `PythonAI/strategies/boom/cycle_scan.py` + `tests/test_cycle_scan.py` | Task 11 |
| `PythonAI/strategies/boom/engine.py` + `tests/test_boom_engine.py` | Task 12 |
| `PythonAI/run_boom_validation.py` | Task 12 |
| `PythonAI/validation/import_mql5_log.py` + `tests/test_import_mql5_log.py` | Task 13 |
| `MQL5/Engines/BoomStrategyEngine.mqh`, `MQL5/Engines/BoomManager.mqh` | Task 13 (hooks — só quando as Tasks 5–6 existirem) |
| `PythonAI/analytics/performance.py` + `tests/test_performance.py` | Task 10 |
| `PythonAI/run_boom_validation.py` + `tests/test_run_boom_validation.py` | Task 12 |
| `PythonAI/validation/import_mql5_log.py` + `tests/test_import_mql5_log.py` | Task 13 |
| `MQL5/Logging/BOOM_VERDICT_LOG.md` | Task 13 (contrato dos hooks para as Tasks 5–6) |

**Estado (2026-09-17):** Tasks 9–12 e a parte Python da Task 13 **implementadas e
testadas** (suite verde). Hooks MQL5 da Task 13 **delegados, por decisão do utilizador, à
autora das Tasks 5–6** (donos de `BoomStrategyEngine.mqh`/`BoomManager.mqh`); o contrato
está congelado em `MQL5/Logging/BOOM_VERDICT_LOG.md`. Walk-forward sobre dados reais
**pendente** (export MT5); até lá o relatório corre em sintético marcado PENDENTE-DADOS.

---

*Documento de continuidade: qualquer agente que retome esta linha deve ler as secções 1–4
antes de escrever código, e a secção 11 para saber o que já foi feito.*
