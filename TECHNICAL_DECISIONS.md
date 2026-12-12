# Technical decisions

- **Runtime and reproducibility** — Python 3.12.10 was available locally with Windows-compatible wheels. Python 3.14 was also detected. Python 3.12 is the supported minor. Pyproject declares compatible ranges and uv.lock pins the verified resolution with hashes. requirements.txt is a generated export.
- **HTTP and configuration** — FastAPI and Uvicorn provide an ASGI backend and OpenAPI. Pydantic and Pydantic Settings validate nested settings. PyYAML and python-dotenv support repository and environment overlays. HTTPX provides bounded Ollama probing and injectable transports.
- **Persistence** — SQLite supports local execution and SQLAlchemy 2.0 allows a later database transition. Alembic owns schema changes. Initialization serializes writers and checks the migration revision on every startup. SQLite is intended for single-host use.
- **Media** — Existing FFmpeg and FFprobe implement external codec handling. Pillow supports image decoding, headless OpenCV avoids GUI dependencies, NumPy supplies arrays, and PyMuPDF supports PDF extraction. ZIP and CBZ can use Python's zipfile. Media wheels are optional for foundation-only installs.
- **OCR** — Select Tesseract as the CPU OCR candidate for Phase 2. It can run as a subprocess and accept language packs as required by a project. EasyOCR would introduce a larger neural runtime and model assets. OCR installation and language calibration are deferred.
- **Providers and checkpoints** — Protocols define substitutable LLM, voice, storage and checkpoint contracts. Ollama model listing is the only provider operation in this phase. Cloud settings can hold an optional secret for future adapters.
- **Diagnostics and tests** — psutil supplies CPU, memory and disk telemetry on Windows. Pytest, pytest-asyncio, Ruff and Coverage are development dependencies. TestClient and HTTPX MockTransport cover the API and provider without external services.

## Phase 1 decisions

- Pillow and PyMuPDF moved into core dependencies to support the import entry points.
- Source options extend Pydantic Settings and default YAML. Environment overrides use
  MANHWA_SOURCE__ prefixes. The byte budget counts all writes conservatively.
- SHA-256 determines exact file duplicates. The first occurrence is the primary page
  and subsequent occurrences retain references and source snapshots.
- PDF embedded reuse requires exact pixel equality with the composed page. Otherwise
  lossless PNG rendering preserves the page appearance.
- API sources are constrained to the managed inbox. CLI paths are explicitly supplied
  by the local user. Generated workspace and member names avoid trusting source names.
- Alembic 0002 adds nullable Episode import metadata for compatibility with older data.
- BackgroundTasks and a worker semaphore provide local background execution.
  Persistent scheduling and automatic crash recovery remain in the orchestrator roadmap.
- Natural filename path ordering is deterministic. Explicit image lists retain caller
  order. Multi-frame source images remain intact and expose frame_count metadata.

## Production work in progress

RapidOCR ONNX provides the working CPU OCR path. Kokoro ONNX is a candidate whose
model download is blocked. Existing Ollama text inference was verified with GPU
offload disabled. Source-faithful scripts retain evidence and unresolved identities.
SQLite Job/Stage records hold checkpoint metadata. OpenCV uses one distribution
shared with RapidOCR. These choices have not passed complete production acceptance.


## 12 December 2026: reviewed single-narrator script input

Keep automatic dialogue validation fail-closed. Permit explicit source-matched editorial narration through --reviewed-narration; include its contents in the script cache key and retain edit reasons. This unblocks real CPU speech/video demonstrations without misrepresenting unreliable local-model output as successful automatic adaptation. Preserve raw OCR, prior outputs, story intelligence and rendering architecture. Windows SAPI remains an explicitly selected local fallback; Kokoro remains default.
