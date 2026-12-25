"""Contrôle des licences des dépendances (TS-008).

Applique .github/license-policy.toml aux rapports produits par :
- pip-licenses (--format=json) pour le backend Python, comparé à backend/uv.lock ;
- `pnpm licenses list --json --recursive` pour Node, comparé à pnpm-lock.yaml.

La comparaison au lockfile garantit que chaque dépendance verrouillée a bien été contrôlée.
Bibliothèque standard uniquement. Code de sortie 1 si une dépendance est refusée.

Usage :
    check_licenses.py python <rapport-pip-licenses.json> <uv.lock>
    check_licenses.py node <rapport-pnpm-licenses.json> <pnpm-lock.yaml>
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

POLICY_PATH = Path(__file__).resolve().parent.parent / "license-policy.toml"
UNKNOWN = {"", "unknown", "none", "unlicensed", "see license", "other/proprietary license"}


@dataclass(frozen=True)
class Package:
    name: str
    version: str
    license: str


@dataclass(frozen=True)
class Policy:
    denied: list[re.Pattern[str]]
    lgpl: list[re.Pattern[str]]
    approved: frozenset[str]
    aliases: dict[str, str]
    lgpl_packages: list[str]
    overrides: dict[str, str]

    @classmethod
    def load(cls, path: Path = POLICY_PATH) -> Policy:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        return cls(
            denied=[re.compile(p, re.IGNORECASE) for p in data["denied_patterns"]],
            lgpl=[re.compile(p, re.IGNORECASE) for p in data["lgpl_patterns"]],
            approved=frozenset(data["approved"]),
            aliases=dict(data.get("aliases", {})),
            lgpl_packages=list(data.get("lgpl", {}).get("allowed_packages", [])),
            overrides={k: v["license"] for k, v in data.get("overrides", {}).items()},
        )


# ----------------------------------------------------------------------------- expressions

_TOKEN = re.compile(r"\(|\)|[^\s()]+")


def _tokens(expression: str) -> list[str]:
    return _TOKEN.findall(expression)


def _check_id(identifier: str, package: str, policy: Policy) -> str | None:
    """Renvoie None si l'identifiant est acceptable pour ce paquet, sinon la raison du refus."""
    identifier = policy.aliases.get(identifier, identifier)
    if any(p.search(identifier) for p in policy.lgpl):
        if any(fnmatch.fnmatchcase(package, pattern) for pattern in policy.lgpl_packages):
            return None
        return f"LGPL non autorisée pour ce paquet ({identifier}) : décision CEO requise"
    if any(p.search(identifier) for p in policy.denied):
        return f"licence refusée ({identifier})"
    if identifier in policy.approved:
        return None
    return f"licence non approuvée ({identifier}) : à ajouter à la politique après décision CEO"


class _Parser:
    """Évalue une expression SPDX (AND, OR, WITH, parenthèses). OR : une branche suffit."""

    def __init__(self, tokens: list[str], package: str, policy: Policy) -> None:
        self.tokens, self.pos, self.package, self.policy = tokens, 0, package, policy

    def _peek(self) -> str | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _next(self) -> str:
        token = self._peek()
        if token is None:
            raise ValueError("expression incomplète")
        self.pos += 1
        return token

    def parse(self) -> list[str]:
        errors = self._or()
        if self._peek() is not None:
            raise ValueError(f"jeton inattendu {self._peek()!r}")
        return errors

    def _or(self) -> list[str]:
        errors = self._and()
        while self._peek() is not None and self._peek().upper() == "OR":  # type: ignore[union-attr]
            self._next()
            other = self._and()
            errors = [] if not errors or not other else errors + other
        return errors

    def _and(self) -> list[str]:
        errors = self._atom()
        while self._peek() is not None and self._peek().upper() == "AND":  # type: ignore[union-attr]
            self._next()
            errors = errors + self._atom()
        return errors

    def _atom(self) -> list[str]:
        word = self._next()
        if word == "(":
            errors = self._or()
            if self._next() != ")":
                raise ValueError("parenthèse non fermée")
            return errors
        if word.upper() in {"AND", "OR", "WITH", ")"}:
            raise ValueError(f"jeton inattendu {word!r}")
        if self._peek() is not None and self._peek().upper() == "WITH":  # type: ignore[union-attr]
            self._next()
            word += f" WITH {self._next()}"  # identifiant avec exception SPDX
        reason = _check_id(word, self.package, self.policy)
        return [reason] if reason else []


