#!/usr/bin/env python3
"""Sync PR lifecycle metadata to the matching project's Notion backlog.

A merged PR is a review hand-off, not proof of acceptance. Stories, tasks and
bugs remain In Review until their Definition of Done / fix is verified.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from typing import Any

API = "https://api.notion.com/v1"
VERSION = os.getenv("NOTION_VERSION", "2025-09-03")
TOKEN = os.getenv("NOTION_API_KEY", "")
PROJECT_ID = os.getenv("NOTION_PROJECT_PAGE_ID", "").replace("-", "")
DATA_SOURCES = {
    "US": os.getenv("NOTION_USER_STORIES_DATA_SOURCE_ID", ""),
    "TS": os.getenv("NOTION_TECH_STORIES_DATA_SOURCE_ID", ""),
    "BUG": os.getenv("NOTION_BUGS_DATA_SOURCE_ID", ""),
    "TASK": os.getenv("NOTION_TASKS_DATA_SOURCE_ID", ""),
}
ID_RE = re.compile(r"\b(?:US-\d{3}|TS-\d{3}|BUG-\d{3}|B\d{1,2})\b", re.I)


def notion(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    if not TOKEN:
        raise RuntimeError("Missing repository secret NOTION_API_KEY.")
    payload = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        API + path,
        data=payload,
        method=method,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Notion-Version": VERSION,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Notion API {method} {path} failed ({error.code}): {detail}") from error


def search_pages(data_source_id: str, identifier: str) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    cursor = None
    while True:
        body: dict[str, Any] = {
            "filter": {"property": "Name", "title": {"starts_with": identifier}},
            "page_size": 100,
        }
        if cursor:
            body["start_cursor"] = cursor
        result = notion("POST", f"/data_sources/{data_source_id}/query", body)
        pages.extend(result.get("results", []))
        if not result.get("has_more"):
            break
        cursor = result.get("next_cursor")
    return pages

def search_related_tasks(parent_page_id: str, relation_property: str) -> list[dict[str, Any]]:
    """Find operational tasks through their explicit parent-story relation."""
    pages: list[dict[str, Any]] = []
    cursor = None
    while True:
        body: dict[str, Any] = {
            "filter": {
                "property": relation_property,
                "relation": {"contains": parent_page_id},
            },
            "page_size": 100,
        }
        if cursor:
            body["start_cursor"] = cursor
        result = notion("POST", f"/data_sources/{DATA_SOURCES['TASK']}/query", body)
        pages.extend(result.get("results", []))
        if not result.get("has_more"):
            break
        cursor = result.get("next_cursor")
    return pages


def belongs_to_project(page: dict[str, Any]) -> bool:
    if not PROJECT_ID:
        raise RuntimeError("Missing NOTION_PROJECT_PAGE_ID.")
    relation = page.get("properties", {}).get("Project", {}).get("relation", [])
    return any(item.get("id", "").replace("-", "") == PROJECT_ID for item in relation)


def sync_page(page: dict[str, Any], source_kind: str, action: str, merged: bool,
              draft: bool, pr_url: str, branch: str) -> bool:
    if not belongs_to_project(page):
        return False

    current = page.get("properties", {})
    properties: dict[str, Any] = {}
    if "Status" in current and source_kind != "TASK":
        if action == "closed" and not merged:
            status = "Open" if source_kind == "BUG" else "In Progress"
        elif action == "closed" and merged:
            # Merge is not acceptance; require a human DoD/fix verification.
            status = "In Review"
        else:
            status = "In Progress" if draft else "In Review"
        properties["Status"] = {"status": {"name": status}}

    # Link matching child tasks for traceability, but never mark every child
    # task Done just because a PR mentions its parent story.
    if "Pull Request" in current:
        properties["Pull Request"] = {"url": pr_url}
    if "Git Branch" in current:
        properties["Git Branch"] = {
            "rich_text": [{"type": "text", "text": {"content": branch[:2000]}}]
        }

    if properties:
        notion("PATCH", f"/pages/{page['id']}", {"properties": properties})
        print(f"Updated {source_kind} page {page['id']}")
        return True
    return False


def main() -> int:
    event_path = os.getenv("GITHUB_EVENT_PATH", "")
    if not event_path or not os.path.isfile(event_path):
        print("No GitHub event payload; nothing to sync.")
        return 0

    with open(event_path, encoding="utf-8") as event_file:
        event = json.load(event_file)
    pr = event.get("pull_request")
    if not pr:
        print("Event has no pull_request object; nothing to sync.")
        return 0

    base = (pr.get("base") or {}).get("ref", "")
    if base != "develop":
        print(f"Skipping Notion sync: PR targets {base!r}, not develop.")
        return 0

    action = os.getenv("GITHUB_EVENT_ACTION", event.get("action", ""))
    merged = bool(pr.get("merged", False))
    draft = bool(pr.get("draft", False))
    title = pr.get("title", "")
    body = pr.get("body") or ""
    branch = (pr.get("head") or {}).get("ref", "")
    pr_url = pr.get("html_url", "")
    identifiers = sorted({match.upper() for match in ID_RE.findall(f"{title}\n{body}\n{branch}")})

    if not identifiers:
        print("No backlog identifier found in PR title, body, or branch; nothing to sync.")
        return 0

    print(f"PR #{pr.get('number')} -> develop; action={action}; merged={merged}; ids={identifiers}")
    changed = 0
    relation_by_kind = {
        "US": "Related User Story",
        "TS": "Related Technical Story",
        "BUG": "Related Bug",
    }
    for identifier in identifiers:
        for source_kind, relation_property in relation_by_kind.items():
            source_id = DATA_SOURCES[source_kind]
            if not source_id:
                continue
            for page in search_pages(source_id, identifier):
                if not belongs_to_project(page):
                    continue
                if sync_page(page, source_kind, action, merged, draft, pr_url, branch):
                    changed += 1
                for task in search_related_tasks(page["id"], relation_property):
                    if not belongs_to_project(task):
                        continue
                    task_properties = task.get("properties", {})
                    properties: dict[str, Any] = {}
                    if "Pull Request" in task_properties:
                        properties["Pull Request"] = {"url": pr_url}
                    if "Git Branch" in task_properties:
                        properties["Git Branch"] = {
                            "rich_text": [{"type": "text", "text": {"content": branch[:2000]}}]
                        }
                    if properties:
                        notion("PATCH", f"/pages/{task['id']}", {"properties": properties})
                        print(f"Updated child TASK page {task['id']} for {identifier}")
                        changed += 1

    print(f"Notion sync complete: {changed} page(s) updated.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
