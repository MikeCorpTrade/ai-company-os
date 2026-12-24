"""Tests for notion_sync.py. Standard library only; the Notion API is mocked.

Run: python3 -m unittest discover -s .github/scripts -p "test_*.py"
Twin copy in the other repository: keep both byte-identical (see notion_sync.py).

Most tests run on fixtures/notion_rows.json: production-shaped rows (real page IDs, titles,
numeric IDs, statuses and relations of both projects). Synthetic rows (page()) cover edge cases.
"""

from __future__ import annotations

import copy
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from email.message import Message
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import notion_sync as ns  # noqa: E402

with open(os.path.join(HERE, "fixtures", "notion_rows.json"), encoding="utf-8") as _handle:
    FIX: dict[str, Any] = json.load(_handle)

DS: dict[str, str] = FIX["data_sources"]
AI_PROJECT = FIX["projects"]["ai-company-os"]
WQ_PROJECT = FIX["projects"]["wealth-quest"]
OPTIONS: dict[str, list[str]] = FIX["status_options"]


def env_for(project: str) -> dict[str, str]:
    return {
        "NOTION_API_KEY": "test-token",
        "NOTION_PROJECT_PAGE_ID": project,
        "NOTION_USER_STORIES_DATA_SOURCE_ID": DS["US"],
        "NOTION_TECH_STORIES_DATA_SOURCE_ID": DS["TS"],
        "NOTION_BUGS_DATA_SOURCE_ID": DS["BUG"],
        "NOTION_TASKS_DATA_SOURCE_ID": DS["TASK"],
    }


AI_ENV = env_for(AI_PROJECT)
WQ_ENV = env_for(WQ_PROJECT)
ENV = AI_ENV

# Real page IDs (fixtures).
TS001 = "43738647-d9d5-81fa-ae4c-e718f1d3871d"
TASK001, TASK002, TASK003 = (
    "43738647-d9d5-81c2-b318-d2fdee56ac72",
    "43738647-d9d5-81aa-8a97-d5c772e5a11c",
    "43738647-d9d5-8199-b7be-df1cb480d08a",
)
US020 = "43738647-d9d5-817a-8d24-db26dc82251a"
TASK017, TASK018 = "43738647-d9d5-8149-8659-c8aaa5a40fb0", "43738647-d9d5-8101-958e-f0b6dd0abaae"
TS075 = "43a38647-d9d5-81e2-9ed8-dc893ed68b61"
TASKS_075 = {
    "TASK-039": "43a38647-d9d5-81ad-bce0-f10e11b11fa7",
    "TASK-040": "43a38647-d9d5-8164-85f3-efa680f29fb1",
    "TASK-041": "43a38647-d9d5-81e7-9836-fde87345866b",
    "TASK-042": "43a38647-d9d5-81e3-8f9a-e56bda58009e",
    "TASK-043": "43a38647-d9d5-810d-82d8-cb5bced19a09",
}
US034 = "43738647-d9d5-81db-8014-cba367da88ae"
TS074 = "43838647-d9d5-8186-9b74-ed772115ff99"
BUG001 = "43738647-d9d5-81b4-a2d1-df911b199466"
TASK031 = "43738647-d9d5-8157-a17f-e13919166b8b"
TS077 = "43a38647-d9d5-81cd-836f-df7b14308705"


def norm(page_id: str) -> str:
    return page_id.replace("-", "").lower()


def rich(value: str) -> list[dict[str, Any]]:
    return [{"type": "text", "text": {"content": value, "link": None}, "plain_text": value}] if value else []


def fixture_rows(backfill: bool = True, pre_canonical_titles: bool = False) -> list[dict[str, Any]]:
    """The production rows; with backfill, each record gets its expected Canonical ID."""
    rows = copy.deepcopy(FIX["rows"])
    for row in rows:
        if backfill and row["id"] in FIX["canonical_backfill"]:
            row["properties"]["Canonical ID"]["rich_text"] = rich(FIX["canonical_backfill"][row["id"]])
        if pre_canonical_titles and row["id"] in FIX["pre_canonical_titles"]:
            row["properties"]["Name"]["title"] = rich(FIX["pre_canonical_titles"][row["id"]])
    return rows


def page(page_id: str, canonical: str, status: str | None = None, project: str = AI_PROJECT,
         kind: str | None = None, title: str | None = None, **relations: list[str]) -> dict[str, Any]:
    """A synthetic row with the production shape."""
    kind = kind or ns.kind_of(canonical)
    status = status if status is not None else OPTIONS[kind][0]
    props: dict[str, Any] = {
        "Name": {"type": "title", "title": rich(title if title is not None else f"{canonical} — x")},
        "Canonical ID": {"type": "rich_text", "rich_text": rich(canonical)},
        "Project": {"type": "relation", "relation": [{"id": project}], "has_more": False},
        "Pull Request": {"type": "url", "url": None},
        "Git Branch": {"type": "rich_text", "rich_text": []},
        "Status": {"type": "status", "status": {"name": status}},
    }
    for name, ids in relations.items():
        props[name.replace("_", " ")] = {"type": "relation", "relation": [{"id": i} for i in ids]}
    return {"object": "page", "id": page_id, "archived": False, "in_trash": False,
            "parent": {"type": "data_source_id", "data_source_id": DS[kind]}, "properties": props}


def event(title: str = "feat: x (TS-075)", branch: str = "feature/TS-075_x", body: str = "",
          base: str = "develop", draft: bool = False, merged: bool = False) -> dict[str, Any]:
    return {
        "pull_request": {
            "number": 7,
            "title": title,
            "body": body,
            "draft": draft,
            "merged": merged,
            "html_url": "https://github.com/o/r/pull/7",
            "base": {"ref": base},
            "head": {"ref": branch},
        }
    }


def for_id(identifier: str, **kwargs: Any) -> dict[str, Any]:
    return event(title=f"feat: x ({identifier})", branch=f"feature/{identifier}_x", **kwargs)


class FakeResponse:
    def __init__(self, payload: dict[str, Any] | bytes) -> None:
        self._data = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def read(self) -> bytes:
        return self._data


