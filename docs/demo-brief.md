# NOTARLY: demo brief (for the pitch and demo team)

Everything needed to build the pitch, the demo script and the demo materials. The source of truth is
`product.md` (section 0 is the one-page version); this file turns it into what we show and say. If this file and
the app disagree, the app as built wins: check with Vlad before the rehearsal.

## 1. What the judges score (TEAM_PLAN 1)

The challenge: an **agent-native** web app (agents are the architecture, not a chatbot added on top) that
replaces a workflow that costs users time, money or effort. Four mandatory requirements, and what proves each:

| Requirement | What we show | Where in the demo |
| --- | --- | --- |
| Purpose | Before/after with a number: minutes per case by hand vs in NOTARLY | Opening slide, closing slide |
| Capability mapping | The capability page: who may do what (notary, seller, buyer, office agent, client assistant), generated from the code | One slide + 5 seconds on the page |
| Agent execution | Agents doing real work: reading documents, running checks, creating requests, preparing the draft; the notary approves | Most of the live demo |
| Interoperability | AG-UI, A2UI, A2A, MCP Apps, each with its role | Named on screen as it happens + one slide |

## 2. The problem (Purpose)

Before a notary can sign an apartment sale, the office collects 6-9 documents from the seller and the buyer,
types the data into the contract, compares the documents with each other (owner, area, cadastral number,
validity), chases missing papers by phone, and redoes work when a document arrives late. That is hours of office
work per case, before the 30-minute appointment.

With NOTARLY the agents do the collecting, reading, comparing and chasing. The notary only confirms data, decides
legal questions and approves the draft. Line: **one notary handles more cases with a better workflow.**
Never "replaces staff", never "the AI certifies" anything.

To do: measure the number. Time one demo case done by hand (read, type, compare) vs in the app.

## 3. The cast

| Who | What they do | What they never do |
| --- | --- | --- |
| Notary | Accepts bookings, confirms data, decides legal questions, approves the draft | |
| Seller, buyer | Book, answer questions, upload documents | See the other party's private data |
| Office agent (works for the notary) | Reads documents, runs checks, sends requests, prepares the draft | Confirms data, decides legal questions, approves |
| Client assistant (one per client) | Books the appointment, explains what to bring and why, collects uploads | Acts beyond its client's rights |

The two kinds of agent are separate services talking over A2A.

## 4. The demo story (about 3 minutes)

Demo case: one apartment, a married seller, one buyer, appointment tomorrow. One laptop, the role switcher in the
top bar ("View as: Notary / Seller / Buyer") changes the logged-in user; nothing resets when switching.

| # | Who's on screen | What happens | Protocol to name |
| --- | --- | --- | --- |
| 1 | Seller | "I want to sell my apartment." The client assistant asks 2-3 questions (married? mortgage?) and shows a slot picker | A2UI (the slot picker is composed by the agent) |
| 2 | Notary | The booking appears under "Needs you"; the notary accepts. The case exists | A2A (assistant → office agent) |
| 3 | Seller | A personal checklist (married → marriage certificate); uploads ID, title, energy certificate | |
| 4 | Notary | Dashboard updates live: "reading title... 3 fields extracted... checks run". Uploads the land registry extract | AG-UI (live progress) |
| 5 | Notary | Findings: ID photo unreadable → the agent asks for approval to request a new one; notary approves | AG-UI approval card |
| 6 | Seller | The request shows in the assistant's chat; re-uploads the ID | A2A (request travels to the client side) |
| 7 | Notary | Case form: every field with its source page and quote. Confirm clean fields in one click, the flagged one by hand. Spouse consent question goes to the notary, not decided by the agent | |
| 8 | Notary | "Prepare the draft for this case" in the chat → Word contract from confirmed data only; approve | |
| 9 | **WOW** | A late document arrives: area **68.20 m²** vs **74.50 m²** on the title. Only the area check, its confirmation and the draft go out of date; everything else stays green. Conflict comparison side by side, notary picks the right value, re-approves | A2UI (conflict comparison), optionally MCP App |
| 10 | Notary | Capability page (5 s), then closing slide with the number | |

Rehearse step 9 the most: it is the moment that shows why agents + code checks beat a chatbot.

Backup plan: a recorded video of the full run. If a live step fails, say what happened and switch to the video;
never fake a result.

## 5. The protocols, one line each (for a slide)

- **AG-UI:** the live link between our screens and the agents: progress, tool calls, approvals.
- **A2UI:** the agent composes screens from our own components (slot picker, conflict comparison, approval card).
- **A2A:** the client assistants and the office agent are separate agents that talk to each other.
- **MCP Apps:** our tools exposed over MCP, with a small app (document comparison) inside our chat (stretch: only
  claim it if it works on the demo laptop).

## 6. Materials to prepare (Mara, Ionela)

| Item | Detail | Status |
| --- | --- | --- |
| Fake documents | ID cards (seller, seller's spouse, buyer), property title (74.50 m²), land registry extract, fiscal certificate, energy certificate, marriage certificate, **the late document with 68.20 m²**, one blurry ID photo. Invented names, no real CNP, "SPECIMEN" watermark, Romanian text | |
| Contract template | Public apartment-sale template, Word, placeholders marked (`{{seller_name}}` etc.); agree the names with Seceac | |
| Screen references | Screenshots of apps you like for the dashboard, case workspace, client portal; what to take from each (the `design-brief` skill asks for them) | |
| Romanian UI wording | Review `frontend/src/locales/ro.json` as screens land | |
| Demo script | Spoken text for each row of section 4, timed to 3 minutes | |
| Slides | Problem + number, cast, capability table, protocols, closing | |
| Before/after number | See section 2 | |
| Testing | Run each merged feature as notary, seller and buyer; report bugs in the team chat | |

## 7. What not to say or show

- No Word editor, no signing, no authentication of the deed in the app: the notary edits the final file in Word.
- No real SMS or email: requests appear in the app. Never say "we texted the client".
- No city hall or land registry integration: the notary uploads those papers.
- A green check never certifies a document or the sale.
- Don't demo anything not merged and rehearsed on the demo laptop.

Old specs (`NOTARLY_AI_SPECIFICATII.md` and earlier notes) are superseded by `product.md` and this brief.
