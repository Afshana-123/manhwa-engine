# Development roadmap

## Phase 0 — Project Foundation

- **Objective and responsibilities** — Establish configuration, diagnostics, persistence and entry points.
- **Dependencies** — Python environment and FFmpeg tools.
- **Inputs** — Host environment and configuration.
- **Outputs** — Standalone repository and verified CLI/API.
- **Acceptance** — A fresh checkout installs and all foundation checks pass.
- **Tests** — Configuration, migration, provider mocks and endpoint tests.

## Phase 1 — Source Import and Extraction

Verified complete. See reports/PHASE_1_IMPLEMENTATION_REPORT.md.

- **Objective and responsibilities** — Validate sources and extract ordered, unchanged pages.
- **Dependencies** — Phase 0.
- **Inputs** — PDF, ZIP, CBZ, JPG, JPEG, PNG, WebP, BMP, TIFF, image lists or image directories.
- **Outputs** — Page manifest and preserved source files.
- **Acceptance** — Supported inputs import deterministically with safe archive extraction.
- **Tests** — Mixed formats, corrupt files, traversal and natural sorting.

## Phase 2 — Panel Processing and OCR

- **Objective and responsibilities** — Identify panels and extract text on CPU.
- **Dependencies** — Phase 1.
- **Inputs** — Page manifest.
- **Outputs** — Panel crops, reading order and OCR metadata.
- **Acceptance** — Traceable panel coordinates and text on representative fixtures.
- **Tests** — Reading order, OCR accuracy and memory bounds.

## Phase 3 — Story Understanding

- **Objective and responsibilities** — Build coherent story beats and character continuity.
- **Dependencies** — Phase 2.
- **Inputs** — Ordered panels and OCR text.
- **Outputs** — Evidence-linked story outline.
- **Acceptance** — Story beats cite source panels and preserve identity.
- **Tests** — Provider contracts, caching, schema and consistency.

## Phase 4 — Recap Script Generation

- **Objective and responsibilities** — Produce narration and character dialogue.
- **Dependencies** — Phase 3.
- **Inputs** — Story outline and runtime target.
- **Outputs** — Structured timing and speaker script.
- **Acceptance** — Script fits the runtime budget and traces to the source.
- **Tests** — Timing, speaker continuity and malformed provider outputs.

## Phase 5 — Single-Narrator TTS

- **Objective and responsibilities** — Synthesize one consistent narrator in chunks.
- **Dependencies** — Phase 4.
- **Inputs** — Script and voice assignments.
- **Outputs** — Audio clips with measured timings.
- **Acceptance** — Repeatable speaker mapping and restartable synthesis.
- **Tests** — Provider fixtures, duration and partial failure recovery.

## Phase 6 — Reference-Style Slideshow

- **Objective and responsibilities** — Compose original artwork with blurred extensions.
- **Dependencies** — Phases 2 and 4.
- **Inputs** — Original crops and scene plan.
- **Outputs** — 16:9 visual timeline.
- **Acceptance** — A two-minute visual prototype preserves artwork and framing.
- **Tests** — Golden frames, duration and aspect ratios.

## Phase 7 — Audio, Music and Subtitles

- **Objective and responsibilities** — Mix narration and licensed assets and synchronize captions.
- **Dependencies** — Phases 5 and 6.
- **Inputs** — Timeline, voices, music and effects.
- **Outputs** — Mixed audio and subtitle track.
- **Acceptance** — Speech stays intelligible and captions align.
- **Tests** — Mix levels, clipping and caption overlap.

## Phase 8 — FFmpeg Rendering

- **Objective and responsibilities** — Encode delivery MP4 and verify media.
- **Dependencies** — Phases 6 and 7.
- **Inputs** — Visual timeline, audio and subtitles.
- **Outputs** — 1920×1080 H.264/AAC MP4 at 30 fps.
- **Acceptance** — Validated streams and end-to-end synchronization.
- **Tests** — FFprobe assertions and representative renders.

## Phase 9 — Production Orchestrator

- **Objective and responsibilities** — Schedule stages and recover from interruptions.
- **Dependencies** — Phases 1–8.
- **Inputs** — Episode and production settings.
- **Outputs** — Resumable job and artifacts.
- **Acceptance** — Retries preserve prior work and isolate projects.
- **Tests** — Cancellation, restart, checkpoint and concurrency tests.

## Phase 10 — QA and Performance Optimization

- **Objective and responsibilities** — Measure quality and resource use on full episodes.
- **Dependencies** — Phase 9.
- **Inputs** — 5–15 minute workload and quality baseline.
- **Outputs** — Benchmarks and release evidence.
- **Acceptance** — CPU-only benchmark meets agreed budgets and quality gates.
- **Tests** — Regression, soak and repeatability tests.

## Current execution status

Phases 2–10 have partial implementations. Their acceptance remains open. See
reports/PHASE_2_TO_10_IMPLEMENTATION_REPORT.md for verified work and remaining tasks.
