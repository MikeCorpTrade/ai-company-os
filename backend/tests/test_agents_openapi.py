"""Schémas (TASK-038) et contrat OpenAPI (TASK-075) de l'API agents, sans base de données."""

from typing import Any

import pytest
from pydantic import TypeAdapter

from aicos.api import create_app
from aicos.api.errors import ApiError
from aicos.api.schemas import (
    AgentCreate,
    AgentRead,
    AgentUpdate,
    InstructionCreate,
    PermissionGrant,
)
from aicos.domain.agents import AgentProfile
from tests.api_client import api_settings

SPEC: dict[str, Any] = create_app(api_settings()).openapi()
SCHEMAS: dict[str, Any] = SPEC["components"]["schemas"]

PROFILE_FIELDS = {
    "name",
    "job_title",
    "department",
    "level",
    "description",
    "responsibilities",
    "objectives",
    "avatar",
    "supervisor_id",
}


_READ = {"200", "403", "404", "422", "500", "503"}
_WRITE = {"400", "403", "404", "413", "415", "422", "500", "503"}


def test_writable_fields_are_exactly_the_profile() -> None:
    assert set(AgentCreate.model_fields) == PROFILE_FIELDS
    assert set(AgentUpdate.model_fields) == PROFILE_FIELDS | {"expected_version"}


@pytest.mark.parametrize("field", sorted(PROFILE_FIELDS))
def test_update_applies_the_domain_rules(field: str) -> None:
    """Même type et mêmes contraintes que le profil : aucune règle recopiée ne peut diverger."""
    update, profile = AgentUpdate.model_fields[field], AgentProfile.model_fields[field]

    assert update.annotation == profile.annotation
    assert repr(update.metadata) == repr(profile.metadata)


def test_read_exposes_a_fixed_list_of_fields() -> None:
    """Un champ ajouté à ``AgentRecord`` ne devient pas public sans modifier ce test."""
    assert set(AgentRead.model_fields) == PROFILE_FIELDS | {
        "id",
        "model_config_id",
        "active_instruction_version_id",
        "external_budget_cents",
        "status",
        "version",
        "created_at",
        "updated_at",
        "deleted_at",
        "state",
        "disabled_at",
        "disabled_by",
        "disabled_reason",
        "deleted_by",
        "deleted_reason",
    }


@pytest.mark.parametrize(
    ("path", "method", "statuses"),
    [
        ("/agents", "post", {"201", "400", "403", "409", "413", "415", "422", "500", "503"}),
        ("/agents", "get", {"200", "403", "422", "500", "503"}),
        ("/agents/{agent_id}", "get", {"200", "403", "404", "422", "500", "503"}),
        (
            "/agents/{agent_id}",
            "patch",
            {"200", "400", "403", "404", "409", "413", "415", "422", "500", "503"},
        ),
        ("/agents/{agent_id}/instructions", "post", _WRITE | {"201"}),
        ("/agents/{agent_id}/instructions", "get", _READ),
        ("/agents/{agent_id}/instructions/compare", "get", _READ),
        ("/agents/{agent_id}/instructions/active", "put", _WRITE | {"200"}),
        ("/agents/{agent_id}/instructions/{version_id}", "get", _READ),
        ("/agents/{agent_id}/instructions/{version_id}/restore", "post", _WRITE | {"201"}),
        ("/agents/{agent_id}/disable", "post", _WRITE | {"200"}),
        ("/agents/{agent_id}/enable", "post", _WRITE | {"200"}),
        ("/agents/{agent_id}/delete", "post", _WRITE | {"200", "409"}),
        ("/capabilities", "get", {"200", "403", "422", "500", "503"}),
        ("/models", "get", {"200", "403", "422", "500", "503"}),
        ("/agents/{agent_id}/model", "get", _READ),
        ("/agents/{agent_id}/model", "put", _WRITE | {"200"}),
        ("/agents/{agent_id}/model/history", "get", _READ),
        ("/agents/{agent_id}/permissions", "get", _READ),
        ("/agents/{agent_id}/permissions", "post", _WRITE | {"201", "409"}),
        ("/agents/{agent_id}/permissions/check", "get", _READ),
        ("/agents/{agent_id}/permissions/{permission_id}/revoke", "post", _WRITE | {"200", "409"}),
        ("/tasks", "post", _WRITE - {"404"} | {"200", "201", "409"}),
    ],
)
def test_documented_statuses_and_errors(path: str, method: str, statuses: set[str]) -> None:
    responses = SPEC["paths"][path][method]["responses"]

    assert set(responses) == statuses
    for status, response in responses.items():
        if status.startswith("2"):
            continue
        content = response["content"]["application/json"]
        assert content["schema"] == {"$ref": "#/components/schemas/ApiError"}
        assert content["examples"]
        for code, example in content["examples"].items():
            assert ApiError.model_validate(example["value"]).code == code


