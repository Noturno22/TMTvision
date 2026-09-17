# Design — Fatia Vertical Real do Copy-Trading (TMT + Quan5)

**Data:** 2026-09-17
**Branch:** `feature/copy-trading-slice`
**Status:** Aprovado em brainstorm (sub-projeto 1)

---

## 1. Contexto

Dois projetos são unificados:

- **TMT (The Magic Trader)** — app mobile Expo/React Native + Supabase (GitHub `Noturno22/TMT`): usuários, planos, auth (Google/WhatsApp OTP), comunidade, sinais manuais, painel admin. Backend PostgreSQL via Supabase.
- **Quan5** — motor MQL5 institucional (estrutura de arquitetura pronta em `MT5_Robot_Architecture.md`, implementação atual é esqueleto) + `PythonAI` + `Dashboard` (ambos esqueleto).

Modelo de negócio: **copy-trading** — o master bot (do operador) gera sinais reais; cada usuário roda um EA leve no próprio MetaTrader que copia e executa os trades na conta dele. Monetização: **assinatura fixa mensal** (planos já existentes no TMT).

Decisões já aprovadas:
- Métricas **honestas + backtest** (nada de promessa de retorno).
- **Sem dados mock** em nenhuma camada deste sub-projeto: todo número exibido vem de execução real.
- Usuário interage no **app mobile TMT** + **painel web do operador**; runtime no **Supabase**.

---

## 2. Objetivo e Critério de Sucesso

Construir a menor fatia vertical **real** do sistema:

1. Um usuário conecta a conta MT5 (demo ou live) no app TMT.
2. O master engine real (Estratégia Quan5) gera um trade.
3. O sinal real chega ao EA cliente rodando no MT5 do usuário.
4. O EA executa via `CTrade` na conta do usuário.
5. A execução e o resultado reais retornam ao sistema.

**Critério de sucesso do sub-projeto:** 1 trade real de ida e volta (abertura → SL/TP hit) visível no app e no painel web com números reais. Nenhum dado fabricado.

**Controle de validação:** o motor master é validado em **conta demo primeiro** (código e sinais reais, risco de fundo simulado) e promovido a live somente via walk-forward + backtest, conforme roadmap do `MT5_Robot_Architecture.md` §7/§10. Demo não é mock — é execução real sem capital.

---

## 3. Arquitetura

```
master EA (MQL5 — terminal do operador)
   │  estratégia real: MarketData → Trend → Volatility → Entry → Risk
   │  WebRequest POST → Supabase edge fn  (push do trade)
   ▼
Supabase
   ├── copy_trades        (novos trades a serem copiados)
   ├── mt5_accounts       (contas MT5 conectadas por usuário)
   ├── copy_sessions      (sessões de cópia por usuário/conta)
   ├── executions         (fills e exits reais reportados pelo EA)
   └── edge functions: master-push · client-fetch-pending · client-report · account-verify
   ▲
EA cliente (MQL5 — terminal do USUÁRIO)
   │  poll a cada N segundos (auth por device key)
   │  valida risco da sessão (multiplicador, lotes máx, kill switch)
   │  CTrade executa → reporta fill / exit / balanço
   ▼
Execuções reais ──► app TMT (Expo) + painel web (operador) — métricas via Supabase
```

**Fluxo de dados principal:**
`Master EA → Supabase (copy_trades) → EA cliente (poll) → execução real → Supabase (executions) → app + painel`.

---

## 4. Componentes

### 4.1 Fundação Supabase (pré-requisito obrigatório)

1. `supabase db pull` do projeto remoto (`the-magic-trader-mobile`) para trazer a **schema base** que não está commitada no repo TMT.
2. Commitar no repo TMT as migrations base e as **edge functions órfãs** que vivem só no servidor: `admin-manage`, `close-signals` / `generate-signal`, `stripe-checkout` (existem remotamente; o nome/contrato exato a confirmar no pull).
3. A partir daí, todo trabalho de schema é via migrations versionadas no repo e aplicadas com `supabase db push`.

### 4.2 Schema novo (Supabase migrations)

- **`mt5_accounts`**: `id, user_id (FK profiles), broker, mt5_login, account_name, server, is_demo, status (pending|verified|revoked), device_key (hash), verified_at, created_at`. A `device_key` é gerada no connect e usada como auth do EA. `device_key` armazenado **apenas com hash** (bcrypt/pgcrypto) — RLS mínimo.
- **`copy_sessions`**: `id, user_id, mt5_account_id, plan_tier, status (active|paused|stopped), risk_multiplier (default 1.0), max_lots, kill_switch (bool), started_at, updated_at`.
- **`copy_trades`**: `id, session_id (nullable — fila global), master_trade_id, symbol, direction, entry_price, stop_loss, take_profit, lots_master, status (pending|executed|skipped|failed), expires_at, created_at`.
- **`executions`**: `id, copy_trade_id, mt5_account_id, ticket, entry_filled_at, exit_filled_at, entry_price, exit_price, lots, pnl, outcome (tp|sl|manual), closed_at`.
- RLS: toda tabela acessível por dono (`user_id`) + `service_role`; leitura de `copy_trades` pendentes só via edge function autenticada por device key.

### 4.3 Edge functions (Deno/Supabase)

