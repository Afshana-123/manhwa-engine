import argparse
import json
import sys
from pathlib import Path

import yaml
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import load_settings
from app.core.diagnostics import database_revision, diagnostics, system_info
from app.core.runtime import startup
from app.engines.source.cli import add_import_command, execute_import
from app.orchestrator.cli import add_production_commands, execute_production


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manhwa video production foundation")
    parser.add_argument("--project-config", type=Path, help="Optional project YAML overlay")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("doctor", "info", "config-check", "db-check"):
        commands.add_parser(name)
    add_import_command(commands)
    add_production_commands(commands)
    args = parser.parse_args(argv)
    try:
        if args.command == "config-check":
            load_settings(args.project_config)
            result = {"configuration": "valid"}
        elif args.command == "info":
            result = system_info(Path.cwd())
        else:
            with startup(project_config=args.project_config) as runtime:
                if args.command in {"produce", "status", "resume", "report"}:
                    result = execute_production(runtime, args)
                elif args.command == "import":
                    result = execute_import(runtime, args)
                elif args.command == "doctor":
                    result = diagnostics(runtime.settings, runtime.paths, runtime.engine)
                else:
                    result = {"database": "ok", "revision": database_revision(runtime.engine)}
    except (ValidationError, ValueError, TypeError, OSError, yaml.YAMLError, SQLAlchemyError) as exc:
        detail = f" ({exc.error_count()} validation errors)" if isinstance(
            exc, ValidationError
        ) else ""
        print(f"{args.command} failed: {type(exc).__name__}{detail}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 1 if result.get("status") == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
