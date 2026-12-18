# HANDOFF — Validação VISIONMAP R1 / ponte por arquivo — 2026-12-18 (sessão 2)

> Para continuar em outro chat: leia este arquivo + `AGENTS.md` + `Colaboradores/CEO/README.md`.
> Estado no fim da sessão 2: API **morta**, MT5 **fechado**, **nada commitado** nesta sessão;
> suítes verdes no fim: VisionMap **225 passed**, PythonAI **201 passed**.
> (Sessão 1 = diagnóstico + comboMin; resumo em §1 — tudo dela já commitado/pushed.)

## 1. Contexto da sessão 1 (já resolvido)

- comboMin 6→8 commitado (`1a8313f` [API] + `1e53f44` [DASH]).
- Causa raiz de "tester sem entradas" achada: **`WebRequest` não roda no Strategy Tester**
  (docs mql5.com) → EA caía em `http_-1` → `ClearSignal()` → `SIGNAL_NONE` → 0 deals.
- Inputs do tester corrigidos p/ `InpStrategyMode=7` (33 INIs); control file óbvio removido.
- Usuário pediu "melhor ideia que funcione" → decisão tomada na sessão 2 (§2).

## 2. Decisão do usuário (sessão 2)

- Validar a R1 = **ponte por ARQUIVO no tester + validação ao vivo também** ("1 e 2 e ao vivo também").
- Designou a sessão A a mexer em `MQL5/**` (PEDIDO + STREAM anexados em `dica.txt` — única
  escrita nova naquele arquivo; depois disso, não gravar mais nada nele).

## 3. Feito na sessão 2 (TUDO NÃO COMMITADO — ver §7)

### 3.1 API — ponte de score (pronto, testado)
- **NOVO** `PythonAI/api/score_bridge.py`: classe `ScoreBridge` — `poll_once(files_dir)` lê
  `quan5_score_req.json` (`{requestId, body}`), avalia com lazy-import de
  `api.routes.ai.score` (mesma validação da rota HTTP), grava `quan5_score_res.json`
  (`{requestId, httpStatus, payload | detail}`) de forma atômica (tmp+replace). Erros:
  HTTPException → status original; body inválido → 400; inesperado → 500. Idempotente
  por `requestId` (reprocessa o mesmo req → mesma resposta).
- `PythonAI/api/app.py`: task `_score_bridge_loop` no lifespan (poll 50ms,
  `asyncio.to_thread`, lê `ctx.cfg["filesDir"]` — segue o `activeSource`), cancelada no
  shutdown junto com o bridge. Logs de erro não derrubam o poller.
- **NOVO** `PythonAI/tests/test_score_bridge.py` — **12 testes** (feliz, idempotência,
  503, 500, 400 body inválido/sem body/JSON malformado/sem requestId/vazio, integração
  com rota real + modelo fake). Suíte PythonAI: **201 passed**.

### 3.2 EA — ponte no tester + fix do bug `$schema` (compila 0/0)
- **BUG FIX** `MQL5/AI/PythonBridgeAI.mqh`: `BuildBody` enviava
  `"$schema":"https://quan5.local/schemas/visionmap.score_request.v1.json"` → pydantic
  (`extra=forbid` + `Literal["visionmap.score_request.v1"]`, contrato em
  `VisionMap/architecture/data-contracts.md:207`) rejeitava → **todo request (inclusive
  ao vivo) retornaria 422**. Corrigido p/ o literal do contrato. `MINIMAL_BODY` do teste
  do `$schema` atualizado junto.
- **Ponte por arquivo**: se `MQLInfoInteger(MQL_TESTER)` → `RequestScoreViaFile`:
  grava `quan5_score_req.json` atômico `{requestId: "<tick>-<seq>", body}`, poll de
  `quan5_score_res.json` (`Sleep(10ms)`, timeout `max(InpAITimeoutMs, 1000)`), confere
  `requestId` → `FinalizeScore(httpStatus, payload, "file_http_")`.
- Refator: `FinalizeScore` (guard detail → `ApplyGuardBlock`; status≠200 →
  `ApplyFailFallback`; parse `approve/pred/signal`) agora é compartilhado com o ramo
  WebRequest (`"http_"`); `ApplyFailFallback` novo (`fail_block` ou fallback).
  WebRequest segue idêntico p/ o vivo — sem regressão.
