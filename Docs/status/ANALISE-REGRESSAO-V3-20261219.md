# ANALISE — regressão v3 do retrain (acc −2,14pp) — 2026-12-19 (Fase 5)

> Pergunta (PLANO-VISIONMAP-TUDO Fase 5): o candidato v3 regrediu de verdade
> ou o delta −2,14pp é ruído de fold / artefato de medição?
> Registro de processo (§4.1). **Nenhuma mudança de código** — decisão de
> gate/métrica fica para o usuário.

## Contexto

- C2 dry-run (`retrain --dataset datasets/fase5/zone_dataset_20261219.csv`):
  gate PASS, mas `promotion_check` bloqueou — acc 0.7363 → 0.7149
  (**−2,14pp**, tol 0,5pp FAIL) e F1_REJECT 0.6806 → 0.7182
  (**+3,77pp** OK) → v3 não promovida, v2 ativa
  (`artifacts/weekly_retrain_audit_c2dry.jsonl`).
- C2b `--class-weight balanced`: acc 0.7153 (−2,10pp), F1 +3,86pp —
  mesmo quadro (`artifacts/retrain_audit.jsonl`, 10:08).

## Método

1. Re-executar o walkforward do candidato no fase5 **sem permutation**
   capturando acc por fold (script `%TEMP%\opencode\fase5_folds.py`,
   saída `fase5_folds_result.json`).
2. Ler os folds do v2 em `artifacts/zone_model_v2.metrics.json`.
3. **Controle:** resultado do mesmo recipe no dataset antigo (audit
   `retrain_audit.jsonl` 17/12: acc 0.7354 = −0,10pp → teria promovido).
4. Comparar baseline (classe majoritária) e margin = acc − baseline nos
   dois lados.

## Resultados (7 folds cada)

| | v2 (dataset 20261217) | candidato v3 (dataset fase5) |
|---|---|---|
| acc mean | 0.7363 | 0.7149 (−2,14pp) |
| acc min–max | 0.7265–0.7433 (spread 1,7pp) | 0.6890–0.7372 (spread 4,8pp) |
| baseline mean | 0.5606 | 0.5036 (−5,7pp) |
| **margin mean** | 17,57pp | **21,13pp (+3,56pp)** |
| **margin min** | 15,10pp | **16,63pp (+1,53pp)** |
| F1_REJECT mean | 0.6806 | 0.7182 (+3,77pp) |
| linhas OOF | ~100,7k | 180,0k (320k task rows, 16 fontes) |

- Folds do candidato: 0.7372 / 0.6890 / 0.7021 / 0.7134 / 0.7323 /
  0.7257 / 0.7048 — os folds 1 e 5 ficam **dentro da faixa do v2**.
- Mesmos períodos de teste (walkforward mensal sobre 2025-12-29 →
  2026-12-14 nos dois casos); muda a **população de linhas** (zona por
  barra × fonte do mapa).
- Labels do fase5 (task rows): NONE 50,7% / REJECT 49,3% — bem mais
  balanceado que o antigo (baseline 56,1%).

## Conclusão

1. **Não é regressão do modelo.** Controle: mesmo recipe no mesmo
   dataset antigo → −0,10pp (ruído, dentro da tolerância). O delta
   grande só aparece quando o dataset muda.
2. **A comparação do `promotion_check` é cross-dataset e enviesada:**
   compara acc bruto do CV antigo (baseline 56,1%) com acc bruto do CV
   novo (baseline 50,4%). A queda de baseline (−5,7pp) é maior que a
   queda de acc (−2,14pp) → **medido em margin sobre baseline, o
   candidato é MELHOR** (+3,56pp na média, +1,53pp no pior fold), com
   F1_REJECT +3,77pp.
3. **Spread de folds maior (4,8 vs 1,7pp) é esperado:** o teste do
   fase5 mistura 16 mapas (auto + humanos) — população heterogênea.
4. **Nada a promover agora:** v2 segue corretamente ativa; o gate
   atual (acc bruto, tol 0,5pp) bloqueou a promoção — mas por uma
   métrica que não é comparável entre datasets com balanço de classe
   diferente.
5. **Achado de processo (decidir com usuário, §4.1):** se a intenção é
   "não regredir", o gate deveria comparar **margin (acc − baseline)**
   ou reavaliar o ativo no dataset novo (apples-to-apples). Alternativas:
   (a) trocar acc bruto por margin no `promotion_check` (retrain.py);
   (b) avaliar v2 também no dataset novo antes de comparar;
   (c) manter como está + registro (este doc). Não mexer sem decisão.

## Notas

- `weekly_retrain_audit_c2bal.jsonl` contém números **idênticos** ao
  c2dry: o `run_weekly_retrain` não tem flag `--class-weight` — aquela
  rodada correu sem balanceamento. Os números **balanced** reais estão
  em `retrain_audit.jsonl` (19/12 10:08: 0.7153 / −2,10pp).
- Evidências: `artifacts/zone_model_v2.metrics.json` (folds v2),
  `%TEMP%\opencode\fase5_folds_result.json` (folds candidato),
  `artifacts/retrain_audit.jsonl` + `weekly_retrain_audit_c2dry.jsonl`.

## Status (2026-12-20) — decisão tomada e implementada (D39)

- **Decisão do usuário: opção (b)** («então faça») — reavaliar o ativo
  v2 no dataset novo e comparar candidato-vs-incumbente **nos mesmos
  folds** (apples-to-apples), em vez de trocar a acc bruta por margin
  (opção (a) descartada) ou manter como está (opção (c)).
- **Implementado** (mesmo dia): `model.evaluate_booster_on_folds`
  (eval-only, sem retreino), `retrain.evaluate_active_on_dataset`,
  `promotion_check(..., current_new=)` com `comparison: "same_dataset" |
  "legacy"` no check e no audit record; callers `retrain.main` +
  `run_weekly_retrain.main` (fallback legacy retro-compatível).
  Detalhe: `DECISIONS.md` **D39**.
- **Validação:** testes positivo/negativo/fallback + eval-only
  (`test_retrain.py`, `test_model.py`); suítes VisionMap **326 passed**
  + PythonAI **212 passed** (1 skipped).
- **Efeito esperado no caso da §Conclusão 5:** com o ativo reavaliado no
  fase5, a comparação deixa de ser 0,7363 (baseline 56,1%) × 0,7149
  (baseline 50,4%) e passa a ser acc/F1 do ativo **no fase5** × do
  candidato no fase5 — a decisão de promoção volta a ser sensível à
  qualidade real do candidato, não ao balanço de classe do dataset.
