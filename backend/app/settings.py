from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# The repository root, or "/" in the container, where the app lives in /app/app.
# Relative paths start here, so the working directory does not matter.
ROOT_DIR = Path(__file__).resolve().parents[2]
SQLITE_FILE_PREFIX = "sqlite:///"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="JOBFINDER_",
        env_file=ROOT_DIR / ".env",
        extra="ignore",
        validate_default=True,
    )

    db_url: str = "sqlite:///./data/jobfinder.db"
    import_dir: Path = Path("data/imports")
    sample_file: Path = Path("data/sample_jobs.json")
    offer_ttl_days: int = 30
    allowed_hosts: Annotated[list[str], NoDecode] = ["localhost", "127.0.0.1"]
    llm_enabled: bool = False
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")

    @field_validator("import_dir", "sample_file")
    @classmethod
    def resolve_path(cls, value: Path) -> Path:
        return ROOT_DIR / value

    @field_validator("db_url")
    @classmethod
    def resolve_sqlite_path(cls, value: str) -> str:
        path = value.removeprefix(SQLITE_FILE_PREFIX)
        if path == value or path in ("", ":memory:"):
            return value
        return f"{SQLITE_FILE_PREFIX}{ROOT_DIR / path}"

    @field_validator("allowed_hosts", mode="before")
    @classmethod
    def split_allowed_hosts(cls, value: object) -> list[str]:
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        if isinstance(value, list):
            return [str(part).strip() for part in value if str(part).strip()]
        raise TypeError("JOBFINDER_ALLOWED_HOSTS must be a comma-separated list")
