from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import CurrentUser, get_current_user
from app.chat.contracts import StreamRequest, ThreadCreate, ThreadView, UIMessage
from app.chat.orchestrator import stream_turn
from app.database import chats
from app.database.models import DocumentChunk, DocumentTable, SourceDocument
from app.database.session import get_session

router = APIRouter(prefix="/chat", tags=["chat"])
UserDep = Annotated[CurrentUser, Depends(get_current_user)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]


@router.get("/threads", response_model=list[ThreadView])
async def threads(
    user: UserDep,
    session: SessionDep,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    return await chats.list_threads(session, user.id, limit, offset)


@router.post("/threads", response_model=ThreadView, status_code=201)
async def new_thread(
    user: UserDep, session: SessionDep, body: ThreadCreate | None = None
):
    return await chats.create_thread(session, user, body.title if body else None)


@router.get("/threads/{thread_id}/messages", response_model=list[UIMessage])
async def messages(
    thread_id: UUID,
    user: UserDep,
    session: SessionDep,
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    return await chats.list_messages(session, thread_id, user.id, limit, offset)


@router.delete("/threads/{thread_id}", status_code=204)
async def remove_thread(thread_id: UUID, user: UserDep, session: SessionDep):
    await chats.delete_thread(session, thread_id, user.id)
    return Response(status_code=204)


@router.post("/stream")
async def stream(
    body: StreamRequest, user: UserDep, session: SessionDep, request: Request
):
    await chats.require_thread(session, body.thread_id, user.id)
    await session.rollback()
    return StreamingResponse(
        stream_turn(
            request.app.state.session_factory,
            request.app.state.turn_semaphore,
            body.thread_id,
            user,
            body.messages[-1],
        ),
        media_type="text/event-stream",
        headers={
            "x-vercel-ai-ui-message-stream": "v1",
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/citations/{chunk_id}/context")
async def citation_context(chunk_id: UUID, user: UserDep, session: SessionDep):
    found = (
        await session.execute(
            select(DocumentChunk, SourceDocument)
            .join(SourceDocument, SourceDocument.id == DocumentChunk.source_document_id)
            .where(DocumentChunk.id == chunk_id)
        )
    ).first()
    if found is None:
        raise HTTPException(404, "Source passage not found")
    chunk, document = found
    neighbors = list(
        (
            await session.scalars(
                select(DocumentChunk)
                .where(
                    DocumentChunk.source_document_id == chunk.source_document_id,
                    DocumentChunk.chunk_index.between(
                        chunk.chunk_index - 1, chunk.chunk_index + 1
                    ),
                )
                .order_by(DocumentChunk.chunk_index)
            )
        ).all()
    )
    table = None
    if chunk.chunk_metadata.get("table_id"):
        table = await session.get(DocumentTable, UUID(chunk.chunk_metadata["table_id"]))
    return {
        "chunkId": str(chunk.id),
        "ticker": document.ticker,
        "form": document.form,
        "filingDate": document.filing_date.isoformat(),
        "fiscalYear": document.fiscal_year,
        "sourceUrl": document.source_url,
        "passages": [
            {
                "chunkId": str(item.id),
                "text": item.text,
                "anchor": item.id == chunk_id,
                "section": item.chunk_metadata.get("section"),
            }
            for item in neighbors
        ],
        "tableMarkdown": table.markdown if table else None,
    }
