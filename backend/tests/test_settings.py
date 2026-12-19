from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]
# Read at import time, before the isolation fixture replaces it.
CONFIGURED_ENV_FILE = Settings.model_config["env_file"]


def test_env_file_is_the_one_in_the_repo_root() -> None:
    assert CONFIGURED_ENV_FILE == REPO_ROOT / ".env"


def test_environment_variable_wins_over_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("JOBFINDER_OFFER_TTL_DAYS=7\nJOBFINDER_LLM_ENABLED=true\n")
    monkeypatch.setitem(Settings.model_config, "env_file", env_file)
    monkeypatch.setenv("JOBFINDER_OFFER_TTL_DAYS", "9")

    settings = Settings()

    assert settings.offer_ttl_days == 9
    assert settings.llm_enabled is True


def test_default_paths_do_not_depend_on_the_working_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)

    settings = Settings()

    assert settings.sample_file == REPO_ROOT / "data/sample_jobs.json"
    assert settings.sample_file.is_file()
    assert settings.import_dir == REPO_ROOT / "data/imports"
    assert settings.db_url == f"sqlite:///{REPO_ROOT}/data/jobfinder.db"


def test_relative_paths_from_the_environment_start_at_the_repo_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JOBFINDER_IMPORT_DIR", "other/imports")
    monkeypatch.setenv("JOBFINDER_DB_URL", "sqlite:///other/jobs.db")

    settings = Settings()

    assert settings.import_dir == REPO_ROOT / "other/imports"
    assert settings.db_url == f"sqlite:///{REPO_ROOT}/other/jobs.db"


@pytest.mark.parametrize(
    "url", ["sqlite:////data/jobfinder.db", "sqlite:///:memory:", "sqlite://", "postgresql://db/x"]
)
def test_other_database_urls_are_kept(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    monkeypatch.setenv("JOBFINDER_DB_URL", url)

    assert Settings().db_url == url


def test_absolute_import_dir_is_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBFINDER_IMPORT_DIR", "/srv/imports")

    assert Settings().import_dir == Path("/srv/imports")


def test_rates_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBFINDER_RATES_TO_PLN", '{"CHF": "4.50"}')

    assert Settings().rates_to_pln == {"CHF": Decimal("4.50")}


def test_a_rate_must_be_positive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBFINDER_RATES_TO_PLN", '{"EUR": "0"}')

    with pytest.raises(ValidationError):
        Settings()
