# PLANO - Validacao OOS e promocao do StopsGuard / piso de risco - 2026-12-22

> Stream A (CEO). Status: **PROPOSTA** (nenhuma mudanca de default/vivo/EA;
> nenhum codigo alterado nesta sessao).
> Regra §4.1: decisao de produto antes de wiring; §3.5: suite/build verdes antes
> de commit. Dono `MQL5/**` = stream B (PEDIDO em `dica.txt`).
> Evidence base: `Docs/status/PLANO-EXUGAR-LOSSES-MAPA21DEZ-20261222.md` (§9),
> `Docs/status/RESULTADO-EXUGAR-LOSSES-MINRISK7-20261222.md`,
> `Docs/status/HANDOFF-STOPS-GUARD-20261222.md`, `VisionMap/DECISIONS.md` D50.

## 1. Objetivo

Decidir, com prova **out-of-sample (OOS)**, duas coisas **independentes**:

- **Alavanca A (fix `NormalizeStops`, `InpMinRiskPriceFloor=0`)**: rejeitar
  SL invalido/invertido antes de `OrderSend` — ja elimina os 71
  `[Invalid stops]` e, na janela de 01-18/12, **subiu** o net de +102.78 para
  +156.53. Candidato a promover a **default** do EA/vivo.
- **Alavanca B (`InpMinRiskPriceFloor > 0`)**: piso de risco minimo que corta
  sinais de SL colado. Nesta janela **piora o net** (+156.53 -> +100.70) mas
  melhora WR/PF (44.7% -> 66.2%, 1.39 -> 1.55). Candidato a **manter OFF** ou
  calibrar piso menor — so com OOS.

Nao misturar as duas: o ganho de +156.53 vem da **A**, nao da **B**.

## 2. Estado provado (logs reais do tester, XAUUSDc M15 01-18/12, dep 1000, lev 1:1000, 160 inputs)

| Run | Build | floor | APPROVE | REJECT | trades | WR | PF | net | `[Invalid stops]` | tempo |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| A 21/12 (`Tester/logs/20261221.log` sec1) | pre-StopsGuard | — | — | — | 75 | 58.7% | 1.49 | +102.78 | **71** (213 linhas) | 14m25s |
| B 21/12 (mode2, mesmo log sec3) | pre-StopsGuard | — | — | — | 20 | 65.0% | 2.39 | +40.40 | 0 | 4.6s |
| 22/12 14:31 (`20261222.log` sec0) | StopsGuard | 0.0 | 2 | 0 | 1 | — | — | +7.65 | 0 | 21m15s (**inconclusivo**, rodou 1 trade) |
| **22/12 15:01 (`20261222.log` sec1)** | **StopsGuard** | **0.0** | 201 | 0 | **152** | 44.7% | 1.39 | **+156.53** | **0** | 10m17s |
| 22/12 15:28 (`20261222.log` sec2) | StopsGuard | 7.0 | 84 | **137** | 65 | 66.2% | 1.55 | +100.70 | 0 | 11m21s |

Motivos dos 137 `stops REJECT` (floor=7, sec2):
- `risco |entry-sl| abaixo do piso floor=7.000`: **120**
- `TP inverte direcao vs preco de execucao floor=7.000`: **17**

Linha de diagnostico real: `stops_level=0 freeze_level=0 point=0.001 digits=3
spread=0.200`. **Correcao importante ao D50:** o D50 estimou `7 USD ~ 700 points
se point=0.01`; nesta conta `point=0.001`, logo `7.0 USD = 7000 points`. A
unidade do piso e **preco XAUUSD (USD)**, nao points — confirmar antes de
qualquer promocao (§5.3).

## 3. Hipoteses a testar (OOS)

- **H1 (Alavanca A e estrutural):** o fix `NormalizeStops` (floor=0) remove
  `[Invalid stops]` **e nao piora** PF/netR/DD em outras janelas/simbolos,
  porque apenas bloqueia ordens que o broker rejeitaria de todo modo.
- **H2 (Alavanca B e sensivel a regime):** piso > 0 corta o quintil de risco
  minimo (WR ~18% / PF 0.62 no harness D50), mas o valor otimo depende do
  simbolo e da janela; 7 USD pode ser agressivo demais no tester (corta 87
  trades / -57%).
- **H3 (sem OOS, nao promover):** o salto +102.78 -> +156.53 pode ser
  parcialmente especifico de 01-18/12, do `point/stops_level` da conta cent ou
  da ponte AI (~1s/sinal); sem replicar em outra janela nao vira default.

## 4. Plano de execucao (fases; respeitar "testes nao demasiado lentos")

### Fase 0 — Pre-requisitos (rapido, ~2 min)
1. `.\sync.ps1` (pull/push) + `git status` (respeitar sujo das outras streams).
2. Fechar GUI `terminal64` (PID atual 3404) para liberar `/config` em instancia
   nova; confirmar `.ex5` = build `0A19C85322887D04` (StopsGuard).
3. Confirmar que `InpMinRiskPriceFloor` e o **unico** input que muda entre os
   runs A/B de comparacao (diff dos 160 inputs dos INIs).
