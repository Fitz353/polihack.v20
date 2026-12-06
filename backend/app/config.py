"""App settings, read from environment variables and the repo-root .env (gitignored).

Every variable is listed with a dummy value in .env.example. Ask before adding one: this is a shared file.
"""

import secrets
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> the repo root, where .env lives. In Docker the file is absent and compose sets the env.
ROOT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    # The local Docker database (compose.yaml); CI and Docker override it.
    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/app"
    # Where the office agent reaches agent 2, the client assistant.
    agent2_url: str = "http://localhost:8001"
    # The React build to serve from the backend (set in the Docker image). Unset in dev, where Vite serves it.
    frontend_dist: Path | None = None
    # Signs the login session cookie. Unset: a random key per process, so every restart (each `fastapi dev` reload
    # too) logs everyone out; main.py warns about it at startup.
    session_secret: str = Field(default_factory=lambda: secrets.token_urlsafe(32), min_length=32)
    # Gemini, for reading documents (GOOGLE_API_KEY). Unset: reading fails with a clear "no model key" error.
    google_api_key: SecretStr | None = None
    # Which Gemini model the office agent and the reader use (GEMINI_MODEL). Switch it when that one answers 503.
    gemini_model: str = "gemini-3.5-flash-lite"
    # Agent 2's service identity: it sends this as a bearer token, with the client it acts for in X-On-Behalf-Of
    # (app/api/deps.py); the backend sends it to agent 2 the same way. Unset: the assistant endpoints answer 401.
    agent2_service_token: SecretStr | None = None
    # Lets an outside MCP client (Claude Desktop, an inspector) call /api/mcp/ as the office's notary, with the MCP
    # agent's rights (app/mcp/server.py). Unset: only a logged-in user's own browser session gets in.
    mcp_token: SecretStr | None = None


settings = Settings()
