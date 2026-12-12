# Phase 1 implementation report

## Executive summary

The source import engine accepts PDF, ZIP, CBZ, JPEG, PNG, WebP, BMP, TIFF, image
directories and explicit lists of images. The implementation preserves source bytes,
creates isolated workspaces, validates pages, records duplicate references, and
publishes manifests and extraction reports backed by SQLite.

## Architecture and database

New modules in `app/engines/source` provide options, safety limits, natural ordering,
streaming copies, image validation, archive and PDF extraction, import coordination,
CLI integration and API routes. Existing configuration, logging, runtime and database
infrastructure are reused.

Alembic revision `0002` adds a nullable JSON `import_data` column to Episode.
It records timestamps, sources, options, workspace, status, report counts and artifact
locations. Existing Project and Episode records remain compatible. Migration and ORM
metadata comparison are covered by the regression suite.

Pillow and PyMuPDF are now core dependencies because the CLI and API expose imports.
The existing installed versions were reused. The lockfile and requirements export
were refreshed offline.

## Extraction and metadata behavior

- Explicit image lists retain caller order. Directories traverse deterministic natural
  filename and folder order. ZIP and CBZ members use natural path order. PDF pages retain
  document order. The manifest records this ordering policy.
- Archive entries are streamed in one MiB chunks into generated temporary filenames.
  Archive paths never become destination paths. Traversal, absolute paths, drive
  prefixes, symlinks, special entries, encryption and suspicious expansion ratios
  are rejected. Depth, file count, individual size, aggregate writes and available
  disk space are bounded.
- Pillow validates headers and fully decodes images one at a time. Metadata includes
  dimensions, aspect ratio, mode, format, MIME, EXIF orientation, intended display
  dimensions, SHA-256, size, page index and validation status. Corrupt and zero-byte
  inputs are recorded. Orientation metadata leaves the original bytes intact.
- Duplicate detection compares SHA-256 of complete files. The default references
  the first extracted occurrence. The `keep` policy creates a page copy for every
  valid occurrence. Original input snapshots retain duplicate source content.
- PDF embedded images are reused only when their decoded RGB pixels exactly match
  a page raster at their native dimensions. Other pages render to lossless PNG at
  configurable DPI. Page dimensions, original page number and extraction method are
  recorded. Encrypted and invalid PDFs produce observable failures.
- Each import gets a UUID workspace with source, extracted/pages, metadata,
  temporary and logs directories. Metadata files use temporary writes followed by
  rename. Reprocessing produces a new workspace and episode.

## Manifest and reports

`metadata/manifest.json` uses schema version `1.0`. It contains project and episode
IDs, source inventory, extraction summary and ordered page records. Page and source
snapshot paths are relative to the workspace.

The metadata directory also contains `page_index.json`, `duplicates.json`,
`extraction_report.json` and `extraction_report.md`. Reports contain actual counts,
source hashes, elapsed time, warnings, failed operations and final status.
Failed imports retain preserved sources and remove temporary extraction files.

## CLI

From the repository root in PowerShell:

```powershell
.\.venv312\Scripts\python.exe main.py import --source "D:\Manhwa\episode.zip"
.\.venv312\Scripts\python.exe main.py import --source "D:\Manhwa\episode.pdf" --pdf-dpi 150
.\.venv312\Scripts\python.exe main.py import --source "D:\Manhwa\pages" --recursive
.\.venv312\Scripts\python.exe main.py import --source "D:\Manhwa\1.jpg" "D:\Manhwa\2.jpg"
.\.venv312\Scripts\python.exe main.py import --help
```

Optional switches include project and episode names, output parent directory,
duplicate policy, recursive traversal, dry run, archive depth, file count,
individual size and PDF DPI. Dry run checks path existence and validates options.
Import progress is logged to stderr and the final JSON summary is printed to stdout.
Failed extraction returns exit code 1.

## API

- `POST /projects/import` accepts relative source paths under `projects/inbox`
  and returns HTTP 202 with project and episode IDs.
- `GET /projects/{project_id}` and `GET /projects/{project_id}/episodes` expose records.
- `GET /episodes/{episode_id}` exposes status.
- `GET /episodes/{episode_id}/manifest` and `/report` expose generated metadata.
- `POST /episodes/{episode_id}/reprocess` creates an independent import from preserved sources.

FastAPI background tasks run synchronous extraction in worker threads. A per-runtime
semaphore limits simultaneous imports to the existing resource worker setting.
The live server accepted the demonstration request in 0.0445 seconds, returned 202,
and answered 59 health checks during polling. The running state was observed before
completion with 101 valid page occurrences.

## Synthetic demonstration and performance

The reproducible script generates 100 numbered synthetic comic pages in four nested
chapter directories, mixing PNG, JPEG and WebP with portrait and landscape dimensions.
It adds one intentional duplicate and one corrupt image.

The public CLI produced 100 extracted files, 101 valid occurrences, one duplicate
reference and one invalid image. Every extracted file was decoded again. The source
ZIP SHA-256 remained unchanged and the episode database record was verified.

Measured extraction took 3.441 seconds. Total demonstration time including process
startup and checks was 8.930 seconds. Sampled process-tree peak working set was
118,243,328 bytes and the output workspace occupied 2,033,146 bytes. These measurements
describe the synthetic workload on this host.

See `reports/phase_1_demo/metrics.json`, `manifest.json`,
`extraction_report.json`, `cli_output.json` and `api_verification.json`.

Reproduce the checks from the repository root:

```powershell
$env:PYTHONPATH = "$PWD"
.\.venv312\Scripts\python.exe scripts/phase_1_demo.py
.\.venv312\Scripts\python.exe scripts/verify_source_api.py
.\.venv312\Scripts\python.exe -m pytest -q
.\.venv312\Scripts\python.exe -m ruff check .
```

## Verification and limitations

The complete suite passed 45 tests, including the Phase 0 regressions, all image
formats, PDF branches, archive safety, duplicate filenames, limits, EXIF, failure
cleanup, database persistence, CLI imports and API reprocessing. Measured application
coverage was 93%. Ruff passed. The Phase 0 CLI commands were exercised again.
The upstream Starlette TestClient deprecation warning persists.

Blank detection is a uniform-thumbnail heuristic. Multi-frame TIFF and animated WebP
retain all original frames and record their frame count, while Phase 1 indexes one
source image file per page record. Archive ordering uses filename paths because ZIP
entry order carries no standardized reading-order declaration. The aggregate byte
budget includes preserved sources and output copies.

Background tasks are in-process. Forced process termination can leave a queued or
running record and partial artifacts. Automatic crash recovery belongs to the later
orchestrator phase. The original input remains available for a fresh import.
Deployment of the local API assumes a trusted user and loopback binding.

Phase 2 has not started.

**PHASE 1: COMPLETE**
