"""Clés des fournisseurs LLM, désignées par référence (TS-031, CA2).

La configuration ne contient que la référence (``groq``) ; la clé est lue dans l'environnement
(``AICOS_LLM_KEY_GROQ``) au moment de l'appel. Le préfixe imposé empêche une référence de
désigner un autre secret, comme l'URL de la base. US-030 ajoutera les clés chiffrées en base.
"""

import os
import re
from collections.abc import Callable

from pydantic import SecretStr

_PREFIX = "AICOS_LLM_KEY_"
_REFERENCE = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")

SecretReader = Callable[[str], SecretStr | None]


def check_reference(reference: str) -> str:
    if not _REFERENCE.fullmatch(reference):
        msg = "référence de clé invalide : minuscules, chiffres et tirets (ex. groq)"
        raise ValueError(msg)
    return reference


def read_environment_key(reference: str) -> SecretStr | None:
    """La clé, ou ``None`` si elle est absente ou vide."""
    name = _PREFIX + check_reference(reference).upper().replace("-", "_")
    value = os.environ.get(name, "").strip()
    return SecretStr(value) if value else None