class FakeNotion:
    """In-memory Notion: evaluates the filters the script sends, rejects unknown status options
    (as Notion does) and applies PATCHes to its rows."""

    def __init__(self, rows: list[dict[str, Any]] | None = None, failures: list[Exception] | None = None,
                 raw_bodies: list[bytes] | None = None) -> None:
        self.rows = rows if rows is not None else []
        self.leaks: dict[str, list[dict[str, Any]]] = {}  # extra rows returned by a data source
        self.failures = list(failures or [])
        self.raw_bodies = list(raw_bodies or [])
        self.patches: list[tuple[str, dict[str, Any]]] = []
        self.filters: list[dict[str, Any]] = []
        self.calls = 0

    def find(self, page_id: str) -> dict[str, Any] | None:
        for row in self.rows:
            if norm(row["id"]) == norm(page_id):
                return row
        return None

    def __call__(self, request: Any, timeout: float) -> FakeResponse:
        self.calls += 1
        assert request.full_url.startswith(ns.API)
        assert request.get_header("Authorization") == "Bearer test-token"
        if self.failures:
            raise self.failures.pop(0)
        if self.raw_bodies:
            return FakeResponse(self.raw_bodies.pop(0))
        path = request.full_url[len(ns.API):]
        body = json.loads(request.data.decode("utf-8")) if request.data else {}
        if request.get_method() == "PATCH":
            return self.patch(path.rsplit("/", 1)[-1], body["properties"])
        if request.get_method() == "GET":
            row = self.find(path.rsplit("/", 1)[-1])
            if row is None:
                raise http_error(404)
            return FakeResponse(row)
        source = path.split("/")[2]
        self.filters.append(body["filter"])
        rows = [r for r in self.rows if norm(r["parent"]["data_source_id"]) == norm(source)]
        rows = [r for r in rows if matches(r, body["filter"])] + self.leaks.get(source, [])
        return FakeResponse({"results": rows, "has_more": False, "next_cursor": None})

    def patch(self, page_id: str, properties: dict[str, Any]) -> FakeResponse:
        row = self.find(page_id)
        if row is None:
            raise http_error(404)
        if "Status" in properties:
            kind = next(k for k, v in DS.items() if norm(v) == norm(row["parent"]["data_source_id"]))
            if properties["Status"]["status"]["name"] not in OPTIONS[kind]:
                raise http_error(400, error_code="validation_error")
            row["properties"]["Status"] = {"type": "status", **properties["Status"]}
        if "Pull Request" in properties:
            row["properties"]["Pull Request"] = {"type": "url", **properties["Pull Request"]}
        if "Git Branch" in properties:
            row["properties"]["Git Branch"] = {"type": "rich_text", **properties["Git Branch"]}
        self.patches.append((norm(page_id), properties))
        return FakeResponse(row)

    def patched(self) -> set[str]:
        return {page_id for page_id, _ in self.patches}


def matches(row: dict[str, Any], flt: dict[str, Any]) -> bool:
    if "and" in flt:
        return all(matches(row, f) for f in flt["and"])
    prop = row["properties"].get(flt["property"]) or {}
    if "rich_text" in flt:  # Notion's equals is not relied on for case: the script re-checks
        return ns._text(prop, "rich_text").casefold() == flt["rich_text"]["equals"].casefold()
    if "relation" in flt:
        wanted = norm(flt["relation"]["contains"])
        return any(norm(item["id"]) == wanted for item in prop.get("relation") or [])
    raise AssertionError(f"unexpected filter {flt}")


class _Wrapped:
    """A FakeNotion whose transport is replaced (rows and patches stay on the wrapped fake)."""

    def __init__(self, fake: FakeNotion, transport: Any) -> None:
        self.fake, self.transport = fake, transport

    def __call__(self, request: Any, timeout: float) -> FakeResponse:
        return self.transport(request, timeout)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.fake, name)


def status_of(fake: FakeNotion, page_id: str) -> str:
    row = fake.find(page_id)
    assert row is not None
    return row["properties"]["Status"]["status"]["name"]


def set_status(fake: FakeNotion, page_id: str, status: str) -> None:
    row = fake.find(page_id)
    assert row is not None
    row["properties"]["Status"] = {"type": "status", "status": {"name": status}}


class FakeGitHub:
    """Path-based GitHub API stand-in."""

    def __init__(self, routes: dict[str, Any]) -> None:
        self.routes = routes
        self.paths: list[str] = []

    def __call__(self, path: str) -> Any:
        self.paths.append(path)
        for prefix, value in self.routes.items():
            if path.split("?")[0] == prefix:
                if isinstance(value, Exception):
                    raise value
                return value
        raise AssertionError(f"unexpected GitHub call {path}")


def http_error(status: int, retry_after: str | None = None,
               error_code: str = "rate_limited") -> urllib.error.HTTPError:
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    body = io.BytesIO(json.dumps({"code": error_code, "message": "secret page text"}).encode())
    return urllib.error.HTTPError(ns.API, status, "err", headers, body)


def run_sync(fake: FakeNotion, evt: dict[str, Any], action: str = "opened",
             env: dict[str, str] | None = None) -> ns.Report:
    config = ns.Config.from_env(env or ENV)
    client = ns.NotionClient(config, transport=fake, sleep=lambda _s: None)
    with redirect_stdout(io.StringIO()):
        return ns.sync(evt, action, config, client)


# --------------------------------------------------------------------------- pure rules


class ExtractIdsTest(unittest.TestCase):
    def test_title_branch_and_notion_lines(self) -> None:
        ids = ns.extract_ids("feat: login (US-001)", "feature/TS-005_ci-backend",
                             "Intro mentions BUG-009 in passing\nNotion: BUG-003, us-002\n- **Notion:** TS-010")
        self.assertEqual(ids, ["BUG-003", "TS-005", "TS-010", "US-001", "US-002"])

    def test_free_text_and_loose_patterns_are_ignored(self) -> None:
        self.assertEqual(ns.extract_ids("fix: B18 crash (T6.8)", "fix/b18-crash", "follow-up of TS-001"), [])

    def test_task_ids(self) -> None:
        self.assertEqual(ns.extract_ids("feat: x (TASK-042)", "feature/TASK-042_x", ""), ["TASK-042"])
        self.assertEqual(ns.extract_ids("TASK-0420 XTASK-001", "", ""), [])

    def test_boundaries(self) -> None:
        self.assertEqual(ns.extract_ids("XTS-001 TS-0012", "", ""), [])
        self.assertEqual(ns.extract_ids("", "chore/TS-001_notion", ""), ["TS-001"])