- Erros novos no status do agente: `file_timeout` / `file_write_failed` / `file_http_<code>`.
- `.\build-ea.ps1` → **0 errors, 0 warnings**; `.ex5` publicado em `MQL5\Experts\Quan5\`.

### 3.3 Prova de conceito NO TESTER (rodou e funcionou!)
- Request via arquivo → resposta real da API → **`[AI] VISIONMAP: AI REJECT score=0.171
  min=0.500`** no log do agent (`Agent-127.0.0.1-3000\logs\20261218.log`); **175 requests**
  em ~3min; sem nenhuma linha `http_-1`; req/res files ok; resposta com 6 zonas,
  `model_version "2"`. **Ponte comprovada.**
- Smoke API fora do teste: request fake no dir do agent → 200 em ~3s com modelo real.

### 3.4 Otimização do gargalo (código PRONTO e com suíte verde; testes novos FALTAM)
- **Gargalo medido**: no tester cada score fazia `copy_rates` no terminal ocupado →
  **~330ms/request → ~1 barra/s** → 17 dias de teste ≈ 27 min. Ocioso: refresh 12ms,
  `score_rows` 30ms, `r1_signal` 39ms → é contenção da simulação, não do nosso código.
- **Editado** `VisionMap/python/live_features.py`:
  - `FRAMES_TTL_SEC = 300.0` + `self._frames` (cache M15/H1 por símbolo).
  - `_fetch_frames(symbol, bar_time, *, allow_cache)`: serve do cache **só** se
    `bar_time < última barra do frame` (barra histórica = dados estáveis = caso do
    tester) e TTL válido; senão fetch novo. Cache devolve `.copy()` (preserva
    semântica de frame exclusivo do provider).
  - `_refresh(symbol, bar_time=None, *, allow_cache=True)`; `score_rows`/`r1_signal`
    passam `bar_time`; `prewarm` usa `allow_cache=False` (sempre fetch).
  - **Ao vivo bar_time ≈ agora (nunca < última barra) → sempre fetch = zero regressão.**
- Suíte pós-edição: VisionMap **225 passed** (inclui 3 testes novos da outra sessão).
  **O cache em si ainda não tem teste novo** (rascunho em §6).

## 4. Como rodar o teste (requisitos — todos já batalhados)

1. MT5 fechado (instância única por pasta de dados) e `metatester64`/Agents Manager fechado.
2. **`terminal64.exe /config:<ini>`** — `metatester64` SÓ abre o Agents Manager.
3. INI em **UTF-16 LE (FF FE)** — sem BOM/ANSI é ignorado silenciosamente.
4. INI atual (sobrevive só no temp): `$env:TEMP\opencode\score_bridge_tester.ini`
   — recriar do zero se sumir:
   `[Tester] Expert=Quan5\Quan5.ex5 | Symbol=XAUUSDm | Period=M15 | Model=0 |
   FromDate=2026.12.01 | ToDate=2026.12.18 | Visual=0 | Report=score_bridge_validation |
   ShutdownTerminal=1` + `[TesterInputs] InpAIEnabled=true` (o `Quan5.set` tem `false`!)
   e `InpStrategyMode=7` (default já é 7).
5. Para o rerun: trocar **`Model=1`** (1-min OHLC — muito mais rápido que tick).
6. Monitorar: `Agent-127.0.0.1-3000\logs\20261218.log` (`[AI]`, deals) e
   `Agent-127.0.0.1-3000\MQL5\Files\quan5_score_*.json`.
7. API precisa estar no ar com `activeSource: "tester"` (estava assim):
   `cd PythonAI; .\.venv\Scripts\python.exe -m uvicorn api.app:app --host 127.0.0.1 --port 8000`
   (sem `--reload` — **reiniciar sempre que mexer em `live_features.py`/api/**).

## 5. Próximos passos (ordem exata)

1. Escrever os testes do cache (§6) em `VisionMap/python/tests/test_live_features.py`.
2. Suíte verde → commit (§7, 3 mensagens separadas; **sem push** sem pedido).
3. Reiniciar API (§4.7) + relançar teste com **`Model=1`** (§4).
4. Critério de sucesso do tester: linhas `[AI]` + **deals > 0** no report
   `score_bridge_validation` (se a janela 01–18/dez não gerar sinal, estender a janela —
   o zonemap cobre 25nov–20dez/2026).
5. **Validação ao vivo**: fechar tester → abrir MT5 → gráfico XAUUSDm → anexar
   `MQL5\Experts\Quan5\Quan5.ex5` → `POST /api/source {"source":"terminal"}` → ver
   `[AI] APPROVE/REJECT` + heartbeat `quan5_status.json` (o fix do `$schema` de §3.2
   é o que faz o vivo funcionar — antes dava 422).
6. **Voltar/confirmar `activeSource: "terminal"` antes de operar conta real.**
7. Atualizar este handoff + `Colaboradores/CEO/README.md` no fim.

## 6. Rascunho — testes do cache (colar em `test_live_features.py`)

```python
class _CountingProvider:
    """Provider que conta chamadas de m15 (h1 acompanha)."""
    def __init__(self, inner):
        self._inner = inner
        self.m15_calls = 0
    def m15(self, symbol, count):
        self.m15_calls += 1
        return self._inner.m15(symbol, count)
    def h1(self, symbol, count):
        return self._inner.h1(symbol, count)


