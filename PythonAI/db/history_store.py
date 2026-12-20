"""Persistência do histórico de negociações no Supabase (PostgREST)."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

FIELDS = ("time", "ticket", "symbol", "volume", "profit", "magic", "comment", "price")
PAGE_SIZE = 1000
UPSERT_CHUNK = 500


class HistoryStoreError(RuntimeError):
    """Falha ao acessar a base de histórico."""


def _credentials() -> tuple[str, str] | None:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (
        os.getenv("SUPABASE_KEY")
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or ""
    ).strip()
    if not url or not key:
        return None
    return url, key


def is_configured() -> bool:
    return _credentials() is not None


def _deal_from_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "time": int(row.get("time", 0)),
        "ticket": int(row.get("ticket", 0)),
        "symbol": str(row.get("symbol") or ""),
        "volume": float(row.get("volume", 0.0)),
        "profit": float(row.get("profit", 0.0)),
        "magic": int(row.get("magic", 0)),
        "comment": str(row.get("comment") or ""),
        "price": float(row.get("price", 0.0)),
    }


class SupabaseHistoryStore:
    """Le e grava deals fechados via Data API do Supabase."""

    def __init__(
        self,
        *,
        url: str | None = None,
        key: str | None = None,
        table: str | None = None,
        client: httpx.Client | None = None,
        timeout: float = 10.0,
    ) -> None:
        env = _credentials() or ("", "")
        self.url = (url or env[0]).rstrip("/")
        self.key = key or env[1]
        self.table = table or os.getenv("SUPABASE_HISTORY_TABLE") or "trade_history"
        if not self.url or not self.key:
            raise HistoryStoreError("SUPABASE_URL e SUPABASE_KEY nao configurados")
        self._client = client or httpx.Client(timeout=timeout)
        self._owns_client = client is None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _headers(self, prefer: str | None = None) -> dict[str, str]:
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _endpoint(self) -> str:
        return f"{self.url}/rest/v1/{self.table}"

    def upsert_deals(self, deals: list[dict[str, Any]]) -> int:
        if not deals:
            return 0
        rows = [_deal_from_row(deal) for deal in deals]
        saved = 0
        for start in range(0, len(rows), UPSERT_CHUNK):
            chunk = rows[start : start + UPSERT_CHUNK]
            try:
                response = self._client.post(
                    self._endpoint(),
                    headers=self._headers("resolution=merge-duplicates,return=minimal"),
                    json=chunk,
                )
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise HistoryStoreError(
                    f"Supabase upsert HTTP {exc.response.status_code}"
                ) from exc
            except httpx.HTTPError as exc:
                raise HistoryStoreError("Supabase upsert indisponível") from exc
            saved += len(chunk)
        return saved

    def read_deals(
        self,
        days: int,
        limit: int = 10000,
        *,
        since: int | None = None,
    ) -> list[dict[str, Any]]:
        if limit <= 0:
            return []
        cutoff = since
        if cutoff is None:
            cutoff = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
        params = {
            "select": ",".join(FIELDS),
            "time": f"gte.{cutoff}",
            "order": "time.asc",
        }
        rows: list[dict[str, Any]] = []
        start = 0
        while len(rows) < limit:
            end = min(start + PAGE_SIZE - 1, limit - 1)
            headers = self._headers()
            headers["Range"] = f"{start}-{end}"
            try:
                response = self._client.get(
                    self._endpoint(), headers=headers, params=params
                )
                if response.status_code == 416:
                    break
                response.raise_for_status()
                page = response.json()
            except httpx.HTTPStatusError as exc:
                raise HistoryStoreError(
                    f"Supabase read HTTP {exc.response.status_code}"
                ) from exc
            except httpx.HTTPError as exc:
                raise HistoryStoreError("Supabase read indisponível") from exc
            if not isinstance(page, list) or not page:
                break
            rows.extend(_deal_from_row(row) for row in page)
            if len(page) < end - start + 1:
                break
            start = end + 1
        return rows[:limit]
