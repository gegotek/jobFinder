from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JOBFINDER_", env_file=".env", extra="ignore")

    db_url: str = "sqlite:///./data/jobfinder.db"
    import_dir: str = "data/imports"
    sample_file: str = "data/sample_jobs.json"
    offer_ttl_days: int = 30
    allowed_hosts: Annotated[list[str], NoDecode] = ["localhost", "127.0.0.1"]
    llm_enabled: bool = False
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")

    @field_validator("allowed_hosts", mode="before")
    @classmethod
    def split_allowed_hosts(cls, value: object) -> list[str]:
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        if isinstance(value, list):
            return [str(part).strip() for part in value if str(part).strip()]
        raise TypeError("JOBFINDER_ALLOWED_HOSTS must be a comma-separated list")
