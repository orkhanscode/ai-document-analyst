from collections.abc import AsyncIterator

from fastapi import HTTPException, Request
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    try:
        async with request.app.state.session_factory() as session:
            yield session
    except SQLAlchemyError as exc:
        raise HTTPException(
            503, "Database unavailable; check configuration and migrations."
        ) from exc