class StatusContractTest(unittest.TestCase):
    """The code's contract equals the production schema captured in the fixtures."""

    def test_options_and_terminal_groups_match_notion(self) -> None:
        for kind, contract in ns.STATUS_CONTRACTS.items():
            self.assertEqual(list(contract.options), OPTIONS[kind], kind)
            self.assertEqual(contract.terminal, frozenset(FIX["status_complete_group"][kind]), kind)
            self.assertIn(contract.done, contract.terminal, kind)
            self.assertIn(contract.rollback, contract.options, kind)
            self.assertNotIn(contract.rollback, contract.terminal, kind)

    def test_exact_terminal_sets(self) -> None:
        self.assertEqual(ns.STATUS_CONTRACTS["US"].terminal, {"Done", "Cancelled"})
        self.assertEqual(ns.STATUS_CONTRACTS["TS"].terminal, {"Done", "Cancelled"})
        self.assertEqual(ns.STATUS_CONTRACTS["TASK"].terminal, {"Done"})
        self.assertEqual(ns.STATUS_CONTRACTS["BUG"].terminal, {"Resolved", "Closed", "Won\u2019t Fix"})
        self.assertEqual(ns.STATUS_CONTRACTS["BUG"].done, "Closed")

    def test_blocked_and_in_review_are_not_terminal(self) -> None:
        for kind in ("US", "TS", "TASK"):
            self.assertFalse(ns.is_terminal(kind, "Blocked"))
            self.assertFalse(ns.is_terminal(kind, "In Review"))
        self.assertFalse(ns.is_terminal("BUG", "In Review"))
        self.assertFalse(ns.is_terminal("TASK", "Cancelled"))  # not an option of Tasks


class NextStatusTest(unittest.TestCase):
    EVENTS = (("opened", False, False), ("synchronize", False, False), ("ready_for_review", False, False),
              ("draft", False, True), ("converted_to_draft", False, True), ("labeled", False, False),
              ("closed", False, False), ("closed", True, False), ("reopened", False, False))

    def check(self, current: str, action: str, *, kind: str = "TS", merged: bool = False,
              draft: bool = False) -> str | None:
        return ns.next_status(kind, action, merged, draft, current)

    def test_forward_moves(self) -> None:
        self.assertEqual(self.check("Backlog", "opened"), "In Review")
        self.assertEqual(self.check("Ready", "opened", draft=True), "In Progress")
        self.assertEqual(self.check("In Progress", "ready_for_review"), "In Review")
        self.assertEqual(self.check("Blocked", "synchronize"), "In Review")
        self.assertEqual(self.check("In Progress", "closed", merged=True), "In Review")
        self.assertEqual(self.check("Open", "opened", kind="BUG", draft=True), "In Progress")
        self.assertEqual(self.check("Confirmed", "opened", kind="BUG"), "In Review")

    def test_never_moves_backwards_on_ordinary_events(self) -> None:
        self.assertIsNone(self.check("In Review", "synchronize", draft=True))
        self.assertIsNone(self.check("In Review", "closed", merged=True))

    def test_no_terminal_status_of_any_database_is_ever_changed(self) -> None:
        for kind, contract in ns.STATUS_CONTRACTS.items():
            for current in contract.terminal:
                for action, merged, draft in self.EVENTS:
                    self.assertIsNone(self.check(current, action, kind=kind, merged=merged, draft=draft),
                                      (kind, current, action, merged))

    def test_unknown_status_is_left_alone(self) -> None:
        for current in ("Not started", "done", "Won't Fix", "Archived"):
            self.assertIsNone(self.check(current, "opened", kind="BUG" if "Fix" in current else "TS"))

    def test_draft_state_api_mode(self) -> None:
        self.assertEqual(self.check("Backlog", "draft", draft=True), "In Progress")
        self.assertEqual(self.check("In Review", "draft", draft=True), "In Progress")
        self.assertIsNone(self.check("In Progress", "draft", draft=True))

    def test_explicit_rollbacks_per_database(self) -> None:
        self.assertEqual(self.check("In Review", "converted_to_draft"), "In Progress")
        self.assertEqual(self.check("In Review", "closed"), "In Progress")
        self.assertEqual(self.check("In Review", "closed", kind="TASK"), "In Progress")
        self.assertEqual(self.check("In Review", "closed", kind="BUG"), "Open")
        self.assertEqual(self.check("In Progress", "closed", kind="BUG"), "Open")
        self.assertIsNone(self.check("Backlog", "closed"))
        self.assertIsNone(self.check("In Progress", "closed"))


# --------------------------------------------------------------------------- resolver


