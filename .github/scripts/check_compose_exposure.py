"""Refuse toute configuration Compose qui exposerait un service hors de la machine (TS-014, CA3).

Lit la configuration résolue par `docker compose config`, tous profils activés, pour
`compose.yaml` seul puis avec chaque surcharge `compose.*.yaml` du dépôt. Une nouvelle surcharge
est donc contrôlée sans rien ajouter ici.

    python3 .github/scripts/check_compose_exposure.py
"""

from __future__ import annotations

import ipaddress
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = "compose.yaml"


def combinations(root: Path) -> list[list[str]]:
    """`compose.yaml` seul, puis complété par chaque surcharge, puis par toutes."""
    overrides = sorted(
        path.name
        for pattern in ("compose.*.yaml", "compose.*.yml")
        for path in root.glob(pattern)
    )
    result = [[BASE], *([BASE, override] for override in overrides)]
    if len(overrides) > 1:
        result.append([BASE, *overrides])
    return result


def is_loopback(address: str) -> bool:
    try:
        return ipaddress.ip_address(address).is_loopback
    except ValueError:
        return False


def violations(config: dict[str, Any]) -> list[str]:
    """Problèmes d'une configuration résolue (`docker compose config --format json`)."""
    services = config.get("services")
    if not services:
        return ["aucun service dans la configuration résolue : contrôle impossible"]
    found = []
    for name, service in sorted(services.items()):
        if service.get("network_mode") == "host":
            found.append(f"{name} : network_mode: host expose tous ses ports")
        for port in service.get("ports") or []:
            address = port.get("host_ip", "")
            if not is_loopback(address):
                shown = address or "aucune adresse, donc toutes les interfaces"
                found.append(
                    f"{name} : port {port.get('published', '?')} publié sur {shown} ; "
                    "écrire 127.0.0.1:… ou [::1]:…"
                )
    return found


def resolve(files: list[str], root: Path) -> dict[str, Any]:
    arguments = [argument for file in files for argument in ("-f", file)]
    output = subprocess.run(
        ["docker", "compose", *arguments, "--profile", "*", "config", "--format", "json"],
        cwd=root,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    ).stdout
    config: dict[str, Any] = json.loads(output)
    return config


def main(root: Path = ROOT) -> int:
    failed = False
    for files in combinations(root):
        label = " + ".join(files)
        problems = violations(resolve(files, root))
        for problem in problems:
            print(f"::error::{label} : {problem}")
        if not problems:
            print(f"✅ {label} : ports publiés sur la boucle locale uniquement.")
        failed = failed or bool(problems)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
