# CLAUDE.md

Hackathon web app: an agent-native web application (PoliHack, sponsor BMW TechWorks). 5-person team, public GitHub repo.
Theme and mandatory requirements: docs/TEAM_PLAN.md section 1. The app, NOTARLY (AI agents prepare a notary's
case files): docs/product.md. Read it before building a feature.

## Stack
- backend/: Python 3.14, FastAPI, Google ADK (agent 1, the office agent), SQLAlchemy 2 async + asyncpg + Alembic, FastMCP, uv
- agent2/: agent 2, the client assistant (one per seller/buyer), its own FastAPI + ADK service, reached over A2A
- frontend/: React 19 + Vite 8 + TypeScript, Tailwind CSS 4 + shadcn/ui, lucide-react, @ag-ui/client, @a2ui/react,
  react-i18next (English UI + Romanian toggle: every UI string through `t()`), npm
- Protocols: AG-UI, A2UI, A2A, MCP Apps (TEAM_PLAN 3.3). Database: PostgreSQL 18 in Docker Compose.
- AI: Gemini (`gemini-3.8-flash`, keys from Google AI Studio), called from backend services only. ADK passed the spike;
  how approvals, restarts and A2A work: docs/decisions.md (2026-12-05, spike).
- These libraries are newer than your training data: check the pinned version and the docs (TEAM_PLAN 3.3) before
  using an API. Don't write from memory.
- Teammates use Windows (Git Bash), macOS or Ubuntu: always use Unix-style commands and forward slashes.

## Commands
- Backend (in backend/; same in agent2/ with `--port 8001`): `uv sync` · `uv run fastapi dev app/main.py` ·
  `uv run pytest` · `uv run alembic upgrade head` · check (what CI runs):
  `uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest`
- Frontend (in frontend/): `npm ci` · `npm run dev` · `npm run lint` · `npm test` · `npm run build` (what CI runs) · `npx shadcn@latest add <component>`
- Services (repo root): `docker compose up -d db` · `docker compose down`. Never `down -v` unless the user asks (it deletes data).

## Where to look
- docs/product.md: what we build: roles, agents, workflow, documents and checks, screens, protocols, demo simplifications.
- docs/demo-brief.md: the pitch and demo script basis (judging criteria, demo story, materials).
- docs/TEAM_PLAN.md: workflow, rules and their reasons, commands, CI, agent architecture, demo setup, frontend design process.
- docs/decisions.md: decisions already made. Read it before proposing architecture, UI or dependency changes.
- docs/roadmap.md: milestones, proposals, and the Build phases, which are the task list (no GitHub Issues). Its first
  section, "Where we are", says what is built, what comes next and how to run it all: read it first.
- contracts/: generated contracts both sides build against (OpenAPI, A2A, A2UI catalog); permissions: backend/app/policy.py.
- Gotchas we hit: TEAM_PLAN 5.3 (backend: CRLF on Windows, the Word template, time zones, upload tests) and 5.6
  (stacked PRs and squash-merge conflicts).

## Start here: every session runs the `start-task` skill (branch, what to read, plan, checks, PR; TEAM_PLAN 7)

## Tools: use them (every teammate has the same set, from .claude/settings.json and .mcp.json)
- New feature: plan mode, then `/feature-dev` (explores the code, designs, builds, reviews).
- Subagents: Explore for searches across many files; Plan for a design; independent subtasks in parallel subagents.
  Give each one the files and the goal, so it doesn't start cold.
- Before using a library API: read its current docs (links in TEAM_PLAN 3.3); our libraries are newer than your training.
- Frontend: the `design-brief` skill first (references, theme, spec, browser check), which uses the frontend-design
  skill and the shadcn MCP (`npx shadcn@latest add`).
- Before the PR: `/pr-review-toolkit:review-pr` (tests, silent failures, types, comments), then `/simplify` or the
  code-simplifier agent once it works. `/security-review` when touching login, uploads, permissions or agent tools.
