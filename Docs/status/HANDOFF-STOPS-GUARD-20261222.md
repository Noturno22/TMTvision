# HANDOFF — Stops Guard / `NormalizeStops` (PEDIDO D50) — 2026-12-22

Stream B (MQL5). Atendimento ao `PEDIDO:` do CEO em `dica.txt` (2026-12-21/22),
decorrente de `PLANO-EXUGAR-LOSSES-MAPA21DEZ-20261222.md` §4 camada 2 e
`RESULTADO-EXUGAR-LOSSES-MINRISK7-20261222.md`.

## Por que existe
Run A (GUI, XAUUSDc M15 01–18/12, mode=7, dep 1000, lev 1:1000) teve
**71 `[Invalid stops]`** e 61–64% dos SLs em `<=2 barras`, com
`|entry-sl| < 6 USD` concentrando o prejuízo (WR 18%, PF 0.62). O
`NormalizeStops` só afastava SL/TP do `stops_level`/`freeze_level` do broker e
retornava sem ajustar quando ambos eram 0 — nenhum piso de risco causal.

## O que muda (default OFF — vivo/EA inalterados)
- `MQL5/Config/RobotConfig.mqh`: novo input `InpMinRiskPriceFloor = 0.0`
  (`=== Stops Guard ===`, unidades de preço; referência XAUUSD = 7.0) e
  validação `>= 0`.
- `MQL5/Quan5.mq5`: `g_trade.SetMinRiskPriceFloor(InpMinRiskPriceFloor)` no
  OnInit; chamada em `OnTick` (antes do `RiskEngine::Approve`) agora trata
  retorno `false` → log `EVENT_RISK_BLOCK` + `continue`.
- `MQL5/Engines/TradeEngine.mqh`:
  - `bool NormalizeStops(TradeSignal &signal) const`: `buffer =
    max(stops, freeze) * point + point` (mesmo com broker reportando 0); com
    piso ativo rejeita e loga `reason` explícito quando SL/TP é inválido ou
    inverte direção vs `entryRef` (`ask` p/ BUY, `bid` p/ SELL), ou quando
    `min(|signal.entryPrice - sl|, |entryRef - sl|) < floor` (paridade com o
    filtro causal D50 do harness Python). Retorno `true` com piso 0 preserva
    o comportamento anterior.
  - `ExecuteLeg` checa o retorno antes do `Buy`/`Sell`.
  - `StopsDiag(...)` e log detalhado em toda falha de `OrderSend`, com tag
    `[Invalid stops]` para `TRADE_RETCODE_INVALID_STOPS` (10016):
    `symbol, bid, ask, sl_req, tp_req, sl_norm, tp_norm, stops_level,
    freeze_level, point, digits, spread`.

## Caminho dos 71 do Run A (confirmado)
`STRATEGY_VISIONMAP = 7` → `g_rtFlags.runVisionMap = true` (`Quan5.mq5:351`)
→ `cands[7]` (`Quan5.mq5:1266`) → `NormalizeStops(signal)` antes do
`Approve` (`Quan5.mq5:1296`) → `ExecuteLeg` → `NormalizeStops(adjusted)`
antes de `m_trade.Buy/Sell` (`TradeEngine.mqh:315`) → log com `StopsDiag`
no retcode 10016.

## Validação feita
- `.\build-ea.ps1`: **0 errors, 0 warnings** (log novo, hash
  `0A19C85322887D04`), `.ex5` publicado nos 2 destinos.

## Validação headless executada (22/12, após fechar GUI PID 20776)
API `/ai/score` reerguida (PID 7704, `/ai/guard` 200) antes dos runs; INIs
`%TEMP%\opencode\runA_floor{0,7}.ini` = espelho exato dos 160 inputs do Run A
(diferença única: `InpMinRiskPriceFloor` e `Report`), `terminal64 /config`,
XAUUSDc M15 01–18/12, Model=1, dep 1000, lev 1:1000, mode=7, AI=true,
ScoreMin=0.0. Logs em
`...\MetaQuotes\Tester\...\Agent-127.0.0.1-3000\logs\20261222.log`.
PNGs: `VisionMap/output/test_runs/runA_floor{0,7}_20261222.png`.

| | floor=0 (baseline) | floor=7 |
|---|---|---|
| Trades | 152 | 65 |
| WR | 44.7% (44.08% relatório) | 66.2% (64.62% relatório) |
| PF | 1.39 | **1.55** |
| Net USD (1000→) | **+156.53** (1156.53) | +100.70 (1100.70) |
| Payoff | 1.03 | 1.55 |
| maxDD saldo | 62.42 (5.80%) | 44.25 (4.16%) |
| `[Invalid stops]` | **0** | **0** |
| `stops REJECT` | 0 | 137 (120 piso, 17 TP inverte direção) |
| Duração | 10m17s | ~11m30s |

