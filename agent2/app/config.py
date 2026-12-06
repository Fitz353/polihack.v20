"""Agent 2 settings, read from environment variables and the repo-root .env (gitignored)."""

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# agent2/app/config.py -> the repo root, where .env lives. In Docker the file is absent and compose sets the env.
ROOT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    # Where agent 2 reaches the office agent (the backend) over A2A.
    backend_url: str = "http://localhost:8000"
    # The same database as the backend: agent 2 owns only its A2A task table and its ADK sessions.
    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/app"
    # Gemini key from Google AI Studio. Only a real agent run needs it; tests never do.
    google_api_key: SecretStr | None = None
    # Which Gemini model the assistant uses (GEMINI_MODEL), the same setting as the backend's.
    gemini_model: str = "gemini-3.5-flash-lite"
    # Shared with the backend (the same AGENT2_SERVICE_TOKEN): the backend sends it to call agent 2 (app/auth.py),
    # agent 2 sends it to call the backend's /api/assistant (app/tools.py). Unset: both directions refuse.
    agent2_service_token: SecretStr | None = None


settings = Settings()
