"""Tests du contrôle des licences (TS-008), sur la vraie politique du dépôt."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_licenses as cl

POLICY = cl.Policy.load()


def problems(license_: str, name: str = "pkg", version: str = "1.0.0") -> list[str]:
    return cl.evaluate(cl.Package(name, version, license_), POLICY)


class DeniedLicenses(unittest.TestCase):
    def test_gpl_family_is_denied_in_all_forms(self) -> None:
        for license_ in [
            "GPL-2.0",
            "GPL-3.0-only",
            "GPL-3.0-or-later",
            "GPL-2.0+",
            "AGPL-3.0-or-later",
            "AGPL-1.0-only",
            "SSPL-1.0",
            "BUSL-1.1",
            "GNU General Public License v3 (GPLv3)",
            "GNU Affero General Public License v3",
            "Server Side Public License",
            "CC-BY-NC-4.0",
            "GPL-2.0-only WITH Classpath-exception-2.0",
        ]:
            with self.subTest(license_=license_):
                self.assertTrue(problems(license_))

    def test_and_with_denied_license_fails(self) -> None:
        self.assertTrue(problems("MIT AND GPL-3.0-only"))

    def test_or_with_an_approved_alternative_passes(self) -> None:
        self.assertEqual(problems("(MIT OR GPL-3.0-or-later)"), [])

    def test_any_denied_classifier_fails(self) -> None:
        self.assertTrue(problems("MIT License; GNU General Public License v2 (GPLv2)"))


class LgplException(unittest.TestCase):
    def test_lgpl_refused_outside_the_allowlist(self) -> None:
        for license_ in ["LGPL-3.0-or-later", "GNU Lesser General Public License v3 (LGPLv3)"]:
            with self.subTest(license_=license_):
                self.assertIn("LGPL", problems(license_, name="some-lib")[0])

    def test_lgpl_accepted_for_sharp_libvips(self) -> None:
        self.assertEqual(problems("LGPL-3.0-or-later", name="@img/sharp-libvips-linux-x64"), [])
        self.assertEqual(problems("Apache-2.0 AND LGPL-3.0-or-later", "@img/sharp-win32-x64"), [])

    def test_allowlist_does_not_accept_gpl(self) -> None:
        self.assertTrue(problems("GPL-3.0-only", name="@img/sharp-libvips-linux-x64"))


class OtherCases(unittest.TestCase):
    def test_approved_and_aliases(self) -> None:
        for license_ in ["MIT", "Apache-2.0 OR BSD-2-Clause", "MIT; MIT License", "BSD License"]:
            with self.subTest(license_=license_):
                self.assertEqual(problems(license_), [])

    def test_unknown_license_fails_with_clear_message(self) -> None:
        for license_ in ["Unknown", "UNKNOWN", ""]:
            with self.subTest(license_=license_):
                self.assertIn("licence inconnue", problems(license_)[0])

    def test_override_declares_the_license(self) -> None:
        self.assertEqual(problems("Unknown", "@img/sharp-win32-ia32", "0.35.6"), [])
        self.assertTrue(problems("Unknown", "@img/sharp-win32-ia32", "9.9.9"))

    def test_unapproved_license_fails(self) -> None:
        self.assertIn("non approuvée", problems("WTFPL")[0])

    def test_malformed_expression_fails(self) -> None:
        self.assertIn("illisible", problems("(MIT OR")[0])


class Lockfiles(unittest.TestCase):
    def test_pnpm_lock_uses_the_project_document(self) -> None:
        lock = (
            "---\nlockfileVersion: '9.0'\n\npackages:\n\n  '@pnpm/exe@12.0.0':\n    x: 1\n\n"
            "---\nlockfileVersion: '9.0'\n\nimporters:\n\n  .: {}\n\npackages:\n\n"
            "  '@img/sharp@0.35.6':\n    resolution: {integrity: sha512-x}\n\n"
            "  next@16.5.3:\n    resolution: {integrity: sha512-y}\n\nsnapshots:\n\n"
            "  next@16.5.3(react@19.0.0):\n    dependencies: {}\n"
        )
        self.assertEqual(cl.pnpm_lock_packages(lock), {"@img/sharp@0.35.6", "next@16.5.3"})

    def test_uv_lock_skips_the_local_project(self) -> None:
        lock = (
            'version = 1\n[[package]]\nname = "aicos"\nversion = "0.1.0"\n'
            'source = { editable = "." }\n[[package]]\nname = "Typing_Extensions"\n'
            'version = "4.0.0"\nsource = { registry = "https://pypi.org/simple" }\n'
        )
        self.assertEqual(cl.uv_lock_packages(lock), {"typing-extensions@4.0.0"})

    def test_locked_but_unreported_dependency_fails(self) -> None:
        found = cl.check([cl.Package("a", "1", "MIT")], {"a@1", "b@2"}, POLICY)
        self.assertEqual(len(found), 1)
        self.assertIn("b@2", found[0])

    def test_main_exit_codes(self) -> None:
        env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, env, clear=True):
            report, lock = Path(tmp, "r.json"), Path(tmp, "uv.lock")
            lock.write_text('[[package]]\nname = "x"\nversion = "1"\nsource = { registry = "r" }\n')
            report.write_text(json.dumps([{"Name": "x", "Version": "1", "License": "MIT"}]))
            self.assertEqual(cl.main(["python", str(report), str(lock)]), 0)
            report.write_text(json.dumps([{"Name": "x", "Version": "1", "License": "GPL-3.0"}]))
            self.assertEqual(cl.main(["python", str(report), str(lock)]), 1)


if __name__ == "__main__":
    unittest.main()
