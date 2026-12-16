import os

import pytest

from app.settings import Settings


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the developer's own .env file and environment out of the tests."""
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name in os.environ:
        if name.startswith("JOBFINDER_") or name == "ANTHROPIC_API_KEY":
            monkeypatch.delenv(name)
