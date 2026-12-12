import json
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

import main
from app.core import diagnostics
from app.core.config import load_settings
from app.core.exceptions import ProviderUnavailable
from app.core.logging import configure_logging
from app.core.paths import resolve_paths
from app.database.database import initialize, open_database
from app.database.models import Base, Project
from app.main import create_app
from app.providers.ollama import OllamaConnection


def test_configuration_precedence(tmp_path, monkeypatch):
    (tmp_path / "config").mkdir()
    (tmp_path / "config/local.yaml").write_text("audio: {sample_rate: 24000}")
    project = tmp_path / "episode.yaml"
    project.write_text("audio: {sample_rate: 32000, music_gain_db: -12}")
    (tmp_path / ".env").write_text("MANHWA_AUDIO__SAMPLE_RATE=44100")
    monkeypatch.setenv("MANHWA_AUDIO__SAMPLE_RATE", "48000")
    settings = load_settings(project, root=tmp_path)
    assert settings.audio.sample_rate == 48000
    assert settings.audio.music_gain_db == -12
    assert settings.render.fps == 30
    monkeypatch.setenv("MANHWA_RENDER__FPS", "24")
    with pytest.raises(ValidationError):
        load_settings(project, root=tmp_path)


def test_paths_and_logging(tmp_path):
    settings = load_settings(root=tmp_path)
    paths = resolve_paths(settings, tmp_path)
    assert paths["database"].parent == paths["projects"]
    assert all(path.is_dir() for key, path in paths.items() if key != "database")
    logger = configure_logging(paths["logs"], settings.logging)
    logger.error("verification")
    record = json.loads((paths["logs"] / "engine.log").read_text())
    assert record["level"] == "ERROR"
    assert record["message"] == "verification"
    assert record["timestamp"]
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()


def test_database_migration_and_repeatability(tmp_path):
    engine = open_database(tmp_path / "test.db")
    try:
        initialize(engine)
        assert set(inspect(engine).get_table_names()) == set(Base.metadata.tables) | {
            "alembic_version"
        }
        with engine.connect() as connection:
            assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
        with Session(engine) as session:
            session.add(Project(name="Fixture"))
            session.commit()
        initialize(engine)
        with Session(engine) as session:
            assert session.scalar(select(Project)).name == "Fixture"
    finally:
        engine.dispose()


@pytest.mark.parametrize("binary", ["ffmpeg", "ffprobe"])
def test_binary_detection(monkeypatch, binary):
    monkeypatch.setattr(diagnostics.shutil, "which", lambda _: None)
    assert diagnostics.probe_binary(binary)["status"] == "missing"
    monkeypatch.setattr(diagnostics.shutil, "which", lambda name: f"C:/{name}.exe")
    run = Mock(return_value=Mock(stdout=f"{binary} version test\n"))
    monkeypatch.setattr(diagnostics.subprocess, "run", run)
    assert diagnostics.probe_binary(binary)["status"] == "ok"
    assert run.call_args.args[0] == [f"C:/{binary}.exe", "-version"]


def test_ollama_listing_and_unavailability():
    def listing(request):
        assert request.url.path == "/api/tags"
        return httpx.Response(200, json={"models": [{"name": "fixture"}]})

    assert OllamaConnection("http://localhost:11434", httpx.MockTransport(listing)).models() == [
        "fixture"
    ]
    unavailable = httpx.MockTransport(lambda _: httpx.Response(503))
    with pytest.raises(ProviderUnavailable):
        OllamaConnection("http://localhost:11434", unavailable).models()


@pytest.mark.parametrize("command", ["info", "config-check", "db-check", "doctor"])
def test_cli(tmp_path, monkeypatch, capsys, command):
    from app.core.runtime import startup

    monkeypatch.setenv("MANHWA_LLM__PROVIDER", "disabled")
    monkeypatch.setattr(main, "startup", lambda **kw: startup(root=tmp_path, **kw))
    assert main.main([command]) == 0
    assert isinstance(json.loads(capsys.readouterr().out), dict)


def test_cli_help(capsys):
    with pytest.raises(SystemExit) as error:
        main.main(["--help"])
    assert error.value.code == 0
    assert "doctor" in capsys.readouterr().out


def test_api(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(diagnostics, "OllamaConnection", Mock(
        return_value=Mock(models=Mock(side_effect=ProviderUnavailable))
    ))
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/system/info").json()["logical_cpus"] > 0
        response = client.get("/system/diagnostics")
        assert response.status_code == 200
        assert response.json()["database"]["revision"] == "0001"
        assert response.json()["ollama"]["status"] == "unavailable"
        assert client.get("/projects").json() == []
        assert "/health" in client.get("/openapi.json").json()["paths"]


def test_provider_interfaces():
    from app.providers.interfaces import (
        LLMProvider,
        StorageProvider,
        TTSProvider,
        VoiceRequest,
    )

    class LocalAdapters:
        def generate(self, prompt):
            return prompt

        def synthesize(self, request, destination):
            assert request.voice_id == "narrator"
            return destination

        def put(self, key, source):
            pass

        def get(self, key, destination):
            return destination

    adapter = LocalAdapters()
    assert isinstance(adapter, LLMProvider)
    assert isinstance(adapter, TTSProvider)
    assert isinstance(adapter, StorageProvider)
    request = VoiceRequest("Opening line", "narrator")
    assert adapter.synthesize(request, Path("test.wav")) == Path("test.wav")
