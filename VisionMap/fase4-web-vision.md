# FASE 4 — Leitura ao vivo da web (Playwright) — opcional

> **Objetivo:** ver mapas desenhados em TradingView / Exness web em tempo real,
> extrair zonas (Fase 0) e alimentar o score — **somente leitura**.
> **Decisões:** D3 (ver na web / agir no MT5), D8 (pip install playwright).
> **Código:** `VisionMap/python/web_watcher.py`

---

## 1. Escopo — o que ESTE módulo faz e o que NÃO faz

| ✅ Faz | ❌ Nunca faz |
|---|---|
| Abrir TradingView/Exness no Chromium | Clicar em botões de ordem (BUY/SELL) |
| Screenshot periódico do gráfico | Enviar qualquer ordem via browser |
| Rodar Fase 0 no screenshot → ZoneMap | Modificar a conta/terminal web |
| Alimentar features/score (via Fase 3) | Substituir o EA como executor |
| Logar zonas detectadas | Rodar se o EA estiver caído (EA é fonte primária) |

**Regra de ouro (D3):** o browser é um *olho*, não uma *mão*. Execução é sempre MT5.

## 2. Fluxo

```
cron (ex: 60s)
  → Playwright: abre perfil logado em TradingView (ou Exness web)
  → navega ao gráfico/símbolo do mapa
  → screenshot da área do gráfico (elemento canvas)
  → Fase 0: zone_extractor → ZoneMap parcial
  → diff vs ZoneMap anterior (o que mudou)
  → se mudou: atualizar zonas ativas → recalcular features → POST /ai/score
  → EA (Fase 3) continua executando normalmente
```

## 3. Playwright — setup

```powershell
.\PythonAI\.venv\Scripts\python.exe -m pip install playwright
.\PythonAI\.venv\Scripts\python.exe -m playwright install chromium
```

**Perfil persistente** (para manter login no TradingView):
- `user_data_dir` próprio (`VisionMap/python/.browser_profile/` — gitignore)
- primeira execução: login manual uma vez; depois sessão persiste
- ⚠️ Exness web pode ter 2FA — se derrubar sessão, módulo entra em estado
  `degraded` e **não bloqueia** o resto (EA segue com ZoneMap local)

## 4. Alvos de captura

| Alvo | Como | Notas |
|---|---|---|
| TradingView chart | selector do canvas principal | melhor qualidade, mapa desenhado à mão |
| Exness web terminal | selector do gráfico | similar ao MT5 web |
| MT5 desktop | alternativa: `ChartScreenShot()` nativo (sem Playwright) | **preferido quando possível** — sem browser |

**Prioridade realista:** MT5 `ChartScreenShot` resolve a maioria dos casos sem
browser nenhum. Playwright só se o mapa viver *realmente* no TradingView.

## 5. Extração no screenshot

Reaproveita Fase 0 sem mudanças:
```python
from VisionMap.python.zone_extractor import extract_zones
zm = extract_zones("screenshot.png", mode="web")   # Caminho B: OCR/eixo TradingView
if not zm.validation.passed:
    # descarta, loga, mantém ZoneMap anterior
    return
```

Diferenças vs PNG manual:
- TradingView tem eixo de preços com labels nítidos (OCR funciona bem)
- Resolução/zoom variam → calibração por frame a frame
- Pode haver indicadores extras no gráfico → gate anti-alucinação ainda mais importante

## 6. Sincronização com o EA

O EA **não depende** desta Fase. Integração:

```
web_watcher → grava ZoneMap "web" (com timestamp) →
  arquivo/DB → EA lê como fonte extra de zonas (D6: ZoneMap > grid_auto)
```

- Se web watcher cai → EA continua com grid automático (degradação graciosa)
- Se ZoneMap local (Fase 0 em PNG) existe → ele tem prioridade sobre web
  (mapa oficial desenhado > captura momentânea)

## 7. Confiabilidade

| Risco | Mitigação |
|---|---|
| UI do TradingView muda | selectors centralizados + health check; falha → degraded, não crash |
| Login expira | alerta no log/status; EA não afetado |
| Screenshot com indicadores/linhas extras | gate D2; validar contra REF_LEVELS quando aplicável |
| Custo de CPU (browser sempre aberto) | intervalo 60s+, headless, fechar entre capturas se preciso |
| Latência | não é caminho crítico (M15); tolerado |

## 8. Arquivos a criar

```
VisionMap/python/
├── web_watcher.py           # Playwright loop + captura
├── screenshot_targets.py    # selectors TradingView/Exness centralizados
├── .browser_profile/        # gitignore — sessão persistente
└── tests/
    └── test_watcher_state.py  # estados: active/degraded/offline
```

## 9. Testes

| Teste | Garante |
|---|---|
| `test_state_machine` | falha web → degraded, recupera sozinho |
| `test_never_sends_orders` | grep/estático: nenhum `click` em seletor de ordem |
| `test_extract_from_fixture` | screenshot fixture → ZoneMap válido |

## 10. Critério de "pronto" (copiar de PLAN-MASTER)

- [ ] Screenshot periódico funcionando (≥1/min)
- [ ] Extração ≥90% das zonas do mapa original
- [ ] **Nunca** envia ordem via browser (teste garante)
- [ ] Falha web não derruba EA
- [ ] Estado degraded visível em log/status
