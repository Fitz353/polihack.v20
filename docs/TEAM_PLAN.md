# Hackathon Team Plan — Web + AI

_Draft v0.4 · 2026-12-05 · Mirror for comments: [Claude Doc](https://claude.ai/artifact/LvoHh2bdieS1JsB8aUKEKX)_

## How to use this doc

Draft v0.4. The theme is known (section 1) and the stack is locked (section 3), pending the day-one spike (3.5). The app is **NOTARLY**; what we build is specified in `docs/product.md`.

Every rule says **why** it exists. If the reason doesn't fit your situation, raise it with the team instead of quietly skipping the rule.

- **Source of truth:** this file (`docs/TEAM_PLAN.md`). Claude Code reads this copy. The Claude Doc is for reading and commenting.
- **Changing a rule:** open a PR that edits this file and add a line to `docs/decisions.md`. Vlad mirrors the change in the Claude Doc.
- **Docs are living:** anyone can update the docs and `CLAUDE.md` in their PR when the work needs it (7.2).
- **TBD** marks what we still decide. Section 11 lists every open question.

## 1. Hackathon snapshot

PoliHack challenge, sponsored by BMW TechWorks: **"WebDev with AI: Build an Agent-Native Web Application."**

- **The challenge:** AI agents are an essential part of the architecture and the user experience, not a chatbot added to a classic app. The app solves a real problem by replacing one or more workflows that consume a lot of the user's resources (time, money, effort). The domain is free.
- **Agent-native means:** designed from the ground up so one or more agents interpret goals, use tools, execute actions, and collaborate with the users or with each other, under clearly defined permissions.

Mandatory requirements, and where this plan covers them:

| Requirement | What the judges want | Where we cover it |
| --- | --- | --- |
| Purpose | The problem, how it is solved conventionally, and how the user solves it with our agent-native app | Pitch: a before/after with a number (minutes or steps saved) |
| Capability Mapping | A table of the app's capabilities: which both agent and user can exercise, which only the user; the rights and roles of each user and agent | Generated from the permission policy in code (3.3), shown on a page in the app and in the README |
| Agent Execution | At least one agent doing real, demonstrable actions (CRUD, human-in-the-loop, a complete workflow), not just text | Agent 1's tools write to Postgres; risky steps wait for the user's approval |
| Interoperability | At least 2 of AG-UI, A2UI, A2A, MCP (via MCP Apps), working, each with its role explained | We do all four (3.3) |

| Item | Value |
| --- | --- |
| Project idea (one sentence) | NOTARLY: AI agents prepare a notary's case files (apartment sale), so one notary handles more cases. Full spec: `docs/product.md` |
| Agent 1: the goals it takes, the actions that need approval | The **office agent**, working for the notary: checklist, reading documents, checks, requests, draft. Confirming data, legal decisions and draft approval are notary-only |
| Agent 2: who or what it represents, what agent 1 asks it for | The **client assistant**, one per client (seller, buyer): booking, explaining what's needed, collecting uploads. It and agent 1 exchange booking and document requests over A2A |
| Purpose: conventional workflow vs ours (with a number) | Today the office collects, types, compares and chases documents by hand, and redoes work when a document arrives late. With NOTARLY the agents do that and the notary only confirms and approves. The number is TBD (minutes per case, by hand vs in the app) |
| MVP: 3 to 5 features we must demo | Booking with the client assistant · reading and checking documents · requests to clients · confirm, draft and approve · a late document invalidates only what depends on it (`docs/product.md` 3) |
| Nice-to-have (only if MVP is done) | A2A and MCP Apps if not done yet, the later documents, then the Proposed list in `docs/roadmap.md` |
| Build time, submission deadline, demo slot | 24 hours of building; deadline and demo slot TBD |
| Where the demo runs | Locally, from one rehearsed laptop (3.4); backup: a recorded video |

## 2. Team and ownership

Three people code (Vlad, Seceac, Stefan); Mara and Ionela own everything around the code. Every area below has exactly one owner. Vlad owns the repo and reviews and merges every PR. Areas are about who decides, not about tools: everyone installs the full setup and can run the whole app. When and in what order: the build phases in `docs/roadmap.md`.

| Person | Main area | Second area | Pitch / demo role | Current branch |
| --- | --- | --- | --- | --- |
| Vlad | Phase 0 setup (scaffold, spike, contracts as code), then Agent core + Agent 2 + A2A | Repo owner: reviews + merges PRs; DevOps | Explains the agents and protocols | — |
| Seceac | Domain + data | MCP server (Phase 3) | TBD | — |
| Stefan | Frontend | MCP App host in the agent chat (Phase 3) | TBD | — |
| Mara | Pitch and demo, with Ionela (pick one lead) | Design references, fake demo documents, contract template | TBD | — |
| Ionela | Pitch and demo, with Mara | Romanian UI translations, manual testing of every merged feature | TBD | — |

Areas to cover:

- **Agent core:** the office agent (agent 1) in ADK, its tools, document reading with Gemini, the checks, the permission policy, approvals, and the AG-UI endpoint.
- **Agent 2 + A2A:** the client assistant as its own service (booking, checklist, uploads), its agent card, and the A2A link both ways with the office agent.
- **Domain + data:** the database schema, Alembic migrations, seed data (demo case and users), REST endpoints, login, roles and the demo role switcher, the contract template and Word generation.
- **Frontend:** the notary dashboard, case workspace and client portal, the theme, the Romanian toggle, the AG-UI client, the A2UI renderer, the activity feed and the capability page.
- **MCP Apps + DevOps:** the MCP server and its UIs, Docker, CI, the demo laptop setup (3.4), and the MCP App host inside our agent chat.
- **Pitch and demo:** slides, a 2 to 3 minute script, a backup demo video and the submission text, plus the before/after number, the capability table and one sentence per protocol. Also, from the start: design references for the frontend, the fake demo documents (AI-generated, invented names, no real CNP, a "SPECIMEN" watermark), the public base contract template with its placeholders marked, the Romanian UI translations, and clicking through every merged feature. The demo script draft is due early (about hour 4), so we cut anything it doesn't show.

## 3. Tech stack and decisions

The stack was rechosen on 2026-12-04, after the theme was announced. Library versions are checked and pinned at scaffolding (5.2).

| Layer | Choice | Status |
| --- | --- | --- |
| Backend | Python 3.14 + FastAPI, managed with uv | Decided (replaced Spring Boot) |
| Agent framework | Google ADK for agent 1 and agent 2 | Confirmed by the spike, 2026-12-05 (3.5); LangGraph not needed |
| Agent protocols | AG-UI, A2UI, A2A, MCP Apps (3.3) | Decided |
| Database | PostgreSQL 18 in Docker; SQLAlchemy 2 (async) + asyncpg + Alembic | Decided |
| AI model | `gemini-3.8-flash`, keys from Google AI Studio; free tier, billing turned on if we hit limits; switchable through ADK | Decided 2026-12-05; model picked by the spike |
| Frontend | React 19 + Vite 8 + TypeScript, npm, react-router | Decided |
| UI | Tailwind CSS 4 + shadcn/ui, lucide-react icons | Decided |
| Agent UI | `@ag-ui/client` + `@a2ui/react`, rendered with our shadcn components; no CopilotKit | Decided |
| UI language | English, with a Romanian toggle through react-i18next | Decided 2026-12-05 |
| Auth | Session login with seeded demo users and roles (default: Starlette sessions + pwdlib) | Decided; library confirmed at scaffolding |
| Node.js | 26 (LTS) in CI, pinned in `.nvmrc`; 24 also works locally | Decided |
| Dev setup | Hybrid: tools installed, services in Docker (3.1) | Decided |
| CI | GitHub Actions (free for public repos) | Decided |
| Hosting | None: the demo runs locally from one laptop (3.4) | Decided 2026-12-05 (replaced free-tier hosting) |

- **Why Python, not Spring Boot:** the agent protocol libraries are Python- and TypeScript-first. In Python, approvals, AG-UI, A2A, A2UI and MCP Apps are built in or official; in Java they were community libraries or hand-written. No code existed yet, so switching was free, and AI writes most of our code anyway. What we gave up: the match with the sponsor's Java stack and Java's compiler. Type hints, Pydantic and pyright in CI cover part of the second.
- **Why ADK:** two agents can cooperate first-class, and ADK does A2A both ways (it exposes an agent and calls a remote one). Gemini is its native model, and approvals work over AG-UI through resumable runs. Pydantic AI was the runner-up: simpler, but with no documented way to call a remote A2A agent.
- **Why LangGraph is the fallback:** it saves paused approvals in Postgres by design and has mature AG-UI support. It lost because its A2A support mostly comes through LangChain's hosted server, and AI writes outdated LangChain code often.
- **Why async SQLAlchemy:** ADK is async and its Postgres session store uses asyncpg, so sync database calls would block the server. Guards: relationships use `lazy="raise"`, and ruff's `ASYNC` rules fail the build on blocking calls in async code.
- **Why Vite, not Next.js:** a logged-in agent app gains nothing from server rendering, and Next.js would be a second server. FastAPI serves the Vite build itself: one URL, no CORS, and the AG-UI stream stays on the same origin.
- **Why no CopilotKit** (rechecked 2026-12-05 after a mentor suggested it): CopilotKit's team made AG-UI, and `@ag-ui/client` is their package, so we already use their protocol directly. Their kit adds a Node runtime that only sits between our UI and the same AG-UI agent, and its ready-made chat UI is the "chatbot added to an app" look the theme rules out. A2A, MCP Apps and the permission policy are the same work either way.
- **Why TypeScript:** type errors show up in CI instead of during the demo, and Claude writes better frontend code when it has types.
- **Why Tailwind + shadcn/ui:** shadcn components are copied into our code, so we can change anything. Components from 21st.dev, shadcn blocks and Magic UI paste in directly.
- **Why not MUI:** MUI was the alternative. It's faster for apps that are mostly forms and tables, but it can't be mixed with Tailwind-based components, and it looks like Google's Material design unless heavily themed. We use MUI as a visual reference only (7.3).

### 3.1 Dev setup: tools installed, services in Docker

Everyone installs uv, Node, Git, Docker Desktop and Claude Code (5.1), whatever their area.

| Part | While coding | Demo and CI |
| --- | --- | --- |
| Database | Docker | Docker (CI: a Postgres service) |
| Backend (agent 1) | Your machine: `uv run fastapi dev app/main.py` (port 8000) | Docker |
| Agent 2 | Your machine: the same command with `--port 8001` | Docker |
| Frontend | Your machine: `npm run dev` (port 5173) | Built into the app's Docker image |

**Why not everything in Docker (we compared both):**

- **Instant feedback:** saving a file shows the change at once. On Windows, code mounted into a container is slow and often misses file changes, so hot reload breaks.
- **Editor and debugger:** they work with no extra setup. They need Python and Node on your machine anyway, so Docker wouldn't save the installs.
- **Claude can test:** it runs `uv run pytest` and `npm test` directly, the same commands as CI.
- **Searchable errors:** you get normal Python or Node errors with lots of help online, instead of Docker-on-Windows file-sharing problems.

**Why everyone installs both:** roles change mid-hackathon. Anyone can run, test and review the whole app, and there's only one setup to explain.

**Why the database runs in Docker:**

- Same version and settings on every laptop, started with one command.
- No database installer.
- `docker compose down -v` gives a clean database in seconds.

**Backup:** if your Python or Node install breaks on the day, run that part in Docker while you fix it: `docker compose --profile full up -d --build app` (or `agent2`).

### 3.2 AI integration rules

- **The AI is called only from our backend services** (the app and agent 2). Why: an API key in frontend code is visible to anyone who opens the browser's dev tools.
- **Keys live in `.env`** (gitignored) and reach the app as environment variables, on the demo laptop too. Why: the repo is public.
- **Each developer uses their own model key; one key is kept for the live demo only.** Limits count per Google Cloud project, not per key, so each key comes from the person's own account. Why: free tiers have daily limits, and five people testing agent loops on one project would run it out before the pitch.
- **Only agent work needs a key.** Frontend, endpoint and database work runs without one; agent features then show a clear "no model key" error, never a fake answer. The free tier costs nothing (it has daily limits); billing goes on only for the demo key, if at all. Why: nobody spends quota on work that doesn't need the model.
- **Tests and CI never call the real AI API.** Agents run on a fake model in tests (9.1). Why: real calls cost quota or money, need a secret the public repo can't expose, and make tests flaky.
- **When an AI call fails, the user sees an error**, not an invented answer (10.2).
- **Limits:** a maximum number of tool calls per agent run and of runs per user per hour; a spending limit if we ever use a paid key. Why: one agent loop bug can burn the whole quota or budget.

### 3.3 Agents, protocols and permissions

Agent 1 is the **office agent**: it works for the notary inside our app. Agent 2 is the **client assistant**: a separate service, one instance per client (seller, buyer), that talks to agent 1 over A2A. Who does what: `docs/product.md` section 2.

AG-UI and A2UI are the must-haves; A2A and MCP Apps are planned and kept cheap by rule 1 below. Each protocol has one job:

| Protocol | Its role in our app | Backend / frontend library | Demo moment |
| --- | --- | --- | --- |
| AG-UI | Streams the agents' runs to our React UI: messages, tool calls, state updates, approval requests | `ag-ui-adk` / `@ag-ui/client` | A client uploads a document and the notary's dashboard shows the office agent reading and checking it live |
| A2UI | UI the agent composes, rendered with our own components: approval cards, forms, summaries | A2UI JSON built in backend code (`a2ui-agent-sdk` if it helps) / `@a2ui/react` with a catalog mapped to shadcn | The agent asks with a form instead of a wall of text |
| A2A | The office agent and the client assistants (a separate service on port 8001, with its own agent card) exchange booking requests, document requests and answers | ADK: `to_a2a` + `RemoteA2aAgent`, both directions | The office agent asks for a missing document; the seller's assistant shows it to the seller |
| MCP Apps | Our tools over MCP; one tool ships its own small UI (e.g. a document comparison), rendered **inside our app's agent chat** | FastMCP (`ui://` resources) / `@modelcontextprotocol/ext-apps` (`app-bridge`) in our frontend as the host | The notary asks to see a conflict and the comparison app opens in the chat |

Architecture rules (also in `CLAUDE.md`):

1. **One service layer, four ways in.** REST endpoints, agent tools, A2A and MCP tools all call the same service functions, and the permission check lives there. Tools are thin wrappers. Why: a rule enforced in four places drifts apart, and judges may try any door.
2. **The permission policy lives in code** (`backend/app/policy.py`): for each actor and capability, it's allowed, needs approval, user only, or denied. The mandatory capability table is generated from it and shown on a page in the app. Why: the slide and the code can't disagree.
3. **Every actor has a role:** each user role, agent 1 (acting for a user), agent 2 (a service identity) and outside agents coming in over MCP (limited rights; writes need approval). An agent never has more rights than the user it acts for. Identity comes from the login or a service token, never from the model.
4. **Every agent action is logged** in an `agent_actions` table: actor, on whose behalf, tool, arguments, approval, result. Why: it's the audit trail and the best demo screen.
5. **All state lives in Postgres:** ADK sessions (its database session store), pending approvals, runs. Why: the server restarts (reloads while coding, a crash during the demo), and anything held in memory vanishes.
6. **Real data:** a failed tool returns its error to the model and the UI; the agent never claims a success it didn't have (10.2).

**These libraries are newer than the AI's training data.** Claude will often write outdated code for them: pin versions, and point it at the current docs before it uses an API.

- [AG-UI](https://docs.ag-ui.com) (full docs for agents: [llms-full.txt](https://docs.ag-ui.com/llms-full.txt)) · [ag-ui-adk](https://pypi.org/project/ag-ui-adk/)
- [Google ADK](https://adk.dev) · [ADK tool confirmation](https://adk.dev/tools-custom/confirmation/)
- [A2UI](https://github.com/google/A2UI) · [A2A](https://a2a-protocol.org)
- [MCP Apps](https://apps.extensions.modelcontextprotocol.io/api/) · [FastMCP apps](https://gofastmcp.com/apps/overview)

### 3.4 Demo setup (local, no deployment)

We don't deploy: the organizers allow a local demo, so the judges see the app running on one of our laptops. Decided 2026-12-05 (`docs/decisions.md`).

| Part | Where | Notes |
| --- | --- | --- |
| Database | Docker on the demo laptop (`docker compose up -d db`) | Seeded the day before; holds ADK sessions and pending approvals |
| App (FastAPI + the React build) | The demo laptop, port 8000 | Natively or with `docker compose --profile full up -d` |
| Agent 2 | The demo laptop, port 8001 | Its own process and agent card, so A2A is a real call between two services |
| MCP Apps host | Our own frontend, inside the agent chat | No outside host or tunnel needed |

What can still go wrong, and what we do about it:

- **The model API is the only outside dependency.** Free tiers answer "429/503, high demand" in bursts. Agents retry a few times, then show the error (10.2). For the pitch, use the demo key with billing turned on: a few cents, higher limits, and Google doesn't use the data to improve its products.
- **Venue Wi-Fi:** the agents need internet to reach the model. Keep a phone hotspot ready.
- **One laptop:** rehearse the full demo on that laptop, with the same seeded data, the day before and again an hour before the pitch. A second laptop with the same setup is the fallback.
- **Gemini's free tier** has daily limits per model (shown in AI Studio), and sources disagree on its use in the EU. Check both on day one.
- The recorded backup video stays.

### 3.5 Day-one spike

Before feature work, one owner (TBD) builds the smallest version of the hard part, time-boxed to 90 minutes: an ADK agent with one Postgres write tool that needs approval, streamed over AG-UI to a React approval card. It must prove:

1. **Approval round trip:** the agent pauses, React shows a shadcn approval card, the user approves, the run resumes and the database row changes.
2. **A paused approval survives a server restart.**
3. **Three rehearsed demo goals** run within the model's limits.
4. **Agent 1 calls agent 2 over A2A,** as two separate services (ports 8000 and 8001).

Checks 1, 2 and 4 lock the stack. If ADK fails 1 or 2, we switch to LangGraph within the time box. If 3 fails, we change the model or turn on billing for the demo key, not the stack.

## 4. Repo structure and the docs/ folder

One repo (a monorepo), with `backend/`, `agent2/` and `frontend/` side by side. Why: one PR can change several parts of a feature, there's one CI, and one place for Claude to look.

```
<repo>/
├── CLAUDE.md                  # short rules + pointers; Claude loads it every session
├── README.md                  # for judges: purpose, capability table, protocol roles, live URL, quick start
├── contracts/                 # generated contracts both sides test against (openapi.json, a2a.schema.json, a2ui-catalog.json)
├── compose.yaml               # Docker Compose: db, plus a "full" profile (app + agent2) for demo/CI/backup
├── Dockerfile                 # the app image: builds frontend/, then serves it from the backend
├── .env.example               # every env var with dummy values (the real .env is gitignored)
├── .gitattributes             # LF line endings so scripts work on Windows, macOS and Linux
├── .nvmrc                     # Node version for CI: 26
├── .mcp.json                  # shared MCP servers (shadcn), committed
├── .claude/settings.json      # shared Claude plugins + permission rules, committed
├── .github/
│   ├── workflows/ci.yml       # CI, see section 9
│   └── pull_request_template.md
├── backend/                   # FastAPI app with agent 1 (uv project)
│   ├── app/                   # main.py, config, db, models/, schemas/, services/, policy.py,
│   │                          # api/ (REST), agents/ (ADK agent 1 + tools), mcp/ (FastMCP + MCP App UIs)
│   ├── alembic/               # database migrations
│   └── tests/
├── agent2/                    # agent 2, the client assistant: its own FastAPI service, an A2A server (uv project, own Dockerfile)
├── frontend/                  # React + Vite + TS + Tailwind + shadcn/ui
│   └── src/mocks/             # the ONLY place temporary mock data may live (10.2)
└── docs/
    ├── TEAM_PLAN.md           # this document: how we work
    ├── product.md             # what we build: the NOTARLY spec
    ├── decisions.md           # dated log: what we decided, why, who
    └── roadmap.md             # milestones, proposals, what's done
```

The `backend/app/` layout is a suggestion; scaffolding may adjust it. `agent2/` holds the client assistant (`docs/product.md`).

**Is docs/ worth it?** Yes, if it stays at four files (`product.md` was added on 2026-12-05: the spec is long and is what agents need most). It keeps agents in bounds and spares the team from re-explaining decisions. Proposals go in `roadmap.md`, not in separate files. The task list is the Build phases in `roadmap.md`; there are no GitHub Issues (decided 2026-12-05). Say in the team chat what you take.

**Can Claude use this doc, or is it too much text?** Use it, but don't load it everywhere:

- `CLAUDE.md` loads in **every** session, so keep it short: rules and pointers only.
- `docs/*` is read **on demand**, when the agent needs it or when you write `@docs/TEAM_PLAN.md` in your message. This plan is around ten thousand tokens, a small share of the context window.
- The real risk is a stale doc, not a long one. When a change makes a doc wrong, fix the doc in the same PR.

## 5. Setup and commands

**Windows: run every command in Git Bash** (installed with Git), not PowerShell or cmd. The only exceptions are the install lines marked PowerShell in 5.1. Why: then every command in this doc is the same on Windows, macOS and Ubuntu.

**Know what a command does before you run it,** and don't approve an agent running one you wouldn't run yourself. Why: agents make confident mistakes, and some commands (`docker compose down -v`, `git push --force`) can't be undone.

### 5.1 Install (once per laptop, everyone)

| Tool | Windows (PowerShell) | macOS | Ubuntu |
| --- | --- | --- | --- |
| Git (+ Git Bash) | `winget install Git.Git` | `xcode-select --install` | `sudo apt install git` |
| uv (installs Python too) | `winget install astral-sh.uv` | `brew install uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Node.js 26 (24 OK) | `winget install OpenJS.NodeJS.LTS` | nvm (below) | nvm (below) |
| Docker | `winget install Docker.DockerDesktop` | Docker Desktop from docker.com | Docker Engine + compose plugin (docs.docker.com/engine/install/ubuntu) |
| GitHub CLI | `winget install GitHub.cli` | `brew install gh` (Homebrew: brew.sh) | see cli.github.com |
| Claude Code | `irm https://claude.ai/install.ps1 \| iex` | install script (below) | install script (below) |
| Editors | VS Code (both), or PyCharm for the backend | same | same |

Then, everyone (in Git Bash or a terminal): `uv python install 3.14`. If you installed JDK 25 for the old plan, it's no longer needed.

macOS and Ubuntu:

```bash
curl -fsSL https://claude.ai/install.sh | bash   # Claude Code
# nvm (Node version manager): copy the one-line install command from github.com/nvm-sh/nvm, open a new terminal, then:
nvm install 26
```

**Windows notes:**

- **Virtualization:** Docker Desktop needs virtualization turned on in the BIOS, plus WSL2. The installer sets up WSL2 and may ask for a restart. **Check now:** Task Manager → Performance → CPU → "Virtualization: Enabled". Why: it's the most common blocker, and fixing it means rebooting into the BIOS.
- **Make Git Bash your terminal** in VS Code and PyCharm (Settings → Terminal → shell path `C:\Program Files\Git\bin\bash.exe`), or open "Git Bash" from the Start menu.
- **If `uv` isn't found after installing,** close and reopen the terminal so it picks up the new PATH.

**Ubuntu note:** run `sudo usermod -aG docker $USER`, then log out and back in. Why: Docker then works without `sudo`, which Claude and the scripts expect.

**Check (everyone, in Git Bash or a terminal):**

```bash
git --version && uv --version && uv run --python 3.14 python --version && node -v && docker compose version && gh --version && claude --version
gh auth login     # once: connects the GitHub CLI to your account
```

You should see Python 3.14.x and Node v26.x (or v24.x).

### 5.2 Scaffolding (once, by the DevOps owner)

Check each library's current version on PyPI and npm while doing this; the lock files then pin them.

- **Backend:** `uv init --app --python 3.14 backend`, then in `backend/`:
    - `uv add "fastapi[standard]" "google-adk[a2a]" ag-ui-adk "sqlalchemy[asyncio]" asyncpg alembic pydantic-settings fastmcp "pwdlib[argon2]" itsdangerous`
    - `uv add --dev pytest pytest-asyncio ruff pyright`
    - `uv run alembic init -t async alembic` (the async migration template)
    - In `pyproject.toml`: ruff rules including `ASYNC`, pyright in standard mode, pytest with `asyncio_mode = "auto"`.
    - If a dependency has no Python 3.14 build yet, use 3.13 for the whole project.
- **Agent 2:** the same steps in `agent2/` once its role is known, without the MCP and login packages.
- **Frontend:** `npm create vite@latest frontend -- --template react-ts`, then follow ui.shadcn.com/docs/installation/vite. It installs Tailwind 4, sets the `@/` import alias and runs `npx shadcn@latest init`. Add `react-router`, `@ag-ui/client` and `@a2ui/react`, plus Vitest + React Testing Library, and set `"test": "vitest run"` in `package.json`.
- **Vite proxy:** in `frontend/vite.config.ts`, proxy `/api` to `http://localhost:8000`, the AG-UI stream included. Why: the browser never hits CORS errors during development.
- **Shared files:** `compose.yaml` (a `db` service with `postgres:18`, plus `app` and `agent2` under the `full` profile), the root `Dockerfile` (build the frontend, then a Python image that serves it), `agent2/Dockerfile`, `.env.example`, `ci.yml` and the PR template. Gotcha: the `postgres:18` image expects its volume at `/var/lib/postgresql`, not `/var/lib/postgresql/data` as in older guides. Gotcha: `compose.yaml` fixes the project name to `notarly`, so containers and the volume are `notarly-…` whatever the folder is called, and an old volume from another project in a folder with the same name is never reused.

**First run (everyone, once the scaffold is on `main`), from the repo root.** Both services read `.env` from the repo root.

```bash
cp .env.example .env     # then put your own Gemini key in .env; never commit it
docker compose up -d db  # Postgres 18
cd backend && uv sync && uv run alembic upgrade head && uv run fastapi dev app/main.py  # http://localhost:8000/api/health
cd agent2 && uv sync && uv run fastapi dev app/main.py --port 8001                       # second terminal: http://localhost:8001/health
cd frontend && npm ci && npm run dev                                                     # third terminal: http://localhost:5173
```

Frontend gotchas from the scaffold (2026-12-05): create-vite now defaults to Oxlint, so it ran with `--eslint`; shadcn was set up with `npx shadcn@latest init -t vite -b radix -p nova` (Radix components, lucide icons; the theme replaces the colors); TypeScript 6 deprecates `baseUrl`, so the `@/` alias uses `paths` only; `.mcp.json` runs the shadcn MCP with `--cwd frontend`. Python type checking: `backend/` and `agent2/` each have a `pyrightconfig.json` (used by the CLI and CI); the root `pyrightconfig.json` is only for editors and the pyright-lsp plugin.
- **shadcn MCP:** set it up with `npx shadcn@latest mcp init --client claude` and commit the `.mcp.json` it creates. Check that Claude, started from the repo root, lists it under `/mcp`.

### 5.3 Backend (from `backend/`; the same in `agent2/`, on port 8001)

| Command | What it does |
| --- | --- |
| `uv sync` | Installs the exact versions from `uv.lock`, and the right Python. Run it after every pull |
| `uv add <pkg>` / `uv add --dev <pkg>` | Adds a dependency. It changes `pyproject.toml` and `uv.lock`, so mention it in the PR |
| `uv run fastapi dev app/main.py` | Starts the API with hot reload on http://localhost:8000 (API docs at /docs) |
| `uv run pytest` | Runs the tests (the database must be up and migrated: `docker compose up -d db`, then `uv run alembic upgrade head`). DB tests run in a transaction that is rolled back (the `db` fixture) |
| `uv run ruff check .` / `uv run ruff format .` | Lint / format the code |
| `uv run pyright` | Type check |
| `uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest` | The full check CI runs. Run it before every PR, so CI doesn't fail on something you could have caught |
| `uv run alembic revision --autogenerate -m "add orders"` | Creates a migration from model changes. Read the generated file before committing it |
| `uv run alembic upgrade head` | Applies all migrations to your local database |
| `uv run python -m app.seed` | Adds the demo users and the document checklist. Safe to run again |
| `UPDATE_CONTRACTS=1 uv run pytest tests/test_api_contract.py` | Rewrites `contracts/openapi.json` after an API change (the test fails until you do). Endpoints not built yet answer 501; when you build one that the test uses as its 501 example, point the example at a stub that is still unbuilt |

Backend gotchas (2026-12-06):
- On Windows, Python's `open(path, "w")` writes CRLF line endings. In scripts that edit repo files, pass `newline=""`, or use the editor.
- The Word template (`backend/app/templates/apartment_sale.docx`) is Jinja: any `{{` or `{%` in its text is parsed, even in a comment. Sections use `{%p if x %}` / `{%p endif %}` paragraphs.
- Python on Windows has no time zone data (no `tzdata`). For Romanian time, compute in Postgres: `timezone('Europe/Bucharest', column)`.
- An upload starts the office agent's run as a background task. In API tests, override the `after_upload_job` and `upload_root` dependencies (see `tests/test_upload.py`), or the run calls the real model and writes to the real upload folder.
- Tests run against the dev database inside a rolled-back transaction, so they don't leave rows, but they do see rows already there. A test that lists "all" rows (bookings, requests, agent actions) must filter to the rows it made, or it breaks once someone clicks through the app.

### 5.4 Frontend (from `frontend/`)

| Command | What it does |
| --- | --- |
| `npm ci` | Installs the exact versions from `package-lock.json`. Run it after every pull. Why: everyone gets the same versions, so no "works on my machine" |
| `npm install <pkg>` | Adds a dependency. It changes `package.json` and the lock file, so mention it in the PR |
| `npx shadcn@latest add <component>` | Adds a shadcn/ui component to `src/components/ui/` |
| `npm run dev` | Dev server with hot reload on http://localhost:5173 |
| `npm run lint` | ESLint: catches bugs and style problems |
| `npm test` | Runs the Vitest tests once (the same as CI) |
| `npx vitest` | Watch mode: reruns tests as you edit |
| `npm run build` | Type check (`tsc -b`) plus the production bundle in `dist/`. Run it before every PR |
| `npm run contracts` | Rewrites `contracts/a2ui-catalog.json` from the A2UI catalog (`src/a2ui/catalog.tsx`). Run it after changing a component, then the backend tests (`app/a2ui.py` builds against it) |
| `npm run preview` | Serves the built `dist/` to check the production build |

### 5.5 Database and Docker (from the repo root)

| Command | What it does |
| --- | --- |
| `docker compose up -d db` | Starts only the database, in the background |
| `docker compose ps` | Shows running containers and their health |
| `docker compose logs -f db` | Follows the database logs (Ctrl+C to stop following) |
| `docker compose exec db psql -U app -d app` | Opens a SQL shell in the database |
| `docker compose stop` | Stops the containers. Data is kept |
| `docker compose down` | Removes the containers. Data is kept in the volume |
| `docker compose down -v` | **Deletes the database data.** Only when you want a clean database |
| `docker compose --profile full up -d --build` | Builds and runs db + app + agent2, the same as the demo |
| `docker compose --profile full up -d --build app` | Backup: runs only the app in Docker (works the same for `agent2`) |
| `docker compose --profile full build` | Builds the images only (what CI checks) |

### 5.6 Git, every task (from the repo root)

| Command | What it does |
| --- | --- |
| `git switch main && git pull` | Gets the latest main before you branch, so you start from current code and get fewer conflicts |
| `git switch -c feature/<name>` | Creates your branch (naming in section 8) |
| `git status` / `git diff` | Shows what changed. Read it before every commit |
| `git add <files>` or `git add -p` | Stages only what you mean to commit (`-p` asks hunk by hunk) |
| `git commit -m "feat: add approval endpoint"` | Commits with a clear message |
| `git fetch && git merge origin/main` | Brings the latest main into your branch. Merge, don't rebase: rebasing needs a force push, which can wipe work |
| `git push -u origin feature/<name>` | First push of the branch; after that, plain `git push` |
| `gh pr create --base main --fill` | Opens the PR (then fill in the template) |
| `gh pr checks` | Shows the CI status of your PR |

Stacked PRs (a branch made from another open PR's branch): merge them in order. We squash-merge, so after each merge the next PR conflicts on the files both changed (add/add). Fix it with `git merge origin/main` on the next branch. For code, keep the branch's side (`git checkout --ours <file>`), since it already contains the merged PR. For docs, keep both sides' lines and remove duplicates. Then run the checks and push.

## 6. Claude Code team setup

The repo ships a committed `.claude/settings.json` (team plugins) and `.mcp.json` (shared MCP servers). When you open the repo in Claude Code and trust the folder, it offers to install and enable them. Why: every teammate's agent has the same tools and rules, so it behaves the same way, and the reviewer knows what produced the code.

### 6.1 Install

Install Claude Code itself as in 5.1, then:

```bash
npm install -g typescript-language-server typescript pyright  # needed by the typescript-lsp and pyright-lsp plugins
cd <repo> && claude                                            # trust the folder, accept the plugin and MCP prompts
```

If the plugin prompt doesn't appear, install them by hand (this works in Git Bash on Windows too):

```bash
claude plugin marketplace add anthropics/claude-plugins-official
for p in pr-review-toolkit code-review code-simplifier frontend-design skill-creator \
         feature-dev commit-commands security-guidance claude-md-management hookify typescript-lsp pyright-lsp; do
  claude plugin install "$p@claude-plugins-official"
done
```

### 6.2 Team plugins

All of these come from the official `anthropics/claude-plugins-official` marketplace. Each plugin adds some tokens to every session; `claude plugin details <name>` shows how many.

| Plugin | What it gives you | Use it when |
| --- | --- | --- |
| feature-dev | `/feature-dev`: explore the code, design, build, review | Starting any new feature |
| frontend-design | Helps Claude make UI that doesn't look AI-generated. It's a helper, not the designer: references still come from you (7.3) | Any frontend page or component |
| commit-commands | `/commit`, `/commit-push-pr` | Committing and opening PRs |
| pr-review-toolkit | `/pr-review-toolkit:review-pr`: agents check tests, error handling, types and comments | Before you open a PR |
| code-review | Multi-agent PR review that filters out low-confidence findings | Vlad, when reviewing a PR |
| code-simplifier | Cleans up recently changed code without changing behavior | Once a feature works, before the PR |
| security-guidance | Warns on risky edits (injection, leaked secrets) | Always on, because the repo is public |
| claude-md-management | Keeps `CLAUDE.md` accurate (`/revise-claude-md`) | End of a session that taught us something |
| hookify | Turns "never do X" into an enforced hook | When an agent repeats a mistake |
| skill-creator | Builds project skills in `.claude/skills/` | Repeated recipes (e.g. "add an agent tool") |
| typescript-lsp | Type errors and go-to-definition for Claude in `frontend/` | Always on (needs the npm install above) |
| pyright-lsp | The same for Python in `backend/` and `agent2/` | Always on (needs the npm install above) |

Built into Claude Code, no plugin needed: plan mode (Shift+Tab), `/code-review`, `/security-review`, `/simplify`, and the Explore and Plan subagents.

When to use which is in `CLAUDE.md` ("Tools"), so every session knows it without being told.

### 6.3 Shared config committed to the repo

- `CLAUDE.md`: project rules every agent follows, in every session. It grows as we learn (7.2).
- `.claude/settings.json`: plugins, plus deny rules that block reading `.env` files and force-pushing, and an "ask" rule so `docker compose down -v` always needs your OK. These rules are a seatbelt; the real guard is branch protection (8.3).
- `.mcp.json`: the shadcn MCP server, so Claude adds shadcn components the right way. A docs MCP server for the agent libraries (3.3) is optional; the team agrees before adding one.
- `.claude/skills/` and `.claude/agents/`: shared project skills and subagents. TBD, added once we know what we repeat.
- Personal preferences go in `.claude/settings.local.json`, which is gitignored.

### 6.4 21st MCP (optional, personal)

An optional extra for frontend polish, not a main source (7.3). It lets Claude search 21st.dev for ready-made React + Tailwind components and add them to the code.

1. Get a free API key at 21st.dev/mcp.
2. Run `npx @21st-dev/cli@latest init --client claude` and paste the key when asked. (Alternative: `claude plugin marketplace add 21st-dev/magic-mcp`, then `/plugin install 21st`, with the key in the `API_KEY_21ST` environment variable.)
3. In Claude, ask it to "search 21st for a pricing section", or paste a 21st.dev component link.

Why personal, not committed: the key is tied to your account and the repo is public.

## 7. Working with the agent

There's no prompt template: describe the task to Claude in your own words. The guardrails live in `CLAUDE.md` (scope, shared files, secrets, real data), and the agent is told to ask when something is unclear. Why: a template gets skipped under hackathon pressure, while `CLAUDE.md` applies to every session automatically.

### 7.0 Start here: who does what, in parallel

Every session starts with `claude` in the repo root and the task in your own words; the `start-task` skill takes it
from there (branch, what to read, plan, checks, PR). No GitHub Issues: the Build phases in `roadmap.md` are the task
list. Post in the team chat what you take.

**Parallel without conflicts.** Phase 0 wrote the contracts (`contracts/`, `backend/app/policy.py`,
`backend/app/models/`), so each person builds against them in their own files:

| Who | Owns (only they edit) | Builds against |
| --- | --- | --- |
| Vlad | `backend/app/agents/`, `backend/app/a2a_messages.py`, `agent2/`, checks | models, policy, A2A + A2UI contracts |
| Seceac | `backend/app/models/`, migrations, `backend/app/services/`, `backend/app/api/` (replaces the 501 stubs), seed | models, policy, `contracts/openapi.json` |
| Stefan | `frontend/` (except `src/a2ui/catalog.tsx` shapes) | `contracts/openapi.json` (mocks), A2UI catalog |
| Mara, Ionela | demo documents, contract template, references, `src/locales/ro.json` wording, the pitch | `docs/product.md` (section 0) |

Rules that keep it conflict-free:
- **Small PRs, merged often** (under ~1000 lines, at least one a day per person). Long branches cause conflicts.
- **Pull `main` every morning and before every PR:** `git switch main && git pull`, then `git merge main` into your
  branch. Fix conflicts on your branch, never on `main`.
- **A contract change** (a model, an endpoint shape, a policy row, an A2A message, an A2UI prop) is its own small PR,
  announced in the chat, merged before the code that uses it. The contract tests fail until both sides match.
- **One migration at a time:** only Seceac writes migrations; anyone else who needs a column asks Seceac.
- **Docs:** add your own lines in `roadmap.md` / `decisions.md`; a conflict there is "keep both lines".
- **A conflict you can't resolve:** stop, ask the other person or Vlad; never force-push, never delete their code.

**When each phase can start** (gates, not dates):

| Phase | Starts when | Who |
| --- | --- | --- |
| 1: first slice (upload → read → check → dashboard live) | Contracts merged (#7, #10, #8, #9) and everyone runs `main` locally | Vlad: agent tools + run on upload; Seceac: login, seed demo case, upload, case endpoints; Stefan: theme + references first, then shell, dashboard, workspace on mocks |
| 2: rest of the MVP | Phase 1 slice works end to end on `main` (an upload shows up live on the dashboard) | Vlad: confirmations, late document, chat commands, A2A flows; Seceac: requests, bookings, Word draft + approve; Stefan: client portal, confirm, draft tab, slot picker, A2UI renderer |
| 3: stretch + polish | The demo script runs end to end on `main` | MCP (Seceac) + MCP App (Stefan), capability page, RO strings |
| 4: freeze | Hour 21 | Everyone: rehearse on the demo laptop, backup video |

Inside a phase, a person can start a task as soon as the contract it needs is on `main`; until the real endpoint
exists, the frontend uses a mock shaped like `contracts/openapi.json`.

### 7.1 Every task

1. **Run the `start-task` skill** (just describe the task; Claude follows it). Post in the team chat what you take, from the current roadmap phase. Why: no issues to manage, and nobody builds the same thing twice.
2. **Branch from fresh main:** `git switch main && git pull`, then `git switch -c feature/<name>`.
3. **Start `claude` in the repo root**, not inside `backend/`. Why: it then sees `CLAUDE.md` and `docs/`.
4. **Say what should work at the end** and which area it touches. Claude asks clarifying questions before coding. Answer them; don't let it guess.
5. **Use plan mode for anything more than a small fix** (Shift+Tab until it shows plan mode). A small fix is a typo, one style tweak, or a one-line bug in one file. Claude proposes a plan; you correct it and approve it. If you forget, Claude reminds you. Why: a wrong direction gets caught in one minute instead of after 300 lines of code.
6. **Frontend work:** give references (7.3).
7. **Before the PR:** run the checks (section 9) and read the whole diff yourself (`git diff main...`). Why: you're the author, not Claude, and Vlad reviews what you send.
8. **One session per task:** start fresh (`/clear`) for the next task. Why: leftover context from another task makes the agent drift.

### 7.2 Scope rules (also in CLAUDE.md)

- **One task per branch.** A new idea goes into the Proposed section of `docs/roadmap.md`, not into this PR. Why: small PRs get reviewed fast and rarely conflict.
- **Shared files need a heads-up** in the team chat and a mention in the PR. Claude asks you before touching them. The shared files: `pyproject.toml` + `uv.lock` (backend and agent2), `package.json` + its lock file, `compose.yaml`, the Dockerfiles, Alembic migrations, the app settings (`backend/app/config.py`, `.env.example`), the permission policy (`backend/app/policy.py`), `src/index.css` (the theme), `.github/`, `.claude/`, `.mcp.json`, and any API, AG-UI, A2A or MCP shape the other side depends on. Why: everyone depends on these, and a silent change breaks other people's work.
- **Docs evolve with the project.** When your work adds or changes a feature, command, convention or gotcha, update the docs in the same PR, but only where needed.
    - `docs/roadmap.md` and `docs/decisions.md`: update directly (add a proposal, move an item to Done, log a decision). Edit only your own lines to avoid conflicts.
    - `CLAUDE.md` and `docs/TEAM_PLAN.md`: put the change in your plan first (what changes and why), keep `CLAUDE.md` short, and log rule changes in `docs/decisions.md`.

  Why: docs that don't change with the app go stale and mislead every agent. Rule changes affect everyone's agent, so they get a plan and show up in review.
- **No drive-by changes:** no renames, reformatting or refactors of files the task doesn't need. Why: unrelated changes hide in the diff and collide with teammates' work.
- **Contracts first:** the sides agree on the shape before both start. REST: FastAPI's generated OpenAPI page at `/docs`. Agent tools and their permissions: `backend/app/policy.py`. AG-UI and A2UI message shapes: fixed by the spike (3.5), then changed only with a heads-up. Why: both sides can build in parallel, and the frontend's temporary mocks (10.2) match the real thing.
- **No new dependency without saying so** in the PR. A big one (a framework, or a library for state, UI or auth) gets agreed first and logged in `docs/decisions.md`. Why: every dependency is code nobody on the team reviewed.

### 7.3 Frontend: references, not vibes

Without references, AI produces the same generic look: a centered hero, purple-to-blue gradients, glassy cards, emoji icons, "Unlock the power of AI". Judges have seen it a hundred times. The frontend-design plugin helps, but you are the designer. **In practice: Claude runs the `design-brief` skill before any UI work**, which asks you for these references and waits for them.

1. **Theme first, once.** The frontend lead picks the colors (primary + neutrals), a font pair, the corner radius, the spacing feel, and light/dark. They become shadcn theme variables in `frontend/src/index.css` (tweakcn.com generates them) and get logged in `docs/decisions.md`. Why: one source of style keeps pages consistent no matter who, or which agent, built them.
2. **Give Claude references for every page or component:** screenshots of sites you like, a photo of a paper sketch, a drawing, a Figma frame, colors, fonts, patterns, or a component you saw somewhere. Paste or drag the image into the Claude chat, or give its file path. Say what to take from each (layout, spacing, colors, animation) and what to ignore. Why: your references are the main source of the design; the AI and its plugins only build it.
3. **Plan mode:** Claude describes the layout and which components it will use before writing code.
4. **Check the result in the browser yourself.** Screenshot what's wrong and send it back. Why: Claude can't see the rendered page unless you show it.
5. **Build on shadcn/ui base components** instead of hand-making buttons, inputs and dialogs. Why: they're accessible, tested, and pick up the theme. Fancier pieces from component sites are optional polish, used only where they fit the theme.

Where ideas and components come from. Your own references come first; the component sites are optional extras:

| Source | Use it for |
| --- | --- |
| Your references: screenshots, sketches, Figma, sites you like | The main input for every page's layout and feel |
| Mobbin, Dribbble, Land-book, Godly | Real product and landing-page screens to use as references |
| mui.com | We don't install MUI, but its components and templates are a great reference for clean, dense UI: screenshot them and match the feel in our theme |
| ui.shadcn.com (components + blocks) | Our base components and full-page sections; the shadcn MCP adds them |
| tweakcn.com | Generates the shadcn theme variables |
| 21st.dev (optional) | Extra polished React + Tailwind components; the 21st MCP (6.4) lets Claude search for and add them |
| magicui.design, ui.aceternity.com (optional) | Animated components and eye-catching effects. One per page at most |

Anti-slop check before a frontend PR:

- [ ] Uses our theme variables, not default shadcn colors or random hex values
- [ ] Icons from lucide-react, no emoji as icons
- [ ] Real copy written for our app: no lorem ipsum, no "Unlock the power of AI"
- [ ] At most one "wow" effect per page, and no gradients on everything
- [ ] Loading, empty and error states designed, not only the happy path
- [ ] Checked at phone width and laptop width
- [ ] Agent-native, not a chat box: the agent's work shows up in the app's own screens, not only in a chat panel

## 8. Git workflow

Nobody pushes to `main`. Every change goes branch → PR → green CI → Vlad's review → squash merge. Why: `main` is what we demo, so it must always build and run.

```mermaid
flowchart LR
    A[Branch from main] --> B[Commit + push]
    B --> C[Open PR]
    C --> D{CI green?}
    D -- "no: fix on the same branch" --> B
    D -- yes --> E{Vlad approves?}
    E -- "changes requested" --> B
    E -- yes --> F[Squash into main]
```

A red CI run or a change request sends the work back to the same branch and the same PR. After each merge, everyone runs `git merge origin/main` on their own branch.

### 8.1 Branch names

Use `<type>/<short-kebab-name>`, the standard GitHub-flow form. Git rejects branch names that start with a slash, so `/feature-name` won't work. Why prefixes: anyone can see what a branch is at a glance.

| Prefix | For | Example |
| --- | --- | --- |
| `feature/` | New functionality | `feature/approval-inbox` |
| `fix/` | Bug fixes | `fix/login-redirect` |
| `docs/` | Docs only | `docs/api-contract` |
| `chore/` | Config, dependencies, CI, Docker | `chore/ci-docker-build` |

### 8.2 PR rules

- **One task per PR, aim for under ~1000 changed lines.** Why: small PRs get reviewed in minutes and rarely conflict.
- **Title in commit style** (`feat: add approval endpoint`), the template filled in, and the roadmap phase / area. Why: the history stays readable.
- **Merge `origin/main` into your branch** before asking for review, and fix conflicts locally. Why: Vlad reviews what will actually land, and CI tests it.
- **Vlad reviews and merges every PR.** AI review (`/code-review`, `/pr-review-toolkit:review-pr`) is welcome, but a human reads the diff. Vlad's own PRs get approved by any teammate. Why: one person with the whole picture keeps the code consistent and spots overlapping work, and AI review misses intent.
- **Squash merge only;** the branch is deleted automatically. Why: one commit per feature on `main`, easy to revert if it breaks the demo.
- **Branch from a fresh `main`, or from your own previous unmerged branch; never from someone else's.** Why: after a squash merge, `main` has the work as one new commit, so a branch built on the old commits shows conflicts (it happened with #5). Stacking on your own branch is fine when your next task needs the last one (overnight, before Vlad merges): say "stacked on <branch>" in the PR, and right after the earlier PR is merged, merge `origin/main` into the next branch, keeping your side. Independent tasks still branch from `main`.
- **After your PR is merged:** `git switch main && git pull`, then delete the local branch with `git branch -D <name>` (plain `-d` refuses after a squash merge) or run `/clean_gone`.
- **Conflicts:** the PR merged second resolves them, together with the author of the other change. Why: together they know both changes.

### 8.3 GitHub settings (Vlad, once)

Why: rules GitHub enforces can't be forgotten under pressure, while agent deny rules are only a seatbelt.

- **Ruleset on `main`:** require a PR, 1 approval and the `backend`, `agent2` and `frontend` status checks (add each once its job has run on a PR); block force pushes and deletion; no bypass list.
- **Merge options:** squash merge only; automatically delete head branches.
- **Security (free on public repos):** secret scanning with push protection, Dependabot alerts, CodeQL default setup.
- Add Mara, Ionela, Seceac and Stefan as collaborators with write access.

## 9. Testing and CI

Every PR to `main` runs these jobs. `main` only accepts a PR when `backend`, `agent2` and `frontend` pass. Run the same commands locally first. Why: CI is the safety net, not the first check, and a local run is faster than waiting for CI.

| Job | Runs | Catches |
| --- | --- | --- |
| backend | `uv sync --locked` → `ruff check` → `ruff format --check` → `pyright` → `pytest`, with a Postgres service | Lint and format errors, type errors, failing tests |
| agent2 | The same, in `agent2/` (no Postgres service yet) | The same |
| frontend | `npm ci` → `npm run lint` → `npm test` → `npm run build` | Lint errors, type errors, failing tests, a broken bundle |
| docker | `docker compose --profile full build` | A broken demo build, found before demo day |

Left out on purpose: real AI API calls (they're faked, 3.2), and browser end-to-end tests. One Playwright smoke test is TBD if we have time.

**Never skip, disable or weaken a test to make CI green.** Fix the code, or say what's broken. Why: a red test is information, and silencing it hides the bug until the demo.

### 9.1 Test conventions

- **Backend and agent 2:** pytest + pytest-asyncio.
    - Endpoints: FastAPI's test client (httpx).
    - Services: tested directly, against a real Postgres (local Docker or the CI service); each test runs in a transaction that is rolled back.
    - Agents: run on a scripted fake model (a small stand-in for ADK's model class that returns planned replies and tool calls), never the real API.
    - Permissions: one test per capability-table row and actor (allowed, needs approval, user only, denied).
- **Frontend:** Vitest + React Testing Library + jsdom. Test what the user sees, not internals, and mock the API calls in tests. Why: tests then survive refactors and break only when behavior breaks.
- **Every feature PR** adds tests for its main path. **Every bug fix** adds a test that fails without the fix. Why: the bug can't come back silently.
- **Fakes and mocks are fine inside tests.** That's what tests are for. App code follows 10.2.
- **Manual demo check:** after every prompt or model change, run the three rehearsed demo goals against the real model. Not in CI: it uses quota. Why: agents are unpredictable, and this is how we know the demo still works.

### 9.2 Workflow file: `.github/workflows/ci.yml`

Read the file itself; this section only explains it (a copy here would go stale). Added during scaffolding, 2026-12-05.

- **backend:** a Postgres 18 service, then `uv sync --locked` → ruff check → ruff format --check → pyright → `alembic upgrade head` (migrations apply to an empty database) → pytest.
- **agent2:** the same in `agent2/`, without Postgres (add the service once agent 2 stores data).
- **frontend:** Node from `.nvmrc`, then `npm ci` → lint → test → build.
- **docker:** `docker compose --profile full build`, after the other jobs pass.
- **Action versions** (checked 2026-12-05): `actions/checkout@v7`, `astral-sh/setup-uv@v10.4.2` (it publishes no floating major tag), `actions/setup-node@v7`.

## 10. Rules

Each rule exists because breaking it costs the team time or the demo. Secrets and real data are the two with no exceptions.

### 10.1 Secrets

- **Never commit keys, passwords or tokens.** Real values go in `.env` (gitignored); `.env.example` lists every variable with dummy values. Why: the repo is public, and bots scan GitHub for keys within minutes.
- **If push protection blocks a push** because it found a secret, remove the secret. Don't bypass the block.
- **If a key leaks anyway, revoke it first**, then clean up. Why: the git history is public, so deleting the file isn't enough.
- **Never paste keys** into a chat with Claude, an issue or a PR. Why: chats and issues get copied and shared.

### 10.2 Real data only

The running app shows only what the real backend returns. If an endpoint fails or returns the wrong thing, the UI shows the real error or empty state, and the bug gets fixed or reported. No hardcoded results, no silent fallback to sample data, no `except` that returns dummy values. The same goes for agents: if Claude can't make something work, it must say so, not fake success. Our app's agents follow it too: a failed tool returns its error to the model and the UI, and the agent never reports a success it didn't have. Why: fake data makes a broken feature look finished, and we'd find out during the demo, in front of the judges.

**One exception: mocks for endpoints that don't exist yet.**

- They live only in `frontend/src/mocks/`.
- Each one is marked `// MOCK: remove when GET /api/<path> exists (#<issue>)`.
- They follow the agreed API contract (7.2).
- They're named in the PR description.
- The PR that connects the real endpoint deletes the mock.

Why: the frontend can work in parallel without mocks lingering or hiding a broken backend.

- **Tests** may use fakes (9.1).
- **Demo seed data** in the database is allowed if the team agrees. It's real data, served through real endpoints.

### 10.3 Dependencies and code

- **Commit the lock files** (`package-lock.json`, `uv.lock`). Why: everyone and CI get identical versions.
- **Name every new dependency in the PR description;** big ones get agreed first and logged in `docs/decisions.md`. Why: each one is unreviewed code that we now own.
- **Remove dead code, debug prints and commented-out blocks** before the PR. Why: they confuse the next person and the next agent.

### 10.4 Definition of done

- [ ] It works when you run it and click through it, not only in tests
- [ ] Tests added or updated; the backend check (5.3) and/or `npm run lint && npm test && npm run build` pass locally
- [ ] Real data only: no mock left for an endpoint that now exists, no faked results
- [ ] You read the whole diff: no secrets, no unrelated changes, no leftovers
- [ ] Frontend: the anti-slop check (7.3) passes
- [ ] Docs updated if behavior, commands or decisions changed
- [ ] PR opened with the template, CI green, Vlad approved

## 11. Open questions

Decide these in the first hour, then log each answer in `docs/decisions.md`.

- [x] Project idea in one sentence (section 1, `docs/product.md`)
- [ ] The before/after number for the pitch
- [x] Agent 1's job, agent 2's job and who it represents, and which actions need approval
- [x] A first capability table: actors × capabilities (`docs/product.md` 2)
- [ ] Build time, submission deadline and demo slot
- [x] Owner for each area (section 2); pitch lead: Mara or Ionela, TBD
- [x] Spike (owner: Vlad, Phase 0): all four checks passed, stack locked, model `gemini-3.8-flash` (results in `decisions.md`). Free-tier limits aren't in Google's docs: each person reads theirs in the AI Studio dashboard
- [x] Model: Gemini via Google AI Studio keys, free tier first (exact Flash model and EU use still to check)
- [ ] Demo laptop (3.4): whose laptop, and the full stack runs on it
- [x] MCP Apps demo host: our own app's agent chat
- [ ] Demo script, minute by minute (`docs/product.md` 8)
- [ ] UI theme: colors, fonts, radius, light/dark, plus 3 to 5 reference sites (frontend lead, 7.3)
- [ ] Vlad: create the repo, apply the 8.3 settings, add collaborators
- [ ] Vlad: scaffolding (5.2), Phase 0
- [ ] Vlad: contracts as code (Phase 0): first DB models + migration, API schemas and endpoint list, A2A message types, A2UI component catalog
- [ ] File storage for uploads: proposal is a local gitignored folder, metadata in Postgres
- [ ] Everyone: install uv and Python 3.14 (5.1), the check command passes, Claude plugins installed including pyright-lsp (6.1), and optionally a 21st.dev API key (6.4)
- [ ] Project skills or subagents worth sharing in `.claude/`
