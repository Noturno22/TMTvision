"""FastAPI application �?" Quan5 dashboard backend.

Run (from the PythonAI folder):
    .venv\\Scripts\\python.exe -m uvicorn api.app:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.config import load_config, resolve_path
from api.context import ctx
from api.events import EventRing, tcp_event_server
from api.routes import ai as ai_routes
from api.routes import config as config_routes
from api.routes import control, history, logs, status
from api.routes import source as source_routes
from api.routes import zonemap as zonemap_routes
from api.score_bridge import ScoreBridge
from VisionMap.python import resolve_outcomes, run_weekly_retrain

_STATUS_INTERVAL = 1.0
_SCORE_BRIDGE_INTERVAL = 0.05
_RESOLVE_INTERVAL = 60.0
_RETRAIN_INTERVAL = 300.0


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = load_config()
    ctx.init_from_config(cfg)
    ctx.events = EventRing()
    ai_routes.warmup()

    # C3: optional DB bootstrap (no-op when QUAN5_DB_URL is unset)
    db_url = (os.getenv("QUAN5_DB_URL") or "").strip()
    if db_url:
        try:
            from db.models import Base
            from db.session import get_engine
            engine = get_engine(db_url)
            if engine is not None:
                Base.metadata.create_all(engine)
        except Exception as exc:  # noqa: BLE001 - capture must not block API
            print(f"[db] bootstrap skipped: {exc}")

    port = int(cfg.get("dbSocketPort", 9876))
    listener = asyncio.create_task(_safely_tcp(port))
    # ponte de score p/ o tester (WebRequest nao roda no Strategy Tester)
    score_bridge = ScoreBridge(files_dir=resolve_path(cfg["filesDir"]))
    score_task = asyncio.create_task(_score_bridge_loop(score_bridge))
    # laco de aprendizado: preenche outcome/correct elegiveis + scoreboard
    resolve_task = asyncio.create_task(_resolve_loop())
    # Fase C: consome retrain_request.json (pause vem do guard; resume aqui)
    retrain_task = asyncio.create_task(_retrain_loop())
    yield
    retrain_task.cancel()
    resolve_task.cancel()
    score_task.cancel()
    listener.cancel()
    for task in (retrain_task, resolve_task, score_task, listener):
        try:
            await task
        except asyncio.CancelledError:
            pass


async def _score_bridge_loop(bridge: ScoreBridge) -> None:
    """Polla quan5_score_req.json e responde via quan5_score_res.json.

    Roda em thread separada (to_thread) para nunca bloquear o event loop
    (status/ws continuam a 1 Hz mesmo com inferência lenta).
    """
    while True:
        try:
            files_dir = resolve_path(ctx.cfg["filesDir"])
            await asyncio.to_thread(
                bridge.poll_once, files_dir, ctx.cfg.get("activeSource"),
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 — poller não pode morrer
            print(f"[score-bridge] poll failed: {exc}")
        await asyncio.sleep(_SCORE_BRIDGE_INTERVAL)


async def _resolve_loop() -> None:
    """La�o de aprendizado: resolve outcomes eleg�veis + scoreboard + guard.

    `resolve_outcomes.run_once` roda em thread (parse do CSV n�o pode
    bloquear o event loop); erros nunca matam o loop. Depois de resolver,
    `refresh_guard(act=True)` avalia drift (pauseAI + retrain_request uma
    vez por epis�dio). Idempotente: rodadas sem eleg�veis s�o s� leitura.
    """
    while True:
        try:
            stats = await asyncio.to_thread(resolve_outcomes.run_once)
            if stats.get("resolvidas"):
                print(f"[resolve] {stats['resolvidas']} outcomes resolvidos")
            await asyncio.to_thread(ai_routes.refresh_guard, act=True)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - laco nao pode morrer
            print(f"[resolve] failed: {exc}")
        await asyncio.sleep(_RESOLVE_INTERVAL)


async def _retrain_loop() -> None:
    """Consome `retrain_request.json` (Fase C) e retoma a IA ao final.

    O guard (refresh_guard/ai_drift) pausa a IA e grava o request; aqui o
    orquestrador roda em thread (walk-forward pesado) e, quando consome o
    request (sucesso OU abandono por tentativas), emite `resumeAI` — o EA
    só destrava com `resumeAI` explícito. Erros nunca matam o loop.
    """
    while True:
        try:
            out = await asyncio.to_thread(run_weekly_retrain.consume_request)
            if out.get("consumed"):
                print(f"[retrain] {out.get('result')} reason={out.get('reason')}")
                bridge = ctx.bridge
                if bridge is not None:
                    await asyncio.to_thread(
                        bridge.write_control, "resumeAI", {"aiPaused": False}, None,
                    )
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - laco nao pode morrer
            print(f"[retrain] failed: {exc}")
        await asyncio.sleep(_RETRAIN_INTERVAL)


async def _safely_tcp(port: int) -> None:
    try:
        await tcp_event_server(port, ctx.events)
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001 �?" port busy must not kill the API
        print(f"[events] TCP listener failed on {port}: {exc}")


app = FastAPI(title="Quan5 Dashboard API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ai_routes.router)
app.include_router(status.router)
app.include_router(control.router)
app.include_router(config_routes.router)
app.include_router(history.router)
app.include_router(logs.router)
app.include_router(source_routes.router)
app.include_router(zonemap_routes.router)


# ----------------------------------------------------------------------
# WebSocket: status every second + live EA events
# ----------------------------------------------------------------------
@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    queue = ctx.events.subscribe()

    async def push_status() -> None:
        while True:
            try:
                await websocket.send_json({"type": "status", "data": status.build_status()})
            except Exception:  # noqa: BLE001 �?" connection gone
                return
            await asyncio.sleep(_STATUS_INTERVAL)

    async def push_events() -> None:
        while True:
            try:
                event = await queue.get()
            except asyncio.CancelledError:
                return
            try:
                await websocket.send_json({"type": "event", "data": event})
            except Exception:  # noqa: BLE001
                return

    status_task = asyncio.create_task(push_status())
    event_task = asyncio.create_task(push_events())
    try:
        while True:
            await websocket.receive_text()   # keep read-side open (pings/close)
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        pass
    finally:
        status_task.cancel()
        event_task.cancel()
        ctx.events.unsubscribe(queue)


# ----------------------------------------------------------------------
# Static frontend (mounted last so /api and /ws win)
# ----------------------------------------------------------------------
def _mount_frontend() -> None:
    cfg = load_config()
    dist: Path = resolve_path(cfg.get("frontendDist", "Dashboard/dist"))
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="spa")
        print(f"[spa] serving {dist}")
    else:
        print(f"[spa] frontend build not found at {dist} (API-only mode)")


_mount_frontend()
