import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.a2a_messages import ClarificationAnswer, DocumentRequest, a2a_message

CONTRACT = Path(__file__).resolve().parents[2] / "contracts" / "a2a.schema.json"


def test_models_match_the_contract() -> None:
    schema = a2a_message.json_schema()
    if os.environ.get("UPDATE_CONTRACTS") == "1":
        CONTRACT.parent.mkdir(exist_ok=True)
        CONTRACT.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8", newline="\n")
    assert json.loads(CONTRACT.read_text(encoding="utf-8")) == schema, (
        "A2A messages changed: update both a2a_messages.py files, then run UPDATE_CONTRACTS=1 uv run pytest"
    )


def test_a_message_round_trips_as_json_by_its_type() -> None:
    sent = DocumentRequest(
        sent_at=datetime.now(UTC),
        case_id=14,
        request_id=3,
        doc_type="id_card",
        party="seller",
        reason="The photo is unreadable.",
    )

    received = a2a_message.validate_json(sent.model_dump_json())

    assert received == sent


ANSWER = {"type": "clarification_answer", "sent_at": "2026-12-05T10:00:00Z", "case_id": 1, "request_id": 2}


def test_an_answer_cites_an_upload_or_the_clients_confirmation() -> None:
    fact = a2a_message.validate_python({**ANSWER, "answer": "Yes", "source_document_ids": [7]})
    statement = a2a_message.validate_python({**ANSWER, "answer": "Yes", "client_confirmation_id": "adk-call-1"})

    assert isinstance(fact, ClarificationAnswer)
    assert isinstance(statement, ClarificationAnswer)


def test_an_answer_backed_by_nothing_is_refused() -> None:
    with pytest.raises(ValidationError, match="client_confirmation_id"):
        a2a_message.validate_python({**ANSWER, "answer": "Yes"})
