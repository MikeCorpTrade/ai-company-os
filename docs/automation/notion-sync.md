# GitHub → Notion backlog synchronisation

## Branch policy

- Feature, bugfix, chore and automation branches open pull requests against `develop`.
- Pull requests to `main` are permitted only when their source branch is `develop`.
- `main` receives changes only through the release pull request `develop → main`.
- Configure the `Enforce PR target policy` status check as required in the `main` branch ruleset. The workflow reports violations; the ruleset is what makes that check a merge gate.

## Notion setup

Create a repository Actions secret named `NOTION_API_KEY`. It must be an internal Notion integration token shared with the project's User Stories, Technical Stories, Bugs and Tasks data sources.

The workflow supplies the project page ID and data source IDs. Do not commit the token or put it in repository variables.

## Synchronisation behaviour

The workflow runs on pull requests targeting `develop` from branches in the same repository. It recognises `US-NNN`, `TS-NNN`, `BUG-NNN` and `BNN` identifiers in the PR title, body and source branch.

- Draft PR: matching story/bug moves to In Progress.
- Ready/open PR: matching story/bug moves to In Review.
- PR closed without merge: story/technical story returns to In Progress; bug returns to Open.
- PR merged: matching story/bug remains In Review pending human verification of the Definition of Done or fix.
- Matching child tasks receive the PR URL and branch for traceability. Their status is intentionally not auto-completed.

The sync verifies the Notion Project relation before changing a page. It never creates or deletes backlog records.

## Smoke test

A temporary identifier such as `TS-999` can be placed in a PR description to verify Notion authentication and read access. It should match no record and therefore update zero pages. Remove the marker after validation.