| Function | Input | Output |
|---|---|---|
| `master-push` | `{ master_trade_id, symbol, direction, entry, sl, tp, lots }` | cria `copy_trades` (fila) |
| `client-fetch-pending` | `{ device_key/account }` | `copy_trades` pendentes + `copy_session` vigente |
| `client-report` | `{ device_key, ticket, fill/exit, pnl, balance, equity }` | grava `executions`, atualiza status |
| `account-verify` | `{ user_id, mt5_login, server, is_demo }` | cria `mt5_accounts` + `copy_sessions` + emite device key (retorna chave única ao usuário) |

Contratos de payload formalizados nas specs das edge functions (testáveis em Deno).

### 4.4 Master engine (MQL5, Quan5) — implementação real

- Implementar o núcleo real na ordem: `MarketDataEngine` → `TrendEngine` → `VolatilityEngine` → `EntryStrategyEngine` → `RiskEngine`.
- **Alcance inicial do sub-projeto:** subconjunto real da estratégia em **XAUUSD, timeframe H1** (com código real — a fatia não inventa sinais).
- Cada engine validada com backtest no Strategy Tester (tick data) antes de integrar.
- **Modo master:** além de gerenciar a posição no terminal do operador, publica o trade em Supabase via `WebRequest` (edge fn `master-push`).
- Zero dados fabricados: se nenhuma condição de entrada for satisfeita, nenhum sinal é publicado.

### 4.5 EA cliente (MQL5, usuário)

- Leve e resistente a falhas: poll `client-fetch-pending` a cada N segundos (N configurável, default 5s).
- Validação local de risco por sessão: `risk_multiplier`, `max_lots`, `kill_switch`, limite de trades abertos.
- Executa via `CTrade` (slippage + retry).
- Reporta `client-report`: fill, exit (SL/TP/manual), P&L, balanço/equity.
- Estado de desconexão visível ao operador/web ("EA online/offline").
- **Espera-se que o MT5 do usuário esteja aberto** — documentado na UX + aviso no app.

### 4.6 App TMT (Expo/React Native)

Novas telas (reaproveitando auth, planos, tema, i18n e aviso de risco existentes):
- **Conectar conta MT5** — broker, login, server, demo/live → gera device key (mostrada ao usuário para o EA).
- **Sessão de cópia** — status (ativa/pausada), kill switch, risk_multiplier, `max_lots`, EA online/offline.
- **Desempenho** — métricas reais (win rate, P&L, drawdown, Sharpe) vindas de `executions`, com realtime.
- Feature gateada pelo **plano premium** para conectar MT5.

### 4.7 Painel web (operador)

- Aplicação Next.js ou rota web dedicada (decisão na etapa de plano) consumindo o mesmo Supabase.
- Visões: estado do master, usuários conectados, feed de `executions`, métricas honestas (win rate, P&L, drawdown, Sharpe) sobre dados reais.
- Auth de operador (separada da dos usuários).

---

## 5. Sequência de implementação

1. Fundação Supabase (pull, commit órfão, migrations base de contas MT5, edge functions).
2. Master engine real (Subconjunto XAUUSD H1, validação por backtest por engine).
3. EA cliente (poll + risco + execução + report).
4. App TMT (conectar MT5 → sessão → desempenho; gate premium).
5. Painel web do operador.
6. E2E em conta demo (master demo → cliente demo → métricas); walk-forward/backtest para promoção a live.

---

## 6. Testes

- **MQL5:** backtest do master no Strategy Tester (tick data); testes unitários da matemática de risco/lote do `RiskEngine`.
- **Supabase:** testes Deno das edge functions (contrato de payload do EA; RLS).
- **Mobile:** framework de teste introduzido no TMT (vitest/jest) para os componentes das telas novas.
- **E2E:** 1 trade real ida e volta em conta demo; toda métrica validada contra `executions`.

---

## 7. Riscos e Mitigações

| Risco | Mitigação |
|---|---|
| Motor master grande, risco de ficar pelo meio | Fatia com escopo real fixo (XAUUSD H1); promove em etapas |
| Latência de poll no EA (2–5s) | Aceitável para day/swing; push notification quando copy trade chegar |
| MT5 do usuário fechado | Status "EA online/offline" + aviso de expectativa na UX |
| Copy com dinheiro real = risco regulatório | Avisos de risco existentes no TMT, métricas honestas, kill switch, demo→live controlado |
| Schema Supabase órfão / edge functions remotas | Passo 1 obrigatório: pull + commit antes de migrar |
| Stripe/WhatsApp auth incompletos no TMT | Não são alvo desta fatia (fora do escopo) |

---

## 8. Fora de escopo (não-goals desta fatia)

- ML / IA no motor (v2.0 do roadmap Quan5).
- Completar billing Stripe ou fluxo de depósito (fica no TMT como está).
- Multi-par / multi-timeframe do master (v1.1+).
- Melhorias na comunidade/Slack (já funciona no TMT).
- Backtesting completo walk-forward automatizado (entra como validação da promoção a live, não nesta fatia).

---

## 9. Contratos de dados de referência

- Estrutura Já existente: `signals` (TMT) — `symbol, signal_type, entry_price, stop_loss, target_price, status (active|pending|tp|sl), expires_at` etc.
- Referências de arquitetura master: `MT5_Robot_Architecture.md` (§3, §6, §8, §10) e `Docs/RiskRules.md`.