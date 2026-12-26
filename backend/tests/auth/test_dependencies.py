from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

import httpx
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from supabase_auth.errors import AuthApiError

USER_ID = "d6f00538-6f7e-4a21-8f29-e556b9b6ef25"


@pytest.fixture
def auth(monkeypatch):
    for key, value in {
        "SUPABASE_URL": "https://example.supabase.co",
        "SUPABASE_ANON_KEY": "anon-test-key",
        "SUPABASE_SERVICE_ROLE_KEY": "service-test-key",
        "DATABASE_URL": "postgresql://test:test@localhost/test",
        "OPENAI_API_KEY": "test-key",
    }.items():
        monkeypatch.setenv(key, value)

    from app.auth import dependencies

    monkeypatch.setattr(
        dependencies,
        "settings",
        SimpleNamespace(
            supabase_url="https://example.supabase.co",
            supabase_anon_key="anon-test-key",
        ),
    )
    verifier = AsyncMock(
        return_value=SimpleNamespace(
            user=SimpleNamespace(id=USER_ID, email="analyst@example.com"),
        )
    )
    factory = AsyncMock(
        return_value=SimpleNamespace(auth=SimpleNamespace(get_user=verifier))
    )
    monkeypatch.setattr(dependencies, "acreate_client", factory)
    app = FastAPI()
    current_user = Depends(dependencies.get_current_user)

    @app.get("/protected")
    async def protected(user=current_user):
        return {"id": str(user.id), "email": user.email}

    with TestClient(app) as client:
        yield SimpleNamespace(client=client, verifier=verifier, factory=factory)


@pytest.mark.parametrize(
    "header", [None, "", "Basic credentials", "Bearer", "Bearer ", "Bearer token extra"]
)
def test_missing_or_malformed_credentials_are_unauthorized(auth, header):
    headers = {} if header is None else {"Authorization": header}
    response = auth.client.get("/protected", headers=headers)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    auth.factory.assert_not_awaited()


def test_valid_token_returns_verified_user_and_closes_transport(auth):
    response = auth.client.get(
        "/protected", headers={"Authorization": "bEaReR valid-token"}
    )
    assert response.status_code == 200
    assert response.json() == {"id": str(UUID(USER_ID)), "email": "analyst@example.com"}
    auth.verifier.assert_awaited_once_with(jwt="valid-token")
    assert auth.factory.call_args.args == (
        "https://example.supabase.co",
        "anon-test-key",
    )
    options = auth.factory.call_args.kwargs["options"]
    assert not options.persist_session
    assert not options.auto_refresh_token
    assert options.httpx_client.is_closed


def test_invalid_or_expired_token_is_unauthorized(auth):
    auth.verifier.side_effect = AuthApiError("private upstream error", 401, None)
    response = auth.client.get(
        "/protected", headers={"Authorization": "Bearer expired-token"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired token"
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert auth.factory.call_args.kwargs["options"].httpx_client.is_closed


@pytest.mark.parametrize(
    "user",
    [
        None,
        SimpleNamespace(id=USER_ID, email=None),
        SimpleNamespace(id="invalid-id", email="analyst@example.com"),
    ],
)
def test_missing_or_invalid_user_is_unauthorized(auth, user):
    auth.verifier.return_value = SimpleNamespace(user=user)
    assert (
        auth.client.get(
            "/protected", headers={"Authorization": "Bearer token"}
        ).status_code
        == 401
    )


def test_missing_auth_response_is_unauthorized(auth):
    auth.verifier.return_value = None
    assert (
        auth.client.get(
            "/protected", headers={"Authorization": "Bearer token"}
        ).status_code
        == 401
    )


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectError("private connection details"),
        AuthApiError("upstream failure", 500, None),
        AuthApiError("rate limited", 429, None),
    ],
)
def test_auth_service_failure_is_not_reported_as_bad_credentials(auth, error):
    auth.verifier.side_effect = error
    response = auth.client.get("/protected", headers={"Authorization": "Bearer token"})
    assert response.status_code == 503
    assert response.json()["detail"] == "Authentication service unavailable"
    assert auth.factory.call_args.kwargs["options"].httpx_client.is_closed