class ResolverTest(unittest.TestCase):
    def resolve(self, fake: FakeNotion, identifier: str, env: dict[str, str]) -> tuple[ns.Resolution, ns.Report]:
        config = ns.Config.from_env(env)
        run = ns.Run(config, ns.NotionClient(config, transport=fake, sleep=lambda _s: None))
        with redirect_stdout(io.StringIO()):
            return ns.resolve(run, identifier), run.report

    def test_all_four_identifier_types_resolve_in_wealth_quest(self) -> None:
        fake = FakeNotion(fixture_rows())
        for identifier, page_id in (("US-034", US034), ("TS-074", TS074), ("BUG-001", BUG001),
                                    ("TASK-031", TASK031)):
            resolution, report = self.resolve(fake, identifier, WQ_ENV)
            self.assertIsNotNone(resolution.page, identifier)
            self.assertEqual(norm(resolution.page["id"]), norm(page_id), identifier)
            self.assertEqual(report.matched, {identifier})

    def test_all_four_identifier_types_resolve_in_ai_company_os(self) -> None:
        rows = fixture_rows() + [page("aaaaaaaa-0000-0000-0000-000000000001", "BUG-002", status="Open")]
        fake = FakeNotion(rows)
        for identifier, page_id in (("US-020", US020), ("TS-001", TS001), ("TASK-001", TASK001),
                                    ("BUG-002", "aaaaaaaa-0000-0000-0000-000000000001")):
            resolution, _ = self.resolve(fake, identifier, AI_ENV)
            self.assertEqual(norm(resolution.page["id"]), norm(page_id), identifier)

    def test_query_is_scoped_to_canonical_id_and_project(self) -> None:
        fake = FakeNotion(fixture_rows())
        self.resolve(fake, "TS-074", WQ_ENV)
        self.assertEqual(fake.filters[0], {"and": [
            {"property": "Canonical ID", "rich_text": {"equals": "TS-074"}},
            {"property": "Project", "relation": {"contains": WQ_PROJECT}},
        ]})

    def test_records_without_canonical_id_are_unmatched_today(self) -> None:
        # Production state on 2026-12-18: these four have no Canonical ID yet. The title
        # ("TS-074 — …"), the numeric Task ID 31 or Bug ID 1 must not stand in for it.
        fake = FakeNotion(fixture_rows(backfill=False))
        for identifier in ("US-034", "TS-074", "BUG-001", "TASK-031"):
            resolution, report = self.resolve(fake, identifier, WQ_ENV)
            self.assertIsNone(resolution.page, identifier)
            self.assertIn(identifier, report.unmatched)

    def test_project_isolation(self) -> None:
        fake = FakeNotion(fixture_rows())
        for identifier in ("TS-075", "TASK-039", "US-020", "TS-001"):  # AI Company OS records
            resolution, _ = self.resolve(fake, identifier, WQ_ENV)
            self.assertIsNone(resolution.page, identifier)
        for identifier in ("TS-077", "TASK-045", "US-034", "BUG-001", "TASK-031"):  # Wealth Quest
            resolution, _ = self.resolve(fake, identifier, AI_ENV)
            self.assertIsNone(resolution.page, identifier)

    def test_same_canonical_id_in_both_projects_resolves_per_project(self) -> None:
        twin = page("bbbbbbbb-0000-0000-0000-000000000001", "TASK-001", project=WQ_PROJECT)
        fake = FakeNotion(fixture_rows() + [twin])
        ai, _ = self.resolve(fake, "TASK-001", AI_ENV)
        wq, _ = self.resolve(fake, "TASK-001", WQ_ENV)
        self.assertEqual(norm(ai.page["id"]), norm(TASK001))
        self.assertEqual(norm(wq.page["id"]), norm(twin["id"]))

    def test_ambiguous_identifier_is_not_resolved(self) -> None:
        clone = page("cccccccc-0000-0000-0000-000000000001", "TS-075", status="Ready")
        fake = FakeNotion(fixture_rows() + [clone])
        resolution, report = self.resolve(fake, "TS-075", AI_ENV)
        self.assertIsNone(resolution.page)
        self.assertEqual(report.ambiguous, {"TS-075": 2})

    def test_record_from_another_data_source_is_rejected(self) -> None:
        stray = page("dddddddd-0000-0000-0000-000000000001", "TS-200", kind="TASK")
        fake = FakeNotion(fixture_rows())
        fake.leaks[DS["TS"]] = [stray]  # a TS query returning a Tasks row
        resolution, report = self.resolve(fake, "TS-200", AI_ENV)
        self.assertIsNone(resolution.page)
        self.assertIn("TS-200", report.unmatched)

    def test_exact_canonical_id_only(self) -> None:
        rows = fixture_rows(backfill=False)
        fake = FakeNotion(rows)
        fake.find(TASK031)["properties"]["Canonical ID"]["rich_text"] = rich("task-031")
        resolution, _ = self.resolve(fake, "TASK-031", WQ_ENV)
        self.assertIsNone(resolution.page)
        fake.find(TASK031)["properties"]["Canonical ID"]["rich_text"] = rich("TASK-031 (B15)")
        resolution, _ = self.resolve(fake, "TASK-031", WQ_ENV)
        self.assertIsNone(resolution.page)
        fake.find(TASK031)["properties"]["Canonical ID"]["rich_text"] = rich("TASK-031")
        resolution, _ = self.resolve(fake, "TASK-031", WQ_ENV)
        self.assertIsNotNone(resolution.page)

    def test_archived_or_trashed_records_are_ignored(self) -> None:
        for flag in ("archived", "in_trash"):
            fake = FakeNotion(fixture_rows())
            fake.find(TS074)[flag] = True
            resolution, _ = self.resolve(fake, "TS-074", WQ_ENV)
            self.assertIsNone(resolution.page, flag)

    def test_missing_data_source_is_unmatched(self) -> None:
        fake = FakeNotion(fixture_rows())
        resolution, report = self.resolve(fake, "BUG-001", {**WQ_ENV, "NOTION_BUGS_DATA_SOURCE_ID": ""})
        self.assertIsNone(resolution.page)
        self.assertIn("no data source", report.unmatched["BUG-001"])
        self.assertEqual(fake.calls, 0)


# --------------------------------------------------------------------------- develop sync


