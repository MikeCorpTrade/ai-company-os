"""UUID v7 et énumérations des agents (TS-028, TASK-034)."""

import time
from uuid import RFC_4122

import pytest

from aicos.domain.agents.enums import AgentLevel, AgentStatus
from aicos.domain.agents.ids import uuid7


def test_uuid7_has_rfc_version_and_variant() -> None:
    for _ in range(1000):
        value = uuid7()
        assert value.version == 7
        assert value.variant == RFC_4122


def test_uuid7_starts_with_unix_milliseconds() -> None:
    before = time.time_ns() // 1_000_000
    timestamp = uuid7().int >> 80
    after = time.time_ns() // 1_000_000

    assert before <= timestamp <= after


def test_uuid7_sorts_by_millisecond(monkeypatch: pytest.MonkeyPatch) -> None:
    values = []
    for ms in range(1_700_000_000_000, 1_700_000_000_200):
        monkeypatch.setattr(time, "time_ns", lambda ms=ms: ms * 1_000_000)
        values.append(uuid7())

    assert values == sorted(values)


def test_uuid7_is_unique_within_a_millisecond(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(time, "time_ns", lambda: 1_700_000_000_000 * 1_000_000)

    assert len({uuid7() for _ in range(10_000)}) == 10_000


def test_enum_values() -> None:
    assert {level.value for level in AgentLevel} == {"executive", "lead", "specialist"}
    assert {status.value for status in AgentStatus} == {
        "idle",
        "thinking",
        "working",
        "waiting",
        "blocked",
        "error",
        "offline",
    }
