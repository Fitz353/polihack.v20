---
name: start-task
description: The NOTARLY team workflow for every task. Use at the start of every coding session in this repo, when a teammate says what they want to build or fix, or asks "how do I start", "what do I work on", "how do I open the PR". Covers branch, what to read, plan mode, the contracts to build on, checks, review and PR.
---

# Start a task (NOTARLY)

Follow these steps in order. Don't skip one because the task looks small; say so if you do.

## 1. Understand the task
Ask, if not already said:
- What should work at the end (one sentence a user would notice)?
- Which area: agent core / agent 2 + A2A (Vlad), domain + data + endpoints (Seceac), frontend (Stefan),
  pitch, demo docs, translations (Mara, Ionela)?
- Which roadmap phase it belongs to (`docs/roadmap.md`, Build phases). If it isn't in the current phase, or
  it belongs to another person's area, say so before starting.
There are no GitHub Issues: the roadmap phases are the task list. Remind the user to post in the team chat
what they take, so two people don't build the same thing.

## 2. Branch
- `git switch main && git pull`, then `git switch -c <type>/<kebab-name>` with type feature, fix, docs or chore.
- Never work on `main`. Branch from fresh `main`; if the task needs your own previous unmerged PR, branch from
  that branch and write "stacked on <branch>" in the PR. Never from someone else's unmerged branch (TEAM_PLAN 8.2).
- `uv sync` / `npm ci` and `uv run alembic upgrade head` if the pull brought dependency or migration changes.

## 3. Read before writing
- `docs/product.md` sections for the feature; `docs/decisions.md` before proposing anything structural.
- The contract this task builds on. Build against it; don't change it without a heads-up:
  - REST: `contracts/openapi.json` (endpoints answer 501 until built: replace the stub you build)
  - Permissions: `backend/app/policy.py` (services call `check()`)
  - A2A messages: `contracts/a2a.schema.json` (`a2a_messages.py`, same file in backend and agent2)
  - A2UI components: `contracts/a2ui-catalog.json` (`frontend/src/a2ui/catalog.tsx`, `backend/app/a2ui.py`)
  - Database: `backend/app/models/`
- Library APIs: the current docs (links in TEAM_PLAN 3.3). Our libraries are newer than your training data.

## 4. Plan
- More than a small fix: plan mode first (Shift+Tab), with the files, the approach and the tests.
- Any UI page or component: run the `design-brief` skill first. No UI code before it.
- Shared files (CLAUDE.md rule 4) or a contract change: name them in the plan and ask.
- More than ~1000 changed lines: propose a split.

## 5. Build and check
- Tests for the main path; a regression test for every bug fix. Fake model only, never real AI calls in tests.
- Run the area's checks and report the result honestly:
  - backend / agent2: `uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest`
  - frontend: `npm run lint && npm test && npm run build`
- Changed a contract? Regenerate it: `UPDATE_CONTRACTS=1 uv run pytest tests/test_api_contract.py` (API),
  `cd agent2 && UPDATE_CONTRACTS=1 uv run pytest` (A2A), `npm run contracts` (A2UI).

## 6. Before the PR
- `/pr-review-toolkit:review-pr`, fix what's real, then `/simplify`.
- `/security-review` if the change touches login, uploads, permissions or agent tools.
- Docs: update `docs/roadmap.md` (Done line) and `docs/decisions.md` if something was decided.

## 7. PR
- `/commit-push-pr` with the template filled: roadmap phase/area, how to check it, the checklist, new
  dependencies and shared files. No Claude attribution lines.
- Vlad reviews and squash-merges. Fix review comments on the same branch.

## 8. After the merge
- `git switch main && git pull`, then `/clean_gone`. Start the next task with a fresh session (`/clear`).
- If you had a branch built on the merged one: `git merge origin/main` into it, keeping your side (TEAM_PLAN 8.2).