class DevelopSyncTest(unittest.TestCase):
    def test_task_pr_updates_the_task_and_starts_its_parent_only(self) -> None:
        fake = FakeNotion(fixture_rows())
        report = run_sync(fake, for_id("TASK-039"))
        self.assertEqual(status_of(fake, TASKS_075["TASK-039"]), "In Review")
        self.assertEqual(status_of(fake, TS075), "In Progress")  # Ready -> In Progress
        self.assertEqual(fake.patched(), {norm(TASKS_075["TASK-039"]), norm(TS075)})
        task_patch = dict(fake.patches)[norm(TASKS_075["TASK-039"])]
        self.assertEqual(task_patch["Pull Request"], {"url": "https://github.com/o/r/pull/7"})
        self.assertNotIn("Pull Request", dict(fake.patches)[norm(TS075)])  # parent: status only
        self.assertEqual((report.matched, report.updated), ({"TASK-039"}, 2))

    def test_story_pr_never_touches_its_tasks(self) -> None:
        fake = FakeNotion(fixture_rows())
        run_sync(fake, for_id("TS-075"))
        self.assertEqual(fake.patched(), {norm(TS075)})
        for page_id in TASKS_075.values():
            self.assertEqual(status_of(fake, page_id), "Ready")

    def test_story_pr_listing_tasks_moves_them_with_the_story(self) -> None:
        # Convention (TS-077) : la PR d'une story liste dans « Notion: » les tâches travaillées ;
        # elles avancent avec la story, les autres tâches de la story ne bougent pas.
        body = "Notion: TS-075, TASK-039, TASK-040"
        named = {"TASK-039", "TASK-040"}
        fake = FakeNotion(fixture_rows())
        report = run_sync(fake, for_id("TS-075", body=body, draft=True))
        self.assertEqual(status_of(fake, TS075), "In Progress")
        for identifier, page_id in TASKS_075.items():
            expected = "In Progress" if identifier in named else "Ready"
            self.assertEqual(status_of(fake, page_id), expected, identifier)
        patches = dict(fake.patches)
        for identifier in named:
            self.assertEqual(patches[norm(TASKS_075[identifier])]["Pull Request"],
                             {"url": "https://github.com/o/r/pull/7"})
        self.assertEqual(report.matched, {"TS-075"} | named)

        run_sync(fake, for_id("TS-075", body=body), action="ready_for_review")
        self.assertEqual(status_of(fake, TS075), "In Review")
        for identifier, page_id in TASKS_075.items():
            expected = "In Review" if identifier in named else "Ready"
            self.assertEqual(status_of(fake, page_id), expected, identifier)

    def test_pre_canonical_task_titles_never_resolve_as_the_parent(self) -> None:
        # Titles shaped like the old "TS-001 — …" tasks: the story PR must hit the story only.
        fake = FakeNotion(fixture_rows(pre_canonical_titles=True))
        run_sync(fake, for_id("TS-001"))
        self.assertEqual(fake.patched(), {norm(TS001)})
        fake = FakeNotion(fixture_rows(pre_canonical_titles=True))
        run_sync(fake, for_id("TASK-001"))
        self.assertIn(norm(TASK001), fake.patched())
        self.assertNotIn(norm(TASK002), fake.patched())
        fake = FakeNotion(fixture_rows(pre_canonical_titles=True))
        run_sync(fake, for_id("US-020"))
        self.assertEqual(fake.patched(), {norm(US020)})

    def test_wealth_quest_task_starts_its_bug(self) -> None:
        fake = FakeNotion(fixture_rows())
        run_sync(fake, for_id("TASK-031", draft=True), env=WQ_ENV)
        self.assertEqual(status_of(fake, TASK031), "In Progress")
        self.assertEqual(status_of(fake, BUG001), "In Progress")

    def test_unmatched_reference_writes_nothing(self) -> None:
        fake = FakeNotion(fixture_rows(backfill=False))
        report = run_sync(fake, for_id("TS-074"), env=WQ_ENV)
        self.assertEqual((fake.patches, report.updated), ([], 0))
        self.assertTrue(report.unresolved)

    def test_ambiguous_reference_writes_nothing_but_others_proceed(self) -> None:
        clone = page("cccccccc-0000-0000-0000-000000000001", "TS-075", status="Ready")
        fake = FakeNotion(fixture_rows() + [clone])
        report = run_sync(fake, event(title="feat: x (TS-075, US-020)", branch="feature/TS-075_x"))
        self.assertEqual(fake.patched(), {norm(US020)})
        self.assertEqual((report.ambiguous, report.matched), ({"TS-075": 2}, {"US-020"}))

    def test_terminal_records_are_never_reopened_by_any_event(self) -> None:
        for kind, contract in ns.STATUS_CONTRACTS.items():
            for terminal in contract.terminal:
                for action, merged, draft in NextStatusTest.EVENTS:
                    row = page("eeeeeeee-0000-0000-0000-000000000001", f"{kind}-500", status=terminal)
                    fake = FakeNotion([row])
                    run_sync(fake, for_id(f"{kind}-500", draft=draft, merged=merged), action=action)
                    self.assertEqual(status_of(fake, row["id"]), terminal, (kind, terminal, action))
                    self.assertTrue(all("Status" not in p for _, p in fake.patches))

    def test_terminal_parent_is_not_reopened_by_its_task(self) -> None:
        for kind, relation in (("TS", "Related_Technical_Story"), ("US", "Related_User_Story"),
                               ("BUG", "Related_Bug")):
            for terminal in ns.STATUS_CONTRACTS[kind].terminal:
                parent = page("ffffffff-0000-0000-0000-000000000001", f"{kind}-501", status=terminal)
                child = page("ffffffff-0000-0000-0000-000000000002", "TASK-501",
                             **{relation: [parent["id"]]})
                fake = FakeNotion([parent, child])
                run_sync(fake, for_id("TASK-501"))
                self.assertEqual(status_of(fake, parent["id"]), terminal, (kind, terminal))

    def test_parent_outside_the_project_is_ignored(self) -> None:
        foreign = page("99999999-0000-0000-0000-000000000001", "TS-600", project=WQ_PROJECT)
        child = page("99999999-0000-0000-0000-000000000002", "TASK-600", Related_Technical_Story=[foreign["id"]])
        fake = FakeNotion([foreign, child])
        run_sync(fake, for_id("TASK-600"))
        self.assertEqual(fake.patched(), {norm(child["id"])})

    def test_blocked_moves_forward(self) -> None:
        fake = FakeNotion(fixture_rows())
        set_status(fake, TS075, "Blocked")
        run_sync(fake, for_id("TS-075"))
        self.assertEqual(status_of(fake, TS075), "In Review")

    def test_bug_closed_without_merge_goes_back_to_open(self) -> None:
        fake = FakeNotion(fixture_rows())
        set_status(fake, BUG001, "In Review")
        run_sync(fake, for_id("BUG-001"), action="closed", env=WQ_ENV)
        self.assertEqual(status_of(fake, BUG001), "Open")

    def test_same_event_twice_is_idempotent(self) -> None:
        for env, evt in ((AI_ENV, for_id("TASK-039")), (AI_ENV, for_id("TS-075", draft=True)),
                         (WQ_ENV, for_id("TASK-031")), (WQ_ENV, for_id("US-034")),
                         (WQ_ENV, for_id("BUG-001", merged=True))):
            fake = FakeNotion(fixture_rows())
            first = run_sync(fake, evt, env=env)
            second = run_sync(fake, evt, env=env)
            self.assertGreater(first.updated, 0)
            self.assertEqual(second.updated, 0, evt["pull_request"]["title"])
            self.assertEqual(second.matched, first.matched)

    def test_links_already_right_are_not_rewritten(self) -> None:
        fake = FakeNotion(fixture_rows())
        row = fake.find(TS074)  # In Review, PR #107 and its branch already set
        evt = event(title="chore: x (TS-074)", branch="chore/TS-074_notion-sync")
        evt["pull_request"]["html_url"] = "https://github.com/MikeCorpTrade/wealth-quest/pull/107"
        report = run_sync(fake, evt, env=WQ_ENV)
        self.assertEqual((report.updated, report.matched), (0, {"TS-074"}))
        self.assertEqual(row["properties"]["Status"]["status"]["name"], "In Review")


class DraftAlignmentTest(unittest.TestCase):
    """Event mode: an open draft = In Progress, a ready PR = In Review (same as API mode)."""

    def status_after(self, action: str, draft: bool, current: str) -> str:
        fake = FakeNotion([page("p0000000-0000-0000-0000-000000000001", "TS-001", status=current)])
        run_sync(fake, for_id("TS-001", draft=draft), action=action)
        return status_of(fake, "p0000000-0000-0000-0000-000000000001")

    def test_effective_action(self) -> None:
        draft = {"draft": True}
        for action in ("opened", "reopened", "synchronize", "edited", "labeled", "converted_to_draft"):
            self.assertEqual(ns.effective_action(action, draft), "draft", action)
        self.assertEqual(ns.effective_action("closed", draft), "closed")
        self.assertEqual(ns.effective_action("ready_for_review", {"draft": False}), "ready_for_review")
        self.assertEqual(ns.effective_action("synchronize", {}), "synchronize")

    def test_draft_moves_in_review_back_to_in_progress(self) -> None:
        self.assertEqual(self.status_after("opened", True, "In Review"), "In Progress")
        self.assertEqual(self.status_after("synchronize", True, "In Review"), "In Progress")
        self.assertEqual(self.status_after("labeled", True, "Backlog"), "In Progress")

    def test_ready_pr_moves_to_in_review(self) -> None:
        self.assertEqual(self.status_after("ready_for_review", False, "In Progress"), "In Review")
        self.assertEqual(self.status_after("synchronize", False, "Ready"), "In Review")

    def test_closed_draft_keeps_the_closed_rule(self) -> None:
        self.assertEqual(self.status_after("closed", True, "In Review"), "In Progress")
        self.assertEqual(self.status_after("closed", True, "Backlog"), "Backlog")


