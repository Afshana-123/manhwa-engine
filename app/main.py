from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import ROOT
from app.core.diagnostics import diagnostics, system_info
from app.core.runtime import startup
from app.database.models import Project
from app.engines.source.api import router


def create_app(root: Path = ROOT, project_config: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        with startup(root, project_config) as runtime:
            app.state.runtime = runtime
            yield

    app = FastAPI(title="Manhwa Video Production Engine", version="0.1.0", lifespan=lifespan)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/system/info")
    def info(request: Request) -> dict:
        return system_info(request.app.state.runtime.paths["cache"])

    @app.get("/system/diagnostics")
    def doctor(request: Request) -> dict:
        runtime = request.app.state.runtime
        return diagnostics(runtime.settings, runtime.paths, runtime.engine)

    @app.get("/projects")
    def projects(request: Request) -> list[dict]:
        with Session(request.app.state.runtime.engine) as session:
            rows = session.scalars(select(Project).order_by(Project.id))
            return [{"id": row.id, "name": row.name} for row in rows]

    app.include_router(router)
    try:
        from app.orchestrator.api import router as production_router
    except ModuleNotFoundError as error:
        if error.name not in {"filelock", "soundfile", "numpy", "cv2"}:
            raise
    else:
        app.include_router(production_router)
    return app


app = create_app()
