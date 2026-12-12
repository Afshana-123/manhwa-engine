import hashlib
import re
import shutil
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from app.engines.source.options import ImportOptions

IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
ARCHIVES = {".zip", ".cbz"}
IGNORED = {"__MACOSX", ".DS_Store", ".git", ".venv312", "extracted", "metadata", "exports", "cache", "logs"}


class ImportFailure(ValueError):
    """An input or resource constraint prevents safe extraction."""


def natural_key(value: str) -> tuple:
    parts = tuple((1, int(p)) if p.isdecimal() else (0, p.casefold())
                  for p in re.split(r"(\d+)", value))
    return parts, value


def archive_name(name: str) -> str:
    normalized = name.replace("\\", "/")
    path = PurePosixPath(normalized)
    if (
        not normalized or path.is_absolute() or ".." in path.parts
        or any(":" in part or "\x00" in part for part in path.parts)
    ):
        raise ImportFailure("Unsafe archive member path")
    return normalized


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def check_space(directory: Path, amount: int, options: ImportOptions) -> None:
    if shutil.disk_usage(directory).free < amount + options.min_free_mb * 1024**2:
        raise ImportFailure("Insufficient free disk space")


class Budget:
    def __init__(self, options: ImportOptions):
        self.options = options
        self.files = 0
        self.bytes = 0

    def count(self) -> None:
        self.files += 1
        if self.files > self.options.max_files:
            raise ImportFailure("File count limit exceeded")

    def copy(self, source: BinaryIO, destination: Path) -> None:
        size = 0
        with destination.open("xb") as target:
            while chunk := source.read(1024 * 1024):
                size += len(chunk)
                self.bytes += len(chunk)
                if size > self.options.max_file_size_mb * 1024**2:
                    raise ImportFailure("File size limit exceeded")
                if self.bytes > self.options.max_total_mb * 1024**2:
                    raise ImportFailure("Total expanded size limit exceeded")
                check_space(destination.parent, len(chunk), self.options)
                target.write(chunk)
