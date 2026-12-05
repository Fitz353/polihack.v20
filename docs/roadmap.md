# Roadmap

Big picture only. Day-to-day tasks live in GitHub Issues, so PRs don't conflict on this file.
Anyone updates it in their PR: add proposals, tick milestones, add finished features to Done.
Edit only your own lines, so PRs don't conflict.

## Milestones
- [ ] M0 Setup: repo, rulesets, scaffold, CI green on an empty app, everyone runs it locally (TBD date)
- [x] M1 Spike: the checks in TEAM_PLAN 3.5 pass; stack locked (ADK), 2026-12-05
- [ ] M2 MVP: the NOTARLY flow end to end on the demo laptop (docs/product.md 3): booking → uploads → the office agent reads and checks → requests → the notary confirms → draft → approval, over AG-UI + A2UI
- [ ] M3 Interop: the client assistant running as its own service and talking to the office agent over A2A; the MCP App rendering inside our agent chat
- [ ] M4 Polish + demo: the late-document moment, Romanian toggle, capability table page, README for judges, backup video, feature freeze
- [ ] M5 Pitch: slides, script, before/after number, submission (TBD)

## Build phases
Owners in TEAM_PLAN section 2. Each coder works on their own branch with their own Claude session; PRs stay under
about 400 lines. Tasks are GitHub Issues.

**Phase 0: Vlad alone, so the others can work in parallel**
1. Scaffold (TEAM_PLAN 5.2) in two PRs: backend + agent2 skeleton + compose + CI, then frontend.
2. Spike on a throwaway branch (TEAM_PLAN 3.5, 90 min); results in `decisions.md`; stack locked or LangGraph.
3. Contracts as code: first DB models + migration, API schemas and endpoint list, A2A message types, A2UI component
   catalog. Seceac and Stefan review this PR.
4. Done when everyone has pulled `main` and runs the app locally (M0 + M1).

Meanwhile no code from the others: Seceac reads `product.md` and drafts what the data layer needs; Stefan collects
references with Mara and Ionela and sketches the three screens; Mara and Ionela make the fake documents and the
contract template, then draft the demo script.

**Phase 1: first vertical slice, until about hour 8** (upload → the agent reads → checks → the dashboard shows it live)
- Vlad: office agent tools (extract fields with Gemini, checks as pure functions with tests, create request); an
  agent run on each upload; AG-UI stream; fake-model tests.
- Seceac: models + migrations + seed; upload endpoint + file storage; username login + role switcher; case and
  findings endpoints.
- Stefan: app shell + role switcher + i18n; dashboard + case workspace (documents, case form, findings), mocks
  first, then the real endpoints.

**Phase 2: the rest of the MVP, hours 8–16**
- Vlad: confirmations + late-document invalidation; notary chat commands; A2UI payloads; client assistant in
  `agent2/` + A2A (booking, requests).
- Seceac: requests, booking + slots endpoints; Word generation (new dependency docxtpl) + approve endpoint.
- Stefan: client portal, one-click confirm, draft tab, slot picker, A2UI renderer.

**Phase 3: stretch + polish, hours 16–21:** MCP server (Seceac) + MCP App in the chat (Stefan), capability page,
Romanian strings in, the late-document moment rehearsed.

**Phase 4: hours 21–24:** feature freeze, rehearsals on the demo laptop, backup video, README for judges.

## Proposed (ideas not yet agreed)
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
