from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import CurrentUser
from app.chat.contracts import TextPart, UIMessage
from app.database.models import ChatMessage, ChatThread, User


async def require_thread(
    session: AsyncSession, thread_id: UUID, user_id: UUID, *, lock: bool = False
) -> ChatThread:
    query = select(ChatThread).where(ChatThread.id == thread_id)
    if lock:
        query = query.with_for_update()
    thread = await session.scalar(query)
    if thread is None:
        raise HTTPException(404, "Conversation not found")
    if thread.user_id != user_id:
        raise HTTPException(403, "You do not have access to this conversation")
    return thread


async def create_thread(
    session: AsyncSession, user: CurrentUser, title: str | None
) -> ChatThread:
    async with session.begin():
        # Auth users may exist before their application profile is provisioned.
        await session.execute(
            insert(User)
            .values(id=user.id, email=user.email)
            .on_conflict_do_update(
                index_elements=[User.id],
                set_={"email": user.email},
            )
        )
        thread = ChatThread(user_id=user.id, title=title)
        session.add(thread)
        await session.flush()
    return thread


async def list_threads(
    session: AsyncSession, user_id: UUID, limit: int, offset: int
) -> list[ChatThread]:
    query = (
        select(ChatThread)
        .where(ChatThread.user_id == user_id)
        .order_by(
            ChatThread.updated_at.desc(),
            ChatThread.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(query)).all())


def to_ui_message(message: ChatMessage) -> UIMessage:
    return UIMessage(
        id=str(message.id),
        role=message.role,
        parts=message.message_metadata.get("parts") or [TextPart(text=message.content)],
    )


async def list_messages(
    session: AsyncSession, thread_id: UUID, user_id: UUID, limit: int, offset: int
) -> list[UIMessage]:
    await require_thread(session, thread_id, user_id)
    query = (
        select(ChatMessage)
        .where(ChatMessage.thread_id == thread_id)
        .order_by(
            ChatMessage.message_index,
        )
        .limit(limit)
        .offset(offset)
    )
    return [to_ui_message(message) for message in (await session.scalars(query)).all()]


async def delete_thread(session: AsyncSession, thread_id: UUID, user_id: UUID) -> None:
    async with session.begin():
        thread = await require_thread(session, thread_id, user_id, lock=True)
        await session.delete(thread)
