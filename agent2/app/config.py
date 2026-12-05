"""Agent 2 settings, read from environment variables and the repo-root .env (gitignored)."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# agent2/app/config.py -> the repo root, where .env lives. In Docker the file is absent and compose sets the env.
ROOT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    # Where agent 2 reaches the office agent (the backend) over A2A.
    backend_url: str = "http://localhost:8000"


settings = Settings()
