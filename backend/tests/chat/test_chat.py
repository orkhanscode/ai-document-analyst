import asyncio
import json
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession


async def run_turn(session, thread_id, owner, incoming):
    from app.chat.orchestrator import run_turn as execute

    factory = MagicMock()
    factory.return_value.__aenter__.return_value = session
    return await execute(factory, thread_id, owner, incoming, lambda message: None)


@pytest.fixture
def chat(monkeypatch):
    for key, value in {
        "SUPABASE_URL": "https://example.supabase.co",
        "SUPABASE_ANON_KEY": "test",
        "SUPABASE_SERVICE_ROLE_KEY": "test",
        "DATABASE_URL": "postgresql://test:test@localhost/test",
        "OPENAI_API_KEY": "test",
    }.items():
        monkeypatch.setenv(key, value)
    from app.assistant.outputs import GroundedAnswer
    from app.chat import orchestrator
    from app.database import chats

    monkeypatch.setattr(
        orchestrator,
        "answer_question",
        AsyncMock(return_value=(GroundedAnswer(answer="Verified test response"), {})),
    )
    return chats


@pytest.fixture
def owner(chat):
    return chat.CurrentUser(uuid4(), "analyst@example.com")


@pytest.fixture
def session():
    session = MagicMock(spec=AsyncSession)
    session.scalars.return_value = MagicMock()
    session.scalars.return_value.all.return_value = []
    return session


@pytest.mark.parametrize("missing", [True, False])
def test_history_rejects_missing_and_foreign_threads_before_reading_messages(
    chat, owner, session, missing
):
    session.scalar.return_value = None if missing else SimpleNamespace(user_id=uuid4())
    with pytest.raises(HTTPException) as error:
        asyncio.run(chat.list_messages(session, uuid4(), owner.id, 200, 0))
    assert error.value.status_code == (404 if missing else 403)
    session.scalars.assert_not_awaited()


def test_thread_listing_filters_by_verified_owner(chat, owner, session):
    session.scalars.return_value = MagicMock()
    session.scalars.return_value.all.return_value = []
    assert asyncio.run(chat.list_threads(session, owner.id, 50, 0)) == []
    query = session.scalars.call_args.args[0]
    assert owner.id in query.compile().params.values()
    assert "chat_threads.user_id =" in str(query)


def test_new_turn_locks_thread_and_saves_both_messages(chat, owner, session):
    from app.chat.contracts import TextPart, UIMessage

    thread_id = uuid4()
    thread = SimpleNamespace(user_id=owner.id, title=None)
    session.scalar.side_effect = [thread, None, None]
    incoming = UIMessage(
        id="browser-generated-id",
        role="user",
        parts=[TextPart(text="Revenue question")],
    )
    reply = asyncio.run(run_turn(session, thread_id, owner, incoming))
    query = session.scalar.call_args_list[0].args[0]
    assert "FOR UPDATE" in str(query)
    saved = session.add_all.call_args.args[0]
    assert [message.role for message in saved] == ["user", "assistant"]
    assert [message.message_index for message in saved] == [0, 1]
    assert saved[0].message_metadata["client_message_id"] == incoming.id
    assert reply.id == str(saved[1].id)
    assert reply.parts[0].text == "Verified test response"
    assert thread.title == "Revenue question"
    session.begin.return_value.__aexit__.assert_awaited_once_with(None, None, None)


def test_retried_turn_does_not_duplicate_messages(chat, owner, session):
    from app.chat.contracts import TextPart, UIMessage

    thread_id = uuid4()
    reply_id = uuid4()
    session.scalar.side_effect = [
        SimpleNamespace(user_id=owner.id),
        SimpleNamespace(content="Question", message_index=4),
        SimpleNamespace(
            id=reply_id, role="assistant", content="Saved answer", message_metadata={}
        ),
    ]
    incoming = UIMessage(id="retry-id", role="user", parts=[TextPart(text="Question")])
    reply = asyncio.run(run_turn(session, thread_id, owner, incoming))
    assert reply.id == str(reply_id)
    session.add_all.assert_not_called()


def test_reused_id_with_different_text_is_conflict(chat, owner, session):
    from app.chat.contracts import TextPart, UIMessage

    session.scalar.side_effect = [
        SimpleNamespace(user_id=owner.id),
        SimpleNamespace(content="Original"),
    ]
    incoming = UIMessage(id="same-id", role="user", parts=[TextPart(text="Changed")])
    with pytest.raises(HTTPException) as error:
        asyncio.run(run_turn(session, uuid4(), owner, incoming))
    assert error.value.status_code == 409
    session.add_all.assert_not_called()


