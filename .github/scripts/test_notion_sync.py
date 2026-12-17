"""Tests for notion_sync.py. Standard library only; the Notion API is mocked.

Run: python3 -m unittest discover -s .github/scripts -p "test_*.py"
Twin copy in the other repository: keep both byte-identical (see notion_sync.py).
"""

from __future__ import annotations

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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import notion_sync as ns  # noqa: E402

PROJECT = "43738647d9d581dd9a5ecbdaafea4fda"
OTHER_PROJECT = "11111111111111111111111111111111"
TERMINAL = frozenset(s.casefold() for s in ns.DEFAULT_TERMINAL.split(","))
ENV = {
    "NOTION_API_KEY": "test-token",
    "NOTION_PROJECT_PAGE_ID": "43738647-d9d5-81dd-9a5e-cbdaafea4fda",
    "NOTION_USER_STORIES_DATA_SOURCE_ID": "ds-us",
    "NOTION_TECH_STORIES_DATA_SOURCE_ID": "ds-ts",
    "NOTION_BUGS_DATA_SOURCE_ID": "ds-bug",
    "NOTION_TASKS_DATA_SOURCE_ID": "ds-task",
}


def page(page_id: str, title: str, status: str | None = "Not started", project: str = PROJECT) -> dict[str, Any]:
    props: dict[str, Any] = {
        "Name": {"type": "title", "title": [{"plain_text": title}]},
        "Project": {"type": "relation", "relation": [{"id": project}]},
        "Pull Request": {"type": "url", "url": None},
        "Git Branch": {"type": "rich_text", "rich_text": []},
    }
    if status is not None:
        props["Status"] = {"type": "status", "status": {"name": status}}
    return {"id": page_id, "properties": props}


def event(title: str = "feat: x (TS-001)", branch: str = "feature/TS-001_x", body: str = "",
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
    """Answers queries from in-memory data sources and records PATCHes."""

    def __init__(self, sources: dict[str, list[dict[str, Any]]], failures: list[Exception] | None = None,
                 raw_bodies: list[bytes] | None = None) -> None:
        self.sources = sources
        self.failures = list(failures or [])
        self.raw_bodies = list(raw_bodies or [])
        self.patches: list[tuple[str, dict[str, Any]]] = []
        self.filters: list[dict[str, Any]] = []
        self.calls = 0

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
            page_id = path.rsplit("/", 1)[-1]
            self.patches.append((page_id, body["properties"]))
            row = self.find(page_id)
            if row is not None and "Status" in body["properties"]:
                row["properties"]["Status"] = {"type": "status", **body["properties"]["Status"]}
            return FakeResponse({})
        if request.get_method() == "GET":
            row = self.find(path.rsplit("/", 1)[-1])
            if row is None:
                raise http_error(404)
            return FakeResponse(row)
        source = path.split("/")[2]
        flt = body["filter"]
        self.filters.append(flt)
        rows = self.sources.get(source, [])
        if "title" in flt:
            prefix = flt["title"]["starts_with"]
            rows = [r for r in rows if ns.page_title(r).startswith(prefix)]
        else:
            parent = flt["relation"]["contains"]
            rows = [r for r in rows if parent in r.get("parents", [])]
        return FakeResponse({"results": rows, "has_more": False, "next_cursor": None})


def _find(self: FakeNotion, page_id: str) -> dict[str, Any] | None:
    for rows in self.sources.values():
        for row in rows:
            if row["id"] == page_id:
                return row
    return None


FakeNotion.find = _find  # type: ignore[attr-defined]


def task(task_id: str, title: str, status: str = "Not started", parent: str = "p1",
         relation: str = "Related Technical Story") -> dict[str, Any]:
    row = page(task_id, title, status=status)
    row["properties"][relation] = {"type": "relation", "relation": [{"id": parent}]}
    row["parents"] = [parent]
    return row


def status_of(fake: FakeNotion, page_id: str) -> str:
    row = fake.find(page_id)
    return row["properties"]["Status"]["status"]["name"]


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


def http_error(code: int, retry_after: str | None = None) -> urllib.error.HTTPError:
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    body = io.BytesIO(json.dumps({"code": "rate_limited", "message": "secret page text"}).encode())
    return urllib.error.HTTPError(ns.API, code, "err", headers, body)


def run_sync(fake: FakeNotion, evt: dict[str, Any], action: str = "opened") -> int:
    config = ns.Config.from_env(ENV)
    client = ns.NotionClient(config, transport=fake, sleep=lambda _s: None)
    with redirect_stdout(io.StringIO()):
        return ns.sync(evt, action, config, client)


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


class TitleMatchTest(unittest.TestCase):
    def test_exact_prefix_only(self) -> None:
        self.assertTrue(ns.title_matches("TS-001 — Pipeline", "TS-001"))
        self.assertTrue(ns.title_matches("TS-001", "TS-001"))
        self.assertTrue(ns.title_matches("ts-001: x", "TS-001"))
        self.assertFalse(ns.title_matches("TS-0012 other", "TS-001"))
        self.assertFalse(ns.title_matches("TS-001a", "TS-001"))
        self.assertFalse(ns.title_matches("Story TS-001", "TS-001"))


class NextStatusTest(unittest.TestCase):
    def check(self, current: str, action: str, *, kind: str = "TS", merged: bool = False,
              draft: bool = False) -> str | None:
        return ns.next_status(kind, action, merged, draft, current, TERMINAL)

    def test_forward_moves(self) -> None:
        self.assertEqual(self.check("Not started", "opened"), "In Review")
        self.assertEqual(self.check("Not started", "opened", draft=True), "In Progress")
        self.assertEqual(self.check("In Progress", "ready_for_review"), "In Review")
        self.assertEqual(self.check("Blocked", "synchronize"), "In Review")
        self.assertEqual(self.check("In Progress", "closed", merged=True), "In Review")

    def test_never_moves_backwards_on_ordinary_events(self) -> None:
        # next_status alone: sync() first turns any event on an open draft into "draft"
        # (effective_action), so a draft PR does move In Review back to In Progress.
        self.assertIsNone(self.check("In Review", "synchronize", draft=True))
        self.assertIsNone(self.check("In Review", "closed", merged=True))

    def test_terminal_statuses_are_never_touched(self) -> None:
        for current in ("Done", "done", "Cancelled", "Won't Do"):
            for action, merged in (("opened", False), ("closed", False), ("closed", True),
                                   ("converted_to_draft", False)):
                self.assertIsNone(self.check(current, action, merged=merged), (current, action))

    def test_draft_state_api_mode(self) -> None:
        self.assertEqual(self.check("Not started", "draft", draft=True), "In Progress")
        self.assertEqual(self.check("In Review", "draft", draft=True), "In Progress")
        self.assertIsNone(self.check("In Progress", "draft", draft=True))
        self.assertIsNone(self.check("Done", "draft", draft=True))

    def test_explicit_rollbacks(self) -> None:
        self.assertEqual(self.check("In Review", "converted_to_draft"), "In Progress")
        self.assertEqual(self.check("In Review", "closed"), "In Progress")
        self.assertEqual(self.check("In Review", "closed", kind="BUG"), "Open")
        self.assertIsNone(self.check("Not started", "closed"))
        self.assertIsNone(self.check("In Progress", "closed"))


class SyncTest(unittest.TestCase):
    def test_updates_matching_page_and_links_child_tasks(self) -> None:
        story = page("p1", "TS-001 — Pipeline")
        task = page("t1", "Write workflow", status="In Progress")
        task["parents"] = ["p1"]
        fake = FakeNotion({"ds-ts": [story, page("p2", "TS-0012 Other")], "ds-task": [task]})
        self.assertEqual(run_sync(fake, event()), 2)
        updates = dict(fake.patches)
        self.assertEqual(set(updates), {"p1", "t1"})
        self.assertEqual(updates["p1"]["Status"], {"status": {"name": "In Review"}})
        self.assertEqual(updates["p1"]["Pull Request"], {"url": "https://github.com/o/r/pull/7"})
        self.assertNotIn("Status", updates["t1"])  # child task status stays manual
        self.assertEqual(updates["t1"]["Git Branch"]["rich_text"][0]["text"]["content"], "feature/TS-001_x")

    def test_other_project_is_ignored(self) -> None:
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 x", project=OTHER_PROJECT)]})
        self.assertEqual(run_sync(fake, event()), 0)
        self.assertEqual(fake.patches, [])

    def test_done_story_keeps_status_but_gets_link(self) -> None:
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 x", status="Done")]})
        run_sync(fake, event(), action="synchronize")
        (_, props), = fake.patches
        self.assertNotIn("Status", props)
        self.assertIn("Pull Request", props)

    def test_pr_to_main_or_without_id_does_nothing(self) -> None:
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 x")]})
        self.assertEqual(run_sync(fake, event(base="main")), 0)
        self.assertEqual(run_sync(fake, event(title="chore: x", branch="chore/x")), 0)
        self.assertEqual(fake.calls, 0)

    def test_retries_rate_limit_then_succeeds(self) -> None:
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 x")]}, failures=[http_error(429, "1"), http_error(503)])
        self.assertEqual(run_sync(fake, event()), 1)

    def test_persistent_outage_raises_unavailable_without_body(self) -> None:
        fake = FakeNotion({}, failures=[http_error(503)] * ns.MAX_ATTEMPTS)
        with self.assertRaises(ns.NotionUnavailable) as caught:
            run_sync(fake, event())
        self.assertNotIn("secret page text", str(caught.exception))
        self.assertEqual(fake.calls, ns.MAX_ATTEMPTS)

    def test_non_json_response_is_retried_then_unavailable(self) -> None:
        html = b"<html>502 Bad Gateway</html>"
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 x")]}, raw_bodies=[html, b"\xff\xfe"])
        self.assertEqual(run_sync(fake, event()), 1)  # two bad bodies, then a valid answer
        fake = FakeNotion({}, raw_bodies=[html] * ns.MAX_ATTEMPTS)
        with self.assertRaises(ns.NotionUnavailable) as caught:
            run_sync(fake, event())
        self.assertNotIn("Bad Gateway", str(caught.exception))

    def test_title_property_is_configurable(self) -> None:
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 x")]})
        config = ns.Config.from_env({**ENV, "NOTION_TITLE_PROPERTY": "Story"})
        client = ns.NotionClient(config, transport=fake, sleep=lambda _s: None)
        with redirect_stdout(io.StringIO()):
            ns.sync(event(), "opened", config, client)
        self.assertEqual(fake.filters[0]["property"], "Story")
        self.assertEqual(ns.Config.from_env(ENV).title_property, "Name")

    def test_auth_error_is_not_retried(self) -> None:
        fake = FakeNotion({}, failures=[http_error(401)])
        with self.assertRaises(ns.NotionUnavailable):
            run_sync(fake, event())
        self.assertEqual(fake.calls, 1)


class DraftAlignmentTest(unittest.TestCase):
    """Event mode: an open draft = In Progress, a ready PR = In Review (same as API mode)."""

    def status_after(self, action: str, draft: bool, current: str) -> str:
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 x", status=current)]})
        run_sync(fake, event(draft=draft), action=action)
        return status_of(fake, "p1")

    def test_effective_action(self) -> None:
        draft = {"draft": True}
        for action in ("opened", "reopened", "synchronize", "edited", "labeled", "converted_to_draft"):
            self.assertEqual(ns.effective_action(action, draft), "draft", action)
        self.assertEqual(ns.effective_action("closed", draft), "closed")
        self.assertEqual(ns.effective_action("ready_for_review", {"draft": False}), "ready_for_review")
        self.assertEqual(ns.effective_action("synchronize", {}), "synchronize")

    def test_opened_draft_moves_in_review_back_to_in_progress(self) -> None:
        self.assertEqual(self.status_after("opened", True, "In Review"), "In Progress")

    def test_push_or_label_on_a_draft_moves_it_to_in_progress(self) -> None:
        self.assertEqual(self.status_after("synchronize", True, "In Review"), "In Progress")
        self.assertEqual(self.status_after("labeled", True, "In Review"), "In Progress")
        self.assertEqual(self.status_after("synchronize", True, "Not started"), "In Progress")

    def test_draft_never_touches_a_terminal_status(self) -> None:
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 x", status="Done")]})
        run_sync(fake, event(draft=True), action="synchronize")
        self.assertEqual(status_of(fake, "p1"), "Done")
        self.assertTrue(all("Status" not in props for _, props in fake.patches))

    def test_ready_pr_moves_to_in_review(self) -> None:
        self.assertEqual(self.status_after("ready_for_review", False, "In Progress"), "In Review")
        self.assertEqual(self.status_after("synchronize", False, "In Progress"), "In Review")

    def test_closed_draft_keeps_the_closed_rule(self) -> None:
        self.assertEqual(self.status_after("closed", True, "In Review"), "In Progress")
        self.assertEqual(self.status_after("closed", True, "Not started"), "Not started")


class LinkAndProgressTest(unittest.TestCase):
    def test_links_already_right_are_not_rewritten(self) -> None:
        story = page("p1", "TS-001 x", status="In Review")
        story["properties"]["Pull Request"]["url"] = "https://github.com/o/r/pull/7"
        story["properties"]["Git Branch"]["rich_text"] = [{"plain_text": "feature/TS-001_x"}]
        fake = FakeNotion({"ds-ts": [story]})
        self.assertEqual(run_sync(fake, event()), 0)
        self.assertEqual(fake.patches, [])

    def test_partial_failure_reports_pages_already_updated(self) -> None:
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 x")], "ds-us": [page("u1", "US-002 y")]},)
        calls = {"n": 0}
        original = fake.__call__

        def flaky(request: Any, timeout: float) -> FakeResponse:
            calls["n"] += 1
            if calls["n"] > 3:  # TS-001 query + its PATCH + task query succeed, then Notion fails
                raise http_error(401)
            return original(request, timeout)

        config = ns.Config.from_env(ENV)
        client = ns.NotionClient(config, transport=flaky, sleep=lambda _s: None)
        with redirect_stdout(io.StringIO()), self.assertRaises(ns.NotionUnavailable) as caught:
            ns.sync(event(title="feat: x (TS-001, US-002)"), "opened", config, client)
        self.assertEqual(caught.exception.updated, 1)


def gh_pr(number: int = 7, state: str = "open", draft: bool = False, merged: bool = False,
          head_repo: str | None = "o/r") -> dict[str, Any]:
    pr = event(draft=draft, merged=merged)["pull_request"]
    pr.update({"number": number, "state": state})
    pr["head"]["repo"] = {"full_name": head_repo} if head_repo else None
    return pr


class ApiModeTest(unittest.TestCase):
    def run_api(self, pr: dict[str, Any] | Exception, number: str = "7",
                fake: FakeNotion | None = None,
                extra: dict[str, Any] | None = None) -> tuple[int, str, FakeNotion, FakeGitHub]:
        fake = fake or FakeNotion({"ds-ts": [page("p1", "TS-001 x")]})
        github = FakeGitHub({"/repos/o/r/pulls/" + number: pr, **(extra or {})})
        env = {**ENV, "PR_NUMBER": number, "GITHUB_REPOSITORY": "o/r", "GITHUB_TOKEN": "gh"}
        config = ns.Config.from_env(env)
        client = ns.NotionClient(config, transport=fake, sleep=lambda _s: None)
        out = io.StringIO()
        with redirect_stdout(out):
            code = ns.main(env, client, github)
        return code, out.getvalue(), fake, github

    def test_reads_the_pr_from_the_api(self) -> None:
        code, out, fake, github = self.run_api(gh_pr())
        self.assertEqual((code, github.paths), (0, ["/repos/o/r/pulls/7"]))
        self.assertEqual(fake.patches[0][1]["Status"], {"status": {"name": "In Review"}})

    def test_state_drives_the_status(self) -> None:
        _, _, fake, _ = self.run_api(gh_pr(draft=True))
        self.assertEqual(fake.patches[0][1]["Status"], {"status": {"name": "In Progress"}})
        _, _, fake, _ = self.run_api(gh_pr(state="closed", merged=True))
        self.assertEqual(fake.patches[0][1]["Status"], {"status": {"name": "In Review"}})

    def test_fork_or_deleted_head_is_skipped(self) -> None:
        for head in ("someone/fork", None):
            code, _, fake, _ = self.run_api(gh_pr(head_repo=head))
            self.assertEqual((code, fake.calls), (0, 0))

    def test_invalid_number_is_rejected_before_any_call(self) -> None:
        for bad in ("0", "7; rm", "../1", "12345678901"):
            code, out, fake, github = self.run_api(gh_pr(), number=bad)
            self.assertEqual((code, github.paths, fake.calls), (0, [], 0))
            self.assertIn("::warning::Invalid PR_NUMBER", out)

    def test_github_api_down_is_a_warning(self) -> None:
        code, out, fake, _ = self.run_api(ns.GitHubUnavailable("GET /x -> URLError"))
        self.assertEqual((code, fake.calls), (0, 0))
        self.assertIn("::warning::GitHub API unavailable", out)


def merged_pr(number: int, title: str, branch: str, qa_ok: bool, merged_at: str = "2026-12-10T10:00:00Z",
              base: str = "develop") -> dict[str, Any]:
    pr = gh_pr(number=number, state="closed", merged=True)
    pr.update({"title": title, "merged_at": merged_at, "body": "",
               "labels": [{"name": "qa:ok"}] if qa_ok else [{"name": "qa:ko"}]})
    pr["head"]["ref"] = branch
    pr["base"]["ref"] = base
    return pr


def release_pr(number: int = 50, merged_at: str = "2026-12-12T10:00:00Z") -> dict[str, Any]:
    pr = gh_pr(number=number, state="closed", merged=True)
    pr.update({"title": "release", "merged_at": merged_at, "labels": []})
    pr["head"]["ref"] = "develop"
    pr["base"]["ref"] = "main"
    return pr


class TaskAndReleaseTest(unittest.TestCase):
    def notion(self) -> FakeNotion:
        return FakeNotion({
            "ds-ts": [page("p1", "TS-001 Story", status="In Progress"),
                      page("p2", "TS-002 Story without tasks", status="In Review")],
            "ds-task": [task("t1", "TASK-010 first", status="In Review"),
                        task("t2", "TASK-011 second", status="In Review"),
                        task("t3", "TASK-012 dropped", status="Cancelled")],
        })

    def release_routes(self, shipped: list[dict[str, Any]]) -> dict[str, Any]:
        routes: dict[str, Any] = {"/repos/o/r/pulls/50/commits": [{"sha": f"c{p['number']}"} for p in shipped]}
        for p in shipped:
            routes[f"/repos/o/r/commits/c{p['number']}/pulls"] = [p]
        return routes

    def test_task_pr_moves_task_and_starts_the_parent_story(self) -> None:
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 Story")],
                           "ds-task": [task("t1", "TASK-010 first")]})
        pr = gh_pr()
        pr.update({"title": "feat: x (TASK-010)"})
        pr["head"]["ref"] = "feature/TASK-010_x"
        ApiModeTest.run_api(self, pr, fake=fake)
        self.assertEqual(status_of(fake, "t1"), "In Review")
        self.assertEqual(status_of(fake, "p1"), "In Progress")

    def test_release_marks_qa_ok_tasks_done_and_rolls_up(self) -> None:
        fake = self.notion()
        shipped = [merged_pr(11, "feat: a (TASK-010)", "feature/TASK-010_a", qa_ok=True),
                   merged_pr(12, "feat: b (TASK-011)", "feature/TASK-011_b", qa_ok=True)]
        code, out, _, _ = ApiModeTest.run_api(self, release_pr(), number="50", fake=fake,
                                              extra=self.release_routes(shipped))
        self.assertEqual(code, 0)
        self.assertEqual((status_of(fake, "t1"), status_of(fake, "t2")), ("Done", "Done"))
        self.assertEqual(status_of(fake, "t3"), "Cancelled")
        self.assertEqual(status_of(fake, "p1"), "Done")  # all tasks finished, some Done

    def test_release_without_qa_ok_waits(self) -> None:
        fake = self.notion()
        shipped = [merged_pr(11, "feat: a (TASK-010)", "feature/TASK-010_a", qa_ok=True),
                   merged_pr(12, "feat: b (TASK-011)", "feature/TASK-011_b", qa_ok=False)]
        _, out, _, _ = ApiModeTest.run_api(self, release_pr(), number="50", fake=fake,
                                           extra=self.release_routes(shipped))
        self.assertEqual((status_of(fake, "t1"), status_of(fake, "t2")), ("Done", "In Review"))
        self.assertEqual(status_of(fake, "p1"), "In Progress")  # one task still open
        self.assertIn("Waiting for QA::PRs [12]", out)

    def test_story_without_tasks_is_done_on_release(self) -> None:
        fake = self.notion()
        shipped = [merged_pr(13, "fix: c (TS-002)", "bugfix/TS-002_c", qa_ok=True)]
        ApiModeTest.run_api(self, release_pr(), number="50", fake=fake, extra=self.release_routes(shipped))
        self.assertEqual(status_of(fake, "p2"), "Done")

    def test_all_tasks_cancelled_does_not_close_the_story(self) -> None:
        fake = FakeNotion({"ds-ts": [page("p1", "TS-001 Story", status="In Progress")],
                           "ds-task": [task("t3", "TASK-012 dropped", status="Cancelled")]})
        shipped = [merged_pr(14, "feat: d (TASK-012)", "feature/TASK-012_d", qa_ok=True)]
        ApiModeTest.run_api(self, release_pr(), number="50", fake=fake, extra=self.release_routes(shipped))
        self.assertEqual(status_of(fake, "t3"), "Cancelled")
        self.assertEqual(status_of(fake, "p1"), "In Progress")

    def test_late_qa_after_release_marks_done(self) -> None:
        fake = self.notion()
        pr = merged_pr(11, "feat: a (TASK-010)", "feature/TASK-010_a", qa_ok=True)
        pr["number"] = 7
        routes = {"/repos/o/r/pulls": [release_pr(merged_at="2026-12-12T10:00:00Z")]}
        ApiModeTest.run_api(self, pr, fake=fake, extra=routes)
        self.assertEqual(status_of(fake, "t1"), "Done")

    def test_qa_ok_before_any_release_is_not_done(self) -> None:
        fake = self.notion()
        pr = merged_pr(11, "feat: a (TASK-010)", "feature/TASK-010_a", qa_ok=True,
                       merged_at="2026-12-13T10:00:00Z")
        pr["number"] = 7
        routes = {"/repos/o/r/pulls": [release_pr(merged_at="2026-12-12T10:00:00Z")]}
        ApiModeTest.run_api(self, pr, fake=fake, extra=routes)
        self.assertEqual(status_of(fake, "t1"), "In Review")

    def test_non_release_pr_to_main_does_nothing(self) -> None:
        fake = self.notion()
        pr = release_pr()
        pr["head"]["ref"] = "feature/x"
        code, _, _, github = ApiModeTest.run_api(self, pr, number="50", fake=fake)
        self.assertEqual((code, fake.patches, github.paths), (0, [], ["/repos/o/r/pulls/50"]))

    def test_release_is_idempotent(self) -> None:
        fake = self.notion()
        shipped = [merged_pr(11, "feat: a (TASK-010)", "feature/TASK-010_a", qa_ok=True)]
        routes = self.release_routes(shipped)
        ApiModeTest.run_api(self, release_pr(), number="50", fake=fake, extra=routes)
        first = len(fake.patches)
        ApiModeTest.run_api(self, release_pr(), number="50", fake=fake, extra=routes)
        self.assertEqual(len(fake.patches), first)


class MainTest(unittest.TestCase):
    def run_main(self, env: dict[str, str], evt: dict[str, Any], client: ns.NotionClient | None = None) -> tuple[int, str]:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(evt, handle)
        try:
            out = io.StringIO()
            with redirect_stdout(out):
                code = ns.main({**env, "GITHUB_EVENT_PATH": handle.name, "GITHUB_EVENT_ACTION": "opened"}, client)
            return code, out.getvalue()
        finally:
            os.unlink(handle.name)

    def test_missing_token_is_a_warning_not_a_failure(self) -> None:
        code, out = self.run_main({k: v for k, v in ENV.items() if k != "NOTION_API_KEY"}, event())
        self.assertEqual(code, 0)
        self.assertIn("::warning::NOTION_API_KEY", out)

    def test_notion_outage_is_a_warning_not_a_failure(self) -> None:
        config = ns.Config.from_env(ENV)
        fake = FakeNotion({}, failures=[http_error(502)] * ns.MAX_ATTEMPTS)
        code, out = self.run_main(ENV, event(), ns.NotionClient(config, transport=fake, sleep=lambda _s: None))
        self.assertEqual(code, 0)
        self.assertIn("::warning title=Notion sync incomplete::", out)
        self.assertNotIn("test-token", out)


if __name__ == "__main__":
    unittest.main()
