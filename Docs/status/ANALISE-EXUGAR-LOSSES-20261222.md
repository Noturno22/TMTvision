# ANALISE — Exugar losses nos overlays do `mapa até 21 dez.png` — 2026-12-22

> Stream A (CEO/opencode). Fonte: `VisionMap/output/escala/bt_overlay.json`
> (gerado 2026-12-20, `period 2025-12-15 -> 2026-12-15`, spread 0.2,
> exit `hmin`/`p50`, gates `ma_cross,ltf`), reproduzido **exato** pelo harness
> `backtest_compare` com `--m15` cortado em `2026-12-15 04:45`.

## 1. Os 3 overlays citados JÁ são sobre `mapa até 21 dez.png`

`zonemap_ref.json` → `source = magic/mapa até 21 dez.png`; `write_entry_overlays`
desenha triângulo na entrada (verde=win, vermelho=loss) + linha até a saída.
Os 3 PNGs (`bt_overlay__{C_modelo,B_heuristica,B_teto_oracle}.png`) já estão
nesse mapa. Não era problema de "PNG errado", era excesso de losses neles.

Baseline (reproduzido exato):

| Modo | N | WR | PF | netR | SL | SL<=2 barras |
|---|---:|---:|---:|---:|---:|---:|
| B_teto_oracle | 108 | 40.7% | 1.56 | +36.64 | 64 | 23 (36%) |
| B_heuristica | 133 | 39.8% | 1.51 | +41.50 | 80 | 51 (64%) |
| C_modelo | 250 | 33.6% | 1.22 | +38.12 | 166 | 101 (61%) |

## 2. Causa raiz: SL colado na entrada

- `SL<=2 barras` (<=30 min) responde por **61–64% de todos os SL** e por
  **-103.9R no C_modelo / -52.5R no B_heuristica** (quase todo o prejuízo).
- Estratificando por risco absoluto `|entry-sl|` (C_modelo, quintis):
  `[0,6.1)` → n=50 WR 18.0% netR **-16.0** PF 0.62;
  `[7.4,9.4)` → n=50 WR 52.0% netR **+40.3** PF 2.64.
- Mesma causa dos **71 `[Invalid stops]` do Run A (GUI)**: SL a poucos cents
  da entrada no XAUUSDc (conta cent), rejeitado pelo stop level/freeze do broker
  ou stopado por ruído em <=2 barras. `NormalizeStops` do WIP não cobriu o
  caso. Corrigir o SL mínimo resolve os dois sintomas de uma vez.

Outros cortes testados e **rejeitados** (inconsistentes entre modos / frágeis):
- hora 06–07h: -15.6R no C_modelo, mas +3.9R no B_heur (overfit);
- quinta-feira: -24.4R no C_modelo, ~0 nos demais (regime de 1 ano);
- zona D (diagonal): -0.8R no C_modelo, +17.6R no B_heur (não é o vilão);
- `--model-reaction` (exigir vela de reação): piora C_modelo 38.1 -> 20.0R;
- score >= 0.9 sozinho: ajuda (38.1 -> 47.6R, PF 1.22 -> 1.30), mas não
  ataca os SL rápidos (107 deles seguem).

## 3. Filtro causal que seca os losses: `min_risk >= 7 USD`

Filtro **pré-entrada** (causal: `entry` e `sl` são conhecidos no sinal), sem
mudança de código — aplicado aos sinais antes do `simulate`:

| Modo | Config | N | WR | PF | netR | SL<=2b |
|---|---|---:|---:|---:|---:|---:|
| B_heuristica | base | 133 | 39.8% | 1.51 | +41.50 | 51 |
| B_heuristica | **min_risk>=7** | 100 | **45.0%** | **1.76** | **+42.78** | **30** |
| C_modelo (score0.9) | base | 238 | 34.0% | 1.30 | +47.64 | 107 |
| C_modelo (score0.9) | **min_risk>=7** | 160 | **40.0%** | **1.53** | **+51.72** | **55** |
| C_modelo (score0.5) | base | 250 | 33.6% | 1.22 | +38.12 | 101 |
| C_modelo (score0.5) | **min_risk>=7** | ~193 | 36.3% | 1.33 | +41.5 | 77 |

Corta ~35–40% dos trades e ~45% dos SL rápidos, **subindo** WR, PF e netR nos
dois modos causais. Em `min_risk>=6` também melhora (B_heur +47.2R PF 1.73;
C_modelo score0.9 +41.5R PF 1.33); `>=8` começa a cortar lucro bom.

## 4. Ressalvas honestas (§4.5)

- **B_teto_oracle piora** com o filtro (36.6 -> 24.9R, PF 1.56 -> 1.42): o
  oracle (look-ahead) aproveita alguns SL curtos cujo label já era REJECT.
  O filtro é para os modos causais (B_heur / C_modelo), não para o teto.
- **Sem split temporal independente**: `grid_auto` foi removido, só `zonemap_ref`
  existe e cobre o fim da amostra (2025-12-15 -> 2026-12-15); não há como
  validar a primeira metade com as mesmas zonas. Não é prova out-of-sample.
- **Decisão de produto pendente (§4.1):** antes de mexer em `backtest_compare.py`
  / `signal_r1.py` / `MQL5/**`, decisão do usuário se o filtro entra como parâmetro
  (ex.: `--min-risk 7`) e se o mesmo piso de risco vai para o `NormalizeStops`
  do EA (ataca os 71 `[Invalid stops]`). NADA mudado em código; NADA commitado.

## 5. Artefatos

`VisionMap/output/overlays/exugar__{C_modelo,B_heuristica}__{base,minrisk7}.png`
(4 PNGs no `mapa até 21 dez.png`, base vs filtrado, para conferência visual).
Scripts temporários: `%TEMP%\opencode\exugar.py`, `exugar_robust.py`.
