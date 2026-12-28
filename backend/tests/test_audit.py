"""Événements d'audit et leur sortie en logs JSON (TS-029, CA5)."""

import io
import json
import logging
from uuid import uuid4

import pytest

from aicos.governance.audit import (
    LOCAL_ACTOR,
    AuditEvent,
    AuditTarget,
    JsonLogAuditSink,
    field_changes,
)


def event(text: str = "COO") -> AuditEvent:
    return AuditEvent(
        actor=LOCAL_ACTOR,
        action="agent.updated",
        target=AuditTarget(type="agent", id=uuid4()),
        version=2,
        delta=field_changes(
            {"job_title": "CTO", "name": "Ada"}, {"job_title": text, "name": "Ada"}
        ),
    )


def test_event_is_one_json_line() -> None:
    stream = io.StringIO()
    recorded = event()

    JsonLogAuditSink(stream).record(recorded)

    assert stream.getvalue().count("\n") == 1
    line = json.loads(stream.getvalue())
    assert AuditEvent.model_validate(line) == recorded
    assert line["type"] == "audit"
    assert line["actor"] == "ceo-local"
    assert line["delta"] == {"job_title": {"before": "CTO", "after": "COO"}}


def test_untrusted_text_cannot_forge_a_line() -> None:
    stream = io.StringIO()
    hostile = 'x\r\n{"type": "audit"}\u2028\u0085\x1b[2J%s'

    JsonLogAuditSink(stream).record(event(hostile))

    written = stream.getvalue()
    assert len(written.splitlines()) == 1
    assert written.isascii()
    assert "\x1b" not in written
    assert json.loads(written)["delta"]["job_title"]["after"] == hostile


def test_several_sinks_and_global_logging_do_not_duplicate(
    caplog: pytest.LogCaptureFixture,
) -> None:
    first, second = io.StringIO(), io.StringIO()
    JsonLogAuditSink(first)

    with caplog.at_level(logging.DEBUG):
        JsonLogAuditSink(second).record(event())

    assert first.getvalue() == ""
    assert second.getvalue().count("\n") == 1
    assert caplog.records == []


def test_creation_delta_omits_empty_optionals() -> None:
    changes = field_changes(None, {"name": "Ada", "avatar": None})

    assert set(changes) == {"name"}
    assert changes["name"].before is None
