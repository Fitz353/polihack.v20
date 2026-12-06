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

## Build phases
Owners in TEAM_PLAN section 2. Each coder works on their own branch with their own Claude session; PRs stay under
about 400 lines. Post in the team chat what you take.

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

**Phase 2: the rest of the MVP, hours 8–16**
- Vlad: confirmations + late-document invalidation; notary chat commands; A2UI payloads; client assistant in
  `agent2/` + A2A (booking, requests).
- Seceac: requests, booking + slots endpoints; Word generation (new dependency docxtpl) + approve endpoint.
- Stefan: client portal, one-click confirm, draft tab, slot picker, A2UI renderer.

**TODO 2026-12-07 (Mara, Ionela, Vlad):** replace the PLACEHOLDER contract template `backend/app/templates/apartment_sale.docx` with the office's real one; keep its placeholder names (case field keys with `_` for `.`, plus `case_number`, `today`, `seller_married`, `buyer_married`, `mortgage`; sections with `{%p if ... %}` / `{%p endif %}`). Then run `uv run pytest tests/test_drafts.py`.

**Phase 3: stretch + polish, hours 16–21:** MCP server (Seceac) + MCP App in the chat (Stefan), capability page,
Romanian strings in, the late-document moment rehearsed.

**Phase 4: hours 21–24:** feature freeze, rehearsals on the demo laptop, backup video, README for judges.

## Proposed (ideas not yet agreed)
- The client's chat with their assistant: the backend relays the logged-in seller/buyer to agent 2 over A2A (token + their id, the same per-client context as the office's messages) and answers its `input_required` confirmation for `answer_request`; booking over A2A; answers from existing uploads without a confirmation (`answer_from_uploads`) (Vlad)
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
