"""Bounded scene rendering, speech mixing and final stream verification."""
import json
import shutil
import subprocess
from pathlib import Path

from app.engines.source.importer import write_json


def execute(arguments: list[str], timeout: int = 1800, cwd: Path | None = None) -> None:
    result = subprocess.run(arguments, capture_output=True, text=True, timeout=timeout, check=False, cwd=cwd)
    if result.returncode:
        raise RuntimeError(result.stderr[-5000:])


def probe(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, check=True, timeout=30,
    )
    return json.loads(result.stdout)


def render(timeline: list[dict], directory: Path, music: Path | None = None) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    final = directory / "final_video.mp4"
    if final.exists():
        raise FileExistsError("Successful video already exists")
    if not timeline:
        raise ValueError("Cannot render an empty timeline")
    if shutil.disk_usage(directory).free < 1024**3:
        raise OSError("At least 1 GiB free disk is required")
    scenes = []
    for index, scene in enumerate(timeline):
        target = directory / f"scene_{index:05}.mp4"
        if target.exists():
            existing = probe(target)
            if abs(float(existing["format"]["duration"]) - scene["duration"]) > 0.1:
                raise ValueError("Cached scene duration mismatch")
        else:
            temporary = directory / f"scene_{index:05}.partial.mp4"
            for attempt in range(3):
                try:
                    execute([
                        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                        "-loop", "1", "-framerate", "30", "-i", scene["image"],
                        "-i", scene["path"], "-t", str(scene["duration"]),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-threads", "2", "-pix_fmt", "yuv420p", "-r", "30",
                        "-c:a", "aac", "-ar", "48000", "-ac", "2", str(temporary),
                    ])
                    probe(temporary)
                    temporary.replace(target)
                    break
                except (RuntimeError, subprocess.SubprocessError):
                    if attempt == 2:
                        raise
        scenes.append(target)
    listing = directory / "concat.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in scenes), encoding="utf-8")
    combined = directory / "combined.mp4"
    execute(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat",
             "-safe", "1", "-i", listing.name, "-c", "copy", combined.name], cwd=directory)
    temporary = directory / "final_video.partial.mp4"
    if music:
        execute([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(combined),
            "-stream_loop", "-1", "-i", str(music),
            "-filter_complex",
            ("[0:a]asplit=2[voice][control];[1:a]volume=0.12[music];"
            "[music][control]sidechaincompress=threshold=0.02:ratio=8[ducked];"
            "[voice][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89[mix]"),
            "-map", "0:v", "-map", "[mix]", "-c:v", "copy", "-c:a", "aac",
            "-ar", "48000", "-movflags", "+faststart", str(temporary),
        ])
    else:
        execute(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(combined),
                 "-c", "copy", "-movflags", "+faststart", str(temporary)])
    metadata = probe(temporary)
    video = next(s for s in metadata["streams"] if s["codec_type"] == "video")
    audio = next(s for s in metadata["streams"] if s["codec_type"] == "audio")
    if (video["codec_name"], video["width"], video["height"], video["r_frame_rate"]) != (
        "h264", 1920, 1080, "30/1"
    ) or audio["codec_name"] != "aac":
        raise ValueError("Output streams violate production requirements")
    expected = sum(s["duration"] for s in timeline)
    if abs(float(metadata["format"]["duration"]) - expected) > max(0.5, len(timeline) / 30):
        raise ValueError("Output duration does not match timeline")
    temporary.rename(final)
    write_json(directory / "render_manifest.json", {"scenes": [p.name for p in scenes], "expected_duration": expected})
    write_json(directory / "rendering_report.json", metadata)
    return final
