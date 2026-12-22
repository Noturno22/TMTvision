# ANALISE TV VERTICAIS VERMELHAS (clockmagic/boomagic) - 2026-12-22

- **Stream:** A (CEO) | fonte: export TradingView `tvstore_1.txt` (layout nBAayVGV, OANDA:XAUUSD, UTC).
- **Pedido:** persistir parsing das marcas reais do TV (CSV/JSON) + resolver fuso + reexecutar metricas edge/sessao/condicionais.

## 1. Artefatos persistidos
- `Docs/status/TV-VERTICAIS-VERMELHAS-20261221.csv` — 55 verticais vermelhas (unicas) na janela pedida (10/12 00:15 -> 21/12 13:00 UTC): `time_t, utc, angola_utc_minus_1, price, id, color`.
- `Docs/status/TV-MARCAS-20261221.json` — resumo + 251 verticais vermelhas totais (152 unicas), 39 horizontais, 7 circulos, 400 FibTimeZone.
- `Docs/status/TV-VERTICAIS-VERMELHAS-20261221-METRICAS.csv` — metricas por marca (sessao, range60, atr14, dir/ret60).
- `Docs/status/TV-VERTICAIS-VERMELHAS-20261221-METRICAS.json` — resumo das metricas.
- Fonte bruta (temp): `C:\Users\Noturno\AppData\Local\Temp\opencode\tvstore_1.txt` (charts-storage batch, 762 desenhos).

## 2. Alinhamento de fuso (confirmacao)
Comparacao do minuto-do-dia das 55 marcas (janela) contra os 61 slots de `magic/magicboom/clockmagic.txt` (grade 45 min, listas marks/retorno/regreco):

| Interpretacao do eixo/grade | match exato | obs |
|---|---:|---|
| UTC (schedule como UTC) | 24/55 | |
| **UTC-1 / Angola (schedule como Angola, = UTC-1)** | **36/55** | melhor alinhamento; consistente com clockmagic.txt "horarios de Angola" |
| UTC+1 (+60min) | 39/55 | empata numericamente mas conflita com a semantica do clockmagic (Angola) e com o padrao observado |
| UTC-2 | 39/55 | numerico apenas |
| UTC+2 | 35/55 | |

Leitura: o relogio do TV exporta `time_t` em UTC (epoch). A grade `clockmagic.txt` e declarada como horario de Angola (UTC-1). O melhor alinhamento semanticamente correto e **UTC-1 (Angola) = 36/55 exatos**; os 19 restantes caem fora da grade (nao e erro de fuso fixo — sao marcas manuais fora dos slots de 45 min, ex.: 23:30, 04:55, 14:40, 10:45, etc., diferencas tipicas 15/30 min ou 5 min). `UTC+1` chega a 39/55 por coincidencia de deslocamento mas contradiz a definicao da fonte (clockmagic = Angola). **Conclusao: eixo TV = UTC; grade clockmagic = Angola (UTC-1); nao ha offset de +60min global a aplicar — o "desalinhamento" residual e jitter/manual/off-slot, nao fuso.**

## 3. Metricas reexecutadas (marcas REAIS do TV, janela 10/12 00:15 -> 21/12 13:00 UTC)
Base: `dataset/XAUUSD_M5.csv` (cobre ate 2026-12-20 23:00). Forward window = 60 min; ATR14 M5. Baseline = barras quarter-hour (min % 15 == 0) no mesmo periodo; placebo = 2000 amostras aleatorias do baseline (seed 20261222).

- Marcas na janela: **55** | com dados M5: **46** | sem dados (fora do CSV, >=2026-12-20 22:00): **9** (2026-12-14 22:00:00, 2026-12-15 22:00:00, 2026-12-20 22:00:00, 2026-12-21 01:00:00, 2026-12-21 02:00:00, 2026-12-21 04:00:00, 2026-12-21 06:00:00, 2026-12-21 10:00:00, 2026-12-21 13:00:00)
- **TV marks:** mean range60/ATR14 = **3.320** (median 3.026)
- **Baseline quarter-hour:** n=632, mean ratio = **3.540**
- **Placebo (2000):** obs_mean=3.3201 vs base_mean=3.5403, p_ge=0.8485 (p5=3.1937 p50=3.5428 p95=3.9486) -> **SEM EDGE** (marcas reais ficam ABAIXO da media do baseline; p_ge 0.85)
- **Direcao (60min):** up=23 down=23 (up_rate ~0.50) -> neutro.

