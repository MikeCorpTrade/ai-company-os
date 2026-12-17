#!/usr/bin/env python3
"""Sync pull-request lifecycle metadata to the project's Notion backlog.

Two modes:
- API mode (ai-company-os, ADR-0015): PR_NUMBER is set by a workflow_run job that runs from
  develop with the secret in a branch-restricted environment; the PR is read from the GitHub API
  (GITHUB_REPOSITORY, GITHUB_TOKEN), never from PR-controlled code or payload.
- Event mode (wealth-quest): the pull_request event payload (GITHUB_EVENT_PATH).
The file is identical in MikeCorpTrade/ai-company-os and MikeCorpTrade/wealth-quest.

Contract (docs/NOTION_INTEGRATION.md; ADR-0016 in ai-company-os, ADR-0009 in wealth-quest):
- GitHub -> Notion only. IDs (US/TS/BUG/TASK-NNN) come from the PR title, the source branch and
  explicit "Notion: <ID>" lines in the PR body, never from free text. A page is updated only
  when its title starts with the exact ID and it belongs to the configured Notion project.
  Records are never created or deleted.
- PR into develop: links (PR URL, branch). An open draft PR = In Progress (from any
  non-terminal status, In Review included); a PR ready for review = In Review (forward only);
  a Task's parent stories move to In Progress. Merged into develop = In Review.
- Done: a Task is Done when the PR that names it carries the QA label "qa:ok" AND is shipped by
  a merged release PR develop -> main (whichever comes last triggers it). A story is Done when
  all its Tasks are finished (NOTION_TERMINAL_STATUSES) and at least one is Done; a story with
  no Task follows the Task rule itself.
- Any other terminal status (Cancelled...) is never changed.
- Notion or GitHub being unreachable, rate-limited, misconfigured or answering with a non-JSON
  body never fails the job: it reports a warning and exits 0. Programming errors still fail.

Standard library only; tested by test_notion_sync.py (mocked Notion API).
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
DEFAULT_TITLE_PROPERTY = "Name"  # the title column of the four data sources
DEFAULT_TERMINAL = "Done,Cancelled,Canceled,Closed,Won't Do,Archived"
DEFAULT_DONE = "Done"
QA_OK_LABEL = "qa:ok"  # QA verdict on a PR merged into develop (ADR-0016)
MAX_ATTEMPTS = 4
MAX_BACKOFF_SECONDS = 20.0

# US-012, TS-005, BUG-003, TASK-042. Not preceded by a letter/digit, not followed by a digit, so
# "feature/TASK-042_ci" matches but "XTS-005" and "TS-0051" do not.
ID_RE = re.compile(r"(?<![A-Za-z0-9])(US|TS|BUG|TASK)-(\d{3})(?!\d)", re.IGNORECASE)
NOTION_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?\**notion\**\s*:(.*)$", re.IGNORECASE | re.MULTILINE)

IN_PROGRESS = "In Progress"
IN_REVIEW = "In Review"
BUG_OPEN = "Open"
RANK = {IN_PROGRESS: 1, IN_REVIEW: 2}

RELATION_BY_KIND = {
    "US": "Related User Story",
    "TS": "Related Technical Story",
    "BUG": "Related Bug",
}


class NotionUnavailable(Exception):
    """Notion could not be reached or refused the request; the sync stops."""

    updated = 0  # pages already updated before the failure (set by sync())


@dataclass(frozen=True)
class Config:
    token: str
    project_id: str
    data_sources: dict[str, str]
    version: str = DEFAULT_VERSION
    title_property: str = DEFAULT_TITLE_PROPERTY
    done_status: str = DEFAULT_DONE
    terminal_statuses: frozenset[str] = field(default_factory=frozenset)

    @staticmethod
    def from_env(env: dict[str, str]) -> "Config":
        terminal = env.get("NOTION_TERMINAL_STATUSES") or DEFAULT_TERMINAL
        return Config(
            token=env.get("NOTION_API_KEY", ""),
            project_id=env.get("NOTION_PROJECT_PAGE_ID", "").replace("-", "").lower(),
            data_sources={
                "US": env.get("NOTION_USER_STORIES_DATA_SOURCE_ID", ""),
                "TS": env.get("NOTION_TECH_STORIES_DATA_SOURCE_ID", ""),
                "BUG": env.get("NOTION_BUGS_DATA_SOURCE_ID", ""),
                "TASK": env.get("NOTION_TASKS_DATA_SOURCE_ID", ""),
            },
            version=env.get("NOTION_VERSION") or DEFAULT_VERSION,
            title_property=env.get("NOTION_TITLE_PROPERTY") or DEFAULT_TITLE_PROPERTY,
            done_status=env.get("NOTION_DONE_STATUS") or DEFAULT_DONE,
            terminal_statuses=frozenset(
                s.strip().casefold() for s in terminal.split(",") if s.strip()
            ),
        )


# --------------------------------------------------------------------------- pure rules


def extract_ids(title: str, branch: str, body: str) -> list[str]:
    """Backlog IDs from the PR title, branch and explicit 'Notion:' body lines."""
    sources = [title, branch, *NOTION_LINE_RE.findall(body or "")]
    found = {f"{kind.upper()}-{num}" for text in sources for kind, num in ID_RE.findall(text)}
    return sorted(found)


def kind_of(identifier: str) -> str:
    return identifier.split("-", 1)[0]


def page_title(page: dict[str, Any]) -> str:
    for prop in page.get("properties", {}).values():
        if isinstance(prop, dict) and prop.get("type") == "title":
            return "".join(part.get("plain_text", "") for part in prop.get("title", []))
    return ""


def title_matches(title: str, identifier: str) -> bool:
    """True when the title starts with exactly this ID ('TS-001 — x', not 'TS-0012')."""
    head = title.strip()
    if not head.upper().startswith(identifier.upper()):
        return False
    rest = head[len(identifier) :]
    return rest == "" or not rest[0].isalnum()


def belongs_to_project(page: dict[str, Any], project_id: str) -> bool:
    relation = page.get("properties", {}).get("Project", {}).get("relation", []) or []
    return any(item.get("id", "").replace("-", "").lower() == project_id for item in relation)


def current_status(page: dict[str, Any]) -> str | None:
    prop = page.get("properties", {}).get("Status")
    if not isinstance(prop, dict) or prop.get("type") != "status":
        return None
    return (prop.get("status") or {}).get("name", "")


def next_status(
    kind: str,
    action: str,
    merged: bool,
    draft: bool,
    current: str,
    terminal: frozenset[str],
) -> str | None:
    """The status to write, or None to leave the page unchanged.

    - Terminal statuses (Done, Cancelled...) are never touched.
    - Open/ready PR -> In Review; draft PR -> In Progress; merged -> In Review (a merge
      is not acceptance: a person sets Done).
    - Otherwise the sync only moves forward, except two explicit rollbacks of a state it
      set itself: a PR converted back to draft, and a PR closed without merge.
    """
    if current.casefold() in terminal:
        return None
    current_rank = RANK.get(current, 0)

    if action == "closed" and not merged:
        if current_rank == 0:
            return None
        target = BUG_OPEN if kind == "BUG" else IN_PROGRESS
        return target if target != current else None
    if action in ("converted_to_draft", "draft"):
        return IN_PROGRESS if current != IN_PROGRESS else None

    target = IN_REVIEW if (merged or not draft) else IN_PROGRESS
    return target if RANK[target] > current_rank else None


def _rich_text(prop: dict[str, Any]) -> str:
    return "".join(
        part.get("plain_text") or (part.get("text") or {}).get("content", "")
        for part in prop.get("rich_text") or []
    )


def link_properties(page: dict[str, Any], pr_url: str, branch: str) -> dict[str, Any]:
    """PR URL and branch to write; values that are already right are not rewritten."""
    present = page.get("properties", {})
    props: dict[str, Any] = {}
    if "Pull Request" in present and (present["Pull Request"] or {}).get("url") != pr_url:
        props["Pull Request"] = {"url": pr_url}
    if "Git Branch" in present and _rich_text(present["Git Branch"] or {}) != branch[:2000]:
        props["Git Branch"] = {"rich_text": [{"type": "text", "text": {"content": branch[:2000]}}]}
    return props


# --------------------------------------------------------------------------- Notion client

Transport = Callable[[urllib.request.Request, float], Any]


def _default_transport(request: urllib.request.Request, timeout: float) -> Any:
    return urllib.request.urlopen(request, timeout=timeout)  # noqa: S310 - fixed https host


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
            with urllib.request.urlopen(request, timeout=25) as response:  # noqa: S310 - fixed host
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            raise GitHubUnavailable(f"GET {path.split('?')[0]} -> {type(error).__name__}") from None

    return get


@dataclass
class Run:
    """One sync run: Notion and GitHub clients plus the progress counter for error reports."""

    config: Config
    client: NotionClient
    github: GitHubGet | None = None
    repo: str = ""
    changed: int = 0

    def update(self, page_id: str, props: dict[str, Any]) -> None:
        self.client.update(page_id, props)
        self.changed += 1

    def is_terminal(self, status: str | None) -> bool:
        return status is not None and status.casefold() in self.config.terminal_statuses


def has_label(pr: dict[str, Any], name: str) -> bool:
    return any((label or {}).get("name") == name for label in pr.get("labels") or [])


def sync(
    event: dict[str, Any],
    action: str,
    config: Config,
    client: NotionClient,
    github: GitHubGet | None = None,
    repo: str = "",
) -> int:
    """Apply one pull_request event. Returns the number of pages updated."""
    run = Run(config, client, github, repo)
    try:
        _sync(run, event, action)
    except NotionUnavailable as error:
        error.updated = run.changed
        raise
    return run.changed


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


def find_pages(run: Run, identifier: str) -> list[dict[str, Any]]:
    source = run.config.data_sources.get(kind_of(identifier), "")
    if not source:
        print(f"::notice::No data source configured for {kind_of(identifier)}; {identifier} skipped.")
        return []
    candidates = run.client.query(
        source, {"property": run.config.title_property, "title": {"starts_with": identifier}}
    )
    pages = [
        p
        for p in candidates
        if title_matches(page_title(p), identifier) and belongs_to_project(p, run.config.project_id)
    ]
    if not pages:
        print(f"::notice::{identifier}: no matching record in this Notion project.")
    elif len(pages) > 1:
        print(f"::warning::{identifier}: {len(pages)} records match; all are updated.")
    return pages


def develop_sync(run: Run, pr: dict[str, Any], action: str) -> None:
    """PR into develop: links, forward-only statuses; a Task's parents move to In Progress."""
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
        kind = kind_of(identifier)
        for page in find_pages(run, identifier):
            props = link_properties(page, pr_url, branch)
            status = current_status(page)
            if status is not None:
                target = next_status(kind, action, merged, draft, status, run.config.terminal_statuses)
                if target:
                    props["Status"] = {"status": {"name": target}}
                    print(f"{identifier}: status {status!r} -> {target!r}")
                else:
                    print(f"{identifier}: status {status!r} kept")
            if props:
                run.update(page["id"], props)

            if kind == "TASK":
                if action != "closed" or merged:
                    for parent_kind, parent_id in task_parents(page):
                        start_parent(run, parent_kind, parent_id)
            elif run.config.data_sources.get("TASK"):
                for task in child_tasks(run, page, kind):
                    task_props = link_properties(task, pr_url, branch)
                    if task_props:
                        run.update(task["id"], task_props)