# --------------------------------------------------------------------------- Notion client


class ClientTest(unittest.TestCase):
    def rows(self) -> FakeNotion:
        return FakeNotion([page("a0000000-0000-0000-0000-000000000001", "TS-001")])

    def test_retries_rate_limit_then_succeeds(self) -> None:
        fake = self.rows()
        fake.failures = [http_error(429, "1"), http_error(503)]
        self.assertEqual(run_sync(fake, for_id("TS-001")).updated, 1)

    def test_persistent_outage_raises_unavailable_without_body(self) -> None:
        fake = FakeNotion([], failures=[http_error(503)] * ns.MAX_ATTEMPTS)
        with self.assertRaises(ns.NotionUnavailable) as caught:
            run_sync(fake, for_id("TS-001"))
        self.assertNotIn("secret page text", str(caught.exception))
        self.assertEqual(fake.calls, ns.MAX_ATTEMPTS)

    def test_non_json_response_is_retried_then_unavailable(self) -> None:
        html = b"<html>502 Bad Gateway</html>"
        fake = self.rows()
        fake.raw_bodies = [html, b"\xff\xfe"]
        self.assertEqual(run_sync(fake, for_id("TS-001")).updated, 1)
        fake = FakeNotion([], raw_bodies=[html] * ns.MAX_ATTEMPTS)
        with self.assertRaises(ns.NotionUnavailable) as caught:
            run_sync(fake, for_id("TS-001"))
        self.assertNotIn("Bad Gateway", str(caught.exception))

    def test_auth_error_is_not_retried(self) -> None:
        fake = FakeNotion([], failures=[http_error(401)])
        with self.assertRaises(ns.NotionUnavailable):
            run_sync(fake, for_id("TS-001"))
        self.assertEqual(fake.calls, 1)

    def test_partial_failure_reports_pages_already_updated(self) -> None:
        fake = FakeNotion([page("a0000000-0000-0000-0000-000000000001", "TS-001"),
                           page("a0000000-0000-0000-0000-000000000002", "US-002")])
        calls = {"n": 0}
        original = fake.__call__

        def flaky(request: Any, timeout: float) -> FakeResponse:
            calls["n"] += 1
            if calls["n"] > 2:  # TS-001 query + its PATCH succeed, then Notion fails
                raise http_error(401)
            return original(request, timeout)

        config = ns.Config.from_env(ENV)
        client = ns.NotionClient(config, transport=flaky, sleep=lambda _s: None)
        with redirect_stdout(io.StringIO()), self.assertRaises(ns.NotionUnavailable) as caught:
            ns.sync(event(title="feat: x (TS-001, US-002)", branch="feature/TS-001_x"), "opened", config, client)
        self.assertEqual(caught.exception.report.updated, 1)


# --------------------------------------------------------------------------- API mode / release


def gh_pr(number: int = 7, state: str = "open", draft: bool = False, merged: bool = False,
          head_repo: str | None = "o/r", identifier: str = "TS-075") -> dict[str, Any]:
    pr = for_id(identifier, draft=draft, merged=merged)["pull_request"]
    pr.update({"number": number, "state": state})
    pr["head"]["repo"] = {"full_name": head_repo} if head_repo else None
    return pr


def run_api(pr: dict[str, Any] | Exception, number: str = "7", fake: FakeNotion | None = None,
            extra: dict[str, Any] | None = None,
            env: dict[str, str] | None = None) -> tuple[int, str, FakeNotion, FakeGitHub]:
    fake = fake or FakeNotion(fixture_rows())
    github = FakeGitHub({"/repos/o/r/pulls/" + number: pr, **(extra or {})})
    full_env = {**(env or ENV), "PR_NUMBER": number, "GITHUB_REPOSITORY": "o/r", "GITHUB_TOKEN": "gh"}
    config = ns.Config.from_env(full_env)
    client = ns.NotionClient(config, transport=fake, sleep=lambda _s: None)
    out = io.StringIO()
    with redirect_stdout(out):
        code = ns.main(full_env, client, github)
    return code, out.getvalue(), fake, github


class ApiModeTest(unittest.TestCase):
    def test_reads_the_pr_from_the_api(self) -> None:
        code, _, fake, github = run_api(gh_pr())
        self.assertEqual((code, github.paths), (0, ["/repos/o/r/pulls/7"]))
        self.assertEqual(status_of(fake, TS075), "In Review")

    def test_state_drives_the_status(self) -> None:
        _, _, fake, _ = run_api(gh_pr(draft=True))
        self.assertEqual(status_of(fake, TS075), "In Progress")
        _, _, fake, _ = run_api(gh_pr(state="closed", merged=True))
        self.assertEqual(status_of(fake, TS075), "In Review")

    def test_fork_or_deleted_head_is_skipped(self) -> None:
        for head in ("someone/fork", None):
            code, _, fake, _ = run_api(gh_pr(head_repo=head))
            self.assertEqual((code, fake.calls), (0, 0))

    def test_invalid_number_is_rejected_before_any_call(self) -> None:
        for bad in ("0", "7; rm", "../1", "12345678901"):
            code, out, fake, github = run_api(gh_pr(), number=bad)
            self.assertEqual((code, github.paths, fake.calls), (0, [], 0))
            self.assertIn("::warning::Invalid PR_NUMBER", out)

    def test_github_api_down_is_a_warning(self) -> None:
        code, out, fake, _ = run_api(ns.GitHubUnavailable("GET /x -> URLError"))
        self.assertEqual((code, fake.calls), (0, 0))
        self.assertIn("::warning::GitHub API unavailable", out)


def merged_pr(number: int, identifier: str, qa_ok: bool, merged_at: str = "2026-12-10T10:00:00Z") -> dict[str, Any]:
    pr = gh_pr(number=number, state="closed", merged=True, identifier=identifier)
    pr.update({"merged_at": merged_at, "labels": [{"name": "qa:ok"}] if qa_ok else [{"name": "qa:ko"}]})
    return pr


def release_pr(number: int = 50, merged_at: str = "2026-12-12T10:00:00Z") -> dict[str, Any]:
    pr = gh_pr(number=number, state="closed", merged=True)
    pr.update({"title": "release", "merged_at": merged_at, "labels": []})
    pr["head"]["ref"] = "develop"
    pr["base"]["ref"] = "main"
    return pr


def release_routes(shipped: list[dict[str, Any]]) -> dict[str, Any]:
    routes: dict[str, Any] = {"/repos/o/r/pulls/50/commits": [{"sha": f"c{p['number']}"} for p in shipped]}
    for p in shipped:
        routes[f"/repos/o/r/commits/c{p['number']}/pulls"] = [p]
    return routes


