"""Lazy CPU Kokoro synthesis with explicit model locations."""
from pathlib import Path

import numpy as np
import soundfile as sf

from app.providers.interfaces import VoiceRequest


class KokoroProvider:
    def __init__(self, model_directory: Path, threads: int = 2):
        self.directory = model_directory
        self.threads = threads
        self.engine = None

    def load(self):
        if self.engine is None:
            import onnxruntime as ort
            from kokoro_onnx import Kokoro
            model = self.directory / "kokoro-v1.0.onnx"
            voices = self.directory / "voices-v1.0.bin"
            if not model.is_file() or not voices.is_file():
                raise FileNotFoundError("Kokoro model and voice bank must be installed")
            options = ort.SessionOptions()
            options.intra_op_num_threads = self.threads
            options.inter_op_num_threads = 1
            session = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
            self.engine = Kokoro.from_session(session, str(voices))
        return self.engine

    def synthesize(self, request: VoiceRequest, destination: Path, speed: float = 1.0) -> Path:
        audio, rate = self.load().create(
            request.text, voice=request.voice_id, speed=speed,
            lang="en-gb" if request.voice_id.startswith("b") else "en-us",
        )
        if len(audio) == 0 or not np.isfinite(audio).all():
            raise ValueError("TTS returned invalid audio")
        destination.parent.mkdir(parents=True, exist_ok=True)
        sf.write(destination, audio, rate, subtype="PCM_16")
        return destination

    def unload(self) -> None:
        self.engine = None
