"""Cohérence de la chaîne de migrations Alembic (sans base : l'aller-retour réel sur
PostgreSQL est exécuté par la CI, étape « Migrations Alembic »)."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND = Path(__file__).resolve().parents[1]


def _scripts() -> ScriptDirectory:
    return ScriptDirectory.from_config(Config(str(BACKEND / "alembic.ini")))


def test_single_head() -> None:
    assert len(_scripts().get_heads()) == 1


def test_every_revision_has_a_downgrade() -> None:
    for revision in _scripts().walk_revisions():
        module = revision.module
        assert callable(getattr(module, "downgrade", None)), revision.revision
        assert callable(getattr(module, "upgrade", None)), revision.revision


def test_alembic_ini_contains_no_database_url() -> None:
    content = (BACKEND / "alembic.ini").read_text(encoding="utf-8")

    assert "sqlalchemy.url" not in content
    assert "postgresql://" not in content
