"""Ponte de score por arquivos — o Strategy Tester não executa WebRequest.

Protocolo (espelha o control channel de api/bridge.py):

  quan5_score_req.json  — escrito pelo EA:
      {"requestId": "<tick>-<seq>", "body": { ...ScoreRequest... }}
  quan5_score_res.json  — escrito aqui:
      {"requestId": "...", "httpStatus": 200, "payload": { ...ScoreResponse... }}
      {"requestId": "...", "httpStatus": 503, "detail": "model_not_loaded"}

O poller roda como task no lifespan da API (app.py), lê do files_dir ativo
(`activeSource` terminal/tester via ctx) e responde idempotentemente por
requestId: a mesma request nunca é processada duas vezes. Escritas são
atômicas (tmp + os.replace) dos dois lados; leituras toleram JSON
malformado (o par pode estar no meio de uma escrita).
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any, Callable

REQ_NAME = "quan5_score_req.json"
RES_NAME = "quan5_score_res.json"
MAX_REQ_BYTES = 256 * 1024


class ScoreBridge:
    """Processa requests de score deixados pelo EA e devolve a resposta."""

    def __init__(
        self,
        files_dir: Path,
        score_fn: Callable[[Any], Any] | None = None,
    ) -> None:
        self.files_dir = Path(files_dir)
        # None = lazy import de api.routes.ai.score (evita custo no import
        # do módulo e permite injetar um fake nos testes)
        self._score_fn = score_fn
        self._last_id = ""
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    def _resolve_score(self) -> Callable[[Any], Any]:
        if self._score_fn is None:
            from api.routes.ai import score as _score

            self._score_fn = _score
        return self._score_fn

    def _read_req(self, directory: Path) -> dict[str, Any] | None:
        try:
            raw = (directory / REQ_NAME).read_text(
                encoding="utf-8-sig", errors="replace"
            )
        except OSError:
            return None
        if not raw.strip() or len(raw) > MAX_REQ_BYTES:
            return None
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return None  # EA no meio da escrita: tenta de novo no próximo poll
        return data if isinstance(data, dict) else None

    def _write_res(self, directory: Path, request_id: str, status: int,
                   tail: str) -> None:
        """tail = '"payload":{...}' ou '"detail":"..."' (sem chaves externas)."""
        text = (
            '{"requestId":' + json.dumps(request_id, ensure_ascii=False)
            + ',"httpStatus":' + str(status)
            + "," + tail + "}"
        )
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / RES_NAME
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)

    def _evaluate(self, body: dict[str, Any]) -> tuple[int, str]:
        """Roda o score de verdade; devolve (httpStatus, tail do JSON)."""
        from fastapi import HTTPException

        from VisionMap.python.schemas import ScoreRequest

        try:
            request = ScoreRequest.model_validate(body)
        except Exception as exc:  # pydantic ValidationError (extra/typo)
            detail = json.dumps(f"bad_request: {exc}", ensure_ascii=False)
            return 400, '"detail":' + detail
        try:
            response = self._resolve_score()(request)
        except HTTPException as exc:
            detail = json.dumps(str(exc.detail), ensure_ascii=False)
            return int(exc.status_code), '"detail":' + detail
        except Exception as exc:  # erro inesperado não pode matar o poller
            detail = json.dumps(f"internal_error: {exc}", ensure_ascii=False)
            return 500, '"detail":' + detail
        # by_alias=True = mesma serialização do FastAPI; o EA faz parser
        # tolerante (FindJsonKey) e os campos de decisions[0] coincidem com
        # os top-level (top = decisions[0] na rota /ai/score).
        return 200, '"payload":' + response.model_dump_json(by_alias=True)

    # ------------------------------------------------------------------
    def poll_once(self, files_dir: Path | None = None,
                  source: str | None = None) -> bool:
        """Processa no máximo um request pendente. True = respondeu algo.

        files_dir sobrepõe o dir da construção (o app passa o dir ativo do
        ctx a cada poll para seguir trocas de `activeSource`). `source` é a
        proveniência do mesmo ctx: injetada no body para o scoreboard saber
        se a decisão vem do tester (lookahead) ou do terminal.
        """
        directory = Path(files_dir) if files_dir is not None else self.files_dir
        with self._lock:
            req = self._read_req(directory)
            if req is None:
                return False
            request_id = str(req.get("requestId") or "")
            if not request_id or request_id == self._last_id:
                return False  # sem id não há p/ quem responder; idem = reprocesso
            body = req.get("body")
            if isinstance(body, dict):
                if source is not None:
                    body = dict(body)
                    body.setdefault(
                        "source",
                        "tester" if str(source).strip().lower() == "tester" else "live",
                    )
                status, tail = self._evaluate(body)
            else:
                status, tail = 400, '"detail":"bad_request: body ausente"'
            self._write_res(directory, request_id, status, tail)
            self._last_id = request_id
            return True
