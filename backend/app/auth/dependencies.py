from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase import acreate_client
from supabase.lib.client_options import AsyncClientOptions
from supabase_auth.errors import AuthApiError

from app.config import settings

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: UUID
    email: str


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_access_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    if credentials is None:
        raise _unauthorized("Bearer token required")
    token = credentials.credentials.strip()
    if not token or any(character.isspace() for character in token):
        raise _unauthorized("Invalid bearer token")
    return token


async def get_current_user(
    access_token: Annotated[str, Depends(get_access_token)],
) -> CurrentUser:
    try:
        # Share one transport across SDK services and close it after verification.
        async with httpx.AsyncClient() as transport:
            client = await acreate_client(
                settings.supabase_url,
                settings.supabase_anon_key,
                options=AsyncClientOptions(
                    auto_refresh_token=False,
                    persist_session=False,
                    httpx_client=transport,
                ),
            )
            response = await client.auth.get_user(jwt=access_token)
    except AuthApiError as exc:
        if exc.status >= 500 or exc.status == 429:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service unavailable",
            ) from exc
        raise _unauthorized("Invalid or expired token") from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service unavailable",
        ) from exc

    if response is None or response.user is None or not response.user.email:
        raise _unauthorized("Invalid or expired token")
    try:
        user_id = UUID(str(response.user.id))
    except ValueError as exc:
        raise _unauthorized("Invalid or expired token") from exc
    return CurrentUser(id=user_id, email=response.user.email)
