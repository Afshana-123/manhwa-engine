"""Managed production jobs and read-only generated artifacts."""
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.models import Job
from app.orchestrator.production import (
    DatabaseCheckpoints,
    create_production,
    run_production,
    state,
)

router = APIRouter()


class ProductionRequest(BaseModel):
    source: str
    project_name: str = Field(default="Production", max_length=255)
    narrator_voice: str = "bm_fable"


def known_job(request: Request, job_id: int) -> dict:
    runtime = request.app.state.runtime
    with Session(runtime.engine) as session:
        job = session.get(Job, job_id)
        if job is None:
            raise HTTPException(404, "Production job not found")
        return {"job_id": job.id, "episode_id": job.episode_id, "status": job.status}


@router.post("/production/jobs", status_code=202)
def create_job(body: ProductionRequest, request: Request, tasks: BackgroundTasks) -> dict:
    runtime = request.app.state.runtime
    inbox = runtime.paths["projects"] / "inbox"
    source = (inbox / body.source).resolve()
    if Path(body.source).is_absolute() or not source.is_relative_to(inbox.resolve()):
        raise HTTPException(422, "Production sources must be within the managed inbox")
    if not source.is_file():
        raise HTTPException(422, "Source file is unavailable")
    result = create_production(runtime, source, body.model_dump())
    tasks.add_task(run_production, runtime, result["job_id"])
    return result


@router.get("/production/jobs/{job_id}")
def get_job(job_id: int, request: Request) -> dict:
    result = known_job(request, job_id)
    checkpoints = DatabaseCheckpoints(request.app.state.runtime.engine)
    result["failure"] = checkpoints.load(job_id, "failure")
    result["stages"] = {
        name: checkpoints.load(job_id, name) for name in (
            "PROCESSING", "ANALYZING", "SCRIPTING", "GENERATING_VOICES",
            "COMPOSING_SLIDESHOW", "MIXING_AUDIO", "RENDERING",
        )
    }
    return result


@router.post("/production/jobs/{job_id}/pause")
def pause(job_id: int, request: Request) -> dict:
    known_job(request, job_id)
    state(request.app.state.runtime, job_id, "PAUSED")
    return {"job_id": job_id, "status": "PAUSED", "boundary": "next_stage"}


@router.post("/production/jobs/{job_id}/resume", status_code=202)
def resume(job_id: int, request: Request, tasks: BackgroundTasks) -> dict:
    known_job(request, job_id)
    tasks.add_task(run_production, request.app.state.runtime, job_id)
    return {"job_id": job_id, "status": "scheduled"}


@router.get("/production/jobs/{job_id}/artifacts/{kind}")
def artifact(job_id: int, kind: str, request: Request):
    known_job(request, job_id)
    names = {"script": "SCRIPTING", "voice": "GENERATING_VOICES", "render": "RENDERING"}
    if kind not in {*names, "video"}:
        raise HTTPException(404, "Unknown artifact kind")
    store = DatabaseCheckpoints(request.app.state.runtime.engine)
    checkpoint = store.load(job_id, names.get(kind, "RENDERING"))
    if checkpoint is None:
        raise HTTPException(409, "Artifact has not been generated")
    if kind != "video":
        return checkpoint["result"]
    configuration = store.load(job_id, "configuration")
    workspace = Path(configuration["workspace"]).resolve()
    path = Path(checkpoint["result"]["video"]).resolve()
    if not path.is_relative_to(workspace) or not path.is_file():
        raise HTTPException(404, "Managed output is unavailable")
    return FileResponse(path, media_type="video/mp4", filename="final_video.mp4")
