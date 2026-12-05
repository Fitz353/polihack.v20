"""App settings, read from environment variables and the repo-root .env (gitignored).

Every variable is listed with a dummy value in .env.example. Ask before adding one: this is a shared file.
"""

from pathlib import Path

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


settings = Settings()
