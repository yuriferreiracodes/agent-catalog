"""App settings, read from environment variables (and `.env` for local runs).

Secrets are never given defaults and never logged.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/src/agentcatalog/settings.py -> repo root is 3 levels above this package
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db: str = "agentcatalog"
    catalog_dir: Path = REPO_ROOT / "catalog"
    evidence_dir: Path = REPO_ROOT / "evidence"  # redacted captures, written by `agentcatalog export`
    cors_origins: list[str] = ["http://localhost:5173"]
    # first start with an empty database: load the committed catalogs and evidence (on in docker-compose.yml)
    seed_catalog: bool = False

    # used from the agent PR onwards
    llm_provider: str = "openai"
    llm_model: str = ""  # the chat agent (and the batch replay); empty = gpt-5.4-nano
    # private discovery: naming web app calls, noise, `same_as` links, AI exploration; empty = gpt-5.4.
    # A small model is fine for the chat but drops most private actions here (evidence/brevo/model-check/).
    llm_discovery_model: str = ""
    # chat agent only: none | low | medium | high | xhigh; empty = do not send it (models without reasoning)
    llm_reasoning_effort: str = "medium"
    openai_api_key: SecretStr | None = None

    # Connected accounts: secrets are stored encrypted in DATA_DIR (git-ignored).
    # SECRET_KEY is a Fernet key; without it a local key file is created in DATA_DIR.
    # A product's API key can also come from <PRODUCT>_API_KEY (e.g. BREVO_API_KEY).
    data_dir: Path = REPO_ROOT / ".data"
    secret_key: SecretStr | None = None
    # where the browser shows the sign-in window (noVNC); Docker Compose maps it to the host
    browser_viewer_url: str = "http://localhost:6080"


@lru_cache
def get_settings() -> Settings:
    return Settings()
