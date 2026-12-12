import platform
import shutil
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.config import Settings
from app.core.exceptions import ProviderUnavailable
from app.core.resources import resources
from app.providers.ollama import OllamaConnection


def system_info(directory: Path) -> dict:
    return {
        "os": platform.platform(),
        "python": platform.python_version(),
        "virtual_environment": sys.prefix != sys.base_prefix,
        **resources(directory),
    }


def probe_binary(name: str) -> dict:
    path = shutil.which(name)
    if path is None:
        return {"status": "missing"}
    try:
        result = subprocess.run(
            [path, "-version"], capture_output=True, text=True, errors="replace",
            timeout=5, check=True,
        )
        return {"status": "ok", "path": path, "version": result.stdout.splitlines()[0]}
    except (OSError, subprocess.SubprocessError, IndexError):
        return {"status": "unavailable", "path": path}


def database_revision(engine: Engine) -> str:
    with engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def diagnostics(settings: Settings, paths: dict[str, Path], engine: Engine) -> dict:
    ollama = {"status": "disabled", "required": False}
    if settings.llm.provider == "ollama":
        try:
            models = OllamaConnection(str(settings.llm.base_url)).models()
            ollama.update(status="ok", models=models)
        except ProviderUnavailable:
            ollama.update(status="unavailable")
    ollama["cli_detected"] = shutil.which("ollama") is not None
    return {
        "system": system_info(paths["cache"]),
        "configuration": "valid",
        "database": {"status": "ok", "revision": database_revision(engine)},
        "directories": {
            key: path.is_dir() for key, path in paths.items() if key != "database"
        },
        "ffmpeg": probe_binary("ffmpeg"),
        "ffprobe": probe_binary("ffprobe"),
        "ollama": ollama,
    }
