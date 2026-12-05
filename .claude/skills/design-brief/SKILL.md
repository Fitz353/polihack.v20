---
name: design-brief
description: The gate before any NOTARLY UI work. Use before building or restyling any page, screen, layout or component in frontend/ (dashboard, case workspace, client portal, A2UI component visuals, the capability page), and whenever someone asks to "make it look good". Collects design references first, then designs with the frontend-design skill and shadcn, and verifies in the browser.
---

# Design brief (NOTARLY frontend)

No UI code until step 1 is done. The design comes from the user's references; you build it.

## 1. Ask for references, then wait
Ask for these in one message, and wait for the answer:
- **References:** screenshots of apps or sites they like, a photo of a paper sketch, a Figma frame, a style or
  mood ("calm, dense, like a bank back-office"), colors, fonts, a component they saw somewhere. Paste or drag
  images into the chat, or give file paths.
- **For each reference:** what to take (layout, spacing, density, colors, type, motion) and what to ignore.
- **The screen:** who uses it (notary, seller, buyer), the one main action, the data it shows (from
  `contracts/openapi.json`), and the empty, loading and error states.
Only continue without references if the user says in words "theme only, no references"; note it in the PR.
Good sources to suggest: Mobbin, Dribbble, Land-book, mui.com screens, ui.shadcn.com blocks (TEAM_PLAN 7.3).

## 2. Theme first
Read `frontend/src/index.css`. If the theme is still the shadcn default, stop and ask the frontend lead
(Stefan) for the theme: primary + neutrals, font pair, radius, light/dark (tweakcn.com generates it). The theme
is a shared file: changing it needs a heads-up and a `docs/decisions.md` row.

## 3. Design spec in plan mode
Load the `frontend-design` skill. Write a short spec and get it approved before code:
- Layout and hierarchy, mapped to each reference ("density from ref 2, header from ref 1").
- shadcn/ui components to use (check with the shadcn MCP; add with `npx shadcn@latest add <name>`),
  lucide-react icons, where the agent's work appears in the screen (agent-native, not only a chat box).
- States: empty, loading, error (real errors, CLAUDE.md rule 6), a 501 from an endpoint not built yet.

## 4. Build
- Theme variables only, no raw hex; shadcn base components, no hand-made buttons or inputs.
- Every string through `t()`, in `src/locales/en.json` and `ro.json`.
- Data: the real endpoint, or a mock in `src/mocks/` marked `// MOCK: remove when <METHOD> /api/<path> exists`,
  shaped exactly like `contracts/openapi.json`.
- At most one "wow" effect per page (Magic UI / Aceternity / 21st.dev only where it fits the theme).

## 5. Check it yourself in the browser
Start the dev server, open the page in the browser pane, take screenshots at phone (375px) and laptop width,
compare with the references, fix, and show the user the screenshots. Ask what to change.

## 6. Anti-slop checklist (put it in the PR)
- [ ] Theme variables, no default shadcn colors or random hex
- [ ] lucide icons, no emoji icons
- [ ] Real NOTARLY copy, no lorem ipsum, no "Unlock the power of AI"
- [ ] At most one wow effect, no gradients everywhere
- [ ] Empty, loading and error states designed
- [ ] Checked at phone and laptop width
- [ ] The agent's work shows in the app's own screens, not only in a chat panel
