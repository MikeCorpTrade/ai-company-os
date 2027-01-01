"""Logs techniques en JSON et identifiants de corrélation (TS-070, ADR-0021 §8).

Usage : ``logger.error("database.error", extra={"sqlstate": code})``. Le message est un code stable,
jamais une phrase ; les données passent par ``extra``. Rien de sensible ne sort par oubli :

- seuls les champs de ``_FIELDS`` sont écrits tels quels, tout autre champ est masqué ;
- une exception est réduite à son type et à ses emplacements dans le code, sans son message (celui
  d'une erreur SQL contient les paramètres de la requête) ;
- le texte d'une bibliothèque n'est pas repris, sauf celui d'uvicorn, dont les secrets sont masqués.

Le journal d'audit (``governance.audit``) est distinct : il a son propre format et sa propre sortie.
"""

import logging
import re
import sys
import threading
import traceback
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from types import TracebackType
from typing import Any, TextIO
from uuid import UUID

import structlog
from structlog.contextvars import bound_contextvars, get_contextvars
from structlog.typing import EventDict, WrappedLogger

MASK = "[masqué]"
_MAX_TEXT = 500
_MAX_FRAMES = 20

# Présents sur chaque ligne, ``null`` hors d'une requête ou d'un run.
_CONTEXT_FIELDS = ("correlation_id", "run_id", "agent_id")
# Champs autorisés dans ``extra``. Avant d'en ajouter un, vérifier qu'il ne peut contenir ni secret,
# ni instruction, ni texte saisi par un utilisateur.
_FIELDS = frozenset(
    {
        "agent_id",
        "attempts",
        "duration_ms",
        "error_code",
        "error_kind",
        "error_type",
        "input_tokens",
        "instruction_version_id",
        "method",
        "model",
        "output_tokens",
        "poll_interval_seconds",
        "provider",
        "route",
        "signal",
        "sqlstate",
        "status",
        "worker_id",
    }
)
_STANDARD_ATTRIBUTES = frozenset(vars(logging.makeLogRecord({}))) | {"message", "asctime"}

_URL_CREDENTIALS = re.compile(r"(?<=://)[^/\s]*@")
_TRACEBACK_PARTS = re.compile(r'(?m)^ +File ".*|^[\w.]+(?=:|$)')
_TOKENS = re.compile(r"\b(?:gh[oprsu]_|github_pat_|gsk_|sk-)[A-Za-z0-9_-]{10,}")
_CREDENTIALS = re.compile(
    r"(?i)((?:api[_-]?key|cl[ée] api|authorization|password|mot de passe|secret|token)"
    r"\s*[=:]\s*(?:bearer\s+)?|\bbearer\s+)"
    r"[^\s,;&]+"
)


@contextmanager
def correlation_context(
    correlation_id: UUID, *, run_id: UUID | None = None, agent_id: UUID | None = None
) -> Iterator[None]:
    """Rattache à cette corrélation les logs et l'audit émis dans le bloc.

    Le contexte suit les tâches asyncio et ``asyncio.to_thread``, pas un ``threading.Thread`` créé à
    la main : celui-ci doit ouvrir son propre bloc.
    """
    values = {"correlation_id": correlation_id, "run_id": run_id, "agent_id": agent_id}
    with bound_contextvars(**{key: str(value) for key, value in values.items() if value}):
        yield


def current_correlation_id() -> UUID | None:
    value = get_contextvars().get("correlation_id")
    return UUID(value) if value else None


def configure_logging(
    *,
    service: str,
    environment: str,
    level: str,
    stream: TextIO | None = None,
) -> None:
    """Remplace la journalisation du processus, erreurs non rattrapées comprises."""
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(json_formatter(service, environment))
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    sys.excepthook = _log_uncaught
    threading.excepthook = _log_uncaught_in_thread


def json_formatter(service: str, environment: str) -> logging.Formatter:
    def build(_logger: WrappedLogger, _method: str, event: EventDict) -> EventDict:
        entry = _entry(event["_record"], str(event["event"]), service, environment)
        # structlog a déjà retiré l'exception et les arguments de l'enregistrement.
        exc = (event.get("exc_info") or (None, None))[1]
        return {**entry, "exception": _exception(exc)} if exc is not None else entry

    return structlog.stdlib.ProcessorFormatter(
        processors=[
            build,
            # ASCII seul : aucun saut de ligne ni séquence de terminal dans la sortie.
            structlog.processors.JSONRenderer(ensure_ascii=True),
        ]
    )


def _entry(
    record: logging.LogRecord, text: str, service: str, environment: str
) -> dict[str, object]:
    context = get_contextvars()
    entry: dict[str, object] = {
        "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
        "level": record.levelname.lower(),
        "service": service,
        "environment": environment,
        "event": _event(record),
        "logger": record.name,
        **{key: context.get(key) for key in _CONTEXT_FIELDS},
    }
    if record.name.partition(".")[0] == "aicos":
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRIBUTES and not key.startswith("_"):
                entry[key] = _scalar(value) if key in _FIELDS else MASK
    elif entry["event"] == "uvicorn.message":
        entry["message"] = _redact(text)
    return entry


def _event(record: logging.LogRecord) -> str:
    root = record.name.partition(".")[0]
    if root == "aicos":
        # Le modèle seul, sans ses arguments : une donnée passée au message n'est pas écrite.
        return str(record.msg)
    return "uvicorn.message" if root == "uvicorn" else "library.message"


def _scalar(value: object) -> object:
    """Valeur simple et bornée ; d'un objet inattendu, seul le type sort."""
    if value is None or isinstance(value, bool | int | float):
        return value
    if isinstance(value, str | UUID):
        return str(value)[:_MAX_TEXT]
    return type(value).__name__


def _redact(text: str) -> str:
    if text.startswith("Traceback"):
        # Uvicorn transmet ainsi un échec du démarrage : types et emplacements seulement.
        text = "\n".join(match[0].strip() for match in _TRACEBACK_PARTS.finditer(text))
    return mask_secrets(text)[:_MAX_TEXT]


def mask_secrets(text: str) -> str:
    """Masque les secrets reconnaissables à leur forme ou à leur libellé. Filet de sécurité : un
    secret écrit sans libellé ni format connu n'est pas détecté."""
    text = _URL_CREDENTIALS.sub(f"{MASK}@", text)
    text = _CREDENTIALS.sub(rf"\g<1>{MASK}", text)
    return _TOKENS.sub(MASK, text)


def _exception(exc: BaseException) -> list[dict[str, object]]:
    """L'exception puis ses causes : type et emplacements, jamais le message ni les variables."""
    chain: list[dict[str, object]] = []
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        frames = traceback.extract_tb(current.__traceback__)[-_MAX_FRAMES:]
        chain.append(
            {
                "type": type(current).__name__,
                "frames": [f"{frame.filename}:{frame.lineno} {frame.name}" for frame in frames],
            }
        )
        current = current.__cause__ or (
            None if current.__suppress_context__ else current.__context__
        )
    return chain


_logger = logging.getLogger(__name__)


def _log_uncaught(
    kind: type[BaseException], exc: BaseException, trace: TracebackType | None
) -> None:
    if issubclass(kind, KeyboardInterrupt):
        sys.__excepthook__(kind, exc, trace)
        return
    _logger.critical("process.uncaught_exception", exc_info=(kind, exc, trace))


def _log_uncaught_in_thread(args: Any) -> None:
    if args.exc_value is not None and not issubclass(args.exc_type, SystemExit):
        _logger.critical(
            "thread.uncaught_exception",
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )
