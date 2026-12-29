#!/usr/bin/env python3
"""Sync pull-request lifecycle metadata to the project's Notion backlog.

Two modes:
- API mode (workflow_run, ADR-0015 in ai-company-os): PR_NUMBER is set by a job that runs from
  develop with the secret in a branch-restricted environment; the PR is read from the GitHub API
  (GITHUB_REPOSITORY, GITHUB_TOKEN), never from PR-controlled code or payload.
- Event mode: the pull_request event payload (GITHUB_EVENT_PATH).
The file is identical in MikeCorpTrade/ai-company-os and MikeCorpTrade/wealth-quest.

Contract (docs/NOTION_INTEGRATION.md; ADR-0016 in ai-company-os, ADR-0009 in wealth-quest):
- GitHub -> Notion only. IDs (US/TS/BUG/TASK-NNN) come from the PR title, the source branch and
  explicit "Notion: <ID>" lines in the PR body, never from free text.
- Identity = the "Canonical ID" property, and nothing else (no title, no numeric Notion ID, no
  parent ID). A reference resolves only inside the data source of its prefix (US -> User Stories,
  TS -> Technical Stories, BUG -> Bugs, TASK -> Tasks) AND the configured Notion project.
  No record -> unmatched; several records -> ambiguous and NOT updated. Both are reported.
  Records are never created or deleted.
- A Task (TASK-NNN) is its own record; its "Related ..." relations are its parents.
- Statuses follow each database's own options (STATUS_CONTRACTS). A status of the database's
  "complete" group is terminal: it is never changed again, by any event.
- PR into develop: links (PR URL, branch) on the records the PR names. An open draft PR = In
  Progress (from any non-terminal status, In Review included); a PR ready for review = In Review
  (forward only); merged into develop = In Review; a Task's parents move to In Progress.
- Done: a Task is Done when the PR that names it carries the QA label "qa:ok" AND is shipped by a
  merged release PR develop -> main (whichever comes last). US and TS are never auto-closed:
  completing their Tasks is technical progress, not product acceptance. Their Done status is
  assigned manually in Notion after every acceptance criterion is verified. Bugs retain the
  automated QA + release closure rule; a Bug's done status is Closed.
- Notion or GitHub being unreachable, rate-limited, misconfigured or answering with a non-JSON
  body never fails the job: it reports a warning and exits 0. Programming errors still fail.

Standard library only; tested by test_notion_sync.py (mocked Notion API, production-shaped
fixtures in fixtures/notion_rows.json).
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

API = "https://api.notion.com/v1"
DEFAULT_VERSION = "2025-09-03"
ID_PROPERTY = "Canonical ID"  # sole identity of a backlog record (rich_text)
PROJECT_PROPERTY = "Project"
QA_OK_LABEL = "qa:ok"  # QA verdict on a PR merged into develop
MAX_ATTEMPTS = 4
MAX_BACKOFF_SECONDS = 20.0

# US-012, TS-005, BUG-003, TASK-042. Not preceded by a letter/digit, not followed by a digit, so
# "feature/TASK-042_ci" matches but "XTS-005" and "TS-0051" do not.
ID_RE = re.compile(r"(?<![A-Za-z0-9])(US|TS|BUG|TASK)-(\d{3})(?!\d)", re.IGNORECASE)
NOTION_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?\**notion\**\s*:(.*)$", re.IGNORECASE | re.MULTILINE)
UUID_RE = re.compile(r"^[0-9a-f]{32}$")

BACKLOG = "Backlog"
READY = "Ready"
IN_PROGRESS = "In Progress"
IN_REVIEW = "In Review"
BLOCKED = "Blocked"
DONE = "Done"
CANCELLED = "Cancelled"
OPEN = "Open"
CONFIRMED = "Confirmed"
RESOLVED = "Resolved"
CLOSED = "Closed"
WONT_FIX = "Won\u2019t Fix"  # typographic apostrophe, exactly as in Notion
RANK = {IN_PROGRESS: 1, IN_REVIEW: 2}


@dataclass(frozen=True)
class StatusContract:
    """One database's status options. `terminal` = Notion's "complete" group."""

    options: tuple[str, ...]
    terminal: frozenset[str]
    done: str  # written by the release sync
    rollback: str  # PR closed without merge, from In Progress / In Review


STORY_OPTIONS = (BACKLOG, READY, IN_PROGRESS, IN_REVIEW, BLOCKED, DONE, CANCELLED)
STATUS_CONTRACTS: dict[str, StatusContract] = {
    "US": StatusContract(STORY_OPTIONS, frozenset({DONE, CANCELLED}), DONE, IN_PROGRESS),
    "TS": StatusContract(STORY_OPTIONS, frozenset({DONE, CANCELLED}), DONE, IN_PROGRESS),
    "TASK": StatusContract(
        (BACKLOG, READY, IN_PROGRESS, IN_REVIEW, BLOCKED, DONE), frozenset({DONE}), DONE, IN_PROGRESS
    ),
    "BUG": StatusContract(
        (OPEN, CONFIRMED, IN_PROGRESS, IN_REVIEW, RESOLVED, CLOSED, WONT_FIX),
        frozenset({RESOLVED, CLOSED, WONT_FIX}),
        CLOSED,
        OPEN,
    ),
}

# Task -> parent relation, by parent kind.
RELATION_BY_KIND = {
    "US": "Related User Story",
    "TS": "Related Technical Story",
    "BUG": "Related Bug",
}


class NotionUnavailable(Exception):
    """Notion could not be reached or refused the request; the sync stops."""

    report: "Report | None" = None  # progress before the failure (set by sync())


class NotionNotFound(NotionUnavailable):
    """404: the page does not exist or is not shared with the integration."""


@dataclass(frozen=True)
class Config:
    token: str
    project_id: str  # 32 lowercase hex digits, no dashes
    data_sources: dict[str, str]
    version: str = DEFAULT_VERSION

    @staticmethod
    def from_env(env: dict[str, str]) -> "Config":
        return Config(
            token=env.get("NOTION_API_KEY", ""),
            project_id=normalize_id(env.get("NOTION_PROJECT_PAGE_ID", "")),
            data_sources={
                "US": env.get("NOTION_USER_STORIES_DATA_SOURCE_ID", ""),
                "TS": env.get("NOTION_TECH_STORIES_DATA_SOURCE_ID", ""),
                "BUG": env.get("NOTION_BUGS_DATA_SOURCE_ID", ""),
                "TASK": env.get("NOTION_TASKS_DATA_SOURCE_ID", ""),
            },
            version=env.get("NOTION_VERSION") or DEFAULT_VERSION,
        )


# --------------------------------------------------------------------------- pure rules


def normalize_id(value: str) -> str:
    return (value or "").replace("-", "").strip().lower()


def dashed(uuid: str) -> str:
    """32 hex digits -> 8-4-4-4-12, the form Notion filters expect."""
    u = normalize_id(uuid)
    return f"{u[:8]}-{u[8:12]}-{u[12:16]}-{u[16:20]}-{u[20:]}" if len(u) == 32 else u


def extract_ids(title: str, branch: str, body: str) -> list[str]:
    """Backlog IDs from the PR title, branch and explicit 'Notion:' body lines."""
    sources = [title, branch, *NOTION_LINE_RE.findall(body or "")]
    found = {f"{kind.upper()}-{num}" for text in sources for kind, num in ID_RE.findall(text)}
    return sorted(found)


def kind_of(identifier: str) -> str:
    return identifier.split("-", 1)[0]


def _text(prop: dict[str, Any], key: str) -> str:
    return "".join(
        part.get("plain_text") or (part.get("text") or {}).get("content", "")
        for part in prop.get(key) or []
    )


def canonical_id(page: dict[str, Any]) -> str:
    """The record's Canonical ID ("" when empty or not a rich_text property)."""
    prop = page.get("properties", {}).get(ID_PROPERTY)
    if not isinstance(prop, dict) or prop.get("type", "rich_text") != "rich_text":
        return ""
    return _text(prop, "rich_text").strip()


def belongs_to_project(page: dict[str, Any], project_id: str) -> bool:
    relation = page.get("properties", {}).get(PROJECT_PROPERTY, {}).get("relation", []) or []
    return bool(project_id) and any(normalize_id(item.get("id", "")) == project_id for item in relation)


def in_data_source(page: dict[str, Any], data_source_id: str) -> bool:
    parent = page.get("parent") or {}
    return bool(data_source_id) and normalize_id(parent.get("data_source_id", "")) == normalize_id(
        data_source_id
    )


def is_live(page: dict[str, Any]) -> bool:
    return not page.get("archived") and not page.get("in_trash")


def current_status(page: dict[str, Any]) -> str | None:
    prop = page.get("properties", {}).get("Status")
    if not isinstance(prop, dict) or prop.get("type") != "status":
        return None
    return (prop.get("status") or {}).get("name", "")


def is_terminal(kind: str, status: str | None) -> bool:
    return status is not None and status in STATUS_CONTRACTS[kind].terminal


def next_status(kind: str, action: str, merged: bool, draft: bool, current: str) -> str | None:
    """The status to write, or None to leave the page unchanged.

    - A terminal status (the database's "complete" group) is never touched, and neither is a
      status the database does not define (renamed option...).
    - Open/ready PR -> In Review; draft PR -> In Progress; merged -> In Review (a merge is not
      acceptance: Done comes from the release sync).
    - Otherwise the sync only moves forward, except two explicit rollbacks of a state it set
      itself: a PR converted back to draft, and a PR closed without merge.
    """
    contract = STATUS_CONTRACTS[kind]
    if current in contract.terminal or current not in contract.options:
        return None
    current_rank = RANK.get(current, 0)

    if action == "closed" and not merged:
        if current_rank == 0:
            return None
        return contract.rollback if contract.rollback != current else None
    if action in ("converted_to_draft", "draft"):
        return IN_PROGRESS if current != IN_PROGRESS else None

    target = IN_REVIEW if (merged or not draft) else IN_PROGRESS
    return target if RANK[target] > current_rank else None


