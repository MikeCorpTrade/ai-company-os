#!/usr/bin/env python3
"""Sync pull-request lifecycle metadata to the project's Notion backlog.

Two modes:
- API mode (ai-company-os, ADR-0015): PR_NUMBER is set by a workflow_run job that runs from
  develop with the secret in a branch-restricted environment; the PR is read from the GitHub API
  (GITHUB_REPOSITORY, GITHUB_TOKEN), never from PR-controlled code or payload.
- Event mode (wealth-quest): the pull_request event payload (GITHUB_EVENT_PATH).
MikeCorpTrade/wealth-quest still has the previous copy of this file (event mode only).

Contract (docs/NOTION_INTEGRATION.md):
- GitHub -> Notion only. Notion owns product status; the sync only moves a story or bug
  *forward* to In Progress / In Review and links the PR URL and branch.
- A status listed in NOTION_TERMINAL_STATUSES (Done, Cancelled...) is never changed: Done is
  set by a person after acceptance.
- Backlog IDs (US-NNN, TS-NNN, BUG-NNN) are read from the PR title, the source branch and
  explicit "Notion: <ID>" lines in the PR body, never from free text.
- A page is updated only when its title starts with the exact ID and it belongs to the
  configured Notion project. Records are never created or deleted.
- Notion being unreachable, rate-limited, misconfigured or answering with a non-JSON body
  never fails the check: the job reports a warning and exits 0. Programming errors still fail.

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
MAX_ATTEMPTS = 4
MAX_BACKOFF_SECONDS = 20.0

# US-012, TS-005, BUG-003. Not preceded by a letter/digit, not followed by a digit, so
# "feature/TS-005_ci" matches but "XTS-005" and "TS-0051" do not.
ID_RE = re.compile(r"(?<![A-Za-z0-9])(US|TS|BUG)-(\d{3})(?!\d)", re.IGNORECASE)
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


def sync(event: dict[str, Any], action: str, config: Config, client: NotionClient) -> int:
    """Apply one pull_request event. Returns the number of pages updated."""
    progress = [0]
    try:
        return _sync(event, action, config, client, progress)
    except NotionUnavailable as error:
        error.updated = progress[0]
        raise


def _sync(
    event: dict[str, Any], action: str, config: Config, client: NotionClient, progress: list[int]
) -> int:
    pr = event.get("pull_request") or {}
    if (pr.get("base") or {}).get("ref") != "develop":
        print("PR does not target develop; nothing to sync.")
        return 0

    branch = (pr.get("head") or {}).get("ref", "")
    identifiers = extract_ids(pr.get("title", ""), branch, pr.get("body") or "")
    if not identifiers:
        print("No US/TS/BUG-NNN in the PR title, branch or 'Notion:' lines; nothing to sync.")
        return 0

    merged = bool(pr.get("merged"))
    draft = bool(pr.get("draft"))
    pr_url = pr.get("html_url", "")
    print(f"PR #{pr.get('number')} action={action} merged={merged} draft={draft} ids={identifiers}")

    changed = 0
    for identifier in identifiers:
        kind = kind_of(identifier)
        source = config.data_sources.get(kind, "")
        if not source:
            print(f"::notice::No data source configured for {kind}; {identifier} skipped.")
            continue
        candidates = client.query(
            source, {"property": config.title_property, "title": {"starts_with": identifier}}
        )
        pages = [
            p
            for p in candidates
            if title_matches(page_title(p), identifier) and belongs_to_project(p, config.project_id)
        ]
        if not pages:
            print(f"::notice::{identifier}: no matching record in this Notion project.")
            continue
        if len(pages) > 1:
            print(f"::warning::{identifier}: {len(pages)} records match; all are updated.")

        for page in pages:
            props = link_properties(page, pr_url, branch)
            status = current_status(page)
            if status is not None:
                target = next_status(kind, action, merged, draft, status, config.terminal_statuses)
                if target:
                    props["Status"] = {"status": {"name": target}}
                    print(f"{identifier}: status {status!r} -> {target!r}")
                else:
                    print(f"{identifier}: status {status!r} kept")
            if props:
                client.update(page["id"], props)
                changed += 1
                progress[0] = changed

            if config.data_sources.get("TASK"):
                changed += _link_child_tasks(client, config, page, kind, pr_url, branch)
                progress[0] = changed
    return changed


def _link_child_tasks(
    client: NotionClient, config: Config, parent: dict[str, Any], kind: str, pr_url: str, branch: str
) -> int:
    """Child tasks get the PR link only; their status stays manual."""
    tasks = client.query(
        config.data_sources["TASK"],
        {"property": RELATION_BY_KIND[kind], "relation": {"contains": parent["id"]}},
    )
    changed = 0
    for task in tasks:
        if not belongs_to_project(task, config.project_id):
            continue
        props = link_properties(task, pr_url, branch)
        if props:
            client.update(task["id"], props)
            changed += 1
    return changed


GITHUB_API = "https://api.github.com"
PR_NUMBER_RE = re.compile(r"^[1-9][0-9]{0,8}$")

FetchPr = Callable[[str, str, str], dict[str, Any]]


def fetch_pr(repo: str, number: str, token: str) -> dict[str, Any]:
    """The PR as GitHub has it now (API mode). Network/HTTP errors raise URLError/OSError."""
    request = urllib.request.Request(
        f"{GITHUB_API}/repos/{repo}/pulls/{number}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=25) as response:  # noqa: S310 - fixed https host
        return json.loads(response.read().decode("utf-8"))


def action_from_pr(pr: dict[str, Any]) -> str:
    """API mode: the PR's current state stands in for the event action."""
    if pr.get("state") == "closed":
        return "closed"
    return "draft" if pr.get("draft") else "opened"


def load_event(env: dict[str, str], fetch: FetchPr) -> tuple[dict[str, Any] | None, str]:
    number = env.get("PR_NUMBER", "")
    if number:
        repo = env.get("GITHUB_REPOSITORY", "")
        if not PR_NUMBER_RE.match(number) or not repo:
            print("::warning::Invalid PR_NUMBER or GITHUB_REPOSITORY; Notion sync skipped.")
            return None, ""
        try:
            pr = fetch(repo, number, env.get("GITHUB_TOKEN", ""))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            print(f"::warning::GitHub API unavailable ({type(error).__name__}); Notion sync skipped.")
            return None, ""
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
    fetch: FetchPr = fetch_pr,
) -> int:
    env = dict(os.environ) if env is None else env
    event, action = load_event(env, fetch)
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
        changed = sync(event, action, config, client or NotionClient(config))
    except NotionUnavailable as error:
        print(
            f"::warning title=Notion sync incomplete::{error}. {error.updated} page(s) were "
            "updated before the failure; re-run the workflow to finish."
        )
        return 0
    print(f"Notion sync complete: {changed} page(s) updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
