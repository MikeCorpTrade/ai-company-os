"""Table ``workers`` : une ligne par démarrage du worker, avec son dernier heartbeat (ADR-0020)."""

from datetime import datetime, timedelta
from typing import cast
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ColumnElement,
    DateTime,
    Interval,
    Table,
    Uuid,
    column,
    exists,
    func,
    select,
    table,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from aicos.db import Base


class WorkerProcess(Base):
    __tablename__ = "workers"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Seuil déclaré par le worker lui-même : l'API n'a pas à connaître son réglage.
    offline_after: Mapped[timedelta] = mapped_column(Interval)

    __table_args__ = (
        CheckConstraint(
            text("offline_after > '00:00:00'::interval"), name="offline_after_positive"
        ),
    )


# Lecture seule : ``task_runs`` appartient à E4. L'importer ici créerait une boucle entre domaines.
runs = table("task_runs", column("agent_id", Uuid), column("worker_id", Uuid), column("status"))

workers = cast(Table, WorkerProcess.__table__)

# Instant à partir duquel un worker silencieux est considéré comme perdu.
heartbeat_deadline = workers.c.last_heartbeat_at + workers.c.offline_after


def any_worker_alive() -> ColumnElement[bool]:
    """Vrai si au moins un worker a émis un heartbeat récent, selon l'horloge de PostgreSQL.

    L'heure est celle de la requête : colonne et filtre d'une même lecture ne se contredisent pas.
    """
    return exists().where(heartbeat_deadline >= func.statement_timestamp())


def agent_worker_alive(agents: Table) -> ColumnElement[bool]:
    """Vrai si le worker de référence de l'agent est vivant (ADR-0020 §2) : celui qui tient son run
    en cours, sinon n'importe lequel."""
    holder = (
        select(heartbeat_deadline >= func.statement_timestamp())
        .where(
            runs.c.agent_id == agents.c.id,
            runs.c.status == "running",
            workers.c.id == runs.c.worker_id,
        )
        .correlate(agents)
        .scalar_subquery()
    )
    return func.coalesce(holder, any_worker_alive())
