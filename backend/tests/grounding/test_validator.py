from types import SimpleNamespace
from uuid import uuid4

import pytest


@pytest.fixture
def grounding(monkeypatch):
    for key, value in {
        "SUPABASE_URL": "https://example.supabase.co",
        "SUPABASE_ANON_KEY": "test",
        "SUPABASE_SERVICE_ROLE_KEY": "test",
        "DATABASE_URL": "postgresql://test:test@localhost/test",
        "OPENAI_API_KEY": "test",
    }.items():
        monkeypatch.setenv(key, value)
    from app.assistant.outputs import GroundedAnswer
    from app.grounding import validator

    return validator, GroundedAnswer


@pytest.mark.parametrize(
    "fault", [None, "unknown", "excerpt", "blank", "marker", "duplicate"]
)
def test_evidence_contract(grounding, fault):
    validator, Answer = grounding
    chunk_id = uuid4()
    citations = [
        {
            "citation_index": 1,
            "chunk_id": chunk_id,
            "excerpt": "Revenue was 42 million.",
        }
    ]
    text = "Revenue was 42 million. [1]"
    evidence = {chunk_id: SimpleNamespace(text="Revenue was 42 million.")}
    if fault == "unknown":
        evidence = {}
    if fault == "excerpt":
        citations[0]["excerpt"] = "Revenue was 900 million."
    if fault == "blank":
        citations[0]["excerpt"] = " "
    if fault == "marker":
        text = "Revenue was 42 million. [2]"
    if fault == "duplicate":
        citations *= 2
    answer = Answer(answer=text, citations=citations)
    if fault:
        with pytest.raises(validator.GroundingError):
            validator.validate_citations(answer, evidence)
    else:
        validator.validate_citations(answer, evidence)


def test_refusal_cannot_smuggle_citations(grounding):
    validator, Answer = grounding
    with pytest.raises(validator.GroundingError):
        validator.validate_citations(
            Answer(answer="Not enough evidence. [1]", insufficient_evidence=True), {}
        )
