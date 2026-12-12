import io
import os
import stat
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pymupdf
from PIL import Image

from app.engines.source.safety import (
    ARCHIVES,
    IGNORED,
    IMAGES,
    Budget,
    ImportFailure,
    archive_name,
    check_space,
    natural_key,
)


def directory_files(directory: Path, recursive: bool, excluded: Path) -> Iterator[Path]:
    for root, directories, files in os.walk(directory, followlinks=False):
        directories[:] = sorted(
            (name for name in directories if name not in IGNORED
             and not (Path(root) / name).is_symlink()
             and not (Path(root) / name).resolve().is_relative_to(excluded)
             and not (Path(root) / name / "metadata/manifest.json").exists()),
            key=natural_key,
        ) if recursive else []
        for name in sorted(files, key=natural_key):
            path = Path(root) / name
            if name not in IGNORED and not path.is_symlink():
                yield path


def archive_pages(
    path: Path, temporary: Path, budget: Budget, report: dict, prefix: str = "",
    depth: int = 0,
) -> Iterator[tuple[Path, str, dict]]:
    if depth > budget.options.max_archive_depth:
        raise ImportFailure("Nested archive depth limit exceeded")
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > budget.options.max_files - budget.files:
            raise ImportFailure("Archive entry count limit exceeded")
        seen = set()
        for index, entry in enumerate(sorted(entries, key=lambda e: natural_key(e.filename))):
            name = archive_name(entry.filename)
            mode = entry.external_attr >> 16
            if stat.S_ISLNK(mode) or (stat.S_IFMT(mode) not in {0, stat.S_IFREG, stat.S_IFDIR}):
                raise ImportFailure("Special archive entries are forbidden")
            if entry.flag_bits & 1:
                raise ImportFailure("Encrypted archive entry")
            if entry.is_dir():
                continue
            budget.count()
            report["total_discovered"] += 1
            if name in seen:
                report["warnings"].append(f"Repeated archive filename: {prefix}{name}")
            seen.add(name)
            if any(part in IGNORED for part in Path(name).parts):
                report["unsupported_files"] += 1
                continue
            suffix = Path(name).suffix.lower()
            if suffix not in IMAGES | ARCHIVES:
                report["unsupported_files"] += 1
                continue
            if entry.file_size > budget.options.max_file_size_mb * 1024**2:
                raise ImportFailure("Archive member size limit exceeded")
            if entry.file_size / max(entry.compress_size, 1) > budget.options.max_compression_ratio:
                raise ImportFailure("Suspicious archive compression ratio")
            target = temporary / f"member_{depth}_{budget.files}_{index}{suffix}"
            with archive.open(entry) as source:
                budget.copy(source, target)
            if suffix in ARCHIVES:
                yield from archive_pages(
                    target, temporary, budget, report, f"{prefix}{name}!/", depth + 1
                )
                target.unlink()
            else:
                yield target, f"{prefix}{name}", {"method": "original_bytes"}


def pdf_pages(
    path: Path, temporary: Path, budget: Budget, report: dict,
) -> Iterator[tuple[Path, str, dict]]:
    with pymupdf.open(path) as document:
        if document.needs_pass:
            raise ImportFailure("Encrypted PDF requires a password")
        if document.page_count > budget.options.max_files - budget.files:
            raise ImportFailure("PDF page count limit exceeded")
        for number, page in enumerate(document, 1):
            budget.count()
            report["total_discovered"] += 1
            width = round(page.rect.width * budget.options.pdf_dpi / 72)
            height = round(page.rect.height * budget.options.pdf_dpi / 72)
            if width * height > budget.options.max_pixels or min(width, height) < 1:
                raise ImportFailure("PDF rendered dimensions exceed configured limits")
            check_space(temporary, width * height * 4, budget.options)
            images = page.get_images(full=True)
            if len(images) == 1 and images[0][1] == 0 and images[0][2] * images[0][3] <= budget.options.max_pixels:
                embedded = document.extract_image(images[0][0])
                if embedded and embedded["ext"] in {"png", "jpeg", "jpg"}:
                    with Image.open(io.BytesIO(embedded["image"])) as candidate:
                        if candidate.width * candidate.height <= budget.options.max_pixels:
                            matrix = pymupdf.Matrix(
                                candidate.width / page.rect.width,
                                candidate.height / page.rect.height,
                            )
                            rendered = page.get_pixmap(matrix=matrix, alpha=False)
                            original = candidate.convert("RGB")
                            if rendered.width == original.width and rendered.height == original.height and rendered.samples == original.tobytes():
                                target = temporary / f"pdf_{number:06}.{embedded['ext']}"
                                budget.copy(io.BytesIO(embedded["image"]), target)
                                yield target, f"{path.name}#page={number}", {
                                    "method": "pdf_embedded", "pdf_page": number,
                                    "pdf_width_points": page.rect.width,
                                    "pdf_height_points": page.rect.height,
                                }
                                continue
            # Rendering preserves clipping, masks, transforms, text and overlays.
            target = temporary / f"pdf_{number:06}.png"
            page.get_pixmap(dpi=budget.options.pdf_dpi, alpha=False).save(target)
            size = target.stat().st_size
            budget.bytes += size
            if size > budget.options.max_file_size_mb * 1024**2:
                raise ImportFailure("PDF page file size limit exceeded")
            if budget.bytes > budget.options.max_total_mb * 1024**2:
                raise ImportFailure("Total expanded size limit exceeded")
            yield target, f"{path.name}#page={number}", {
                "method": "pdf_render", "pdf_page": number,
                "pdf_width_points": page.rect.width, "pdf_height_points": page.rect.height,
                "dpi": budget.options.pdf_dpi,
            }