def task_parents(task: dict[str, Any]) -> list[tuple[str, str]]:
    """(kind, page id) of the stories and bugs a Task belongs to."""
    props = task.get("properties", {})
    parents: list[tuple[str, str]] = []
    for kind, relation in RELATION_BY_KIND.items():
        for item in (props.get(relation) or {}).get("relation") or []:
            if item.get("id"):
                parents.append((kind, item["id"]))
    return parents


def child_tasks(run: Run, story: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    source = run.config.data_sources.get("TASK", "")
    if not source or kind not in RELATION_BY_KIND:
        return []
    tasks = run.client.query(
        source, {"property": RELATION_BY_KIND[kind], "relation": {"contains": story["id"]}}
    )
    return [t for t in tasks if belongs_to_project(t, run.config.project_id)]


def start_parent(run: Run, kind: str, parent_id: str) -> None:
    """A story whose Task is being worked on moves to In Progress (never backwards)."""
    parent = run.client.get_page(parent_id)
    if not belongs_to_project(parent, run.config.project_id):
        return
    status = current_status(parent)
    if status is None or run.is_terminal(status) or RANK.get(status, 0) > 0:
        return
    run.update(parent_id, {"Status": {"status": {"name": IN_PROGRESS}}})
    print(f"{kind} parent {parent_id}: status {status!r} -> {IN_PROGRESS!r}")


def set_done(run: Run, page: dict[str, Any], label: str) -> None:
    status = current_status(page)
    if status is None or run.is_terminal(status):
        print(f"{label}: status {status!r} kept")
        return
    run.update(page["id"], {"Status": {"status": {"name": run.config.done_status}}})
    print(f"{label}: status {status!r} -> {run.config.done_status!r}")


def roll_up(run: Run, kind: str, story: dict[str, Any]) -> None:
    """A story is Done when all its Tasks are finished and at least one is Done."""
    if not belongs_to_project(story, run.config.project_id):
        return
    tasks = child_tasks(run, story, kind)
    statuses = [current_status(t) for t in tasks]
    done = run.config.done_status.casefold()
    if not tasks or not all(run.is_terminal(s) for s in statuses):
        return
    if not any((s or "").casefold() == done for s in statuses):
        return
    set_done(run, story, f"{kind} {story['id']} (all tasks finished)")


def apply_done(run: Run, pr: dict[str, Any]) -> None:
    """Released and QA OK: the PR's Tasks are Done; stories roll up; a story without Tasks is Done."""
    branch = (pr.get("head") or {}).get("ref", "")
    for identifier in extract_ids(pr.get("title", ""), branch, pr.get("body") or ""):
        kind = kind_of(identifier)
        for page in find_pages(run, identifier):
            if kind == "TASK":
                set_done(run, page, identifier)
                for parent_kind, parent_id in task_parents(page):
                    roll_up(run, parent_kind, run.client.get_page(parent_id))
            elif child_tasks(run, page, kind):
                roll_up(run, kind, page)
            else:
                set_done(run, page, identifier)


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
    if not config.project_id:
        print("::warning::NOTION_PROJECT_PAGE_ID is not set; Notion sync skipped.")
        return 0

    try:
        changed = sync(event, action, config, client or NotionClient(config), github, repo)
    except NotionUnavailable as error:
        print(
            f"::warning title=Notion sync incomplete::{error}. {error.updated} page(s) were "
            "updated before the failure; re-run the workflow to finish."
        )
        return 0
    except GitHubUnavailable as error:
        print(f"::warning title=Notion sync incomplete::GitHub API unavailable ({error}).")
        return 0
    print(f"Notion sync complete: {changed} page(s) updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
