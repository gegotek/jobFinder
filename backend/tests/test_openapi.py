import json
from pathlib import Path

from app.main import create_app

OPENAPI_PATH = Path(__file__).resolve().parents[1] / "openapi.json"


def test_openapi_matches_committed_schema() -> None:
    generated = create_app().openapi()
    committed = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))

    assert generated == committed
