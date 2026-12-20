# ANALISE — Banca $100 USD, níveis N0–N3 (Parte 2 do plano PASSO2)

> **Stream B (Fortuna), 2026-12-20.** Só análise — **código MQL5 só depois
> de ok do usuário** (§6.9 do `HANDOFF-VISIONMAP-DIAGONAIS-PASSO2-20261220.md`).
> Níveis N0–N3 = **marcos de patrimônio** (decisão do usuário 2026-12-20).
> Base de código: `MQL5/Engines/RiskEngine.mqh:536` (`CalculateLotSize`) +
> `MQL5/Config/RobotConfig.mqh:200-209` (parâmetros de risco).

## 1. Premissas

- **Contrato XAUUSD padrão = 100 oz/lote** → 0.01 lote = 1 oz → **$1 de
  preço = $1 de P&L em 0.01 lote**. Verificar na conta
  (`SYMBOL_TRADE_CONTRACT_SIZE`) antes de qualquer decisão — o
  `CalculateLotSize` usa `OrderCalcProfit` e não hardcoda contrato
  (`RiskEngine.mqh:516`), então o sizing está correto para qualquer
  corretora; as tabelas abaixo são ilustrativas para o contrato padrão.
- Preção de referência: **$3,700/oz** (faixa dos mapas do Passo 2).
- Alavancagem da conta: **não é input do robô** (é da corretora) — tratada
  aqui como variável a verificar (§4).
- Conta cent: `ACCOUNT_BALANCE` volta em centavos, mas as regras são % —
  matemática idêntica, só muda a escala do $100 (= 10000 centavos).

## 2. O que o código faz hoje

`CalculateLotSize` (`RiskEngine.mqh:536-561`):

1. `riskAmount = saldo × InpRiskPerTradePct(1.5%) / 100` → em $100 = **$1.50**;
2. `riskPerLot = CashRiskForMove(SL, ..., 1.0 lote)` via `OrderCalcProfit`
   (respeita contrato/tick value/conta);
3. `rawLots = riskAmount / riskPerLot` → clamp em min/max → `MathFloor` no
   `lot step` → clamp de novo → `NormalizeDouble(…, 4)`.

Parâmetros relevantes (`RobotConfig.mqh:200-209`):

| Input | Valor | Papel no $100 |
|---|---|---|
| `InpRiskPerTradePct` | 1.5% | alvo por trade = $1.50 em N0 |
| `InpMaxDailyDrawdownPct` | 10.0% | $10/dia — **regra do usuário: vale até em banca $100** (comentário da própria linha 201) |
| `InpMaxWeeklyDrawdownPct` | 20.0% | $20/semana |
| `InpMaxConsecLosses` + `InpCooldownMinutes` | 3 + 60min | 3 losses ≈ $4.50–12 (ver §3) → pausa |
| `InpStopEquityPct` | 20.0% | stop de emergência em $80 |
| `InpMaxRiskPerLegPct` | 3.0% | **só alerta, nunca bloqueia** (linha 206) |
| `InpRiskMarginBuffer` | 3.0 | free margin ≥ 3× margem do lote (§4) |
| `InpMaxOpenTrades` | 2 | no máximo 2 minilotes simultâneos |
| `InpMinRR` | 1.8 | inalterado |

**Efeito central do lote mínimo:** quando `rawLots < 0.01`, o clamp **para
CIMA** em 0.01 — o `1.5%` vira **teto quebrado para cima**, não valor
exato. Em $100 o risco efetivo é dominado pelo lote mínimo, não pelo %.

## 3. Comportamento por saldo (tabela — lote padrão, risco alvo 1.5%)

`lots = floor(clamp((B×1.5%) / (100×D)))` onde D = distância do SL em $;
risco efetivo = `lots × 100 × D / B`.

| Saldo | Nível | SL D=$1 | SL D=$2 | SL D=$4 |
|---|---|---|---|---|
| $100 | **N0** | 0.01 → $1 → **1.00%** | 0.01 → $2 → **2.00%** | 0.01 → $4 → **4.00%** ⚠ |
| $150 | **N1** | 0.02 → $2 → **1.33%** | 0.01 → $2 → **1.33%** | 0.01 → $4 → **2.67%** |
| $200 | **N2** | 0.03 → $3 → **1.50%** | 0.01 → $2 → **1.00%** | 0.01 → $4 → **2.00%** |
| $300 | **N3** | 0.04 → $4 → **1.33%** | 0.02 → $4 → **1.33%** | 0.01 → $4 → **1.33%** |

Leituras:

- **N0 é o nível mais frágil:** com SL largo (D≥$4, plausível em ouro com
  ATR alto) o risco efetivo chega a **4% > `InpMaxRiskPerLegPct` (3%)** —
  e o alerta é *warning only*, não bloqueia (`RobotConfig.mqh:206`).
- Granularidade: o passo de lote "custa" $1×D de risco — em N0 o erro de
  arredondamento chega a **+1.7pp** sobre o alvo; em N3 cai para ≤0.4pp.
