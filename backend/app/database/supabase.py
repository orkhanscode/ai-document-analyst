import asyncio

from supabase import AsyncClient, acreate_client
from supabase.lib.client_options import AsyncClientOptions

from app.config import settings

_service_role_client: AsyncClient | None = None
_service_role_lock = asyncio.Lock()


def _normalize_access_token(access_token: str) -> str:
    """Accept a raw token or Bearer header without forwarding header whitespace."""
    parts = access_token.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    if len(parts) == 1 and parts[0].lower() != "bearer":
        return parts[0]
    raise ValueError("Expected an access token or a Bearer authorization header.")


def _server_client_options(access_token: str | None = None) -> AsyncClientOptions:
    return AsyncClientOptions(
        auto_refresh_token=False,
        persist_session=False,
        headers={"Authorization": f"Bearer {access_token}"} if access_token else {},
    )


async def get_service_role_client() -> AsyncClient:
    """Return a shared client that bypasses RLS (backend-only privileged access)."""
    global _service_role_client

    # Concurrent first requests must not each create a privileged client.
    async with _service_role_lock:
        if _service_role_client is None:
            _service_role_client = await acreate_client(
                settings.supabase_url,
                settings.supabase_service_role_key,
                options=_server_client_options(),
            )

    return _service_role_client


async def create_user_client(access_token: str) -> AsyncClient:
    """Return a request-scoped client that enforces RLS for the authenticated user."""
    return await acreate_client(
        settings.supabase_url,
        settings.supabase_anon_key,
        options=_server_client_options(
            access_token=_normalize_access_token(access_token),
        ),
    )