def evaluate(package: Package, policy: Policy) -> list[str]:
    """Renvoie la liste des problèmes de licence d'un paquet (vide : accepté)."""
    declared = policy.overrides.get(f"{package.name}@{package.version}", package.license)
    declared = declared.strip()
    if declared.lower() in UNKNOWN:
        return [
            "licence inconnue : vérifier la licence réelle puis la déclarer dans "
            "[overrides] de .github/license-policy.toml (décision CEO)"
        ]
    if declared in policy.aliases:
        declared = policy.aliases[declared]
    # pip-licenses sépare plusieurs licences (classifiers) par « ; » : toutes doivent passer.
    errors: list[str] = []
    for part in (p.strip() for p in declared.split(";")):
        if not part:
            continue
        if part in policy.aliases or (" " in part and not re.search(r"\b(AND|OR|WITH)\b", part)):
            # libellé libre (« MIT License », « GNU General Public License v3 (GPLv3) »)
            reason = _check_id(part, package.name, policy)
            errors += [reason] if reason else []
            continue
        try:
            errors += _Parser(_tokens(part), package.name, policy).parse()
        except ValueError as error:
            errors.append(f"expression de licence illisible ({part!r}) : {error}")
    return errors


# ----------------------------------------------------------------------------- rapports


def _normalize_py(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def python_packages(report: list[dict[str, Any]]) -> list[Package]:
    return [Package(_normalize_py(p["Name"]), p["Version"], p.get("License", "")) for p in report]


def uv_lock_packages(lock_text: str) -> set[str]:
    """Paquets verrouillés par uv, hors projet local (source editable ou virtual)."""
    lock = tomllib.loads(lock_text)
    return {
        f"{_normalize_py(p['name'])}@{p['version']}"
        for p in lock.get("package", [])
        if not {"editable", "virtual"} & set(p.get("source", {}))
    }


def node_packages(report: dict[str, list[dict[str, Any]]]) -> list[Package]:
    packages = []
    for license_name, entries in report.items():
        for entry in entries:
            for version in entry.get("versions", []):
                packages.append(Package(entry["name"], version, entry.get("license", license_name)))
    return packages


_PNPM_KEY = re.compile(r"^  (?! )'?(.+?)'?:\s*$", re.MULTILINE)


def pnpm_lock_packages(lock_text: str) -> set[str]:
    """Clés « nom@version » de la section packages du lockfile du projet.

    Le fichier peut contenir deux documents YAML : le premier verrouille pnpm lui-même
    (packageManagerDependencies), le dernier les dépendances du projet.
    """
    document = re.split(r"^---\s*$", lock_text, flags=re.MULTILINE)[-1]
    match = re.search(r"^packages:\n(.*?)(?=^\S|\Z)", document, re.MULTILINE | re.DOTALL)
    if not match:
        return set()
    keys = set()
    for key in _PNPM_KEY.findall(match.group(1)):
        keys.add(key.split("(", 1)[0])  # retire un éventuel suffixe de peer dependencies
    return keys


# ----------------------------------------------------------------------------- contrôle


def check(packages: list[Package], locked: set[str], policy: Policy) -> list[str]:
    problems = []
    seen = set()
    for package in sorted(packages, key=lambda p: (p.name, p.version)):
        key = f"{package.name}@{package.version}"
        seen.add(key)
        for reason in evaluate(package, policy):
            problems.append(f"{key} [{package.license or 'Unknown'}] : {reason}")
    for key in sorted(locked - seen):
        problems.append(
            f"{key} : présent dans le lockfile mais absent du rapport de licences "
            "(dépendance non installée, donc non contrôlée)"
        )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("ecosystem", choices=["python", "node"])
    parser.add_argument("report", type=Path)
    parser.add_argument("lockfile", type=Path)
    parser.add_argument("--policy", type=Path, default=POLICY_PATH)
    args = parser.parse_args(argv)

    policy = Policy.load(args.policy)
    report = json.loads(args.report.read_text(encoding="utf-8"))
    lock_text = args.lockfile.read_text(encoding="utf-8")
    if args.ecosystem == "python":
        packages, locked = python_packages(report), uv_lock_packages(lock_text)
    else:
        packages, locked = node_packages(report), pnpm_lock_packages(lock_text)

    problems = check(packages, locked, policy)
    print(f"{args.ecosystem} : {len(packages)} dépendances contrôlées, {len(locked)} verrouillées.")
    exceptions = [
        p
        for p in packages
        if any(fnmatch.fnmatchcase(p.name, pat) for pat in policy.lgpl_packages)
        or f"{p.name}@{p.version}" in policy.overrides
    ]
    for package in exceptions:
        print(f"  exception de la politique : {package.name}@{package.version} [{package.license}]")
    if problems:
        print(f"\n{len(problems)} problème(s) de licence (politique : docs/licenses.md) :")
        for problem in problems:
            print(f"  ✗ {problem}")
            if "GITHUB_ACTIONS" in os.environ:
                print(f"::error title=Licence refusée::{problem}")
        return 1
    print("Toutes les licences sont conformes à la politique.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