- 3 losses seguidos em N0 (D=$2): −$6 = 6% do dia (dentro do stop diário
  de 10%); com D=$4: −$12 = **12% > 10%** → o circuit breaker diário pode
  ser atingido em **uma única sequência de 3** (o cooldown de 60min só
  vem depois das 3).

## 4. Margem: o gargalo real de $100

Margem de 0.01 lote (1 oz × $3.700) = `$3.700 / alavancagem`:

| Alavancagem | Margem 0.01 | Buffer ×3 (`InpRiskMarginBuffer`) | $100 abre? | 2 abertos (MaxOpen=2), buffer ×3 |
|---|---|---|---|---|
| 1:100 | $37.00 | $111.00 | **NÃO** (>$100) | — |
| 1:200 | $18.50 | $55.50 | sim (apertado) | $111 — **NÃO** |
| 1:500 | $7.40 | $22.20 | sim | $44.40 — sim |
| 1:1000 | $3.70 | $11.10 | sim | $22.20 — sim |

- **Em 1:100 a regra de buffer ×3 impede qualquer trade em $100** —
  alavancagem mínima viável ≈ **1:200 (1 posição)**, recomendada
  **≥1:500** para as 2 posições de `InpMaxOpenTrades`.
- Isso é **configuração da conta, não do robô** — registrar na checklist
  operacional antes do primeiro live em N0.

## 5. Marcos N0–N3 (regras propostas — decisão do usuário)

Transição de nível = saldo **fechado ≥ marco** (não equity intrabar);
voltar abaixo do marco rebaixa o nível (regra de proteção).

| Nível | Faixa | Objetivo | Risco/lote | Max open | Regra extra |
|---|---|---|---|---|---|
| **N0** | $100–149 | provar estabilidade | alvo 1.5%, **teto efetivo 3%** (D máx admitido ≈ $3 em 0.01 lote) | **1** (reduz pior caso 2×) | sem trade se SL implica >3%; stop diário 10% intocado |
| **N1** | $150–199 | compound | 1.5% (min-lote já cobre a maioria dos SL) | 2 | alerta de perna 3% passa a valer como guia |
| **N2** | $200–299 | sizing fiel ao % | 1.5% (floor ≤1pp do alvo) | 2 | liberar 0.02 lote quando D≤$2 (já sai do floor) |
| **N3** | ≥$300 (3× base) | escala | 1.5% (erro ≤0.4pp) | 2 | reavaliar `InpRiskPerTradePct`/pernas — só com ok |

Constantes em todos os níveis (RobotConfig, sem mudança proposta):
diário 10%, semanal 20%, equity stop 20%, 3 consec + cooldown 60min,
margin buffer ×3, `InpMinRR` 1.8.

**Custo de progressão (ilustrativo, D=$2, 1.5% alvo):** N0→N1 = +$50 ≈
**25 trades vencedores líquidos** no ritmo de $1/trade efetivo — ou 16 se
o sizing caísse exatamente em 1.5% (só possível ≥$200 para D=$2). N0 é
deliberadamente lento: é a etapa de validação, não de lucro.

## 6. Riscos / lacunas desta análise

- Contrato 100 oz é **presunção padrão** — confirmar na conta
  (`SYMBOL_TRADE_CONTRACT_SIZE`); tick value cent/Exness já foi fonte de
  bug antes (`HANDOFF-PARIDADE-R1-20261219.md:335`), mas o caminho atual
  usa `OrderCalcProfit`.
- **O teto de 3% em N0 não existe no código hoje** (só alerta) — ou o
  usuário opera manualmente com essa régua, ou vira change MQL5 (pedido
  separado: tornar `InpMaxRiskPerLegPct` bloqueante em N0, ou checar
  `legRisk/balance` antes do send).
- `CalculateLotSize` não conhece "níveis" — N0–N3 são **regras de
  operação/monitoramento**, não enum no robô (nenhuma mudança de código é
  pré-requisito para começar em N0).
- Tabelas usam D fixo; SL real = `InpGannSlAtrMult(0.5)×ATR14` e as
  estratégias têm SLs diferentes — refazer a tabela com o ATR real da
  conta antes de fixar o "D máx" de N0.
- Backtests da linha VisionMap (PF≈1.45, `BACKTEST-COMPARE-*`) foram em
  banca grande — **não** transferíveis para N0 sem re-simular com lote
  mínimo e o floor do §3.

## 7. Próximos passos

1. Usuário: ok/ajustes nas regras N0–N3 (§5) e confirmação de
   alavancagem da conta (§4) + contrato (§1).
2. Com ok: pequena change MQL5 (pedido explícito) — ex.: bloqueio do
   `InpMaxRiskPerLegPct` em N0, ou flag `InpN0MaxLot` — sempre com
   compilação log nova (§9 do `i.md`).
3. Registrar a régua N0–N3 na checklist operacional
   (`Docs/status/OPERATIONAL_CHECKLIST.md`) — arquivo da stream A:
   `PEDIDO:` antes de editar.
4. Reusar este documento como baseline quando a banca mudar de nível.
