import numpy as np
import pytest
import soundfile as sf
from PIL import Image
from sqlalchemy.orm import Session

from app.core.runtime import startup
from app.database.models import Episode, Job, Project
from app.engines.rendering import probe, render
from app.engines.voice import generate_voice
from app.orchestrator.production import DatabaseCheckpoints


def test_database_checkpoint_roundtrip(tmp_path):
    with startup(tmp_path) as runtime, Session(runtime.engine) as session:
        project = Project(name="test")
        session.add(project)
        session.flush()
        episode = Episode(project_id=project.id, source="test.png")
        session.add(episode)
        session.flush()
        job = Job(episode_id=episode.id)
        session.add(job)
        session.commit()
        store = DatabaseCheckpoints(runtime.engine)
        store.save(job.id, "PROCESSING", {"version": 1})
        store.save(job.id, "PROCESSING", {"version": 2})
        assert store.load(job.id, "PROCESSING") == {"version": 2}


def test_voice_cache_with_explicit_test_signal(tmp_path):
    class TestSignal:
        calls = 0

        def synthesize(self, request, destination, speed):
            self.calls += 1
            sf.write(destination, 0.1 * np.sin(np.arange(24000) * 0.1), 24000)

    provider = TestSignal()
    script = {
        "speakers": {"narrator": {"speaker_id": "narrator", "voice_id": "test", "speed": 1}},
        "segments": [{"segment_id": "s1", "speaker_id": "narrator", "text": "Test signal."}],
    }
    first = generate_voice(script, tmp_path, provider, "test-only")
    second = generate_voice(script, tmp_path, provider, "test-only")
    assert provider.calls == 1
    assert second["assets"][0]["cached"]
    assert first["assets"][0]["peak"] < 1


def test_real_ffmpeg_streams(tmp_path):
    image = tmp_path / "frame.png"
    Image.new("RGB", (1920, 1080), (180, 60, 20)).save(image)
    audio = tmp_path / "test_signal.wav"
    sf.write(audio, 0.05 * np.sin(np.arange(48000) * 0.05), 48000)
    timeline = [{"image": str(image), "path": str(audio), "duration": 1}]
    final = render(timeline, tmp_path / "render")
    result = probe(final)
    assert {s["codec_name"] for s in result["streams"]} == {"h264", "aac"}
    with pytest.raises(FileExistsError):
        render(timeline, tmp_path / "render")


def test_production_api_managed_paths(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(tmp_path)) as client:
        response = client.post("/production/jobs", json={"source": "../private.png"})
        assert response.status_code == 422
        assert client.get("/production/jobs/999").status_code == 404
        assert client.post("/production/jobs/999/resume").status_code == 404


def test_rejects_legacy_character_generation(tmp_path):
    class UnusedProvider:
        def synthesize(self, *args, **kwargs):
            raise AssertionError("Legacy character synthesis must not run")

    script = {"speakers": {"narrator": {}, "character_1": {}},
              "segments": [{"speaker_id": "character_1", "text": "Hello"}]}
    with pytest.raises(ValueError, match="legacy multi-speaker"):
        generate_voice(script, tmp_path, UnusedProvider(), "test")
