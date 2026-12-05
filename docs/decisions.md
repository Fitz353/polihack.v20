# Decisions

One line per decision, newest first. Anything that changes the stack, a shared file or a team rule goes here.
Format: date · decision · why · who

| Date | Decision | Why | Who |
| --- | --- | --- | --- |
| 2026-12-05 | No deployment: the demo runs locally from one laptop (Postgres in Docker, app on :8000, agent 2 on :8001), rehearsed on that laptop; backup: a recorded video. Replaces the 2026-12-04 hosting decision | Organizers allow a local demo; no free-tier sleep, RAM limits or public-URL abuse to handle | Vlad |
| 2026-12-05 | Still no CopilotKit, after the mentor suggested it: we use AG-UI directly (`@ag-ui/client` is CopilotKit's own package) | Its Node runtime is only an extra layer between our UI and the same AG-UI agent; A2A, MCP Apps and permissions are the same work either way; its chat UI is the look the theme rules out | Vlad |
| 2026-12-04 | Day-one spike (TEAM_PLAN 3.5) gates the stack: approval round trip, survives a restart, A2A between ~~deployed~~ agents (local services since 2026-12-05); if ADK fails, switch to LangGraph | Every library here is young; prove the hard part before feature work | Team |
| 2026-12-04 | ~~Hosting: free tiers only, but a live deployed app (not only a video); hello-world deployed during setup, auto-deploy from `main`~~ (superseded 2026-12-05: local demo); all state in Postgres | Free hosts sleep and restart; deploy problems found early, not before the pitch | Team |
| 2026-12-04 | AI model TBD, likely Gemini; called from backend services only; a key per developer plus one demo key; agents run on a fake model in tests | Cost; free tiers have daily limits; tests must not use quota or secrets | Team |
| 2026-12-04 | One service layer for REST, agent tools, A2A and MCP; permission policy in code (`policy.py`) generates the capability table; one role per actor (user roles, agent 1, agent 2, outside MCP agents); every agent action logged | Mandatory capability mapping; one enforcement point can't drift | Team |
| 2026-12-04 | Database: PostgreSQL 18 required; SQLAlchemy 2 async + asyncpg + Alembic; `lazy="raise"`; ruff `ASYNC` rules | ADK is async and stores sessions in Postgres; guards against the usual AI async mistakes | Team |
| 2026-12-04 | Frontend stays React + Vite (no Next.js); agent UI with `@ag-ui/client` + `@a2ui/react` on shadcn; no CopilotKit | One server and one URL; CopilotKit adds a Node runtime and a chatbot look the theme rules out | Team |
| 2026-12-04 | All four protocols: AG-UI, A2UI, A2A, MCP Apps; agent 2 runs as its own service (a separate process on :8001) | Interoperability requirement; each protocol done properly with a clear role | Team |
| 2026-12-04 | Agent framework: Google ADK (fallback LangGraph) | First-class multi-agent and A2A both ways; Gemini native; approvals over AG-UI via resumable runs | Team |
| 2026-12-04 | Backend switched from Spring Boot/Java to Python 3.14 + FastAPI + uv | Agent protocol libraries are Python/TS-first; no code existed yet; AI writes most code | Team |
| 2026-12-04 | Theme: "WebDev with AI: Build an Agent-Native Web Application" (Purpose, Capability Mapping, Agent Execution, Interoperability) | Announced by the organizers | Organizers |
| 2026-12-03 | Docs evolve in normal PRs: roadmap/decisions updated directly; CLAUDE.md and TEAM_PLAN.md changes go through a plan | Docs that don't change with the app go stale and mislead agents | Team |
| 2026-12-03 | Frontend design comes from our own references; 21st.dev, Magic UI, Aceternity are optional polish | Avoid the generic AI look; keep one consistent design | Team |
| 2026-12-03 | No prompt template; the agent asks when unclear; plan mode for anything more than a small fix | Rules in CLAUDE.md apply automatically; plans catch a wrong direction early | Team |
| 2026-12-03 | Real data only; mocks only for endpoints that don't exist yet, in `frontend/src/mocks/` | Fake data hides broken features until the demo | Team |
| 2026-12-03 | Frontend design: theme first, references for every page, anti-slop check | Avoid the generic AI look | Team |
| 2026-12-03 | UI: Tailwind CSS 4 + shadcn/ui + lucide-react; MUI only as a visual reference | Paste components from 21st.dev/shadcn; own the code; don't mix two design systems | Team |
| 2026-12-03 | Hybrid dev setup: everyone installs the tools; DB in Docker; apps run natively; full stack in Docker for demo/CI (JDK 25 replaced by uv + Python on 2026-12-04) | Fast reload; IDE, debugger and Claude work directly; live editing in Docker on Windows is slow and flaky | Team |
| 2026-12-03 | Windows users run commands in Git Bash; LF line endings via `.gitattributes` | Same commands on Windows, macOS and Ubuntu | Team |
| 2026-12-03 | PRs into `main` only; Vlad reviews and merges; squash merge | No broken or conflicting work on `main` | Team |
| 2026-12-03 | Branches named `feature/`, `fix/`, `docs/`, `chore/` + kebab-case name | Standard GitHub flow; one task per branch | Team |
| 2026-12-03 | CI on GitHub Actions: backend checks, frontend lint/test/build, docker build | Catch breakage before merge, not at demo time | Team |
| 2026-12-03 | ~~Spring Boot 4.2 + Java 25 + Maven~~ (superseded 2026-12-04); React 19 + Vite 8 + TypeScript; Node 26 | Current defaults of start.spring.io and Vite | Team |
| 2026-12-03 | AI called only from the backend; never from tests or CI | Public repo: keys must stay server-side | Team |
