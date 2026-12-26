import asyncio
import json
from collections.abc import AsyncIterator

from app.chat.contracts import CitationPart, TextPart, UIMessage


def event(payload: dict) -> str:
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"


async def stream_message(message: UIMessage) -> AsyncIterator[str]:
    yield event({"type": "start", "messageId": message.id})
    yield event({"type": "text-start", "id": message.id})
    text = "\n".join(part.text for part in message.parts if isinstance(part, TextPart))
    # Preserve exact whitespace so the streamed answer equals the saved answer.
    for offset in range(0, len(text), 24):
        yield event(
            {
                "type": "text-delta",
                "id": message.id,
                "delta": text[offset : offset + 24],
            }
        )
        await asyncio.sleep(0.01)
    yield event({"type": "text-end", "id": message.id})
    for part in message.parts:
        if isinstance(part, CitationPart):
            yield event(part.model_dump(mode="json"))
    yield event({"type": "finish", "finishReason": "stop"})
    yield "data: [DONE]\n\n"
