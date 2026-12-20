from datetime import datetime, timezone

import httpx
import pytest
from fastapi import HTTPException

from api.routes import history as history_route
from db.history_store import SupabaseHistoryStore

DEAL = {
    "time": 1766000000,
    "ticket": 123,
    "symbol": "XAUUSDc",
    "volume": 0.01,
    "profit": 12.5,
    "magic": 123456,
    "comment": "VISIONMAP",
    "price": 2651.23,
}


def _store(handler) -> SupabaseHistoryStore:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return SupabaseHistoryStore(
        url="https://example.supabase.co", key="test-key", client=client
    )


class _OfflineMT5:
    def __enter__(self):
        raise RuntimeError("mt5 offline")

    def __exit__(self, *args):
        return False


class _OnlineMT5:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def history_out_deals(self, magics, days):
        return [DEAL]


def test_store_upsert_and_read_use_rest_contract():
    calls = []

    def handler(request):
        calls.append(request)
        if request.method == "POST":
            assert request.url.path.endswith("/rest/v1/trade_history")
            assert request.headers["apikey"] == "test-key"
            assert request.headers["authorization"] == "Bearer test-key"
            assert request.headers["prefer"].startswith("resolution=merge-duplicates")
            return httpx.Response(201, json=[])
        assert request.method == "GET"
        assert request.headers["range"] == "0-9"
        assert request.url.params["time"].startswith("gte.")
        return httpx.Response(200, json=[DEAL])

    store = _store(handler)
    assert store.upsert_deals([DEAL]) == 1
    assert store.read_deals(30, limit=10) == [DEAL]
    assert [call.method for call in calls] == ["POST", "GET"]


def test_history_falls_back_to_supabase_when_mt5_offline(monkeypatch):
    def handler(request):
        assert request.method == "GET"
        return httpx.Response(200, json=[DEAL])

    monkeypatch.setattr(history_route, "MT5Client", _OfflineMT5)
    monkeypatch.setattr(history_route, "_store", lambda: _store(handler))
    monkeypatch.setattr(history_route, "_magics", lambda: (123456,))

    result = history_route.get_history(30, limit=5)

    assert result["source"] == "supabase"
    assert result["deals"] == [DEAL]
    assert result["total"] == 1


def test_history_upserts_deals_when_mt5_online(monkeypatch):
    posted = []

    def handler(request):
        assert request.method == "POST"
        posted.append(request.read())
        return httpx.Response(201, json=[])

    monkeypatch.setattr(history_route, "MT5Client", _OnlineMT5)
    monkeypatch.setattr(history_route, "_store", lambda: _store(handler))
    monkeypatch.setattr(history_route, "_magics", lambda: (123456,))

    result = history_route.get_history(30, limit=5)

    assert result["source"] == "mt5"
    assert result["deals"] == [DEAL]
    assert posted and b'"ticket":123' in posted[0]


def test_history_offline_with_supabase_error_returns_502(monkeypatch):
    def handler(request):
        return httpx.Response(500, json={"message": "boom"})

    monkeypatch.setattr(history_route, "MT5Client", _OfflineMT5)
    monkeypatch.setattr(history_route, "_store", lambda: _store(handler))
    monkeypatch.setattr(history_route, "_magics", lambda: (123456,))

    with pytest.raises(HTTPException) as exc:
        history_route.get_history(30, limit=5)

    assert exc.value.status_code == 502


def test_store_read_deals_accepts_explicit_since():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=[DEAL])

    store = _store(handler)

    assert store.read_deals(30, limit=10, since=111) == [DEAL]
    assert calls[0].url.params["time"] == "gte.111"


def test_history_today_filters_deals_before_midnight(monkeypatch):
    now = datetime.now(timezone.utc)
    midnight = int(
        now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    )
    old_deal = {**DEAL, "ticket": 1, "time": midnight - 1}
    today_deal = {**DEAL, "ticket": 2, "time": midnight + 1}

    class _TodayMT5(_OnlineMT5):
        def history_out_deals(self, magics, days):
            assert days == 1
            return [old_deal, today_deal]

    def handler(request):
        assert request.method == "POST"
        return httpx.Response(201, json=[])

    monkeypatch.setattr(history_route, "MT5Client", _TodayMT5)
    monkeypatch.setattr(history_route, "_store", lambda: _store(handler))
    monkeypatch.setattr(history_route, "_magics", lambda: (123456,))

    result = history_route.get_history(30, limit=5, period="today")

    assert result["period"] == "today"
    assert [deal["ticket"] for deal in result["deals"]] == [2]


def test_history_rejects_unknown_period():
    with pytest.raises(HTTPException) as exc:
        history_route.get_history(30, limit=5, period="week")

    assert exc.value.status_code == 400