### Por sessao (UTC)
| sessao | n | ratio mean | ratio median | baseline mean (n) | up/down | up_rate |
|---|---:|---:|---:|---:|---:|---:|
| Asia | 16 | 3.367 | 3.040 | 3.300 (195) | 8/8 | 0.500 |
| London | 8 | 3.870 | 3.697 | 3.885 (168) | 3/5 | 0.375 |
| NY | 17 | 2.950 | 2.697 | 3.390 (224) | 10/7 | 0.588 |
| Late | 5 | 3.550 | 2.450 | 4.038 (45) | 2/3 | 0.400 |

Leitura: nenhuma sessao mostra lift robusto vs baseline da propria sessao (Asia 3.367 vs 3.300 ~flat; London 3.870 vs 3.885 ~flat; NY 2.950 vs 3.390 abaixo; Late 3.550 vs 4.038 abaixo). Direcao ~50% em todas. Confirma **SEM EDGE** tambem nas marcas REAIS do TV (nao so na grade teorica).

## 4. Condicionais / ressalvas
- **Condicional "mark + zona VisionMap"**: nao reexecutado aqui (requer join com zonemap/labels do VisionMap e o estudo anterior de 1d ja mostrou a celula mais QUIETA — ver `ANALISE-BOOM-CLOCK-20261221.md` / `ANALISE-BOOM-JANELA-20261210-20261221.md`). Reexecutar so com labels do TV x zona se necessario.
- **Dataset:** `dataset/XAUUSD_M5.csv` vai ate 2026-12-20 23:00; 9 marcas da janela (20/12 22:00 e 21/12 01:00-13:00) ficaram sem metrica. Atualizacao ate 21/12 13:00 **nao feita** nesta sessao (sem fonte de barras M5 local/MT5 export aqui; pedir refresh do CSV/dataset ou export MT5).
- **Nao e veredito novo de DECISIONS.md** (sem sweep/gate) — evidencia observacional consistente com D/analises anteriores (clockmagic SEM EDGE).

## 5. Repro
- Parse: `C:\Users\Noturno\AppData\Local\Temp\opencode\parse_tv.py` (fonte temp).
- Metricas: `C:\Users\Noturno\AppData\Local\Temp\opencode\tv_metrics2.py`.
- Refs: `magic/magicboom/clockmagic.txt`, `Docs/status/ANALISE-BOOM-CLOCK-20261221.md`, `Docs/status/ANALISE-BOOM-TV-DRAWINGS-20261222.md`.

## 6. Teste da hipotese "movimento apos o boom" (nao-entrada) — 2026-12-22
Hipotese do usuario: marcas nao sao entrada; indicam que "dentro de algum tempo apos passar o boom vai haver um movimento a favor ou contra a tendencia" (logo no boom, ou 5min+, etc.).

Teste (46 marcas com dados M5, mesma janela; baseline 640 quarter-hours; placebo 2000):
- Excursao maxima (max(up,dn)/ATR14) apos o mark:
  - 5min: 0.927 vs base 0.884 (p_ge 0.264)
  - 15min: 1.452 vs 1.387 (p_ge 0.271)
  - 30min: 1.920 vs 1.965 (pior que base, p_ge 0.615)
  - 60min: 2.591 vs 2.783 (pior que base, p_ge 0.792)
- P(excursao >= 1 ATR): 5min 41.3% vs 32.0%, 15min 82.6% vs 69.7% (levemente acima no curto prazo, mas sem significancia no placebo; some em 30-60min).
- Direcao/retorno: |close|/ATR e up_rate ~neutro; nao mostra "a favor OU contra a tendencia" de forma sistematica melhor que baseline.
- "5 min apos o boom" (mede 55min seguintes, tendencia = close-open 30min antes): move a favor 1.592 vs base 1.694; contra 1.524 vs 1.617 — ambos ABAIXO do baseline.

**Conclusao:** nao comprovado nesta amostra. Ha um leve aumento de excursao curtissima (5-15min) vs baseline, mas **nao significativo** (placebo p~0.26) e **desaparece** em 30-60min; a direcao (a favor/contra tendencia) nao diferencia do baseline. Evidencia consistente com SEM EDGE das analises anteriores; n=46 (janela curta) limita poder, mas nao sustenta a afirmacao como comprovada.

## 7. Teste da ideia "aviso (continuidade/reversão/acumulação/saída)" — 2026-12-22
Hipotese (corrigida pelo usuario): boom NAO e entrada; e aviso de que em 10-60min pode haver movimento (continuidade, reversao, acumulacao ou saida da acumulacao). Uso pretendido: gestao (segurar ate proximo boom / sair antes).

