# Roadmap

Big picture and the task list: the Build phases below are what we work on (no GitHub Issues).
Anyone updates it in their PR: add proposals, tick milestones, add finished features to Done.
Edit only your own lines, so PRs don't conflict.

## Milestones
- [x] M0 Setup: repo, rulesets, scaffold, CI green on an empty app, everyone runs it locally, 2026-12-05
- [x] M1 Spike: the checks in TEAM_PLAN 3.5 pass; stack locked (ADK), 2026-12-05
- [ ] M2 MVP: the NOTARLY flow end to end on the demo laptop (docs/product.md 3): booking → uploads → the office agent reads and checks → requests → the notary confirms → draft → approval, over AG-UI + A2UI
- [ ] M3 Interop: the client assistant running as its own service and talking to the office agent over A2A; the MCP App rendering inside our agent chat
- [ ] M4 Polish + demo: the late-document moment, Romanian toggle, capability table page, README for judges, backup video, feature freeze
- [ ] M5 Pitch: slides, script, before/after number, submission (TBD)

## Where we are (2026-12-06, late night): read this first
A new session on any laptop starts here. Phases 0–2 are done and merged: the backend in PRs #18–#33, the frontend
screens and the office agent chat in #36–#41 (Stefan). Phase 3 is next. See Done below for each piece.

**Built (on `main`):**
- Backend (agent 1): every endpoint in `contracts/openapi.json` works.
  - Cases, dashboard, checklist and documents; upload, which starts the office agent's run (read with Gemini, then
    the checks); the 7 checks and legal questions; case fields with confirm and confirm-clean; late-document
    invalidation; requests; the Word draft with approve and send back; bookings, slots, invites, party facts.
  - The office agent chat over AG-UI at `/api/agent` and `GET /api/agent/approvals`. Its `create_request` waits
    for the notary's approval in the chat (#41); approved and rejected requests are logged with their approval.
- Agent 2 (client assistant): its tools (`my_requests`, `my_checklist`, `answer_request` with the client's
  confirmation). The backend tells it about each new request over A2A.