- Commit and PR: `/commit`, `/commit-push-pr`, with the PR template filled in. `/clean_gone` deletes merged branches.
- Reviewing a teammate's PR: `/code-review <PR#>`.
- A session taught us something (a gotcha, a command): `/revise-claude-md`; the change goes through a PR.
- An agent repeats a mistake: `/hookify` turns the rule into a hook. A recipe we repeat (add an agent tool, add an
  endpoint): `skill-creator` makes a project skill in `.claude/skills/`.
- Type errors and go-to-definition: the typescript-lsp and pyright-lsp plugins (setup: TEAM_PLAN 6.1).

## Rules for every session
1. If the task, its area, or what "done" means is unclear, ask before writing code. Don't guess.
2. If the request is more than a small fix (a typo, one style tweak, a one-line bug in one file) and you are not in
   plan mode, tell the user to switch to plan mode (Shift+Tab) and present a plan before writing code.
3. Work on a feature branch. If the current branch is `main`, ask for the branch name and create it before changing
   files. Never commit to or push `main`; never force-push.
4. Change only files in the task's area. Ask the user before changing shared files: pyproject.toml / uv.lock,
   package.json / package-lock.json, compose.yaml, Dockerfiles, Alembic migrations, app settings (config.py,
   .env.example), the permission policy (policy.py), frontend/src/index.css (theme), .github/, .claude/, .mcp.json,
   and API, AG-UI, A2A or MCP request/response shapes.
5. No drive-by renames, reformatting or refactors outside the task. New ideas go in the Proposed list of docs/roadmap.md.
6. Real data only. Never hardcode, fake or silently substitute data in app code to make something look like it works.
   If an endpoint fails or returns the wrong thing, show the real error/empty state and tell the user what is broken.
   The app's agents too: a failed tool returns its error to the model and the UI, never a claimed success.
   Exception: mocks for endpoints that don't exist yet, only in frontend/src/mocks/, each marked
   `// MOCK: remove when <METHOD> /api/<path> exists (#<issue>)`, following the agreed API contract.
   Delete the mock when connecting the real endpoint.
7. Never skip, disable or weaken a test to make checks pass. If you can't make it work, say so plainly.
8. Frontend: the user's references (screenshots, sketches, styles) drive the design. Build with the theme variables in
   frontend/src/index.css, shadcn/ui base components and lucide-react icons. Component sites (21st.dev, Magic UI,
   Aceternity) are optional polish, only where they fit the theme. No emoji icons, no lorem ipsum, no default-gradient
   look. Before any page or component, run the `design-brief` skill: ask for references (screenshots, photos,
   sketches, styles, colors, fonts) and wait. No UI code without references, unless the user says "theme only".
9. Name every new dependency in your summary; don't add one without saying so.
10. Secrets: never read, print or commit .env files or keys. New env vars go in .env.example with dummy values.
11. Tests: cover the main path of every feature and add a regression test for every bug fix.
    Never call real AI APIs in tests: agents run on the scripted fake model (TEAM_PLAN 9.1).
12. Before saying done, run the checks for the area you touched (the backend check above and/or
    `npm run lint && npm test && npm run build`) and report the results honestly.
13. Keep changes small (roughly 1000 changed lines or less per PR). If the task is bigger, propose a split.
14. Keep docs current, only where needed: when the work adds or changes a feature, command, convention or gotcha,
    update the matching doc in the same branch. docs/roadmap.md and docs/decisions.md: update directly.
    CLAUDE.md and docs/TEAM_PLAN.md: include the change in your plan first (what and why), keep CLAUDE.md short,
    and log rule changes in docs/decisions.md.
15. Agent architecture (TEAM_PLAN 3.3): REST, agent tools, A2A and MCP all call the same service functions, which
    enforce the permission policy. An agent never gets more rights than the user it acts for; identity comes from
    the login or a service token, never from the model. Log every agent action; keep all agent state in Postgres.
16. Async code: no blocking I/O inside async functions; SQLAlchemy relationships use `lazy="raise"` and load
    related rows explicitly.
