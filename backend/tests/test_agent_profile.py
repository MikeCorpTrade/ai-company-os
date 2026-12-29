"""Validation du profil dans le domaine, sans base (TS-028, CA2 et CA5 ; TASK-034)."""

from typing import Any

import pytest

from aicos.domain.agents import AgentLevel, InvalidAgentError
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.profile import validate_profile

VALID: dict[str, Any] = {
    "name": "Ada",
    "job_title": "COO",
    "level": "executive",
    "description": "Coordonne.",
}


def test_minimal_profile() -> None:
    profile = validate_profile(VALID)

    assert profile.level is AgentLevel.EXECUTIVE
    assert (profile.responsibilities, profile.objectives) == ([], [])
    assert profile.department is None
    assert profile.avatar is None
    assert profile.supervisor_id is None


def test_values_at_their_limits_are_accepted() -> None:
    validate_profile(
        {
            "name": "é" * 120,
            "job_title": "x" * 120,
            "department": "human-resources",
            "level": AgentLevel.LEAD,
            "description": "x" * 2000,
            "responsibilities": ["x" * 500] * 50,
            "objectives": ["x" * 500] * 50,
            "avatar": "avatars/coo_v2.png",
            "supervisor_id": uuid7(),
        }
    )


def test_surrounding_spaces_are_removed() -> None:
    profile = validate_profile({**VALID, "name": "  Ada\n", "objectives": [" livrer "]})

    assert (profile.name, profile.objectives) == ("Ada", ["livrer"])


@pytest.mark.parametrize("field", list(VALID))
def test_required_fields(field: str) -> None:
    for data in ({k: v for k, v in VALID.items() if k != field}, {**VALID, field: None}):
        with pytest.raises(InvalidAgentError) as exc_info:
            validate_profile(data)
        assert list(exc_info.value.errors) == [field]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", " \u00a0\t"),
        ("name", "x" * 121),
        ("name", "a\x00b"),
        ("name", "\ud800"),
        ("name", 42),
        ("job_title", " "),
        ("job_title", "x" * 121),
        ("department", ""),
        ("department", "Strategy"),
        ("department", "strategy\n"),
        ("department", "a" * 65),
        ("level", "boss"),
        ("description", "\n"),
        ("description", "x" * 2001),
        ("responsibilities", None),
        ("responsibilities", ["x"] * 51),
        ("objectives", "texte seul"),
        ("avatar", ""),
        ("avatar", "https://example.com/a.png"),
        ("avatar", "//example.com/a.png"),
        ("avatar", "/etc/passwd"),
        ("avatar", "avatars/../../secret"),
        ("avatar", "javascript:alert(1)"),
        ("avatar", "data:image/png;base64,AAAA"),
        ("avatar", "a" * 256),
        ("supervisor_id", "pas-un-uuid"),
    ],
)
def test_invalid_values(field: str, value: object) -> None:
    with pytest.raises(InvalidAgentError) as exc_info:
        validate_profile({**VALID, field: value})

    assert list(exc_info.value.errors) == [field]


@pytest.mark.parametrize("item", ["  ", "x" * 501])
def test_invalid_list_items_are_located(item: str) -> None:
    with pytest.raises(InvalidAgentError) as exc_info:
        validate_profile({**VALID, "objectives": ["ok", item]})

    assert list(exc_info.value.errors) == ["objectives.1"]


@pytest.mark.parametrize(
    ("field", "reason"),
    [
        ("model_config_id", "champ protégé"),
        ("active_instruction_version_id", "champ protégé"),
        ("status", "champ protégé"),
        ("version", "champ protégé"),
        ("id", "champ protégé"),
        ("permissions", "champ inconnu"),
        ("api_key", "champ inconnu"),
    ],
)
def test_fields_outside_the_profile_are_refused(field: str, reason: str) -> None:
    with pytest.raises(InvalidAgentError) as exc_info:
        validate_profile({**VALID, field: "x"})

    assert exc_info.value.errors == {field: reason}


def test_errors_never_repeat_the_received_value() -> None:
    with pytest.raises(InvalidAgentError) as exc_info:
        validate_profile({**VALID, "avatar": "https://user:motdepasse@example.com"})

    assert "motdepasse" not in str(exc_info.value)
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None
