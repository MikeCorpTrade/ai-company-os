"""``aicos-audit-verify`` : contrôle de la chaîne d'audit, en lecture seule (TS-072).

Affiche la fin de chaîne (``numéro:hash``), à conserver hors de la base, puis à redonner avec
``--checkpoint`` : sans elle, la suppression des dernières lignes ne se voit pas.

Code de sortie : 0 chaîne intacte, 1 écart trouvé, 2 contrôle impossible.
"""

import argparse
import asyncio
import re
import sys

from sqlalchemy.exc import SQLAlchemyError

from aicos.config import Settings, get_settings
from aicos.db import create_engine
from aicos.governance.audit_chain import Checkpoint, Verification, verify


def parse_checkpoint(value: str) -> Checkpoint:
    match = re.fullmatch(r"(\d{1,18}):([0-9a-f]{64})", value.strip())
    if match is None:
        raise argparse.ArgumentTypeError("format attendu : numéro:hash (64 caractères)")
    return Checkpoint(int(match[1]), match[2])


async def check(settings: Settings, checkpoint: Checkpoint | None) -> Verification:
    engine = create_engine(settings.database_url.get_secret_value(), pooled=False)
    try:
        async with engine.connect() as connection:
            return await verify(connection, checkpoint)
    finally:
        await engine.dispose()


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="aicos-audit-verify", description="Contrôle la chaîne d'audit, sans rien modifier."
    )
    parser.add_argument(
        "--checkpoint", type=parse_checkpoint, help="fin de chaîne notée auparavant (numéro:hash)"
    )
    checkpoint: Checkpoint | None = parser.parse_args(arguments).checkpoint
    try:
        result = asyncio.run(check(get_settings(), checkpoint))
    except (SQLAlchemyError, OSError) as exc:
        code = getattr(getattr(exc, "orig", None), "sqlstate", None)
        print(f"Contrôle impossible ({type(exc).__name__}, SQLSTATE {code})", file=sys.stderr)
        return 2
    if result.problem is not None:
        print(f"Écart à la ligne {result.problem_seq} : {result.problem}", file=sys.stderr)
        print(f"Dernière ligne lue avant l'écart : {result.end}", file=sys.stderr)
        return 1
    print(f"Chaîne intacte, {result.end.seq} ligne(s).")
    if checkpoint is None:
        print("Sans --checkpoint, une suppression des dernières lignes ne serait pas vue.")
    print(f"À conserver hors de la base : {result.end}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
