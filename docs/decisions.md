# Decisions

One line per decision, newest first. Anything that changes the stack, a shared file or a team rule goes here.
Format: date · decision · why · who

| Date | Decision | Why | Who |
| --- | --- | --- | --- |
| 2026-12-05 | Team split: three coders (Vlad: setup + agent core + agent 2/A2A; Seceac: domain + data; Stefan: frontend); Mara and Ionela own pitch, demo documents, contract template, references, translations and testing. Vlad does Phase 0 alone (scaffold, spike, contracts as code) before parallel work starts; phases in `roadmap.md` | One person sets the foundation so three parallel streams don't conflict; Vlad takes the riskiest part | Team |
| 2026-12-05 | The app is NOTARLY: AI agents prepare a notary's case files for an apartment sale; spec in new `docs/product.md` (a 4th docs file). The original Romanian spec `NOTARLY_AI_SPECIFICATII.md` is gitignored (superseded) | A real, repetitive workflow with a clear before/after; the spec is long and agents need it in one place | Team |
| 2026-12-05 | Pitch framing: one notary handles more cases with a better workflow, not "replaces staff" | Same message, but notaries and judges take it better | Team |
| 2026-12-05 | Humans: notary, seller, buyer. A human office-assistant role stays open (likely later); permissions per role so adding it is cheap | Offices usually have staff; it is also the fallback when the AI fails | Team |
| 2026-12-05 | Agent 1 = office agent (works for the notary); agent 2 = client assistant (one per client, same code), linked over A2A. No further agent splits | Agents split only where a different party has different rights; errors drop through code checks and notary confirmation, not more agents | Team |
| 2026-12-05 | Client assistant may send existing uploads and answer facts from them; new statements, consents or decisions need the client's OK | Useful without acting beyond what its client said | Team |
| 2026-12-05 | The notary confirms fields (not findings): clean fields in one click, flagged fields one by one; confirming, legal decisions and draft approval are notary-only | Drafts are built from field values; without staff, confirming every field would move the busywork to the notary | Team |
| 2026-12-05 | Protocols: AG-UI + A2UI must; A2A and MCP Apps planned and kept cheap; the MCP App renders inside our app's agent chat (our frontend is the host), not in Claude Desktop or another outside host | The requirement is 2; one service layer makes the rest thin; the demo stays in one app | Team |
| 2026-12-05 | Booking flow A: the client books through the client assistant (slot picker), the notary accepts. Phone booking (flow B) later. Fixed notary hours; agents work any time and queue the notary's part | Agent-native from the first contact; the document list is known before the appointment | Team |
| 2026-12-05 | Draft = Word contract from a public base template, filled from confirmed data; the notary approves in the app, then edits in Word. We are not a Word editor | The app's job is the preparation, not document editing | Team |
| 2026-12-05 | Demo: username-only login with seeded users, plus a demo-only role switcher (real user switch, state in Postgres, never resets). Real login later | We are short on time; permissions still come from the logged-in user | Team |
| 2026-12-05 | UI in English with a Romanian toggle; new dependency react-i18next. Documents and contract stay Romanian | Judges read English; the users are Romanian notaries | Team |
| 2026-12-05 | AI model: Gemini with keys from Google AI Studio, free tier first, billing if we hit limits | We can't work without agents; the demo uses fake documents only | Team |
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
