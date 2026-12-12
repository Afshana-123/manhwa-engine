from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import BoundedSemaphore

from sqlalchemy.engine import Engine

from app.core.config import ROOT, Settings, load_settings
from app.core.logging import configure_logging
from app.core.paths import resolve_paths
from app.database.database import initialize, open_database


@dataclass(frozen=True)
class Runtime:
    settings: Settings
    paths: dict[str, Path]
    engine: Engine
    import_slots: BoundedSemaphore


@contextmanager
def startup(root: Path = ROOT, project_config: Path | None = None) -> Iterator[Runtime]:
    settings = load_settings(project_config, root=root)
    paths = resolve_paths(settings, root)
    logger = configure_logging(paths["logs"], settings.logging)
    engine = open_database(paths["database"])
    try:
        initialize(engine)
        logger.info("Foundation initialized")
        yield Runtime(settings, paths, engine, BoundedSemaphore(settings.resources.workers))
    except Exception:
        logger.error("Foundation operation failed")
        raise
    finally:
        engine.dispose()
