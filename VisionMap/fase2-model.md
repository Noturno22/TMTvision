# FASE 2 — Modelo + validação walk-forward

> **Objetivo:** LightGBM que prevê `P(REJECT|BREAK|NONE)` por zona×barra,
> validado walk-forward, com scoreboard e rotina de re-treino.
> **Decisões:** D5 (Python fonte de verdade), D8 (pip install lightgbm).
> **Código:** `VisionMap/python/model.py` (evolui o stub `PythonAI/ml/setup_classifier.py`)

---

## 1. Inputs / Outputs

| | |
|---|---|
| **Input** | Dataset da Fase 1 (`zone_dataset_*.csv`) |
| **Output** | Modelo serializado (`zone_model.txt` LightGBM) + `metrics.json` + relatório walk-forward |
| **Servir** | Fase 3 consome via `POST /ai/score` (não importa modelo direto no EA) |

## 2. Setup do modelo

**Tarefa:** classificação 3 classes (`REJECT`, `BREAK`, `NONE`).

**Algoritmo:** LightGBM (`lgb.LGBMClassifier`):
- `objective=multiclass`, `num_class=3`
- `n_estimators=500`, `learning_rate=0.05`, `early_stopping_rounds=50`
- `class_weight=balanced` (labels podem ser desbalanceados)
- `random_state=42` (reprodutibilidade)

**Alternativa fallback:** `sklearn.ensemble.GradientBoostingClassifier` se lightgbm
não instalar no Windows (ver `INSTALLS.md`).

**Por que não rede neural:** dataset tabular (~500k linhas × ~30 features),
gradient boosting é SOTA para esse formato, treina em segundos, interpretable
(feature importance), fácil de re-treinar.

## 3. Validação walk-forward (OBRIGATÓRIO — nunca aleatório)

Split temporal puro (o futuro nunca treina o passado):

```
Dados: meses m1..m12 (exemplo)

Fold 1: treino m1..m6   → teste m7
Fold 2: treino m1..m7   → teste m8
Fold 3: treino m1..m8   → teste m9
Fold 4: treino m1..m9   → teste m10
Fold 5: treino m1..m10  → teste m11
Fold 6: treino m1..m11  → teste m12
```

**Expanding window** (não sliding): cada fold usa todo o passado disponível.

**Nunca:** `train_test_split(shuffle=True)` — isso é look-ahead temporal.

## 4. Métricas por fold (e agregadas)

| Métrica | Para quê |
|---|---|
| **Accuracy** | comparar com baseline (classe majoritária) |
| **Baseline** | accuracy de "sempre prever a classe mais frequente do treino" |
| **F1 por classe** | REJECT e BREAK são as classes que geram trades — importam mais que NONE |
| **Confusion matrix** | ver se REJECT é confundido com NONE (perda de sinal) |
| **Feature importance** | estabilidade entre folds; detectar feature artefactual |
| **Log loss** | qualidade das probabilidades (importante: score vai ao EA) |

**Critério de aceite (PLAN-MASTER):**
- Accuracy > baseline em TODOS os folds, margem ≥ 10pp
- F1(REJECT) e F1(BREAK) reportados e estáveis (±5pp entre folds)
- Nenhuma feature com importance > 40% isolada (senão é vazamento/lixo)

## 5. Análise de features (pós-treino)

1. **Permutation importance** no fold final (mais confiável que gain do LightGBM)
2. **Correlação entre features** — remover pares > 0.95
3. **Sanity check:** `dist_atr` (feature óbvia) deve aparecer no topo;
   se não aparece, há bug nas features
4. Features com importance ~0 em todos os folds → remover e re-treinar

## 6. Salvamento e versionamento

```
VisionMap/python/artifacts/
├── zone_model_v1.txt          # LightGBM booster
├── zone_model_v1.meta.json    # features usadas, período treino, métricas, versão ZoneMap
├── zone_model_v1.metrics.json # detalhe por fold
└── latest.json                # aponta para versão ativa
```

`meta.json` deve conter a **lista exata de features na ordem** — a Fase 3
constrói features nessa mesma ordem (contrato em `data-contracts.md`).

## 7. Re-treino (o ciclo "aprender com o passado")

```powershell
# script: VisionMap/python/retrain.py
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.retrain
```

**Quando:** semanal (default), ou quando scoreboard indicar drift.

**Fluxo:**
1. Rodar Fase 0 (se ZoneMap novo) + Fase 1 (atualizar dataset com semanas novas)
2. Retreinar walk-fold completo
3. Comparar com modelo ativo (`latest.json`) — só promover se:
   - accuracy média ≥ atual − 0.5pp (não regredir)
   - F1(REJECT) ≥ atual − 2pp
4. Salvar `v{n+1}`, atualizar `latest.json`
5. Log da promoção (auditável)

**Rollback:** `latest.json` aponta para versão anterior.

## 8. Scoreboard por zona (governança)

Padrão existente: `PythonAI/validation/scoreboard.py` + `0001_gann_scoreboard.sql`.

**Extensão VisionMap:** tabela/CSV `zone_scores`:

| coluna | |
|---|---|
| `zone_id`, `zone_price` | qual zona |
| `timestamp` | decisão |
| `model_version` | qual modelo |
| `features_hash` | auditoria |
| `pred_reject`, `pred_break`, `pred_none` | probabilidades |
| `action` | score enviado ao EA |
| `outcome` (N barras depois) | preenchido pelo walker → feedback |
| `correct` | predição vs outcome |

**Uso:** (a) métrica de calibração ao vivo, (b) detectar zonas onde o modelo
erra sistematicamente → candidatas a re-treino com sample weighting.

## 9. Arquivos a criar

```
VisionMap/python/
├── model.py              # treino walk-forward, métricas, save/load
├── retrain.py            # CLI de re-treino + promoção
├── score_one.py          # prever 1 amostra (usado pelo /ai/score da Fase 3)
├── artifacts/            # modelos (gitignorear .txt grandes? decidir)
└── tests/
    ├── test_walkforward_splits.py   # split nunca mistura futuro
    ├── test_model_train_tiny.py     # treino em dataset sintético pequeno
    └── test_no_shuffle.py           # garante que shuffle=False
```

## 10. Testes pytest

| Teste | Garante |
|---|---|
| `test_walkforward_splits` | todos os índices de teste > índices de treino |
| `test_no_shuffle` | modelo treinado com dados embaralhados seria detectado (spy) |
| `test_train_tiny_synthetic` | dataset sintético onde feature X separa classes → modelo aprende X |
| `test_feature_order_contract` | modelo salvo carrega com mesma ordem de features |
| `test_retrain_no_regression` | re-treino pior não é promovido |

## 11. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| Look-ahead no split | testes 1 e 3; revisar todo `fit` |
| Overfit a regime específico | walk-fold multi-mês; checar estabilidade |
| Feature vazamento (ex: usar label em feature) | code review + permutation importance |
| Drift ao vivo | scoreboard + re-treino semanal |
| Modelo "preve NONE" sempre | class_weight=balanced + monitorar F1 por classe |

## 12. Critério de "pronto" (copiar de PLAN-MASTER)

- [ ] Accuracy > baseline +10pp em todos os folds
- [ ] F1 REJECT/BREAK reportados e estáveis
- [ ] Feature importance estável, sanity check dist_atr no topo
- [ ] Scoreboard por zona funcionando
- [ ] `retrain.py` roda e respeita critério de não-regressão
- [ ] pytest verde
