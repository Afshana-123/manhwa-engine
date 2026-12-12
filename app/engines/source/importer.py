import json
import logging
import shutil
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.runtime import Runtime
from app.database.models import Episode, Project
from app.engines.source.extract import archive_pages, directory_files, pdf_pages
from app.engines.source.images import inspect_image
from app.engines.source.options import ImportOptions
from app.engines.source.safety import ARCHIVES, IMAGES, Budget, ImportFailure, digest


def write_json(path: Path, value: dict | list) -> None:
    temporary = path.with_suffix(".tmp")
    with temporary.open("x", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False, indent=2)
    temporary.replace(path)


def prepare(
    runtime: Runtime, sources: list[Path], project_name: str = "Imported comic",
    episode_name: str = "Episode", output_dir: Path | None = None,
    options: ImportOptions | None = None,
) -> dict:
    options = options or runtime.settings.source
    if not sources:
        raise ImportFailure("At least one source is required")
    for source in sources:
        if source.is_symlink() or not source.exists():
            raise ImportFailure("Source is missing or is a symbolic link")
        if source.is_file() and source.suffix.lower() not in IMAGES | ARCHIVES | {".pdf"}:
            raise ImportFailure("Unsupported input format")
    parent = (output_dir or runtime.paths["projects"]).resolve()
    parent.mkdir(parents=True, exist_ok=True)
    workspace = parent / f"project_{uuid.uuid4().hex}"
    workspace.mkdir(exist_ok=False)
    for name in ("source", "extracted/pages", "metadata", "temporary", "logs"):
        (workspace / name).mkdir(parents=True)
    with Session(runtime.engine) as session:
        project = Project(name=project_name)
        session.add(project)
        session.flush()
        data = {
            "status": "queued", "episode_name": episode_name,
            "workspace": str(workspace), "sources": [str(p.resolve()) for p in sources],
            "options": options.model_dump(), "timestamp": datetime.now(UTC).isoformat(),
        }
        episode = Episode(project_id=project.id, source=sources[0].name, import_data=data)
        session.add(episode)
        session.commit()
        return {"project_id": project.id, "episode_id": episode.id, **data}


