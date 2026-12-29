"""Tests du contrôle d'exposition Compose (TS-014), sans Docker."""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_compose_exposure as cce


def config(**service: Any) -> dict[str, Any]:
    return {"services": {"api": service}}


def port(**fields: Any) -> dict[str, Any]:
    return config(ports=[{"mode": "ingress", "target": 8000, "published": "8000", **fields}])


class Violations(unittest.TestCase):
    def test_loopback_or_unpublished_is_accepted(self) -> None:
        for accepted in (port(host_ip="127.0.0.1"), port(host_ip="::1"), config(), config(ports=None)):
            self.assertEqual(cce.violations(accepted), [])

    def test_missing_or_other_address_is_refused(self) -> None:
        for refused in (
            port(),
            port(host_ip=""),
            port(host_ip="0.0.0.0"),
            port(host_ip="::"),
            port(host_ip="192.168.1.10"),
            port(host_ip="localhost"),
        ):
            self.assertEqual(len(cce.violations(refused)), 1, refused)

    def test_one_bad_port_among_several_is_refused(self) -> None:
        ports = [{"host_ip": "127.0.0.1", "published": "1"}, {"published": "2"}]
        (problem,) = cce.violations(config(ports=ports))
        self.assertIn("port 2", problem)

    def test_host_network_is_refused(self) -> None:
        self.assertEqual(len(cce.violations(config(network_mode="host"))), 1)

    def test_empty_configuration_is_refused(self) -> None:
        for empty in ({}, {"services": {}}):
            self.assertEqual(len(cce.violations(empty)), 1)


class Combinations(unittest.TestCase):
    def test_every_override_is_covered(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "compose.yaml").touch()
            self.assertEqual(cce.combinations(root), [["compose.yaml"]])
            for name in ("compose.dev.yaml", "compose.vps.yml"):
                (root / name).touch()
            self.assertEqual(
                cce.combinations(root),
                [
                    ["compose.yaml"],
                    ["compose.yaml", "compose.dev.yaml"],
                    ["compose.yaml", "compose.vps.yml"],
                    ["compose.yaml", "compose.dev.yaml", "compose.vps.yml"],
                ],
            )


class Main(unittest.TestCase):
    def run_main(self, second: dict[str, Any]) -> tuple[int, str]:
        output = io.StringIO()
        with (
            mock.patch.object(cce, "combinations", return_value=[["a"], ["a", "b"]]),
            mock.patch.object(cce, "resolve", side_effect=[port(host_ip="127.0.0.1"), second]),
            contextlib.redirect_stdout(output),
        ):
            return cce.main(), output.getvalue()

    def test_success(self) -> None:
        self.assertEqual(self.run_main(port(host_ip="::1"))[0], 0)

    def test_one_bad_combination_fails(self) -> None:
        code, output = self.run_main(port())
        self.assertEqual(code, 1)
        self.assertIn("::error::a + b : api", output)


if __name__ == "__main__":
    unittest.main()