Proxies testados (46 marks com dados, baseline 633-640 quarter-hours, mesma janela):
- **Excursao 10/30/60min (maxabs/ATR):** 10min 1.254 vs 1.186 | 30min 1.824 vs 1.952 | 60min 2.510 vs 2.769. So 10min levemente acima; 30-60min abaixo do baseline.
- **Continuidade vs reversao** (tendencia = retorno 30min antes; "cont/rev" = excursao media a favor/contra): marks cont 0.671/0.941/1.396 vs base 0.772/1.297/1.794; rev 0.894/1.410/1.795 vs base 0.722/1.186/1.710. Nos marks a excursao CONTRA a tendencia foi maior que a favor (cont-rev negativo), ao contrario do baseline — sinal fraco/ruidoso (n=39 trending), nao regra.
- **Taxa continuacao (direcao da maior perna = tendencia):** 10min 35.9% vs base 50.4%; 30min 41.0% vs 52.0%; 60min 43.6% vs 51.1%. Marks nao continuam mais que baseline.
- **Contexto "compressao/acumulacao"** (pre-range 30min abaixo da mediana): 10min 1.223 vs 1.182 (diff +0.041) | 30min 1.903 vs 1.988 | 60min 2.763 vs 2.808. Sem evidencia de "saida da acumulacao" apos o boom.
- **Gestao "segurar ate proximo boom" (cap 60min) vs fixo 60min** (313 entradas proxy trend-follow 30min): hold_next_boom mean pnl -0.159 (win 46.6%, avg 54.4min, MFE/MAE 0.05/-0.113) vs fixed_60min -0.189 (win 47.3%, MFE/MAE -0.016/-0.109). Diferenca desprezivel; ambos negativos (proxy naive, nao estrategia).

**Conclusao honesta:** com as marcas reais desta janela, a hipotese "boom = aviso de continuacao/reversao/acumulacao/saida" **nao fica comprovada** pelos proxies objetivos (n pequeno, 1 janela). O unico sinal fraco e excursao curta 5-15min e um vies leve contra-tendencia apos o mark — insuficiente para regra operacional. O que faltaria para comprovar: (1) rotular cada mark do TV pelo significado pretendido (aviso/continuacao/reversao/acumulacao/saida), (2) testar por tipo, (3) mais janelas/dias, (4) medir como filtro de gestao sobre entradas REAIS do bot (nao proxy). Sem isso, nao da para afirmar EDGE.

## 8. (2) Filtro de gestao nas entradas reais do bot — 2026-12-22
Fonte: `VisionMap/python/artifacts/zone_decisions.csv` (1810 com outcome; 1793 REJECT usaveis com direcao inferida por `dir_to_zone`, janela 2026-12-01..17). Boom marks = 55 vermelhas reais do TV.

| saida | mean pnl (ATR) | median | win | mean MFE | mean MAE | avg mins |
|---|---:|---:|---:|---:|---:|---:|
| fix 10min | +0.009 | +0.013 | 50.2% | 0.039 | -0.020 | 10 |
| fix 30min | -0.013 | -0.077 | 49.5% | 0.064 | -0.044 | 30 |
| fix 60min | -0.053 | -0.093 | 49.1% | 0.064 | -0.077 | 60 |
| hold ate proximo boom (cap 60) | -0.041 | -0.026 | 48.9% | 0.067 | -0.071 | 56.3 |
| sair 5min antes do boom (cap 60) | -0.040 | -0.048 | 49.1% | 0.067 | -0.071 | 55.7 |

Leitura: nenhuma regra de saida por boom melhora o resultado vs fixo; todas ~0/negativas nesta amostra. Nao comprova o boom como sinal de gestao util aqui.

## 9. (1) Rotulo por tipo — pronto para testar
Template criado: `Docs/status/TV-VERTICAIS-VERMELHAS-20261221-LABELS-TEMPLATE.csv` (55 marcas da janela). Preencher `label_tipo` com um de: `continuacao | reversao | acumulacao | saida_acumulacao | aviso | outro` (+ `label_nota` livre). Quando rotulado, re-rodo as metricas por tipo (excursao 10/30/60, cont/rev, acumulacao, gestao) e comparo com baseline.

## 10. (3) Atualizacao do dataset M5 ate 21/12 13:00
Nao atualizado: nao ha fonte M5 local alem de `dataset/XAUUSD_M5.csv` e `Backtests/Data/XAUUSD_M5.csv` (ambos terminam em 2026-12-20 23:00). Para completar, fornecer export MT5 M5 cobrindo pelo menos 2026-12-20 23:05 -> 2026-12-21 13:00 (ou arquivo completo) para substituir/concatenar em `dataset/XAUUSD_M5.csv` (e espelhar em `Backtests/Data/XAUUSD_M5.csv` se desejado). As 9 marcas sem metrica sao: 2026-12-20 22:00, 2026-12-21 01:00/02:00/04:00/06:00/10:00/13:00 (UTC).
