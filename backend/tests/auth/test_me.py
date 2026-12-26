from uuid import UUID

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def application(monkeypatch):
    for key, value in {
        "SUPABASE_URL": "https://example.supabase.co",
        "SUPABASE_ANON_KEY": "anon-test-key",
        "SUPABASE_SERVICE_ROLE_KEY": "service-test-key",
        "DATABASE_URL": "postgresql://test:test@localhost/test",
        "OPENAI_API_KEY": "test-key",
    }.items():
        monkeypatch.setenv(key, value)
    from app.main import app

    return app


def test_me_requires_authentication(application):
    with TestClient(application) as client:
        response = client.get("/me")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_me_returns_verified_identity(application):
    from app.auth.dependencies import CurrentUser, get_current_user

    user = CurrentUser(
        UUID("d6f00538-6f7e-4a21-8f29-e556b9b6ef25"), "analyst@example.com"
    )
    application.dependency_overrides[get_current_user] = lambda: user
    try:
        with TestClient(application) as client:
            response = client.get("/me")
        assert response.status_code == 200
        assert response.json() == {"id": str(user.id), "email": user.email}
    finally:
        application.dependency_overrides.pop(get_current_user)


def test_health_stays_public(application):
    with TestClient(application) as client:
        assert client.get("/health").json() == {"status": "ok"}
