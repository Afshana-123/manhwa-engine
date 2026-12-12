import argparse
from pathlib import Path

from app.engines.source.importer import prepare, run_import
from app.engines.source.options import ImportOptions
from app.engines.source.safety import ImportFailure


def add_import_command(commands: argparse._SubParsersAction) -> None:
    parser = commands.add_parser("import", help="Import original comic sources")
    parser.add_argument("--source", type=Path, nargs="+", required=True)
    parser.add_argument("--project-name", default="Imported comic")
    parser.add_argument("--episode-name", default="Episode")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--duplicate-policy", choices=("reference", "keep"))
    parser.add_argument("--recursive", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--dry-run", action="store_true")
    for name in ("max-archive-depth", "max-files", "max-file-size-mb", "pdf-dpi"):
        parser.add_argument(f"--{name}", type=int)


def execute_import(runtime, args) -> dict:
    overrides = {
        name: getattr(args, name) for name in (
            "duplicate_policy", "recursive", "max_archive_depth",
            "max_files", "max_file_size_mb", "pdf_dpi",
        ) if getattr(args, name) is not None
    }
    options = ImportOptions(**{**runtime.settings.source.model_dump(), **overrides})
    if args.dry_run:
        for path in args.source:
            if not path.exists():
                raise ImportFailure("Source does not exist")
        return {
            "status": "dry_run", "sources": [str(p) for p in args.source],
            "options": options.model_dump(),
            "note": "Paths checked. Extraction and image validation have not run.",
        }
    result = prepare(
        runtime, args.source, args.project_name, args.episode_name, args.output_dir, options
    )
    return run_import(runtime, result["episode_id"])
