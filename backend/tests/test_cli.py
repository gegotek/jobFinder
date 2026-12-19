import json
import subprocess
import sys
from pathlib import Path

import pytest

from app.cli import main
from app.settings import ROOT_DIR

REPO_ROOT = Path(__file__).resolve().parents[2]
JOBFINDER = Path(sys.executable).parent / "jobfinder"


def test_jobfinder_help_runs_and_paths_stay_at_the_repo_root() -> None:
    assert ROOT_DIR == REPO_ROOT

    completed = subprocess.run(
        [str(JOBFINDER), "--help"],
        cwd=REPO_ROOT / "backend",
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0
    assert "jobfinder" in completed.stdout


def test_mock_sync_then_rescore_and_rekey(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _point_at(tmp_path, monkeypatch)

    assert main(["sync", "--provider", "mock"]) == 0
    assert "created=15" in capsys.readouterr().out

    assert main(["sync", "--provider", "mock"]) == 0
    second = capsys.readouterr().out
    assert "created=0" in second
    assert "unchanged=15" in second

    assert main(["rescore"]) == 0
    assert capsys.readouterr().out.strip() == "rescored=15"
    assert main(["rekey"]) == 0
    assert capsys.readouterr().out.strip() == "rekeyed=15"


def test_file_option_is_required_for_json_and_rejected_for_mock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _point_at(tmp_path, monkeypatch)

    assert main(["sync", "--provider", "json"]) == 2
    assert main(["sync", "--provider", "mock", "--file", "jobs.json"]) == 2
    assert main(["sync", "--provider", "json", "--file", "../secret.json"]) == 2


def test_bad_json_file_exits_with_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    imports = _point_at(tmp_path, monkeypatch)
    (imports / "jobs.json").write_text("{", encoding="utf-8")

    assert main(["sync", "--provider", "json", "--file", "jobs.json"]) == 1


def test_a_record_error_is_printed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    imports = _point_at(tmp_path, monkeypatch)
    (imports / "jobs.json").write_text(
        json.dumps(
            {
                "schema_version": "1",
                "source": "sample",
                "offers": [
                    {
                        "external_id": "a",
                        "title": "Dev",
                        "company": "Acme",
                        "salaries": [{"contract": "b2b", "currency": "CHF", "period": "month"}],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    assert main(["sync", "--provider", "json", "--file", "jobs.json"]) == 1
    printed = capsys.readouterr().out
    assert "error sample a:" in printed
    assert "unknown currency CHF" in printed


@pytest.mark.parametrize("rate", ["abc", "NaN"])
def test_a_bad_rate_exits_without_a_traceback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    rate: str,
) -> None:
    _point_at(tmp_path, monkeypatch)
    monkeypatch.setenv("JOBFINDER_RATES_TO_PLN", json.dumps({"EUR": rate}))

    assert main(["sync", "--provider", "mock"]) == 1
    captured = capsys.readouterr()
    assert "JOBFINDER_RATES_TO_PLN" in captured.err
    assert "Traceback" not in captured.err
    assert "Traceback" not in captured.out


def test_json_file_imports_its_offers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    imports = _point_at(tmp_path, monkeypatch)
    (imports / "jobs.json").write_text(
        json.dumps(
            {
                "schema_version": "1",
                "source": "jjit_mcp",
                "offers": [{"external_id": "a", "title": "Dev", "company": "Acme"}],
            }
        ),
        encoding="utf-8",
    )

    assert main(["sync", "--provider", "json", "--file", "jobs.json"]) == 0
    assert "created=1" in capsys.readouterr().out


def _point_at(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    imports = tmp_path / "imports"
    imports.mkdir()
    monkeypatch.setenv("JOBFINDER_DB_URL", f"sqlite:///{tmp_path / 'jobs.db'}")
    monkeypatch.setenv("JOBFINDER_IMPORT_DIR", str(imports))
    monkeypatch.setenv("JOBFINDER_SAMPLE_FILE", str(ROOT_DIR / "data" / "sample_jobs.json"))
    return imports
