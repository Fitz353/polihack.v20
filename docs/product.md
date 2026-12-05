# NOTARLY: product spec

What we build. Agreed by the team on 2026-12-05. How we work (rules, stack, commands) is in `TEAM_PLAN.md`;
dated decisions are in `decisions.md`. Change this file in the same PR as the feature that changes it.

## 1. The idea

NOTARLY is a web app where AI agents prepare a notary's case files, so one notary can handle more cases.
The hackathon scope is one case type: **the sale of an apartment**.

- **Today:** the notary's office collects documents from the seller and the buyer, types their data into forms,
  compares documents by hand, chases missing or expired papers by phone, and types the contract in Word. When a
  document arrives late, much of that work is redone.
- **With NOTARLY:** the client books online with an assistant agent that tells them what to bring. The office agent
  reads every upload, checks the documents against each other, asks for what's missing and prepares the contract.
  The notary only confirms data, decides legal questions and approves the draft.
- **Pitch framing:** "one notary handles more cases with a better workflow". Never "replaces staff".
- **WOW moment:** after the draft exists, a new document arrives with a different value. Only the checks,
  confirmations and draft that depend on that document go out of date; everything else stays valid.

AI interprets and coordinates; code checks and enforces; the notary confirms and decides.

## 2. Who uses it

| Actor | Type | Works for | Does | Never does |
| --- | --- | --- | --- | --- |
| Notary | Human | The office | Accepts bookings, uploads office documents, confirms data, decides legal questions, approves the draft | — |
| Seller | Human | Self | Books, uploads documents, answers questions | Sees the buyer's documents or office data |
| Buyer | Human | Self | Same as the seller, with fewer documents | Sees the seller's documents or office data |
| Office agent (agent 1, `backend/`) | Agent | The notary | Builds the checklist, reads documents, runs checks, sends requests, prepares the draft | Confirms data, approves drafts, decides legal questions |
| Client assistant (agent 2, `agent2/`) | Agent | Its client | Books, explains what's needed and why, collects uploads, talks to the office agent over A2A | Sees office data or the other client's data |

- **One client assistant per client:** the seller's and the buyer's assistants are the same code with a different user.
- **Client assistant autonomy:** it may send documents its client already uploaded and answer factual questions from
  them. Anything new or personal (a statement, a consent, a decision) needs the client's OK.
- **No further agent splits.** Errors drop because code runs the checks and the notary confirms, not because there are
  more agents. We split agents only where a different party has different rights.
- **Working hours:** the notary has fixed hours (Mon–Fri 9–17, 1-hour slots). Agents work any time. Anything that
  needs the notary outside hours waits in the notary's inbox, marked "outside working hours", and the client
  assistant tells the client when the notary will see it.
- **Human office assistant: open.** Offices usually have staff, so we'll likely add an office-assistant role (the
  notary's rights minus approval). Keep permissions per role so this costs one role and one seeded user.

### Capability table (first version)

