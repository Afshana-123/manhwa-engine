import json
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Episode, Project
from app.engines.source.importer import prepare, run_import
from app.engines.source.safety import ImportFailure

router = APIRouter()


class ImportRequest(BaseModel):
    sources: list[str] = Field(min_length=1, max_length=100)
    project_name: str = Field(default="Imported comic", min_length=1, max_length=255)
    episode_name: str = Field(default="Episode", min_length=1, max_length=255)


class AcceptedImport(BaseModel):
    project_id: int
    episode_id: int
    status: str


class EpisodeResponse(BaseModel):
    id: int
    project_id: int
    source: str
    status: str
    report: dict | None = None


class ProjectResponse(BaseModel):
    id: int
    name: str


def episode_data(request: Request, episode_id: int) -> tuple[dict, EpisodeResponse]:
    with Session(request.app.state.runtime.engine) as session:
        episode = session.get(Episode, episode_id)
        if episode is None:
            raise HTTPException(404, "Episode not found")
        data = episode.import_data or {}
        response = EpisodeResponse(
            id=episode.id, project_id=episode.project_id, source=episode.source,
            status=data.get("status", "legacy"), report=data.get("report"),
        )
        return data, response


@router.post("/projects/import", status_code=202, response_model=AcceptedImport)
def import_project(body: ImportRequest, request: Request, tasks: BackgroundTasks):
    runtime = request.app.state.runtime
    inbox = runtime.paths["projects"] / "inbox"
    inbox.mkdir(exist_ok=True)
    sources = []
    for raw in body.sources:
        path = (inbox / raw).resolve()
        if Path(raw).is_absolute() or not path.is_relative_to(inbox.resolve()):
            raise HTTPException(422, "Source must be relative to the managed inbox")
        if any(parent.is_symlink() for parent in [inbox / raw, *(inbox / raw).parents]):
            raise HTTPException(422, "Symbolic links are forbidden")
        sources.append(path)
    try:
        result = prepare(runtime, sources, body.project_name, body.episode_name)
    except (ImportFailure, OSError) as error:
        raise HTTPException(422, str(error)) from error
    tasks.add_task(run_import, runtime, result["episode_id"])
    return result


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project(project_id: int, request: Request):
    with Session(request.app.state.runtime.engine) as session:
        project = session.get(Project, project_id)
        if project is None:
            raise HTTPException(404, "Project not found")
        return ProjectResponse(id=project.id, name=project.name)


@router.get("/projects/{project_id}/episodes", response_model=list[EpisodeResponse])
def project_episodes(project_id: int, request: Request):
    get_project(project_id, request)
    with Session(request.app.state.runtime.engine) as session:
        ids = session.scalars(select(Episode.id).where(Episode.project_id == project_id)).all()
    return [episode_data(request, identifier)[1] for identifier in ids]


@router.get("/episodes/{episode_id}", response_model=EpisodeResponse)
def get_episode(episode_id: int, request: Request):
    return episode_data(request, episode_id)[1]


def artifact(request: Request, episode_id: int, name: str) -> dict:
    data, _ = episode_data(request, episode_id)
    if data.get("status") in {None, "queued", "running"}:
        raise HTTPException(409, "Import artifacts are not ready")
    path = Path(data["workspace"]) / "metadata" / name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise HTTPException(409, "Import artifact is unavailable") from error


@router.get("/episodes/{episode_id}/manifest", response_model=dict)
def get_manifest(episode_id: int, request: Request):
    return artifact(request, episode_id, "manifest.json")


@router.get("/episodes/{episode_id}/report", response_model=dict)
def get_report(episode_id: int, request: Request):
    data, _ = episode_data(request, episode_id)
    if data.get("report"):
        return data["report"]
    return artifact(request, episode_id, "extraction_report.json")


@router.post("/episodes/{episode_id}/reprocess", status_code=202, response_model=AcceptedImport)
def reprocess(episode_id: int, request: Request, tasks: BackgroundTasks):
    data, episode = episode_data(request, episode_id)
    if data.get("status") in {None, "queued", "running"}:
        raise HTTPException(409, "Episode is not ready for reprocessing")
    manifest = artifact(request, episode_id, "manifest.json")
    sources = [Path(data["workspace"]) / item["preserved_path"] for item in manifest["source"]]
    if not sources:
        raise HTTPException(409, "No preserved sources are available")
    result = prepare(
        request.app.state.runtime, sources,
        project_name=f"Reprocess of project {episode.project_id}",
        episode_name=data["episode_name"],
    )
    tasks.add_task(run_import, request.app.state.runtime, result["episode_id"])
    return result