def _service_with_counter(env):
    counting = _CountingProvider(env["provider"])
    svc = LiveFeatureService(env["zm_path"], counting, max_dist_atr=6.0)
    return svc, counting


def test_frame_cache_serves_historical_bars(env):
    """Barra histórica: 2 chamadas de score_rows => 1 fetch do provider."""
    svc, counting = _service_with_counter(env)
    bar = env["m15"].index[len(env["m15"]) // 2]
    assert svc.score_rows(symbol="X", bar_time=bar) is not None
    assert svc.score_rows(symbol="X", bar_time=bar) is not None
    assert counting.m15_calls == 1


def test_frame_cache_refetches_when_bar_time_reaches_last_bar(env):
    """bar_time >= última barra do frame (ao vivo) => sempre fetch novo."""
    svc, counting = _service_with_counter(env)
    last = env["m15"].index[-1]
    assert svc.score_rows(symbol="X", bar_time=last) is not None
    assert svc.score_rows(symbol="X", bar_time=last) is not None
    assert counting.m15_calls == 2


def test_frame_cache_expires_by_ttl(env, monkeypatch):
    import VisionMap.python.live_features as lf
    monkeypatch.setattr(lf, "FRAMES_TTL_SEC", 0.0)
    svc, counting = _service_with_counter(env)
    bar = env["m15"].index[len(env["m15"]) // 2]
    svc.score_rows(symbol="X", bar_time=bar)
    svc.score_rows(symbol="X", bar_time=bar)
    assert counting.m15_calls == 2


def test_prewarm_bypasses_frame_cache(env):
    svc, counting = _service_with_counter(env)
    assert svc.prewarm(symbol="X")
    assert svc.prewarm(symbol="X")
    assert counting.m15_calls == 2
```

Esperado: 225 + 4 = **229 passed**.

## 7. Status git — nada commitado na sessão 2

**Meus (unstaged):** `MQL5/AI/PythonBridgeAI.mqh`, `PythonAI/api/app.py`,
`VisionMap/python/live_features.py`, `dica.txt` (só as 2 linhas de PEDIDO/STREAM).
**Meus (untracked):** `PythonAI/api/score_bridge.py`, `PythonAI/tests/test_score_bridge.py`,
este handoff, `Docs/status/` …
**Efeito colateral meu:** `VisionMap/python/artifacts/zone_decisions.csv` (+2867 linhas —
decisões geradas pelos smoke/test runs; decidir: commitar como log ou restaurar com
`git checkout --` no próximo chat).
**NÃO MEU — não tocar, não commitar:** `VisionMap/DECISIONS.md` (D30/D31 de outra
sessão), `VisionMap/python/auto_zonemap.py` + `tests/test_auto_zonemap.py` (WIP da outra
sessão), imagens em `magic/`.

**Plano de commits (só com suíte verde; 3 mensagens separadas p/ não misturar streams):**
1. `[API] ponte de score por arquivo p/ o Strategy Tester: score_bridge + task no lifespan + 12 testes` → `PythonAI/api/score_bridge.py PythonAI/api/app.py PythonAI/tests/test_score_bridge.py`
2. `[MQL5] Quan5: ponte de score por arquivo no tester (MQL_TESTER) + fix $schema do contrato visionmap.score_request.v1` → `MQL5/AI/PythonBridgeAI.mqh`
3. `[VISIONMAP] live_features: cache de frames M15/H1 (regra bar_time < última barra + TTL 300s) p/ tirar a contenção de copy_rates do tester` → `VisionMap/python/live_features.py VisionMap/python/tests/test_live_features.py` + este handoff.

(§3.7 do AGENTS: commit misturando streams só com pedido do usuário — por isso 3
separados; `MQL5/**` só entra por designação do usuário registrada em `dica.txt`.)

## 8. Ambiente no fim da sessão

- API: **morta** (uvicorn 10352 encerrada). MT5: **fechado** (usuário fechou).
- `metatester64.exe` PID **1680** (janela "MetaTester 5 Agents Manager") continua aberto
  e **não mata daqui** (acesso negado) — usuário precisa fechar a janela antes do rerun.
- `activeSource` no `Config/dashboard_config.json`: **"tester"** (filesDir do Agent-127…).
- Teste `terminal64` morto (PID 14400) a pedido do usuário (estava ~1 barra/s).

## 9. Regras da sessão (não esquecer)

- **Não gravar mais nada em `dica.txt`** (instrução do usuário) — as 2 linhas desta
  sessão (PEDIDO/STREAM) já foram a exceção exigida pelo AGENTS §1/§5.
- Nada de push sem pedido do usuário.
- Working tree sujo com arquivos de OUTRAS sessões (§7) — não reverter, não "limpar".