Generated from `backend/app/policy.py` (`POLICY`; served at `GET /api/capabilities`, every row tested in `backend/tests/test_policy.py`). The policy splits two rows: booking (`request_booking` / `accept_booking`) and answering (`answer_from_uploads` on its own, `answer_request` with the client's OK). Outside agents over MCP may read and run checks; their writes need approval.

| Capability | Notary | Seller / buyer | Office agent | Client assistant |
| --- | --- | --- | --- | --- |
| Book an appointment | Accepts | Requests | — | Requests for its client |
| Upload a document | Yes | Own case only | — | Forwards its client's uploads |
| Read documents, extract fields | Yes | Own documents | Yes | Own client's documents |
| Run checks | Yes | — | Yes | — |
| Request a document or clarification | Yes | — | Yes | — |
| Answer a request | — | Yes | — | Facts from existing uploads; new statements need the client's OK |
| Confirm extracted fields | **Notary only** | — | Denied | Denied |
| Decide a legal question | **Notary only** | — | Flags it | — |
| Generate the draft | Yes | — | Yes, only from confirmed data | — |
| Approve the draft | **Notary only** | — | Denied | Denied |

## 3. Workflow

1. **Booking (client assistant):** the client says what they need ("sell my apartment next week"). The assistant asks
   2–3 questions (apartment or house, married, mortgage), shows free slots (A2UI slot picker) and sends a booking
   request to the office agent over A2A. It invites the other party with a link.
2. **Accept (notary):** the notary accepts the request; the case is created.
3. **Documents (clients):** each client assistant shows its client's checklist (generated from the case data) and
   collects uploads. The notary uploads the office documents (land registry extract, fiscal certificate).
4. **Read and check (office agent):** every upload starts an agent run in the background. Gemini reads the document
   and returns fields with the page and quote they came from; code runs the checks. Each step is saved and streamed
   live to the notary's dashboard.
5. **Problems:**
    - Missing or unclear document → a request to the client's assistant (A2A) → the client uploads again → back to 4.
    - Legal question (spouse consent, mortgage) → the notary decides → back to 4.
6. **Confirm (notary):** clean fields (the same value in two documents, no conflict) in one click; flagged fields one
   by one.
7. **Draft (office agent):** fills the base contract template from confirmed data; optional sections switch on from
   case data (spouse consent, mortgage). A missing placeholder fails the generation; it is never guessed.
8. **Approve (notary):** approve, or send back with a comment. Approval locks that data. The notary downloads the
   Word file for final edits. We are not a Word editor; signing and authentication happen outside the app.
9. **Late document:** a new version of a document marks only the checks, confirmations and draft that depend on it
   as out of date. The notary re-confirms the affected fields and re-approves.

**Dependencies are a lookup, not a framework:** each check lists the document types it reads (area check → title +
land registry extract). A new document version marks those checks out of date, the confirmations of their fields,
and the current draft.

**Check results:** passed · missing · conflict · needs review · out of date. A pass only means our configured check
passed; it never certifies a document or the sale.

## 4. Documents and checks (apartment sale)

The checklist is **data, not code**: requirements per contract type and property type ("apartment → owners'
association certificate", "married seller → spouse consent"). A new case type adds rows, not code.

| Document | From whom | When needed | Validity | Phase |
| --- | --- | --- | --- | --- |
| ID card | Seller, buyer (and spouses) | Always | Until its expiry date | Must have |
| Property title (earlier sale contract, donation or inheritance certificate) | Seller | Always | — | Must have |
| Land registry extract for authentication | The notary requests and uploads it | Always | 10 working days | Must have |
| Fiscal certificate (no local tax debts) | The office requests it with the client's authorization; the notary uploads it | Always; a sale without it is void | — | Must have |
| Energy performance certificate | Seller | Always | 10 years | Must have |
| Marriage certificate, divorce certificate or marriage agreement | Seller, buyer | If married or divorced | — | Must have |
| Owners' association certificate + last utility bill paid | Seller | Apartments | 30 days; bill not older than 2 months | Later |
| Spouse's consent | The seller's spouse | Bought during the marriage, or the family home | — | Later |
| Bank consent | Seller | Mortgage on the land registry extract | — | Later |

Sources: [Fiscal Procedure Code art. 159](https://static.anaf.ro/static/10/Anaf/cod_procedura/Cod_Procedura_Fiscala_08022019.htm),
[Law 7/1996](https://mh.ancpi.ro/wp-content/uploads/2025/06/Lege-7-1996r3.pdf),
[Law 372/2005](https://legislatie.just.ro/Public/DetaliiDocument/66970),
[Law 196/2018](https://legislatie.just.ro/Public/DetaliiDocument/203233),
[UNNPR](https://www.uniuneanotarilor.ro/?p=4.1.2.1); spouse consent: Civil Code art. 322 and 346 (to verify).
A notary should confirm the list before real use.

Checks (code, not the model):

1. **Completeness:** every required document is uploaded.
2. **Owner match:** the seller's ID = the property title = the land registry extract.
3. **Area match:** title = land registry extract, same area type, compared in exact units. Demo conflict: 74.50 vs 68.20 m².
4. **Cadastral number match:** title = land registry extract.
5. **Expiry:** every document with a validity period is valid on the appointment date.
6. **Marriage:** married when buying → spouse consent needed. Flagged for the notary, never decided by the agent.
7. **Mortgage:** a mortgage on the land registry extract → bank consent needed. Sent to the notary.

**Demo case:** one apartment, one seller (married), one buyer, appointment tomorrow.

## 5. Screens

UI in English with a Romanian toggle (react-i18next: every UI string through `t()` from the first component).
Uploaded documents and the contract stay in Romanian.

1. **Notary dashboard,** top to bottom:
    - **Needs you:** only what waits on the notary, sorted by appointment: booking requests, fields to confirm,
      legal decisions, drafts to approve.
    - **Upcoming appointments:** status + one-line reason (Ready · Blocked: fiscal certificate missing · Waiting on
      seller, 3 days overdue · Draft ready).
    - **What the agents did:** e.g. "Overnight: 3 documents read, 1 conflict found, 2 requests sent".
    - **Office agent chat** on the side.
2. **Case workspace** (notary), tabs: Documents · Case form (fields with source and quote, confirm buttons) ·
   Findings · Requests · Draft.
3. **Client portal** (seller or buyer): the client assistant's chat, what's still needed, upload, messages.

The office agent's chat must do real work in the app, not just talk:

| Notary types | The agent |
| --- | --- |
| "What's blocking tomorrow's cases?" | Lists each case and its blocker |
| "Show me the area conflict in case 14" | Opens both documents side by side, values highlighted |
| "Ask the seller for a clearer ID photo" | Creates a request; the seller's assistant shows it |
| "Prepare the draft for case 12" | Checks everything is confirmed, then generates the Word file or says what's missing |

UI details are adjusted on the go as we build (references drive the design, TEAM_PLAN 7.3).

## 6. Protocols

At least 2 are required. AG-UI and A2UI are the must-haves; A2A and MCP Apps are planned and built to be cheap.

| Protocol | Its job in NOTARLY | Priority |
| --- | --- | --- |
| AG-UI | Live link between our screens and the agents: progress, tool calls, approvals | Must |
| A2UI | Screens the agent composes from our components: slot picker, case form, conflict comparison, upload request | Must |
| A2A | Client assistants ↔ office agent: booking requests, document requests, answers, uploads | Stretch |
| MCP + MCP Apps | The same tools over MCP; one MCP App (e.g. a document comparison) rendered **inside our app's agent chat** | Stretch |

What keeps the stretch protocols cheap: agent tools, REST, A2A and MCP all call the same service functions, which
enforce the permission policy (TEAM_PLAN 3.3).

**When the office agent runs:** on events (an upload, a confirmation, a message from a client assistant) and when
the notary asks in its chat. A morning check of tomorrow's cases is optional.

## 7. Demo simplifications

- **Login:** username only, seeded users (notary, seller, buyer). Identity still comes from that login, never from
  an agent.
- **Role switcher:** demo-only "View as: Notary / Seller / Buyer" in the top bar. It switches the logged-in user
  (real permissions), and all state lives in Postgres, so switching never resets anything. Hidden outside demo mode.
- **No real SMS or email.** Requests and messages appear in the app; never show "sent" for something not sent.
- **No city hall or ANCPI integration.** The notary uploads the fiscal certificate and the land registry extract.
- **Demo documents:** AI-generated fakes, invented names, no real CNP, a "SPECIMEN" watermark.
- **Overdue requests:** a due date per request; overdue ones show on the dashboard. No automatic reminders.
- **Contract template:** a public base template for an apartment sale, with placeholders we mark ourselves.
- **Rule:** if something won't appear in the demo, it goes on the later list (`roadmap.md`, Proposed).

## 8. Open

- Demo script, minute by minute (about 3 minutes): we build only what appears in it.
- Before/after number for the pitch (e.g. minutes to prepare a case by hand vs in the app).
- Owners per area (TEAM_PLAN section 2), then GitHub issues.
