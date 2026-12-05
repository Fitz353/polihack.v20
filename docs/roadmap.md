# Roadmap

Big picture only. Day-to-day tasks live in GitHub Issues, so PRs don't conflict on this file.
Anyone updates it in their PR: add proposals, tick milestones, add finished features to Done.
Edit only your own lines, so PRs don't conflict.

## Milestones
- [ ] M0 Setup: repo, rulesets, scaffold, CI green on an empty app, everyone runs it locally (TBD date)
- [ ] M1 Spike: the checks in TEAM_PLAN 3.5 pass; stack locked (or switched to LangGraph)
- [ ] M2 MVP: the NOTARLY flow end to end on the demo laptop (docs/product.md 3): booking → uploads → the office agent reads and checks → requests → the notary confirms → draft → approval, over AG-UI + A2UI
- [ ] M3 Interop: the client assistant running as its own service and talking to the office agent over A2A; the MCP App rendering inside our agent chat
- [ ] M4 Polish + demo: the late-document moment, Romanian toggle, capability table page, README for judges, backup video, feature freeze
- [ ] M5 Pitch: slides, script, before/after number, submission (TBD)

## Proposed (ideas not yet agreed)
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
