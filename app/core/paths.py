from pathlib import Path

from app.core.config import ROOT, Settings


def resolve_paths(settings: Settings, root: Path = ROOT) -> dict[str, Path]:
    paths = {key: (root / value).resolve() for key, value in settings.paths}
    for key, path in paths.items():
        directory = path.parent if key == "database" else path
        directory.mkdir(parents=True, exist_ok=True)
    return paths