4. Registrar `TREINO:` em `dica.txt` antes de qualquer run >2 min.

### Fase 1 — OOS da Alavanca A (fix, floor=0) [prioridade]
Mesmos 160 inputs, `mode=7 AI=true ScoreMin=0.0 floor=0`, contra baseline
pre-StopsGuard equivalente (se disponivel) ou contra os numeros de 01-18/12:

| # | Janela | Simbolo | Objetivo |
|---|---|---|---|
| 1a | 19-26/12 (continuacao, fora da janela original) | XAUUSDc | OOS temporal |
| 1b | 01-18/12 | outro simbolo com dados (ex. EURUSD, se历史 disponivel) | OOS de simbolo/escala |

Para cada: `invalid_stops == 0`, `PF` e `net` **nao pioram** vs baseline da
mesma janela, e `stops REJECT` explicita ausente ou sem sinal invertido.
Se 1a nao tiver dados M5/ ticks completos, usar janela mais curta
(3-5 dias) para manter cada run barato (~2-4 min headless).

### Fase 2 — Grade do piso (Alavanca B), so se Fase 1 verde
Grade minima, headless, **mesma janela OOS de 1a**: `floor = 0 / 3 / 5 / 7`
(USD de preco XAUUSD). Cada run ~10 min; se lento, limitar a `0 / 4 / 7`.
Criterio de escolha: **net >= floor=0** e `PF/DD` melhores, com pelo menos
metade dos sinais do piso 7 mantidos (nao cortar >50% do volume). Se nenhum
piso >0 bater o net de floor=0, **manter default OFF** para a Alavanca B.

### Fase 3 — Decisao de produto (antes de qualquer wiring)
Registrar em `VisionMap/DECISIONS.md` (proximo numero livre, reler o fim)
+ atualizar `PLANO-EXUGAR-LOSSES-...` §9 e `Colaboradores/CEO/README.md`:
- **A**: promover a default o fix `NormalizeStops` (com `floor=0` como default
  seguro) **so** se H1 confirmada em 1a (e 1b se viavel).
- **B**: manter `InpMinRiskPriceFloor=0.0` default; promover algum piso so se
  Fase 2 provar net/PF/DD melhores em OOS e unidade confirmada no broker.
- `MQL5/**` = stream B: se promocao aprovada, `PEDIDO:` explicito a B para
  mudar o default em `RobotConfig.mqh` + build novo + `invalid_stops==0` no
  tester. A (CEO) **nao** edita `MQL5/**` sem coordenacao.

### Fase 4 — Validacao final e commit (so com ordem do usuario)
- Build MQL5 `0 errors` (log novo), suite VisionMap
  `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`
  verde, PNGs dos runs via `test_run_png.py`.
- Commit separado por stream, prefixo `[VISIONMAP]` / `[MQL5]`, `.\sync.ps1`
  antes de commitar (§3).

## 5. Criterios de aceite

1. `invalid_stops == 0` em **todos** os runs OOS de Fase 1 e 2.
2. Fase 1 (floor=0): PF e net **>=** baseline da mesma janela (criterio H1).
3. Fase 2 (piso escolhido): net **>=** floor=0 na janela OOS e reducao de
   volume <= 50%; caso contrario, piso fica OFF.
4. Unidade do piso confirmada no broker (`point`, `digits`, `stops_level`,
   `freeze_level`) e escala propria por simbolo (EURUSD != XAUUSD).
5. Sem regressao: suite VisionMap verde + build MQL5 `0 errors`.

## 6. Comandos / artefatos reproduziveis

- INIs prontos em `%TEMP%\opencode\`: `runA_floor0.ini`, `runA_floor7.ini`
  (clonar e trocar `FromDate/ToDate/Symbol/Report` para OOS).
- Tester headless: `<terminal64> /config "<ini>"` com **nenhuma** GUI aberta
  (receita provada em `HANDOFF-TESTES-AB-20261221.md` §2.2).
- Parser de metricas: `VisionMap/python/test_run_png.py`
  (`--log <agent.log> --section N`; Startup=0, RunA=1, RunB=2 ...).
- Analise auxiliar desta sessao: `%TEMP%\opencode\ab_metrics.py`,
  `ab_filters.py`, `ab_reasons.py`.
- Logs: `..\..\Tester\logs\20261221.log` (Run A/B antigos),
  `..\..\Tester\logs\20261222.log` (StopsGuard floor=0 e floor=7).

## 7. Riscos / honestidade

- **Uma janela, um simbolo, conta cent**: +156.53 e +100.70 nao sao OOS;
  podem nao replicar.
- **Tempo de run**: AI bridge ~1s/sinal -> 10-21 min por run; por isso Fase 1
  prioriza janelas curtas e Fase 2 limita a grade.
- **Run 14:31 inconclusivo** (1 trade, 21m15s): nao usar como evidencia.
- **Oracle piora com piso** (D50: 36.6 -> 24.9R): filtro e para modos causais,
  nunca para o teto oracle.
- **StopsGuard com floor=0 nao corta sinal algum** nesta janela (0 REJECT):
  ele so corrige/rejeita SL que o broker rejeitaria; e essa a alavanca segura.
