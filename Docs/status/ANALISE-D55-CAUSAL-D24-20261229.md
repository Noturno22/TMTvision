# Análise pré-código §4.1 — Teste D55 causal sob protocolo D24 ("limpo") · 2026-12-29

> Stream A (CEO/opencode). Decisão do usuário (2026-12-29): **testar D55 causal D24 limpo**.
> **Só análise antes do código** (§4.1 AGENTS.md): problema, alternativas, riscos,
> critério de aceite congelado ANTES de rodar. Nenhum default alterado, nenhum
> veredito novo em `DECISIONS.md` (D55 segue como regra documentada pendente de
> validação formal; último veredito de gate = D54).

## 1. Problema (por que o teste anterior não é D24 limpo)

`VisionMap/DECISIONS.md` D55 registrou a regra de direção LTA/LTB + filtro
RSI/POC com 3 medições: 169 toques de 2 mapas M15 (78,9% / 62,6% direcional,
+77,69R em 99 trades) e cautela explícita: confirmar em amostra maior
walk-forward antes de virar feature/gate.

O teste maior subsequente (`d55_direction_test.py`,
`VisionMap/output/d55_direction_test_20261229.md`, 24 zonemaps, 1338 toques)
**não serve como prova D24** por 4 motivos:
1. **Avalia toques, não entradas R1**: usa `iter_touches` + saída simétrica
   `p50` própria, não o harness de produção `backtest_compare.simulate`
   (`gates ma_cross,ltf`, `hmin/p50`, `max_open=1`, spread 0,20, piso 6,0).
2. **População inflada por sobreposição**: mapas manuais `bigmap`, `big_view`,
   `ref`, `new_estudo` cobrem o mesmo histórico; somar toques conta o mesmo
   episódio várias vezes como se fosse amostra independente (n=1338 não é OOS).
3. **Regra altera direção em vez de filtrar**: D24 define gate como **AND sobre a
   R1** (baseline intacta; o gate só restringe — nunca troca de lado). O teste
   anterior comparava `combined` vs `naive` trocando de lado.
4. **Sem drawdown nem critério D24 congelado**: não mede `maxDD`, nem aplica
   `netR ≥ baseline E PF ≥ baseline E n ≥ 50 E maxDD ≤ 1,2× baseline`
   (D24) no mesmo harness/custos. Além disso H1 (2025-07..2026-04) foi
   negativo nos dois lados e só `auto_20260515` (46 toques) era painel auto
   limpo — insuficiente para conclusão.

## 2. Definição operacional da regra D55 como gate causal (AND)

Para cada sinal `sig` da R1 ativa (`gen_mode_heuristic` com
`gates=("ma_cross","ltf")`, `exit_mode="hmin"`, `exit_variant="p50"`) na barra
`i`, com zona `z` e nível `level = z.price_at(i)` (congelado na barra `i`):

- `lado` = `"acima"` se `sig.direction > 0` (aproximação/fecho acima da linha,
  `_reaction` de compra), `"abaixo"` se `sig.direction < 0` (espelho de venda).
  Equivale ao `side` de `touch_audit.iter_touches` (`acima` = `side > 0`).
- `price_rising` = `bool(z.angle_deg < 0)` quando `angle_deg` disponível
  (`touch_audit.py:331`); fallback causal = `z.price_at(i) > z.price_at(i-1)`
  para diagonais sem `angle_deg` (`False` para horizontais).
- `quadrant`: `buy` se `price_rising and lado=="acima"`; `sell` se
  `(not price_rising) and lado=="abaixo"`; senão `None`.
- `breakout`: `buy` se `close[i] > level`, `sell` se `close[i] < level`.
- `rsi_ok(d)` = `rsi14[i] >= 50` (buy) / `<= 50` (sell), Wilder com closes `≤ i`
  (`diag_confluence.rsi14`).
- `poc_ok(d)` = POC dos últimos 200 barras `≤ i` abaixo do close (buy) / acima
  (sell), mesma função `_poc` de `d55_direction_test.py` (volume tick do CSV).
- `breakout_filtered` = `breakout` **só fora do quadrante** e se
  `rsi_ok(breakout) and poc_ok(breakout)`.
- `combined` = `quadrant or breakout_filtered`.

**Gate AND (conversão D24):** `d55_gate(sig) = (combined == "buy" se
sig.direction>0 else "sell")`. O gate **nunca troca o lado**, nunca altera
SL/TP/entrada do sinal R1: `sinais_gated ⊆ sinais_baseline` por construção.
Variantes pré-registradas (sem tuning): `G_quadrant`, `G_breakout_filtered`,
`G_combined` (D55), mais `G_naive` (`lado` de chegada concorda) como sanidade.

## 3. Dataset "limpo" e desenho OOS

- **M15 canônico** `dataset/XAUUSD_M15.csv`, M5 `dataset/XAUUSD_M5.csv` (gate
  `ltf`), H1 `dataset/XAUUSD_H1.csv` — idênticos à re-medida da Fase 5
  (`Docs/status/RELATORIO-FASE5-PROTOCOLO-D24-20261229.md`), para reproduzir
  exatamente o baseline de 137 trades / PF 1,50 / +41,06R / DD 13,04R em `ref`.
