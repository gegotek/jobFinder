import argparse
import sys

from app.application.check_import import ImportCheck
from app.application.ports import ImportFileError, ImportPathError, RecordFailure, SyncRun
from app.composition import run_rekey, run_rescore, run_sync, run_validate
from app.settings import Settings


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as stopped:
        return int(stopped.code or 0)
    if args.command == "sync" and args.provider == "json" and not args.file:
        print("json provider requires --file", file=sys.stderr)
        return 2
    if args.command == "sync" and args.provider == "mock" and args.file:
        print("mock provider does not take --file", file=sys.stderr)
        return 2
    try:
        settings = Settings()
        if args.command == "sync":
            run = run_sync(settings, args.provider, args.file)
        elif args.command == "validate":
            result = run_validate(settings, args.file)
            _print_check(result)
            return 1 if result.errors else 0
        elif args.command == "rescore":
            print(f"rescored={run_rescore(settings)}")
            return 0
        elif args.command == "rekey":
            print(f"rekeyed={run_rekey(settings)}")
            return 0
        else:
            parser.print_help()
            return 2
    except ImportPathError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (ImportFileError, OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    _print_run(run)
    return 0 if run.status == "succeeded" else 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jobfinder")
    commands = parser.add_subparsers(dest="command", required=True)
    sync = commands.add_parser("sync")
    sync.add_argument("--provider", required=True, choices=("mock", "json"))
    sync.add_argument("--file")
    validate = commands.add_parser("validate", help="check an import file without writing")
    validate.add_argument("--file", required=True)
    commands.add_parser("rescore")
    commands.add_parser("rekey")
    return parser


def _print_run(run: SyncRun) -> None:
    print(
        " ".join(
            (
                f"created={run.created}",
                f"updated={run.updated}",
                f"unchanged={run.unchanged}",
                f"deactivated={run.deactivated}",
                f"fetched={run.fetched}",
            )
        )
    )
    _print_errors(run.errors)


def _print_check(check: ImportCheck) -> None:
    print(
        f"valid={check.valid} invalid={len(check.errors)} fetched={check.fetched} "
        f"snapshot={str(check.snapshot).lower()} sources={','.join(check.sources)}"
    )
    _print_errors(check.errors)


def _print_errors(errors: tuple[RecordFailure, ...]) -> None:
    for error in errors:
        print(f"error {error.source or '-'} {error.external_id or '-'}: {error.error}")


if __name__ == "__main__":
    sys.exit(main())
