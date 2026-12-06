# Next: A2UI in the office chat + capability page (then the A2A client chat, MCP, wrap-up)

Handoff plan, written 2026-12-06 by Stefan's session after PRs #36–#41. Part 1 (A2UI + capability page) is built on
branch `feature/a2ui-chat`; "After this PR" item 1 is next. The next session reads
`docs/roadmap.md` "Where we are" first, then this file, then runs `start-task` and plan mode as usual.
Owner: Stefan (frontend) with the small backend parts in `office_agent.py` / `a2ui.py` / `fields.py`.

## Context
The office agent chat works (#41): a panel docked beside every notary page, AG-UI over `@ag-ui/client`, the
agent's tool calls with their outcome, and an approval card before a request reaches a client. The next must-have
protocol is **A2UI**: the agent composes screens from our own components (product.md 6; demo step 9, the WOW: the
area conflict side by side, the notary picks the right value). The pieces exist but nothing uses them yet:
- the catalog `frontend/src/a2ui/catalog.tsx` (Stack, SlotPicker, CaseField, ConfirmCleanFields,
  ConflictComparison, UploadRequest, ApprovalCard; working stubs, contract test `catalog.test.tsx`, contract
  `contracts/a2ui-catalog.json` via `npm run contracts`);
- the backend builders `backend/app/a2ui.py` (tested in `tests/test_a2ui.py` against the contract).
Missing: agent tools that send A2UI, the renderer in the chat, the actions back, and one backend capability (pick a
value in a conflict). Also the **capability page** (`GET /api/capabilities`) and a **list cases** tool so "What's
blocking tomorrow's cases?" works (today the agent only has per-case tools; the suggestion was removed in #41).

Branch: `feature/a2ui-chat` from `main` (after #36–#41 are merged).

## The transport rule (one rule for every tool)
A tool that shows something returns `{"summary": "<short text for the model>", "a2ui": [<A2UI 1.0 messages>]}`.
The model reads the summary; the chat renders `a2ui` from the tool's TOOL_CALL_RESULT, so it is in the thread
history and survives a refresh. Surface id = the tool call id. Messages are built only with `app/a2ui.py`
(`create_surface`, `update_components` with a `root`, `update_data_model`), which is contract-tested.
User actions on a surface that are the notary's own decisions (policy USER_ONLY: confirm fields, decide) never go
through the model: the chat calls the same REST endpoint as the logged-in notary, then marks the surface done with
the real result or the real error (CLAUDE.md rule 6). Log this rule in docs/decisions.md.

## Backend
Tools in `backend/app/agent/office_agent.py`, each through `_call` (policy, case scoping, one agent_action row):
- `show_case_form(case_id)`: a Stack with ConfirmCleanFields (count of clean, unconfirmed fields) and a CaseField
  for each flagged or out-of-date field (sources: document, page, quote). From `services/fields.list_fields`.
- `show_conflicts(case_id)`: one ConflictComparison per CONFLICT check result that compares a field (area, names):
  left/right = the two documents' values with page and quote (`services/checks.list_checks` details
  `{field, values: {"seller.property_title": "68.20", ...}}` + `document_fields` for page/quote). Pick left/right →
  `pick_value` (field_id, value); "Ask for the document again" → `request_document`.
- `list_upcoming_cases()`: the notary's cases by appointment with the one-line reason (`services/cases.list_cases`
  or `dashboard`). Text result, no A2UI. Put "What's blocking tomorrow's cases?" back in the chat suggestions
  (`chat.suggestions` in en/ro.json, `SUGGESTIONS` in `OfficeChatPanel.tsx`).
- INSTRUCTION: use the show_* tools to show things instead of describing them.
- Fake model (`app/agent/fake_model.py` `OfficeFakeModel.routes`): add keywords for the new tools so tests can call
  them.

