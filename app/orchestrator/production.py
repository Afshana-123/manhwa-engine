"""Persistent stages with content-based cache validation and explicit failures."""
import hashlib
import json
import logging
from pathlib import Path

from filelock import FileLock
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Episode, Job, Stage
from app.engines.processing import process
from app.engines.rendering import render
from app.engines.script import build_script, validate_narration
from app.engines.slideshow import compose_timeline
from app.engines.source.importer import prepare, run_import, write_json
from app.engines.source.safety import digest
from app.engines.story import analyze
from app.engines.subtitles import subtitles
from app.engines.voice import generate_voice
from app.providers.kokoro import KokoroProvider
from app.providers.story_llm import OllamaStoryProvider
from app.providers.windows_speech import WindowsSpeechProvider


class DatabaseCheckpoints:
    def __init__(self, engine):
        self.engine = engine

    def save(self, job_id: int, stage: str, state: dict) -> None:
        with Session(self.engine) as session:
            row = session.scalar(select(Stage).where(Stage.job_id == job_id, Stage.name == stage))
            if row is None:
                row = Stage(job_id=job_id, name=stage)
                session.add(row)
            row.checkpoint = state
            session.commit()

    def load(self, job_id: int, stage: str) -> dict | None:
        with Session(self.engine) as session:
            row = session.scalar(select(Stage).where(Stage.job_id == job_id, Stage.name == stage))
            return row.checkpoint if row else None


def state(runtime, job_id: int, value: str) -> None:
    with Session(runtime.engine) as session:
        job = session.get(Job, job_id)
        if job is None:
            raise ValueError("Unknown production job")
        job.status = value
        session.commit()


def job_report(runtime, project_id: int) -> dict:
    with Session(runtime.engine) as session:
        job = session.scalar(
            select(Job).join(Episode).where(Episode.project_id == project_id).order_by(Job.id.desc())
        )
        if job is None:
            raise ValueError("Project has no production job")
        stages = session.scalars(select(Stage).where(Stage.job_id == job.id)).all()
        return {"job_id": job.id, "project_id": project_id, "status": job.status,
                "stages": {s.name: s.checkpoint for s in stages}}


def create_production(runtime, source: Path, options: dict) -> dict:
    imported = prepare(runtime, [source], options.get("project_name", "Production"),
                       options.get("episode_name", "Episode"))
    result = run_import(runtime, imported["episode_id"])
    if result["status"] == "failed":
        raise ValueError("Source import failed")
    with Session(runtime.engine) as session:
        job = Job(episode_id=result["episode_id"], status="CREATED")
        session.add(job)
        session.commit()
        job_id = job.id
    DatabaseCheckpoints(runtime.engine).save(job_id, "configuration", {
        "options": options, "workspace": result["output"], "project_id": result["project_id"],
    })
    return {"job_id": job_id, "project_id": result["project_id"]}


def run_production(runtime, job_id: int) -> dict:
    checkpoints = DatabaseCheckpoints(runtime.engine)
    configuration = checkpoints.load(job_id, "configuration")
    if configuration is None:
        raise ValueError("Job configuration missing")
    workspace = Path(configuration["workspace"])
    options = configuration["options"]
    root = workspace / "production" / str(job_id)
    root.mkdir(parents=True, exist_ok=True)
    with FileLock(str(root / "production.lock"), timeout=0):
        return _run(runtime, job_id, workspace, root, options, checkpoints)


