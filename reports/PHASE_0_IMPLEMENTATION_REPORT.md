# Phase 0 implementation report

## Summary

The standalone foundation is operational. It provides validated configuration, structured
rotating logs, resource diagnostics, provider and checkpoint contracts, a migrated SQLite
database, a CLI and a FastAPI backend.

## Repository and environment

- Project directory — `C:\Users\My PC\Documents\ChatGPT\Manhaw\manhwa-video-engine`.
- Runtime — Python 3.12.10 in `C:\Users\My PC\Documents\ChatGPT\Manhaw\manhwa-video-engine\.venv312`.
- Host — Windows 11 build 26300, Intel Core i5-1334U with 12 logical CPUs,
  Intel Iris Xe Graphics, 16.85 GB RAM and 220.58 GB initially free on C.
- The detailed [environment inspection](ENVIRONMENT_INSPECTION.md) records inventory and paths.
- Git 2.56.1.windows.2 initialized the standalone repository on `main`.
  Unrelated repositories were untouched.

## Dependencies and external tools

- `uv sync --locked --offline --python .venv312/Scripts/python.exe --extra media`
  resolved 40 entries and checked 39 installed packages after the initial PyPI sync.
  Hashes and exact versions are in `uv.lock` and the generated `requirements.txt`.
- Key installed versions include FastAPI 0.168.0, SQLAlchemy 2.0.59,
  Alembic 1.20.1, HTTPX 0.29.0, pytest 9.2.0 and Ruff 0.17.7.
  Pillow 12.3.0, headless OpenCV 4.14.0, NumPy 2.5.5 and PyMuPDF 1.28.2 imported successfully.
- FFmpeg and FFprobe both ran from `%LOCALAPPDATA%\Microsoft\WinGet\Links`
  and reported `9.1-full_build-www.gyan.dev`. A synthetic MP4 returned
  `codec_name=h264|r_frame_rate=30/1` and `codec_name=aac` in FFprobe.
- Ollama was absent from PATH and the default per-user location. The localhost
  probe returned WinError 10061. The optional adapter passed mocked success and
  failure cases. No installed models could be listed and no weights were downloaded.

## Architecture and persistence

- `app/core` owns configuration, paths, logging, resource sampling and diagnostics.
- `app/database` owns SQLAlchemy models and Alembic migrations. Revision `0001`
  creates projects, episodes, production jobs, pipeline stages, scenes, audio assets
  and renders. A test compared Alembic's schema with ORM metadata and verified
  that repeated initialization preserved a previously committed record.
- `app/providers` owns provider protocols and the Ollama model-listing probe.
  `app/orchestrator/checkpoints.py` defines the checkpoint contract.
- `main.py` and `app/main.py` expose the CLI and FastAPI entry points respectively.
  `AGENTS.md` records permanent project rules.

## CLI verification

`--help` listed all four commands. `info` reported Python 3.12.10 and live resource
metrics. `config-check` reported valid configuration. `db-check` reported revision
`0001`. `doctor` reported four ready directories, working FFmpeg and FFprobe, and
unavailable optional Ollama.

## FastAPI verification

Uvicorn reported application startup complete. Requests to `/health`, `/system/info`,
`/system/diagnostics`, `/projects` and `/openapi.json` each returned HTTP 200
over loopback. API tests also validated the response bodies.

## Automated checks

- Pytest — 13 passed in 4.36 seconds.
- Coverage — 96% of the measured application statements.
- Ruff — All checks passed.
- The Windows sandbox initially blocked asyncio's internal socket pair.
  The full test run and live HTTP verification succeeded with approved loopback access.

## Known issues and external dependencies

Ollama is optional and currently unavailable. Starlette emits an upstream
deprecation warning for HTTPX as the TestClient transport. The live smoke client
also produced transient Windows connection-reset callbacks while closing unread
responses. All requests returned HTTP 200. Tesseract is the selected CPU OCR
candidate for Phase 2. OCR deployment, production voice models and cloud provider
adapters remain future work.

## Start and diagnose

From the standalone repository in PowerShell:

```powershell
.\.venv312\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
.\.venv312\Scripts\python.exe main.py doctor
.\.venv312\Scripts\python.exe main.py info
.\.venv312\Scripts\python.exe main.py config-check
.\.venv312\Scripts\python.exe main.py db-check
```

Phase 1 has not started.

**PHASE 0: COMPLETE**