def test_foreign_thread_cannot_be_deleted(chat, owner, session):
    session.scalar.return_value = SimpleNamespace(user_id=uuid4())
    with pytest.raises(HTTPException) as error:
        asyncio.run(chat.delete_thread(session, uuid4(), owner.id))
    assert error.value.status_code == 403
    session.delete.assert_not_awaited()


@pytest.fixture
def api(chat, owner, session):
    from app.api.chat import router
    from app.auth.dependencies import get_current_user
    from app.database.session import get_session

    app = FastAPI()
    app.include_router(router)
    app.state.session_factory = MagicMock()
    app.state.turn_semaphore = asyncio.Semaphore(1)
    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield SimpleNamespace(client=client, app=app)


def test_create_thread_accepts_an_empty_request(api, chat, owner, monkeypatch):
    now = datetime.now(UTC)
    create = AsyncMock(
        return_value=SimpleNamespace(
            id=uuid4(), title=None, created_at=now, updated_at=now
        )
    )
    monkeypatch.setattr(chat, "create_thread", create)
    response = api.client.post("/chat/threads")
    assert response.status_code == 201
    assert response.json()["title"] is None


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/chat/threads"),
        ("POST", "/chat/threads"),
        ("GET", f"/chat/threads/{uuid4()}/messages"),
        ("DELETE", f"/chat/threads/{uuid4()}"),
        ("POST", "/chat/stream"),
    ],
)
def test_every_chat_endpoint_requires_authentication(api, method, path):
    api.app.dependency_overrides.clear()
    response = api.client.request(method, path)
    assert response.status_code == 401


def test_stream_matches_saved_text_and_protocol(api, chat, monkeypatch):
    from app.chat.contracts import TextPart, UIMessage

    text = "First line.\nSecond line with trailing space. "
    reply = UIMessage(id=str(uuid4()), role="assistant", parts=[TextPart(text=text)])
    import app.api.chat as routes
    from app.chat.streaming import stream_message

    monkeypatch.setattr(chat, "require_thread", AsyncMock())

    def fake_stream(*args):
        return stream_message(reply)

    monkeypatch.setattr(routes, "stream_turn", fake_stream)
    response = api.client.post(
        "/chat/stream",
        json={
            "threadId": str(uuid4()),
            "messages": [
                {
                    "id": "client-id",
                    "role": "user",
                    "parts": [{"type": "text", "text": "Question"}],
                }
            ],
        },
    )
    assert response.status_code == 200
    assert response.headers["x-vercel-ai-ui-message-stream"] == "v1"
    events = [
        line[6:] for line in response.text.splitlines() if line.startswith("data: ")
    ]
    assert events[-1] == "[DONE]"
    data = [json.loads(payload) for payload in events[:-1]]
    assert [part["type"] for part in data[:2]] == ["start", "text-start"]
    assert [part["type"] for part in data[-2:]] == ["text-end", "finish"]
    assert (
        "".join(part["delta"] for part in data if part["type"] == "text-delta") == text
    )


@pytest.mark.parametrize("role,text", [("assistant", "answer"), ("user", " ")])
def test_stream_rejects_invalid_final_message(api, chat, monkeypatch, role, text):
    append = AsyncMock()
    import app.api.chat as routes

    monkeypatch.setattr(routes, "stream_turn", append)
    response = api.client.post(
        "/chat/stream",
        json={
            "threadId": str(uuid4()),
            "messages": [
                {
                    "id": "client-id",
                    "role": role,
                    "parts": [{"type": "text", "text": text}],
                }
            ],
        },
    )
    assert response.status_code == 422
    append.assert_not_awaited()


def test_foreign_thread_cannot_receive_a_turn(chat, owner, session):
    from app.chat.contracts import TextPart, UIMessage

    session.scalar.return_value = SimpleNamespace(user_id=uuid4())
    incoming = UIMessage(id="client-id", role="user", parts=[TextPart(text="Question")])
    with pytest.raises(HTTPException) as error:
        asyncio.run(run_turn(session, uuid4(), owner, incoming))
    assert error.value.status_code == 403
    session.add_all.assert_not_called()
    assert session.scalar.await_count == 1


def test_failed_write_exits_transaction_with_error(chat, owner, session):
    from app.chat.contracts import TextPart, UIMessage

    session.scalar.side_effect = [
        SimpleNamespace(user_id=owner.id, title=None),
        None,
        None,
    ]
    session.flush.side_effect = RuntimeError("write failed")
    incoming = UIMessage(id="client-id", role="user", parts=[TextPart(text="Question")])
    with pytest.raises(RuntimeError, match="write failed"):
        asyncio.run(run_turn(session, uuid4(), owner, incoming))
    assert session.begin.return_value.__aexit__.call_args.args[0] is RuntimeError
