"""Generate comparable Kokoro auditions and a local HTML player."""
import html
import json
import time

import soundfile as sf

from app.core.config import ROOT
from app.providers.interfaces import VoiceRequest
from app.providers.kokoro import KokoroProvider

VOICES = ("bm_fable", "bm_george", "bm_lewis")
TEXTS = {
    "neutral": "At sunrise, three friends reached the old bridge. The river was quiet.",
    "suspenseful": "Then a sound came from beneath the bridge. They stopped and listened.",
    "emotional": "I thought we had lost you. I am so glad you came back.",
    "angry": "Stop! You cannot leave them behind. We made a promise.",
    "calm": "Take a breath. We will cross together, one step at a time.",
}


def main():
    directory = ROOT / "assets/narrator_auditions"
    directory.mkdir(parents=True, exist_ok=True)
    provider = KokoroProvider(ROOT / "models/kokoro")
    records = []
    for voice in VOICES:
        for delivery, text in TEXTS.items():
            path = directory / f"{voice}_{delivery}.wav"
            started = time.perf_counter()
            if not path.exists():
                provider.synthesize(VoiceRequest(text, voice), path)
            info = sf.info(path)
            records.append({"voice": voice, "delivery_label": delivery, "text": text,
                            "path": path.name, "duration": info.duration,
                            "seconds": time.perf_counter() - started,
                            "native_emotion_control": False})
    (directory / "voice_audition_manifest.json").write_text(json.dumps(records, indent=2))
    rows = "".join(
        f"<section><h2>{r['voice']} · {r['delivery_label']}</h2><p>{html.escape(r['text'])}</p>"
        f"<audio controls src='{r['path']}'></audio></section>" for r in records
    )
    (directory / "index.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>Voice auditions</title>"
        "<h1>Kokoro voice auditions</h1><p>Delivery labels describe the text. "
        "These samples use no native emotion control. Voice selection awaits listening.</p>"
        + rows, encoding="utf-8",
    )
    print(json.dumps({"samples": len(records), "directory": str(directory)}))


if __name__ == "__main__":
    main()
