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


def test_sync_rejects_bad_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    imports = _point_at(tmp_path, monkeypatch)
    (imports / "jobs.json").write_text("{", encoding="utf-8")

    assert main(["sync", "--provider", "json", "--file", "jobs.json"]) == 1
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.splitlines()[1:] == ["error - -: import file is not valid JSON"]


def test_validate_reports_a_missing_file_by_the_name_the_user_gave(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _point_at(tmp_path, monkeypatch)

    assert main(["validate", "--file", "data/imports/jobs.json"]) == 1
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.splitlines() == [
        "valid=0 invalid=1 fetched=0 snapshot=false sources=",
        "error - -: import file not found in the import directory: data/imports/jobs.json",
    ]
    assert str(tmp_path) not in captured.out
    assert not (tmp_path / "jobs.db").exists()


def test_validate_rejects_bad_json_without_creating_a_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    imports = _point_at(tmp_path, monkeypatch)
    (imports / "jobs.json").write_text("{", encoding="utf-8")

    assert main(["validate", "--file", "jobs.json"]) == 1
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.splitlines() == [
        "valid=0 invalid=1 fetched=0 snapshot=false sources=",
        "error - -: import file is not valid JSON",
    ]
    assert not (tmp_path / "jobs.db").exists()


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

    assert main(["validate", "--file", "jobs.json"]) == 1
    checked = capsys.readouterr()
    assert checked.err == ""
    summary, error = checked.out.splitlines()
    assert summary == "valid=0 invalid=1 fetched=1 snapshot=false sources=sample"
    assert error == "error sample a: unknown currency CHF"
    assert not (tmp_path / "jobs.db").exists()

    assert main(["sync", "--provider", "json", "--file", "jobs.json"]) == 1
    assert capsys.readouterr().out.splitlines()[1:] == [error]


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


def test_reimporting_the_jjit_export_with_new_tracking_ids_leaves_every_offer_unchanged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    imports = _point_at(tmp_path, monkeypatch)
    path = imports / "jobs.json"
    document = json.loads(
        (Path(__file__).parent / "fixtures" / "jjit_mcp" / "export.json").read_text(
            encoding="utf-8"
        )
    )
    path.write_text(json.dumps(document), encoding="utf-8")

    sync = ["sync", "--provider", "json", "--file", "jobs.json"]
    assert main(sync) == 0
    assert capsys.readouterr().out == "created=6 updated=0 unchanged=0 deactivated=0 fetched=6\n"

    for index, offer in enumerate(document["offers"], start=1):
        url, separator, _ = offer["url"].partition("?utm_id=")
        assert separator
        offer["url"] = f"{url}?utm_id=reimport-{index}"
    path.write_text(json.dumps(document), encoding="utf-8")

    assert main(sync) == 0
    assert capsys.readouterr().out == "created=0 updated=0 unchanged=6 deactivated=0 fetched=6\n"


def test_validate_accepts_a_jjit_export_without_creating_a_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    imports = _point_at(tmp_path, monkeypatch)
    monkeypatch.setenv("JOBFINDER_RATES_TO_PLN", '{"CHF": "4.50"}')
    path = imports / "jobs.json"
    original = json.dumps(
        {
            "schema_version": "1",
            "source": "jjit_mcp",
            "offers": [
                {
                    "external_id": "a",
                    "title": "Dev",
                    "company": "Fictional Labs",
                    "salaries": [{"contract": "b2b", "currency": "CHF", "period": "month"}],
                }
            ],
        }
    )
    path.write_text(original, encoding="utf-8")

    assert main(["validate", "--file", "jobs.json"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "valid=1 invalid=0 fetched=1 snapshot=false sources=jjit_mcp\n"
    assert captured.err == ""
    assert not (tmp_path / "jobs.db").exists()
    assert path.read_text(encoding="utf-8") == original


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ([], "the following arguments are required: --file"),
        (["--file", "../x.json"], "../x.json"),
    ],
)
def test_validate_rejects_bad_arguments(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
    message: str,
) -> None:
    _point_at(tmp_path, monkeypatch)

    assert main(["validate", *args]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert message in captured.err
    assert not (tmp_path / "jobs.db").exists()


def _point_at(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    imports = tmp_path / "imports"
    imports.mkdir()
    monkeypatch.setenv("JOBFINDER_DB_URL", f"sqlite:///{tmp_path / 'jobs.db'}")
    monkeypatch.setenv("JOBFINDER_IMPORT_DIR", str(imports))
    monkeypatch.setenv("JOBFINDER_SAMPLE_FILE", str(ROOT_DIR / "data" / "sample_jobs.json"))
    return imports
