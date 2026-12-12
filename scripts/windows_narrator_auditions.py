"""Reproduce real local narrator auditions without downloading models."""
import html
import json
import time

import numpy as np
import soundfile as sf

from app.core.config import ROOT
from app.providers.interfaces import VoiceRequest
from app.providers.windows_speech import WindowsSpeechProvider

PROFILES = (
    ("david_calm", "Microsoft David Desktop", 0.9),
    ("david_standard", "Microsoft David Desktop", 1.0),
    ("zira_calm", "Microsoft Zira Desktop", 0.9),
)
TEXTS = {
    "neutral": "At sunrise, three friends reached the river. The bridge was broken, but they would find another way across.",
    "suspenseful": "Then the rope stopped moving. Beneath the boat, the river grew louder. Mira asked everyone to stay still.",
    "emotional": "Eli was still afraid. Yet when the others needed help, they found the courage to speak. Together, the friends reached dry land.",
}


def main():
    directory = ROOT / "assets/narrator_auditions/windows"
    directory.mkdir(parents=True, exist_ok=True)
    manifest = directory / "voice_audition_manifest.json"
    previous = {r["file"]: r for r in json.loads(manifest.read_text())} if manifest.exists() else {}
    provider = WindowsSpeechProvider()
    records = []
    for profile, voice, speed in PROFILES:
        for delivery, text in TEXTS.items():
            path = directory / f"{profile}_{delivery}.wav"
            cached = path.exists()
            if cached:
                old = previous.get(path.name, {})
                if (old.get("text"), old.get("voice_id"), old.get("speed")) != (text, voice, speed):
                    raise ValueError(f"Existing audition has different or unknown provenance: {path}")
            started = time.perf_counter()
            if not cached:
                provider.synthesize(VoiceRequest(text, voice), path, speed=speed)
            samples, rate = sf.read(path)
            if len(samples) / rate < 1 or not np.isfinite(samples).all() or np.abs(samples).max() < 0.01:
                raise ValueError(f"Invalid or silent audition: {path}")
            records.append({
                "profile": profile, "voice_id": voice, "speed": speed, "delivery_text": delivery,
                "text": text, "file": path.name, "sample_rate": rate, "duration": len(samples) / rate,
                "generation_seconds": previous[path.name]["generation_seconds"] if cached else time.perf_counter() - started,
                "provider": "windows_sapi", "native_emotion_control": False,
            })
    manifest.write_text(json.dumps(records, indent=2), encoding="utf-8")
    rows = "".join(
        f"<section><h2>{r['profile']} / {r['delivery_text']}</h2><p>{html.escape(r['text'])}</p>"
        f"<audio controls src='{r['file']}'></audio></section>" for r in records
    )
    (directory / "index.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>Narrator auditions</title>"
        "<h1>Narrator auditions</h1><p>Three profiles using two installed voices. "
        "Emotion is expressed through text and pacing. Final selection awaits review.</p>" + rows,
        encoding="utf-8",
    )
    print(json.dumps({"samples": len(records), "directory": str(directory)}))


if __name__ == "__main__":
    main()