def link_properties(page: dict[str, Any], pr_url: str, branch: str) -> dict[str, Any]:
    """PR URL and branch to write; values that are already right are not rewritten."""
    present = page.get("properties", {})
    props: dict[str, Any] = {}
    if "Pull Request" in present and (present["Pull Request"] or {}).get("url") != pr_url:
        props["Pull Request"] = {"url": pr_url}
    if "Git Branch" in present and _text(present["Git Branch"] or {}, "rich_text") != branch[:2000]:
        props["Git Branch"] = {"rich_text": [{"type": "text", "text": {"content": branch[:2000]}}]}
    return props


# --------------------------------------------------------------------------- Notion client

Transport = Callable[[urllib.request.Request, float], Any]


def _default_transport(request: urllib.request.Request, timeout: float) -> Any:
    # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
    return urllib.request.urlopen(request, timeout=timeout)  # noqa: S310 - fixed https host # nosec B310


class NotionClient:
    def __init__(
        self,
        config: Config,
        transport: Transport = _default_transport,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._config = config
        self._transport = transport
        self._sleep = sleep

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        for attempt in range(1, MAX_ATTEMPTS + 1):
            request = urllib.request.Request(
                API + path,
                data=payload,
                method=method,
                headers={
                    "Authorization": f"Bearer {self._config.token}",
                    "Notion-Version": self._config.version,
                    "Content-Type": "application/json",
                },
            )
            try:
                with self._transport(request, 25) as response:
                    return json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as error:
                retryable = error.code == 429 or error.code >= 500
                if error.code == 404:
                    raise NotionNotFound(f"{method} {path.split('/')[1]} -> HTTP 404") from None
                if not retryable or attempt == MAX_ATTEMPTS:
                    raise NotionUnavailable(f"{method} {path} -> HTTP {error.code} ({_error_code(error)})") from None
                self._sleep(_backoff(attempt, error.headers.get("Retry-After") if error.headers else None))
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
                # ValueError covers a truncated or non-JSON body (proxy error page...):
                # JSONDecodeError and UnicodeDecodeError are both ValueError subclasses.
                if attempt == MAX_ATTEMPTS:
                    raise NotionUnavailable(f"{method} {path} -> {type(error).__name__}") from None
                self._sleep(_backoff(attempt, None))
        raise AssertionError("unreachable")

    def query(self, data_source_id: str, filter_: dict[str, Any]) -> list[dict[str, Any]]:
        pages: list[dict[str, Any]] = []
        cursor: str | None = None
        while True:
            body: dict[str, Any] = {"filter": filter_, "page_size": 100}
            if cursor:
                body["start_cursor"] = cursor
            result = self.request("POST", f"/data_sources/{data_source_id}/query", body)
            pages.extend(result.get("results", []))
            cursor = result.get("next_cursor")
            if not result.get("has_more") or not cursor:
                return pages

    def get_page(self, page_id: str) -> dict[str, Any]:
        return self.request("GET", f"/pages/{page_id}")

    def update(self, page_id: str, properties: dict[str, Any]) -> None:
        self.request("PATCH", f"/pages/{page_id}", {"properties": properties})


def _error_code(error: urllib.error.HTTPError) -> str:
    """Notion's machine-readable error code only (no response body in the logs)."""
    try:
        return str(json.loads(error.read().decode("utf-8")).get("code", "unknown"))
    except Exception:  # noqa: BLE001 - any unreadable body
        return "unknown"


def _backoff(attempt: int, retry_after: str | None) -> float:
    if retry_after:
        try:
            return min(max(float(retry_after), 0.0), MAX_BACKOFF_SECONDS)
        except ValueError:
            pass
    return min(2.0 ** (attempt - 1), MAX_BACKOFF_SECONDS)


# --------------------------------------------------------------------------- sync


GITHUB_API = "https://api.github.com"
PR_NUMBER_RE = re.compile(r"^[1-9][0-9]{0,8}$")
MAX_RELEASE_COMMIT_PAGES = 3  # GitHub lists at most 250 commits per PR

GitHubGet = Callable[[str], Any]  # API path -> parsed JSON


class GitHubUnavailable(Exception):
    """The GitHub API could not be reached or refused the request."""


def github_client(token: str) -> GitHubGet:
    def get(path: str) -> Any:
        request = urllib.request.Request(
            GITHUB_API + path,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
            with urllib.request.urlopen(request, timeout=25) as response:  # noqa: S310 - fixed host # nosec B310
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            raise GitHubUnavailable(f"GET {path.split('?')[0]} -> {type(error).__name__}") from None

    return get


@dataclass
class Report:
    """What one run resolved and wrote: the basis of the final summary (never "silent success")."""

    matched: set[str] = field(default_factory=set)
    unmatched: dict[str, str] = field(default_factory=dict)  # ID -> reason
    ambiguous: dict[str, int] = field(default_factory=dict)  # ID -> number of records
    updated: int = 0
    terminal_kept: set[str] = field(default_factory=set)

    @property
    def unresolved(self) -> bool:
        return bool(self.unmatched or self.ambiguous)

    def counts(self) -> str:
        return (
            f"{len(self.matched)} matched, {len(self.unmatched)} unmatched, "
            f"{len(self.ambiguous)} ambiguous, {self.updated} page(s) updated"
        )


@dataclass(frozen=True)
class Resolution:
    identifier: str
    page: dict[str, Any] | None  # set only when exactly one record matched


@dataclass
class Run:
    """One sync run: Notion and GitHub clients, resolution cache and report."""

    config: Config
    client: NotionClient
    github: GitHubGet | None = None
    repo: str = ""
    report: Report = field(default_factory=Report)
    resolved: dict[str, Resolution] = field(default_factory=dict)
    # Pages this run set to their done status: counted as done by roll_up even if Notion's query
    # index has not caught up yet, and never written twice in one run.
    done_ids: set[str] = field(default_factory=set)

    def update(self, page_id: str, props: dict[str, Any]) -> None:
        self.client.update(page_id, props)
        self.report.updated += 1


def has_label(pr: dict[str, Any], name: str) -> bool:
    return any((label or {}).get("name") == name for label in pr.get("labels") or [])


def sync(
    event: dict[str, Any],
    action: str,
    config: Config,
    client: NotionClient,
    github: GitHubGet | None = None,
    repo: str = "",
) -> Report:
    """Apply one pull_request event. Returns what was resolved and updated."""
    run = Run(config, client, github, repo)
    try:
        _sync(run, event, action)
    except NotionUnavailable as error:
        error.report = run.report
        raise
    return run.report


def _sync(run: Run, event: dict[str, Any], action: str) -> None:
    pr = event.get("pull_request") or {}
    base = (pr.get("base") or {}).get("ref")
    merged = bool(pr.get("merged") or pr.get("merged_at"))

    if base == "main":
        if merged and (pr.get("head") or {}).get("ref") == "develop":
            release(run, pr)
        else:
            print("PR to main that is not a merged release from develop; nothing to sync.")
        return
    if base != "develop":
        print("PR does not target develop or main; nothing to sync.")
        return

    develop_sync(run, pr, effective_action(action, pr))
    if merged and has_label(pr, QA_OK_LABEL) and released_after(run, pr):
        # QA said OK after the release that shipped this PR: Done now.
        print(f"PR #{pr.get('number')}: {QA_OK_LABEL} and already released; marking Done.")
        apply_done(run, pr)


def effective_action(action: str, pr: dict[str, Any]) -> str:
    """An open draft PR is handled as "draft" whatever the event (opened, synchronize, labeled...).

    Same rule in both modes: event mode (pull_request payload) and API mode (action_from_pr).
    The item is then In Progress from any non-terminal status, In Review included.
    """
    if action != "closed" and pr.get("draft"):
        return "draft"
    return action


def resolve(run: Run, identifier: str) -> Resolution:
    """The one record whose Canonical ID is `identifier`, in its data source and this project."""
    if identifier in run.resolved:
        return run.resolved[identifier]
    kind = kind_of(identifier)
    source = run.config.data_sources.get(kind, "")
    page: dict[str, Any] | None = None
    if not source:
        run.report.unmatched[identifier] = f"no data source configured for {kind}"
        print(f"::notice::{identifier}: no data source configured for {kind}; unmatched.")
    else:
        candidates = run.client.query(
            source,
            {
                "and": [
                    {"property": ID_PROPERTY, "rich_text": {"equals": identifier}},
                    {"property": PROJECT_PROPERTY, "relation": {"contains": dashed(run.config.project_id)}},
                ]
            },
        )
        # The query narrows; these checks decide (exact ID, right database, right project, live).
        pages = [
            p
            for p in candidates
            if canonical_id(p) == identifier
            and in_data_source(p, source)
            and belongs_to_project(p, run.config.project_id)
            and is_live(p)
        ]
        if not pages:
            run.report.unmatched[identifier] = "no record with this Canonical ID in this project"
            print(f"::notice::{identifier}: no record with this Canonical ID in this Notion project.")
        elif len(pages) > 1:
            run.report.ambiguous[identifier] = len(pages)
            print(f"::warning::{identifier}: {len(pages)} records share this Canonical ID; none updated.")
        else:
            page = pages[0]
            run.report.matched.add(identifier)
    resolution = Resolution(identifier, page)
    run.resolved[identifier] = resolution
    return resolution


def develop_sync(run: Run, pr: dict[str, Any], action: str) -> None:
    """PR into develop: links and forward-only statuses on the named records; a Task's parents
    move to In Progress. Records the PR does not name (a story's Tasks...) are never touched."""
    branch = (pr.get("head") or {}).get("ref", "")
    identifiers = extract_ids(pr.get("title", ""), branch, pr.get("body") or "")
    if not identifiers:
        print("No US/TS/BUG/TASK-NNN in the PR title, branch or 'Notion:' lines; nothing to sync.")
        return

    merged = bool(pr.get("merged") or pr.get("merged_at"))
    draft = bool(pr.get("draft"))
    pr_url = pr.get("html_url", "")
    print(f"PR #{pr.get('number')} action={action} merged={merged} draft={draft} ids={identifiers}")

    for identifier in identifiers:
        page = resolve(run, identifier).page
        if page is None:
            continue
        kind = kind_of(identifier)
        props = link_properties(page, pr_url, branch)
        status = current_status(page)
        if status is not None:
            target = next_status(kind, action, merged, draft, status)
            if target:
                props["Status"] = {"status": {"name": target}}
                print(f"{identifier}: status {status!r} -> {target!r}")
            else:
                if is_terminal(kind, status):
                    run.report.terminal_kept.add(identifier)
                print(f"{identifier}: status {status!r} kept")
        if props:
            run.update(page["id"], props)

        if kind == "TASK" and (action != "closed" or merged):
            for parent_kind, parent in task_parents(run, page):
                start_parent(run, parent_kind, parent)


def task_parents(run: Run, task: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """(kind, page) of the stories and bugs a Task belongs to, through its relations only.

    A related page is used only when it is live, in the data source of its relation's kind and
    in this project; anything else is skipped with a notice.
    """
    props = task.get("properties", {})
    parents: list[tuple[str, dict[str, Any]]] = []
    for kind, relation in RELATION_BY_KIND.items():
        for item in (props.get(relation) or {}).get("relation") or []:
            if not item.get("id"):
                continue
            try:
                parent = run.client.get_page(item["id"])
            except NotionNotFound:
                print(f"::notice::{canonical_id(task) or 'Task'}: related {kind} {item['id']} is not "
                      "shared with the integration or no longer exists; skipped.")
                continue
            if (
                in_data_source(parent, run.config.data_sources.get(kind, ""))
                and belongs_to_project(parent, run.config.project_id)
                and is_live(parent)
            ):
                parents.append((kind, parent))
            else:
                print(f"::notice::{canonical_id(task) or 'Task'}: related {kind} {item['id']} is not "
                      "a live record of this project; skipped.")
    return parents


def label_of(kind: str, page: dict[str, Any]) -> str:
    return canonical_id(page) or f"{kind} {page.get('id', '?')}"


def start_parent(run: Run, kind: str, parent: dict[str, Any]) -> None:
    """A story or bug whose Task is being worked on moves to In Progress (never backwards)."""
    status = current_status(parent)
    contract = STATUS_CONTRACTS[kind]
    if status is None or status not in contract.options or status in contract.terminal:
        return
    if RANK.get(status, 0) > 0:
        return
    run.update(parent["id"], {"Status": {"status": {"name": IN_PROGRESS}}})
    print(f"{label_of(kind, parent)} (parent): status {status!r} -> {IN_PROGRESS!r}")


def child_tasks(run: Run, parent: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    """The live Tasks of this project whose relation points at `parent`."""
    source = run.config.data_sources.get("TASK", "")
    if not source or kind not in RELATION_BY_KIND:
        return []
    tasks = run.client.query(
        source,
        {
            "and": [
                {"property": RELATION_BY_KIND[kind], "relation": {"contains": parent["id"]}},
                {"property": PROJECT_PROPERTY, "relation": {"contains": dashed(run.config.project_id)}},
            ]
        },
    )
    return [
        t
        for t in tasks
        if in_data_source(t, source) and belongs_to_project(t, run.config.project_id) and is_live(t)
    ]


def set_done(run: Run, kind: str, page: dict[str, Any], label: str) -> None:
    """Write the database's done status (Done; Closed for a Bug), unless terminal or unknown."""
    if normalize_id(page["id"]) in run.done_ids:
        return
    status = current_status(page)
    contract = STATUS_CONTRACTS[kind]
    if status is None or status not in contract.options or status in contract.terminal:
        if status in contract.terminal:
            run.report.terminal_kept.add(label)
        print(f"{label}: status {status!r} kept")
        return
    run.update(page["id"], {"Status": {"status": {"name": contract.done}}})
    run.done_ids.add(normalize_id(page["id"]))
    print(f"{label}: status {status!r} -> {contract.done!r}")


def roll_up_bug(run: Run, parent: dict[str, Any]) -> None:
    """A Bug with Tasks is closed only when every Task is Done."""
    tasks = child_tasks(run, parent, "BUG")
    if not tasks:
        return
    if not all(
        normalize_id(t["id"]) in run.done_ids or is_terminal("TASK", current_status(t)) for t in tasks
    ):
        print(f"{label_of('BUG', parent)}: {len(tasks)} task(s), not all Done; status kept.")
        return
    set_done(run, "BUG", parent, f"{label_of('BUG', parent)} (all tasks Done)")


def apply_done(run: Run, pr: dict[str, Any]) -> None:
    """Released and QA OK: close shipped Tasks and Bugs; US/TS still require product acceptance.

    Task completion and release prove technical delivery only. They cannot prove that every
    business acceptance criterion is satisfied, so only a human product owner may set a US/TS Done
    status directly in Notion.
    """
    branch = (pr.get("head") or {}).get("ref", "")
    for identifier in extract_ids(pr.get("title", ""), branch, pr.get("body") or ""):
        page = resolve(run, identifier).page
        if page is None:
            continue
        kind = kind_of(identifier)
        if kind == "TASK":
            set_done(run, kind, page, identifier)
            for parent_kind, parent in task_parents(run, page):
                if parent_kind == "BUG":
                    roll_up_bug(run, parent)
                else:
                    print(
                        f"{label_of(parent_kind, parent)}: task delivered; "
                        "product acceptance remains pending in Notion."
                    )
        elif kind == "BUG":
            if child_tasks(run, page, kind):
                roll_up_bug(run, page)
            else:
                set_done(run, kind, page, identifier)
        else:
            print(
                f"{identifier}: technical delivery recorded; US/TS Done requires "
                "explicit product acceptance in Notion."
            )


def released_after(run: Run, pr: dict[str, Any]) -> bool:
    """True when a release PR develop -> main was merged after this PR was merged into develop."""
    merged_at = pr.get("merged_at") or ""
    if not run.github or not run.repo or not merged_at:
        return False
    releases = run.github(
        f"/repos/{run.repo}/pulls?state=closed&base=main&sort=updated&direction=desc&per_page=50"
    )
    return any(
        (r.get("head") or {}).get("ref") == "develop" and (r.get("merged_at") or "") > merged_at
        for r in releases or []
    )


def release(run: Run, release_pr: dict[str, Any]) -> None:
    """Release develop -> main merged: every shipped PR with qa:ok has its items marked Done."""
    if not run.github or not run.repo:
        print("::warning::No GitHub API access; release not synced to Notion.")
        return
    number = release_pr.get("number")
    shipped: dict[int, dict[str, Any]] = {}
    for page_no in range(1, MAX_RELEASE_COMMIT_PAGES + 1):
        commits = run.github(f"/repos/{run.repo}/pulls/{number}/commits?per_page=100&page={page_no}")
        for commit in commits or []:
            for pr in run.github(f"/repos/{run.repo}/commits/{commit.get('sha')}/pulls") or []:
                if (pr.get("base") or {}).get("ref") == "develop" and pr.get("merged_at"):
                    shipped[int(pr["number"])] = pr
        if len(commits or []) < 100:
            break

    print(f"Release PR #{number} ships PRs {sorted(shipped)}")
    waiting = []
    for pr_number in sorted(shipped):
        pr = shipped[pr_number]
        if has_label(pr, QA_OK_LABEL):
            apply_done(run, pr)
        else:
            waiting.append(pr_number)
    if waiting:
        print(
            f"::warning title=Waiting for QA::PRs {waiting} are released without '{QA_OK_LABEL}': "
            "their Notion items stay In Review until the QA verdict is OK."
        )


def action_from_pr(pr: dict[str, Any]) -> str:
    """API mode: the PR's current state stands in for the event action."""
    if pr.get("state") == "closed":
        return "closed"
    return "draft" if pr.get("draft") else "opened"


def load_event(
    env: dict[str, str], github: GitHubGet | None
) -> tuple[dict[str, Any] | None, str]:
    number = env.get("PR_NUMBER", "")
    if number:
        repo = env.get("GITHUB_REPOSITORY", "")
        if not PR_NUMBER_RE.match(number) or not repo or github is None:
            print("::warning::Invalid PR_NUMBER or GITHUB_REPOSITORY; Notion sync skipped.")
            return None, ""
        pr = github(f"/repos/{repo}/pulls/{number}")
        if ((pr.get("head") or {}).get("repo") or {}).get("full_name") != repo:
            print("PR from a fork or a deleted branch; nothing to sync.")
            return None, ""
        return {"pull_request": pr}, action_from_pr(pr)

    event_path = env.get("GITHUB_EVENT_PATH", "")
    if not event_path or not os.path.isfile(event_path):
        print("No GitHub event payload; nothing to sync.")
        return None, ""
    with open(event_path, encoding="utf-8") as handle:
        event = json.load(handle)
    return event, env.get("GITHUB_EVENT_ACTION") or event.get("action", "")


def main(
    env: dict[str, str] | None = None,
    client: NotionClient | None = None,
    github: GitHubGet | None = None,
) -> int:
    env = dict(os.environ) if env is None else env
    repo = env.get("GITHUB_REPOSITORY", "")
    if github is None and env.get("GITHUB_TOKEN"):
        github = github_client(env["GITHUB_TOKEN"])
    try:
        event, action = load_event(env, github)
    except GitHubUnavailable as error:
        print(f"::warning::GitHub API unavailable ({error}); Notion sync skipped.")
        return 0
    if not event or not event.get("pull_request"):
        if event is not None:
            print("Event has no pull_request; nothing to sync.")
        return 0

    config = Config.from_env(env)
    if not config.token:
        # Dependabot PRs and repositories without the secret land here.
        print("::warning::NOTION_API_KEY is not available to this run; Notion sync skipped.")
        return 0
    if not UUID_RE.match(config.project_id):
        print("::warning::NOTION_PROJECT_PAGE_ID is missing or not a page ID; Notion sync skipped.")
        return 0

    summary_path = env.get("GITHUB_STEP_SUMMARY", "")
    try:
        report = sync(event, action, config, client or NotionClient(config), github, repo)
    except NotionUnavailable as error:
        partial = error.report or Report()
        print(
            f"::warning title=Notion sync incomplete::{error}. {partial.updated} page(s) were "
            "updated before the failure; re-run the workflow to finish."
        )
        write_summary(summary_path, partial, "incomplete (Notion unavailable)")
        return 0
    except GitHubUnavailable as error:
        print(f"::warning title=Notion sync incomplete::GitHub API unavailable ({error}).")
        return 0
    finish(report, summary_path)
    return 0


def finish(report: Report, summary_path: str = "") -> None:
    """Final status line: success is claimed only when every reference resolved."""
    if report.unresolved:
        details = [f"{i} ({reason})" for i, reason in sorted(report.unmatched.items())]
        details += [f"{i} ({n} records)" for i, n in sorted(report.ambiguous.items())]
        print(
            "::warning title=Notion sync: unresolved references::"
            f"{report.counts()}. Unresolved: {'; '.join(details)}. These references were not "
            "updated: set their Canonical ID in Notion (one record per ID, in this project)."
        )
        print(f"Notion sync finished WITH UNRESOLVED REFERENCES: {report.counts()}.")
        write_summary(summary_path, report, "unresolved references")
    elif report.matched or report.updated:
        print(f"Notion sync complete: {report.counts()}.")
        write_summary(summary_path, report, "complete")


def write_summary(path: str, report: Report, outcome: str) -> None:
    """Markdown job summary (GITHUB_STEP_SUMMARY); IDs and counts only, never page content."""
    if not path:
        return
    lines = [
        f"### Notion sync: {outcome}",
        "",
        "| Matched | Unmatched | Ambiguous | Pages updated |",
        "|---|---|---|---|",
        f"| {len(report.matched)} | {len(report.unmatched)} | {len(report.ambiguous)} | {report.updated} |",
        "",
    ]
    lines += [f"- Unmatched `{i}`: {reason}" for i, reason in sorted(report.unmatched.items())]
    lines += [f"- Ambiguous `{i}`: {n} records, none updated" for i, n in sorted(report.ambiguous.items())]
    if report.terminal_kept:
        lines.append(f"- Terminal, kept: {', '.join(sorted(report.terminal_kept))}")
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    except OSError:
        print("::notice::Could not write the job summary.")


if __name__ == "__main__":
    sys.exit(main())