- **Painel de 5 mapas** do mesmo harness da Fase 4 / Fase 1.4:
  `zonemap_ref`, `zonemap_bigmap`, `zonemap_big_view`,
  `zonemap_minmap_m15big`, `auto/zonemap_auto_20260515`. Cada mapa é
  **simulado separadamente** (não somado como amostra independente). A
  agregação "pooled" é feita com **dedup por `(entry_bar, direction)`** para
  não inflar `n` com mapas manuais sobrepostos; o `ref` sozinho é o confronto
  direto com a receita ativa.
- **OOS temporal**: (a) 2 metades cronológicas (`H1 <= mediana`, `H2 > mediana`)
  e (b) 10 folds mensais `2026-03..2026-12` (mesma grade da Fase 4),
  sempre com simulação contínua por mapa e filtragem dos trades por
  `entry_time` do fold (posição aberta permanece no fold de entrada).
- **Causalidade**: nenhum `label`, `zone_decisions`, MFE/MAE pós-entrada nem
  barra `> i` entra no gate. Teste automatizado de **no-lookahead**: perturbar
  barras futuras (`> i`) não altera a decisão do gate na barra `i`.

## 4. Alternativas consideradas

| Alternativa | Veredito |
|---|---|
| Reusar `d55_direction_test.py` (toques, 24 mapas) | **Rejeitada** — população ≠ R1, n inflado, sem DD, muda lado (§1) |
| Reescrever `gen_mode_heuristic` / `heur_gates.py` para embutir D55 | **Rejeitada** — mudaria produção antes de veredito; viola §4.1/§4.4 |
| Gate AND pós-sinal no mesmo harness `simulate` (ESCOLHIDA) | Mínima, aditiva, backwards-compatible, comparação exata `gated ⊆ baseline`, zero custo de re-treino |
| Otimizar limiares RSI/POC/quadrante no dado | **Rejeitada** — D55 já congela 50/200; tuning aqui seria overfit e invalidaria OOS |

## 5. Riscos e mitigação

- **Redução de `n` por filtragem** → D24 exige `n ≥ 50`; relatório também
  mostra o critério mais estrito da Fase 5 (sem queda de `n`) e o custo em
  trades descartados. Se `n < 50`, veredito = **INCONCLUSIVO** (não DROP).
- **Sobreposição de mapas manuais** → cada mapa simulado isolado + pooled
  dedup; nunca somar contagens de toques de mapas sobrepostos.
- **Lookahead no POC/RSI ou no `price_rising`** → janelas terminam em `i`,
  `angle_deg` é campo estático do zonemap desenhado (conhecido antes do run);
  teste de perturbação de barras futuras.
- **Viés de seleção / p-hacking** → 4 braços pré-registrados, sem grid, sem
  escolha posterior de limiar; veredito congelado no §6.

## 6. Critério de aceite congelado ANTES do run (D24)

Para cada braço candidato `G` vs `B0` (receita ativa), **no mesmo mapa, mesmo
harness, spread 0,20, min_risk 6,0, max_open 1**, em cada recorte
(OOS full, H1, H2, pooled dedup):
1. `netR_G ≥ netR_B0`
2. `PF_G ≥ PF_B0`
3. `n_G ≥ 50` (D24; senão **INCONCLUSIVO**)
4. `maxDD_G ≤ 1,2 × maxDD_B0`

- **KEEP só se** os 4 critérios passarem em **ambas as metades** (H1 e H2) **e**
  no pooled dedup, com `netR >` estrito e sem degradação do `n` abaixo de 50.
  Nesse caso (e somente nesse caso) registrar **D56** em `DECISIONS.md` como
  gate KEEP utilizável sob pedido — **não** promover a `DEFAULT_HEUR_GATES`
  sem pedido explícito do usuário (§3.7/§4.5 AGENTS.md).
- **DROP** se conclusivemente falhar em ambas as metades com `n ≥ 50` →
  registrar veredito D24 honesto em `DECISIONS.md` (próximo número livre,
  reler o fim antes).
- **INCONCLUSIVO** se `n < 50` em algum recorte decisivo → nada em
  `DECISIONS.md`, manter D55 como estudo e documentar no relatório/handoff.

## 7. Entregas previstas

- `VisionMap/python/d55_causal_gate.py` (aditivo; gate causal + runner CLI).
- `VisionMap/python/tests/test_d55_causal_gate.py` (positivo, negativo,
  subconjunto, no-lookahead, dedup).
- `Docs/status/RELATORIO-D55-CAUSAL-D24-20261229.md` + artefatos
  `VisionMap/output/d55_causal_d24_{trades,summary}.csv|json`.
- Atualização de `Colaboradores/CEO/README.md` e `dica.txt` (`TREINO:` antes
  do run, `TREINO FIM` depois). Nada commitado sem PEDIDO; API `:8000` viva.
