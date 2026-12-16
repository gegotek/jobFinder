import ast
import sys
from pathlib import Path

import pytest

DOMAIN = Path(__file__).resolve().parents[1] / "app" / "domain"


def foreign_imports(source: str) -> set[str]:
    """Modules that domain code may not import: anything but the standard library and app.domain."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                modules.add("relative import")
            elif node.module == "app":
                modules.update(f"app.{alias.name}" for alias in node.names)
            elif node.module:
                modules.add(node.module)
    return {
        module
        for module in modules
        if module.split(".")[0] not in sys.stdlib_module_names
        and module != "app.domain"
        and not module.startswith("app.domain.")
    }


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("import re\nfrom datetime import datetime", set()),
        ("from app.domain.offer import JobOffer", set()),
        ("from app import domain", set()),
        ("import fastapi", {"fastapi"}),
        ("from pydantic import BaseModel", {"pydantic"}),
        ("from app.settings import Settings", {"app.settings"}),
        ("from app import settings", {"app.settings"}),
        ("from ..application import ports", {"relative import"}),
    ],
)
def test_foreign_imports_are_detected(source: str, expected: set[str]) -> None:
    assert foreign_imports(source) == expected


def test_domain_imports_only_the_standard_library() -> None:
    files = sorted(DOMAIN.rglob("*.py"))
    assert files

    found = {str(path): foreign_imports(path.read_text(encoding="utf-8")) for path in files}

    assert {path: modules for path, modules in found.items() if modules} == {}
