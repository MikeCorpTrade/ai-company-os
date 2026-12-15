#!/usr/bin/env python3
"""Synchronise GitHub pull-request lifecycle events with the matching Notion backlog items.

Required environment:
  NOTION_API_KEY
  NOTION_PROJECT_PAGE_ID
  NOTION_USER_STORIES_DATA_SOURCE_ID
  NOTION_TECH_STORIES_DATA_SOURCE_ID
  NOTION_BUGS_DATA_SOURCE_ID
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
}
ID_RE = re.compile(r"\b(?:US-\d{3}|TS-\d{3}|BUG-\d{3}|B\d{1,2}|F[1-3])\b", re.I)


def notion(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    if not TOKEN:
        raise RuntimeError("Missing GitHub secret NOTION_API_KEY.")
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


def identifier_kind(identifier: str) -> str:
    upper = identifier.upper()
    if upper.startswith("US-") or upper.startswith("F"):
        return "US"
    if upper.startswith("TS-"):
        return "TS"
    return "BUG"


def target_status(kind: str, action: str, merged: bool) -> str | None:
    if action == "closed" and not merged:
        return "In Progress"
    if action == "closed" and merged:
        return "Resolved" if kind == "BUG" else "Done"
    if action == "converted_to_draft":
        return "In Progress"
    return "In Review"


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


def belongs_to_project(page: dict[str, Any]) -> bool:
    if not PROJECT_ID:
        raise RuntimeError("Missing NOTION_PROJECT_PAGE_ID.")
    relation = page.get("properties", {}).get("Project", {}).get("relation", [])
    return any(item.get("id", "").replace("-", "") == PROJECT_ID for item in relation)


def sync_page(page: dict[str, Any], kind: str, status: str, pr_url: str, branch: str) -> bool:
    if not belongs_to_project(page):
        return False

    current = page.get("properties", {})
    properties: dict[str, Any] = {}
    if "Status" in current:
        properties["Status"] = {"status": {"name": status}}
    if "Pull Request" in current:
        properties["Pull Request"] = {"url": pr_url}
    if "Git Branch" in current:
        properties["Git Branch"] = {
            "rich_text": [{"type": "text", "text": {"content": branch[:2000]}}]
        }

    if properties:
        notion("PATCH", f"/pages/{page['id']}", {"properties": properties})
        print(f"Updated {kind} {page['id']} -> {status}")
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

    action = os.getenv("GITHUB_EVENT_ACTION", event.get("action", ""))
    merged = bool(pr.get("merged", False))
    title = pr.get("title", "")
    body = pr.get("body") or ""
    branch = (pr.get("head") or {}).get("ref", "")
    pr_url = pr.get("html_url", "")
    identifiers = sorted({match.upper() for match in ID_RE.findall(f"{title}\n{body}\n{branch}")})

    if not identifiers:
        print("No backlog identifier found in PR title, body, or branch; nothing to sync.")
        return 0

    print(f"PR #{pr.get('number')} action={action} merged={merged}; identifiers={identifiers}")
    changed = 0
    for identifier in identifiers:
        kind = identifier_kind(identifier)
        source_id = DATA_SOURCES.get(kind, "")
        if not source_id:
            print(f"No Notion data source configured for {kind}; skipping {identifier}.")
            continue
        status = target_status(kind, action, merged)
        if not status:
            continue
        for page in search_pages(source_id, identifier):
            if sync_page(page, kind, status, pr_url, branch):
                changed += 1

    print(f"Notion sync complete: {changed} page(s) updated.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
