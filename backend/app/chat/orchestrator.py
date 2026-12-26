import asyncio
import logging
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app.assistant.agent import answer_question
from app.assistant.outputs import GroundedAnswer
from app.chat.contracts import CitationPart, TextPart, UIMessage
from app.chat.streaming import event, stream_message
from app.config import settings
from app.database.chats import require_thread, to_ui_message
from app.database.models import ChatMessage, MessageCitation
from app.grounding.validator import GroundingError, citation_payload

logger = logging.getLogger(__name__)


async def run_turn(sessions, thread_id, user, incoming, status):
    async with sessions() as session, session.begin():
        thread = await require_thread(session, thread_id, user.id, lock=True)
        prior = await session.scalar(
            select(ChatMessage).where(
                ChatMessage.thread_id == thread_id,
                ChatMessage.role == "user",
                ChatMessage.message_metadata["client_message_id"].astext == incoming.id,
            )
        )
        if prior is not None:
            if prior.content != incoming.text:
                raise HTTPException(409, "Message ID already used with different text")
            reply = await session.scalar(
                select(ChatMessage).where(
                    ChatMessage.thread_id == thread_id,
                    ChatMessage.message_index == prior.message_index + 1,
                )
            )
            return to_ui_message(reply)
        stored = list(
            (
                await session.scalars(
                    select(ChatMessage)
                    .where(ChatMessage.thread_id == thread_id)
                    .order_by(ChatMessage.message_index.desc())
                    .limit(8)
                )
            ).all()
        )
        history = [
            {"role": item.role, "content": item.content[:1500]}
            for item in reversed(stored)
        ]
        if incoming.text.lower().strip(" !?.") in {
            "hi",
            "hello",
            "hey",
            "thanks",
            "thank you",
        }:
            answer = GroundedAnswer(
                answer="I can help research your available SEC filings. Ask about a company, reporting period, or financial topic, and I will look for citable evidence."
            )
            evidence = {}
        elif any(
            term in incoming.text.lower()
            for term in ("best stock", "stock picks", "should i buy", "should i sell")
        ):
            answer = GroundedAnswer(
                answer="I can explain what the filings report, but I cannot recommend stocks or trades."
            )
            evidence = {}
        else:
            answer, evidence = await answer_question(
                incoming.text, history, sessions, status
            )
        parts = [TextPart(text=answer.answer)]
        payloads = [
            citation_payload(citation, evidence[citation.chunk_id])
            for citation in answer.citations
        ]
        parts.extend(CitationPart(data=payload) for payload in payloads)
        next_index = stored[0].message_index + 1 if stored else 0
        reply_id = uuid4()
        reply = UIMessage(id=str(reply_id), role="assistant", parts=parts)
        session.add_all(
            [
                ChatMessage(
                    id=uuid4(),
                    thread_id=thread_id,
                    message_index=next_index,
                    role="user",
                    content=incoming.text,
                    message_metadata={"client_message_id": incoming.id},
                ),
                ChatMessage(
                    id=reply_id,
                    thread_id=thread_id,
                    message_index=next_index + 1,
                    role="assistant",
                    content=answer.answer,
                    message_metadata={
                        "parts": [part.model_dump(mode="json") for part in parts],
                        "insufficient_evidence": answer.insufficient_evidence,
                    },
                ),
            ]
        )
        await session.flush()
        for citation, payload in zip(answer.citations, payloads, strict=True):
            session.add(
                MessageCitation(
                    message_id=reply_id,
                    chunk_id=citation.chunk_id,
                    citation_index=citation.citation_index,
                    excerpt=citation.excerpt,
                    citation_metadata=payload,
                )
            )
        thread.title = thread.title or incoming.text[:80]
        thread.updated_at = datetime.now(UTC)
        await session.flush()
    return reply


async def stream_turn(sessions, semaphore, thread_id, user, incoming):
    queue = asyncio.Queue()

    async def work():
        async with asyncio.timeout(settings.agent_timeout_seconds), semaphore:
            return await run_turn(sessions, thread_id, user, incoming, queue.put_nowait)

    task = asyncio.create_task(work())
    try:
        yield event(
            {
                "type": "data-status",
                "data": {"message": "Analyzing your question…"},
                "transient": True,
            }
        )
        while not task.done():
            try:
                message = await asyncio.wait_for(queue.get(), timeout=0.5)
                yield event(
                    {
                        "type": "data-status",
                        "data": {"message": message},
                        "transient": True,
                    }
                )
            except TimeoutError:
                if not task.done():
                    yield ": keep-alive\n\n"
        reply = await task
        async for item in stream_message(reply):
            yield item
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001 - The SSE boundary must fail closed without exposing model output.
        logger.error("Assistant turn failed: %s", type(exc).__name__)
        message = "I could not complete a verified answer. Check the connected services or try a narrower question."
        if isinstance(exc, GroundingError):
            message = "I found passages but could not fully verify the answer. Try a narrower question."
        yield event({"type": "error", "errorText": message})
        yield "data: [DONE]\n\n"
    finally:
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