def test_only_the_expected_operations_exist() -> None:
    operations = {(path, method) for path, item in SPEC["paths"].items() for method in item}

    assert operations == {
        ("/healthz", "get"),
        ("/agents", "get"),
        ("/agents", "post"),
        ("/agents/{agent_id}", "get"),
        ("/agents/{agent_id}", "patch"),
        # Pas de DELETE : la suppression est logique, avec motif et confirmation dans le corps.
        ("/agents/{agent_id}/disable", "post"),
        ("/agents/{agent_id}/enable", "post"),
        ("/agents/{agent_id}/delete", "post"),
        # Aucune modification ni suppression d'une version : elle est immuable.
        ("/agents/{agent_id}/instructions", "get"),
        ("/agents/{agent_id}/instructions", "post"),
        ("/agents/{agent_id}/instructions/compare", "get"),
        ("/agents/{agent_id}/instructions/active", "put"),
        ("/agents/{agent_id}/instructions/{version_id}", "get"),
        ("/agents/{agent_id}/instructions/{version_id}/restore", "post"),
        # Aucune modification ni suppression d'une permission : elle est révoquée.
        ("/capabilities", "get"),
        ("/agents/{agent_id}/permissions", "get"),
        ("/agents/{agent_id}/permissions", "post"),
        ("/agents/{agent_id}/permissions/check", "get"),
        ("/agents/{agent_id}/permissions/{permission_id}/revoke", "post"),
        # Le catalogue est en lecture seule : l'écrire relève d'US-030.
        ("/models", "get"),
        ("/agents/{agent_id}/model", "get"),
        ("/agents/{agent_id}/model", "put"),
        ("/agents/{agent_id}/model/history", "get"),
        ("/tasks", "post"),
    }


def test_default_fastapi_error_schema_is_gone() -> None:
    assert "HTTPValidationError" not in SCHEMAS
    assert "ValidationError" not in SCHEMAS


def test_request_schemas() -> None:
    create, update = SCHEMAS["AgentCreate"], SCHEMAS["AgentUpdate"]

    assert create["additionalProperties"] is False
    assert update["additionalProperties"] is False
    assert set(create["required"]) == {"name", "job_title", "level", "description"}
    assert update["required"] == ["expected_version"]
    assert create["properties"]["name"]["maxLength"] == 120
    assert create["properties"]["description"]["maxLength"] == 2000
    # Un champ omis n'a pas de valeur par défaut : la publier laisserait croire qu'il est effacé.
    assert not [name for name, field in update["properties"].items() if "default" in field]


def test_list_parameters() -> None:
    parameters = {item["name"] for item in SPEC["paths"]["/agents"]["get"]["parameters"]}

    assert parameters == {
        "state",
        "status",
        "department",
        "level",
        "supervisor_id",
        "search",
        "include_deleted",
        "limit",
        "cursor",
    }


@pytest.mark.parametrize("model", [AgentCreate, AgentUpdate, InstructionCreate, PermissionGrant])
def test_examples_are_valid(model: type) -> None:
    for example in SCHEMAS[model.__name__]["examples"]:
        TypeAdapter(model).validate_python(example)