def _run(runtime, job_id, workspace, root, options, checkpoints):
    import time

    state(runtime, job_id, "PROCESSING")
    previous_key = digest(workspace / "metadata/manifest.json")

    def stage(name, operation, inputs=None):
        nonlocal previous_key
        with Session(runtime.engine) as session:
            if session.get(Job, job_id).status == "PAUSED":
                raise InterruptedError("Production paused between stages")
        dependencies = {
            "PROCESSING": (process, ("reading_direction",)),
            "ANALYZING": (analyze, ("llm_provider", "llm_model")),
            "SCRIPTING": (build_script, ("narrator_voice", "tts_provider", "llm_provider", "llm_model")),
            "VALIDATING_NARRATION": (validate_narration, ()),
            "GENERATING_VOICES": (generate_voice, ("tts_provider", "model_directory")),
            "COMPOSING_SLIDESHOW": (compose_timeline, ()),
            "MIXING_AUDIO": (subtitles, ()),
            "RENDERING": (render, ("music",)),
        }
        import inspect
        function, fields = dependencies[name]
        selected = {field: options.get(field) for field in fields}
        code_hash = digest(Path(inspect.getfile(function)))
        key = hashlib.sha256(json.dumps(
            [previous_key, name, selected, inputs, code_hash, "production-v1"], sort_keys=True
        ).encode()).hexdigest()
        cached = checkpoints.load(job_id, name)
        if cached and cached.get("key") == key:
            artifacts = cached.get("artifacts", {})
            if artifacts and all(Path(p).is_file() and digest(Path(p)) == h for p, h in artifacts.items()):
                previous_key = key
                return cached["result"]
        state(runtime, job_id, name)
        destination = root / f"{name.lower()}_{key[:12]}"
        destination.mkdir(exist_ok=True)
        started = time.perf_counter()
        result = operation(destination)
        artifacts = {str(p.resolve()): digest(p) for p in destination.rglob("*") if p.is_file()}
        checkpoints.save(job_id, name, {
            "key": key, "result": result, "artifacts": artifacts,
            "seconds": time.perf_counter() - started, "status": "COMPLETED",
        })
        previous_key = key
        return result

    try:
        processed = stage("PROCESSING", lambda directory: process(
            workspace, direction=options.get("reading_direction", "ltr"), output=directory
        ))
        provider = None
        if options.get("llm_provider", runtime.settings.llm.provider) == "ollama":
            provider = OllamaStoryProvider(
                str(runtime.settings.llm.base_url),
                options.get("llm_model") or runtime.settings.llm.model or "qwen3-vl:2b-instruct",
                runtime.settings.resources.workers,
            )
        story = stage("ANALYZING", lambda directory: analyze(processed, directory, provider))
        narration_provider = provider
        reviewed_path = options.get("reviewed_narration")
        reviewed = json.loads(Path(reviewed_path).read_text(encoding="utf-8")) if reviewed_path else None
        script = stage("SCRIPTING", lambda directory: build_script(
            story, directory, options.get("narrator_voice", "bm_fable"),
            options.get("tts_provider", "kokoro"), narration_provider, reviewed
        ), inputs=reviewed)
        manifest = json.loads((workspace / "metadata/manifest.json").read_text(encoding="utf-8"))
        expected_pages = [page["page_index"] for page in manifest["pages"]
                          if page.get("validation_status") == "valid" and not page.get("is_duplicate")]
        validation = stage("VALIDATING_NARRATION", lambda _directory: validate_narration(
            story, script, expected_pages
        ), inputs={"script": script.get("quality"), "pages": expected_pages})
        if options.get("stop_after_narration"):
            state(runtime, job_id, "REVIEW_REQUIRED")
            script_file = next(root.glob("scripting_*/final_script.json"), None)
            return {
                "status": "NARRATION_READY_REVIEW", "job_id": job_id,
                "validation": validation,
                "script": str(script_file) if script_file else None,
            }
        if options.get("tts_provider") == "windows":
            tts = WindowsSpeechProvider()
            model_version = tts.version
        else:
            tts = KokoroProvider(
                Path(options.get("model_directory", "models/kokoro")).resolve(),
                runtime.settings.resources.workers,
            )
            model_version = digest(tts.directory / "kokoro-v1.0.onnx") + digest(tts.directory / "voices-v1.0.bin")
        voice = stage("GENERATING_VOICES", lambda directory: generate_voice(
            script, directory, tts, model_version
        ), inputs=model_version)
        tts.unload()
        if {asset["speaker_id"] for asset in voice["assets"]} != {"narrator"}:
            raise ValueError("Audio mix requires a single narrator stem")
        if len({asset["voice_id"] for asset in voice["assets"]}) != 1:
            raise ValueError("Narrator voice changed within the production")
        timeline = stage("COMPOSING_SLIDESHOW", lambda directory: compose_timeline(
            workspace, processed["panels"], voice, directory
        ))
        stage("MIXING_AUDIO", lambda directory: subtitles(timeline, directory))
        output = stage("RENDERING", lambda directory: {
            "video": str(render(timeline, directory, Path(options["music"]) if options.get("music") else None))
        })
        state(runtime, job_id, "VALIDATING")
        report = {"status": "COMPLETED", "job_id": job_id, "video": output["video"],
                  "duration": sum(s["duration"] for s in timeline),
                  "target_duration": options.get("duration", "2m"),
                  "quality_review_required": True}
        write_json(root / "production_report.json", report)
        state(runtime, job_id, "COMPLETED")
        return report
    except InterruptedError:
        state(runtime, job_id, "PAUSED")
        return {"status": "PAUSED", "job_id": job_id}
    except Exception as error:
        logging.getLogger("manhwa").exception("Production job %s failed", job_id)
        state(runtime, job_id, "FAILED")
        checkpoints.save(job_id, "failure", {"error": str(error), "type": type(error).__name__})
        raise