def release(fake: FakeNotion, shipped: list[dict[str, Any]], env: dict[str, str] | None = None) -> str:
    _, out, _, _ = run_api(release_pr(), number="50", fake=fake, extra=release_routes(shipped), env=env)
    return out


class ReleaseAndParentTest(unittest.TestCase):
    def test_story_is_done_only_when_all_its_tasks_are_done(self) -> None:
        fake = FakeNotion(fixture_rows())
        first = [merged_pr(10 + i, t, qa_ok=True) for i, t in enumerate(["TASK-039", "TASK-040", "TASK-041", "TASK-042"])]
        release(fake, first)
        for task in ("TASK-039", "TASK-040", "TASK-041", "TASK-042"):
            self.assertEqual(status_of(fake, TASKS_075[task]), "Done")
        self.assertEqual(status_of(fake, TASKS_075["TASK-043"]), "Ready")
        self.assertEqual(status_of(fake, TS075), "Ready")  # one task left: story not Done
        release(fake, [merged_pr(20, "TASK-043", qa_ok=True)])
        self.assertEqual(status_of(fake, TS075), "Done")

    def test_blocked_or_in_review_child_keeps_the_story_open(self) -> None:
        for other in ("Blocked", "In Review", "Backlog", "In Progress"):
            fake = FakeNotion(fixture_rows())
            set_status(fake, TASK002, other)
            set_status(fake, TASK003, "Done")
            release(fake, [merged_pr(11, "TASK-001", qa_ok=True)])
            self.assertEqual(status_of(fake, TASK001), "Done")
            self.assertEqual(status_of(fake, TS001), "In Progress", other)

    def test_story_named_alone_with_open_tasks_is_not_done_and_tasks_untouched(self) -> None:
        fake = FakeNotion(fixture_rows())
        release(fake, [merged_pr(13, "TS-075", qa_ok=True)])
        self.assertEqual(status_of(fake, TS075), "Ready")
        for page_id in TASKS_075.values():
            self.assertEqual(status_of(fake, page_id), "Ready")
        self.assertEqual(fake.patched(), set())

    def test_story_without_tasks_is_done_on_release(self) -> None:
        fake = FakeNotion(fixture_rows())
        out = release(fake, [merged_pr(13, "US-034", qa_ok=True), merged_pr(14, "TS-074", qa_ok=True)], env=WQ_ENV)
        self.assertEqual((status_of(fake, US034), status_of(fake, TS074)), ("Done", "Done"))
        self.assertIn("Notion sync complete: 2 matched, 0 unmatched", out)

    def test_bug_task_released_closes_the_bug(self) -> None:
        fake = FakeNotion(fixture_rows())
        release(fake, [merged_pr(15, "TASK-031", qa_ok=True)], env=WQ_ENV)
        self.assertEqual(status_of(fake, TASK031), "Done")
        self.assertEqual(status_of(fake, BUG001), "Closed")

    def test_bug_without_tasks_is_closed_never_done(self) -> None:
        bug = page("b0000000-0000-0000-0000-000000000001", "BUG-007", status="In Review", project=WQ_PROJECT)
        fake = FakeNotion(fixture_rows() + [bug])
        release(fake, [merged_pr(16, "BUG-007", qa_ok=True)], env=WQ_ENV)
        self.assertEqual(status_of(fake, bug["id"]), "Closed")

    def test_terminal_records_survive_a_release(self) -> None:
        for kind, contract in ns.STATUS_CONTRACTS.items():
            for terminal in contract.terminal:
                row = page("e0000000-0000-0000-0000-000000000001", f"{kind}-700", status=terminal)
                fake = FakeNotion([row])
                release(fake, [merged_pr(17, f"{kind}-700", qa_ok=True)])
                self.assertEqual(status_of(fake, row["id"]), terminal, (kind, terminal))
                self.assertEqual(fake.patches, [])

    def test_roll_up_does_not_depend_on_a_lagging_query_index(self) -> None:
        # Notion's query can return the last Task's status as it was before this run's PATCH.
        fake = FakeNotion(fixture_rows())
        for task in ("TASK-039", "TASK-040", "TASK-041", "TASK-042"):
            set_status(fake, TASKS_075[task], "Done")
        stale = copy.deepcopy(fake.find(TASKS_075["TASK-043"]))
        original = fake.__call__

        def lagging(request: Any, timeout: float) -> FakeResponse:
            response = original(request, timeout)
            if request.get_method() == "POST" and "Related Technical Story" in request.data.decode():
                body = json.loads(response.read())
                body["results"] = [stale if norm(r["id"]) == norm(stale["id"]) else r for r in body["results"]]
                return FakeResponse(body)
            return response

        release(_Wrapped(fake, lagging), [merged_pr(20, "TASK-043", qa_ok=True)])  # type: ignore[arg-type]
        self.assertEqual(status_of(fake, TASKS_075["TASK-043"]), "Done")
        self.assertEqual(status_of(fake, TS075), "Done")

    def test_same_task_shipped_twice_in_one_release_is_written_once(self) -> None:
        fake = FakeNotion(fixture_rows())
        release(fake, [merged_pr(21, "TASK-001", qa_ok=True), merged_pr(22, "TASK-001", qa_ok=True)])
        self.assertEqual([p for p, _ in fake.patches].count(norm(TASK001)), 1)

    def test_unreadable_parent_is_skipped_not_fatal(self) -> None:
        child = page("a1000000-0000-0000-0000-000000000002", "TASK-800",
                     Related_Technical_Story=["a1000000-0000-0000-0000-000000000099"])  # 404
        fake = FakeNotion([child])
        report = run_sync(fake, for_id("TASK-800"))
        self.assertEqual((status_of(fake, child["id"]), report.updated), ("In Review", 1))

    def test_release_without_qa_ok_waits(self) -> None:
        fake = FakeNotion(fixture_rows())
        out = release(fake, [merged_pr(11, "TASK-001", qa_ok=True), merged_pr(12, "TASK-002", qa_ok=False)])
        self.assertEqual((status_of(fake, TASK001), status_of(fake, TASK002)), ("Done", "Backlog"))
        self.assertEqual(status_of(fake, TS001), "In Progress")
        self.assertIn("Waiting for QA::PRs [12]", out)

    def test_release_is_idempotent(self) -> None:
        for env, ids in ((AI_ENV, ["TASK-039", "TASK-001", "US-020"]), (WQ_ENV, ["TASK-031", "US-034", "TS-074"])):
            fake = FakeNotion(fixture_rows())
            shipped = [merged_pr(30 + i, t, qa_ok=True) for i, t in enumerate(ids)]
            release(fake, shipped, env=env)
            first = len(fake.patches)
            self.assertGreater(first, 0)
            out = release(fake, shipped, env=env)
            self.assertEqual(len(fake.patches), first, env["NOTION_PROJECT_PAGE_ID"])
            self.assertIn("0 page(s) updated", out)

    def test_release_with_unresolved_references_is_reported(self) -> None:
        fake = FakeNotion(fixture_rows(backfill=False))
        out = release(fake, [merged_pr(40, "TASK-031", qa_ok=True), merged_pr(41, "TASK-045", qa_ok=True)], env=WQ_ENV)
        self.assertEqual(status_of(fake, TASK031), "Backlog")
        self.assertEqual(status_of(fake, "43a38647-d9d5-8196-97d6-cf8d51845b88"), "Done")  # TASK-045 resolves
        self.assertEqual(status_of(fake, TS077), "Ready")  # TASK-046..049 still open
        self.assertIn("::warning title=Notion sync: unresolved references::", out)
        self.assertIn("TASK-031 (no record with this Canonical ID in this project)", out)
        self.assertNotIn("Notion sync complete", out)

    def test_late_qa_after_release_marks_done(self) -> None:
        fake = FakeNotion(fixture_rows())
        pr = merged_pr(7, "TASK-039", qa_ok=True)
        run_api(pr, fake=fake, extra={"/repos/o/r/pulls": [release_pr(merged_at="2026-12-12T10:00:00Z")]})
        self.assertEqual(status_of(fake, TASKS_075["TASK-039"]), "Done")

    def test_qa_ok_before_any_release_is_not_done(self) -> None:
        fake = FakeNotion(fixture_rows())
        pr = merged_pr(7, "TASK-039", qa_ok=True, merged_at="2026-12-13T10:00:00Z")
        run_api(pr, fake=fake, extra={"/repos/o/r/pulls": [release_pr(merged_at="2026-12-12T10:00:00Z")]})
        self.assertEqual(status_of(fake, TASKS_075["TASK-039"]), "In Review")

    def test_non_release_pr_to_main_does_nothing(self) -> None:
        fake = FakeNotion(fixture_rows())
        pr = release_pr()
        pr["head"]["ref"] = "feature/x"
        code, _, _, github = run_api(pr, number="50", fake=fake)
        self.assertEqual((code, fake.patches, github.paths), (0, [], ["/repos/o/r/pulls/50"]))