def _run_import(runtime: Runtime, episode_id: int) -> dict:
    with Session(runtime.engine) as session:
        session.execute(text("BEGIN IMMEDIATE"))
        episode = session.get(Episode, episode_id)
        if episode is None or not episode.import_data:
            raise ImportFailure("Import episode does not exist")
        data = dict(episode.import_data)
        if data["status"] != "queued":
            raise ImportFailure("Only queued imports may be executed")
        data["status"] = "running"
        episode.import_data = data
        session.commit()
        project_id = episode.project_id
    workspace = Path(data["workspace"])
    options = ImportOptions(**data["options"])
    budget = Budget(options)
    started = time.perf_counter()
    report = {
        "status": "running", "import_timestamp": data["timestamp"],
        "total_discovered": 0, "valid_pages": 0, "duplicates": 0, "invalid_files": 0,
        "unsupported_files": 0, "blank_pages": 0, "total_extracted_size": 0,
        "ordering_method": "provided sources, natural path order, PDF page order",
        "warnings": [], "failed_operations": [], "sources": [],
    }
    pages = []
    hashes = {}
    temporary = workspace / "temporary"
    try:
        candidates = []
        for source_index, raw in enumerate(data["sources"], 1):
            source = Path(raw)
            if source.is_dir():
                files = directory_files(source, options.recursive, workspace)
            else:
                files = [source]
            for file in files:
                budget.count()
                relative = str(file.relative_to(source)) if source.is_dir() else file.name
                suffix = file.suffix.lower()
                if suffix not in IMAGES | ARCHIVES | {".pdf"}:
                    report["total_discovered"] += 1
                    report["unsupported_files"] += 1
                    continue
                preserved = workspace / "source" / f"{source_index}_{budget.files}{suffix}"
                with file.open("rb") as stream:
                    budget.copy(stream, preserved)
                report["sources"].append({
                    "filename": file.name, "source_path": relative, "format": suffix[1:],
                    "size_bytes": preserved.stat().st_size, "sha256": digest(preserved),
                    "preserved_path": preserved.relative_to(workspace).as_posix(),
                })
                candidates.append((preserved, relative))

        def extracted():
            for preserved, relative in candidates:
                if preserved.suffix in ARCHIVES:
                    yield from archive_pages(preserved, temporary, budget, report)
                elif preserved.suffix == ".pdf":
                    yield from pdf_pages(preserved, temporary, budget, report)
                else:
                    report["total_discovered"] += 1
                    yield preserved, relative, {"method": "original_bytes"}

        for path, original, method in extracted():
            index = len(pages) + 1
            page = {
                "page_id": f"page_{index:06}", "page_index": index,
                "original_filename": Path(original).name, "source_path": original,
                "size_bytes": path.stat().st_size, "sha256": digest(path),
                **method,
            }
            try:
                page.update(inspect_image(path, options))
            except (
                OSError, ValueError, SyntaxError, UnidentifiedImageError,
                Image.DecompressionBombError, Image.DecompressionBombWarning,
            ) as error:
                page.update(validation_status="invalid", error=str(error), orientation="unknown")
                report["invalid_files"] += 1
                report["failed_operations"].append({"source": original, "error": str(error)})
                pages.append(page)
                continue
            duplicate = hashes.get(page["sha256"])
            page["is_duplicate"] = duplicate is not None
            if duplicate:
                report["duplicates"] += 1
                page["duplicate_of"] = duplicate["page_id"]
            if duplicate and options.duplicate_policy == "reference":
                page["extracted_path"] = duplicate["extracted_path"]
            else:
                target = workspace / "extracted/pages" / f"page_{index:06}{path.suffix}"
                with path.open("rb") as stream:
                    budget.copy(stream, target)
                page["extracted_path"] = target.relative_to(workspace).as_posix()
                report["total_extracted_size"] += target.stat().st_size
                hashes.setdefault(page["sha256"], page)
            page["filename"] = Path(page["extracted_path"]).name
            report["valid_pages"] += 1
            report["blank_pages"] += int(page["blank"])
            pages.append(page)
            logging.getLogger("manhwa").info("Imported page %s for episode %s", index, episode_id)
            if path.parent == temporary:
                path.unlink()
        if not report["valid_pages"]:
            raise ImportFailure("No valid image pages found")
        report["status"] = "completed_with_warnings" if report["invalid_files"] else "completed"
    except Exception as error:
        report["status"] = "failed"
        report["failed_operations"].append({"error": str(error), "type": type(error).__name__})
        logging.getLogger("manhwa").exception("Source import %s failed", episode_id)
    finally:
        # Only this freshly allocated workspace's temporary directory is removed.
        shutil.rmtree(temporary)
    report["duration_seconds"] = time.perf_counter() - started
    report["corrupt_images"] = report["invalid_files"]
    manifest = {
        "schema_version": "1.0", "project_id": project_id, "episode_id": episode_id,
        "source": report["sources"], "extraction": report, "pages": pages,
    }
    write_json(workspace / "metadata/manifest.json", manifest)
    write_json(workspace / "metadata/page_index.json", pages)
    write_json(workspace / "metadata/duplicates.json", [p for p in pages if p.get("is_duplicate")])
    write_json(workspace / "metadata/extraction_report.json", report)
    (workspace / "metadata/extraction_report.md").write_text(
        "# Extraction report\n\n" + "\n".join(
            f"- **{key.replace('_', ' ')}** — {value}" for key, value in report.items()
        ) + "\n", encoding="utf-8",
    )
    with Session(runtime.engine) as session:
        episode = session.get(Episode, episode_id)
        episode.import_data = {
            **data, "status": report["status"], "report": report,
            "manifest": "metadata/manifest.json", "extraction_directory": "extracted/pages",
        }
        session.commit()
    return {"project_id": project_id, "episode_id": episode_id, "output": str(workspace), **report}


def run_import(runtime: Runtime, episode_id: int) -> dict:
    """Persist an observable failure even if artifact finalization fails."""
    try:
        with runtime.import_slots:
            return _run_import(runtime, episode_id)
    except BaseException:
        logging.getLogger("manhwa").exception("Import finalization failed for %s", episode_id)
        with Session(runtime.engine) as session:
            episode = session.get(Episode, episode_id)
            if episode and episode.import_data and episode.import_data.get("status") == "running":
                episode.import_data = {
                    **episode.import_data, "status": "failed",
                    "report": {"status": "failed", "failed_operations": [
                        {"error": "Finalization failed; inspect application logs"}
                    ]},
                }
                session.commit()
        raise
