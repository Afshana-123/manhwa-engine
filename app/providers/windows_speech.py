"""Genuine offline speech through installed Windows SAPI voices."""
import json
import platform
import subprocess
import tempfile
from pathlib import Path

from app.core.config import ROOT
from app.providers.interfaces import VoiceRequest


class WindowsSpeechProvider:
    def __init__(self, threads: int = 1):
        self.version = f"windows-sapi-{platform.version()}"

    def synthesize(self, request: VoiceRequest, destination: Path, speed: float = 1.0) -> Path:
        if platform.system() != "Windows":
            raise RuntimeError("Windows speech requires Windows and installed SAPI voices")
        destination.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "text": request.text, "voice": request.voice_id,
            "rate": max(-3, min(3, round((speed - 1) * 10))),
            "destination": str(destination.resolve()),
        }
        with tempfile.TemporaryDirectory(prefix="manhwa-sapi-") as directory:
            input_path = Path(directory) / "request.json"
            input_path.write_text(json.dumps(payload), encoding="utf-8")
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                 str(ROOT / "scripts/windows_speech.ps1"), "-InputJson", str(input_path)],
                check=True, capture_output=True, text=True, timeout=120,
            )
        if not destination.is_file() or destination.stat().st_size <= 44:
            raise RuntimeError("Windows speech did not produce a valid WAV")
        return destination

    def unload(self) -> None:
        """Each synthesis process releases its voice engine before returning."""
