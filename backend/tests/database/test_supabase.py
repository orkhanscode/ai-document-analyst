import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, sentinel

import pytest


@pytest.fixture
def clients(monkeypatch):
    # Import configuration with placeholders so tests never need real secrets.
    for key, value in {
        "SUPABASE_URL": "https://example.supabase.co",
        "SUPABASE_ANON_KEY": "anon-test-key",
        "SUPABASE_SERVICE_ROLE_KEY": "service-test-key",
        "DATABASE_URL": "postgresql://test:test@localhost/test",
        "OPENAI_API_KEY": "test-key",
    }.items():
        monkeypatch.setenv(key, value)

    from app.database import supabase

    monkeypatch.setattr(
        supabase,
        "settings",
        SimpleNamespace(
            supabase_url="https://example.supabase.co",
            supabase_anon_key="anon-test-key",
            supabase_service_role_key="service-test-key",
        ),
    )
    monkeypatch.setattr(supabase, "_service_role_client", None)
    monkeypatch.setattr(supabase, "_service_role_lock", asyncio.Lock())
    return supabase


def test_concurrent_service_requests_share_one_privileged_client(clients, monkeypatch):
    async def create(*args, **kwargs):
        await asyncio.sleep(0)
        return sentinel.service_client

    factory = AsyncMock(side_effect=create)
    monkeypatch.setattr(clients, "acreate_client", factory)

    async def exercise():
        results = await asyncio.gather(
            *(clients.get_service_role_client() for _ in range(5))
        )
        assert all(result is sentinel.service_client for result in results)

    asyncio.run(exercise())
    factory.assert_awaited_once()
    assert factory.call_args.args == ("https://example.supabase.co", "service-test-key")
    options = factory.call_args.kwargs["options"]
    assert not options.auto_refresh_token
    assert not options.persist_session
    assert "Authorization" not in options.headers


def test_user_clients_keep_tokens_isolated(clients, monkeypatch):
    factory = AsyncMock(side_effect=[sentinel.user_a, sentinel.user_b])
    monkeypatch.setattr(clients, "acreate_client", factory)

    async def exercise():
        assert await clients.create_user_client("  user-a-token  ") is sentinel.user_a
        assert (
            await clients.create_user_client("bEaReR user-b-token") is sentinel.user_b
        )

    asyncio.run(exercise())
    first, second = factory.call_args_list
    assert first.args == second.args == ("https://example.supabase.co", "anon-test-key")
    options_a, options_b = first.kwargs["options"], second.kwargs["options"]
    assert options_a.headers["Authorization"] == "Bearer user-a-token"
    assert options_b.headers["Authorization"] == "Bearer user-b-token"
    assert options_a.headers is not options_b.headers
    assert not options_a.persist_session and not options_b.persist_session
    assert not options_a.auto_refresh_token and not options_b.auto_refresh_token
    assert clients._service_role_client is None


@pytest.mark.parametrize(
    "token",
    [
        "",
        " ",
        "Bearer",
        "Bearer ",
        "Basic token",
        "token with spaces",
        "token\r\nInjected: header",
    ],
)
def test_invalid_token_does_not_create_client(clients, monkeypatch, token):
    factory = AsyncMock()
    monkeypatch.setattr(clients, "acreate_client", factory)
    with pytest.raises(ValueError, match="access token"):
        asyncio.run(clients.create_user_client(token))
    factory.assert_not_awaited()


def test_failed_service_initialization_can_be_retried(clients, monkeypatch):
    factory = AsyncMock(
        side_effect=[RuntimeError("unavailable"), sentinel.service_client]
    )
    monkeypatch.setattr(clients, "acreate_client", factory)

    async def exercise():
        with pytest.raises(RuntimeError, match="unavailable"):
            await clients.get_service_role_client()
        assert clients._service_role_client is None
        assert await clients.get_service_role_client() is sentinel.service_client

    asyncio.run(exercise())
    assert factory.await_count == 2