# --------------------------------------------------------------------------- main / report


class MainTest(unittest.TestCase):
    def run_main(self, env: dict[str, str], evt: dict[str, Any],
                 client: ns.NotionClient | None = None) -> tuple[int, str, str]:
        with tempfile.TemporaryDirectory() as tmp:
            event_path = os.path.join(tmp, "event.json")
            summary_path = os.path.join(tmp, "summary.md")
            with open(event_path, "w", encoding="utf-8") as handle:
                json.dump(evt, handle)
            out = io.StringIO()
            with redirect_stdout(out):
                code = ns.main({**env, "GITHUB_EVENT_PATH": event_path, "GITHUB_EVENT_ACTION": "opened",
                                "GITHUB_STEP_SUMMARY": summary_path}, client)
            summary = ""
            if os.path.exists(summary_path):
                with open(summary_path, encoding="utf-8") as handle:
                    summary = handle.read()
            return code, out.getvalue(), summary

    def client(self, fake: FakeNotion, env: dict[str, str]) -> ns.NotionClient:
        return ns.NotionClient(ns.Config.from_env(env), transport=fake, sleep=lambda _s: None)

    def test_missing_token_is_a_warning_not_a_failure(self) -> None:
        code, out, _ = self.run_main({k: v for k, v in ENV.items() if k != "NOTION_API_KEY"}, event())
        self.assertEqual(code, 0)
        self.assertIn("::warning::NOTION_API_KEY", out)

    def test_invalid_project_id_is_a_warning(self) -> None:
        for bad in ("", "not-a-page", "43738647d9d581ce"):
            code, out, _ = self.run_main({**ENV, "NOTION_PROJECT_PAGE_ID": bad}, event())
            self.assertEqual(code, 0)
            self.assertIn("::warning::NOTION_PROJECT_PAGE_ID", out)

    def test_notion_outage_is_a_warning_not_a_failure(self) -> None:
        fake = FakeNotion([], failures=[http_error(502)] * ns.MAX_ATTEMPTS)
        code, out, summary = self.run_main(ENV, event(), self.client(fake, ENV))
        self.assertEqual(code, 0)
        self.assertIn("::warning title=Notion sync incomplete::", out)
        self.assertNotIn("test-token", out + summary)

    def test_unresolved_references_are_never_reported_as_success(self) -> None:
        fake = FakeNotion(fixture_rows(backfill=False))
        evt = event(title="fix: x (TASK-031)", branch="bugfix/TASK-031_x", body="Notion: BUG-001, TS-077")
        code, out, summary = self.run_main(WQ_ENV, evt, self.client(fake, WQ_ENV))
        self.assertEqual(code, 0)
        self.assertIn("::warning title=Notion sync: unresolved references::", out)
        self.assertIn("1 matched, 2 unmatched, 0 ambiguous", out)
        self.assertNotIn("Notion sync complete", out)
        self.assertIn("| 1 | 2 | 0 | 1 |", summary)
        self.assertIn("Unmatched `BUG-001`", summary)
        self.assertNotIn("B15", out + summary)  # no page content in logs

    def test_matched_and_up_to_date_says_so(self) -> None:
        fake = FakeNotion(fixture_rows())
        run_sync(fake, for_id("TS-075"))
        code, out, summary = self.run_main(AI_ENV, for_id("TS-075"), self.client(fake, AI_ENV))
        self.assertIn("Notion sync complete: 1 matched, 0 unmatched, 0 ambiguous, 0 page(s) updated", out)
        self.assertIn("### Notion sync: complete", summary)

    def test_terminal_kept_appears_in_summary(self) -> None:
        fake = FakeNotion(fixture_rows())
        evt = event(title="chore: x (TS-999)", branch="chore/TS-999_x")
        fake.find("43738647-d9d5-81f8-838f-cb7d7d7685ee")["properties"]["Canonical ID"]["rich_text"] = rich("TS-999")
        _, _, summary = self.run_main(AI_ENV, evt, self.client(fake, AI_ENV))
        self.assertIn("Terminal, kept: TS-999", summary)
        self.assertEqual(status_of(fake, "43738647-d9d5-81f8-838f-cb7d7d7685ee"), "Cancelled")


if __name__ == "__main__":
    unittest.main()
