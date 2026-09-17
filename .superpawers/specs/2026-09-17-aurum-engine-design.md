# AURUM Engine — Design Document

> Data: 2026-09-17 · Status: Aprovado · Mercado: XAUUSD (MT5 Exness) · Tempos quadros: M5, M15, H1

## 1. Objetivo

Construir uma **estratégia única e precisa** para day trading de XAUUSD (ouro), em M5/M15/H1,
materializada como sistema Python de backtesting com validação rigorosa (walk-forward).
Distinta do robô MT5 atual (pullback + EMA) — o AURUM é um sistema multi-camada próprio.

"Única": combina **relógio temporal de 45 minutos** (CLOCK.md), viés de sessão H1,
estrutura SMC e reversão de precisão M5 num único motor com regra de unanimidade.
"Precisa": aprovação condicionada a **PF > 1.3 e Sharpe > 1.2 em dados out-of-sample contínuos**.

## 2. Escopo

### Dentro
- Importador de dados XAUUSD (CSV do MT5 Exness) normalizado em dólares.
- Estratégia AURUM em Python (`PythonAI/strategies/aurum/`) com 4 camadas isoladas e testáveis.
- Backtester OHLC por barra com custos realistas (spread + slippage).
- Walk-forward (IS → OOS) e relatório de validação.
- Versionamento git completo do código e relatórios.

### Fora (fases futuras)
- Port da estratégia para MQL5 / robô ao vivo.
- Dashboard, integração IA, multi-par.

## 3. Dados

| Item | Valor |
|---|---|
| Ativo | XAUUSD apenas |
| Broker | Exness (MT5, 2 dígitos, `point = 0.01`, `pip = 0.10`) |
| Timeframes | M5, M15, H1 |
| Profundidade | mínimo 3 anos (ideal 5) |
| Exportação | CSV do MT5 do próprio usuário → `Backtests/Data/` |
| Horário de referência | Hora do servidor Exness (UTC+2/+3) |

Normalização: ouro é precificado em dólares. ATR/spread em **dólares**, nunca pips.
Config `pairs_config.json` de ouro já usa multiplicadores próprios (2 dígitos).

## 4. Arquitetura

Camadas independentes, cada uma com saída tipada e teste unitário. O sinal exige
**unanimidade**: se qualquer camada falha, não há trade (precisão > frequência).

```
CLOCK.md (marca de 45 min)          → habilita janela de entrada
   │
   ├─ L1 Viés de Sessão (H1)        → BIAS_BULL / BIAS_BEAR / NEUTRAL
   │     · EMA 20/50 em H1
   │     · Premium/Discount vs VWAP do dia (só negociar em desconto p/ long, prêmio p/ short)
   │     · Regime ATR H1 (contração/expansão — filtra morto e spike)
   │
   ├─ L2 Estrutura SMC (M15)        → Zona de entrada + SL estrutural + alvo de liquidez
   │     · Liquidity sweep (wick além do swing + fechamento de volta)
   │     · BOS confirmado na direção de L1
   │     · FVG / order block → zona de retorno
   │
   └─ L3 Confirmação de Reversão (M5) → Sinal LONG/SHORT
         · Preço retomou a zona
         · Absorção (desaceleração de impulso + range encolhendo)
         · Candle de confirmação (pin bar / engulfing) na zona
         · SL = borda da zona + buffer ATR; meta em zona de liquidez oposta (RR ≥ 1.5)
```

### Relógio de Sessão (CLOCK.md)
- O bot **só avalia entradas** no **beat exato da marca** do CLOCK.md
  (00:30, 01:15, 02:00, 02:45, …, 23:45 — 32 marcas/dia, escala de 45 minutos).
- Como as janelas de 45 min cobririam o dia inteiro contiguamente, o filtro de
  precisão real é **temporal no beat**: a vela de decisão em M5 fecha exatamente
  na marca; se as camadas confirmam, a entrada ocorre no preço de fecho dessa vela
  (== marca), com tolerância configurável (`clock_tolerance_minutes`, padrão 0).
- **Gestão de trades abertos** (trail, SL/TP, parcial) roda ininterruptamente.
- Horário de referência: hora do servidor Exness dos timestamps exportados do MT5.

## 5. Regras de Risco e Dimensionamento

- Risco fixo: **0.5% da conta por trade** (`risk_per_trade_pct = 0.005`).
- SL sempre definido pela estrutura (borda de zona + buffer ATR), nunca arbitrário.
- RR mínimo **1.5**; TP em zona de liquidez oposta.
- Máximo **1 posição** em XAUUSD por vez.
- **Proibido**: martingale, grid, recuperação agressiva (regra do projeto).
- Custos no backtest: spread Exness típico XAUUSD (≈ US$ 0,25 por lado) + slippage de 1 tick.

## 6. Validação Rigorosa (critério de aprovação)

1. **Walk-forward rolante**: janela IS de 12 meses → OOS de 3 meses, avançando 3 meses por iteração.
2. **Aprovação só se**: `ProfitFactor > 1.3` **e** `Sharpe > 1.2` calculados **somente** sobre os
   períodos OOS concatenados (nunca sobre IS).
3. **Consistência anual**: relatório por ano civil com PF, Sharpe, win rate, max drawdown.
4. **Custos realistas**: spread + slippage incluídos em todos os trades simulados.
5. Execução no **open da barra de confirmação** (sem lookahead, sem repainting).
6. Sensibilidade a custos: rodar com spread base ×1, ×2, ×3 e reportar.

## 7. Estrutura de Arquivos

```
PythonAI/
├── strategies/aurum/
│   ├── __init__.py
│   ├── clock.py            # Camada/relógio: marcas CLOCK + janelas de entrada
│   ├── bias.py             # L1: viés de sessão H1 (EMA, VWAP, regime ATR)
│   ├── structure.py        # L2: SMC (sweep, BOS, FVG, zonas)
│   ├── confirmation.py     # L3: reversão M5 (zona + absorção + candle)
│   ├── engine.py           # Motor AURUM: unanimidade das 4 camadas
│   └── order.py            # Regras de gestão (SL/TP/RR/parcial) — sem execução
├── backtesting/
│   ├── data_loader.py      # Importador CSV XAUUSD → DataFrame normalizado
│   ├── backtester.py       # Simulador OHLC por barra + custos
│   ├── walk_forward.py     # Split IS→OOS e execução por janela
│   └── report.py           # Relatório de validação (PF, Sharpe, anual)
Backtests/Reports/aurum-validation.md   # Prova emitida pelo sistema
CLOCK.md                                 # Fonte do relógio (já existe)
```

## 8. Testes (TDD)

- `tests/test_clock.py` — marcas do CLOCK, janela de 45 min, fora da janela = bloqueado.
- `tests/test_bias.py` — BIAS correto em cenário bull/bear/ranging.
- `tests/test_structure.py` — detecção sweep, BOS, zona FVG.
- `tests/test_confirmation.py` — absorção + candle em zona.
- `tests/test_order.py` — SL/TP derivados da zona, RR ≥ 1.5.
- `tests/test_backtester.py` — custos aplicados, sem lookahead.
- `tests/test_walk_forward.py` — splits corretos e nomes de colunas.

## 9. Critérios de Aceitação

- [ ] Importador carrega CSV do MT5 Exness XAUUSD nos 3 timeframes.
- [ ] Todas as camadas têm testes unitários passando.
- [ ] Backtester aplica spread + slippage em cada trade.
- [ ] Walk-forward roda e produz relatório OOS concatenado.
- [ ] Aprovação PF>1.3 e Sharpe>1.2 verificável no relatório (ou reprovação explícita com motivos).