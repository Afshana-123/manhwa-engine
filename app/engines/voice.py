"""Sentence-sized synthesis, stable caches and measured speech timing."""
import hashlib
import json
import re
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from app.engines.source.importer import write_json
from app.providers.interfaces import VoiceRequest


def generate_voice(script: dict, directory: Path, provider, model_version: str) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    narrator = script.get("narrator")
    if narrator is None:
        legacy = script.get("speakers", {})
        if set(legacy) != {"narrator"}:
            raise ValueError("Rebuild legacy multi-speaker scripts for single-narrator production")
        narrator = legacy["narrator"]
    if any(segment["speaker_id"] != "narrator" for segment in script["segments"]):
        raise ValueError("Active production permits only the narrator")
    assets = []
    started = time.perf_counter()
    for segment in script["segments"]:
        speaker = narrator
        speed = speaker["speed"] * segment.get("speed_multiplier", 1.0)
        pause = segment.get("pause_seconds", 0.25)
        if not 0.5 <= speed <= 1.5 or not 0 <= pause <= 2:
            raise ValueError("Narrator pacing is outside supported limits")
        sentences = re.split(r"(?<=[.!?])\s+", segment["text"].strip())
        for index, sentence in enumerate(sentences, 1):
            key = hashlib.sha256(json.dumps(
                [sentence, speaker, model_version, speed, pause, "voice_v2_single_narrator"], sort_keys=True
            ).encode()).hexdigest()
            path = directory / speaker["speaker_id"] / f"{segment['segment_id']}_{index:03}_{key[:12]}.wav"
            cached = path.exists()
            if not cached:
                path.parent.mkdir(parents=True, exist_ok=True)
                temporary = path.with_suffix(".partial.wav")
                for attempt in range(3):
                    try:
                        provider.synthesize(
                            VoiceRequest(sentence, speaker["voice_id"]), temporary,
                            speed=speed,
                        )
                        audio, rate = sf.read(temporary, dtype="float32")
                        if audio.ndim > 1:
                            audio = audio.mean(axis=1)
                        active = np.flatnonzero(np.abs(audio) > 0.003)
                        if active.size == 0:
                            raise ValueError("Synthesized speech is silent")
                        audio = audio[max(0, active[0] - int(rate * 0.05)):active[-1] + 1]
                        rms = float(np.sqrt(np.mean(audio**2)))
                        gain = min(0.1 / max(rms, 1e-6), 0.89 / max(float(np.abs(audio).max()), 1e-6))
                        audio = np.concatenate((audio * gain, np.zeros(round(rate * pause))))
                        sf.write(temporary, audio, rate, subtype="PCM_16")
                        temporary.replace(path)
                        break
                    except (OSError, ValueError):
                        if attempt == 2:
                            raise
            audio, rate = sf.read(path, dtype="float32")
            if not np.isfinite(audio).all() or len(audio) == 0 or float(np.abs(audio).max()) < 0.003:
                raise ValueError("Invalid cached audio")
            assets.append({
                "asset_id": f"{segment['segment_id']}_{index:03}", **segment,
                "text": sentence, "path": str(path.resolve()),
                "duration": len(audio) / rate, "sample_rate": rate,
                "peak": float(np.abs(audio).max()), "cached": cached,
                "voice_id": speaker["voice_id"], "voice_provider": speaker.get("provider", "unspecified"),
                "speed": speed, "pause_seconds": pause, "cache_key": key,
                "emotion_control": "speed_and_pauses_only",
            })
    result = {"assets": assets, "model_version": model_version,
              "duration_seconds": sum(a["duration"] for a in assets),
              "generation_seconds": time.perf_counter() - started}
    for name, value in (("audio_manifest", result), ("voice_generation_report", {
        "segments": len(assets), "cached": sum(a["cached"] for a in assets),
        "peak": max((a["peak"] for a in assets), default=0),
        "generation_seconds": result["generation_seconds"],
    })):
        path = directory / f"{name}.json"
        if path.exists():
            path.unlink()
        write_json(path, value)
    return result
