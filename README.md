# NOTARLY

AI agents prepare a Romanian notary's case files. Built at PoliHack (BMW TechWorks challenge: an agent-native web
application).

Before a notary can sign an apartment sale, the office collects 6-9 documents from the seller and the buyer, types
the data into the contract, compares the documents with each other and chases missing papers by phone. In NOTARLY
the agents do the collecting, reading, comparing and chasing. The notary confirms data, decides legal questions and
approves the draft. The AI never certifies anything.

## What the agents do

- **Office agent** (the notary's, in a chat beside every notary page): reads uploaded documents, runs the checks,
  finds conflicts between documents, asks clients for missing papers (each request waits for the notary's approval),
  shows the case form, the conflicts and the document comparison in the chat.
- **Paperclip** (one per seller/buyer, its own service): tells the client what is needed and why, shows upload cards
  and free appointment slots, books, and answers the office's requests after the client confirms.
- Every agent action is checked against one permission policy (`backend/app/policy.py`) and logged. An agent never
  has more rights than the user it acts for. The capability page (`/capabilities`) is generated from that policy.

## Protocols

| Protocol | Where |
| --- | --- |
| AG-UI | The notary's chat with the office agent: streaming, tool calls, approvals |
| A2UI | Agent-built UI in both chats: case form, conflicts side by side, pick a value, upload cards, slot picker |
| A2A | The office agent and Paperclip (separate service on :8001); the client's chat is relayed over A2A |
| MCP + MCP Apps | MCP server at `/api/mcp/` (`list_cases`, `run_checks`, `compare_documents`); the comparison is an MCP App, rendered sandboxed inside our chat, and usable from any MCP client |

## Stack

Python 3.14, FastAPI, Google ADK, Gemini, PostgreSQL 18, SQLAlchemy async, FastMCP; React 19, Vite, TypeScript,
Tailwind 4, shadcn/ui. Tests run the agents on a scripted fake model, never the real AI.

## Run it

Needs Docker, [uv](https://docs.astral.sh/uv/) and Node.

1. `cp .env.example .env` and set `GOOGLE_API_KEY` (Google AI Studio, a key with billing on: the free tier allows
   only 20 requests a day per model), `AGENT2_SERVICE_TOKEN` (any secret) and `SESSION_SECRET`.
   If a model answers 503 "overloaded", set `GEMINI_MODEL` to another one (e.g. `gemini-3.6-flash`).
2. `docker compose up -d db`
3. `cd backend && uv sync && uv run alembic upgrade head && uv run python -m app.seed --reset-demo && uv run fastapi run app/main.py`
4. `cd agent2 && uv sync && uv run fastapi run app/main.py --port 8001`
5. `cd frontend && npm ci && npm run dev`, open http://localhost:5173
6. Log in as `notary`, `seller` or `buyer` (demo logins, no password).

Optional: set `MCP_TOKEN` and connect any MCP client to `http://localhost:8000/api/mcp/` with
`Authorization: Bearer <token>`.

## Docs

`docs/product.md` (what we build), `docs/decisions.md` (why), `docs/roadmap.md` (status and proposed work),
`docs/demo-brief.md` (the demo).