- Frontend:
  - Notary: dashboard (needs you, upcoming, the agents' live feed), cases list, case workspace (Documents, Case
    form, Findings, Requests, Draft).
  - Seller/buyer: portal (my cases, booking requests; per case: what is still needed with upload in place, the
    office's messages with reply, yes/no facts) and booking with the week slot picker.
  - Office agent chat: a panel docked beside every notary page (AG-UI), with the approval card, and A2UI
    surfaces from the agent (the case form, the conflicts side by side); capability page `/capabilities`.

**Next, in this order** (steps 1–2 done on local branches `feature/a2ui-chat` and `feature/client-chat`, stacked, not pushed; plan: [docs/plans/next-a2ui-chat.md](plans/next-a2ui-chat.md)):
1. [x] **A2UI in the office chat** + the **capability page** (branch `feature/a2ui-chat`, not merged yet).
2. [x] **The client's chat with their assistant, Paperclip (A2A)** (branch `feature/client-chat`): the backend relay
   (`/api/my-assistant/*`), the chat panel for sellers/buyers, agent 2's upload cards and slot picker (A2UI), booking
   from the picker (`GET /api/assistant/slots` for agent 2). Checked in the browser on `gemini-3.6-flash`.
3. [x] **MCP server + MCP App** in our chat (branch `feature/mcp-app`, stacked on `feature/client-chat`): `/api/mcp/`
   (`list_cases`, `run_checks`, `compare_documents` with its app); ask the office agent "Compare the documents in case
   N" and the comparison opens in the chat. Outside clients: set `MCP_TOKEN` and point them at
   `http://localhost:8000/api/mcp/` with `Authorization: Bearer <token>`.
4. **Phase 4** (feature freeze, 2026-12-06): [x] README for judges (`README.md`); rehearsal, backup video.
   Before the demo: merge `feature/a2ui-chat` → `feature/client-chat` → `feature/mcp-app` into `main` (stacked, in
   that order); Gemini key with billing on; `SESSION_SECRET` set; `--reset-demo`; upload the demo documents with the
   area conflict (title 68.20 vs land registry 74,50 mp) so the comparison shows it.
5. **2026-12-07**: swap in the real contract template (the TODO below; Mara, Ionela, Vlad).

**Known issues:**
- Default model is `gemini-3.5-flash-lite` since 2026-12-06 (answers in ~1 s; 3.8, 3.7 and 3.6 answered 503 or took 30+ s that day). Smarter but slower: `GEMINI_MODEL=gemini-3.6-flash`. A `GEMINI_MODEL` line in `.env` overrides the default.
- Demo data on Stefan's laptop after testing: a pending booking (Fri 2026-12-11 14:00) and request #20 on
  NTR-2026-001. Reset before a rehearsal.

**Run everything locally:**
1. Copy `.env.example` to `.env` and fill it in:
   - `GOOGLE_API_KEY`: needed for reading documents and for the chat.
   - `AGENT2_SERVICE_TOKEN`: any secret string; the backend and agent 2 share it.
   - `SESSION_SECRET`: optional. Without it, logins and invite links don't survive a restart.
2. `docker compose up -d db`.
3. In `backend/`: `uv sync`, `uv run alembic upgrade head`, `uv run python -m app.seed --reset-demo`, then `uv run fastapi dev app/main.py` (on Windows use `uv run fastapi run app/main.py` and restart it after backend changes: see Proposed).
4. In `agent2/`: `uv sync`, then `uv run fastapi dev app/main.py --port 8001`.
5. In `frontend/`: `npm ci`, then `npm run dev`.
6. Log in as `notary`, `seller` or `buyer`.

**Gotchas:** TEAM_PLAN 5.3 (backend) and 5.6 (stacked PRs).

## Build phases
Owners in TEAM_PLAN section 2. Each coder works on their own branch with their own Claude session; PRs stay under
about 1000 lines. Post in the team chat what you take.

**Phase 0: Vlad alone, so the others can work in parallel (done 2026-12-05)**
1. [x] Scaffold (TEAM_PLAN 5.2) in two PRs: backend + agent2 skeleton + compose + CI, then frontend.
2. [x] Spike on a throwaway branch (TEAM_PLAN 3.5, 90 min); results in `decisions.md`; stack locked or LangGraph.
3. [x] Contracts as code: first DB models + migration, API schemas and endpoint list, A2A message types, A2UI component
   catalog. Seceac and Stefan review this PR.
4. [x] Done when everyone has pulled `main` and runs the app locally (M0 + M1).

Meanwhile no code from the others: Seceac reads `product.md` and drafts what the data layer needs; Stefan collects
references with Mara and Ionela and sketches the three screens; Mara and Ionela make the fake documents and the
contract template, then draft the demo script.

**Phase 1: first vertical slice, until about hour 8** (upload → the agent reads → checks → the dashboard shows it live)
- Vlad: office agent in ADK on Postgres sessions (as in the spike). Tools are thin wrappers over services that
  call `policy.check()`: extract fields with Gemini (value + page + quote into `extracted_field`), run the checks
  (pure functions with tests: completeness, owner, area, cadastral, expiry, marriage, mortgage; each records the
  document versions it read in `check_result_document`), create a request. An agent run on every upload, every
  action in `agent_action`. AG-UI endpoint to the dashboard; `GET /api/agent/approvals`. Endpoints: checks
  (list, run), document fields, agent actions. Fake-model tests only.
  Done when: an upload is read and checked, and the dashboard shows it live.
- Seceac: username login with a session cookie, `GET /me`, the demo role switcher (a real user switch); seed the
  demo case (apartment, married seller, one buyer, appointment tomorrow); upload + file storage (a new version is
  a new `document` row with `is_current`); `/cases`, `/cases/{id}`, checklist (from `document_requirement` and
  per-party facts), documents, `/dashboard`. Services call `policy.check()` and scope to the user's own cases.
  Tests on real Postgres with the `db` fixture. Replace each 501 stub you build.
  Done when: the seeded users log in, and the notary sees the demo case with its checklist.
- Stefan: theme + references first (`design-brief`); app shell with the role switcher and the EN/RO toggle;
  notary dashboard (needs you, upcoming, what the agents did) and case workspace tabs (documents, case form,
  findings). Mocks in `frontend/src/mocks/` shaped like `contracts/openapi.json`, swapped for real endpoints as
  they land. Open approvals reload after a refresh.
  Done when: the three screens render from mocks and switch to real data as endpoints are built.
- Mara, Ionela: references for every screen, fake SPECIMEN documents (including the late one, 68.20 m²), the
  contract template with placeholders, the demo script draft from product.md section 0.

**Phase 2: the rest of the MVP, hours 8–16 (done 2026-12-06)**
- [x] Vlad: confirmations + late-document invalidation; client assistant in `agent2/` + A2A (requests).
  A2UI payloads, the client's chat relay to agent 2 and booking over A2A moved to Phase 3.
- [x] Seceac's part, built by Vlad: requests, booking + slots, invites, party facts, legal questions, Word draft +
  approve / send back.
- [x] Stefan: notary dashboard, cases list, the whole case workspace (Documents, Case form, Findings, Requests,
  Draft), the client portal with booking, and the office agent chat with the approval card. The A2UI renderer moved
  to Phase 3.

**TODO 2026-12-07 (Mara, Ionela, Vlad):** replace the PLACEHOLDER contract template `backend/app/templates/apartment_sale.docx` with the office's real one; keep its placeholder names (case field keys with `_` for `.`, plus `case_number`, `today`, `seller_married`, `buyer_married`, `mortgage`; sections with `{%p if ... %}` / `{%p endif %}`). Then run `uv run pytest tests/test_drafts.py`.

**Phase 3: stretch + polish, hours 16–21:** A2UI in the office chat (payloads + renderer) and the capability page;
the client's chat with their assistant over A2A; MCP server (Seceac) + MCP App in the chat (Stefan); Romanian
strings in; the late-document moment rehearsed. Order and plan: "Next" in Where we are.

**Phase 4: hours 21–24:** feature freeze, rehearsals on the demo laptop, backup video, README for judges.

## Proposed (ideas not yet agreed)

- After the hackathon (technical, from the 2026-12-06 build):
  - A failed model call (timeout, 429 quota, 503) ends the office chat's run with no message: ag_ui_adk logs the error but the chat shows nothing. Emit RUN_ERROR and show it (rule 6) (Vlad)
  - Model fallback: on 429/503 retry the turn on a second `GEMINI_MODEL`, and show which model answered (Vlad)
  - MCP App actions: pick the right value inside the comparison app (`tools/call` from the app through the host, as the notary), not only in the A2UI surface (Vlad)
  - MCP Apps in outside hosts: tested with our own host only; check Claude Desktop with `MCP_TOKEN`, and serve the app from a separate origin as the spec's sandbox proxy (Vlad)
  - Paperclip on MCP too: the client's own tools for outside clients, with the client's rights (Vlad)
  - Agent action log per chat turn in the UI (which tools, how long, which model) for the judges' "agent execution" view (Vlad)
- On Windows, `uv run fastapi dev` restarts on file changes it sees under `backend/.venv` (seen 2026-12-06), which kills the office agent's background run after an upload, so nothing is read or logged; `uv run fastapi run app/main.py` (no reload) avoids it. Limit the reload to `app/`, and consider resuming an interrupted run (Stefan)
- Client assistant: answers from existing uploads without a confirmation (`answer_from_uploads`) (Vlad)
- Agent 2's agent card advertises `http://localhost:8001`; with `docker compose --profile full` the backend reaches it at `http://agent2:8001`, so make the card URL a setting before a Docker demo (Vlad)
- Real login: email + password or phone + SMS code, 30-day session (Vlad)
- Human office-assistant role: the notary's rights minus approval (Vlad)
- Booking by phone (flow B): the notary creates the case and sends invite links (Vlad)
- The agent marks placeholders when a notary uploads a new contract template (Vlad)
- Later documents: owners' association certificate, spouse consent, bank consent (Vlad)
- New case type: prenup (marriage agreement) (Vlad)
- Other cases: house sale, donation, inheritance; several owners; power of attorney (Vlad)
- Real SMS or email reminders for overdue requests (Vlad)
- Morning check of tomorrow's cases by the office agent (Vlad)
- A separate drafting agent, if useful (Vlad)

## Done
- (one line each: feature, PR #)
- Scaffold: backend, agent2, compose, CI (#4); frontend, served by the backend in Docker (#5)
- Spike: ADK approvals, restart, A2A on Postgres (#6)
- Contracts: DB tables + migration 0001 + seed (#7); API endpoints + schemas + permission policy (#10); A2A messages, agent 2 state in Postgres (#8); A2UI catalog + backend builders (#9)
- Team workflow: `start-task` and `design-brief` skills, product summary, demo brief (#14)
- Login: username-only session login, logout, `GET /api/me`, `GET /api/auth/users` for the role switcher (Seceac)
- Checks: the 7 case checks as pure functions + field-key contract (Vlad)
- Checks service: run and list the checks, results linked to the document versions they read; `GET/POST /api/cases/{id}/checks` (Vlad)
- Reading: the office agent reads each upload with Gemini (value + page + quote), then runs the checks; every step in `agent_action`; `GET /api/documents/{id}/fields`, `GET /api/agent-actions` (Vlad)
- Office agent chat: `/api/agent` (AG-UI) with tools run_checks, list_checks, document_fields, agent_activity; `GET /api/agent/approvals` (Vlad)
- Demo case seed: apartment sale `NTR-2026-001`, married seller, one buyer, appointment tomorrow 10:00, no documents; `uv run python -m app.seed --reset-demo` recreates it (Seceac)
- Cases: `GET /api/cases`, `/api/cases/{id}` (one-line reason from the check results), `/api/dashboard` (needs you, upcoming, agents in the last 24 h), `/api/cases/{id}/checklist`, `/api/cases/{id}/documents`; a seller or buyer sees only their cases and their side's documents (Vlad, for Seceac)
- Upload: `POST /api/cases/{id}/documents` (PDF/JPEG/PNG up to 10 MB, a new version per re-upload, starts the office agent run), `GET /api/documents/{id}/file`; a seller or buyer uploads and downloads only their side's documents (Vlad, for Seceac)
- Confirmations: case fields built from what was read (`GET /api/cases/{id}/fields` with sources), the notary confirms one or every clean one (`POST /api/fields/{id}/confirm`, `.../fields/confirm-clean`); a late document version marks only the checks, confirmed fields and draft that read the old one out of date (Vlad)
- Requests: `GET/POST /api/cases/{id}/requests`, `POST /api/requests/{id}/answer` (only the addressee, once, with a text or their own document); office agent tool `create_request` names a side (seller/buyer), never a user id (Vlad)
- Draft: `POST /api/cases/{id}/drafts` (from confirmed fields only; 409 lists what is unconfirmed), `GET .../drafts/current`, approve / send back (notary only), `GET /api/drafts/{id}/file` (Word); office agent tool `generate_draft`; a late document makes the draft out of date and reopens an approved case (Vlad)
- Client assistant's door into the backend: service token + `X-On-Behalf-Of` (seller or buyer only); `GET /api/assistant/requests` (open ones), `GET /api/assistant/checklist`, `POST /api/assistant/requests/{id}/answer` (needs `approved`, the client's OK); each call in `agent_action` (Vlad)
- Client assistant (agent 2): A2A only with the service token, run as the named client; tools `my_requests`, `my_checklist`, `answer_request` (client confirms first); the office agent's `create_request` tells the addressee's assistant over A2A (`DocumentRequest`/`ClarificationRequest`), a failure logged and told to the model (Vlad)
- Bookings: `GET /api/slots` (free 1-hour slots, Mon-Fri 9-17 Romanian time), `GET/POST /api/bookings`, the notary accepts (creates the case `NTR-YYYY-NNN` with the requester and their yes/no answers as facts) or declines; `POST /api/cases/{id}/invite` (signed link, 7 days) and `POST /api/invites/{token}/accept`; `PUT /api/cases/{id}/parties/me/facts` (apartment facts only from the seller) (Vlad)
- Legal questions: the checks open one per kind (a married party: spouse consent; a mortgage), once; `GET /api/cases/{id}/legal-questions`, `POST /api/legal-questions/{id}/decide` (notary only); an open one blocks the draft (Vlad)
- Notary dashboard: needs you (accept / decline a booking there, Open for the rest), upcoming appointments with the reason, the agents' 24 h summary, a live feed of `GET /api/agent-actions` polled every 5 s; `/cases/:id` shows "not built yet" until the case workspace
- Cases list and case workspace, part 1: `/cases`, `/cases/:id/:tab` with the case header and tabs; Documents (checklist, current versions, what the agent read with page and quote, upload for any side) and Case form (each value with its sources, confirm one, confirm all clean, out-of-date marked)
- Case workspace, part 2: Findings (the 7 checks with what they compared, run again, decide legal questions), Requests (list with overdue, who sent it, the answer; new request to a party), Draft (generate, the 409's missing list, approve, send back with a comment, download Word)
- Client portal: `/portal` (my cases, my booking requests with their status) and `/portal/cases/:id` (what is still needed from me and my spouse, upload in place; the office's messages, answered with a text or a document; yes/no answers about me and the apartment that shape the checklist)
- Booking: `/portal/book`, a week at a time Monday to Friday (from Saturday on it opens on next week), the free hours under their day, property type and yes/no answers; a 409 says the hour was taken and reloads the free hours
- Office agent chat: a panel docked beside every notary page (top bar button), the conversation over AG-UI with each tool the agent used, an approval card before a request reaches a client (Approve / Reject), the thread and its open approvals back after a refresh; the agent's `create_request` needs that approval
- Phase 2 close: backend tests look only at the rows they make, so demo data in the dev database no longer fails them; the case form, checklist and client case page show refresh errors they used to hide; an answer that failed after its upload says the file is in and retries without uploading again (Vlad)
- A2UI in the office chat: `show_case_form` (confirm all clean + the fields to review) and `show_conflicts` (two values side by side with page, quote and a link; pick one, or ask for the document again) render under the tool's line; `list_upcoming_cases` for "What's blocking tomorrow's cases?"; `POST /api/fields/{id}/confirm` takes the picked `value`; capability page `/capabilities` from the policy (Vlad)
