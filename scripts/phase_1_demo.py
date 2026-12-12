"""Generate synthetic pages and exercise the public CLI in a separate process."""
import io
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import psutil
from PIL import Image, ImageDraw
from sqlalchemy.orm import Session

from app.core.runtime import startup
from app.database.models import Episode
from app.engines.source.safety import digest


def generate(destination: Path) -> None:
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        first = None
        for number in range(1, 101):
            size = (640, 960) if number % 3 else (960, 640)
            image = Image.new("RGB", size, (240, 240, 230))
            drawing = ImageDraw.Draw(image)
            drawing.rectangle((30, 30, size[0] - 30, size[1] - 30), outline="black", width=5)
            drawing.text((60, 60), f"SYNTHETIC PAGE {number}", fill="black", font_size=32)
            drawing.rectangle((80, 160, 400, 450), fill=(number * 2 % 256, 80, 150))
            format, extension = [("PNG", "png"), ("JPEG", "jpg"), ("WEBP", "webp")][number % 3]
            stream = io.BytesIO()
            image.save(stream, format=format)
            payload = stream.getvalue()
            if number == 1:
                first = (payload, extension)
            archive.writestr(f"chapter{(number - 1) // 25 + 1}/page{number}.{extension}", payload)
        archive.writestr(f"duplicates/page101.{first[1]}", first[0])
        archive.writestr("invalid/page102.jpg", b"intentionally corrupt synthetic image")


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    destination = root / "reports/phase_1_demo"
    destination.mkdir(exist_ok=True)
    archive = destination / "synthetic_comic.zip"
    if not archive.exists():
        generate(archive)
    before = digest(archive)
    command = [
        sys.executable, "main.py", "import", "--source", str(archive),
        "--project-name", "Phase 1 synthetic demonstration",
    ]
    started = time.perf_counter()
    with (destination / "cli_output.json").open("w") as output, (
        destination / "cli_stderr.log"
    ).open("w") as errors:
        process = subprocess.Popen(command, cwd=root, stdout=output, stderr=errors)
        observed = psutil.Process(process.pid)
        peak = 0
        while process.poll() is None:
            try:
                resident = 0
                for worker in [observed, *observed.children(recursive=True)]:
                    memory = worker.memory_info()
                    resident += max(memory.rss, getattr(memory, "peak_wset", 0))
                peak = max(peak, resident)
            except psutil.NoSuchProcess:
                break
            time.sleep(0.02)
        if process.wait() != 0:
            raise RuntimeError("CLI import failed; inspect cli_stderr.log")
    result = json.loads((destination / "cli_output.json").read_text())
    workspace = Path(result["output"])
    manifest = json.loads((workspace / "metadata/manifest.json").read_text())
    extracted = list((workspace / "extracted/pages").iterdir())
    assert len(extracted) == 100
    assert result["valid_pages"] == 101
    assert result["duplicates"] == 1
    assert result["invalid_files"] == 1
    assert digest(archive) == before
    for page in extracted:
        with Image.open(page) as image:
            image.load()
    with startup() as runtime, Session(runtime.engine) as session:
        episode = session.get(Episode, result["episode_id"])
        assert episode.import_data["status"] == "completed_with_warnings"
    metrics = {
        "duration_seconds_including_cli_startup": time.perf_counter() - started,
        "extraction_seconds": result["duration_seconds"],
        "peak_process_working_set_bytes": peak,
        "workspace_bytes": sum(p.stat().st_size for p in workspace.rglob("*") if p.is_file()),
        "extracted_files": len(extracted), "valid_pages": result["valid_pages"],
        "duplicates": result["duplicates"], "invalid_files": result["invalid_files"],
        "source_sha256_unchanged": before, "episode_id": result["episode_id"],
        "project_id": result["project_id"], "workspace": str(workspace),
    }
    for name, content in [
        ("metrics.json", metrics), ("manifest.json", manifest),
        ("extraction_report.json", result),
    ]:
        (destination / name).write_text(json.dumps(content, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
