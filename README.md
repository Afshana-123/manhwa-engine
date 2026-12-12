# Manhwa Video Production Engine

A standalone Python foundation for producing narrated comic slideshows from original artwork.
The roadmap targets PDF, ZIP, CBZ, JPG, PNG, WebP and image directories, with 1080p
H.264/AAC landscape MP4 output at 30 fps. Phase 1 provides source importing, extraction, validation and metadata.

## Windows setup and use

From the repository root, with Python 3.12 and uv installed:

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$PWD/.venv312"
uv sync --locked --python 3.12 --extra media
.\.venv312\Scripts\python.exe main.py --help
.\.venv312\Scripts\python.exe main.py info
.\.venv312\Scripts\python.exe main.py config-check
.\.venv312\Scripts\python.exe main.py db-check
.\.venv312\Scripts\python.exe main.py doctor
.\.venv312\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` for OpenAPI documentation. The API provides
`/health`, `/system/info`, `/system/diagnostics` and `/projects`. Keep the server
bound to loopback during development. Diagnostics include host metadata.

Configuration priority from highest to lowest is environment, root `.env`,
explicit project YAML, ignored `config/local.yaml`, then `config/default.yaml`.
Use `main.py --project-config path.yaml doctor` or the FastAPI application factory's
`project_config` argument to supply a project overlay. Relative paths resolve
against the application root. Runtime directories are created on startup.

```powershell
.\.venv312\Scripts\python.exe -m ruff check .
.\.venv312\Scripts\python.exe -m coverage run -m pytest
.\.venv312\Scripts\python.exe -m coverage report
```

See [implementation status](IMPLEMENTATION_STATUS.md), [technical decisions](TECHNICAL_DECISIONS.md),
and the [development roadmap](MASTER_PLAN.md).

## Importing an episode

From the repository root:

```powershell
.\.venv312\Scripts\python.exe main.py import --source "D:\Manhwa\episode.cbz"
.\.venv312\Scripts\python.exe main.py import --source "D:\Manhwa\pages" --recursive
.\.venv312\Scripts\python.exe main.py import --help
```

The result includes a unique project workspace, preserved source snapshots, validated
pages, a versioned manifest and JSON/Markdown extraction reports. The default duplicate
policy references the first identical file. Use --duplicate-policy keep for separate
copies. --output-dir specifies a parent directory and each run creates a fresh child.
Dry run validates source existence and options without extracting images.

For API imports, place sources beneath projects/inbox and POST
/projects/import with JSON such as {"sources": ["episode.cbz"]}.
Poll GET /episodes/{episode_id} after the HTTP 202 response. Read its /manifest and
/report endpoints when complete. POST /episodes/{episode_id}/reprocess to create a
fresh import from preserved inputs. The existing project endpoints remain available.

Configuration limits live in the source section of config/default.yaml.
See the [Phase 1 report](reports/PHASE_1_IMPLEMENTATION_REPORT.md) for verification,
the reproducible synthetic demonstration and implementation limitations.

## Production development status

Phases 2–10 remain partially implemented. The produce, status, resume and report
commands expose the pipeline. A real CPU-only single-narrator demonstration is verified.
Kokoro remains the default provider, but its official model download is blocked in
the development environment. The explicitly selected Windows SAPI fallback works.

See [the production implementation report](reports/PHASE_2_TO_10_IMPLEMENTATION_REPORT.md)
for actual test results, supported controls and remaining work.


## Single-narrator requirement supersedes multi-speaker production

The active workflow now uses one configurable narrator. Dialogue is adapted into
third-person recap narration with original text and references retained. Character
voice registries and synthesis are excluded from the active path. Existing assets
and provider interfaces are preserved. Pacing and pauses use supported controls.

See [the single-narrator report](reports/SINGLE_NARRATOR_IMPLEMENTATION_REPORT.md).
The verified demo uses source-reviewed third-person narration and Microsoft David
throughout. Automatic local-model dialogue adaptation failed validation; it is not
represented as complete. Final narrator selection and listening review remain open.

## Included demonstration and auditions

- [Narrated synthetic MP4](exports/single_narrator_demo/final_video.mp4): 63.94 seconds,
  H.264 1920×1080 at 30 fps, AAC stereo; FFprobe and full decode passed.
- [Local audition page](assets/narrator_auditions/windows/index.html): download/clone
  the repository and open this file locally to play the nine WAVs. Three profiles
  use two installed voices, David and Zira.
- [Verification evidence](exports/single_narrator_demo/verification.json) and
  [implementation report](reports/SINGLE_NARRATOR_IMPLEMENTATION_REPORT.md).

The source artwork is an original geometric synthetic fixture. Included reports
retain historical local paths as provenance; those paths are not installation
requirements. Local project databases, model weights, environments, caches and
temporary renders are excluded from Git.

## Reproduce the narrated demo on Windows

Install Python 3.12, uv, and FFmpeg/FFprobe on PATH. Windows must have the
Microsoft David Desktop voice installed; the audition script also needs Zira.
From a fresh clone:

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$PWD/.venv312"
uv sync --locked --python 3.12 --extra media --extra production
.\.venv312\Scripts\python.exe main.py produce --source reports/phase_10_fixture --tts-provider windows --narrator-voice "Microsoft David Desktop" --project-name "Single narrator synthetic demonstration" --llm-provider extractive --reviewed-narration reports/single_narrator_reviewed_narration.json
.\.venv312\Scripts\python.exe -m scripts.windows_narrator_auditions
```

This creates a new local project and retains the checked-in demonstration. The
reviewed script is matched against the fixture's OCR events and rejects stale
source text. No CUDA or local LLM generation is needed for this reviewed run.
Kokoro and automatic script generation require their separately configured models.

Latest regression result: **64 tests passed**, Ruff passed. See the report for
real speech-recognition evidence and remaining limitations.