**API change (shared shape: get the team's OK in the PR):** `POST /api/fields/{id}/confirm` takes an optional body
`{"value": "..."}`: the notary confirms the field with one of the values its sources read (any other value → 400).
`services/fields.confirm_field(..., value=None)`, still notary only (USER_ONLY). Regenerate the contract:
`UPDATE_CONTRACTS=1 uv run pytest tests/test_api_contract.py`. Frontend `confirmField(fieldId, value?)` in
`src/lib/api.ts`.

Tests (fake model only): each tool returns A2UI with the case's real data; another notary's case → error; pick value
with a source's value, with a foreign value (400), and an agent refused.

## Frontend
- `src/a2ui/useSurfaces.ts`: one `MessageProcessor([notarlyCatalog], onAction)` (from `@a2ui/web_core`, as in
  `catalog.test.tsx`) per conversation; feed each tool result's `a2ui` once, keyed by tool call id; render with
  `<A2uiSurface surface={...}>` from `@a2ui/react`.
- `src/components/chat/ChatThread.tsx`: a tool line whose result (a `role: 'tool'` message, JSON content) has `a2ui`
  renders the surface under it, with a small "A2UI" label (the demo names protocols on screen).
- Actions (`src/a2ui/actions.ts`): `confirm_field` → `confirmField`; `confirm_clean_fields` → `confirmCleanFields`;
  `pick_value` → `confirmField(id, value)`; `request_document` → send the agent a message ("Ask for the <document>
  again…"), so it proposes a request and the approval card appears. Show the result or the error on the surface;
  disable its buttons after success. `approve`/`reject` stay on the existing React approval card
  (`components/chat/ApprovalCard.tsx`), which comes from `GET /api/agent/approvals`.
- Catalog visuals: restyle the 7 stubs on the theme (white cards inside the navy panel; outline buttons need
  `outlineOnCard` from `lib/pill.ts`; source line with page, quote and an Open link to the document). Props must not
  change: the contract snapshot test must stay green.
- **Capability page** `/capabilities` (notary tab, also linked from the chat header): a table from
  `GET /api/capabilities` (`[{capability, rules: {actor: rule}}]`): capabilities × actors (notary, seller, buyer,
  office agent, client assistant, MCP agent), each rule a badge (allowed / needs approval / user only / not allowed).
  EN/RO labels. Loading, empty and error states.
- EN/RO strings for everything (`a2ui.*` exists; add what's missing).

## Tests
Frontend: a tool result with `a2ui` renders its surface in the chat; Confirm / pick value / confirm all call the
right endpoint with the right ids and show the result or the real error; request_document sends the agent message;
the capability table renders the policy and its error state. Pattern for the chat: the real `HttpAgent` against a
mocked `fetch` returning SSE (`components/chat/OfficeChatPanel.test.tsx`).

## Verification
All checks (`npm run lint && npm test && npm run build`; backend ruff, pyright, pytest). Browser as notary with the
real key: "Show me the conflicts in case 2" (needs two documents that disagree on the area: upload the late title,
68.20 vs the extract) → comparison side by side with quotes → pick → field confirmed (Case form tab shows it);
"Show the case form for case 2" → confirm all clean; "What's blocking tomorrow's cases?" → the list. Capability page
in EN and RO. Review agent, docs (decisions: the transport rule and pick value), PR.

## After this PR (explore and plan each briefly at its start; same quality bar)
1. **The client's chat with their assistant (A2A)**: a backend relay for the logged-in seller/buyer to agent 2
   (service token `AGENT2_SERVICE_TOKEN` + `X-On-Behalf-Of`, the same per-client A2A context the office uses,
   `app/agent/assistant_link.py`); the client's confirmation for `answer_request` (agent 2's `input_required`); a chat
   panel in the portal reusing `components/chat/*`; A2UI from agent 2: SlotPicker for booking (demo step 1),
   UploadRequest for a request. Roadmap Proposed has the relay notes (Vlad).
2. **MCP server + MCP App** (stretch): FastMCP (already in `backend/pyproject.toml`) exposing read + checks tools over
   the same services, with the MCP agent's rules from `policy.py` (reads allowed, writes need approval); one MCP App
   (document comparison) rendered inside our chat.
3. **Wrap-up**: README for judges, the demo reset (`uv run python -m app.seed --reset-demo`), rehearsal, backup video.

## Facts from the #41 session (so the next one doesn't rediscover them)
- AG-UI from `ag_ui_adk` (with `emit_interrupt_outcome`): a paused tool emits TOOL_CALL_START/ARGS/END for the tool,
  then the same for `adk_request_confirmation` (args `{originalFunctionCall: {id, args, name}}`), a TOOL_CALL_RESULT
  for the tool with `{"error": "This tool call requires confirmation, please approve or reject."}`, and RUN_FINISHED
  with `outcome: {type: "interrupt", interrupts: [{id, reason: "confirmation"}]}`. The answer is a new run with
  `resume: [{interruptId, status: "resolved", payload: {confirmed}}]`, and it must answer every open interrupt (the
  client throws otherwise). After a refresh the client must be told the open ones (`setOpenInterrupts` in
  `lib/officeAgent.ts`). History: `POST /api/agents/state {threadId}`.
- A rejected confirmation never runs the tool; ADK calls a callable `require_confirmation` again on resume, which is
  where `ask_the_notary` logs the rejected row (`office_agent.py`).
- Gemini answers 503 "high demand" in bursts; the chat shows it, and retrying works.
- The A2A notify needs agent 2 running on :8001; without it the request is still created and the agent says the
  assistant wasn't notified (honest, by design).
