# Manhwa Video Production Engine

A standalone Python foundation for producing narrated comic slideshows from original artwork.
The roadmap targets PDF, ZIP, CBZ, JPG, PNG, WebP and image directories, with 1080p
H.264/AAC landscape MP4 output at 30 fps. Phase 0 exposes infrastructure and diagnostics.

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
