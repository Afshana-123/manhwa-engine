import argparse
from pathlib import Path


def add_production_commands(commands):
    parser = commands.add_parser("produce", help="Run source-to-video production")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--project-name", default="Production")
    parser.add_argument("--episode-name", default="Episode")
    parser.add_argument("--duration", default="2m")
    parser.add_argument("--narrator-voice", default="bm_fable")
    parser.add_argument("--llm-provider", choices=("ollama", "extractive"), default=argparse.SUPPRESS)
    parser.add_argument("--llm-model")
    parser.add_argument("--tts-provider", choices=("kokoro", "windows"), default="kokoro")
    parser.add_argument("--model-directory", default="models/kokoro")
    parser.add_argument("--music", type=Path)
    parser.add_argument("--reviewed-narration", type=Path)
    parser.add_argument("--stop-after-narration", action="store_true",
                        help="Generate and validate narration, then stop before TTS and rendering")
    for name in ("status", "resume", "report"):
        command = commands.add_parser(name)
        command.add_argument("--project", type=int, required=True)
        if name == "resume":
            command.add_argument("--reviewed-narration", type=Path)


def execute_production(runtime, args):
    from app.orchestrator.production import (
        create_production,
        job_report,
        run_production,
    )
    if args.command == "produce":
        options = vars(args).copy()
        options.pop("source")
        options.pop("project_config", None)
        options["music"] = str(args.music) if args.music else None
        options["reviewed_narration"] = str(args.reviewed_narration.resolve()) if args.reviewed_narration else None
        job = create_production(runtime, args.source, options)
        return run_production(runtime, job["job_id"])
    report = job_report(runtime, args.project)
    if args.command == "resume":
        if args.reviewed_narration:
            from app.orchestrator.production import DatabaseCheckpoints
            checkpoints = DatabaseCheckpoints(runtime.engine)
            configuration = checkpoints.load(report["job_id"], "configuration")
            configuration["options"]["reviewed_narration"] = str(args.reviewed_narration.resolve())
            checkpoints.save(report["job_id"], "configuration", configuration)
        return run_production(runtime, report["job_id"])
    return report