Campos reais do broker (via `stops REJECT` logado): `point=0.001`,
`digits=3`, `spread=0.200`, `stops_level=0`, `freeze_level=0` → piso 7.0 USD
= 7000 points em XAUUSDc (conta cent). Buffer `max(stops,freeze)*point+point`
já elimina os 71 `[Invalid stops]` mesmo com floor=0.

**Veredito honesto (critério do PEDIDO):** `invalid_stops == 0` PASS nos dois;
PF/WR/maxDD/payoff melhoram com floor=7, **mas net USD cai 36%**
(+156.53 → +100.70, de 152 → 65 trades) → `netR não piora` **NÃO PASSA**.
Portanto **NÃO promover floor=7 a default**; manter `InpMinRiskPriceFloor=0.0`
como default (o fix do buffer/`NormalizeStops` já resolve os invalid stops).
Ressalva: única janela/símbolo (sem OOS); pitfall de ambiente — API down
derruba o AI bridge e gera run inválido (1 trade, descartado), e `terminal64`
órfão sem `/config` engole o launch seguinte (matar TODOS `terminal64` antes).

## MARCO (decisão do usuário 2026-12-22) — baseline ouro: 0 stops + +156.53
**Congelado como referência a bater:** `InpMinRiskPriceFloor=0.0` (default) +
fix do `NormalizeStops` (buffer) entrega **`[Invalid stops]=0`** e
**+156.53 USD** (152 trades, WR 44.7%, PF 1.39, maxDD 62.42/5.80%, 10m17s)
no mesmo teste (XAUUSDc M15 01–18/12, dep 1000 lev 1:1000, mode=7, AI=true,
ScoreMin=0.0, 160 inputs espelho). O piso 7 **não** é necessário para zerar
os stops e derruba o net 36% — fica como experimento, não default.
Build de referência: `.\build-ea.ps1` → 0 errors, 0 warnings (hash
`DC5A94E8FF7BFCA5`, 22/12 16:04). PNG: `runA_floor0_20261222.png`.

## Preparação para afinar rumo a +200 no MESMO teste (sem código novo primeiro)
Alvo: **> +156.53 → até +200** mantendo `invalid_stops == 0` e sem piorar
PF/DD. Ordem de investigação (§4.1: análise antes de código; uma variável por
run, ~10–11 min cada, INI espelho de `runA_floor0.ini`):

1. **Grade fina do piso** `InpMinRiskPriceFloor ∈ {1, 2, 3, 4, 5, 6}` USD —
   floor 7 rejeitou 137 sinais (120 piso) e cortou 87 trades; um piso baixo
   pode remover só o ruído `|entry-sl| < 2` sem matar volume. Causal, default
   `0.0` intacto até vencer OOS.
2. **`InpAIScoreMin`** (`0.0 → 0.2 / 0.38 / 0.8`): D50/PLANO §3 mostram que
   score alto ajuda no C_modelo; o Run A forçou 0.0 de propósito (gate off).
3. **Saída/gestão** (`InpTrailingATR`, `InpBreakevenTriggerATR`,
   `InpPartialCloseRatio`, `InpVisionMapMinRR`, `InpVisionMapMaxOpenTrades`) —
   apenas se 1+2 não bastarem, com cuidado contra overfit.
4. **Sizing** (`InpMaxRiskPerLegPct`, `InpRiskPerLegHardBlock`) — escala lucro
   e DD juntos; não usar para "forçar" +200.

Protocolo obrigatório por run: `/ai/guard` 200 (API up, senão AI bridge cai e
o run é inválido), **matar TODOS `terminal64`** antes do `/config`, `.htm` +
log do agent + PNG via `test_run_png.py`, conferir `invalid_stops=0` e
`stops REJECT reason=...`. Ressalva honesta: janela única de 18 dias, 1
símbolo, sem OOS — otimizar para +200 nessa janela é in-sample; qualquer
vencedor só vira default após validação em outra janela/símbolo (§4.4).

## Pendente (antes de promover a default / vivo)
- Revalidar floor=7 em outra janela/símbolo (OOS) e decidir com o CEO se o
  trade-off (menos trades, melhor qualidade) justifica promoção; default segue
  `0.0` até lá.
- Executar a grade de afinação acima (a ordem do usuário) para bater +156.53
  rumo a +200 mantendo `invalid_stops == 0`.
